param(
  [string]$PropStep = "C:\AI_projects\openprop\OpenProp_v334\OpenProp_v3.3.4\Examples\ExP08_Outboard_15x23\outboard_15x23_candidates\op_0057\op_0057_Ansys.step",
  [string]$SectionDir = "C:\AI_projects\openprop\OpenProp_v334\OpenProp_v3.3.4\Examples\ExP08_Outboard_15x23\outboard_15x23_candidates\op_0057\op_0057_Ansys_sections",
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "openwater_domain_runs"),
  [string]$RunId = ("op_0057_side_named_reset_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$FreeCadCmd = "",
  [int]$BladeCount = 3,
  [double]$ExportScale = 1000.0,
  [ValidateSet("detached", "imprint")]
  [string]$SideSurfaceMode = "detached",
  [ValidateSet("imported", "side-split")]
  [string]$BladeSolidMode = "imported",
  [double]$BladeEdgeChamferMm = 0.0,
  [double]$BladeRootClearanceMm = 0.0,
  [double]$BladeRootOverlapMm = 0.0,
  [double]$BladeRootFilletMm = 0.0,
  [double]$BladeRootFilletMinEdgeMm = 0.0,
  [ValidateSet("sequential", "fused")]
  [string]$PropCutToolMode = "sequential",
  [ValidateSet("full", "sector")]
  [string]$DomainMode = "full",
  [double]$SectorAngleDeg = 120.0,
  [string]$SectorCenterDeg = "",
  [double]$SectorMinRetainedFraction = 0.02,
  [double]$ImprintTolerance = 0.001,
  [double]$UpstreamDiameters = 3.0,
  [double]$DownstreamDiameters = 4.0,
  [double]$OuterRadiusDiameters = 4.0,
  [double]$RotorRadiusDiameters = 0.65,
  [double]$RotorHalfLengthDiameters = 0.60,
  [switch]$IncludePropSolidBodies,
  [switch]$NoSideSurfaceBaffles,
  [switch]$SkipAudit,
  [switch]$FailOnError,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$builder = Join-Path $PSScriptRoot "build-openprop-openwater-domain-freecad.py"
$runDir = Join-Path $OutputRoot $RunId
$outStep = Join-Path $runDir "op_0057_side_named_openwater_domain.step"
$summaryPath = Join-Path $runDir "op_0057_side_named_openwater_domain_summary.json"

if ([string]::IsNullOrWhiteSpace($FreeCadCmd)) {
  $freeCadCommand = Get-Command freecadcmd -ErrorAction SilentlyContinue
  if (-not $freeCadCommand) {
    $knownPath = "C:\Users\ohara\AppData\Local\Programs\FreeCAD 1.1\bin\freecadcmd.exe"
    if (Test-Path -LiteralPath $knownPath) {
      $FreeCadCmd = $knownPath
    }
  }
  else {
    $FreeCadCmd = $freeCadCommand.Source
  }
}

if ([string]::IsNullOrWhiteSpace($FreeCadCmd) -or -not (Test-Path -LiteralPath $FreeCadCmd)) {
  throw "FreeCADCmd was not found. Pass -FreeCadCmd with the full path."
}
if (-not (Test-Path -LiteralPath $PropStep)) {
  throw "Prop STEP not found: $PropStep"
}
if (-not (Test-Path -LiteralPath $SectionDir)) {
  throw "Section directory not found: $SectionDir"
}

New-Item -ItemType Directory -Force -Path $runDir | Out-Null

$old = @{
  Prop = $env:OPENPROP_PROP_STEP
  Out = $env:OPENPROP_OUT_STEP
  Summary = $env:OPENPROP_DOMAIN_SUMMARY
  Sections = $env:OPENPROP_SECTION_DIR
  Side = $env:OPENPROP_INCLUDE_SIDE_SURFACE_BAFFLES
  Mode = $env:OPENPROP_SIDE_SURFACE_MODE
  BladeMode = $env:OPENPROP_BLADE_SOLID_MODE
  BladeEdgeChamfer = $env:OPENPROP_BLADE_EDGE_CHAMFER_MM
  BladeRootClearance = $env:OPENPROP_BLADE_ROOT_CLEARANCE_MM
  BladeRootOverlap = $env:OPENPROP_BLADE_ROOT_OVERLAP_MM
  BladeRootFillet = $env:OPENPROP_BLADE_ROOT_FILLET_MM
  BladeRootFilletMinEdge = $env:OPENPROP_BLADE_ROOT_FILLET_MIN_EDGE_MM
  PropCutToolMode = $env:OPENPROP_PROP_CUT_TOOL_MODE
  Tolerance = $env:OPENPROP_IMPRINT_TOLERANCE
  Blades = $env:OPENPROP_BLADE_COUNT
  Scale = $env:OPENPROP_EXPORT_SCALE
  DomainMode = $env:OPENPROP_DOMAIN_MODE
  SectorAngle = $env:OPENPROP_SECTOR_ANGLE_DEG
  SectorCenter = $env:OPENPROP_SECTOR_CENTER_DEG
  SectorMinRetainedFraction = $env:OPENPROP_SECTOR_MIN_RETAINED_FRACTION
  UpstreamDiameters = $env:OPENPROP_UPSTREAM_DIAMETERS
  DownstreamDiameters = $env:OPENPROP_DOWNSTREAM_DIAMETERS
  OuterRadiusDiameters = $env:OPENPROP_OUTER_RADIUS_DIAMETERS
  RotorRadiusDiameters = $env:OPENPROP_ROTOR_RADIUS_DIAMETERS
  RotorHalfLengthDiameters = $env:OPENPROP_ROTOR_HALF_LENGTH_DIAMETERS
  IncludePropSolidBodies = $env:OPENPROP_INCLUDE_PROP_SOLID_BODIES
}

try {
  $env:OPENPROP_PROP_STEP = $PropStep
  $env:OPENPROP_OUT_STEP = $outStep
  $env:OPENPROP_DOMAIN_SUMMARY = $summaryPath
  $env:OPENPROP_SECTION_DIR = $SectionDir
  $env:OPENPROP_INCLUDE_SIDE_SURFACE_BAFFLES = if ($NoSideSurfaceBaffles) { "0" } else { "1" }
  $env:OPENPROP_SIDE_SURFACE_MODE = $SideSurfaceMode
  $env:OPENPROP_BLADE_SOLID_MODE = $BladeSolidMode
  $env:OPENPROP_BLADE_EDGE_CHAMFER_MM = [string]$BladeEdgeChamferMm
  $env:OPENPROP_BLADE_ROOT_CLEARANCE_MM = [string]$BladeRootClearanceMm
  $env:OPENPROP_BLADE_ROOT_OVERLAP_MM = [string]$BladeRootOverlapMm
  $env:OPENPROP_BLADE_ROOT_FILLET_MM = [string]$BladeRootFilletMm
  $env:OPENPROP_BLADE_ROOT_FILLET_MIN_EDGE_MM = [string]$BladeRootFilletMinEdgeMm
  $env:OPENPROP_PROP_CUT_TOOL_MODE = $PropCutToolMode
  $env:OPENPROP_IMPRINT_TOLERANCE = [string]$ImprintTolerance
  $env:OPENPROP_BLADE_COUNT = [string]$BladeCount
  $env:OPENPROP_EXPORT_SCALE = [string]$ExportScale
  $env:OPENPROP_DOMAIN_MODE = $DomainMode
  $env:OPENPROP_SECTOR_ANGLE_DEG = [string]$SectorAngleDeg
  $env:OPENPROP_SECTOR_MIN_RETAINED_FRACTION = [string]$SectorMinRetainedFraction
  $env:OPENPROP_UPSTREAM_DIAMETERS = [string]$UpstreamDiameters
  $env:OPENPROP_DOWNSTREAM_DIAMETERS = [string]$DownstreamDiameters
  $env:OPENPROP_OUTER_RADIUS_DIAMETERS = [string]$OuterRadiusDiameters
  $env:OPENPROP_ROTOR_RADIUS_DIAMETERS = [string]$RotorRadiusDiameters
  $env:OPENPROP_ROTOR_HALF_LENGTH_DIAMETERS = [string]$RotorHalfLengthDiameters
  $env:OPENPROP_INCLUDE_PROP_SOLID_BODIES = if ($IncludePropSolidBodies) { "1" } else { "0" }
  if ([string]::IsNullOrWhiteSpace($SectorCenterDeg)) {
    Remove-Item Env:\OPENPROP_SECTOR_CENTER_DEG -ErrorAction SilentlyContinue
  }
  else {
    $env:OPENPROP_SECTOR_CENTER_DEG = $SectorCenterDeg
  }
  $freeCadOutput = & $FreeCadCmd $builder 2>&1
  $freeCadExit = $LASTEXITCODE
}
finally {
  if ($null -eq $old.Prop) { Remove-Item Env:\OPENPROP_PROP_STEP -ErrorAction SilentlyContinue } else { $env:OPENPROP_PROP_STEP = $old.Prop }
  if ($null -eq $old.Out) { Remove-Item Env:\OPENPROP_OUT_STEP -ErrorAction SilentlyContinue } else { $env:OPENPROP_OUT_STEP = $old.Out }
  if ($null -eq $old.Summary) { Remove-Item Env:\OPENPROP_DOMAIN_SUMMARY -ErrorAction SilentlyContinue } else { $env:OPENPROP_DOMAIN_SUMMARY = $old.Summary }
  if ($null -eq $old.Sections) { Remove-Item Env:\OPENPROP_SECTION_DIR -ErrorAction SilentlyContinue } else { $env:OPENPROP_SECTION_DIR = $old.Sections }
  if ($null -eq $old.Side) { Remove-Item Env:\OPENPROP_INCLUDE_SIDE_SURFACE_BAFFLES -ErrorAction SilentlyContinue } else { $env:OPENPROP_INCLUDE_SIDE_SURFACE_BAFFLES = $old.Side }
  if ($null -eq $old.Mode) { Remove-Item Env:\OPENPROP_SIDE_SURFACE_MODE -ErrorAction SilentlyContinue } else { $env:OPENPROP_SIDE_SURFACE_MODE = $old.Mode }
  if ($null -eq $old.BladeMode) { Remove-Item Env:\OPENPROP_BLADE_SOLID_MODE -ErrorAction SilentlyContinue } else { $env:OPENPROP_BLADE_SOLID_MODE = $old.BladeMode }
  if ($null -eq $old.BladeEdgeChamfer) { Remove-Item Env:\OPENPROP_BLADE_EDGE_CHAMFER_MM -ErrorAction SilentlyContinue } else { $env:OPENPROP_BLADE_EDGE_CHAMFER_MM = $old.BladeEdgeChamfer }
  if ($null -eq $old.BladeRootClearance) { Remove-Item Env:\OPENPROP_BLADE_ROOT_CLEARANCE_MM -ErrorAction SilentlyContinue } else { $env:OPENPROP_BLADE_ROOT_CLEARANCE_MM = $old.BladeRootClearance }
  if ($null -eq $old.BladeRootOverlap) { Remove-Item Env:\OPENPROP_BLADE_ROOT_OVERLAP_MM -ErrorAction SilentlyContinue } else { $env:OPENPROP_BLADE_ROOT_OVERLAP_MM = $old.BladeRootOverlap }
  if ($null -eq $old.BladeRootFillet) { Remove-Item Env:\OPENPROP_BLADE_ROOT_FILLET_MM -ErrorAction SilentlyContinue } else { $env:OPENPROP_BLADE_ROOT_FILLET_MM = $old.BladeRootFillet }
  if ($null -eq $old.BladeRootFilletMinEdge) { Remove-Item Env:\OPENPROP_BLADE_ROOT_FILLET_MIN_EDGE_MM -ErrorAction SilentlyContinue } else { $env:OPENPROP_BLADE_ROOT_FILLET_MIN_EDGE_MM = $old.BladeRootFilletMinEdge }
  if ($null -eq $old.PropCutToolMode) { Remove-Item Env:\OPENPROP_PROP_CUT_TOOL_MODE -ErrorAction SilentlyContinue } else { $env:OPENPROP_PROP_CUT_TOOL_MODE = $old.PropCutToolMode }
  if ($null -eq $old.Tolerance) { Remove-Item Env:\OPENPROP_IMPRINT_TOLERANCE -ErrorAction SilentlyContinue } else { $env:OPENPROP_IMPRINT_TOLERANCE = $old.Tolerance }
  if ($null -eq $old.Blades) { Remove-Item Env:\OPENPROP_BLADE_COUNT -ErrorAction SilentlyContinue } else { $env:OPENPROP_BLADE_COUNT = $old.Blades }
  if ($null -eq $old.Scale) { Remove-Item Env:\OPENPROP_EXPORT_SCALE -ErrorAction SilentlyContinue } else { $env:OPENPROP_EXPORT_SCALE = $old.Scale }
  if ($null -eq $old.DomainMode) { Remove-Item Env:\OPENPROP_DOMAIN_MODE -ErrorAction SilentlyContinue } else { $env:OPENPROP_DOMAIN_MODE = $old.DomainMode }
  if ($null -eq $old.SectorAngle) { Remove-Item Env:\OPENPROP_SECTOR_ANGLE_DEG -ErrorAction SilentlyContinue } else { $env:OPENPROP_SECTOR_ANGLE_DEG = $old.SectorAngle }
  if ($null -eq $old.SectorCenter) { Remove-Item Env:\OPENPROP_SECTOR_CENTER_DEG -ErrorAction SilentlyContinue } else { $env:OPENPROP_SECTOR_CENTER_DEG = $old.SectorCenter }
  if ($null -eq $old.SectorMinRetainedFraction) { Remove-Item Env:\OPENPROP_SECTOR_MIN_RETAINED_FRACTION -ErrorAction SilentlyContinue } else { $env:OPENPROP_SECTOR_MIN_RETAINED_FRACTION = $old.SectorMinRetainedFraction }
  if ($null -eq $old.UpstreamDiameters) { Remove-Item Env:\OPENPROP_UPSTREAM_DIAMETERS -ErrorAction SilentlyContinue } else { $env:OPENPROP_UPSTREAM_DIAMETERS = $old.UpstreamDiameters }
  if ($null -eq $old.DownstreamDiameters) { Remove-Item Env:\OPENPROP_DOWNSTREAM_DIAMETERS -ErrorAction SilentlyContinue } else { $env:OPENPROP_DOWNSTREAM_DIAMETERS = $old.DownstreamDiameters }
  if ($null -eq $old.OuterRadiusDiameters) { Remove-Item Env:\OPENPROP_OUTER_RADIUS_DIAMETERS -ErrorAction SilentlyContinue } else { $env:OPENPROP_OUTER_RADIUS_DIAMETERS = $old.OuterRadiusDiameters }
  if ($null -eq $old.RotorRadiusDiameters) { Remove-Item Env:\OPENPROP_ROTOR_RADIUS_DIAMETERS -ErrorAction SilentlyContinue } else { $env:OPENPROP_ROTOR_RADIUS_DIAMETERS = $old.RotorRadiusDiameters }
  if ($null -eq $old.RotorHalfLengthDiameters) { Remove-Item Env:\OPENPROP_ROTOR_HALF_LENGTH_DIAMETERS -ErrorAction SilentlyContinue } else { $env:OPENPROP_ROTOR_HALF_LENGTH_DIAMETERS = $old.RotorHalfLengthDiameters }
  if ($null -eq $old.IncludePropSolidBodies) { Remove-Item Env:\OPENPROP_INCLUDE_PROP_SOLID_BODIES -ErrorAction SilentlyContinue } else { $env:OPENPROP_INCLUDE_PROP_SOLID_BODIES = $old.IncludePropSolidBodies }
}

$audit = $null
$summaryExists = Test-Path -LiteralPath $summaryPath
if (-not $SkipAudit -and $summaryExists) {
  $audit = & (Join-Path $PSScriptRoot "test-openprop-side-named-domain.ps1") -SummaryPath $summaryPath -PassThru
}

$stepExists = Test-Path -LiteralPath $outStep
$auditPassed = $null -eq $audit -or [string]$audit.status -eq "pass"

$result = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  status = if ($freeCadExit -eq 0 -and $stepExists -and $auditPassed) { "pass" } else { "fail" }
  runDir = $runDir
  stepPath = $outStep
  summaryPath = $summaryPath
  freeCadCmd = $FreeCadCmd
  sideSurfaceMode = $SideSurfaceMode
  bladeSolidMode = $BladeSolidMode
  bladeEdgeChamferMm = $BladeEdgeChamferMm
  bladeRootClearanceMm = $BladeRootClearanceMm
  bladeRootOverlapMm = $BladeRootOverlapMm
  bladeRootFilletMm = $BladeRootFilletMm
  bladeRootFilletMinEdgeMm = $BladeRootFilletMinEdgeMm
  propCutToolMode = $PropCutToolMode
  domainMode = $DomainMode
  sectorAngleDeg = $SectorAngleDeg
  sectorCenterDeg = $SectorCenterDeg
  sectorMinRetainedFraction = $SectorMinRetainedFraction
  upstreamDiameters = $UpstreamDiameters
  downstreamDiameters = $DownstreamDiameters
  outerRadiusDiameters = $OuterRadiusDiameters
  rotorRadiusDiameters = $RotorRadiusDiameters
  rotorHalfLengthDiameters = $RotorHalfLengthDiameters
  imprintTolerance = $ImprintTolerance
  includePropSolidBodies = [bool]$IncludePropSolidBodies
  includeSideSurfaceBaffles = -not [bool]$NoSideSurfaceBaffles
  freeCadExitCode = $freeCadExit
  freeCadOutput = @($freeCadOutput | ForEach-Object { [string]$_ })
  audit = $audit
}

if ($PassThru) {
  return [pscustomobject]$result
}

[pscustomobject]$result | Format-List generatedAtLocal,status,runDir,stepPath,summaryPath,freeCadExitCode
if ($audit) {
  $audit.checks | ForEach-Object {
    [pscustomobject]@{
      Name = $_.name
      Status = $_.status
      Summary = $_.summary
    }
  } | Format-Table -AutoSize
}

if ($FailOnError -and [string]$result.status -ne "pass") {
  exit 1
}
