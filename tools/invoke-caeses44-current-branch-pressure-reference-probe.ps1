param(
  [string]$CaseDataRemotePath = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_installed_mrf_init_fluidonly_20260603_001\op_0057_mrf_smoke.cas.h5",
  [string]$SourceSummaryLocalPath = "C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_installed_mrf_init_fluidonly_20260603_001\openprop_pyfluent_mrf_summary.json",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_postprocess_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [int]$ProcessorCount = 8,
  [int]$TimeoutSec = 2400,
  [switch]$SkipBoundaryFieldData,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }
if ($ProcessorCount -lt 1 -or $ProcessorCount -gt 12) { throw "ProcessorCount must be between 1 and 12." }
if (-not (Test-Path -LiteralPath $SourceSummaryLocalPath)) { throw "SourceSummaryLocalPath not found: $SourceSummaryLocalPath" }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $RunId) {
  $RunId = "caeses44_current_branch_pressure_reference_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_pyfluent_pressure_probe") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-caeses44-current-branch-pressure-reference-probe.py"
if (-not (Test-Path -LiteralPath $localRunner)) { throw "Runner not found: $localRunner" }

$preflight = @"
if (-not (Test-Path -LiteralPath '$CaseDataRemotePath')) { throw 'CaseDataRemotePath not found: $CaseDataRemotePath' }
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyFluent Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $SourceSummaryLocalPath -RemoteDirectory $remoteRunDir

$remoteRunner = Join-Path $remoteRunDir "run-caeses44-current-branch-pressure-reference-probe.py"
$remoteSourceSummary = Join-Path $remoteRunDir (Split-Path -Leaf $SourceSummaryLocalPath)
$summaryName = "caeses44_pressure_reference_probe_summary.json"
$boundaryCsvName = "caeses44_pressure_reference_boundary_pressure.csv"
$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  caseDataRemotePath = $CaseDataRemotePath
  pyScript = $remoteRunner
  sourceSummary = $remoteSourceSummary
  summaryName = $summaryName
  productVersion = $ProductVersion
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
  skipBoundaryFieldData = [bool]$SkipBoundaryFieldData
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'pressure_reference_probe.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'pressure_reference_probe.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'pressure_reference_probe_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir `$p.summaryName
`$archivePath = Join-Path `$p.remoteRunDir 'pressure_reference_probe_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--case-data', `$p.caseDataRemotePath,
  '--source-summary', `$p.sourceSummary,
  '--summary-name', `$p.summaryName,
  '--product-version', [string]`$p.productVersion,
  '--processor-count', [string]`$p.processorCount
)
if ([bool]`$p.skipBoundaryFieldData) { `$args += @('--skip-boundary-field-data') }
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
`$files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
`$runSummary = [ordered]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [Math]::Round(`$duration, 2)
  RemoteRunDir = `$p.remoteRunDir
  CaseDataRemotePath = `$p.caseDataRemotePath
  PythonSummary = `$pythonSummaryPath
  PythonSummaryExists = (Test-Path -LiteralPath `$pythonSummaryPath)
  BoundaryCsv = (Join-Path `$p.remoteRunDir '$boundaryCsvName')
  BoundaryCsvExists = (Test-Path -LiteralPath (Join-Path `$p.remoteRunDir '$boundaryCsvName'))
  Stdout = `$stdout
  Stderr = `$stderr
  Archive = `$archivePath
  Files = `$files
}
`$runSummary | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath `$runSummaryPath -Encoding UTF8
if (Test-Path -LiteralPath `$archivePath) { Remove-Item -LiteralPath `$archivePath -Force -ErrorAction SilentlyContinue }
try {
  `$archiveInputs = Get-ChildItem -LiteralPath `$p.remoteRunDir -File |
    Where-Object { `$_.Name -notmatch '^(fluent-|cleanup-|server-)' -and `$_.Extension -notin @('.trn', '.log') } |
    Select-Object -ExpandProperty FullName
  if (`$archiveInputs.Count -gt 0) {
    Compress-Archive -Path `$archiveInputs -DestinationPath `$archivePath -Force
  }
} catch {
  Write-Warning ("Pressure probe archive skipped: " + `$_.Exception.Message)
}
`$runSummary | ConvertTo-Json -Depth 10
exit 0
"@

$remoteOutput = Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_pressure_reference_probe.ps1"
$remoteRunSummary = ($remoteOutput -join "`n") | ConvertFrom-Json

$copyMap = @(
  @{ Remote = (Join-Path $remoteRunDir "pressure_reference_probe_run_summary.json"); Local = (Join-Path $localRunDir "pressure_reference_probe_run_summary.json"); Optional = $false },
  @{ Remote = (Join-Path $remoteRunDir $summaryName); Local = (Join-Path $localRunDir $summaryName); Optional = $true },
  @{ Remote = (Join-Path $remoteRunDir $boundaryCsvName); Local = (Join-Path $localRunDir $boundaryCsvName); Optional = $true },
  @{ Remote = (Join-Path $remoteRunDir "pressure_reference_probe.stdout.txt"); Local = (Join-Path $localRunDir "pressure_reference_probe.stdout.txt"); Optional = $true },
  @{ Remote = (Join-Path $remoteRunDir "pressure_reference_probe.stderr.txt"); Local = (Join-Path $localRunDir "pressure_reference_probe.stderr.txt"); Optional = $true },
  @{ Remote = (Join-Path $remoteRunDir "pressure_reference_probe_artifacts.zip"); Local = (Join-Path $localRunDir "pressure_reference_probe_artifacts.zip"); Optional = $true }
)
foreach ($item in $copyMap) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath $item.Remote -LocalPath $item.Local -Optional:([bool]$item.Optional)
}

$result = [pscustomobject]@{
  Status = if ([int]$remoteRunSummary.ExitCode -eq 0) { "PRESSURE_REFERENCE_PROBE_PASS" } elseif ([bool]$remoteRunSummary.TimedOut) { "PRESSURE_REFERENCE_PROBE_TIMEOUT" } else { "PRESSURE_REFERENCE_PROBE_FAILED" }
  ExitCode = [int]$remoteRunSummary.ExitCode
  TimedOut = [bool]$remoteRunSummary.TimedOut
  DurationSec = [double]$remoteRunSummary.DurationSec
  LocalRunDir = $localRunDir
  SummaryPath = (Join-Path $localRunDir $summaryName)
  BoundaryCsvPath = (Join-Path $localRunDir $boundaryCsvName)
  RunSummaryPath = (Join-Path $localRunDir "pressure_reference_probe_run_summary.json")
}
if ($PassThru) {
  $result
} else {
  $result | Format-List
}
