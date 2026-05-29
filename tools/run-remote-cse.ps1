param(
  [ValidateSet("Both", "TW", "CW")]
  [string]$Mode = "Both",

  [string]$SshHost = "cfd",
  [string]$RemoteRunRoot = "C:\Users\ohara\codex_cse_runs",
  [string]$CfdPostExe = "C:\Program Files\ANSYS Inc\v252\CFD-Post\bin\cfdpost.exe",

  [string]$TwCsePath = (Join-Path (Split-Path -Parent $PSScriptRoot) "CSE_files\TW_7.cse"),
  [string]$CwCsePath = (Join-Path (Split-Path -Parent $PSScriptRoot) "CSE_files\CW_8.cse"),

  [string]$TwResultPath = "C:\Users\ohara\OneDrive\Desktop\Ansys\TW_files\dp1311\TFF\CFX\Turbomachinery Fluid Flow_012.res",
  [string]$CwResultPath = "C:\Users\ohara\OneDrive\Desktop\Ansys\CW_IE_HP_files\dp9894\CFX\CFX\CFX_cw3_125k_001.res",

  [string]$LocalOutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "remote_runs"),
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"

function Convert-ToRemoteSftpPath {
  param([string]$WindowsPath)
  return ($WindowsPath -replace "\\", "/")
}

function Invoke-RemotePowerShell {
  param([string]$Script)
  $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($Script))
  & ssh $SshHost powershell.exe -NoProfile -ExecutionPolicy Bypass -EncodedCommand $encoded
  if ($LASTEXITCODE -ne 0) {
    throw "Remote PowerShell command failed with exit code $LASTEXITCODE"
  }
}

function Copy-ToRemote {
  param(
    [string]$LocalPath,
    [string]$RemoteDirectory
  )
  $remote = "{0}:{1}/" -f $SshHost, (Convert-ToRemoteSftpPath $RemoteDirectory)
  & scp $LocalPath $remote
  if ($LASTEXITCODE -ne 0) {
    throw "scp upload failed for $LocalPath"
  }
}

function Copy-FromRemote {
  param(
    [string]$RemotePath,
    [string]$LocalPath
  )
  $remote = "{0}:{1}" -f $SshHost, (Convert-ToRemoteSftpPath $RemotePath)
  & scp $remote $LocalPath
  if ($LASTEXITCODE -ne 0) {
    Write-Warning "scp download failed for $RemotePath"
  }
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$remoteRunDir = Join-Path $RemoteRunRoot $runId
$localRunDir = Join-Path $LocalOutputRoot $runId

$jobs = New-Object System.Collections.Generic.List[object]
if ($Mode -in @("Both", "TW")) {
  [void]$jobs.Add([pscustomobject]@{
    Name = "TW_7"
    CsePath = $TwCsePath
    CseFile = Split-Path -Leaf $TwCsePath
    ResultPath = $TwResultPath
    WorkDir = Split-Path -Parent $TwResultPath
    HandoffJson = "TW_7_ai_handoff.json"
    HandoffTxt = "TW_7_ai_handoff.txt"
  })
}
if ($Mode -in @("Both", "CW")) {
  [void]$jobs.Add([pscustomobject]@{
    Name = "CW_8"
    CsePath = $CwCsePath
    CseFile = Split-Path -Leaf $CwCsePath
    ResultPath = $CwResultPath
    WorkDir = Split-Path -Parent $CwResultPath
    HandoffJson = "CW_8_ai_handoff.json"
    HandoffTxt = "CW_8_ai_handoff.txt"
  })
}

foreach ($job in $jobs) {
  if (-not (Test-Path -LiteralPath $job.CsePath)) {
    throw "Missing local CSE: $($job.CsePath)"
  }
}

$compatCases = @($jobs | ForEach-Object {
  $resolvedCsePath = (Resolve-Path -LiteralPath $_.CsePath).Path
  if (-not $resolvedCsePath.StartsWith($repoRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw "CSE path is outside repo root and cannot be converted for the config runner: $resolvedCsePath"
  }
  $relativeCsePath = $resolvedCsePath.Substring($repoRoot.Length).TrimStart('\', '/')
  [ordered]@{
    key = $_.Name
    component = if ($_.Name -like "TW*") { "turbine" } else { "compressor" }
    cse = $relativeCsePath
    result = $_.ResultPath
    workDir = $_.WorkDir
    handoffJson = $_.HandoffJson
    handoffTxt = $_.HandoffTxt
  }
})
$compatConfig = [ordered]@{
  sshHost = $SshHost
  remoteRunRoot = $RemoteRunRoot
  cfdPostExe = $CfdPostExe
  cfdpostCases = $compatCases
}
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
$compatConfigPath = Join-Path $localRunDir "run-remote-cse.compat-config.json"
$compatConfig | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $compatConfigPath -Encoding ASCII
& (Join-Path $PSScriptRoot "run-cfdpost-case.ps1") -ConfigPath $compatConfigPath -All -OutputRoot $LocalOutputRoot -RunId $runId
return

Invoke-RemotePowerShell @"
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@

foreach ($job in $jobs) {
  Copy-ToRemote -LocalPath $job.CsePath -RemoteDirectory $remoteRunDir
}

$jobsJson = $jobs | ConvertTo-Json -Depth 4 -Compress
$jobsPayload64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($jobsJson))
$remoteScript = @"
`$ErrorActionPreference = 'Continue'

# PowerShell 5.1 can throw when launching a child process if the inherited
# environment contains keys that differ only by case.
foreach (`$name in 'no_proxy','http_proxy','https_proxy','all_proxy') {
  Remove-Item "Env:`$name" -ErrorAction SilentlyContinue
}

`$runDir = '$remoteRunDir'
`$cfdPost = '$CfdPostExe'
`$jobsJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$jobsPayload64'))
`$jobs = `$jobsJson | ConvertFrom-Json
`$summary = @()

foreach (`$job in @(`$jobs)) {
  `$jobDir = Join-Path `$runDir `$job.Name
  New-Item -ItemType Directory -Force -Path `$jobDir | Out-Null

  `$remoteCse = Join-Path `$runDir `$job.CseFile
  `$out = Join-Path `$jobDir 'cfdpost.stdout.txt'
  `$err = Join-Path `$jobDir 'cfdpost.stderr.txt'
  `$log = Join-Path `$jobDir 'run-info.txt'

  @(
    "Started: `$(Get-Date -Format o)",
    "Computer: `$env:COMPUTERNAME",
    "User: `$env:USERDOMAIN\`$env:USERNAME",
    "CFDPost: `$cfdPost",
    "CSE: `$remoteCse",
    "Result: `$(`$job.ResultPath)",
    "Work: `$(`$job.WorkDir)"
  ) | Set-Content -LiteralPath `$log -Encoding ASCII

  if (-not (Test-Path -LiteralPath `$cfdPost)) {
    "MISSING CFD-POST EXE" | Add-Content -LiteralPath `$log -Encoding ASCII
    `$summary += [pscustomobject]@{ Name=`$job.Name; ExitCode=9003; ElapsedSec=0; JobDir=`$jobDir; Work=`$job.WorkDir }
    continue
  }
  if (-not (Test-Path -LiteralPath `$job.ResultPath)) {
    "MISSING RESULT" | Add-Content -LiteralPath `$log -Encoding ASCII
    `$summary += [pscustomobject]@{ Name=`$job.Name; ExitCode=9005; ElapsedSec=0; JobDir=`$jobDir; Work=`$job.WorkDir }
    continue
  }

  `$sw = [Diagnostics.Stopwatch]::StartNew()
  Push-Location `$job.WorkDir
  try {
    & `$cfdPost -batch `$remoteCse `$job.ResultPath > `$out 2> `$err
    `$exit = `$LASTEXITCODE
  }
  catch {
    `$exit = 9999
    `$_.Exception.ToString() | Set-Content -LiteralPath `$err -Encoding ASCII
  }
  finally {
    Pop-Location
  }
  `$sw.Stop()
  `$elapsed = [math]::Round(`$sw.Elapsed.TotalSeconds,2)

  @(
    "ExitCode: `$exit",
    "ElapsedSec: `$elapsed",
    "Finished: `$(Get-Date -Format o)"
  ) | Add-Content -LiteralPath `$log -Encoding ASCII

  foreach (`$artifact in @(`$job.HandoffJson, `$job.HandoffTxt)) {
    `$artifactPath = Join-Path `$job.WorkDir `$artifact
    if (Test-Path -LiteralPath `$artifactPath) {
      Get-Item -LiteralPath `$artifactPath |
        Select-Object FullName,Length,LastWriteTime |
        Format-Table -AutoSize |
        Out-String |
        Add-Content -LiteralPath `$log -Encoding ASCII
    }
  }

  `$summary += [pscustomobject]@{
    Name = `$job.Name
    ExitCode = `$exit
    ElapsedSec = `$elapsed
    JobDir = `$jobDir
    Work = `$job.WorkDir
    HandoffJson = Join-Path `$job.WorkDir `$job.HandoffJson
    HandoffTxt = Join-Path `$job.WorkDir `$job.HandoffTxt
  }
}

`$summary | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path `$runDir 'summary.json') -Encoding ASCII
`$summary | Format-Table -AutoSize
"@

Invoke-RemotePowerShell $remoteScript

if (-not $NoFetch) {
  New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
  Copy-FromRemote -RemotePath (Join-Path $remoteRunDir "summary.json") -LocalPath (Join-Path $localRunDir "summary.json")
  foreach ($job in $jobs) {
    Copy-FromRemote -RemotePath (Join-Path $remoteRunDir "$($job.Name)\run-info.txt") -LocalPath (Join-Path $localRunDir "$($job.Name)_run-info.txt")
    Copy-FromRemote -RemotePath (Join-Path $job.WorkDir $job.HandoffJson) -LocalPath (Join-Path $localRunDir $job.HandoffJson)
    Copy-FromRemote -RemotePath (Join-Path $job.WorkDir $job.HandoffTxt) -LocalPath (Join-Path $localRunDir $job.HandoffTxt)
  }
}

Write-Host "Remote run dir: $remoteRunDir"
if (-not $NoFetch) {
  Write-Host "Local output dir: $localRunDir"
}
