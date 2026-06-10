param(
  [string]$PropStep = "C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_step_export_syntax_probe_20260527_024022\caeses_15x23p_final_exportStep.step",
  [string]$GearcaseStep = "",
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "openwater_domain_runs"),
  [string]$RunId = ("caeses44_15x23p_full_openwater_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$FreeCadCmd = "",
  [double]$DiameterMm = 381.0,
  [double]$UpstreamDiameters = 3.0,
  [double]$DownstreamDiameters = 4.0,
  [double]$OuterRadiusDiameters = 4.0,
  [double]$RotorRadiusDiameters = 0.65,
  [double]$RotorHalfLengthDiameters = 0.60,
  [ValidateSet("X", "Z", "NegativeZ")]
  [string]$PropAxis = "X",
  [ValidateSet("Same", "X", "Z", "NegativeZ")]
  [string]$GearcaseAxis = "Same",
  [ValidateSet("StationaryOnly", "CutBoth")]
  [string]$GearcaseRegionMode = "StationaryOnly",
  [double]$GearcaseOverlapTolMm3 = 1.0e-3,
  [switch]$IncludePropSolid,
  [switch]$IncludeGearcaseSolid,
  [switch]$FailOnError,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$builder = Join-Path $PSScriptRoot "build-caeses44-openwater-domain-freecad.py"
$runDir = Join-Path $OutputRoot $RunId
$outStep = Join-Path $runDir "caeses44_15x23p_openwater_domain.step"
$summaryPath = Join-Path $runDir "caeses44_15x23p_openwater_domain_summary.json"

if ([string]::IsNullOrWhiteSpace($FreeCadCmd)) {
  $freeCadCommand = Get-Command freecadcmd -ErrorAction SilentlyContinue
  if ($freeCadCommand) {
    $FreeCadCmd = $freeCadCommand.Source
  }
  else {
    $knownPath = "C:\Users\ohara\AppData\Local\Programs\FreeCAD 1.1\bin\freecadcmd.exe"
    if (Test-Path -LiteralPath $knownPath) {
      $FreeCadCmd = $knownPath
    }
  }
}

if ([string]::IsNullOrWhiteSpace($FreeCadCmd) -or -not (Test-Path -LiteralPath $FreeCadCmd)) {
  throw "FreeCADCmd was not found. Pass -FreeCadCmd with the full path."
}
if (-not (Test-Path -LiteralPath $PropStep)) {
  throw "Prop STEP not found: $PropStep"
}
if (-not [string]::IsNullOrWhiteSpace($GearcaseStep) -and -not (Test-Path -LiteralPath $GearcaseStep)) {
  throw "Gearcase STEP not found: $GearcaseStep"
}
if (-not (Test-Path -LiteralPath $builder)) {
  throw "Builder not found: $builder"
}

New-Item -ItemType Directory -Force -Path $runDir | Out-Null

$old = @{
  Prop = $env:CAESES_PROP_STEP
  Gearcase = $env:CAESES_GEARCASE_STEP
  Out = $env:CAESES_OUT_STEP
  Summary = $env:CAESES_DOMAIN_SUMMARY
  Diameter = $env:CAESES_DIAMETER_MM
  Upstream = $env:CAESES_UPSTREAM_DIAMETERS
  Downstream = $env:CAESES_DOWNSTREAM_DIAMETERS
  OuterRadius = $env:CAESES_OUTER_RADIUS_DIAMETERS
  RotorRadius = $env:CAESES_ROTOR_RADIUS_DIAMETERS
  RotorHalfLength = $env:CAESES_ROTOR_HALF_LENGTH_DIAMETERS
  PropAxis = $env:CAESES_PROP_AXIS
  GearcaseAxis = $env:CAESES_GEARCASE_AXIS
  GearcaseRegionMode = $env:CAESES_GEARCASE_REGION_MODE
  GearcaseOverlapTol = $env:CAESES_GEARCASE_OVERLAP_TOL_MM3
  IncludePropSolid = $env:CAESES_INCLUDE_PROP_SOLID
  IncludeGearcaseSolid = $env:CAESES_INCLUDE_GEARCASE_SOLID
}

try {
  $env:CAESES_PROP_STEP = $PropStep
  $env:CAESES_GEARCASE_STEP = $GearcaseStep
  $env:CAESES_OUT_STEP = $outStep
  $env:CAESES_DOMAIN_SUMMARY = $summaryPath
  $env:CAESES_DIAMETER_MM = [string]$DiameterMm
  $env:CAESES_UPSTREAM_DIAMETERS = [string]$UpstreamDiameters
  $env:CAESES_DOWNSTREAM_DIAMETERS = [string]$DownstreamDiameters
  $env:CAESES_OUTER_RADIUS_DIAMETERS = [string]$OuterRadiusDiameters
  $env:CAESES_ROTOR_RADIUS_DIAMETERS = [string]$RotorRadiusDiameters
  $env:CAESES_ROTOR_HALF_LENGTH_DIAMETERS = [string]$RotorHalfLengthDiameters
  $env:CAESES_PROP_AXIS = $PropAxis.ToLowerInvariant()
  $env:CAESES_GEARCASE_AXIS = $GearcaseAxis.ToLowerInvariant()
  $env:CAESES_GEARCASE_REGION_MODE = if ($GearcaseRegionMode -eq "CutBoth") { "cut_both" } else { "stationary_only" }
  $env:CAESES_GEARCASE_OVERLAP_TOL_MM3 = [string]$GearcaseOverlapTolMm3
  $env:CAESES_INCLUDE_PROP_SOLID = if ($IncludePropSolid) { "1" } else { "0" }
  $env:CAESES_INCLUDE_GEARCASE_SOLID = if ($IncludeGearcaseSolid) { "1" } else { "0" }
  $scriptCommand = "exec(open(r'$builder', 'r', encoding='utf-8').read())"
  $previousErrorActionPreference = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  try {
    $freeCadOutput = $scriptCommand | & $FreeCadCmd -c 2>&1
    $freeCadExit = $LASTEXITCODE
  }
  finally {
    $ErrorActionPreference = $previousErrorActionPreference
  }
}
finally {
  if ($null -eq $old.Prop) { Remove-Item Env:\CAESES_PROP_STEP -ErrorAction SilentlyContinue } else { $env:CAESES_PROP_STEP = $old.Prop }
  if ($null -eq $old.Gearcase) { Remove-Item Env:\CAESES_GEARCASE_STEP -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_STEP = $old.Gearcase }
  if ($null -eq $old.Out) { Remove-Item Env:\CAESES_OUT_STEP -ErrorAction SilentlyContinue } else { $env:CAESES_OUT_STEP = $old.Out }
  if ($null -eq $old.Summary) { Remove-Item Env:\CAESES_DOMAIN_SUMMARY -ErrorAction SilentlyContinue } else { $env:CAESES_DOMAIN_SUMMARY = $old.Summary }
  if ($null -eq $old.Diameter) { Remove-Item Env:\CAESES_DIAMETER_MM -ErrorAction SilentlyContinue } else { $env:CAESES_DIAMETER_MM = $old.Diameter }
  if ($null -eq $old.Upstream) { Remove-Item Env:\CAESES_UPSTREAM_DIAMETERS -ErrorAction SilentlyContinue } else { $env:CAESES_UPSTREAM_DIAMETERS = $old.Upstream }
  if ($null -eq $old.Downstream) { Remove-Item Env:\CAESES_DOWNSTREAM_DIAMETERS -ErrorAction SilentlyContinue } else { $env:CAESES_DOWNSTREAM_DIAMETERS = $old.Downstream }
  if ($null -eq $old.OuterRadius) { Remove-Item Env:\CAESES_OUTER_RADIUS_DIAMETERS -ErrorAction SilentlyContinue } else { $env:CAESES_OUTER_RADIUS_DIAMETERS = $old.OuterRadius }
  if ($null -eq $old.RotorRadius) { Remove-Item Env:\CAESES_ROTOR_RADIUS_DIAMETERS -ErrorAction SilentlyContinue } else { $env:CAESES_ROTOR_RADIUS_DIAMETERS = $old.RotorRadius }
  if ($null -eq $old.RotorHalfLength) { Remove-Item Env:\CAESES_ROTOR_HALF_LENGTH_DIAMETERS -ErrorAction SilentlyContinue } else { $env:CAESES_ROTOR_HALF_LENGTH_DIAMETERS = $old.RotorHalfLength }
  if ($null -eq $old.PropAxis) { Remove-Item Env:\CAESES_PROP_AXIS -ErrorAction SilentlyContinue } else { $env:CAESES_PROP_AXIS = $old.PropAxis }
  if ($null -eq $old.GearcaseAxis) { Remove-Item Env:\CAESES_GEARCASE_AXIS -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_AXIS = $old.GearcaseAxis }
  if ($null -eq $old.GearcaseRegionMode) { Remove-Item Env:\CAESES_GEARCASE_REGION_MODE -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_REGION_MODE = $old.GearcaseRegionMode }
  if ($null -eq $old.GearcaseOverlapTol) { Remove-Item Env:\CAESES_GEARCASE_OVERLAP_TOL_MM3 -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_OVERLAP_TOL_MM3 = $old.GearcaseOverlapTol }
  if ($null -eq $old.IncludePropSolid) { Remove-Item Env:\CAESES_INCLUDE_PROP_SOLID -ErrorAction SilentlyContinue } else { $env:CAESES_INCLUDE_PROP_SOLID = $old.IncludePropSolid }
  if ($null -eq $old.IncludeGearcaseSolid) { Remove-Item Env:\CAESES_INCLUDE_GEARCASE_SOLID -ErrorAction SilentlyContinue } else { $env:CAESES_INCLUDE_GEARCASE_SOLID = $old.IncludeGearcaseSolid }
}
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
$status = if ($freeCadExit -eq 0 -and (Test-Path -LiteralPath $outStep) -and $summary -and [bool]$summary.success) { "pass" } else { "fail" }

$result = [pscustomobject]@{
  generatedAtLocal = (Get-Date).ToString("s")
  status = $status
  runDir = $runDir
  stepPath = $outStep
  summaryPath = $summaryPath
  freeCadCmd = $FreeCadCmd
  freeCadExitCode = $freeCadExit
  summary = $summary
  freeCadOutput = @($freeCadOutput | ForEach-Object { [string]$_ })
}

if ($PassThru) {
  return $result
}

$result | Format-List generatedAtLocal,status,runDir,stepPath,summaryPath,freeCadExitCode
if ($FailOnError -and $status -ne "pass") {
  exit 1
}
