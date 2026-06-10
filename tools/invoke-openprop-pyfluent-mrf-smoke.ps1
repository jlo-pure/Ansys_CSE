param(
  [string]$MeshRemotePath = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\openprop_pyfluent_step_openprop_op_0057_fullprop_tecap_seq_domain_20260522_131435_20260522_133530\op_0057_volume_mesh.msh.h5",
  [string]$CaseDataRemotePath = "",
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
  [string]$InletVelocityMS = "",
  [double]$Rho = 998.2,
  [int]$Iterations = 25,
  [int]$ChunkIterations = 0,
  [double]$SplitAngleDeg = 45.0,
  [switch]$SplitPropWallHubRegister,
  [string]$HubWallRegisterName = "prop_hub_axis_cells",
  [double]$HubWallRegisterRadiusM = 0.060,
  [double]$HubWallRegisterAxisMinXM = -0.12,
  [double]$HubWallRegisterAxisMaxXM = 0.12,
  [ValidateSet("auto", "full", "sector")]
  [string]$DomainTopology = "auto",
  [ValidateSet("minus-x-to-plus-x", "plus-x-to-minus-x")]
  [string]$AxialFlowDirection = "minus-x-to-plus-x",
  [double]$SectorAngleDeg = 120.0,
  [int]$ProcessorCount = 4,
  [int]$ElementCount = 0,
  [int]$ElementsPerCore = 60000,
  [int]$MaxProcessorCount = 12,
  [string]$InstalledGearcasePreflightJson = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"),
  [switch]$AllowUngatedLegacyPropRun,
  [switch]$AllowMrfLabelRepairAudit,
  [int]$TimeoutSec = 1200,
  [switch]$NoImproveQuality,
  [switch]$RepairMeshBeforeSetup,
  [ValidateSet("absolute", "relative", "preserve")]
  [string]$VelocityFormulation = "absolute",
  [ValidateSet("preserve", "sst", "realizable-ke", "laminar")]
  [string]$ViscousModel = "preserve",
  [ValidateSet("preserve", "coupled", "simple", "simplec", "piso")]
  [string]$PressureVelocityCoupling = "preserve",
  [ValidateSet("preserve", "second-order", "presto")]
  [string]$PressureScheme = "preserve",
  [ValidateSet("preserve", "first-order-upwind", "second-order-upwind")]
  [string]$MomentumScheme = "preserve",
  [ValidateSet("preserve", "first-order-upwind", "second-order-upwind")]
  [string]$TurbulenceScheme = "preserve",
  [ValidateSet("preserve", "enable", "disable")]
  [string]$ImplicitBodyforceTreatment = "preserve",
  [double]$CourantNumber = 0.0,
  [double]$PVExplicitPressureRelaxation = 0.0,
  [double]$PVExplicitMomentumRelaxation = 0.0,
  [double]$InletTurbulenceIntensity = 0.05,
  [double]$InletTurbulenceViscosityRatio = 10.0,
  [double]$OutletBackflowTurbulenceIntensity = -1.0,
  [double]$OutletBackflowTurbulenceViscosityRatio = -1.0,
  [ValidateSet("normal-to-boundary", "from-neighboring-cell")]
  [string]$OutletBackflowDirectionMethod = "normal-to-boundary",
  [switch]$OutletRadialEquilibrium,
  [ValidateSet("symmetry", "pressure-outlet")]
  [string]$FarfieldBoundaryType = "symmetry",
  [ValidateSet("relative-zero", "absolute-zero", "stationary", "skip")]
  [string]$PropWallMode = "relative-zero",
  [string]$GearcaseWallNameTokens = "gearcase_wall,gearcase,nosecone,nose_cone",
  [switch]$SkipSurfaceMomentDecomposition,
  [switch]$SkipNativeForceMomentQueries,
  [switch]$SkipVelocityTriangleAudit,
  [switch]$SkipPassageFieldSampleAudit,
  [switch]$SkipWallFieldDiagnostics,
  [switch]$SkipPropWallZoneReports,
  [switch]$SkipMeshCheckAfterReadCaseData,
  [switch]$FastScreeningReports,
  [switch]$SkipCaseDataWrite,
  [switch]$SkipLocalCaseDataCopy,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($AllowMrfLabelRepairAudit) {
  if (-not $SplitPropWallHubRegister) {
    throw "AllowMrfLabelRepairAudit requires -SplitPropWallHubRegister so the audit actually tests Fluent-side prop wall repair."
  }
  if ($Iterations -ne 0) {
    throw "AllowMrfLabelRepairAudit is limited to zero-iteration setup audits. Run convergence only after the repaired reporting gate passes."
  }
  if (-not $FastScreeningReports) {
    throw "AllowMrfLabelRepairAudit requires -FastScreeningReports to keep the setup audit bounded."
  }
  if (-not $SkipCaseDataWrite) {
    throw "AllowMrfLabelRepairAudit requires -SkipCaseDataWrite; it must not produce a production case/data checkpoint."
  }
  if (-not [string]::IsNullOrWhiteSpace($CaseDataRemotePath)) {
    throw "AllowMrfLabelRepairAudit must start from a mesh, not CaseDataRemotePath, because face-zone splitting after interface creation can invalidate the interface."
  }
}

$requiredStage = if ($AllowMrfLabelRepairAudit) { "mrf-label-repair" } else { "mrf" }
Assert-CfdInstalledGearcasePreflight -GatePath $InstalledGearcasePreflightJson -RequiredStage $requiredStage -AllowUngatedLegacyPropRun:$AllowUngatedLegacyPropRun

if ($TimeoutSec -lt 180) { throw "TimeoutSec must be at least 180." }
if ($ElementCount -gt 0 -and -not $PSBoundParameters.ContainsKey("ProcessorCount")) {
  $ProcessorCount = Get-CfdRecommendedCoreCount -ElementCount $ElementCount -ElementsPerCore $ElementsPerCore -MaxCores $MaxProcessorCount
}
if ($ProcessorCount -lt 1) { throw "ProcessorCount must be positive." }
if ($ProcessorCount -gt $MaxProcessorCount) { throw "ProcessorCount must be <= $MaxProcessorCount for shared CFD-host Fluent runs." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
$operatingPointName = ""
if (-not [string]::IsNullOrWhiteSpace($OperatingPoint)) {
  $op = Get-OpenPropOperatingPoint -OperatingPoint $OperatingPoint -ConfigPath $OperatingPointConfigPath
  $operatingPointName = [string]$op.Name
  if (-not $PSBoundParameters.ContainsKey("DiameterM")) { $DiameterM = [double]$op.diameterM }
  if (-not $PSBoundParameters.ContainsKey("AdvanceRatio")) { $AdvanceRatio = [double]$op.advanceRatio }
  if (-not $PSBoundParameters.ContainsKey("OmegaRadS")) { $OmegaRadS = [double]$op.omegaRadS }
  if (
    -not $PSBoundParameters.ContainsKey("InletVelocityMS") -and
    -not $PSBoundParameters.ContainsKey("DiameterM") -and
    -not $PSBoundParameters.ContainsKey("AdvanceRatio") -and
    ($op.PSObject.Properties.Name -contains "inletVelocityMS")
  ) {
    $InletVelocityMS = [string]$op.inletVelocityMS
  }
  if (-not $PSBoundParameters.ContainsKey("Rho") -and ($op.PSObject.Properties.Name -contains "rho")) { $Rho = [double]$op.rho }
}

if (-not $RunId) {
  $RunId = "openprop_pyfluent_mrf_op_0057_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_pyfluent_mrf_smoke") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-pyfluent-mrf-smoke.py"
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
  pyScript = (Join-Path $remoteRunDir "run-openprop-pyfluent-mrf-smoke.py")
  productVersion = $ProductVersion
  operatingPointName = $operatingPointName
  diameterM = $DiameterM
  advanceRatio = $AdvanceRatio
  omegaRadS = $OmegaRadS
  inletVelocityMS = $InletVelocityMS
  rho = $Rho
  iterations = $Iterations
  chunkIterations = $ChunkIterations
  splitAngleDeg = $SplitAngleDeg
  splitPropWallHubRegister = [bool]$SplitPropWallHubRegister
  hubWallRegisterName = $HubWallRegisterName
  hubWallRegisterRadiusM = $HubWallRegisterRadiusM
  hubWallRegisterAxisMinXM = $HubWallRegisterAxisMinXM
  hubWallRegisterAxisMaxXM = $HubWallRegisterAxisMaxXM
  domainTopology = $DomainTopology
  axialFlowDirection = $AxialFlowDirection
  sectorAngleDeg = $SectorAngleDeg
  processorCount = $ProcessorCount
  timeoutSec = $TimeoutSec
  noImproveQuality = [bool]$NoImproveQuality
  repairMeshBeforeSetup = [bool]$RepairMeshBeforeSetup
  velocityFormulation = $VelocityFormulation
  viscousModel = $ViscousModel
  pressureVelocityCoupling = $PressureVelocityCoupling
  pressureScheme = $PressureScheme
  momentumScheme = $MomentumScheme
  turbulenceScheme = $TurbulenceScheme
  implicitBodyforceTreatment = $ImplicitBodyforceTreatment
  courantNumber = $CourantNumber
  pVExplicitPressureRelaxation = $PVExplicitPressureRelaxation
  pVExplicitMomentumRelaxation = $PVExplicitMomentumRelaxation
  inletTurbulenceIntensity = $InletTurbulenceIntensity
  inletTurbulenceViscosityRatio = $InletTurbulenceViscosityRatio
  outletBackflowTurbulenceIntensity = $OutletBackflowTurbulenceIntensity
  outletBackflowTurbulenceViscosityRatio = $OutletBackflowTurbulenceViscosityRatio
  outletBackflowDirectionMethod = $OutletBackflowDirectionMethod
  outletRadialEquilibrium = [bool]$OutletRadialEquilibrium
  farfieldBoundaryType = $FarfieldBoundaryType
  propWallMode = $PropWallMode
  gearcaseWallNameTokens = $GearcaseWallNameTokens
  skipSurfaceMomentDecomposition = [bool]$SkipSurfaceMomentDecomposition
  skipNativeForceMomentQueries = [bool]$SkipNativeForceMomentQueries
  skipVelocityTriangleAudit = [bool]$SkipVelocityTriangleAudit
  skipPassageFieldSampleAudit = [bool]$SkipPassageFieldSampleAudit
  skipWallFieldDiagnostics = [bool]$SkipWallFieldDiagnostics
  skipPropWallZoneReports = [bool]$SkipPropWallZoneReports
  skipMeshCheckAfterReadCaseData = [bool]$SkipMeshCheckAfterReadCaseData
  fastScreeningReports = [bool]$FastScreeningReports
  skipCaseDataWrite = [bool]$SkipCaseDataWrite
  skipLocalCaseDataCopy = [bool]$SkipLocalCaseDataCopy
  allowMrfLabelRepairAudit = [bool]$AllowMrfLabelRepairAudit
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'openprop_pyfluent_mrf.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_pyfluent_mrf.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_mrf_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_mrf_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_mrf_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--product-version', [string]`$p.productVersion,
  '--operating-point-name', [string]`$p.operatingPointName,
  '--processor-count', [string]`$p.processorCount,
  '--diameter-m', [string]`$p.diameterM,
  '--advance-ratio', [string]`$p.advanceRatio,
  '--omega-rad-s', [string]`$p.omegaRadS,
  '--rho', [string]`$p.rho,
  '--iterations', [string]`$p.iterations,
  '--chunk-iterations', [string]`$p.chunkIterations,
  '--split-angle-deg', [string]`$p.splitAngleDeg,
  '--domain-topology', [string]`$p.domainTopology,
  '--axial-flow-direction', [string]`$p.axialFlowDirection,
  '--sector-angle-deg', [string]`$p.sectorAngleDeg,
  '--velocity-formulation', [string]`$p.velocityFormulation,
  '--viscous-model', [string]`$p.viscousModel,
  '--pressure-velocity-coupling', [string]`$p.pressureVelocityCoupling,
  '--pressure-scheme', [string]`$p.pressureScheme,
  '--momentum-scheme', [string]`$p.momentumScheme,
  '--turbulence-scheme', [string]`$p.turbulenceScheme,
  '--implicit-bodyforce-treatment', [string]`$p.implicitBodyforceTreatment,
  '--courant-number', [string]`$p.courantNumber,
  '--p-v-explicit-pressure-relaxation', [string]`$p.pVExplicitPressureRelaxation,
  '--p-v-explicit-momentum-relaxation', [string]`$p.pVExplicitMomentumRelaxation,
  '--inlet-turbulence-intensity', [string]`$p.inletTurbulenceIntensity,
  '--inlet-turbulence-viscosity-ratio', [string]`$p.inletTurbulenceViscosityRatio,
  '--outlet-backflow-direction-method', [string]`$p.outletBackflowDirectionMethod,
  '--farfield-boundary-type', [string]`$p.farfieldBoundaryType,
  '--prop-wall-mode', [string]`$p.propWallMode,
  '--gearcase-wall-name-tokens', [string]`$p.gearcaseWallNameTokens
)
if ([bool]`$p.skipSurfaceMomentDecomposition) {
  `$args += @('--skip-surface-moment-decomposition')
}
if ([bool]`$p.skipNativeForceMomentQueries) {
  `$args += @('--skip-native-force-moment-queries')
}
if ([bool]`$p.skipVelocityTriangleAudit) {
  `$args += @('--skip-velocity-triangle-audit')
}
if ([bool]`$p.skipPassageFieldSampleAudit) {
  `$args += @('--skip-passage-field-sample-audit')
}
if ([bool]`$p.skipWallFieldDiagnostics) {
  `$args += @('--skip-wall-field-diagnostics')
}
if ([bool]`$p.skipPropWallZoneReports) {
  `$args += @('--skip-prop-wall-zone-reports')
}
if ([bool]`$p.skipMeshCheckAfterReadCaseData) {
  `$args += @('--skip-mesh-check-after-read-case-data')
}
if ([bool]`$p.fastScreeningReports) {
  `$args += @('--fast-screening-reports')
}
if ([bool]`$p.skipCaseDataWrite) {
  `$args += @('--skip-case-data-write')
}
if ([bool]`$p.splitPropWallHubRegister) {
  `$args += @(
    '--split-prop-wall-hub-register',
    '--hub-wall-register-name', [string]`$p.hubWallRegisterName,
    '--hub-wall-register-radius-m', [string]`$p.hubWallRegisterRadiusM,
    '--hub-wall-register-axis-min-x-m', [string]`$p.hubWallRegisterAxisMinXM,
    '--hub-wall-register-axis-max-x-m', [string]`$p.hubWallRegisterAxisMaxXM
  )
}
if ([double]`$p.outletBackflowTurbulenceIntensity -ge 0.0) {
  `$args += @('--outlet-backflow-turbulence-intensity', [string]`$p.outletBackflowTurbulenceIntensity)
}
if ([double]`$p.outletBackflowTurbulenceViscosityRatio -ge 0.0) {
  `$args += @('--outlet-backflow-turbulence-viscosity-ratio', [string]`$p.outletBackflowTurbulenceViscosityRatio)
}
if ([bool]`$p.outletRadialEquilibrium) {
  `$args += @('--outlet-radial-equilibrium')
}
if ([string]`$p.inletVelocityMS) {
  `$args += @('--inlet-velocity-ms', [string]`$p.inletVelocityMS)
}
if ([string]`$p.caseDataRemotePath) {
  `$args += @('--case-data', [string]`$p.caseDataRemotePath)
} else {
  `$args += @('--mesh', [string]`$p.meshRemotePath)
}
if ([bool]`$p.noImproveQuality) {
  `$args += @('--no-improve-quality')
}
if ([bool]`$p.repairMeshBeforeSetup) {
  `$args += @('--repair-mesh-before-setup')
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
    `$_.Name -notlike '*.cas.h5' -and
    `$_.Name -notlike '*.dat.h5' -and
    `$_.Name -notlike '*.msh.h5'
})
if (`$filesForArchive.Count -gt 0) {
  try {
    `$existingArchiveFiles = @(`$filesForArchive | Where-Object { Test-Path -LiteralPath `$_.FullName } | ForEach-Object { `$_.FullName })
    if (`$existingArchiveFiles.Count -gt 0) {
      Compress-Archive -LiteralPath `$existingArchiveFiles -DestinationPath `$archivePath -Force
    }
  } catch {
    `$archiveErrorPath = Join-Path `$p.remoteRunDir 'openprop_pyfluent_mrf_archive_error.txt'
    `$_.Exception.ToString() | Set-Content -LiteralPath `$archiveErrorPath -Encoding ASCII
  }
}
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  InputMode = if ([string]`$p.caseDataRemotePath) { 'case-data' } else { 'mesh' }
  Mesh = if ([string]`$p.caseDataRemotePath) { `$null } else { `$p.meshRemotePath }
  MeshRemotePath = `$p.meshRemotePath
  CaseDataRemotePath = `$p.caseDataRemotePath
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

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_pyfluent_mrf_smoke.ps1" | Out-Null

$copyNames = @(
  "openprop_pyfluent_mrf_run_summary.json",
  "openprop_pyfluent_mrf_summary.json",
  "openprop_pyfluent_mrf.stdout.txt",
  "openprop_pyfluent_mrf.stderr.txt",
  "openprop_pyfluent_mrf_archive_error.txt",
  "openprop_pyfluent_mrf_artifacts.zip"
)
if (-not $SkipLocalCaseDataCopy) {
  $copyNames += @(
  "op_0057_mrf_smoke.cas.h5",
    "op_0057_mrf_smoke.dat.h5"
  )
}
foreach ($name in $copyNames) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_pyfluent_mrf_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_pyfluent_mrf_summary.json"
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
    MrfSummary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "MRF setup success: $($summary.success)"
  Write-Host "Source mode: $($summary.sourceMode)"
  Write-Host "Iterations: $($summary.iterations)"
  Write-Host "Velocity formulation: $($summary.velocityFormulation)"
  Write-Host "Axial flow direction: $($summary.axialFlowDirection)"
  Write-Host "Viscous model request: $($summary.viscousModelRequest)"
  Write-Host "Pressure scheme request: $($summary.pressureSchemeRequest)"
  Write-Host "Momentum scheme request: $($summary.momentumSchemeRequest)"
  Write-Host "Implicit body-force treatment request: $($summary.implicitBodyforceTreatmentRequest)"
  Write-Host "Courant number request: $($summary.courantNumberRequest)"
  Write-Host "P-V explicit relaxation request: pressure=$($summary.pVExplicitPressureRelaxationRequest), momentum=$($summary.pVExplicitMomentumRelaxationRequest)"
  Write-Host "Inlet turbulence: I=$($summary.inletTurbulenceIntensity), mu-ratio=$($summary.inletTurbulenceViscosityRatio)"
  Write-Host "Outlet backflow direction: $($summary.outletBackflowDirectionMethod), radial equilibrium: $($summary.outletRadialEquilibrium)"
  Write-Host "Prop wall mode: $($summary.propWallMode)"
  Write-Host "Monitor samples: $(@($summary.monitorSamples).Count)"
  Write-Host "Inlet velocity m/s: $($summary.inletVelocityMS)"
  Write-Host "Boundary map: $($summary.boundaryZoneMap | ConvertTo-Json -Compress)"
  Write-Host "Reports: $($summary.reports | ConvertTo-Json -Compress)"
  Write-Host "Errors: $(@($summary.errors) -join ', ')"
}

if ($runSummary -and [int]$runSummary.ExitCode -ne 0) {
  exit ([int]$runSummary.ExitCode)
}
