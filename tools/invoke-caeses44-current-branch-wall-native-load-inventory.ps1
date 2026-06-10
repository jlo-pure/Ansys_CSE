param(
  [string]$CaseDataRemotePath = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_20260604_001\op_0057_mrf_smoke.cas.h5",
  [string]$SourcePressureSummaryLocalPath = "C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_pressure_reference_probe_lowomega_growth_20260604_001\caeses44_pressure_reference_probe_summary.json",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_postprocess_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [string[]]$IncludeToken = @("rotating_fluid-solid:1-stationary_fluid-solid_", "rotating_fluid-solid-stationary_fluid-solid_3"),
  [string[]]$ExcludeToken = @(),
  [int]$ProcessorCount = 8,
  [int]$TimeoutSec = 1800,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }
if ($ProcessorCount -lt 1 -or $ProcessorCount -gt 12) { throw "ProcessorCount must be between 1 and 12." }
if (-not (Test-Path -LiteralPath $SourcePressureSummaryLocalPath)) { throw "SourcePressureSummaryLocalPath not found: $SourcePressureSummaryLocalPath" }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $RunId) {
  $RunId = "caeses44_current_branch_wall_native_load_inventory_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_wall_native_load_inventory") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-caeses44-current-branch-wall-native-load-inventory.py"
if (-not (Test-Path -LiteralPath $localRunner)) { throw "Runner not found: $localRunner" }

$preflight = @"
if (-not (Test-Path -LiteralPath '$CaseDataRemotePath')) { throw 'CaseDataRemotePath not found: $CaseDataRemotePath' }
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyFluent Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $SourcePressureSummaryLocalPath -RemoteDirectory $remoteRunDir

$remoteRunner = Join-Path $remoteRunDir "run-caeses44-current-branch-wall-native-load-inventory.py"
$remoteSourceSummary = Join-Path $remoteRunDir (Split-Path -Leaf $SourcePressureSummaryLocalPath)
$summaryName = "caeses44_wall_native_load_inventory_summary.json"
$csvName = "caeses44_wall_native_load_inventory_rows.csv"
$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  caseDataRemotePath = $CaseDataRemotePath
  pyScript = $remoteRunner
  sourcePressureSummary = $remoteSourceSummary
  summaryName = $summaryName
  csvName = $csvName
  productVersion = $ProductVersion
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
  includeToken = @($IncludeToken)
  excludeToken = @($ExcludeToken)
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'wall_native_load_inventory.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'wall_native_load_inventory.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'wall_native_load_inventory_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir `$p.summaryName
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--case-data', `$p.caseDataRemotePath,
  '--source-pressure-summary', `$p.sourcePressureSummary,
  '--summary-name', `$p.summaryName,
  '--csv-name', `$p.csvName,
  '--product-version', [string]`$p.productVersion,
  '--processor-count', [string]`$p.processorCount
)
foreach (`$token in @(`$p.includeToken)) {
  if (`$token) { `$args += @('--include-token', [string]`$token) }
}
foreach (`$token in @(`$p.excludeToken)) {
  if (`$token) { `$args += @('--exclude-token', [string]`$token) }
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
    `$exitCode = 9997
  }
} catch {
  `$exitCode = 9996
  Set-Content -LiteralPath `$stderr -Value (`$_ | Out-String) -Encoding UTF8
}
`$duration = ((Get-Date) - `$start).TotalSeconds
[ordered]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [Math]::Round(`$duration, 2)
  RemoteRunDir = `$p.remoteRunDir
  CaseDataRemotePath = `$p.caseDataRemotePath
  PythonSummary = `$pythonSummaryPath
  PythonSummaryExists = (Test-Path -LiteralPath `$pythonSummaryPath)
  Csv = (Join-Path `$p.remoteRunDir `$p.csvName)
  CsvExists = (Test-Path -LiteralPath (Join-Path `$p.remoteRunDir `$p.csvName))
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath `$runSummaryPath -Encoding UTF8
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_wall_native_load_inventory.ps1" | Out-Null

foreach ($name in @(
  "wall_native_load_inventory_run_summary.json",
  $summaryName,
  $csvName,
  "wall_native_load_inventory.stdout.txt",
  "wall_native_load_inventory.stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "wall_native_load_inventory_run_summary.json"
$summaryPath = Join-Path $localRunDir $summaryName
$runSummary = if (Test-Path -LiteralPath $runSummaryPath) { Get-Content -Raw -LiteralPath $runSummaryPath | ConvertFrom-Json } else { $null }
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

$result = [pscustomobject]@{
  Status = if ($runSummary -and [int]$runSummary.ExitCode -eq 0) { "WALL_NATIVE_LOAD_INVENTORY_PASS" } elseif ($runSummary -and [bool]$runSummary.TimedOut) { "WALL_NATIVE_LOAD_INVENTORY_TIMEOUT" } else { "WALL_NATIVE_LOAD_INVENTORY_FAILED" }
  ExitCode = if ($runSummary) { [int]$runSummary.ExitCode } else { -1 }
  TimedOut = if ($runSummary) { [bool]$runSummary.TimedOut } else { $false }
  DurationSec = if ($runSummary) { [double]$runSummary.DurationSec } else { 0.0 }
  LocalRunDir = $localRunDir
  SummaryPath = $summaryPath
  CsvPath = (Join-Path $localRunDir $csvName)
  SelectedWallCount = if ($summary) { $summary.selectedWallCount } else { $null }
}
if ($PassThru) {
  $result
} else {
  $result | Format-List
}
