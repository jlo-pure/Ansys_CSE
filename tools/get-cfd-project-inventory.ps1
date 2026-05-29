param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string[]]$ProjectKey = @(),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "inventory"),
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$projects = @($config.projects)
if ($ProjectKey.Count -gt 0) {
  $wanted = @{}
  foreach ($key in $ProjectKey) { $wanted[$key] = $true }
  $projects = @($projects | Where-Object { $wanted.ContainsKey($_.key) })
}
if ($projects.Count -eq 0) {
  throw "No configured projects matched."
}

$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$outDir = Join-Path $OutputRoot $runId
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$outJson = Join-Path $outDir "project-inventory.json"
$outTxt = Join-Path $outDir "project-inventory.txt"

$payload = [ordered]@{
  generatedBy = "get-cfd-project-inventory.ps1"
  projects = $projects
}
$payload64 = ConvertTo-CfdBase64Json $payload
$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$payload = `$payloadJson | ConvertFrom-Json
`$rows = @()
foreach (`$project in @(`$payload.projects)) {
  `$filesPath = [string]`$project.filesPath
  `$projectPath = [string]`$project.projectPath
  `$designPointLog = [string]`$project.designPointLog
  `$files = @()
  if (`$filesPath -and (Test-Path -LiteralPath `$filesPath)) {
    `$files = @(Get-ChildItem -LiteralPath `$filesPath -Recurse -File -ErrorAction SilentlyContinue)
  }
  `$dpDirs = @()
  if (`$filesPath -and (Test-Path -LiteralPath `$filesPath)) {
    `$dpDirs = @(Get-ChildItem -LiteralPath `$filesPath -Directory -ErrorAction SilentlyContinue | Where-Object { `$_.Name -like 'dp*' })
  }
  `$latest = `$files | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  `$header = `$null
  `$logInfo = `$null
  if (`$designPointLog -and (Test-Path -LiteralPath `$designPointLog)) {
    `$item = Get-Item -LiteralPath `$designPointLog
    `$headerMatch = Select-String -LiteralPath `$designPointLog -Pattern '^Name,' | Select-Object -Last 1
    if (`$headerMatch) { `$header = `$headerMatch.Line }
    `$logInfo = [ordered]@{
      path = `$designPointLog
      length = `$item.Length
      lastWriteTime = `$item.LastWriteTime.ToString('o')
      lastHeader = `$header
    }
  }
  `$lockPath = if (`$filesPath) { Join-Path `$filesPath '.lock' } else { `$null }
  `$lockInfo = `$null
  if (`$lockPath -and (Test-Path -LiteralPath `$lockPath)) {
    `$lockInfo = [ordered]@{
      path = `$lockPath
      lastWriteTime = (Get-Item -LiteralPath `$lockPath).LastWriteTime.ToString('o')
      content = ((Get-Content -LiteralPath `$lockPath -Raw -ErrorAction SilentlyContinue) -replace "`r","" -replace "`n"," | ").Trim()
    }
  }
  `$keyFiles = @()
  if (`$files.Count -gt 0) {
    `$keyFiles = @(
      `$files |
        Where-Object { `$_.Extension -in '.res','.def','.cfx','.gtm','.wbjn','.out','.csv' } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 12 |
        ForEach-Object {
          [ordered]@{
            path = `$_.FullName
            extension = `$_.Extension
            length = `$_.Length
            lastWriteTime = `$_.LastWriteTime.ToString('o')
          }
        }
    )
  }
  `$rows += [ordered]@{
    key = `$project.key
    kind = `$project.kind
    notes = `$project.notes
    projectPath = `$projectPath
    projectExists = (`$projectPath -and (Test-Path -LiteralPath `$projectPath))
    filesPath = `$filesPath
    filesPathExists = (`$filesPath -and (Test-Path -LiteralPath `$filesPath))
    fileCount = `$files.Count
    sizeMb = [math]::Round((`$files | Measure-Object Length -Sum).Sum / 1MB, 2)
    designPointDirectories = `$dpDirs.Count
    latestFile = if (`$latest) { `$latest.FullName } else { `$null }
    latestFileTime = if (`$latest) { `$latest.LastWriteTime.ToString('o') } else { `$null }
    designPointLog = `$logInfo
    lock = `$lockInfo
    keyFiles = `$keyFiles
  }
}
[ordered]@{
  generatedAt = (Get-Date).ToString('o')
  computer = `$env:COMPUTERNAME
  projects = `$rows
} | ConvertTo-Json -Depth 12
"@

$jsonText = (Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remoteScript) -join "`n"
$jsonText | Set-Content -LiteralPath $outJson -Encoding ASCII

$inventory = $jsonText | ConvertFrom-Json
$summary = $inventory.projects | Select-Object key,kind,projectExists,filesPathExists,fileCount,sizeMb,designPointDirectories,latestFileTime
$summary | Format-Table -AutoSize | Out-String | Set-Content -LiteralPath $outTxt -Encoding ASCII
$summary | Format-Table -AutoSize
Write-Host "Inventory: $outJson"
if ($PassThru) { $inventory }
