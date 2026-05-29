param(
  [string]$CaseDataRemotePath = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\openprop_pyfluent_mrf_op0057_sector_periodic120_restart150_chunk25_20260523_2220\op_0057_mrf_smoke.cas.h5",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_mrf_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [int]$ProcessorCount = 6,
  [int]$TimeoutSec = 900,
  [string]$WallSurface = "rotating_fluid-solid:1",
  [string]$PlanStem = "OPENPROP_OP0057_SECTOR_WALL_ISOLATION_PROBE_20260524",
  [double]$SectorAngleDeg = 120.0,
  [double]$PropRadiusM = 0.1905,
  [double]$HubRadiusM = 0.05715,
  [double]$RotorRadiusM = 0.24765,
  [double]$OpenPropExpectedTorqueNm = 2.0831950809779127,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($ProcessorCount -lt 1) { throw "ProcessorCount must be positive." }
if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot

if (-not $RunId) {
  $RunId = "openprop_sector_wall_isolation_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_sector_wall_isolation_probe") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-sector-wall-isolation-probe.py"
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
  pyScript = (Join-Path $remoteRunDir "run-openprop-sector-wall-isolation-probe.py")
  productVersion = $ProductVersion
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
  wallSurface = $WallSurface
  sectorAngleDeg = $SectorAngleDeg
  propRadiusM = $PropRadiusM
  hubRadiusM = $HubRadiusM
  rotorRadiusM = $RotorRadiusM
  openPropExpectedTorqueNm = $OpenPropExpectedTorqueNm
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--case-data', `$p.caseDataRemotePath,
  '--product-version', [string]`$p.productVersion,
  '--processor-count', [string]`$p.processorCount,
  '--wall-surface', [string]`$p.wallSurface,
  '--sector-angle-deg', [string]`$p.sectorAngleDeg,
  '--prop-radius-m', [string]`$p.propRadiusM,
  '--hub-radius-m', [string]`$p.hubRadiusM,
  '--rotor-radius-m', [string]`$p.rotorRadiusM,
  '--openprop-expected-torque-nm', [string]`$p.openPropExpectedTorqueNm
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
    `$archiveErrorPath = Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe_archive_error.txt'
    `$_.Exception.ToString() | Set-Content -LiteralPath `$archiveErrorPath -Encoding ASCII
  }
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
  Csv = Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe.csv'
  CsvExists = Test-Path -LiteralPath (Join-Path `$p.remoteRunDir 'openprop_sector_wall_isolation_probe.csv')
  Archive = `$archivePath
  ArchiveExists = Test-Path -LiteralPath `$archivePath
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_sector_wall_isolation_probe.ps1" | Out-Null

foreach ($name in @(
  "openprop_sector_wall_isolation_probe_run_summary.json",
  "openprop_sector_wall_isolation_probe_summary.json",
  "openprop_sector_wall_isolation_probe.csv",
  "openprop_sector_wall_isolation_probe.stdout.txt",
  "openprop_sector_wall_isolation_probe.stderr.txt",
  "openprop_sector_wall_isolation_probe_archive_error.txt",
  "openprop_sector_wall_isolation_probe_artifacts.zip"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_sector_wall_isolation_probe_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_sector_wall_isolation_probe_summary.json"
$csvPath = Join-Path $localRunDir "openprop_sector_wall_isolation_probe.csv"
$runSummary = if (Test-Path -LiteralPath $runSummaryPath) { Get-Content -Raw -LiteralPath $runSummaryPath | ConvertFrom-Json } else { $null }
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

if ($runSummary -and $runSummary.Files) {
  foreach ($file in @($runSummary.Files)) {
    if ($file.Name -like "fluent-*.trn") {
      Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $file.Name) -LocalPath (Join-Path $localRunDir $file.Name) -Optional
    }
  }
}

$safePlanStem = $PlanStem -replace '[^A-Za-z0-9_.-]', '_'
$planJson = Join-Path $repoRoot ("plans\{0}.json" -f $safePlanStem)
$planCsv = Join-Path $repoRoot ("plans\{0}.csv" -f $safePlanStem)
if (Test-Path -LiteralPath $summaryPath) { Copy-Item -LiteralPath $summaryPath -Destination $planJson -Force }
if (Test-Path -LiteralPath $csvPath) { Copy-Item -LiteralPath $csvPath -Destination $planCsv -Force }

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    RunSummary = $runSummary
    ProbeSummary = $summary
    PlanJson = $planJson
    PlanCsv = $planCsv
  }
}

Write-Host "Local output dir: $localRunDir"
Write-Host "Plan JSON: $planJson"
Write-Host "Plan CSV: $planCsv"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "Probe success: $($summary.success)"
  Write-Host "Processor count: $($summary.processorCount)"
  Write-Host "Wall surface: $($summary.selectedWallSurface)"
  Write-Host "Diagnostics: $($summary.diagnostics | ConvertTo-Json -Compress)"
  Write-Host "Errors: $(@($summary.errors) -join ', ')"
}

if ($runSummary -and [int]$runSummary.ExitCode -ne 0) {
  exit ([int]$runSummary.ExitCode)
}
