param(
  [string]$CandidateDir = "C:\AI_projects\openprop\OpenProp_v334\OpenProp_v3.3.4\Examples\ExP08_Outboard_15x23\outboard_15x23_candidates\op_0057",
  [string]$RankingCsv = "C:\AI_projects\openprop\OpenProp_v334\OpenProp_v3.3.4\Examples\ExP08_Outboard_15x23\outboard_15x23_candidates\ranked_15x23_pitch_match.csv",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "remote_runs"),
  [string]$RunId = "",
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if (-not (Test-Path -LiteralPath $CandidateDir -PathType Container)) {
  throw "CandidateDir not found: $CandidateDir"
}

$candidateItem = Get-Item -LiteralPath $CandidateDir
$candidateId = $candidateItem.Name
if (-not $RunId) {
  $RunId = "openprop_${candidateId}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRoot = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_candidates") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$excludedDirs = @("__pycache__", ".git")
$files = @(
  Get-ChildItem -LiteralPath $CandidateDir -Recurse -File |
    Where-Object {
      $parts = $_.FullName.Substring($candidateItem.FullName.Length).TrimStart("\","/") -split "[\\/]"
      -not @($parts | Where-Object { $excludedDirs -contains $_ }).Count
    } |
    Sort-Object FullName
)
if ($files.Count -eq 0) {
  throw "No candidate files found under $CandidateDir"
}

$rank = $null
if ($RankingCsv -and (Test-Path -LiteralPath $RankingCsv)) {
  $rank = Import-Csv -LiteralPath $RankingCsv | Where-Object { $_.candidate_id -eq $candidateId } | Select-Object -First 1
}

$geometry = [ordered]@{
  camberThicknessNdf = ($files | Where-Object { $_.Name -like "*_Ansys_CamThk.ndf" } | Select-Object -First 1).FullName
  camberThicknessPoints = ($files | Where-Object { $_.Name -like "*_Ansys_CamThk_points.csv" } | Select-Object -First 1).FullName
  ndf = ($files | Where-Object { $_.Name -like "*_Ansys.ndf" } | Select-Object -First 1).FullName
  step = ($files | Where-Object { $_.Name -like "*_Ansys.step" } | Select-Object -First 1).FullName
  stl = ($files | Where-Object { $_.Name -like "*_Ansys.stl" } | Select-Object -First 1).FullName
  mat = ($files | Where-Object { $_.Extension -eq ".mat" } | Select-Object -First 1).FullName
}

$preferredGeometry = if ($geometry.camberThicknessNdf) { "camber_thickness_ndf" } else { "ndf" }

$manifest = [ordered]@{
  created = Get-Date -Format o
  candidateId = $candidateId
  sourceCandidateDir = $candidateItem.FullName
  rankingCsv = if ($RankingCsv) { $RankingCsv } else { $null }
  remoteHost = [string]$config.sshHost
  remoteDir = $remoteRoot
  preferredGeometry = $preferredGeometry
  localGeometry = $geometry
  metrics = if ($rank) {
    [ordered]@{
      Js = $rank.Js
      CT = $rank.CT
      KT = $rank.KT
      KQ = $rank.KQ
      EFFY = $rank.EFFY
      EAR = $rank.EAR
      pitch_in_70R = $rank.pitch_in_70R
      pitch_error_in_70R = $rank.pitch_error_in_70R
      pitch_in_mean_50_90R = $rank.pitch_in_mean_50_90R
    }
  } else {
    $null
  }
  files = @()
}

foreach ($file in $files) {
  $relative = $file.FullName.Substring($candidateItem.FullName.Length).TrimStart("\","/")
  $relativeDir = Split-Path -Parent $relative
  $remoteDir = if ($relativeDir) { Join-Path $remoteRoot $relativeDir } else { $remoteRoot }
  $manifest.files += [ordered]@{
    relativePath = $relative
    localPath = $file.FullName
    remotePath = Join-Path $remoteDir $file.Name
    length = $file.Length
    lastWriteTime = $file.LastWriteTime
  }
}

$manifestPath = Join-Path $localRunDir "openprop_candidate_manifest.json"
$manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $manifestPath -Encoding ASCII

if ($DryRun) {
  Write-Host "Dry run only. Would stage $($files.Count) files to $remoteRoot"
  Write-Host "Manifest: $manifestPath"
  return
}

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRoot' | Out-Null" | Out-Null

foreach ($file in $files) {
  $relative = $file.FullName.Substring($candidateItem.FullName.Length).TrimStart("\","/")
  $relativeDir = Split-Path -Parent $relative
  $remoteDir = if ($relativeDir) { Join-Path $remoteRoot $relativeDir } else { $remoteRoot }
  Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteDir' | Out-Null" | Out-Null
  Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $file.FullName -RemoteDirectory $remoteDir
}
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $manifestPath -RemoteDirectory $remoteRoot

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{ remoteRoot = $remoteRoot })
$remoteValidation = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$payload = `$payloadJson | ConvertFrom-Json
`$files = Get-ChildItem -LiteralPath ([string]`$payload.remoteRoot) -Recurse -File | Sort-Object FullName
[pscustomobject]@{
  Timestamp = Get-Date -Format o
  RemoteRoot = [string]`$payload.remoteRoot
  FileCount = @(`$files).Count
  TotalBytes = (`$files | Measure-Object -Property Length -Sum).Sum
  HasNdf = [bool]@(`$files | Where-Object { `$_.Name -like "*_Ansys.ndf" }).Count
  HasCamberThicknessNdf = [bool]@(`$files | Where-Object { `$_.Name -like "*_Ansys_CamThk.ndf" }).Count
  HasCamberThicknessPoints = [bool]@(`$files | Where-Object { `$_.Name -like "*_Ansys_CamThk_points.csv" }).Count
  HasStep = [bool]@(`$files | Where-Object { `$_.Name -like "*_Ansys.step" }).Count
  HasStl = [bool]@(`$files | Where-Object { `$_.Name -like "*_Ansys.stl" }).Count
  Files = `$files | ForEach-Object {
    [pscustomobject]@{
      RelativePath = `$_.FullName.Substring(([string]`$payload.remoteRoot).Length).TrimStart("\","/")
      Length = `$_.Length
      LastWriteTime = `$_.LastWriteTime
    }
  }
} | ConvertTo-Json -Depth 6
"@

$validationJson = Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteValidation -RemoteDirectory $remoteRoot -ScriptName "validate_openprop_stage.ps1"
$validationPath = Join-Path $localRunDir "openprop_remote_stage_validation.json"
$validationJson | Set-Content -LiteralPath $validationPath -Encoding ASCII

Write-Host "Staged OpenProp candidate: $candidateId"
Write-Host "Remote dir: $remoteRoot"
Write-Host "Local manifest: $manifestPath"
Write-Host "Remote validation: $validationPath"
