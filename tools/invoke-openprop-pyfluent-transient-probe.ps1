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
  [double]$TimeStepSize = 0.002,
  [int]$TimeStepCount = 12,
  [int]$ChunkTimeSteps = 2,
  [int]$MaxIterPerStep = 10,
  [ValidateSet("auto", "full", "sector")]
  [string]$DomainTopology = "sector",
  [ValidateSet("relative-zero", "absolute-zero", "stationary", "skip")]
  [string]$PropWallMode = "relative-zero",
  [int]$ProcessorCount = 6,
  [int]$TimeoutSec = 1800,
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
  $RunId = "openprop_pyfluent_transient_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_transient_probe") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-pyfluent-transient-probe.py"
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
  pyScript = (Join-Path $remoteRunDir "run-openprop-pyfluent-transient-probe.py")
  productVersion = $ProductVersion
  operatingPointName = $operatingPointName
  diameterM = $DiameterM
  advanceRatio = $AdvanceRatio
  omegaRadS = $OmegaRadS
  rho = $Rho
  timeStepSize = $TimeStepSize
  timeStepCount = $TimeStepCount
  chunkTimeSteps = $ChunkTimeSteps
  maxIterPerStep = $MaxIterPerStep
  domainTopology = $DomainTopology
  propWallMode = $PropWallMode
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'openprop_transient_probe.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_transient_probe.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_transient_probe_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_transient_probe_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_transient_probe_artifacts.zip'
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
  '--chunk-time-steps', [string]`$p.chunkTimeSteps,
  '--max-iter-per-step', [string]`$p.maxIterPerStep,
  '--domain-topology', [string]`$p.domainTopology,
  '--prop-wall-mode', [string]`$p.propWallMode
)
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
  `$_.Exception.Message | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'openprop_transient_probe_archive_error.txt') -Encoding UTF8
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

$scriptName = "run_openprop_pyfluent_transient_probe.ps1"
try {
  Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName $scriptName | Out-Null
}
catch {
  Write-Warning $_
}

$filesToFetch = @(
  "openprop_transient_probe_run_summary.json",
  "openprop_pyfluent_transient_probe_summary.json",
  "openprop_transient_probe.stdout.txt",
  "openprop_transient_probe.stderr.txt",
  "openprop_pyfluent_transient_probe_artifacts.zip",
  "op_0057_transient_probe.cas.h5",
  "op_0057_transient_probe.dat.h5"
)
foreach ($name in $filesToFetch) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_transient_probe_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_pyfluent_transient_probe_summary.json"
$runSummary = if (Test-Path -LiteralPath $runSummaryPath) {
  Get-Content -LiteralPath $runSummaryPath -Raw | ConvertFrom-Json
} else {
  [pscustomobject]@{ ExitCode = 9988; TimedOut = $false; PythonSummaryExists = $false }
}

Write-Host "Local output dir: $localRunDir"
$runSummary | Format-List
if (Test-Path -LiteralPath $summaryPath) {
  $summary = Get-Content -LiteralPath $summaryPath -Raw | ConvertFrom-Json
  Write-Host "Transient probe success: $($summary.success)"
  Write-Host "Monitor samples: $(@($summary.monitorSamples).Count)"
  Write-Host "Sliding status: $($summary.slidingMeshStatus.reason)"
  if (@($summary.monitorSamples).Count -gt 0) {
    $last = @($summary.monitorSamples)[-1]
    Write-Host "Final sample: $($last.label) step=$($last.timeStep) flowTime=$($last.flowTimeS) rotationDeg=$($last.approxRotationDeg) Fx=$($last.force[0]) Mx=$($last.momentXNm)"
  }
  if ($PassThru) { return $summary }
} elseif ($PassThru) {
  return $runSummary
}

if ($runSummary.ExitCode -ne 0 -or $runSummary.TimedOut -or -not $runSummary.PythonSummaryExists) {
  exit 1
}
