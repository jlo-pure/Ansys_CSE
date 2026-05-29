param(
  [string]$CaseDataRemotePath,
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_mrf_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [string]$OperatingPoint = "outboard_15x23_29mph_1520rpm",
  [string]$OperatingPointConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\openprop-operating-points.json"),
  [double]$DiameterM = 0.381,
  [double]$AdvanceRatio = 1.25,
  [double]$OmegaRadS = 13.1930400151272,
  [double]$Rho = 998.2,
  [double]$TimeStepSize = 0.001,
  [int]$TimeStepCount = 2,
  [double]$InitialFlowTimeS = 0.0,
  [int]$InitialTimeStepCount = 0,
  [int]$SampleEverySteps = 1,
  [int]$CheckpointEverySteps = 0,
  [int]$MaxIterPerStep = 5,
  [ValidateSet("first-order", "second-order", "bounded-second-order")]
  [string]$TransientScheme = "first-order",
  [ValidateSet("auto", "full", "sector")]
  [string]$DomainTopology = "sector",
  [int]$ProcessorCount = 6,
  [int]$TimeoutSec = 1200,
  [switch]$SkipIterate,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if (-not $CaseDataRemotePath) { throw "CaseDataRemotePath is required." }
if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
$operatingPointName = ""
if (-not [string]::IsNullOrWhiteSpace($OperatingPoint)) {
  $op = Get-OpenPropOperatingPoint -OperatingPoint $OperatingPoint -ConfigPath $OperatingPointConfigPath
  $operatingPointName = [string]$op.Name
  if (-not $PSBoundParameters.ContainsKey("DiameterM")) { $DiameterM = [double]$op.diameterM }
  if (-not $PSBoundParameters.ContainsKey("AdvanceRatio")) { $AdvanceRatio = [double]$op.advanceRatio }
  if (-not $PSBoundParameters.ContainsKey("OmegaRadS")) { $OmegaRadS = [double]$op.omegaRadS }
  if (-not $PSBoundParameters.ContainsKey("Rho") -and ($op.PSObject.Properties.Name -contains "rho")) { $Rho = [double]$op.rho }
}

if (-not $RunId) {
  $RunId = "openprop_sliding_mesh_feasibility_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_sliding_mesh_feasibility") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-sliding-mesh-feasibility.py"
$localMrfHelper = Join-Path $repoRoot "tools\run-openprop-pyfluent-mrf-smoke.py"
foreach ($path in @($localRunner, $localMrfHelper)) {
  if (-not (Test-Path -LiteralPath $path)) {
    throw "Required runner/helper not found: $path"
  }
}

$preflight = @"
if (-not (Test-Path -LiteralPath '$CaseDataRemotePath')) { throw 'CaseDataRemotePath not found: $CaseDataRemotePath' }
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyFluent Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localMrfHelper -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  caseDataRemotePath = $CaseDataRemotePath
  pyScript = (Join-Path $remoteRunDir "run-openprop-sliding-mesh-feasibility.py")
  productVersion = $ProductVersion
  operatingPointName = $operatingPointName
  diameterM = $DiameterM
  advanceRatio = $AdvanceRatio
  omegaRadS = $OmegaRadS
  rho = $Rho
  timeStepSize = $TimeStepSize
  timeStepCount = $TimeStepCount
  initialFlowTimeS = $InitialFlowTimeS
  initialTimeStepCount = $InitialTimeStepCount
  sampleEverySteps = $SampleEverySteps
  checkpointEverySteps = $CheckpointEverySteps
  maxIterPerStep = $MaxIterPerStep
  transientScheme = $TransientScheme
  domainTopology = $DomainTopology
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
  skipIterate = [bool]$SkipIterate
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'openprop_sliding_mesh_feasibility.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_sliding_mesh_feasibility.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_sliding_mesh_feasibility_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_sliding_mesh_feasibility_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'openprop_sliding_mesh_feasibility_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--case-data', `$p.caseDataRemotePath,
  '--product-version', [string]`$p.productVersion,
  '--operating-point-name', [string]`$p.operatingPointName,
  '--processor-count', [string]`$p.processorCount,
  '--diameter-m', [string]`$p.diameterM,
  '--advance-ratio', [string]`$p.advanceRatio,
  '--omega-rad-s', [string]`$p.omegaRadS,
  '--rho', [string]`$p.rho,
  '--time-step-size', [string]`$p.timeStepSize,
  '--time-step-count', [string]`$p.timeStepCount,
  '--initial-flow-time-s', [string]`$p.initialFlowTimeS,
  '--initial-time-step-count', [string]`$p.initialTimeStepCount,
  '--sample-every-steps', [string]`$p.sampleEverySteps,
  '--checkpoint-every-steps', [string]`$p.checkpointEverySteps,
  '--max-iter-per-step', [string]`$p.maxIterPerStep,
  '--transient-scheme', [string]`$p.transientScheme,
  '--domain-topology', [string]`$p.domainTopology
)
if (`$p.skipIterate) { `$args += '--skip-iterate' }
function ConvertTo-QuotedArgument([object]`$Value) {
  `$text = [string]`$Value
  return '"' + (`$text -replace '"', '\"') + '"'
}
`$argumentLine = (`$args | ForEach-Object { ConvertTo-QuotedArgument `$_ }) -join ' '
`$start = Get-Date
`$timedOut = `$false
`$exitCode = 0
try {
  `$proc = Start-Process -FilePath `$p.venvPy -ArgumentList `$argumentLine -WorkingDirectory `$p.remoteRunDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
  if (-not `$proc.WaitForExit([Math]::Max(1, [int]`$p.timeoutSec) * 1000)) {
    `$timedOut = `$true
    try { Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue } catch {}
    `$proc.WaitForExit(10000) | Out-Null
  }
  `$proc.Refresh()
  if (`$timedOut) {
    `$exitCode = 9999
  } elseif (`$null -ne `$proc.ExitCode) {
    `$exitCode = [int]`$proc.ExitCode
  } elseif (Test-Path -LiteralPath `$pythonSummaryPath) {
    `$summary = Get-Content -LiteralPath `$pythonSummaryPath -Raw | ConvertFrom-Json
    `$exitCode = if (`$summary.success) { 0 } else { 1 }
  } else {
    `$exitCode = 9988
  }
}
catch {
  `$exitCode = 9977
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding UTF8
}
`$duration = [Math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
`$files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
try {
  Compress-Archive -Path (Join-Path `$p.remoteRunDir '*') -DestinationPath `$archivePath -Force
}
catch {
  `$_.Exception.Message | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'openprop_sliding_mesh_feasibility_archive_error.txt') -Encoding UTF8
}
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = `$duration
  RemoteRunDir = `$p.remoteRunDir
  CaseData = `$p.caseDataRemotePath
  Python = `$p.venvPy
  PythonSummary = `$pythonSummaryPath
  PythonSummaryExists = Test-Path -LiteralPath `$pythonSummaryPath
  Archive = `$archivePath
  ArchiveExists = Test-Path -LiteralPath `$archivePath
  Stdout = `$stdout
  Stderr = `$stderr
  Files = `$files
} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
exit `$exitCode
"@

$scriptName = "run_openprop_sliding_mesh_feasibility.ps1"
try {
  Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName $scriptName | Out-Null
}
catch {
  Write-Warning $_
}

$filesToFetch = @(
  "openprop_sliding_mesh_feasibility_run_summary.json",
  "openprop_sliding_mesh_feasibility_summary.json",
  "openprop_sliding_mesh_feasibility.stdout.txt",
  "openprop_sliding_mesh_feasibility.stderr.txt",
  "openprop_sliding_mesh_feasibility_artifacts.zip",
  "op_0057_sliding_mesh_feasibility.cas.h5",
  "op_0057_sliding_mesh_feasibility.dat.h5"
)
foreach ($name in $filesToFetch) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_sliding_mesh_feasibility_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_sliding_mesh_feasibility_summary.json"
$runSummary = if (Test-Path -LiteralPath $runSummaryPath) {
  Get-Content -LiteralPath $runSummaryPath -Raw | ConvertFrom-Json
} else {
  [pscustomobject]@{ ExitCode = 9988; TimedOut = $false; PythonSummaryExists = $false }
}

Write-Host "Local output dir: $localRunDir"
$runSummary | Format-List
if (Test-Path -LiteralPath $summaryPath) {
  $summary = Get-Content -LiteralPath $summaryPath -Raw | ConvertFrom-Json
  Write-Host "Sliding feasibility success: $($summary.success)"
  Write-Host "Configuration accepted: $($summary.slidingMeshStatus.configurationAccepted)"
  Write-Host "Sliding reason: $($summary.slidingMeshStatus.reason)"
  Write-Host "Monitor samples: $(@($summary.monitorSamples).Count)"
  if (@($summary.monitorSamples).Count -gt 0) {
    $last = @($summary.monitorSamples)[-1]
    $displayStep = if ($null -ne $last.cumulativeTimeStep) { $last.cumulativeTimeStep } else { $last.timeStep }
    $displayFlowTime = if ($null -ne $last.cumulativeFlowTimeS) { $last.cumulativeFlowTimeS } else { $last.flowTimeS }
    $displayRotation = if ($null -ne $last.cumulativeApproxRotationDeg) { $last.cumulativeApproxRotationDeg } else { $last.approxRotationDeg }
    Write-Host "Final sample: $($last.label) localStep=$($last.timeStep) cumulativeStep=$displayStep cumulativeFlowTime=$displayFlowTime cumulativeRotationDeg=$displayRotation Fx=$($last.force[0]) Mx=$($last.momentXNm)"
  }
  if ($PassThru) { return $summary }
} elseif ($PassThru) {
  return $runSummary
}

if ($runSummary.ExitCode -ne 0 -or $runSummary.TimedOut -or -not $runSummary.PythonSummaryExists) {
  exit 1
}
