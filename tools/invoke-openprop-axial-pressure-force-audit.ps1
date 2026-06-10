param(
  [string]$CaseDataRemotePath = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_pitch23_native_wallfn_reke_fo_it400_monitored_20260529_001\op_0057_mrf_smoke.cas.h5",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_mrf_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [double]$DiameterM = 0.381,
  [double]$HubDiameterM = 0.1143,
  [string[]]$PropWall = @("rotating_fluid-solid:16"),
  [int]$AngularBinCount = 12,
  [int]$AxialBinCount = 8,
  [int]$ProcessorCount = 5,
  [int]$TimeoutSec = 900,
  [switch]$SkipMeshCheckAfterReadCaseData,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }
if ($ProcessorCount -lt 1) { throw "ProcessorCount must be positive." }
if ($ProcessorCount -gt 12) { throw "ProcessorCount must be <= 12 for shared CFD-host Fluent runs." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $RunId) {
  $RunId = "openprop_axial_pressure_force_audit_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_axial_pressure_force_audit") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-axial-pressure-force-audit.py"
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
  pyScript = (Join-Path $remoteRunDir "run-openprop-axial-pressure-force-audit.py")
  productVersion = $ProductVersion
  diameterM = $DiameterM
  hubDiameterM = $HubDiameterM
  propWall = @($PropWall)
  angularBinCount = $AngularBinCount
  axialBinCount = $AxialBinCount
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
  skipMeshCheckAfterReadCaseData = [bool]$SkipMeshCheckAfterReadCaseData
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'openprop_axial_pressure_force_audit.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_axial_pressure_force_audit.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_axial_pressure_force_audit_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_axial_pressure_force_audit_summary.json'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--case-data', `$p.caseDataRemotePath,
  '--product-version', [string]`$p.productVersion,
  '--processor-count', [string]`$p.processorCount,
  '--diameter-m', [string]`$p.diameterM,
  '--hub-diameter-m', [string]`$p.hubDiameterM,
  '--angular-bin-count', [string]`$p.angularBinCount,
  '--axial-bin-count', [string]`$p.axialBinCount
)
foreach (`$wall in @(`$p.propWall)) {
  if (`$wall) { `$args += @('--prop-wall', [string]`$wall) }
}
if ([bool]`$p.skipMeshCheckAfterReadCaseData) {
  `$args += @('--skip-mesh-check-after-read-case-data')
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
  Csv = Join-Path `$p.remoteRunDir 'openprop_axial_pressure_force_audit_rows.csv'
  CsvExists = Test-Path -LiteralPath (Join-Path `$p.remoteRunDir 'openprop_axial_pressure_force_audit_rows.csv')
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_axial_pressure_force_audit.ps1" | Out-Null

foreach ($name in @(
  "openprop_axial_pressure_force_audit_run_summary.json",
  "openprop_axial_pressure_force_audit_summary.json",
  "openprop_axial_pressure_force_audit_rows.csv",
  "openprop_axial_pressure_force_audit.stdout.txt",
  "openprop_axial_pressure_force_audit.stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_axial_pressure_force_audit_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_axial_pressure_force_audit_summary.json"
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
    AuditSummary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "Audit success: $($summary.success)"
  Write-Host "Processor count: $($summary.processorCount)"
  if ($summary.normalSignAndScale) {
    Write-Host "Area scale: $($summary.normalSignAndScale.reductionAreaToFieldNormalAreaScale)"
    Write-Host "Selected normal sign: $($summary.normalSignAndScale.selectedNormalSign)"
  }
  if ($summary.topAbsAxialPressureForceRows) {
    $top = @($summary.topAbsAxialPressureForceRows)[0]
    Write-Host "Top abs axial pressure-force row: $($top.rowType) $($top.name), FxScaled=$($top.pressureForceXScaledN)"
  }
}

if ($runSummary -and [int]$runSummary.ExitCode -ne 0) {
  exit ([int]$runSummary.ExitCode)
}
