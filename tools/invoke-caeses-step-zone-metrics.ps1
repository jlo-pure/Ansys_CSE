param(
  [string]$CaseRemotePath = "",
  [string]$StepRemotePath = "C:\Users\ohara\codex_cse_runs\caeses_propeller_step_probe\caeses44_15x23p_step_export_syntax_probe_20260527_024022\exportStep\propeller\manual_results\baseline\input\final_exportStep.step",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_step_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [int]$ProcessorCount = 6,
  [int]$TimeoutSec = 600,
  [double]$TargetRadiusMm = 190.5,
  [double]$TargetHubRadiusMm = 57.15,
  [string]$SurfaceFilter = "s02_solid_final",
  [string]$LengthUnit = "mm",
  [double]$SurfaceMaxSize = 8.0,
  [double]$SurfaceMinSize = 0.8,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($ProcessorCount -lt 1) { throw "ProcessorCount must be positive." }
if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot

if (-not $RunId) {
  $RunId = "caeses_step_zone_metrics_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "caeses_step_zone_metrics") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-caeses-step-zone-metrics.py"
if (-not (Test-Path -LiteralPath $localRunner)) {
  throw "Runner not found: $localRunner"
}

$preflight = @"
if ([string]::IsNullOrWhiteSpace('$CaseRemotePath') -and [string]::IsNullOrWhiteSpace('$StepRemotePath')) { throw 'Either CaseRemotePath or StepRemotePath is required.' }
if (-not [string]::IsNullOrWhiteSpace('$CaseRemotePath') -and -not (Test-Path -LiteralPath '$CaseRemotePath')) { throw 'CaseRemotePath not found: $CaseRemotePath' }
if (-not [string]::IsNullOrWhiteSpace('$StepRemotePath') -and -not (Test-Path -LiteralPath '$StepRemotePath')) { throw 'StepRemotePath not found: $StepRemotePath' }
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyFluent Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  caseRemotePath = $CaseRemotePath
  stepRemotePath = $StepRemotePath
  pyScript = (Join-Path $remoteRunDir "run-caeses-step-zone-metrics.py")
  productVersion = $ProductVersion
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
  targetRadiusMm = $TargetRadiusMm
  targetHubRadiusMm = $TargetHubRadiusMm
  surfaceFilter = $SurfaceFilter
  lengthUnit = $LengthUnit
  surfaceMaxSize = $SurfaceMaxSize
  surfaceMinSize = $SurfaceMinSize
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'caeses_step_zone_metrics.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'caeses_step_zone_metrics.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'caeses_step_zone_metrics_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'caeses_step_zone_metrics_summary.json'
`$csvPath = Join-Path `$p.remoteRunDir 'caeses_step_zone_metrics.csv'
`$archivePath = Join-Path `$p.remoteRunDir 'caeses_step_zone_metrics_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--product-version', [string]`$p.productVersion,
  '--processor-count', [string]`$p.processorCount,
  '--target-radius-mm', [string]`$p.targetRadiusMm,
  '--target-hub-radius-mm', [string]`$p.targetHubRadiusMm,
  '--surface-filter', [string]`$p.surfaceFilter,
  '--length-unit', [string]`$p.lengthUnit,
  '--surface-max-size', [string]`$p.surfaceMaxSize,
  '--surface-min-size', [string]`$p.surfaceMinSize
)
if (-not [string]::IsNullOrWhiteSpace([string]`$p.caseRemotePath)) {
  `$args += @('--case', [string]`$p.caseRemotePath)
}
if (-not [string]::IsNullOrWhiteSpace([string]`$p.stepRemotePath)) {
  `$args += @('--step', [string]`$p.stepRemotePath)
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
`$filesForArchive = @(Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Where-Object {
  `$_.FullName -ne `$archivePath -and
    `$_.Name -notlike 'cleanup-fluent-*.bat' -and
    `$_.Extension -ne '.trn'
})
if (`$filesForArchive.Count -gt 0) {
  try {
    `$existingArchiveFiles = @(`$filesForArchive | Where-Object { Test-Path -LiteralPath `$_.FullName } | ForEach-Object { `$_.FullName })
    if (`$existingArchiveFiles.Count -gt 0) {
      Compress-Archive -LiteralPath `$existingArchiveFiles -DestinationPath `$archivePath -Force
    }
  } catch {
    `$archiveErrorPath = Join-Path `$p.remoteRunDir 'caeses_step_zone_metrics_archive_error.txt'
    `$_.Exception.ToString() | Set-Content -LiteralPath `$archiveErrorPath -Encoding ASCII
  }
}
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  Case = `$p.caseRemotePath
  Step = `$p.stepRemotePath
  Python = `$p.venvPy
  PythonSummary = `$pythonSummaryPath
  PythonSummaryExists = Test-Path -LiteralPath `$pythonSummaryPath
  Csv = `$csvPath
  CsvExists = Test-Path -LiteralPath `$csvPath
  Archive = `$archivePath
  ArchiveExists = Test-Path -LiteralPath `$archivePath
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses_step_zone_metrics.ps1" | Out-Null

foreach ($name in @(
  "caeses_step_zone_metrics_run_summary.json",
  "caeses_step_zone_metrics_summary.json",
  "caeses_step_zone_metrics.csv",
  "caeses_step_zone_metrics.stdout.txt",
  "caeses_step_zone_metrics.stderr.txt",
  "caeses_step_zone_metrics_archive_error.txt",
  "caeses_step_zone_metrics_artifacts.zip"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "caeses_step_zone_metrics_run_summary.json"
$summaryPath = Join-Path $localRunDir "caeses_step_zone_metrics_summary.json"
$csvPath = Join-Path $localRunDir "caeses_step_zone_metrics.csv"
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
    ZoneSummary = $summary
    CsvPath = $csvPath
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "Probe success: $($summary.success)"
  Write-Host "Detected unit: $($summary.detectedCoordinateUnit)"
  Write-Host "Label gate: $($summary.labelGate | ConvertTo-Json -Compress)"
  Write-Host "Classifications: $($summary.classifications | ConvertTo-Json -Compress)"
  Write-Host "Errors: $(@($summary.errors) -join ', ')"
}

if ($runSummary -and [int]$runSummary.ExitCode -ne 0) {
  exit ([int]$runSummary.ExitCode)
}
