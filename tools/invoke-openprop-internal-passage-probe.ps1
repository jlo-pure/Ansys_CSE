param(
  [string]$CaseDataRemotePath = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\openprop_pyfluent_mrf_op0057_rootoverlap200_nonconf_g30_v150_it150_chunk25_cleanwalls_20260525_001\op_0057_mrf_smoke.cas.h5",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_mrf_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [string]$OperatingPoint = "outboard_15x23_29mph_1520rpm",
  [string]$OperatingPointConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\openprop-operating-points.json"),
  [double]$DiameterM = 0.381,
  [double]$OmegaRadS = 13.1930400151272,
  [string]$RotatingZone = "rotating_fluid-solid",
  [double[]]$PlaneX = @(-0.04, 0.0, 0.04),
  [int]$AngularBinCount = 12,
  [int]$ProcessorCount = 6,
  [int]$TimeoutSec = 600,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
$operatingPointName = ""
if (-not [string]::IsNullOrWhiteSpace($OperatingPoint)) {
  $op = Get-OpenPropOperatingPoint -OperatingPoint $OperatingPoint -ConfigPath $OperatingPointConfigPath
  $operatingPointName = [string]$op.Name
  if (-not $PSBoundParameters.ContainsKey("DiameterM")) { $DiameterM = [double]$op.diameterM }
  if (-not $PSBoundParameters.ContainsKey("OmegaRadS")) { $OmegaRadS = [double]$op.omegaRadS }
}

if (-not $RunId) {
  $RunId = "openprop_internal_passage_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_internal_passage_probe") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-internal-passage-probe.py"
if (-not (Test-Path -LiteralPath $localRunner)) {
  throw "Runner not found: $localRunner"
}

$preflight = @"
if (-not (Test-Path -LiteralPath '$CaseDataRemotePath')) { throw 'CaseDataRemotePath not found: $CaseDataRemotePath' }
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyFluent Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  caseDataRemotePath = $CaseDataRemotePath
  pyScript = (Join-Path $remoteRunDir "run-openprop-internal-passage-probe.py")
  productVersion = $ProductVersion
  operatingPointName = $operatingPointName
  diameterM = $DiameterM
  omegaRadS = $OmegaRadS
  rotatingZone = $RotatingZone
  planeX = @($PlaneX)
  angularBinCount = $AngularBinCount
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
`$stdout = Join-Path `$p.remoteRunDir 'openprop_internal_passage_probe.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_internal_passage_probe.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_internal_passage_probe_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_internal_passage_probe_summary.json'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--case-data', `$p.caseDataRemotePath,
  '--product-version', [string]`$p.productVersion,
  '--operating-point-name', [string]`$p.operatingPointName,
  '--processor-count', [string]`$p.processorCount,
  '--diameter-m', [string]`$p.diameterM,
  '--omega-rad-s', [string]`$p.omegaRadS,
  '--rotating-zone', [string]`$p.rotatingZone,
  '--angular-bin-count', [string]`$p.angularBinCount
)
foreach (`$x in @(`$p.planeX)) {
  `$args += @('--plane-x', [string]`$x)
}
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
    try {
      `$pythonSummary = Get-Content -Raw -LiteralPath `$pythonSummaryPath | ConvertFrom-Json
      `$exitCode = if ([bool]`$pythonSummary.success) { 0 } else { 1 }
    } catch {
      `$exitCode = 9998
    }
  } else {
    `$exitCode = 9998
  }
}
catch {
  `$exitCode = 9997
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  CaseData = `$p.caseDataRemotePath
  Python = `$p.venvPy
  PythonSummary = `$pythonSummaryPath
  PythonSummaryExists = Test-Path -LiteralPath `$pythonSummaryPath
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_internal_passage_probe.ps1" | Out-Null

foreach ($name in @(
  "openprop_internal_passage_probe_run_summary.json",
  "openprop_internal_passage_probe_summary.json",
  "openprop_internal_passage_probe_band_rows.csv",
  "openprop_internal_passage_probe_angular_rows.csv",
  "openprop_internal_passage_probe_surface_rows.csv",
  "openprop_internal_passage_probe.stdout.txt",
  "openprop_internal_passage_probe.stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_internal_passage_probe_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_internal_passage_probe_summary.json"
$runSummary = if (Test-Path -LiteralPath $runSummaryPath) { Get-Content -Raw -LiteralPath $runSummaryPath | ConvertFrom-Json } else { $null }
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

if ($runSummary -and $runSummary.Files) {
  foreach ($file in @($runSummary.Files)) {
    if ($file.Name -like "fluent-*.trn") {
      Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $file.Name) -LocalPath (Join-Path $localRunDir $file.Name) -Optional
    }
  }
}

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    RunSummary = $runSummary
    ProbeSummary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "Probe success: $($summary.success)"
  Write-Host "Source mode: $($summary.sourceMode)"
  Write-Host "Processor count: $($summary.processorCount)"
  Write-Host "Plane X values: $($summary.planeXM -join ', ')"
  if ($summary.preferredBand) {
    Write-Host "Preferred beta: $($summary.preferredBand.relativeFlowAngleBetaDeg)"
    Write-Host "Preferred min orthogonal quality: $($summary.preferredBand.orthogonalQualityMin)"
  }
}
