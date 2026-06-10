param(
  [string]$PropFdbRemotePath = "C:\caeses\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [string[]]$CandidateObjectPath = @(
    "|02_solid|gearcase:gearcase_final",
    "|02_solid|gearcase:gearcase_solid",
    "|02_solid|gearcase_final",
    "|02_solid|gearcase|gearcase_final",
    "|02_solid|gearcase_solid",
    "|02_solid|gearcase|gearcase_solid",
    "|02_solid|gearcase",
    "|02_solid|gearcase|nose_surface",
    "|02_solid|nosecone",
    "|02_solid|nose_cone",
    "|02_solid|hub|gearcase",
    "|02_solid|hub|nosecone",
    "|02_solid|hub",
    "|02_solid|final"
  ),
  [ValidateSet("step", "sat")]
  [string]$ExportFormat = "step",
  [string]$OutputGeometryPrefix = "gearcase_handoff",
  [int]$TimeoutSec = 240,
  [int]$MinFileAgeSec = 10,
  [string]$FreeCadCmd = "",
  [string]$SkipProbeIfFdbUnchangedSinceUtc = "2026-05-27T04:39:12",
  [switch]$RunProbe,
  [switch]$RunDomainGate,
  [switch]$ForceProbeUnchangedFdb,
  [switch]$FailOnBlocked,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

if ($RunDomainGate -and -not $RunProbe) {
  throw "-RunDomainGate requires -RunProbe because domain gating needs exported prop and gearcase geometry."
}
if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }
if ($MinFileAgeSec -lt 0) { throw "MinFileAgeSec cannot be negative." }
if ($CandidateObjectPath.Count -eq 0) { throw "At least one CandidateObjectPath is required." }

$postSaveGate = Join-Path $PSScriptRoot "invoke-caeses44-smooth-nosecone-postsave-gate.ps1"
if (-not (Test-Path -LiteralPath $postSaveGate)) { throw "Post-save gate not found: $postSaveGate" }

if (-not $RunId) {
  $RunId = "caeses44_gearcase_handoff_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
$summaryPath = Join-Path $localRunDir "gearcase_handoff_summary.json"
$csvPath = Join-Path $localRunDir "gearcase_handoff_summary.csv"

function Get-ObjectValue {
  param(
    $Object,
    [Parameter(Mandatory = $true)][string]$Name,
    $Default = $null
  )
  if ($null -eq $Object) { return $Default }
  if ($Object -is [System.Collections.IDictionary] -and $Object.Contains($Name)) {
    return $Object[$Name]
  }
  $property = $Object.PSObject.Properties | Where-Object { $_.Name -eq $Name } | Select-Object -First 1
  if ($property) { return $property.Value }
  return $Default
}

function ConvertTo-EvidenceStatus {
  param($Value)
  if ($null -eq $Value) { return "not_available" }
  if ([bool]$Value) { return "pass" }
  return "fail"
}

function Get-ShapeAcceptanceEvidence {
  param(
    $ShapeGate,
    [string]$UnavailableReason = ""
  )
  $summaryPathText = if ($ShapeGate) { [string](Get-ObjectValue $ShapeGate "summaryPath" "") } else { "" }
  $evidence = [ordered]@{
    status = if ($ShapeGate) { [string](Get-ObjectValue $ShapeGate "status" "not_run") } else { "not_run" }
    summaryPath = $summaryPathText
    gearcaseStep = if ($ShapeGate) { [string](Get-ObjectValue $ShapeGate "gearcaseStep" "") } else { "" }
    readyForDomainGate = if ($ShapeGate) { [bool](Get-ObjectValue $ShapeGate "readyForDomainGate" $false) } else { $false }
    evidenceAvailable = $false
    unavailableReason = $UnavailableReason
    centerBoreClosedAtRoot = $null
    rootCenterlineSolid = $null
    radialEnvelopeCoversHub = $null
    rootEndCoversHubFace = $null
    radialEnvelopeMatchesHub = $null
    radiusProfileMostlyTapered = $null
    radiusProfileNoAbruptKink = $null
    smoothNoseRadiusProfile = $null
    radiusProfileMatchesIntendedEnvelope = $null
    shapeValid = $null
    isSolidBody = $null
    hasSolidVolume = $null
    targetCenterBoreClosedAtRoot = ""
    minRootFaceCoverageRadiusMm = $null
    radialMaxMm = $null
    endRadialMaxMm = $null
    radiusProfileMaxReverseGrowthMm = $null
    radiusProfileMaxAdjacentDropMm = $null
    radiusProfileEnvelopeMaxAbsErrorMm = $null
    radiusProfileEnvelopeMaxOversizeMm = $null
    radiusProfileEnvelopeMaxUndersizeMm = $null
    maxProfileEnvelopeErrorMm = $null
    radiusProfilePopulatedBinCount = $null
    radiusProfilePeakBinIndex = $null
    rootProbeX = $null
    rootProbeAxialInsetMm = $null
    modelFidelityClass = ""
    modelFidelityNotFullLowerUnit = $null
  }
  if ([string]::IsNullOrWhiteSpace($summaryPathText) -or -not (Test-Path -LiteralPath $summaryPathText)) {
    return $evidence
  }
  try {
    $shapeSummary = Get-Content -Raw -LiteralPath $summaryPathText | ConvertFrom-Json
    $checks = Get-ObjectValue $shapeSummary "checks" $null
    $shape = Get-ObjectValue $shapeSummary "shape" $null
    $targets = Get-ObjectValue $shapeSummary "targets" $null
    $modelFidelity = Get-ObjectValue $shapeSummary "modelFidelity" $null
    $evidence.status = [string](Get-ObjectValue $shapeSummary "status" $evidence.status)
    $evidence.gearcaseStep = [string](Get-ObjectValue $shapeSummary "gearcaseStep" $evidence.gearcaseStep)
    $evidence.evidenceAvailable = $true
    $evidence.unavailableReason = ""
    $evidence.centerBoreClosedAtRoot = Get-ObjectValue $checks "centerBoreClosedAtRoot" (Get-ObjectValue $shape "centerBoreClosedAtRoot" $null)
    $evidence.rootCenterlineSolid = Get-ObjectValue $checks "rootCenterlineSolid" (Get-ObjectValue $shape "rootCenterlineSolid" $null)
    $evidence.radialEnvelopeCoversHub = Get-ObjectValue $checks "radialEnvelopeCoversHub" $null
    $evidence.rootEndCoversHubFace = Get-ObjectValue $checks "rootEndCoversHubFace" $null
    $evidence.radialEnvelopeMatchesHub = Get-ObjectValue $checks "radialEnvelopeMatchesHub" $null
    $evidence.radiusProfileMostlyTapered = Get-ObjectValue $checks "radiusProfileMostlyTapered" $null
    $evidence.radiusProfileNoAbruptKink = Get-ObjectValue $checks "radiusProfileNoAbruptKink" $null
    $evidence.smoothNoseRadiusProfile = Get-ObjectValue $checks "smoothNoseRadiusProfile" $null
    $evidence.radiusProfileMatchesIntendedEnvelope = Get-ObjectValue $checks "radiusProfileMatchesIntendedEnvelope" $null
    $evidence.shapeValid = Get-ObjectValue $checks "shapeValid" $null
    $evidence.isSolidBody = Get-ObjectValue $checks "isSolidBody" $null
    $evidence.hasSolidVolume = Get-ObjectValue $checks "hasSolidVolume" $null
    $evidence.targetCenterBoreClosedAtRoot = [string](Get-ObjectValue $targets "centerBoreClosedAtRoot" "")
    $evidence.minRootFaceCoverageRadiusMm = Get-ObjectValue $targets "minRootFaceCoverageRadiusMm" $null
    $evidence.radialMaxMm = Get-ObjectValue $shape "radialMaxMm" $null
    $evidence.endRadialMaxMm = Get-ObjectValue $shape "endRadialMaxMm" $null
    $evidence.radiusProfileMaxReverseGrowthMm = Get-ObjectValue $shape "radiusProfileMaxReverseGrowthMm" $null
    $evidence.radiusProfileMaxAdjacentDropMm = Get-ObjectValue $shape "radiusProfileMaxAdjacentDropMm" $null
    $evidence.radiusProfileEnvelopeMaxAbsErrorMm = Get-ObjectValue $shape "radiusProfileEnvelopeMaxAbsErrorMm" $null
    $evidence.radiusProfileEnvelopeMaxOversizeMm = Get-ObjectValue $shape "radiusProfileEnvelopeMaxOversizeMm" $null
    $evidence.radiusProfileEnvelopeMaxUndersizeMm = Get-ObjectValue $shape "radiusProfileEnvelopeMaxUndersizeMm" $null
    $evidence.maxProfileEnvelopeErrorMm = Get-ObjectValue $targets "maxProfileEnvelopeErrorMm" $null
    $evidence.radiusProfilePopulatedBinCount = Get-ObjectValue $shape "radiusProfilePopulatedBinCount" $null
    $evidence.radiusProfilePeakBinIndex = Get-ObjectValue $shape "radiusProfilePeakBinIndex" $null
    $evidence.rootProbeX = Get-ObjectValue $shape "rootProbeX" $null
    $evidence.rootProbeAxialInsetMm = Get-ObjectValue $shape "rootProbeAxialInsetMm" $null
    $evidence.modelFidelityClass = [string](Get-ObjectValue $modelFidelity "class" "")
    $evidence.modelFidelityNotFullLowerUnit = Get-ObjectValue $modelFidelity "notFullLowerUnit" $null
  } catch {
    $evidence.evidenceAvailable = $false
    $evidence.unavailableReason = "shape_summary_read_failed: $($_.Exception.Message)"
  }
  return $evidence
}

function Write-HandoffSummary {
  param(
    [Parameter(Mandatory = $true)]$Summary,
    [Parameter(Mandatory = $true)][string]$SummaryPath,
    [Parameter(Mandatory = $true)][string]$CsvPath
  )
  $Summary | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $SummaryPath -Encoding ASCII
  $rows = [System.Collections.Generic.List[object]]::new()
  $rows.Add([pscustomobject]@{ type = "handoff"; name = "status"; status = [string]$Summary.status; value = [string]$Summary.localRunDir }) | Out-Null
  $rows.Add([pscustomobject]@{ type = "safety"; name = "run_probe"; status = if ($Summary.runProbe) { "enabled" } else { "disabled" }; value = [string]$Summary.runProbe }) | Out-Null
  $rows.Add([pscustomobject]@{ type = "safety"; name = "run_domain_gate"; status = if ($Summary.runDomainGate) { "enabled" } else { "disabled" }; value = [string]$Summary.runDomainGate }) | Out-Null
  if ($Summary.preflight) {
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "status"; status = [string]$Summary.preflight.status; value = [string]$Summary.preflight.summaryPath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "fdb"; status = if ($Summary.preflight.fdbExists) { "present" } else { "missing" }; value = [string]$Summary.propFdbRemotePath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "pid"; status = if ($Summary.preflight.pidExists) { "present" } else { "absent" }; value = "C:\caeses\propeller.pid" }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "caeses_process_count"; status = if ([int]$Summary.preflight.caesesProcessCount -eq 0) { "clear" } else { "open" }; value = [string]$Summary.preflight.caesesProcessCount }) | Out-Null
  }
  if ($Summary.probe) {
    $rows.Add([pscustomobject]@{ type = "probe"; name = "status"; status = [string]$Summary.probe.status; value = [string]$Summary.probe.summaryPath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "probe"; name = "dedicated_gearcase_found"; status = if ($Summary.probe.dedicatedGearcaseFound) { "pass" } else { "blocked" }; value = [string]$Summary.probe.productionObjectPath }) | Out-Null
  }
  if ($Summary.shapeGate) {
    $rows.Add([pscustomobject]@{ type = "shape_gate"; name = "status"; status = [string]$Summary.shapeGate.status; value = [string]$Summary.shapeGate.summaryPath }) | Out-Null
  }
  if ($Summary.shapeAcceptanceEvidence) {
    $evidence = $Summary.shapeAcceptanceEvidence
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "available"; status = if ($evidence.evidenceAvailable) { "available" } else { "not_available" }; value = [string]$evidence.summaryPath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "center_bore_closed_at_root"; status = ConvertTo-EvidenceStatus $evidence.centerBoreClosedAtRoot; value = [string]$evidence.centerBoreClosedAtRoot }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "root_centerline_solid"; status = ConvertTo-EvidenceStatus $evidence.rootCenterlineSolid; value = [string]$evidence.rootCenterlineSolid }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "radial_envelope_covers_hub"; status = ConvertTo-EvidenceStatus $evidence.radialEnvelopeCoversHub; value = [string]$evidence.radialEnvelopeCoversHub }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "root_end_covers_hub_face"; status = ConvertTo-EvidenceStatus $evidence.rootEndCoversHubFace; value = [string]$evidence.rootEndCoversHubFace }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "radius_profile_mostly_tapered"; status = ConvertTo-EvidenceStatus $evidence.radiusProfileMostlyTapered; value = [string]$evidence.radiusProfileMostlyTapered }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "radius_profile_no_abrupt_kink"; status = ConvertTo-EvidenceStatus $evidence.radiusProfileNoAbruptKink; value = [string]$evidence.radiusProfileNoAbruptKink }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "smooth_nose_radius_profile"; status = ConvertTo-EvidenceStatus $evidence.smoothNoseRadiusProfile; value = [string]$evidence.smoothNoseRadiusProfile }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "intended_profile_envelope"; status = ConvertTo-EvidenceStatus $evidence.radiusProfileMatchesIntendedEnvelope; value = "radiusProfileMatchesIntendedEnvelope=$($evidence.radiusProfileMatchesIntendedEnvelope); maxAbsErrorMm=$($evidence.radiusProfileEnvelopeMaxAbsErrorMm); targetMaxErrorMm=$($evidence.maxProfileEnvelopeErrorMm)" }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "solid_body"; status = ConvertTo-EvidenceStatus $evidence.isSolidBody; value = [string]$evidence.isSolidBody }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "model_fidelity_class"; status = if ([string]::IsNullOrWhiteSpace([string]$evidence.modelFidelityClass)) { "not_available" } else { "available" }; value = [string]$evidence.modelFidelityClass }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "shape_evidence"; name = "not_full_lower_unit"; status = ConvertTo-EvidenceStatus $evidence.modelFidelityNotFullLowerUnit; value = [string]$evidence.modelFidelityNotFullLowerUnit }) | Out-Null
  }
  if ($Summary.domainGate) {
    $rows.Add([pscustomobject]@{ type = "domain_gate"; name = "status"; status = [string]$Summary.domainGate.status; value = [string]$Summary.domainGate.summaryPath }) | Out-Null
  }
  $rows | Export-Csv -LiteralPath $CsvPath -NoTypeInformation
}

function ConvertTo-UtcDateTime {
  param([string]$Text)
  if ([string]::IsNullOrWhiteSpace($Text)) { return $null }
  $styles = [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal
  try {
    return ([DateTimeOffset]::Parse($Text, [Globalization.CultureInfo]::InvariantCulture, $styles)).UtcDateTime
  } catch {
    return $null
  }
}

function ConvertTo-PowerShellSingleQuotedArg {
  param([string]$Text)
  return "'" + ([string]$Text).Replace("'", "''") + "'"
}

$preflightRunId = "${RunId}_preflight"
$preflightResult = & $postSaveGate `
  -PropFdbRemotePath $PropFdbRemotePath `
  -ConfigPath $ConfigPath `
  -OutputRoot $OutputRoot `
  -RunId $preflightRunId `
  -CaesesCrtExe $CaesesCrtExe `
  -CandidateObjectPath $CandidateObjectPath `
  -ExportFormat $ExportFormat `
  -OutputGeometryPrefix $OutputGeometryPrefix `
  -TimeoutSec $TimeoutSec `
  -MinFileAgeSec $MinFileAgeSec `
  -PreflightOnly `
  -PassThru

$preflightSummary = $preflightResult.Summary
$preflightReady = [string]$preflightSummary.status -eq "PREFLIGHT_READY_NO_PROBE"
$handoffScriptPath = Join-Path $PSScriptRoot "invoke-caeses44-gearcase-handoff-runner.ps1"
$quotedHandoffScriptPath = ConvertTo-PowerShellSingleQuotedArg $handoffScriptPath
$quotedPropFdbRemotePath = ConvertTo-PowerShellSingleQuotedArg $PropFdbRemotePath
$quotedSkipProbeTimestamp = ConvertTo-PowerShellSingleQuotedArg $SkipProbeIfFdbUnchangedSinceUtc
$manualProbeRunId = "${RunId}_after_manual_save"
$manualDomainRunId = "${RunId}_after_manual_save_domain"
$nextProbeCommand = (
  "& $quotedHandoffScriptPath -PropFdbRemotePath $quotedPropFdbRemotePath " +
  "-RunId $(ConvertTo-PowerShellSingleQuotedArg $manualProbeRunId) " +
  "-RunProbe -SkipProbeIfFdbUnchangedSinceUtc $quotedSkipProbeTimestamp -PassThru"
)
$nextDomainCommand = (
  "& $quotedHandoffScriptPath -PropFdbRemotePath $quotedPropFdbRemotePath " +
  "-RunId $(ConvertTo-PowerShellSingleQuotedArg $manualDomainRunId) " +
  "-RunProbe -RunDomainGate -SkipProbeIfFdbUnchangedSinceUtc $quotedSkipProbeTimestamp -PassThru"
)

$summary = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  status = if ($preflightReady) { "PREFLIGHT_READY_WAITING_FOR_RUNPROBE" } else { "BLOCKED_PREFLIGHT" }
  runId = $RunId
  localRunDir = $localRunDir
  propFdbRemotePath = $PropFdbRemotePath
  outputRoot = $OutputRoot
  runProbe = [bool]$RunProbe
  runDomainGate = [bool]$RunDomainGate
  skipProbeIfFdbUnchangedSinceUtc = $SkipProbeIfFdbUnchangedSinceUtc
  forceProbeUnchangedFdb = [bool]$ForceProbeUnchangedFdb
  candidateObjectPaths = @($CandidateObjectPath)
  requiredManualEdit = [ordered]@{
    preferredObjectPath = "|02_solid|gearcase_final"
    requiredSourcePath = $PropFdbRemotePath
    requiredFdbNewerThanUtc = $SkipProbeIfFdbUnchangedSinceUtc
    requiredObjectType = "dedicated stationary BRep/solid gearcase or smooth nose-cone fairing"
    rejectedObjectPaths = @("|02_solid|hub", "|02_solid|final")
    requiredWallIdentity = "gearcase_wall"
    requiredCaesesStateBeforeProbe = "saved and closed; no CAESES process and no propeller.pid"
    nextProbeCommand = $nextProbeCommand
    nextDomainCommand = $nextDomainCommand
    operatorStepsPath = "C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.md"
  }
  preflight = [ordered]@{
    status = [string]$preflightSummary.status
    runId = $preflightRunId
    localRunDir = [string]$preflightResult.LocalRunDir
    summaryPath = [string]$preflightResult.SummaryPath
    csvPath = [string]$preflightResult.CsvPath
    fdbExists = [bool]$preflightSummary.preflight.fdbExists
    fdbLastWriteTimeUtc = [string]$preflightSummary.preflight.fdbLastWriteTimeUtc
    pidExists = [bool]$preflightSummary.preflight.pidExists
    caesesProcessCount = [int]$preflightSummary.preflight.caesesProcessCount
    blockedReasons = @($preflightSummary.blockedReasons)
  }
  probe = $null
  shapeGate = $null
  shapeAcceptanceEvidence = $null
  domainGate = $null
  readyForFluentMeshGate = $false
  readyForWorkbenchActContinuation = $false
  readyForDoeRso = $false
  industryDecision = "Preflight is always run first and CAESES batch is launched only when -RunProbe is explicit. Use only a dedicated stationary gearcase/nose-cone export, never |02_solid|hub or |02_solid|final. Shape acceptance must pass before the stationary-domain and CFD gates."
}

if (-not $preflightReady) {
  Write-HandoffSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath
  if ($PassThru) {
    return [pscustomobject]@{ LocalRunDir = $localRunDir; SummaryPath = $summaryPath; CsvPath = $csvPath; Summary = ($summary | ConvertTo-Json -Depth 30 | ConvertFrom-Json) }
  }
  [pscustomobject]$summary | Format-List
  if ($FailOnBlocked) { exit 2 }
  return
}

if (-not $RunProbe) {
  Write-HandoffSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath
  if ($PassThru) {
    return [pscustomobject]@{ LocalRunDir = $localRunDir; SummaryPath = $summaryPath; CsvPath = $csvPath; Summary = ($summary | ConvertTo-Json -Depth 30 | ConvertFrom-Json) }
  }
  [pscustomobject]$summary | Format-List
  return
}

$currentFdbLastWriteTimeUtc = [string]$summary.preflight.fdbLastWriteTimeUtc
$hasSkipThreshold = -not ([string]::IsNullOrWhiteSpace($SkipProbeIfFdbUnchangedSinceUtc))
$hasCurrentFdbTimestamp = -not ([string]::IsNullOrWhiteSpace($currentFdbLastWriteTimeUtc))
if ((-not $ForceProbeUnchangedFdb) -and $hasSkipThreshold -and $hasCurrentFdbTimestamp) {
  $skipUnchangedProbe = $false
  $currentFdbUtc = ConvertTo-UtcDateTime $currentFdbLastWriteTimeUtc
  $blockedProbeUtc = ConvertTo-UtcDateTime $SkipProbeIfFdbUnchangedSinceUtc
  if (($null -ne $currentFdbUtc) -and ($null -ne $blockedProbeUtc)) {
    $skipUnchangedProbe = $currentFdbUtc -le $blockedProbeUtc
  } else {
    $skipUnchangedProbe = [string]::CompareOrdinal($currentFdbLastWriteTimeUtc, $SkipProbeIfFdbUnchangedSinceUtc) -le 0
  }
  if ($skipUnchangedProbe) {
    $summary.status = "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
    $summary.probe = [ordered]@{
      status = "SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
      dedicatedGearcaseFound = $false
      productionObjectPath = ""
      currentFdbLastWriteTimeUtc = $currentFdbLastWriteTimeUtc
      skipProbeIfFdbUnchangedSinceUtc = $SkipProbeIfFdbUnchangedSinceUtc
      forceProbeUnchangedFdb = [bool]$ForceProbeUnchangedFdb
      requiredManualEdit = $summary.requiredManualEdit
    }
    $summary.shapeAcceptanceEvidence = Get-ShapeAcceptanceEvidence -ShapeGate $null -UnavailableReason "fdb_unchanged_since_blocked_probe"
    $summary.industryDecision = "The CAESES .fdb has not changed since the last blocked no-dedicated-gearcase probe, so rerunning CAESES_crt would consume a license without adding geometry evidence. Save the CAESES file after creating a dedicated stationary |02_solid|gearcase_final BRep/solid with gearcase_wall identity, then rerun the handoff. Do not use |02_solid|hub or |02_solid|final as the installed fairing."
    Write-HandoffSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath
    if ($PassThru) {
      return [pscustomobject]@{ LocalRunDir = $localRunDir; SummaryPath = $summaryPath; CsvPath = $csvPath; Summary = ($summary | ConvertTo-Json -Depth 30 | ConvertFrom-Json) }
    }
    [pscustomobject]$summary | Format-List
    if ($FailOnBlocked) { exit 3 }
    return
  }
}

$probeRunId = "${RunId}_probe"
$probeResult = & $postSaveGate `
  -PropFdbRemotePath $PropFdbRemotePath `
  -ConfigPath $ConfigPath `
  -OutputRoot $OutputRoot `
  -RunId $probeRunId `
  -CaesesCrtExe $CaesesCrtExe `
  -CandidateObjectPath $CandidateObjectPath `
  -ExportFormat $ExportFormat `
  -OutputGeometryPrefix $OutputGeometryPrefix `
  -TimeoutSec $TimeoutSec `
  -MinFileAgeSec $MinFileAgeSec `
  -FreeCadCmd $FreeCadCmd `
  -RunDomainGate:$RunDomainGate `
  -PassThru

$probeSummary = $probeResult.Summary
$summary.probe = $probeSummary.probe
$summary.shapeGate = $probeSummary.shapeGate
$summary.shapeAcceptanceEvidence = Get-ShapeAcceptanceEvidence -ShapeGate $summary.shapeGate -UnavailableReason "shape_gate_summary_unavailable"
$summary.domainGate = $probeSummary.domainGate
$shapeGateStatus = if ($probeSummary.shapeGate) { [string]$probeSummary.shapeGate.status } else { "" }
$shapeGateReady = $shapeGateStatus -eq "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE"

if ([string]$probeSummary.status -like "BLOCKED*") {
  $summary.status = "BLOCKED_PREFLIGHT_RECHECK"
} elseif ($probeSummary.probe -and [bool]$probeSummary.probe.dedicatedGearcaseFound) {
  $summary.status = if ($RunDomainGate) {
    if ($probeSummary.domainGate -and [string]$probeSummary.domainGate.status -eq "pass") {
      "GEARCASE_HANDOFF_DOMAIN_GATE_PASS"
    } elseif (-not $shapeGateReady) {
      "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_BLOCKED"
    } else {
      "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_DOMAIN_BLOCKED"
    }
  } else {
    if ($shapeGateReady) {
      "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_READY"
    } elseif ($shapeGateStatus) {
      "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_BLOCKED"
    } else {
      "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND"
    }
  }
  $domainGatePassed = [bool]($probeSummary.domainGate -and [string]$probeSummary.domainGate.status -eq "pass")
  $summary.readyForWorkbenchActContinuation = [bool]($domainGatePassed -and [bool]$probeSummary.domainGate.readyForWorkbenchActContinuation)
  $summary.readyForFluentMeshGate = $false
} else {
  $summary.status = "GEARCASE_HANDOFF_BLOCKED_NO_DEDICATED_GEARCASE"
}

Write-HandoffSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    SummaryPath = $summaryPath
    CsvPath = $csvPath
    Summary = ($summary | ConvertTo-Json -Depth 30 | ConvertFrom-Json)
  }
}

[pscustomobject]$summary | Format-List
if ($FailOnBlocked -and [string]$summary.status -like "*BLOCKED*") {
  exit 3
}
