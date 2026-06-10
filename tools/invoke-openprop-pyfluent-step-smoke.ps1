param(
  [string]$CandidateRemoteDir = "C:\Users\ohara\codex_cse_runs\openprop_candidates\openprop_op_0057_20260522_104124",
  [string]$StepFileName = "op_0057_Ansys.step",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "pyfluent_step_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\Users\ohara\codex_cse_runs\venvs\pyfluent_cp313\Scripts\python.exe",
  [string]$ProductVersion = "25.2",
  [string]$LengthUnit = "mm",
  [double]$SurfaceMaxSize = 15.0,
  [double]$SurfaceMinSize = 1.5,
  [switch]$AttemptVolumeMesh,
  [switch]$NonConformal,
  [string]$SetupType = "The geometry consists of both fluid and solid regions and/or voids",
  [double]$VolumeMaxCellLength = 250.0,
  [string]$LocalSizingLabels = "",
  [double]$LocalSizingSize = 0.0,
  [double]$LocalSizingMinSize = 0.0,
  [string]$LocalSizingControlName = "rotating_surface_refine",
  [string]$LocalSizingExecution = "Face Size",
  [ValidateSet("label", "zone")]
  [string]$LocalSizingScope = "label",
  [switch]$AddBoundaryLayers,
  [string]$BoundaryLayerName = "smooth-transition_1",
  [string]$BoundaryLayerMethod = "smooth-transition",
  [int]$BoundaryLayerCount = 8,
  [double]$BoundaryLayerFirstHeight = 0.05,
  [double]$BoundaryLayerRate = 1.2,
  [double]$BoundaryLayerTransitionRatio = 0.272,
  [string]$BoundaryLayerLabels = "",
  [switch]$BoundaryLayerGrowthOptions,
  [switch]$BoundaryLayerFixFirstHeight,
  [double]$BoundaryLayerGapFactor = 0.5,
  [double]$BoundaryLayerMaxAspectRatio = 80.0,
  [string]$BoundaryLayerPrismQualityMethod = "skewness",
  [double]$BoundaryLayerStairstepQualityThreshold = 0.05,
  [switch]$BoundaryLayerAdvancedControls,
  [string]$BoundaryLayerAdvancedControlArgs = "",
  [switch]$BoundaryLayerListControls,
  [switch]$ImproveVolumeMesh,
  [string]$ImproveVolumeQualityMethod = "Orthogonal",
  [double]$ImproveVolumeCellQualityLimit = 0.04,
  [int]$ImproveVolumeIterations = 5,
  [double]$ImproveVolumeMinAngle = 0.0,
  [switch]$ImproveVolumeIgnoreFeature,
  [ValidateSet("all", "rotating-noninterface", "prop-solid-or-rotating-wall")]
  [string]$BoundaryLayerZoneMode = "all",
  [int]$ProcessorCount = 2,
  [int]$ElementCount = 0,
  [int]$ElementsPerCore = 60000,
  [int]$MaxProcessorCount = 12,
  [string]$InstalledGearcasePreflightJson = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"),
  [switch]$AllowUngatedLegacyPropRun,
  [int]$TimeoutSec = 900,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

Assert-CfdInstalledGearcasePreflight -GatePath $InstalledGearcasePreflightJson -RequiredStage "mesh" -AllowUngatedLegacyPropRun:$AllowUngatedLegacyPropRun

if ($TimeoutSec -lt 120) { throw "TimeoutSec must be at least 120." }
if ($ElementCount -gt 0 -and -not $PSBoundParameters.ContainsKey("ProcessorCount")) {
  $ProcessorCount = Get-CfdRecommendedCoreCount -ElementCount $ElementCount -ElementsPerCore $ElementsPerCore -MaxCores $MaxProcessorCount
}
if ($ProcessorCount -lt 1) { throw "ProcessorCount must be positive." }
if ($ProcessorCount -gt $MaxProcessorCount) { throw "ProcessorCount must be <= $MaxProcessorCount for shared CFD-host Fluent runs." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
$remoteStep = Join-Path $CandidateRemoteDir $StepFileName

if (-not $RunId) {
  $candidateLeaf = Split-Path -Leaf $CandidateRemoteDir
  $RunId = "openprop_pyfluent_step_${candidateLeaf}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_pyfluent_step_smoke") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-pyfluent-step-smoke.py"
if (-not (Test-Path -LiteralPath $localRunner)) {
  throw "Runner not found: $localRunner"
}

$preflight = @"
if (-not (Test-Path -LiteralPath '$CandidateRemoteDir')) { throw 'CandidateRemoteDir not found: $CandidateRemoteDir' }
if (-not (Test-Path -LiteralPath '$remoteStep')) { throw 'STEP not found: $remoteStep' }
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyFluent Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  remoteRunDir = $remoteRunDir
  remoteStep = $remoteStep
  pyScript = (Join-Path $remoteRunDir "run-openprop-pyfluent-step-smoke.py")
  productVersion = $ProductVersion
  lengthUnit = $LengthUnit
  surfaceMaxSize = $SurfaceMaxSize
  surfaceMinSize = $SurfaceMinSize
  attemptVolumeMesh = [bool]$AttemptVolumeMesh
  nonConformal = [bool]$NonConformal
  setupType = $SetupType
  volumeMaxCellLength = $VolumeMaxCellLength
  localSizingLabels = $LocalSizingLabels
  localSizingSize = $LocalSizingSize
  localSizingMinSize = $LocalSizingMinSize
  localSizingControlName = $LocalSizingControlName
  localSizingExecution = $LocalSizingExecution
  localSizingScope = $LocalSizingScope
  addBoundaryLayers = [bool]$AddBoundaryLayers
  boundaryLayerName = $BoundaryLayerName
  boundaryLayerMethod = $BoundaryLayerMethod
  boundaryLayerCount = $BoundaryLayerCount
  boundaryLayerFirstHeight = $BoundaryLayerFirstHeight
  boundaryLayerRate = $BoundaryLayerRate
  boundaryLayerTransitionRatio = $BoundaryLayerTransitionRatio
  boundaryLayerLabels = $BoundaryLayerLabels
  boundaryLayerGrowthOptions = [bool]$BoundaryLayerGrowthOptions
  boundaryLayerFixFirstHeight = [bool]$BoundaryLayerFixFirstHeight
  boundaryLayerGapFactor = $BoundaryLayerGapFactor
  boundaryLayerMaxAspectRatio = $BoundaryLayerMaxAspectRatio
  boundaryLayerPrismQualityMethod = $BoundaryLayerPrismQualityMethod
  boundaryLayerStairstepQualityThreshold = $BoundaryLayerStairstepQualityThreshold
  boundaryLayerAdvancedControls = [bool]$BoundaryLayerAdvancedControls
  boundaryLayerAdvancedControlArgs = $BoundaryLayerAdvancedControlArgs
  boundaryLayerListControls = [bool]$BoundaryLayerListControls
  improveVolumeMesh = [bool]$ImproveVolumeMesh
  improveVolumeQualityMethod = $ImproveVolumeQualityMethod
  improveVolumeCellQualityLimit = $ImproveVolumeCellQualityLimit
  improveVolumeIterations = $ImproveVolumeIterations
  improveVolumeMinAngle = $ImproveVolumeMinAngle
  improveVolumeIgnoreFeature = [bool]$ImproveVolumeIgnoreFeature
  boundaryLayerZoneMode = $BoundaryLayerZoneMode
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
`$stdout = Join-Path `$p.remoteRunDir 'openprop_pyfluent_step.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_pyfluent_step.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_step_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_step_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_step_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--step', `$p.remoteStep,
  '--product-version', [string]`$p.productVersion,
  '--length-unit', [string]`$p.lengthUnit,
  '--surface-max-size', [string]`$p.surfaceMaxSize,
  '--surface-min-size', [string]`$p.surfaceMinSize,
  '--processor-count', [string]`$p.processorCount,
  '--local-sizing-labels', [string]`$p.localSizingLabels,
  '--local-sizing-size', [string]`$p.localSizingSize,
  '--local-sizing-min-size', [string]`$p.localSizingMinSize,
  '--local-sizing-control-name', [string]`$p.localSizingControlName,
  '--local-sizing-execution', [string]`$p.localSizingExecution,
  '--local-sizing-scope', [string]`$p.localSizingScope,
  '--boundary-layer-name', [string]`$p.boundaryLayerName,
  '--boundary-layer-method', [string]`$p.boundaryLayerMethod,
  '--boundary-layer-count', [string]`$p.boundaryLayerCount,
  '--boundary-layer-first-height', [string]`$p.boundaryLayerFirstHeight,
  '--boundary-layer-rate', [string]`$p.boundaryLayerRate,
  '--boundary-layer-transition-ratio', [string]`$p.boundaryLayerTransitionRatio,
  '--boundary-layer-labels', [string]`$p.boundaryLayerLabels,
  '--boundary-layer-gap-factor', [string]`$p.boundaryLayerGapFactor,
  '--boundary-layer-max-aspect-ratio', [string]`$p.boundaryLayerMaxAspectRatio,
  '--boundary-layer-prism-quality-method', [string]`$p.boundaryLayerPrismQualityMethod,
  '--boundary-layer-stairstep-quality-threshold', [string]`$p.boundaryLayerStairstepQualityThreshold,
  '--boundary-layer-advanced-control-args', [string]`$p.boundaryLayerAdvancedControlArgs,
  '--improve-volume-quality-method', [string]`$p.improveVolumeQualityMethod,
  '--improve-volume-cell-quality-limit', [string]`$p.improveVolumeCellQualityLimit,
  '--improve-volume-iterations', [string]`$p.improveVolumeIterations,
  '--improve-volume-min-angle', [string]`$p.improveVolumeMinAngle,
  '--boundary-layer-zone-mode', [string]`$p.boundaryLayerZoneMode
)
if ([bool]`$p.attemptVolumeMesh) {
  `$args += @(
    '--attempt-volume-mesh',
    '--setup-type', [string]`$p.setupType,
    '--volume-max-cell-length', [string]`$p.volumeMaxCellLength
  )
}
if ([bool]`$p.nonConformal) {
  `$args += @('--nonconformal')
}
if ([bool]`$p.addBoundaryLayers) {
  `$args += @('--add-boundary-layers')
}
if ([bool]`$p.boundaryLayerGrowthOptions) {
  `$args += @('--boundary-layer-growth-options')
}
if ([bool]`$p.boundaryLayerFixFirstHeight) {
  `$args += @('--boundary-layer-fix-first-height')
}
if ([bool]`$p.boundaryLayerAdvancedControls) {
  `$args += @('--boundary-layer-advanced-controls')
}
if ([bool]`$p.boundaryLayerListControls) {
  `$args += @('--boundary-layer-list-controls')
}
if ([bool]`$p.improveVolumeMesh) {
  `$args += @('--improve-volume-mesh')
}
if ([bool]`$p.improveVolumeIgnoreFeature) {
  `$args += @('--improve-volume-ignore-feature')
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
    `$_.Extension -ne '.trn' -and
    `$_.Name -notlike '*.msh.h5' -and
    `$_.Name -notlike '*.cas.h5'
})
if (`$filesForArchive.Count -gt 0) {
  try {
    `$existingArchiveFiles = @(`$filesForArchive | Where-Object { Test-Path -LiteralPath `$_.FullName } | ForEach-Object { `$_.FullName })
    if (`$existingArchiveFiles.Count -gt 0) {
      Compress-Archive -LiteralPath `$existingArchiveFiles -DestinationPath `$archivePath -Force
    }
  } catch {
    `$archiveErrorPath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_step_archive_error.txt'
    `$_.Exception.ToString() | Set-Content -LiteralPath `$archiveErrorPath -Encoding ASCII
  }
}
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  Step = `$p.remoteStep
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

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_pyfluent_step_smoke.ps1" | Out-Null

foreach ($name in @(
  "openprop_pyfluent_step_run_summary.json",
  "openprop_pyfluent_step_summary.json",
  "openprop_pyfluent_step.stdout.txt",
  "openprop_pyfluent_step.stderr.txt",
  "openprop_pyfluent_step_archive_error.txt",
  "op_0057_surface_mesh.msh.h5",
  "op_0057_surface_checkpoint.cas.h5",
  "op_0057_volume_mesh.msh.h5",
  "openprop_pyfluent_step_artifacts.zip"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_pyfluent_step_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_pyfluent_step_summary.json"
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
    ImportSummary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "STEP import success: $($summary.importSuccess)"
  Write-Host "Surface mesh success: $($summary.surfaceMeshSuccess)"
  Write-Host "Surface mesh exists: $($summary.surfaceMeshExists)"
  Write-Host "Surface mesh bytes: $($summary.surfaceMeshBytes)"
  Write-Host "Volume mesh attempted: $($summary.volumeMeshAttempted)"
  Write-Host "Volume mesh success: $($summary.volumeMeshSuccess)"
  Write-Host "Volume mesh exists: $($summary.volumeMeshExists)"
  Write-Host "Volume mesh bytes: $($summary.volumeMeshBytes)"
  Write-Host "Volume mesh skipped reason: $($summary.volumeMeshSkippedReason)"
  Write-Host "Errors: $(@($summary.errors) -join ', ')"
}

if ($runSummary -and [int]$runSummary.ExitCode -ne 0) {
  exit ([int]$runSummary.ExitCode)
}
