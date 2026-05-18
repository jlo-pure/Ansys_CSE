param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string[]]$ProjectKey = @(),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "harvest"),
  [int]$TailRows = 0,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function Read-DesignPointLog {
  param(
    [Parameter(Mandatory=$true)][string]$Path,
    [Parameter(Mandatory=$true)][string]$ProjectKey,
    [Parameter(Mandatory=$true)][string]$RemotePath,
    [int]$TailRows
  )
  $lines = Get-Content -LiteralPath $Path
  $headerIndex = -1
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -like "Name,*") { $headerIndex = $i }
  }
  if ($headerIndex -lt 0) {
    Write-Warning "No Name,* header found in $Path"
    return @()
  }
  $csvLines = $lines[$headerIndex..($lines.Count - 1)]
  $records = @($csvLines | ConvertFrom-Csv)
  if ($TailRows -gt 0 -and $records.Count -gt $TailRows) {
    $records = @($records | Select-Object -Last $TailRows)
  }
  foreach ($record in $records) {
    $record | Add-Member -NotePropertyName ProjectKey -NotePropertyValue $ProjectKey -Force
    $record | Add-Member -NotePropertyName SourceLog -NotePropertyValue $RemotePath -Force
    $record
  }
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$projects = @($config.projects | Where-Object { $_.designPointLog })
if ($ProjectKey.Count -gt 0) {
  $wanted = @{}
  foreach ($key in $ProjectKey) { $wanted[$key] = $true }
  $projects = @($projects | Where-Object { $wanted.ContainsKey($_.key) })
}
if ($projects.Count -eq 0) {
  throw "No configured projects with designPointLog matched."
}

$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$outDir = Join-Path $OutputRoot $runId
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$combined = @()
foreach ($project in $projects) {
  $localCsv = Join-Path $outDir "$($project.key)_DesignPointLog.csv"
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath $project.designPointLog -LocalPath $localCsv -Optional
  if (-not (Test-Path -LiteralPath $localCsv)) {
    Write-Warning "Skipped missing remote DesignPointLog for $($project.key): $($project.designPointLog)"
    continue
  }
  $combined += @(Read-DesignPointLog -Path $localCsv -ProjectKey $project.key -RemotePath $project.designPointLog -TailRows $TailRows)
}

$combinedJson = Join-Path $outDir "design-points.json"
$combinedCsv = Join-Path $outDir "design-points.csv"
$combined | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $combinedJson -Encoding ASCII
if ($combined.Count -gt 0) {
  $combined | Export-Csv -LiteralPath $combinedCsv -NoTypeInformation -Encoding ASCII
}
else {
  "" | Set-Content -LiteralPath $combinedCsv -Encoding ASCII
}

[pscustomobject]@{
  OutputDirectory = $outDir
  Records = $combined.Count
  Json = $combinedJson
  Csv = $combinedCsv
} | Format-List
if ($PassThru) { $combined }
