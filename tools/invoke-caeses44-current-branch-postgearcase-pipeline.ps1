param(
  [string]$RunId = "",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [int]$TimeoutSec = 240,
  [int]$MinFileAgeSec = 10,
  [string]$FreeCadCmd = "",
  [string[]]$CandidateObjectPath = @("|02_solid|gearcase:gearcase_final", "|02_solid|final"),
  [switch]$RunDomainGate,
  [switch]$ForceProbeUnchangedFdb,
  [switch]$FailOnBlocked,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$propFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
$skipProbeIfFdbUnchangedSinceUtc = "2026-05-30T06:52:00.1368947Z"
$autogate = Join-Path $PSScriptRoot "invoke-caeses44-gearcase-postsave-autogate.ps1"
$actContinuation = Join-Path $PSScriptRoot "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1"
$statusRefresh = Join-Path $PSScriptRoot "invoke-caeses44-current-branch-status.ps1"

if (-not (Test-Path -LiteralPath $autogate)) {
  throw "Post-save autogate script not found: $autogate"
}
if (-not (Test-Path -LiteralPath $actContinuation)) {
  throw "Post-gearcase ACT continuation script not found: $actContinuation"
}
if (-not (Test-Path -LiteralPath $statusRefresh)) {
  throw "Current-branch status refresh script not found: $statusRefresh"
}

if (-not $RunId) {
  $suffix = if ($RunDomainGate) { "domain" } else { "probe" }
  $RunId = "caeses44_current_branch_postgearcase_${suffix}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$autogateArgs = @{
  PropFdbRemotePath = $propFdbRemotePath
  ConfigPath = $ConfigPath
  OutputRoot = $OutputRoot
  RunId = $RunId
  TimeoutSec = $TimeoutSec
  MinFileAgeSec = $MinFileAgeSec
  FreeCadCmd = $FreeCadCmd
  CandidateObjectPath = $CandidateObjectPath
  SkipProbeIfFdbUnchangedSinceUtc = $skipProbeIfFdbUnchangedSinceUtc
  PassThru = $true
}

if (-not $RunDomainGate) {
  $autogateArgs.ProbeOnly = $true
}
if ($ForceProbeUnchangedFdb) {
  $autogateArgs.ForceProbeUnchangedFdb = $true
}

$autogateResult = & $autogate @autogateArgs
$summary = $autogateResult.Summary
$status = [string]$summary.status
$statusResult = & $statusRefresh -RunId "${RunId}_status_refresh" -PassThru
$statusSummary = $null
if ($statusResult -and $statusResult.SummaryPath -and (Test-Path -LiteralPath ([string]$statusResult.SummaryPath))) {
  $statusSummary = Get-Content -Raw -LiteralPath ([string]$statusResult.SummaryPath) | ConvertFrom-Json
}
$currentSourceEvidenceFresh = [bool]($statusSummary -and [bool]$statusSummary.currentSourceEvidenceFresh)
$statusGeometryReadyForAct = [bool]($statusSummary -and [bool]$statusSummary.geometryReadyForAct)
$statusReadyForDomainGate = [bool]($statusSummary -and [string]$statusSummary.status -eq "CURRENT_BRANCH_STATUS_READY_FOR_DOMAIN_GATE")
$statusShapeEvidencePass = [bool]($statusSummary -and [bool]$statusSummary.shapeEvidencePass)
$statusShapeSmoothNoseRadiusProfile = [bool]($statusSummary -and [bool]$statusSummary.shapeSmoothNoseRadiusProfile)
$statusShapeRadiusProfileMatchesIntendedEnvelope = [bool]($statusSummary -and [bool]$statusSummary.shapeRadiusProfileMatchesIntendedEnvelope)
$statusGearcaseSeparatedForLoadAccounting = [bool]($statusSummary -and [bool]$statusSummary.gearcaseSeparatedForLoadAccounting)
$statusShapeProfileEnvelopeMaxAbsErrorMm = if ($statusSummary) { $statusSummary.shapeProfileEnvelopeMaxAbsErrorMm } else { $null }
$statusShapeProfileMaxEnvelopeErrorMm = if ($statusSummary) { $statusSummary.shapeProfileMaxEnvelopeErrorMm } else { $null }
$geometryEvidenceText = (
  "shapeEvidencePass=$statusShapeEvidencePass; " +
  "smoothNoseRadiusProfile=$statusShapeSmoothNoseRadiusProfile; " +
  "radiusProfileMatchesIntendedEnvelope=$statusShapeRadiusProfileMatchesIntendedEnvelope; " +
  "gearcaseSeparatedForLoadAccounting=$statusGearcaseSeparatedForLoadAccounting"
)

$thisWrapper = [string]$MyInvocation.MyCommand.Path
$postSaveCommand = "$thisWrapper -PassThru"
$domainCommand = "$thisWrapper -RunDomainGate -PassThru"
$actContinuationCommand = "$actContinuation -PassThru"
$nextGate = "review_summary"
$nextCommand = ""
$nextAction = "Review the post-save autogate summary."
if ($status -eq "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE") {
  $nextGate = "manual_caeses_save"
  $nextCommand = $postSaveCommand
  $nextAction = "Open the current CAESES branch, create/save |02_solid|gearcase_final with gearcase_wall, close CAESES, then rerun this wrapper."
} elseif ($status -eq "POSTSAVE_AUTOGATE_SHAPE_READY_DOMAIN_NOT_RUN" -and $statusReadyForDomainGate) {
  $nextGate = "stationary_domain_gate"
  $nextCommand = $domainCommand
  $nextAction = "Rerun this wrapper with -RunDomainGate -PassThru to continue into the stationary-domain gate."
} elseif (($status -eq "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION" -or $status -eq "POSTSAVE_AUTOGATE_READY_FOR_FLUENT_MESH_GATE") -and $currentSourceEvidenceFresh -and $statusGeometryReadyForAct) {
  $nextGate = "workbench_act_continuation"
  $nextCommand = $actContinuationCommand
  $nextAction = "Run the post-gearcase Workbench ACT continuation first; it must pass installed ACT refresh, P1-P13 readback, and no-solve DP replay before any mesh or Fluent work."
} elseif ($status -eq "POSTSAVE_AUTOGATE_SHAPE_READY_DOMAIN_NOT_RUN" -or $status -eq "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION" -or $status -eq "POSTSAVE_AUTOGATE_READY_FOR_FLUENT_MESH_GATE") {
  $nextGate = "current_source_evidence_guard"
  $nextCommand = $postSaveCommand
  $nextAction = "The autogate reported progress, but the refreshed current-branch status did not prove fresh source evidence; review the status summary before ACT, mesh, or solver work."
} elseif ($status -like "*BLOCKED*") {
  $nextGate = "geometry_or_domain_fix"
  $nextCommand = $postSaveCommand
  $nextAction = "Fix the blocked geometry/domain condition before Workbench refresh, meshing, or solver work. Current evidence: $geometryEvidenceText."
}

$result = [pscustomobject]@{
  Status = $status
  RunId = $RunId
  Mode = if ($RunDomainGate) { "probe_and_domain_gate" } else { "probe_only" }
  SourceProject = $propFdbRemotePath
  SkipProbeIfFdbUnchangedSinceUtc = $skipProbeIfFdbUnchangedSinceUtc
  LocalRunDir = [string]$autogateResult.LocalRunDir
  SummaryPath = [string]$autogateResult.SummaryPath
  CsvPath = [string]$autogateResult.CsvPath
  HandoffSummaryPath = [string]$autogateResult.HandoffSummaryPath
  StatusRefreshPath = if ($statusResult) { [string]$statusResult.SummaryPath } else { "" }
  CurrentBranchStatus = if ($statusSummary) { [string]$statusSummary.status } else { "" }
  CurrentSourceEvidenceFresh = $currentSourceEvidenceFresh
  CurrentBranchGeometryReadyForAct = $statusGeometryReadyForAct
  CurrentBranchShapeEvidencePass = $statusShapeEvidencePass
  CurrentBranchShapeSmoothNoseRadiusProfile = $statusShapeSmoothNoseRadiusProfile
  CurrentBranchShapeRadiusProfileMatchesIntendedEnvelope = $statusShapeRadiusProfileMatchesIntendedEnvelope
  CurrentBranchShapeProfileEnvelopeMaxAbsErrorMm = $statusShapeProfileEnvelopeMaxAbsErrorMm
  CurrentBranchShapeProfileMaxEnvelopeErrorMm = $statusShapeProfileMaxEnvelopeErrorMm
  CurrentBranchGearcaseSeparatedForLoadAccounting = $statusGearcaseSeparatedForLoadAccounting
  CurrentBranchGeometryEvidence = $geometryEvidenceText
  NextGate = $nextGate
  NextCommand = $nextCommand
  ActContinuationCommand = $actContinuationCommand
  ReadyForWorkbenchActContinuation = (
    ($status -eq "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION" -or $status -eq "POSTSAVE_AUTOGATE_READY_FOR_FLUENT_MESH_GATE") -and
    $currentSourceEvidenceFresh -and
    $statusGeometryReadyForAct
  )
  ReadyForFluentMeshGate = $false
  WorkbenchActRequiredBeforeMesh = $true
  ReadyForDoeRso = $false
  NextAction = $nextAction
  IndustryDecision = "Current-branch wrapper keeps CAESES 4.4 as the geometry master, refreshes the canonical current-branch status after each post-save/domain run, and treats the smooth gearcase/nose cone as stationary installed geometry excluded from prop-only KT/KQ/eta and shaft torque. Even after the geometry/domain gate reports mesh readiness, Workbench ACT P1-P13 readback and no-solve DP replay remain mandatory before meshing."
}

if ($PassThru) {
  return $result
}

$result | Format-List
if ($FailOnBlocked -and ($status -like "*BLOCKED*" -or $status -like "*WAITING*")) {
  exit 3
}
