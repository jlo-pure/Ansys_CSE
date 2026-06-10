param(
  [Parameter(Mandatory = $true)]
  [string]$PropStep,
  [Parameter(Mandatory = $true)]
  [string]$GearcaseStep,
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "openwater_domain_runs"),
  [string]$RunId = ("caeses44_gearcase_domain_gate_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$FreeCadCmd = "",
  [double]$DiameterMm = 381.0,
  [double]$UpstreamDiameters = 3.0,
  [double]$DownstreamDiameters = 4.0,
  [double]$OuterRadiusDiameters = 4.0,
  [double]$RotorRadiusDiameters = 0.65,
  [double]$RotorHalfLengthDiameters = 0.60,
  [ValidateSet("X", "Z", "NegativeZ")]
  [string]$PropAxis = "Z",
  [ValidateSet("Same", "X", "Z", "NegativeZ")]
  [string]$GearcaseAxis = "Same",
  [ValidateSet("StationaryOnly", "CutBoth")]
  [string]$GearcaseRegionMode = "CutBoth",
  [double]$GearcaseOverlapTolMm3 = 1.0e-3,
  [double]$RotorRadiusMm = 247.65,
  [double]$RotorHalfLengthMm = 228.6,
  [double]$HubRadiusMm = 57.15,
  [switch]$FailOnError,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$domainBuilder = Join-Path $PSScriptRoot "build-caeses44-openwater-domain.ps1"
$labelBuilder = Join-Path $PSScriptRoot "build-caeses44-wall-partition-label-step.ps1"
$runDir = Join-Path $OutputRoot $RunId
$summaryPath = Join-Path $runDir "caeses44_gearcase_domain_gate_summary.json"

if (-not (Test-Path -LiteralPath $PropStep)) { throw "Prop STEP not found: $PropStep" }
if (-not (Test-Path -LiteralPath $GearcaseStep)) { throw "Gearcase STEP not found: $GearcaseStep" }
if (-not (Test-Path -LiteralPath $domainBuilder)) { throw "Domain builder not found: $domainBuilder" }
if (-not (Test-Path -LiteralPath $labelBuilder)) { throw "Wall label builder not found: $labelBuilder" }

New-Item -ItemType Directory -Force -Path $runDir | Out-Null

$domainRunId = "domain"
$labelRunId = "labels"
$domainResult = & $domainBuilder `
  -PropStep $PropStep `
  -GearcaseStep $GearcaseStep `
  -OutputRoot $runDir `
  -RunId $domainRunId `
  -FreeCadCmd $FreeCadCmd `
  -DiameterMm $DiameterMm `
  -UpstreamDiameters $UpstreamDiameters `
  -DownstreamDiameters $DownstreamDiameters `
  -OuterRadiusDiameters $OuterRadiusDiameters `
  -RotorRadiusDiameters $RotorRadiusDiameters `
  -RotorHalfLengthDiameters $RotorHalfLengthDiameters `
  -PropAxis $PropAxis `
  -GearcaseAxis $GearcaseAxis `
  -GearcaseRegionMode $GearcaseRegionMode `
  -GearcaseOverlapTolMm3 $GearcaseOverlapTolMm3 `
  -IncludeGearcaseSolid `
  -PassThru

$domainStatus = [string]$domainResult.status
$domainStep = [string]$domainResult.stepPath
$labelResult = $null
if ($domainStatus -eq "pass" -and (Test-Path -LiteralPath $domainStep)) {
  $labelResult = & $labelBuilder `
    -DomainStep $domainStep `
    -OutputRoot $runDir `
    -RunId $labelRunId `
    -FreeCadCmd $FreeCadCmd `
    -RotorRadiusMm $RotorRadiusMm `
    -RotorHalfLengthMm $RotorHalfLengthMm `
    -HubRadiusMm $HubRadiusMm `
    -GearcaseName "gearcase_solid" `
    -GearcaseRequired `
    -ExportDetachedLabelSurfaces `
    -PassThru
}

$labelStatus = if ($labelResult) { [string]$labelResult.status } else { "skipped" }
$domainSummary = if ($domainResult -and $domainResult.summary) { $domainResult.summary } else { $null }
$labelSummary = if ($labelResult -and $labelResult.summary) { $labelResult.summary } else { $null }

function Get-NumericProperty {
  param(
    $Object,
    [string]$Name,
    [double]$Default = 0.0
  )
  if ($null -eq $Object) { return $Default }
  $prop = $Object.PSObject.Properties[$Name]
  if ($null -eq $prop -or $null -eq $prop.Value -or [string]::IsNullOrWhiteSpace([string]$prop.Value)) { return $Default }
  return [double]$prop.Value
}

function Test-ArrayContainsValue {
  param($Array, [string]$Value)
  if ($null -eq $Array) { return $false }
  return [bool](@($Array) | Where-Object { [string]$_ -eq $Value } | Select-Object -First 1)
}

$cutAttempts = if ($domainSummary -and $domainSummary.cutAttempts) { @($domainSummary.cutAttempts) } else { @() }
$domainWarnings = if ($domainSummary -and $domainSummary.warnings) { @($domainSummary.warnings) } else { @() }
$exportedObjects = if ($domainSummary -and $domainSummary.exportedObjects) { @($domainSummary.exportedObjects) } else { @() }
$groupCounts = if ($labelSummary) { $labelSummary.groupCounts } else { $null }
$groupAreas = if ($labelSummary) { $labelSummary.groupAreasMm2 } else { $null }
$gearcaseOverlap = if ($domainSummary) { Get-NumericProperty -Object $domainSummary -Name "gearcaseRotorOverlapVolumeMm3" -Default ([double]::NaN) } else { [double]::NaN }
$gearcaseOverlapTol = if ($domainSummary) { Get-NumericProperty -Object $domainSummary -Name "gearcaseOverlapToleranceMm3" -Default $GearcaseOverlapTolMm3 } else { $GearcaseOverlapTolMm3 }
$gearcaseOverlapChecked = -not [double]::IsNaN($gearcaseOverlap)
$stationaryOnlyMode = [bool]($domainSummary -and [string]$domainSummary.gearcaseRegionMode -eq "stationary_only")
$cutBothMode = [bool]($domainSummary -and [string]$domainSummary.gearcaseRegionMode -eq "cut_both")
$gearcaseRotorOverlapWithinTolerance = [bool]($gearcaseOverlapChecked -and ($gearcaseOverlap -le $gearcaseOverlapTol))
$gearcaseSubtractedFromStationary = [bool]($cutAttempts | Where-Object { $_.label -eq "stationary_fluid_minus_gearcase" } | Select-Object -First 1)
$gearcaseCutFromRotating = [bool]($cutAttempts | Where-Object { $_.label -eq "rotating_fluid_minus_stationary_gearcase" } | Select-Object -First 1)
$gearcaseRotatingWarning = Test-ArrayContainsValue -Array $domainWarnings -Value "gearcase_cut_from_rotating_region_requires_stationary_wall_treatment"
$gearcaseRegionModeAccepted = [bool](
  ($stationaryOnlyMode -and $gearcaseRotorOverlapWithinTolerance -and (-not $gearcaseCutFromRotating)) -or
  ($cutBothMode -and $gearcaseCutFromRotating -and $gearcaseRotatingWarning)
)
$gearcaseLabelFound = [bool]($groupCounts -and ((Get-NumericProperty -Object $groupCounts -Name "gearcase_wall") -gt 0))
$propHubWallFound = [bool]($groupCounts -and ((Get-NumericProperty -Object $groupCounts -Name "prop_hub_wall") -gt 0))
$propBladeWallFound = [bool]($groupCounts -and ((Get-NumericProperty -Object $groupCounts -Name "prop_blade_wall") -gt 0))
$mrfInterfaceFound = [bool]($groupCounts -and ((Get-NumericProperty -Object $groupCounts -Name "mrf_interface") -gt 0))
$gearcaseWallAreaPositive = [bool]($groupAreas -and ((Get-NumericProperty -Object $groupAreas -Name "gearcase_wall") -gt 0.0))
$propWallAreaPositive = [bool]($labelSummary -and (Get-NumericProperty -Object $labelSummary -Name "propWallAreaMm2") -gt 0.0)
$detachedLabelStepExported = [bool]($labelSummary -and [bool]$labelSummary.outStepExists -and (Get-NumericProperty -Object $labelSummary -Name "outStepBytes") -gt 0)
$gearcaseSeparatedForLoadAccounting = [bool](
  $gearcaseLabelFound -and
  $gearcaseWallAreaPositive -and
  $propHubWallFound -and
  $propBladeWallFound -and
  $propWallAreaPositive -and
  $gearcaseRegionModeAccepted
)
$requiredChecks = [ordered]@{
  domainPass = $domainStatus -eq "pass"
  labelPass = $labelStatus -eq "pass"
  gearcaseRegionModeAccepted = $gearcaseRegionModeAccepted
  gearcaseSolidExported = Test-ArrayContainsValue -Array $exportedObjects -Value "gearcase_solid"
  gearcaseRotorOverlapChecked = $gearcaseOverlapChecked
  gearcaseSubtractedFromStationary = $gearcaseSubtractedFromStationary
  mrfInterfaceFound = $mrfInterfaceFound
  propHubWallFound = $propHubWallFound
  propBladeWallFound = $propBladeWallFound
  propWallAreaPositive = $propWallAreaPositive
  gearcaseLabelFound = $gearcaseLabelFound
  gearcaseWallAreaPositive = $gearcaseWallAreaPositive
  detachedLabelStepExported = $detachedLabelStepExported
  gearcaseSeparatedForLoadAccounting = $gearcaseSeparatedForLoadAccounting
}
$requiredCheckFailures = @($requiredChecks.GetEnumerator() | Where-Object { -not [bool]$_.Value } | ForEach-Object { [string]$_.Key })
$status = if ($requiredCheckFailures.Count -eq 0) { "pass" } else { "fail" }

$result = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  status = $status
  runDir = $runDir
  propStep = $PropStep
  gearcaseStep = $GearcaseStep
  domainStatus = $domainStatus
  labelStatus = $labelStatus
  domainRunDir = if ($domainResult) { [string]$domainResult.runDir } else { "" }
  domainStep = $domainStep
  domainSummaryPath = if ($domainResult) { [string]$domainResult.summaryPath } else { "" }
  labelRunDir = if ($labelResult) { [string]$labelResult.runDir } else { "" }
  labelStep = if ($labelResult) { [string]$labelResult.stepPath } else { "" }
  labelSummaryPath = if ($labelResult) { [string]$labelResult.summaryPath } else { "" }
  checks = [ordered]@{
    domainPass = $requiredChecks.domainPass
    labelPass = $requiredChecks.labelPass
    stationaryOnlyMode = $stationaryOnlyMode
    cutBothMode = $cutBothMode
    gearcaseRegionModeAccepted = $requiredChecks.gearcaseRegionModeAccepted
    gearcaseSolidExported = $requiredChecks.gearcaseSolidExported
    gearcaseRotorOverlapChecked = $requiredChecks.gearcaseRotorOverlapChecked
    gearcaseRotorOverlapVolumeMm3 = $gearcaseOverlap
    gearcaseRotorOverlapToleranceMm3 = $gearcaseOverlapTol
    gearcaseRotorOverlapWithinTolerance = $gearcaseRotorOverlapWithinTolerance
    gearcaseSubtractedFromStationary = $requiredChecks.gearcaseSubtractedFromStationary
    gearcaseCutFromRotating = $gearcaseCutFromRotating
    gearcaseNotCutFromRotating = -not $gearcaseCutFromRotating
    rotatingGearcaseRequiresStationaryWallTreatment = $gearcaseRotatingWarning
    noRotatingGearcaseWarning = -not $gearcaseRotatingWarning
    mrfInterfaceFound = $requiredChecks.mrfInterfaceFound
    propHubWallFound = $requiredChecks.propHubWallFound
    propBladeWallFound = $requiredChecks.propBladeWallFound
    propWallAreaPositive = $requiredChecks.propWallAreaPositive
    gearcaseLabelFound = $requiredChecks.gearcaseLabelFound
    gearcaseWallAreaPositive = $requiredChecks.gearcaseWallAreaPositive
    detachedLabelStepExported = $requiredChecks.detachedLabelStepExported
    gearcaseSeparatedForLoadAccounting = $requiredChecks.gearcaseSeparatedForLoadAccounting
    failedChecks = $requiredCheckFailures
    readyForFluentMeshGate = $false
    readyForWorkbenchActContinuation = $status -eq "pass"
    readyForDoeRso = $false
  }
  loadAccounting = [ordered]@{
    propOnlyCoefficientSurfaces = @("prop_hub_wall", "prop_blade_wall")
    propOnlyShaftTorqueSurfaces = @("prop_hub_wall", "prop_blade_wall")
    stationaryInstalledSurfaces = @("gearcase_wall")
    gearcaseExcludedFromPropCoefficientSurfaces = $gearcaseSeparatedForLoadAccounting
    gearcaseExcludedFromShaftTorque = $gearcaseSeparatedForLoadAccounting
    readyForSeparatedInstalledReporting = $gearcaseSeparatedForLoadAccounting
  }
  industryDecision = "Static geometry/domain gate only. It accepts either a stationary-only gearcase outside the rotating cylinder, or a CutBoth installed-nose topology where the stationary gearcase wall is cut out of the rotating fluid and explicitly flagged for absolute-stationary wall treatment in Fluent. It still requires separate gearcase_wall labeling, prop hub/blade/MRF label recovery, separated prop-only versus installed-load accounting, and detached label-surface export before ACT refresh. Run Fluent wall-zone recovery, mesh, y+, signed MRF, and separated load-reporting gates before DOE/RSO."
}

$result | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $summaryPath -Encoding ASCII

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $runDir
    SummaryPath = $summaryPath
    Summary = ($result | ConvertTo-Json -Depth 12 | ConvertFrom-Json)
  }
}

[pscustomobject]$result | Format-List
if ($FailOnError -and $status -ne "pass") {
  exit 1
}
