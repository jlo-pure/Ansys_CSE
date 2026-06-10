param(
  [string]$StepLocalPath = "",
  [string]$StepRemotePath = "",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs\pyansys_geometry_probe"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\pyansys_geometry_venv\Scripts\python.exe",
  [string]$Basename = "",
  [string]$StationaryBody = "stationary_fluid",
  [string]$RotatingBody = "rotating_fluid",
  [double]$StationaryXMinM = -1.143,
  [double]$StationaryXMaxM = 1.524,
  [double]$RotorXMinM = -0.2286,
  [double]$RotorXMaxM = 0.2286,
  [double]$RotorRadiusM = 0.24765,
  [double]$TipRadiusM = 0.1905,
  [double]$HubRadiusM = 0.05715,
  [double]$RadialTolM = 0.003,
  [double]$LengthTolM = 0.003,
  [double]$HubWallTolM = 0.018,
  [string]$BladePhaseDeg = "0,120,240",
  [int]$LaunchTimeoutSec = 360,
  [int]$TimeoutSec = 360,
  [switch]$Interactive,
  [switch]$NoExport,
  [switch]$NoReopenExport,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ([string]::IsNullOrWhiteSpace($StepLocalPath) -and [string]::IsNullOrWhiteSpace($StepRemotePath)) {
  throw "Pass either -StepLocalPath or -StepRemotePath."
}
if ($TimeoutSec -lt 120) { throw "TimeoutSec must be at least 120." }
if (-not [string]::IsNullOrWhiteSpace($StepLocalPath) -and -not (Test-Path -LiteralPath $StepLocalPath)) {
  throw "StepLocalPath not found: $StepLocalPath"
}
if (-not $RunId) {
  $RunId = "named_selection_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}
if (-not $Basename) {
  $Basename = $RunId
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "pyansys_geometry_probe") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-pyansys-named-selection-probe.py"
if (-not (Test-Path -LiteralPath $localRunner)) {
  throw "Runner not found: $localRunner"
}

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyAnsys Geometry Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@ | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir

if (-not [string]::IsNullOrWhiteSpace($StepLocalPath)) {
  Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $StepLocalPath -RemoteDirectory $remoteRunDir
  $remoteStep = Join-Path $remoteRunDir (Split-Path -Leaf $StepLocalPath)
}
else {
  $remoteStep = $StepRemotePath
}

if ($Interactive) {
  $pyArgs = @(
    "--step", $remoteStep,
    "--out", $remoteRunDir,
    "--basename", $Basename,
    "--stationary-body", $StationaryBody,
    "--rotating-body", $RotatingBody,
    "--stationary-xmin-m", [string]$StationaryXMinM,
    "--stationary-xmax-m", [string]$StationaryXMaxM,
    "--rotor-xmin-m", [string]$RotorXMinM,
    "--rotor-xmax-m", [string]$RotorXMaxM,
    "--rotor-radius-m", [string]$RotorRadiusM,
    "--tip-radius-m", [string]$TipRadiusM,
    "--hub-radius-m", [string]$HubRadiusM,
    "--radial-tol-m", [string]$RadialTolM,
    "--length-tol-m", [string]$LengthTolM,
    "--hub-wall-tol-m", [string]$HubWallTolM,
    "--blade-phase-deg", $BladePhaseDeg,
    "--launch-timeout", [string]$LaunchTimeoutSec,
    "--quiet"
  )
  if (-not $NoExport.IsPresent) { $pyArgs += "--export" }
  if (-not $NoReopenExport.IsPresent) { $pyArgs += "--reopen-export" }

  $interactiveParams = @{
    ConfigPath = $ConfigPath
    RemotePythonPath = $VenvPy
    RemoteScriptPath = (Join-Path $remoteRunDir "run-openprop-pyansys-named-selection-probe.py")
    Arguments = $pyArgs
    RemoteWorkingDirectory = $remoteRunDir
    WaitSeconds = $TimeoutSec
    CleanupCodexDiscoveryBackend = $true
    PassThru = $true
  }
  $interactiveError = $null
  try {
    $interactive = & (Join-Path $PSScriptRoot "invoke-remote-interactive-python.ps1") @interactiveParams
  }
  catch {
    $interactiveError = $_
    $interactive = [pscustomobject]@{
      wrapperError = [string]$_.Exception.Message
      wrapperErrorRecord = [string]$_
    }
  }
  $interactive | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $localRunDir "interactive_task_summary.json") -Encoding ASCII

  Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
`$archivePath = Join-Path '$remoteRunDir' 'pyansys_named_selection_artifacts.zip'
if (Test-Path -LiteralPath `$archivePath) { Remove-Item -LiteralPath `$archivePath -Force }
`$archiveFiles = @(Get-ChildItem -LiteralPath '$remoteRunDir' -File | Where-Object { `$_.FullName -ne `$archivePath } | ForEach-Object { `$_.FullName })
if (`$archiveFiles.Count -gt 0) { Compress-Archive -LiteralPath `$archiveFiles -DestinationPath `$archivePath -Force }
"@ | Out-Null

  foreach ($name in @(
    "named_selection_probe_status.json",
    "named_selection_probe_error.txt",
    "client.log",
    "pyansys_named_selection_artifacts.zip"
  )) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
  }
  $archiveLocal = Join-Path $localRunDir "pyansys_named_selection_artifacts.zip"
  if (Test-Path -LiteralPath $archiveLocal) {
    Expand-Archive -LiteralPath $archiveLocal -DestinationPath $localRunDir -Force
  }
  $statusPath = Join-Path $localRunDir "named_selection_probe_status.json"
  $status = if (Test-Path -LiteralPath $statusPath) { Get-Content -Raw -LiteralPath $statusPath | ConvertFrom-Json } else { $null }
  $summary = [pscustomobject]@{
    runId = $RunId
    success = [bool]($status -and $status.namedSelectionProbePass)
    localRunDir = $localRunDir
    remoteRunDir = $remoteRunDir
    interactive = $interactive
    interactiveWrapperError = if ($interactiveError) { [string]$interactiveError.Exception.Message } else { "" }
    statusPath = $statusPath
  }
  if ($PassThru) {
    return [pscustomobject]@{
      LocalRunDir = $localRunDir
      Summary = $summary
    }
  }
  Write-Host "Local output dir: $localRunDir"
  $summary | Format-List
  return
}

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  runId = $RunId
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  remoteStep = $remoteStep
  pyScript = (Join-Path $remoteRunDir "run-openprop-pyansys-named-selection-probe.py")
  basename = $Basename
  stationaryBody = $StationaryBody
  rotatingBody = $RotatingBody
  stationaryXMinM = $StationaryXMinM
  stationaryXMaxM = $StationaryXMaxM
  rotorXMinM = $RotorXMinM
  rotorXMaxM = $RotorXMaxM
  rotorRadiusM = $RotorRadiusM
  tipRadiusM = $TipRadiusM
  hubRadiusM = $HubRadiusM
  radialTolM = $RadialTolM
  lengthTolM = $LengthTolM
  hubWallTolM = $HubWallTolM
  bladePhaseDeg = $BladePhaseDeg
  launchTimeoutSec = $LaunchTimeoutSec
  timeoutSec = $TimeoutSec
  export = -not [bool]$NoExport
  reopenExport = -not [bool]$NoReopenExport
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ('Env:' + `$proxyName) -ErrorAction SilentlyContinue
}
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.remoteStep)) { throw "STEP not found: `$(`$p.remoteStep)" }
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'pyansys_named_selection.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'pyansys_named_selection.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'pyansys_named_selection_run_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'pyansys_named_selection_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--step', `$p.remoteStep,
  '--out', `$p.remoteRunDir,
  '--basename', `$p.basename,
  '--stationary-body', `$p.stationaryBody,
  '--rotating-body', `$p.rotatingBody,
  '--stationary-xmin-m', [string]`$p.stationaryXMinM,
  '--stationary-xmax-m', [string]`$p.stationaryXMaxM,
  '--rotor-xmin-m', [string]`$p.rotorXMinM,
  '--rotor-xmax-m', [string]`$p.rotorXMaxM,
  '--rotor-radius-m', [string]`$p.rotorRadiusM,
  '--tip-radius-m', [string]`$p.tipRadiusM,
  '--hub-radius-m', [string]`$p.hubRadiusM,
  '--radial-tol-m', [string]`$p.radialTolM,
  '--length-tol-m', [string]`$p.lengthTolM,
  '--hub-wall-tol-m', [string]`$p.hubWallTolM,
  '--blade-phase-deg', `$p.bladePhaseDeg,
  '--launch-timeout', [string]`$p.launchTimeoutSec,
  '--quiet'
)
if (`$p.export) { `$args += '--export' }
if (`$p.reopenExport) { `$args += '--reopen-export' }

`$start = Get-Date
`$proc = Start-Process -FilePath `$p.venvPy -ArgumentList `$args -WorkingDirectory `$p.remoteRunDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
`$timedOut = `$false
if (-not `$proc.WaitForExit([Math]::Max(120, [int]`$p.timeoutSec) * 1000)) {
  `$timedOut = `$true
  Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  `$proc.WaitForExit(10000) | Out-Null
}
`$proc.Refresh()
`$statusPath = Join-Path `$p.remoteRunDir 'named_selection_probe_status.json'
`$errorPath = Join-Path `$p.remoteRunDir 'named_selection_probe_error.txt'
`$stdoutText = if (Test-Path -LiteralPath `$stdout) { Get-Content -Raw -LiteralPath `$stdout } else { '' }
`$stderrText = if (Test-Path -LiteralPath `$stderr) { Get-Content -Raw -LiteralPath `$stderr } else { '' }
`$files = @()
foreach (`$file in Get-ChildItem -LiteralPath `$p.remoteRunDir -File -ErrorAction SilentlyContinue) {
  `$files += [ordered]@{ name = `$file.Name; path = `$file.FullName; bytes = `$file.Length; lastWriteTime = `$file.LastWriteTime.ToString('s') }
}
`$summary = [ordered]@{
  runId = `$p.runId
  success = (-not `$timedOut) -and (`$proc.ExitCode -eq 0) -and (Test-Path -LiteralPath `$statusPath)
  exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
  timedOut = `$timedOut
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  remoteRunDir = `$p.remoteRunDir
  remoteStep = `$p.remoteStep
  venvPy = `$p.venvPy
  statusPath = `$statusPath
  errorPath = `$errorPath
  files = `$files
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 80) -join "`n" } else { "" }
  stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 80) -join "`n" } else { "" }
}
`$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
if (Test-Path -LiteralPath `$archivePath) { Remove-Item -LiteralPath `$archivePath -Force }
`$archiveFiles = @(Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Where-Object { `$_.FullName -ne `$archivePath } | ForEach-Object { `$_.FullName })
if (`$archiveFiles.Count -gt 0) {
  Compress-Archive -LiteralPath `$archiveFiles -DestinationPath `$archivePath -Force
}
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_pyansys_named_selection_probe.ps1" | Out-Null

foreach ($name in @(
  "pyansys_named_selection_run_summary.json",
  "named_selection_probe_status.json",
  "named_selection_probe_error.txt",
  "pyansys_named_selection.stdout.txt",
  "pyansys_named_selection.stderr.txt",
  "pyansys_named_selection_artifacts.zip"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$archiveLocal = Join-Path $localRunDir "pyansys_named_selection_artifacts.zip"
if (Test-Path -LiteralPath $archiveLocal) {
  Expand-Archive -LiteralPath $archiveLocal -DestinationPath $localRunDir -Force
}

$summaryPath = Join-Path $localRunDir "pyansys_named_selection_run_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
