param(
  [string]$PropFdbRemotePath = "C:\caeses\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [ValidateSet("step", "sat")]
  [string]$ExportFormat = "step",
  [string]$OutputGeometryPrefix = "gearcase_handoff",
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
  [int]$TimeoutSec = 240,
  [int]$MinFileAgeSec = 10,
  [string]$FreeCadCmd = "",
  [string]$SkipProbeIfFdbUnchangedSinceUtc = "2026-05-27T04:39:12",
  [switch]$ProbeOnly,
  [switch]$ForceProbeUnchangedFdb,
  [switch]$FailOnBlocked,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$handoffRunner = Join-Path $PSScriptRoot "invoke-caeses44-gearcase-handoff-runner.ps1"
if (-not (Test-Path -LiteralPath $handoffRunner)) {
  throw "Gearcase handoff runner not found: $handoffRunner"
}

if (-not $RunId) {
  $RunId = "caeses44_gearcase_postsave_autogate_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$runnerArgs = @{
  PropFdbRemotePath = $PropFdbRemotePath
  ConfigPath = $ConfigPath
  OutputRoot = $OutputRoot
  RunId = $RunId
  CaesesCrtExe = $CaesesCrtExe
  ExportFormat = $ExportFormat
  OutputGeometryPrefix = $OutputGeometryPrefix
  CandidateObjectPath = $CandidateObjectPath
  TimeoutSec = $TimeoutSec
  MinFileAgeSec = $MinFileAgeSec
  FreeCadCmd = $FreeCadCmd
  SkipProbeIfFdbUnchangedSinceUtc = $SkipProbeIfFdbUnchangedSinceUtc
  RunProbe = $true
  RunDomainGate = (-not [bool]$ProbeOnly)
  ForceProbeUnchangedFdb = [bool]$ForceProbeUnchangedFdb
  FailOnBlocked = $false
  PassThru = $true
}

$runnerResult = & $handoffRunner @runnerArgs
$summary = $runnerResult.Summary

$status = "POSTSAVE_AUTOGATE_RESULT_" + [string]$summary.status
$nextAction = "Review handoff summary."
if ([string]$summary.status -eq "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE") {
  $status = "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE"
  $nextAction = "Open CAESES 4.4, create/save a dedicated |02_solid|gearcase_final BRep/solid with gearcase_wall, close CAESES, then rerun this autogate."
} elseif ([string]$summary.status -eq "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_READY") {
  $status = "POSTSAVE_AUTOGATE_SHAPE_READY_DOMAIN_NOT_RUN"
  $nextAction = "Rerun without -ProbeOnly to continue into the stationary-domain gate."
} elseif ([string]$summary.status -eq "GEARCASE_HANDOFF_DOMAIN_GATE_PASS") {
  $status = "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION"
  $nextAction = "Run the post-gearcase Workbench ACT continuation; installed ACT refresh, P1-P13 readback, and no-solve DP replay must pass before any mesh or Fluent work."
} elseif ([string]$summary.status -like "*BLOCKED*") {
  $status = "POSTSAVE_AUTOGATE_BLOCKED"
  $nextAction = "Fix the blocked handoff condition before meshing or solver work."
}

$autogate = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  status = $status
  runId = $RunId
  localRunDir = [string]$runnerResult.LocalRunDir
  handoffSummaryPath = [string]$runnerResult.SummaryPath
  handoffCsvPath = [string]$runnerResult.CsvPath
  probeOnly = [bool]$ProbeOnly
  forceProbeUnchangedFdb = [bool]$ForceProbeUnchangedFdb
  sourceProject = $PropFdbRemotePath
  skipProbeIfFdbUnchangedSinceUtc = $SkipProbeIfFdbUnchangedSinceUtc
  handoffStatus = [string]$summary.status
  preflight = $summary.preflight
  probe = $summary.probe
  shapeGate = $summary.shapeGate
  shapeAcceptanceEvidence = $summary.shapeAcceptanceEvidence
  domainGate = $summary.domainGate
  readyForWorkbenchActContinuation = [bool]$summary.readyForWorkbenchActContinuation
  readyForFluentMeshGate = $false
  workbenchActRequiredBeforeMesh = $true
  readyForDoeRso = $false
  nextAction = $nextAction
  industryDecision = "This wrapper is safe to run after a manual CAESES save: unchanged .fdb files skip before CAESES_crt, changed files run object-path and shape gates, and domain gating is attempted only through the handoff runner's shape-gate guard. A passed domain gate releases only Workbench ACT continuation, not mesh; the stationary gearcase_wall object remains excluded from prop-only shaft torque and KT/KQ/eta."
}

$autogateJsonPath = Join-Path ([string]$runnerResult.LocalRunDir) "postsave_autogate_summary.json"
$autogateCsvPath = Join-Path ([string]$runnerResult.LocalRunDir) "postsave_autogate_summary.csv"
$autogate | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $autogateJsonPath -Encoding ASCII
$csvRows = @(
  [pscustomobject]@{ type = "autogate"; name = "status"; status = [string]$autogate.status; value = [string]$autogate.nextAction }
  [pscustomobject]@{ type = "handoff"; name = "summary"; status = [string]$autogate.handoffStatus; value = [string]$autogate.handoffSummaryPath }
  [pscustomobject]@{ type = "gate"; name = "ready_for_workbench_act_continuation"; status = if ($autogate.readyForWorkbenchActContinuation) { "ready" } else { "not_ready" }; value = [string]$autogate.readyForWorkbenchActContinuation }
  [pscustomobject]@{ type = "gate"; name = "ready_for_fluent_mesh"; status = if ($autogate.readyForFluentMeshGate) { "ready" } else { "not_ready" }; value = [string]$autogate.readyForFluentMeshGate }
  [pscustomobject]@{ type = "gate"; name = "ready_for_doe_rso"; status = "blocked"; value = [string]$autogate.readyForDoeRso }
)
if ($autogate.shapeAcceptanceEvidence) {
  $evidence = $autogate.shapeAcceptanceEvidence
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "available"; status = if ($evidence.evidenceAvailable) { "available" } else { "not_available" }; value = [string]$evidence.summaryPath }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "center_bore_closed_at_root"; status = if ($null -eq $evidence.centerBoreClosedAtRoot) { "not_available" } elseif ([bool]$evidence.centerBoreClosedAtRoot) { "pass" } else { "fail" }; value = [string]$evidence.centerBoreClosedAtRoot }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "root_centerline_solid"; status = if ($null -eq $evidence.rootCenterlineSolid) { "not_available" } elseif ([bool]$evidence.rootCenterlineSolid) { "pass" } else { "fail" }; value = [string]$evidence.rootCenterlineSolid }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "radial_envelope_covers_hub"; status = if ($null -eq $evidence.radialEnvelopeCoversHub) { "not_available" } elseif ([bool]$evidence.radialEnvelopeCoversHub) { "pass" } else { "fail" }; value = [string]$evidence.radialEnvelopeCoversHub }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "root_end_covers_hub_face"; status = if ($null -eq $evidence.rootEndCoversHubFace) { "not_available" } elseif ([bool]$evidence.rootEndCoversHubFace) { "pass" } else { "fail" }; value = [string]$evidence.rootEndCoversHubFace }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "radius_profile_mostly_tapered"; status = if ($null -eq $evidence.radiusProfileMostlyTapered) { "not_available" } elseif ([bool]$evidence.radiusProfileMostlyTapered) { "pass" } else { "fail" }; value = [string]$evidence.radiusProfileMostlyTapered }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "radius_profile_no_abrupt_kink"; status = if ($null -eq $evidence.radiusProfileNoAbruptKink) { "not_available" } elseif ([bool]$evidence.radiusProfileNoAbruptKink) { "pass" } else { "fail" }; value = [string]$evidence.radiusProfileNoAbruptKink }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "smooth_nose_radius_profile"; status = if ($null -eq $evidence.smoothNoseRadiusProfile) { "not_available" } elseif ([bool]$evidence.smoothNoseRadiusProfile) { "pass" } else { "fail" }; value = [string]$evidence.smoothNoseRadiusProfile }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "intended_profile_envelope"; status = if ($null -eq $evidence.radiusProfileMatchesIntendedEnvelope) { "not_available" } elseif ([bool]$evidence.radiusProfileMatchesIntendedEnvelope) { "pass" } else { "fail" }; value = "radiusProfileMatchesIntendedEnvelope=$($evidence.radiusProfileMatchesIntendedEnvelope); maxAbsErrorMm=$($evidence.radiusProfileEnvelopeMaxAbsErrorMm); targetMaxErrorMm=$($evidence.maxProfileEnvelopeErrorMm)" }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "model_fidelity_class"; status = if ([string]::IsNullOrWhiteSpace([string]$evidence.modelFidelityClass)) { "not_available" } else { "available" }; value = [string]$evidence.modelFidelityClass }
  $csvRows += [pscustomobject]@{ type = "shape_evidence"; name = "not_full_lower_unit"; status = if ($null -eq $evidence.modelFidelityNotFullLowerUnit) { "not_available" } elseif ([bool]$evidence.modelFidelityNotFullLowerUnit) { "pass" } else { "fail" }; value = [string]$evidence.modelFidelityNotFullLowerUnit }
}
$csvRows | Export-Csv -LiteralPath $autogateCsvPath -NoTypeInformation

$result = [pscustomobject]@{
  LocalRunDir = [string]$runnerResult.LocalRunDir
  SummaryPath = $autogateJsonPath
  CsvPath = $autogateCsvPath
  HandoffSummaryPath = [string]$runnerResult.SummaryPath
  Summary = ($autogate | ConvertTo-Json -Depth 30 | ConvertFrom-Json)
}

if ($PassThru) {
  return $result
}

$result | Format-List
if ($FailOnBlocked -and [string]$autogate.status -like "*BLOCKED*") {
  exit 3
}
