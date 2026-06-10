param(
  [string]$DomainStep = "C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain.step",
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "openwater_domain_runs"),
  [string]$RunId = ("caeses44_wall_partition_label_step_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$FreeCadCmd = "",
  [double]$RotorRadiusMm = 247.65,
  [double]$RotorHalfLengthMm = 228.6,
  [double]$HubRadiusMm = 57.15,
  [double]$RadialTolMm = 3.0,
  [double]$LengthTolMm = 3.0,
  [double]$HubWallTolMm = 18.0,
  [string]$GearcaseName = "gearcase_solid",
  [switch]$GearcaseRequired,
  [switch]$ExportDetachedLabelSurfaces,
  [switch]$FailOnError,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$builder = Join-Path $PSScriptRoot "build-caeses44-wall-partition-label-step-freecad.py"
$runDir = Join-Path $OutputRoot $RunId
$outStep = Join-Path $runDir "labels.step"
$summaryPath = Join-Path $runDir "labels_summary.json"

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
if (-not (Test-Path -LiteralPath $DomainStep)) {
  throw "Domain STEP not found: $DomainStep"
}
if (-not (Test-Path -LiteralPath $builder)) {
  throw "Builder not found: $builder"
}

New-Item -ItemType Directory -Force -Path $runDir | Out-Null

$old = @{
  DomainStep = $env:CAESES_DOMAIN_STEP
  OutStep = $env:CAESES_LABEL_OUT_STEP
  Summary = $env:CAESES_LABEL_SUMMARY
  RotorRadius = $env:CAESES_ROTOR_RADIUS_MM
  RotorHalfLength = $env:CAESES_ROTOR_HALF_LENGTH_MM
  HubRadius = $env:CAESES_HUB_RADIUS_MM
  RadialTol = $env:CAESES_LABEL_RADIAL_TOL_MM
  LengthTol = $env:CAESES_LABEL_LENGTH_TOL_MM
  HubWallTol = $env:CAESES_LABEL_HUB_WALL_TOL_MM
  GearcaseName = $env:CAESES_GEARCASE_NAME
  GearcaseRequired = $env:CAESES_GEARCASE_REQUIRED
  ExportDetached = $env:CAESES_EXPORT_DETACHED_LABEL_SURFACES
}

try {
  $env:CAESES_DOMAIN_STEP = $DomainStep
  $env:CAESES_LABEL_OUT_STEP = $outStep
  $env:CAESES_LABEL_SUMMARY = $summaryPath
  $env:CAESES_ROTOR_RADIUS_MM = [string]$RotorRadiusMm
  $env:CAESES_ROTOR_HALF_LENGTH_MM = [string]$RotorHalfLengthMm
  $env:CAESES_HUB_RADIUS_MM = [string]$HubRadiusMm
  $env:CAESES_LABEL_RADIAL_TOL_MM = [string]$RadialTolMm
  $env:CAESES_LABEL_LENGTH_TOL_MM = [string]$LengthTolMm
  $env:CAESES_LABEL_HUB_WALL_TOL_MM = [string]$HubWallTolMm
  $env:CAESES_GEARCASE_NAME = $GearcaseName
  $env:CAESES_GEARCASE_REQUIRED = if ($GearcaseRequired) { "1" } else { "0" }
  $env:CAESES_EXPORT_DETACHED_LABEL_SURFACES = if ($ExportDetachedLabelSurfaces) { "1" } else { "0" }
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
  if ($null -eq $old.DomainStep) { Remove-Item Env:\CAESES_DOMAIN_STEP -ErrorAction SilentlyContinue } else { $env:CAESES_DOMAIN_STEP = $old.DomainStep }
  if ($null -eq $old.OutStep) { Remove-Item Env:\CAESES_LABEL_OUT_STEP -ErrorAction SilentlyContinue } else { $env:CAESES_LABEL_OUT_STEP = $old.OutStep }
  if ($null -eq $old.Summary) { Remove-Item Env:\CAESES_LABEL_SUMMARY -ErrorAction SilentlyContinue } else { $env:CAESES_LABEL_SUMMARY = $old.Summary }
  if ($null -eq $old.RotorRadius) { Remove-Item Env:\CAESES_ROTOR_RADIUS_MM -ErrorAction SilentlyContinue } else { $env:CAESES_ROTOR_RADIUS_MM = $old.RotorRadius }
  if ($null -eq $old.RotorHalfLength) { Remove-Item Env:\CAESES_ROTOR_HALF_LENGTH_MM -ErrorAction SilentlyContinue } else { $env:CAESES_ROTOR_HALF_LENGTH_MM = $old.RotorHalfLength }
  if ($null -eq $old.HubRadius) { Remove-Item Env:\CAESES_HUB_RADIUS_MM -ErrorAction SilentlyContinue } else { $env:CAESES_HUB_RADIUS_MM = $old.HubRadius }
  if ($null -eq $old.RadialTol) { Remove-Item Env:\CAESES_LABEL_RADIAL_TOL_MM -ErrorAction SilentlyContinue } else { $env:CAESES_LABEL_RADIAL_TOL_MM = $old.RadialTol }
  if ($null -eq $old.LengthTol) { Remove-Item Env:\CAESES_LABEL_LENGTH_TOL_MM -ErrorAction SilentlyContinue } else { $env:CAESES_LABEL_LENGTH_TOL_MM = $old.LengthTol }
  if ($null -eq $old.HubWallTol) { Remove-Item Env:\CAESES_LABEL_HUB_WALL_TOL_MM -ErrorAction SilentlyContinue } else { $env:CAESES_LABEL_HUB_WALL_TOL_MM = $old.HubWallTol }
  if ($null -eq $old.GearcaseName) { Remove-Item Env:\CAESES_GEARCASE_NAME -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_NAME = $old.GearcaseName }
  if ($null -eq $old.GearcaseRequired) { Remove-Item Env:\CAESES_GEARCASE_REQUIRED -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_REQUIRED = $old.GearcaseRequired }
  if ($null -eq $old.ExportDetached) { Remove-Item Env:\CAESES_EXPORT_DETACHED_LABEL_SURFACES -ErrorAction SilentlyContinue } else { $env:CAESES_EXPORT_DETACHED_LABEL_SURFACES = $old.ExportDetached }
}

$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
$status = if ($freeCadExit -eq 0 -and $summary -and [bool]$summary.success) { "pass" } else { "fail" }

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
