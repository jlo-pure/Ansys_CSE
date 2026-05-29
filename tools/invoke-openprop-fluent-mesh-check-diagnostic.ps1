param(
  [string]$MeshRemotePath = "",
  [string]$CaseDataRemotePath = "",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_mesh_check_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [int]$ProcessorCount = 2,
  [int]$ElementCount = 0,
  [int]$ElementsPerCore = 60000,
  [int]$MaxProcessorCount = 12,
  [int]$CheckVerbosity = 2,
  [int]$TimeoutSec = 600,
  [switch]$NoImproveQuality,
  [switch]$RunRepairCommand,
  [switch]$RunPoorElementsReport,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ([string]::IsNullOrWhiteSpace($MeshRemotePath) -and [string]::IsNullOrWhiteSpace($CaseDataRemotePath)) {
  throw "Provide MeshRemotePath or CaseDataRemotePath."
}
if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }
if ($ElementCount -gt 0 -and -not $PSBoundParameters.ContainsKey("ProcessorCount")) {
  $ProcessorCount = Get-CfdRecommendedCoreCount -ElementCount $ElementCount -ElementsPerCore $ElementsPerCore -MaxCores $MaxProcessorCount
}
if ($ProcessorCount -lt 1) { throw "ProcessorCount must be positive." }
if ($ProcessorCount -gt $MaxProcessorCount) { throw "ProcessorCount must be <= $MaxProcessorCount for shared CFD-host Fluent runs." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $RunId) {
  $RunId = "openprop_fluent_mesh_check_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_fluent_mesh_check") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-fluent-mesh-check-diagnostic.py"
if (-not (Test-Path -LiteralPath $localRunner)) {
  throw "Runner not found: $localRunner"
}

$preflight = @"
if ('$CaseDataRemotePath') {
  if (-not (Test-Path -LiteralPath '$CaseDataRemotePath')) { throw 'CaseDataRemotePath not found: $CaseDataRemotePath' }
} elseif (-not (Test-Path -LiteralPath '$MeshRemotePath')) {
  throw 'MeshRemotePath not found: $MeshRemotePath'
}
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyFluent Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  meshRemotePath = $MeshRemotePath
  caseDataRemotePath = $CaseDataRemotePath
  pyScript = (Join-Path $remoteRunDir "run-openprop-fluent-mesh-check-diagnostic.py")
  productVersion = $ProductVersion
  processorCount = $ProcessorCount
  checkVerbosity = $CheckVerbosity
  timeoutSec = $TimeoutSec
  noImproveQuality = [bool]$NoImproveQuality
  runRepairCommand = [bool]$RunRepairCommand
  runPoorElementsReport = [bool]$RunPoorElementsReport
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'openprop_fluent_mesh_check.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_fluent_mesh_check.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_fluent_mesh_check_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_fluent_mesh_check_diagnostic_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'openprop_fluent_mesh_check_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--product-version', [string]`$p.productVersion,
  '--processor-count', [string]`$p.processorCount,
  '--check-verbosity', [string]`$p.checkVerbosity
)
if ([string]`$p.caseDataRemotePath) {
  `$args += @('--case-data', [string]`$p.caseDataRemotePath)
} else {
  `$args += @('--mesh', [string]`$p.meshRemotePath)
}
if ([bool]`$p.noImproveQuality) {
  `$args += @('--no-improve-quality')
}
if ([bool]`$p.runRepairCommand) {
  `$args += @('--run-repair-command')
}
if ([bool]`$p.runPoorElementsReport) {
  `$args += @('--run-poor-elements-report')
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
    `$archiveErrorPath = Join-Path `$p.remoteRunDir 'openprop_fluent_mesh_check_archive_error.txt'
    `$_.Exception.ToString() | Set-Content -LiteralPath `$archiveErrorPath -Encoding ASCII
  }
}
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  Mesh = `$p.meshRemotePath
  CaseData = `$p.caseDataRemotePath
  Python = `$p.venvPy
  PythonSummary = `$pythonSummaryPath
  PythonSummaryExists = Test-Path -LiteralPath `$pythonSummaryPath
  Archive = `$archivePath
  ArchiveExists = Test-Path -LiteralPath `$archivePath
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_fluent_mesh_check.ps1" | Out-Null

foreach ($name in @(
  "openprop_fluent_mesh_check_run_summary.json",
  "openprop_fluent_mesh_check_diagnostic_summary.json",
  "openprop_fluent_mesh_check.stdout.txt",
  "openprop_fluent_mesh_check.stderr.txt",
  "openprop_fluent_mesh_check_archive_error.txt",
  "openprop_fluent_mesh_check_artifacts.zip"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_fluent_mesh_check_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_fluent_mesh_check_diagnostic_summary.json"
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
    DiagnosticSummary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "Diagnostic success: $($summary.success)"
  Write-Host "Source mode: $($summary.sourceMode)"
  Write-Host "Processor count: $($summary.processorCount)"
  Write-Host "Tiny-face warning: $($summary.meshCheckEvidence.tinyFaceWarning)"
  Write-Host "Min face area m2: $($summary.meshCheckEvidence.minFaceAreaM2)"
  Write-Host "Errors: $(@($summary.errors) -join ', ')"
}

if ($runSummary -and [int]$runSummary.ExitCode -ne 0) {
  exit ([int]$runSummary.ExitCode)
}
