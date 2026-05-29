param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [string]$RemotePackageName = "r4bgd11_000_visual_inspection_package",
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$manifestPath = Join-Path $repoRoot "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_package_manifest_latest.json"
if (-not (Test-Path -LiteralPath $manifestPath)) {
  throw "Visual package manifest not found: $manifestPath"
}

$manifest = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
$sourceRecords = New-Object System.Collections.Generic.List[object]
foreach ($file in @($manifest.files)) {
  $relative = [string]$file.relativeSource
  $path = Join-Path $repoRoot $relative
  $sourceRecords.Add([ordered]@{
    name = [string]$file.name
    relativeSource = $relative
    path = $path
  }) | Out-Null
}
$sourceRecords.Add([ordered]@{
  name = Split-Path -Leaf $manifestPath
  relativeSource = "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_package_manifest_latest.json"
  path = $manifestPath
}) | Out-Null

$missing = @($sourceRecords | Where-Object { -not (Test-Path -LiteralPath $_.path) })
if ($missing.Count -gt 0) {
  throw ("Missing visual-package source file(s): {0}" -f (($missing | ForEach-Object { $_.path }) -join "; "))
}

$localRows = @(
  foreach ($record in $sourceRecords) {
    $item = Get-Item -LiteralPath $record.path
    [ordered]@{
      name = [string]$record.name
      relativeSource = [string]$record.relativeSource
      path = [string]$record.path
      length = [int64]$item.Length
      sha256 = (Get-FileHash -LiteralPath $record.path -Algorithm SHA256).Hash.ToUpperInvariant()
      lastWriteTime = $item.LastWriteTime.ToString("s")
    }
  }
)

$remoteDir = Join-Path ([string]$config.remoteRunRoot) $RemotePackageName
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteDir' | Out-Null" | Out-Null

foreach ($row in $localRows) {
  Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $row.path -RemoteDirectory $remoteDir
}

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  remoteDir = $remoteDir
  files = @($localRows | ForEach-Object { [ordered]@{ name = $_.name } })
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$payload = `$payloadJson | ConvertFrom-Json
`$rows = @(
  foreach (`$file in @(`$payload.files)) {
    `$path = Join-Path ([string]`$payload.remoteDir) ([string]`$file.name)
    `$exists = Test-Path -LiteralPath `$path
    `$item = if (`$exists) { Get-Item -LiteralPath `$path } else { `$null }
    `$hash = if (`$exists -and -not `$item.PSIsContainer) { (Get-FileHash -LiteralPath `$path -Algorithm SHA256).Hash.ToUpperInvariant() } else { `$null }
    [pscustomobject]@{
      Name = [string]`$file.name
      Path = `$path
      Exists = `$exists
      Length = if (`$item -and -not `$item.PSIsContainer) { [int64]`$item.Length } else { `$null }
      Sha256 = `$hash
      LastWriteTime = if (`$item) { `$item.LastWriteTime.ToString("s") } else { `$null }
    }
  }
)
`$rows | ConvertTo-Json -Depth 6
"@

$remoteJson = (Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remoteScript) -join "`n"
$remoteRows = @(ConvertFrom-CfdJsonArray -Json $remoteJson)

$remoteByName = @{}
foreach ($row in $remoteRows) { $remoteByName[[string]$row.Name] = $row }

$fileResults = @(
  foreach ($local in $localRows) {
    $remote = $remoteByName[[string]$local.name]
    $exists = $null -ne $remote -and [bool]$remote.Exists
    $hashMatch = $exists -and ([string]$remote.Sha256 -eq [string]$local.sha256)
    [ordered]@{
      Name = [string]$local.name
      RelativeSource = [string]$local.relativeSource
      LocalLength = [int64]$local.length
      RemoteLength = if ($exists) { [int64]$remote.Length } else { $null }
      LocalSha256 = [string]$local.sha256
      RemoteSha256 = if ($exists) { [string]$remote.Sha256 } else { $null }
      Exists = [bool]$exists
      HashMatch = [bool]$hashMatch
      RemotePath = if ($exists) { [string]$remote.Path } else { (Join-Path $remoteDir ([string]$local.name)) }
    }
  }
)

$result = [pscustomobject]@{
  ProjectKey = $ProjectKey
  RemoteDirectory = $remoteDir
  ExpectedFileCount = $localRows.Count
  FileCount = @($fileResults | Where-Object { $_.Exists }).Count
  HashMatch = (@($fileResults | Where-Object { -not $_.HashMatch }).Count -eq 0)
  Files = $fileResults
}

if ($PassThru) { return $result }
$result | Format-List ProjectKey,RemoteDirectory,ExpectedFileCount,FileCount,HashMatch
$fileResults | Format-Table Name,Exists,HashMatch,LocalLength,RemoteLength -AutoSize
