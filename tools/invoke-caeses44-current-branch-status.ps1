param(
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans"),
  [string]$RunId = "",
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$plans = Join-Path $repoRoot "plans"
$caesesRuns = Join-Path $repoRoot "caeses_runs"
$sourceProject = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
$sourceTimestampAtBlockedProbe = "2026-05-30T06:52:00.1368947Z"
$requiredObjectPath = "|02_solid|gearcase:gearcase_final"
$requiredWallName = "gearcase_wall"
$postGearcasePipelinePath = Join-Path $plans "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
$actContinuationPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
$installedSatScopeProofPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json"
$meshFluentPreflightPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
$firstCfdOperatorCardPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
$mrfInitializerPhysicsPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json"
$fieldAuditGatePath = Join-Path $plans "CAESES44_CURRENT_BRANCH_FIELD_AUDIT_GATE_20260601.json"
$propWallSelectionAreaAuditPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_20260531.json"
$rotatingWallTopologyGatePath = Join-Path $plans "CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.json"
$hubBoreRepairOperatorPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json"
$hubBoreRepairChecklistPath = Join-Path $plans "CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md"
$shapeGatePath = Join-Path $plans "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.json"
$regressionPath = Join-Path $plans "OPENPROP_REGRESSION_latest.json"

function Read-JsonIfExists {
  param([string]$Path)
  if ([string]::IsNullOrWhiteSpace($Path) -or -not (Test-Path -LiteralPath $Path)) { return $null }
  return Get-Content -Raw -LiteralPath $Path | ConvertFrom-Json
}

function Find-LatestJson {
  param(
    [string]$Root,
    [string]$Filter,
    [string]$NamePattern = "*"
  )
  if (-not (Test-Path -LiteralPath $Root)) { return $null }
  return Get-ChildItem -LiteralPath $Root -Recurse -Filter $Filter -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -like $NamePattern } |
    Sort-Object LastWriteTimeUtc -Descending |
    Select-Object -First 1
}

function ConvertTo-NormalizedPathText {
  param([string]$Path)
  if ([string]::IsNullOrWhiteSpace($Path)) { return "" }
  return ([IO.Path]::GetFullPath($Path).TrimEnd('\') -replace '/', '\').ToLowerInvariant()
}

function Test-SamePathText {
  param(
    [string]$Left,
    [string]$Right
  )
  return (ConvertTo-NormalizedPathText $Left) -eq (ConvertTo-NormalizedPathText $Right)
}

function Find-LatestPostsaveAutogateForSource {
  param(
    [string]$Root,
    [string]$SourceProject
  )
  if (-not (Test-Path -LiteralPath $Root)) { return $null }
  $candidates = Get-ChildItem -LiteralPath $Root -Recurse -Filter "postsave_autogate_summary.json" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTimeUtc -Descending
  foreach ($candidate in $candidates) {
    $summary = Read-JsonIfExists ([string]$candidate.FullName)
    if ($summary -and (Test-SamePathText -Left ([string]$summary.sourceProject) -Right $SourceProject)) {
      return $candidate
    }
  }
  return $null
}

function Test-UtcTextNewerThan {
  param(
    [string]$Value,
    [string]$Threshold
  )
  if ([string]::IsNullOrWhiteSpace($Value) -or [string]::IsNullOrWhiteSpace($Threshold)) { return $false }
  try {
    $valueTime = [datetimeoffset]::Parse(
      $Value,
      [Globalization.CultureInfo]::InvariantCulture,
      [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal
    )
    $thresholdTime = [datetimeoffset]::Parse(
      $Threshold,
      [Globalization.CultureInfo]::InvariantCulture,
      [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal
    )
    return $valueTime.UtcDateTime -gt $thresholdTime.UtcDateTime
  } catch {
    return ([string]$Value -gt [string]$Threshold)
  }
}

if (-not $RunId) {
  $RunId = "caeses44_current_branch_status_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$pipeline = Read-JsonIfExists $postGearcasePipelinePath
$actContinuation = Read-JsonIfExists $actContinuationPath
$installedSatScopeProof = Read-JsonIfExists $installedSatScopeProofPath
$meshFluentPreflight = Read-JsonIfExists $meshFluentPreflightPath
$firstCfdOperatorCard = Read-JsonIfExists $firstCfdOperatorCardPath
$mrfInitializerPhysics = Read-JsonIfExists $mrfInitializerPhysicsPath
$fieldAuditGate = Read-JsonIfExists $fieldAuditGatePath
$propWallSelectionAreaAudit = Read-JsonIfExists $propWallSelectionAreaAuditPath
$rotatingWallTopologyGate = Read-JsonIfExists $rotatingWallTopologyGatePath
$hubBoreRepairOperator = Read-JsonIfExists $hubBoreRepairOperatorPath
$shapeGate = Read-JsonIfExists $shapeGatePath
$regression = Read-JsonIfExists $regressionPath
$latestPostsavePath = Find-LatestPostsaveAutogateForSource -Root $caesesRuns -SourceProject $sourceProject
if (-not $latestPostsavePath) {
  $latestPostsavePath = Find-LatestJson -Root $caesesRuns -Filter "postsave_autogate_summary.json" -NamePattern "*current_branch*postgearcase*"
}
$latestPostsave = if ($latestPostsavePath) { Read-JsonIfExists ([string]$latestPostsavePath.FullName) } else { $null }
$latestWaitPath = Find-LatestJson -Root $caesesRuns -Filter "current_branch_wait_for_save_summary.json" -NamePattern "*current_branch_wait_for_save*"
$latestWait = if ($latestWaitPath) { Read-JsonIfExists ([string]$latestWaitPath.FullName) } else { $null }

$geometryStatus = if ($latestPostsave) { [string]$latestPostsave.status } else { "missing" }
$handoffStatus = if ($latestPostsave) { [string]$latestPostsave.handoffStatus } else { "missing" }
$preflight = if ($latestPostsave) { $latestPostsave.preflight } else { $null }
$latestPostsaveSourceProject = if ($latestPostsave -and $latestPostsave.sourceProject) { [string]$latestPostsave.sourceProject } else { "" }
$latestPostsaveSourceMatchesCurrentBranch = Test-SamePathText -Left $latestPostsaveSourceProject -Right $sourceProject
$latestPostsaveFdbLastWriteUtc = if ($preflight -and $preflight.fdbLastWriteTimeUtc) {
  [string]$preflight.fdbLastWriteTimeUtc
} elseif ($latestPostsave -and $latestPostsave.probe -and $latestPostsave.probe.currentFdbLastWriteTimeUtc) {
  [string]$latestPostsave.probe.currentFdbLastWriteTimeUtc
} else {
  ""
}
$latestPostsaveTimestampNewerThanBlockedProbe = Test-UtcTextNewerThan -Value $latestPostsaveFdbLastWriteUtc -Threshold $sourceTimestampAtBlockedProbe
$actualSourceItem = if (Test-Path -LiteralPath $sourceProject) { Get-Item -LiteralPath $sourceProject } else { $null }
$actualSourceLastWriteUtc = if ($actualSourceItem) { $actualSourceItem.LastWriteTimeUtc.ToString("o") } else { "" }
$sourceLastWriteUtc = if ($actualSourceLastWriteUtc) { $actualSourceLastWriteUtc } elseif ($latestWait -and $latestWait.FdbLastWriteTimeUtc) { [string]$latestWait.FdbLastWriteTimeUtc } elseif ($preflight) { [string]$preflight.fdbLastWriteTimeUtc } else { "" }
$caesesProcessCount = if ($latestWait -and $null -ne $latestWait.CaesesProcessCount) { [int]$latestWait.CaesesProcessCount } elseif ($preflight) { [int]$preflight.caesesProcessCount } else { $null }
$pidExists = if ($latestWait -and $null -ne $latestWait.PidExists) { [bool]$latestWait.PidExists } elseif ($preflight) { [bool]$preflight.pidExists } else { $null }
$sourceChangedSinceBlockedProbe = $false
if ($actualSourceLastWriteUtc) {
  $sourceChangedSinceBlockedProbe = Test-UtcTextNewerThan -Value $actualSourceLastWriteUtc -Threshold $sourceTimestampAtBlockedProbe
} elseif ($latestWait -and $null -ne $latestWait.SourceChangedSinceBlockedProbe) {
  $sourceChangedSinceBlockedProbe = [bool]$latestWait.SourceChangedSinceBlockedProbe
} elseif ($sourceLastWriteUtc) {
  try {
    $sourceChangedSinceBlockedProbe = ([datetime]::Parse($sourceLastWriteUtc) -gt [datetime]::Parse($sourceTimestampAtBlockedProbe))
  } catch {
    $sourceChangedSinceBlockedProbe = ([string]$sourceLastWriteUtc -gt [string]$sourceTimestampAtBlockedProbe)
  }
}
$caesesClosedForProbe = ($null -ne $caesesProcessCount -and $caesesProcessCount -eq 0 -and -not [bool]$pidExists)
$latestWaitStatus = if ($latestWait) { [string]$latestWait.Status } else { "missing" }
$latestWaitBlockedReasons = if ($latestWait) { @($latestWait.BlockedReasons) } else { @() }
$latestProbeStatus = if ($latestPostsave -and $latestPostsave.probe) { [string]$latestPostsave.probe.status } else { "" }
$postSaveProbeActuallyRan = ($latestProbeStatus -and $latestProbeStatus -ne "SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE")
$actualSourceTimestampNewerThanBlockedProbe = Test-UtcTextNewerThan -Value $actualSourceLastWriteUtc -Threshold $sourceTimestampAtBlockedProbe
$latestPostsaveTimestampMatchesCurrentFdb = [bool](
  $actualSourceLastWriteUtc -and
  $latestPostsaveFdbLastWriteUtc -and
  [string]$actualSourceLastWriteUtc -eq [string]$latestPostsaveFdbLastWriteUtc
)
$latestPostsaveHasRemoteSourceEvidence = [bool](
  $preflight -and
  [bool]$preflight.fdbExists -and
  $latestPostsaveFdbLastWriteUtc
)
$actualSourceLooksLikeStaleMirror = [bool](
  $actualSourceLastWriteUtc -and
  $latestPostsaveFdbLastWriteUtc -and
  [string]$actualSourceLastWriteUtc -ne [string]$latestPostsaveFdbLastWriteUtc -and
  $latestPostsaveTimestampNewerThanBlockedProbe
)
$currentSourceEvidenceFresh = (
  $latestPostsaveSourceMatchesCurrentBranch -and
  $latestPostsaveTimestampNewerThanBlockedProbe -and
  ($latestPostsaveHasRemoteSourceEvidence -or ($actualSourceTimestampNewerThanBlockedProbe -and $latestPostsaveTimestampMatchesCurrentFdb)) -and
  $postSaveProbeActuallyRan
)
$shapeAcceptanceEvidence = if ($latestPostsave) { $latestPostsave.shapeAcceptanceEvidence } else { $null }
$domainGateEvidence = if ($latestPostsave) { $latestPostsave.domainGate } else { $null }
$domainGateChecks = if ($domainGateEvidence) { $domainGateEvidence.checks } else { $null }
$domainGateLoadAccounting = if ($domainGateEvidence) { $domainGateEvidence.loadAccounting } else { $null }
$shapeAcceptanceEvidenceAvailable = [bool]($shapeAcceptanceEvidence -and [bool]$shapeAcceptanceEvidence.evidenceAvailable)
$shapeCenterBoreClosedAtRoot = [bool]($shapeAcceptanceEvidence -and [bool]$shapeAcceptanceEvidence.centerBoreClosedAtRoot)
$shapeRootEndCoversHubFace = [bool]($shapeAcceptanceEvidence -and [bool]$shapeAcceptanceEvidence.rootEndCoversHubFace)
$shapeSmoothNoseRadiusProfile = [bool]($shapeAcceptanceEvidence -and [bool]$shapeAcceptanceEvidence.smoothNoseRadiusProfile)
$shapeRadiusProfileMatchesIntendedEnvelope = [bool]($shapeAcceptanceEvidence -and [bool]$shapeAcceptanceEvidence.radiusProfileMatchesIntendedEnvelope)
$shapeSolidBody = [bool]($shapeAcceptanceEvidence -and [bool]$shapeAcceptanceEvidence.isSolidBody)
$shapeProfileMaxReverseGrowthMm = if ($shapeAcceptanceEvidence) { $shapeAcceptanceEvidence.radiusProfileMaxReverseGrowthMm } else { $null }
$shapeProfileMaxAdjacentDropMm = if ($shapeAcceptanceEvidence) { $shapeAcceptanceEvidence.radiusProfileMaxAdjacentDropMm } else { $null }
$shapeProfileEnvelopeMaxAbsErrorMm = if ($shapeAcceptanceEvidence) { $shapeAcceptanceEvidence.radiusProfileEnvelopeMaxAbsErrorMm } else { $null }
$shapeProfileMaxEnvelopeErrorMm = if ($shapeAcceptanceEvidence) { $shapeAcceptanceEvidence.maxProfileEnvelopeErrorMm } else { $null }
$shapeEvidencePass = [bool](
  $currentSourceEvidenceFresh -and
  $shapeCenterBoreClosedAtRoot -and
  $shapeRootEndCoversHubFace -and
  $shapeSmoothNoseRadiusProfile -and
  $shapeRadiusProfileMatchesIntendedEnvelope -and
  $shapeSolidBody
)
$gearcaseSeparatedForLoadAccounting = [bool](
  $currentSourceEvidenceFresh -and
  (
    ($domainGateChecks -and [bool]$domainGateChecks.gearcaseSeparatedForLoadAccounting) -or
    ($domainGateLoadAccounting -and [bool]$domainGateLoadAccounting.readyForSeparatedInstalledReporting)
  )
)
$legacyGeometryReadyForAct = (
  $currentSourceEvidenceFresh -and
  $geometryStatus -eq "POSTSAVE_AUTOGATE_READY_FOR_FLUENT_MESH_GATE" -and
  $handoffStatus -eq "GEARCASE_HANDOFF_DOMAIN_GATE_PASS" -and
  [bool]$latestPostsave.readyForFluentMeshGate -and
  $shapeEvidencePass -and
  $gearcaseSeparatedForLoadAccounting
)
$geometryReadyForAct = (
  $currentSourceEvidenceFresh -and
  $geometryStatus -eq "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION" -and
  $handoffStatus -eq "GEARCASE_HANDOFF_DOMAIN_GATE_PASS" -and
  [bool]$latestPostsave.readyForWorkbenchActContinuation -and
  $shapeEvidencePass -and
  $gearcaseSeparatedForLoadAccounting
)
$geometryReady = ($geometryReadyForAct -or $legacyGeometryReadyForAct)
$shapeReady = ($shapeEvidencePass -and $geometryStatus -eq "POSTSAVE_AUTOGATE_SHAPE_READY_DOMAIN_NOT_RUN")
$installedSatScopeProofPass = [bool](
  $installedSatScopeProof -and
  [string]$installedSatScopeProof.status -eq "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY" -and
  [bool]$installedSatScopeProof.combinedInstalledSatExists
)
$actNoSolveReadbackP1P13 = [bool]($installedSatScopeProof -and [bool]$installedSatScopeProof.readbackPass)
$actNoSolveDpReplayP1P13 = [bool]($installedSatScopeProof -and [bool]$installedSatScopeProof.dpTablePass)
$installedSatScopeProofFreshForCurrentSource = [bool](
  $currentSourceEvidenceFresh -and
  $installedSatScopeProof -and
  $latestPostsaveFdbLastWriteUtc -and
  (Test-Path -LiteralPath $installedSatScopeProofPath) -and
  ((Get-Item -LiteralPath $installedSatScopeProofPath).LastWriteTimeUtc -gt [datetimeoffset]::Parse($latestPostsaveFdbLastWriteUtc).UtcDateTime)
)
$installedActNoSolvePass = [bool](
  $geometryReady -and
  $installedSatScopeProofPass -and
  $actNoSolveReadbackP1P13 -and
  $actNoSolveDpReplayP1P13 -and
  $installedSatScopeProofFreshForCurrentSource
)
$meshPreflightStatus = if ($meshFluentPreflight) { [string]$meshFluentPreflight.status } else { "missing" }
$installedSatScopeProofLastWriteUtc = if (Test-Path -LiteralPath $installedSatScopeProofPath) { (Get-Item -LiteralPath $installedSatScopeProofPath).LastWriteTimeUtc } else { $null }
$meshPreflightLastWriteUtc = if (Test-Path -LiteralPath $meshFluentPreflightPath) { (Get-Item -LiteralPath $meshFluentPreflightPath).LastWriteTimeUtc } else { $null }
$meshPreflightFreshForCurrentAct = [bool](
  $installedActNoSolvePass -and
  $meshFluentPreflight -and
  $installedSatScopeProofLastWriteUtc -and
  $meshPreflightLastWriteUtc -and
  ($meshPreflightLastWriteUtc -gt $installedSatScopeProofLastWriteUtc)
)
$meshPreflightBlockedPropWallLabels = [bool](
  $installedActNoSolvePass -and
  $meshPreflightFreshForCurrentAct -and
  $meshFluentPreflight -and
  [string]$meshFluentPreflight.status -eq "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS"
)
$meshPreflightBlockedInstalledSolidZone = [bool](
  $installedActNoSolvePass -and
  $meshPreflightFreshForCurrentAct -and
  $meshFluentPreflight -and
  [string]$meshFluentPreflight.status -eq "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_INSTALLED_SOLID_ZONE"
)
$meshPreflightReadyForMesh = [bool](
  $installedActNoSolvePass -and
  $meshPreflightFreshForCurrentAct -and
  $meshFluentPreflight -and
  [bool]$meshFluentPreflight.readyForMesh -and
  (
    $meshPreflightStatus -eq "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH" -or
    $meshPreflightBlockedPropWallLabels -or
    $meshPreflightBlockedInstalledSolidZone
  )
)
$meshPreflightReadyForMrf = [bool](
  $installedActNoSolvePass -and
  $meshPreflightFreshForCurrentAct -and
  $meshFluentPreflight -and
  [bool]$meshFluentPreflight.readyForFluentMrf -and
  $meshPreflightStatus -eq "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
)
$readyForMesh = [bool]($meshPreflightReadyForMesh -or $meshPreflightReadyForMrf)
$readyForFluentMrf = $meshPreflightReadyForMrf
$mrfInitializerPhysicsStatus = if ($mrfInitializerPhysics) { [string]$mrfInitializerPhysics.status } else { "missing" }
$mrfInitializerPhysicsLastWriteUtc = if (Test-Path -LiteralPath $mrfInitializerPhysicsPath) { (Get-Item -LiteralPath $mrfInitializerPhysicsPath).LastWriteTimeUtc } else { $null }
$mrfInitializerPhysicsFreshForCurrentMesh = [bool](
  $readyForFluentMrf -and
  $mrfInitializerPhysics -and
  $meshPreflightLastWriteUtc -and
  $mrfInitializerPhysicsLastWriteUtc -and
  ($mrfInitializerPhysicsLastWriteUtc -gt $meshPreflightLastWriteUtc)
)
$mrfInitializerPhysicsBlocked = [bool](
  $mrfInitializerPhysicsFreshForCurrentMesh -and
  $mrfInitializerPhysicsStatus -eq "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
)
$mrfInitializerPhysicsPass = [bool](
  $mrfInitializerPhysicsFreshForCurrentMesh -and
  $mrfInitializerPhysicsStatus -eq "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_PASS"
)
$mrfInitializerPhysicsBlocksCurrentRoute = [bool]($readyForFluentMrf -and $mrfInitializerPhysicsBlocked)
$propWallSelectionAreaAuditStatus = if ($propWallSelectionAreaAudit) { [string]$propWallSelectionAreaAudit.status } else { "missing" }
$propWallSelectionAreaAuditMrfRerunReady = [bool](
  $propWallSelectionAreaAuditStatus -eq "CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_PASS_ZERO_ITER_PROOF_READY_FOR_MRF_RERUN"
)
$propWallSelectionAreaAuditReady = [bool](
  $propWallSelectionAreaAuditStatus -eq "CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_PASS_PATCH_READY_FOR_ZERO_ITER_PROOF" -or
  $propWallSelectionAreaAuditMrfRerunReady
)
$selectorPatchInitializerEvidenceReady = [bool](
  $mrfInitializerPhysicsFreshForCurrentMesh -and
  $mrfInitializerPhysics -and
  [int]($mrfInitializerPhysics.iterations) -ge 100
)
$readyForSecondOrderMrf = [bool]($readyForFluentMrf -and $mrfInitializerPhysicsPass)
$rotatingWallTopologyStatus = if ($rotatingWallTopologyGate) { [string]$rotatingWallTopologyGate.status } else { "missing" }
$rotatingWallTopologyLastWriteUtc = if (Test-Path -LiteralPath $rotatingWallTopologyGatePath) { (Get-Item -LiteralPath $rotatingWallTopologyGatePath).LastWriteTimeUtc } else { $null }
$rotatingWallTopologyFreshForCurrentGeometry = $false
if ($rotatingWallTopologyLastWriteUtc -and $latestPostsaveFdbLastWriteUtc) {
  try {
    $rotatingWallTopologyFreshForCurrentGeometry = [bool](
      $rotatingWallTopologyLastWriteUtc -gt [datetimeoffset]::Parse($latestPostsaveFdbLastWriteUtc).UtcDateTime
    )
  } catch {
    $rotatingWallTopologyFreshForCurrentGeometry = $false
  }
}
$currentTopologyEvidenceMatchesFieldAudit = [bool](
  $rotatingWallTopologyGate -and
  $fieldAuditGate -and
  $rotatingWallTopologyGate.mrfSummary -and
  $fieldAuditGate.fieldAuditSummary -and
  ([string]$rotatingWallTopologyGate.mrfSummary -eq [string]$fieldAuditGate.fieldAuditSummary)
)
$rotatingWallTopologyStaleAfterGeometryRepair = [bool](
  $rotatingWallTopologyStatus -eq "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR" -and
  $shapeEvidencePass -and
  -not $rotatingWallTopologyFreshForCurrentGeometry
)
$hubBoreRepairBlocked = [bool](
  $rotatingWallTopologyStatus -eq "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR" -and
  -not $rotatingWallTopologyStaleAfterGeometryRepair
)
$hubBoreRepairNextCommand = if (Test-Path -LiteralPath $hubBoreRepairChecklistPath) { [string]$hubBoreRepairChecklistPath } elseif ($hubBoreRepairOperatorPath) { [string]$hubBoreRepairOperatorPath } else { "" }
$readyForMeshBeforeTopologyGate = $readyForMesh
$readyForFluentMrfBeforeTopologyGate = $readyForFluentMrf
$readyForSecondOrderMrfBeforeTopologyGate = $readyForSecondOrderMrf
if ($hubBoreRepairBlocked) {
  $readyForMesh = $false
  $readyForFluentMrf = $false
  $readyForSecondOrderMrf = $false
}
$waitingForManualSave = (
  $geometryStatus -eq "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE" -or
  $handoffStatus -eq "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE" -or
  $hubBoreRepairBlocked -or
  -not $latestPostsave
)
$regressionPass = ($regression -and [string]$regression.status -eq "pass" -and [int]$regression.failedCount -eq 0)

$postSaveWrapper = if ($pipeline) { [string]$pipeline.postSaveWrapperCommand } else { "C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru" }
$waitForSaveWrapper = if ($pipeline -and $pipeline.waitForSaveCommand) { [string]$pipeline.waitForSaveCommand } else { "C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru" }
$domainWrapper = if ($pipeline) { [string]$pipeline.postShapeDomainWrapperCommand } else { "C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru" }
$actStatusCommand = if ($actContinuation) { [string]$actContinuation.continuationCommand } else { "C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-act-continuation.ps1 -PassThru" }
$meshPreflightCommand = "C:\AI_projects\Ansys_CSE\tools\build-caeses44-current-branch-mesh-fluent-preflight-gate.py"
$stepMeshCommand = if ($firstCfdOperatorCard -and $firstCfdOperatorCard.stepMeshCommandTemplate) { [string]$firstCfdOperatorCard.stepMeshCommandTemplate } else { "C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-step-smoke.ps1 -CandidateRemoteDir '<accepted_postgearcase_remote_dir>' -StepFileName '<accepted_prop_plus_gearcase.step>' -AttemptVolumeMesh -AddBoundaryLayers -BoundaryLayerZoneMode prop-solid-or-rotating-wall -ElementCount 633923 -MaxProcessorCount 12 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_step_mesh_20260531_001 -PassThru" }
$mrfInitializerCommand = if ($firstCfdOperatorCard -and $firstCfdOperatorCard.mrfInitializerCommandTemplate) { [string]$firstCfdOperatorCard.mrfInitializerCommandTemplate } else { "C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath '<accepted_installed_mesh.msh.h5>' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 100 -MomentumScheme first-order-upwind -PressureScheme presto -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 633923 -MaxProcessorCount 12 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_init_20260531_001 -PassThru" }
if ($meshFluentPreflight -and [string]$meshFluentPreflight.status -eq "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS") {
  $acceptedMeshPath = [string]$meshFluentPreflight.meshVolumeMeshPath
  $acceptedCellCount = 0
  if ($meshFluentPreflight.meshTranscriptMetrics -and $meshFluentPreflight.meshTranscriptMetrics.cellCount) {
    $acceptedCellCount = [int]$meshFluentPreflight.meshTranscriptMetrics.cellCount
  }
  if (-not $acceptedMeshPath) { $acceptedMeshPath = "<accepted_installed_mesh.msh.h5>" }
  if ($acceptedCellCount -le 0) { $acceptedCellCount = 633923 }
  $meshRunToken = "current_mesh"
  if ($meshFluentPreflight.meshSummary) {
    try {
      $meshRunToken = Split-Path -Leaf (Split-Path -Parent ([string]$meshFluentPreflight.meshSummary))
    } catch {
      $meshRunToken = "current_mesh"
    }
  }
  $mrfInitializerCommand = "C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath '$acceptedMeshPath' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 100 -MomentumScheme first-order-upwind -PressureScheme presto -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount $acceptedCellCount -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -TimeoutSec 7200 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_init_$meshRunToken -PassThru"
}
$mrfDiagnosticCommand = if ($mrfInitializerPhysics -and $mrfInitializerPhysics.diagnosticCommand) { [string]$mrfInitializerPhysics.diagnosticCommand } elseif ($firstCfdOperatorCard -and $firstCfdOperatorCard.mrfDiagnosticCommandTemplate) { [string]$firstCfdOperatorCard.mrfDiagnosticCommandTemplate } else { $mrfInitializerCommand }
$mrfPhysicsNextGate = if ($mrfInitializerPhysics -and $mrfInitializerPhysics.nextGate) { [string]$mrfInitializerPhysics.nextGate } elseif ($propWallSelectionAreaAuditReady -and $propWallSelectionAreaAudit.nextGate) { [string]$propWallSelectionAreaAudit.nextGate } else { "mrf_direction_boundary_diagnostic_after_selector_patch" }
$mrfPhysicsNextCommand = if ($mrfInitializerPhysics -and $mrfInitializerPhysics.nextCommand) { [string]$mrfInitializerPhysics.nextCommand } elseif ($propWallSelectionAreaAuditReady -and $propWallSelectionAreaAudit.nextCommand) { [string]$propWallSelectionAreaAudit.nextCommand } else { $mrfDiagnosticCommand }
$hubBoreProbeRadiusMm = if ($shapeGate -and $shapeGate.targets -and $null -ne $shapeGate.targets.hubBoreProbeRadiusMm) { [double]$shapeGate.targets.hubBoreProbeRadiusMm } else { 25.7175 }
$manualSaveAction = "Open/save/close the current CAESES branch after creating a smooth stationary |02_solid|gearcase_final with gearcase_wall that covers the flat hub face and center bore, then run the post-save wrapper."

$nextGate = "manual_caeses_save"
$nextCommand = $waitForSaveWrapper
$directPostSaveCommand = $postSaveWrapper
$nextAction = "Open/save/close the current CAESES branch after creating a smooth stationary |02_solid|gearcase_final with gearcase_wall that covers the flat hub face and center bore; the wait-for-save helper will then run the post-save wrapper and preserve geometry evidence."
if ($hubBoreRepairBlocked) {
  $nextGate = "manual_caeses_hub_bore_repair"
  $nextCommand = $hubBoreRepairNextCommand
  $nextAction = "Repair the current CAESES .fdb so the stationary gearcase_final/gearcase_wall body plugs the central hub bore, then save/close CAESES and rerun the post-save/domain/mesh/topology gates before any more MRF convergence."
} elseif ($mrfInitializerPhysicsBlocksCurrentRoute) {
  $nextGate = $mrfPhysicsNextGate
  $nextCommand = $mrfPhysicsNextCommand
  $nextAction = if ($mrfPhysicsNextGate -eq "omega020_source_threshold_trace") {
    "Run only the generated 20% omega one-iteration mesh-start trace to bracket the source-magnitude threshold between the 10% pass and 25% fail. Do not run convergence."
  } elseif ($mrfPhysicsNextGate -eq "omega050_source_threshold_trace") {
    "Run only the generated 50% omega one-iteration mesh-start trace as the next bounded source-magnitude ramp step. Do not run convergence."
  } elseif ($mrfInitializerPhysics -and $mrfInitializerPhysics.blocker) {
    [string]$mrfInitializerPhysics.blocker
  } elseif ($selectorPatchInitializerEvidenceReady) {
    "Do not continue the current first-order checkpoint; wall selection is clean, so follow the MRF physics gate next step."
  } else {
    "Do not continue the current first-order checkpoint; follow the MRF physics gate next step because the initializer produced physically impossible open-water coefficients and strong pressure-outlet reverse flow."
  }
} elseif ($readyForSecondOrderMrf) {
  $nextGate = "second_order_mrf_convergence"
  $nextCommand = if ($firstCfdOperatorCard -and $firstCfdOperatorCard.mrfContinuationCommandTemplate) { [string]$firstCfdOperatorCard.mrfContinuationCommandTemplate } else { $mrfInitializerCommand }
  $nextAction = "Initializer physics gate passed; continue only as a second-order/PRESTO convergence run with load monitors and separated reporting."
} elseif ($readyForFluentMrf) {
  $nextGate = "fluent_mrf_initializer"
  $nextCommand = $mrfInitializerCommand
  $nextAction = "Run the first-order MRF initializer only after the accepted installed mesh path is available; keep gearcase_wall separate from prop-only thrust/torque reporting."
} elseif ($meshPreflightBlockedPropWallLabels) {
  $nextGate = "fluent_meshing_prop_wall_labels"
  $nextCommand = $stepMeshCommand
  $nextAction = "Regenerate or relabel the prepared fluid-domain mesh so propeller blade/hub walls import as named prop_solid wall surfaces, then rerun the no-iteration MRF setup audit before any convergence solve."
} elseif ($readyForMesh) {
  $nextGate = "fluent_meshing_installed_step"
  $nextCommand = $stepMeshCommand
  $nextAction = "Run Fluent Meshing on the fixed smooth stationary nose-cone installed geometry, then rebuild the mesh/Fluent preflight with the mesh summary before any MRF solve."
} elseif ($installedActNoSolvePass) {
  $nextGate = "mesh_fluent_preflight"
  $nextCommand = $meshPreflightCommand
  $nextAction = "Refresh the mesh/Fluent preflight from the current geometry/domain and installed ACT no-solve proof."
} elseif ($shapeReady) {
  $nextGate = "stationary_domain_gate"
  $nextCommand = $domainWrapper
  $nextAction = "Run the domain gate; Workbench ACT stays blocked until domain/wall identity is proven."
} elseif ($geometryReady) {
  $nextGate = "workbench_act_continuation"
  $nextCommand = $actStatusCommand
  $nextAction = "Run the ACT continuation gate, deploy the post-gearcase FSC, then refresh/read back the installed ACT bridge on copied Workbench projects."
} elseif (-not $waitingForManualSave -and [string]$geometryStatus -like "*BLOCKED*") {
  $nextGate = "geometry_fix"
  $nextCommand = $postSaveWrapper
  $nextAction = "Fix the blocked geometry or object-path condition before Workbench, meshing, or solver work."
}

$rows = @(
  [pscustomobject]@{
    rowType = "source"
    name = "current_branch_fdb"
    status = if ($hubBoreRepairBlocked) { "blocked_hub_bore_topology_repair" } elseif ($waitingForManualSave) { "waiting_for_saved_gearcase_final" } elseif ($geometryReady) { "geometry_domain_ready" } else { "needs_attention" }
    evidence = $sourceProject
    nextAction = $nextAction
  }
  [pscustomobject]@{
    rowType = "geometry_gate"
    name = "latest_postsave_autogate"
    status = $geometryStatus
    evidence = if ($latestPostsavePath) { [string]$latestPostsavePath.FullName } else { "" }
    nextAction = $postSaveWrapper
  }
  [pscustomobject]@{
    rowType = "domain_gate"
    name = "latest_handoff_status"
    status = $handoffStatus
    evidence = if ($latestPostsave) { [string]$latestPostsave.handoffSummaryPath } else { "" }
    nextAction = $domainWrapper
  }
  [pscustomobject]@{
    rowType = "geometry_contract"
    name = "smooth_stationary_nose_cone"
    status = "required_before_probe"
    evidence = "axisymmetric_outboard_nose_cap; gearcase_wall; not rotating hub cap"
    nextAction = "Create a separate stationary fairing that covers the flat hub face and center bore; reject bare hub, open bore bypass, |02_solid|hub, or |02_solid|final as production gearcase geometry."
  }
  [pscustomobject]@{
    rowType = "geometry_contract"
    name = "required_object_and_wall"
    status = "required_before_probe"
    evidence = "$requiredObjectPath; $requiredWallName"
    nextAction = "Object-path and wall-label gates must find these exact identities before ACT, mesh, Fluent, DOE, or RSO release."
  }
  [pscustomobject]@{
    rowType = "geometry_contract"
    name = "center_bore_closure_probe"
    status = "required_by_shape_gate"
    evidence = "hubBoreProbeRadiusMm=$hubBoreProbeRadiusMm"
    nextAction = "Shape gate must prove the root-end bore/flat-face closure before domain meshing."
  }
  [pscustomobject]@{
    rowType = "shape_evidence"
    name = "smooth_nose_radius_profile"
    status = if ($shapeSmoothNoseRadiusProfile -and $currentSourceEvidenceFresh) { "pass" } elseif (-not $shapeAcceptanceEvidenceAvailable) { "not_available" } else { "not_fresh_or_failed" }
    evidence = "smoothNoseRadiusProfile=$shapeSmoothNoseRadiusProfile; maxReverseGrowthMm=$shapeProfileMaxReverseGrowthMm; maxAdjacentDropMm=$shapeProfileMaxAdjacentDropMm"
    nextAction = "Require smoothNoseRadiusProfile from the current saved .fdb before domain, ACT, mesh, Fluent, DOE, or RSO release."
  }
  [pscustomobject]@{
    rowType = "shape_evidence"
    name = "intended_profile_envelope"
    status = if ($shapeRadiusProfileMatchesIntendedEnvelope -and $currentSourceEvidenceFresh) { "pass" } elseif (-not $shapeAcceptanceEvidenceAvailable) { "not_available" } else { "not_fresh_or_failed" }
    evidence = "radiusProfileMatchesIntendedEnvelope=$shapeRadiusProfileMatchesIntendedEnvelope; maxAbsErrorMm=$shapeProfileEnvelopeMaxAbsErrorMm; targetMaxErrorMm=$shapeProfileMaxEnvelopeErrorMm"
    nextAction = "Require the exported gearcase nose to match the intended smooth outboard nose-cone envelope before domain, ACT, mesh, Fluent, DOE, or RSO release."
  }
  [pscustomobject]@{
    rowType = "shape_evidence"
    name = "hub_face_and_center_bore_coverage"
    status = if ($shapeEvidencePass) { "pass" } elseif (-not $shapeAcceptanceEvidenceAvailable) { "not_available" } else { "not_fresh_or_failed" }
    evidence = "centerBoreClosedAtRoot=$shapeCenterBoreClosedAtRoot; rootEndCoversHubFace=$shapeRootEndCoversHubFace; isSolidBody=$shapeSolidBody"
    nextAction = "Reject geometry that leaves the flat hub face or center bore exposed to water bypass."
  }
  [pscustomobject]@{
    rowType = "domain_evidence"
    name = "separated_gearcase_load_accounting"
    status = if ($gearcaseSeparatedForLoadAccounting) { "pass" } elseif ($domainGateEvidence) { "not_fresh_or_failed" } else { "not_available" }
    evidence = "gearcaseSeparatedForLoadAccounting=$gearcaseSeparatedForLoadAccounting"
    nextAction = "Keep gearcase_wall out of prop-only KT/KQ/eta and shaft torque before ACT, mesh, Fluent, DOE, or RSO release."
  }
  [pscustomobject]@{
    rowType = "preflight"
    name = "latest_wait_for_save"
    status = $latestWaitStatus
    evidence = if ($latestWaitPath) { [string]$latestWaitPath.FullName } else { "" }
    nextAction = if ($latestWait -and $latestWait.NextAction) { [string]$latestWait.NextAction } else { "Run the wait-for-save helper before launching any geometry probe." }
  }
  [pscustomobject]@{
    rowType = "preflight"
    name = "source_change_guard"
    status = if ($sourceChangedSinceBlockedProbe) { "manual_save_detected" } else { "unchanged_since_blocked_probe" }
    evidence = "lastWriteUtc=$sourceLastWriteUtc; requiredNewerThanUtc=$sourceTimestampAtBlockedProbe"
    nextAction = if ($sourceChangedSinceBlockedProbe) { $postSaveWrapper } else { "Save/close CAESES after creating smooth |02_solid|gearcase_final/gearcase_wall with flat-face and center-bore coverage; unchanged files intentionally skip CAESES_crt." }
  }
  [pscustomobject]@{
    rowType = "preflight"
    name = "postsave_current_source_evidence"
    status = if ($currentSourceEvidenceFresh) { "fresh_current_source" } else { "not_fresh_current_source" }
    evidence = "sourceMatchesCurrent=$latestPostsaveSourceMatchesCurrentBranch; actualFdbLastWriteUtc=$actualSourceLastWriteUtc; postsaveLastWriteUtc=$latestPostsaveFdbLastWriteUtc; actualNewerThanBlocked=$actualSourceTimestampNewerThanBlockedProbe; postsaveMatchesActual=$latestPostsaveTimestampMatchesCurrentFdb; requiredNewerThanUtc=$sourceTimestampAtBlockedProbe; probeActuallyRan=$postSaveProbeActuallyRan"
    nextAction = if ($currentSourceEvidenceFresh) { "Current-source geometry evidence can be used by ACT/mesh gates." } else { "Do not trust ready states from latest post-save artifacts until source path matches, .fdb timestamp is newer than the blocked probe, and the probe actually ran." }
  }
  [pscustomobject]@{
    rowType = "preflight"
    name = "caeses_closed_for_probe"
    status = if ($caesesClosedForProbe) { "ready" } else { "not_ready" }
    evidence = "caesesProcessCount=$caesesProcessCount; pidExists=$pidExists"
    nextAction = if ($caesesClosedForProbe) { "Safe for guarded post-save probe after a manual save." } else { "Close CAESES and wait for propeller.pid to clear before probing." }
  }
  [pscustomobject]@{
    rowType = "act_gate"
    name = "postgearcase_act_continuation"
    status = if ($installedActNoSolvePass) { "pass_no_solve_readback_dp_replay" } elseif ($geometryReady) { "ready_no_solve" } else { "blocked_until_geometry_domain_gate" }
    evidence = $actContinuationPath
    nextAction = $actStatusCommand
  }
  [pscustomobject]@{
    rowType = "act_gate"
    name = "installed_sat_scope_proof"
    status = if ($installedSatScopeProofPass) { "pass" } else { "blocked_or_missing" }
    evidence = $installedSatScopeProofPath
    nextAction = "Keep the combined installed SAT route and P1-P13 readback/DP replay as the final no-solve ANSYS parameter gate before meshing."
  }
  [pscustomobject]@{
    rowType = "mesh_gate"
    name = "current_branch_mesh_fluent_preflight"
    status = if ($installedActNoSolvePass -and -not $meshPreflightFreshForCurrentAct) { "stale_after_latest_act_no_solve" } else { $meshPreflightStatus }
    evidence = $meshFluentPreflightPath
    nextAction = if ($hubBoreRepairBlocked) { "Do not remesh from the current geometry; repair the exposed hub-bore/internal rotating wall in CAESES, then re-export and rerun mesh/topology gates." } elseif ($installedActNoSolvePass -and -not $meshPreflightFreshForCurrentAct) { "Refresh the mesh/Fluent preflight from the latest installed ACT SAT/STEP proof before meshing or MRF." } elseif ($meshPreflightBlockedPropWallLabels) { "Fix propeller wall naming in the mesh/export path before MRF." } elseif ($readyForMesh) { $stepMeshCommand } else { $meshPreflightCommand }
  }
  [pscustomobject]@{
    rowType = "topology_gate"
    name = "rotating_wall_hub_bore"
    status = $rotatingWallTopologyStatus
    evidence = $rotatingWallTopologyGatePath
    nextAction = if ($hubBoreRepairBlocked) { "Repair the exposed hub-bore/internal rotating wall before another baseline convergence or DOE/RSO step." } else { "Rerun this gate after every geometry/domain/mesh refresh before solver convergence." }
  }
  [pscustomobject]@{
    rowType = "solver_gate"
    name = "mesh_fluent_doe_rso"
    status = if ($hubBoreRepairBlocked) { "blocked_hub_bore_topology" } elseif ($mrfInitializerPhysicsBlocksCurrentRoute) { "blocked_mrf_initializer_physics" } elseif ($readyForSecondOrderMrf) { "ready_for_second_order_mrf" } elseif ($readyForFluentMrf) { "ready_for_mrf_initializer" } elseif ($meshPreflightBlockedInstalledSolidZone) { "blocked_installed_solid_zone_remesh_required" } elseif ($meshPreflightBlockedPropWallLabels) { "blocked_mrf_prop_wall_labels" } elseif ($readyForMesh) { "ready_for_fluent_meshing" } else { "blocked" }
    evidence = if ($pipeline) { [string]$pipeline.firstCfdContract } else { "" }
    nextAction = if ($hubBoreRepairBlocked) { "Do not run more MRF convergence; fix the hub-bore topology in CAESES, then re-export, remesh, and rerun the topology audit." } elseif ($mrfInitializerPhysicsBlocksCurrentRoute) { $mrfPhysicsNextCommand } elseif ($meshPreflightBlockedInstalledSolidZone) { "Do not run MRF convergence from the old mesh; remesh the fluid-only prepared STEP with no gearcase_solid cell zone, rebuild this gate, then rerun zero-iteration MRF." } elseif ($meshPreflightBlockedPropWallLabels) { "Do not run MRF convergence; fix named prop_solid blade/hub wall labels and rerun the setup audit." } elseif ($readyForMesh) { "Run mesh only; MRF/DOE/RSO remain blocked until mesh wall labels and quality pass." } else { "Require accepted geometry, ACT readback, no-solve DP replay, mesh/y+, signed MRF convergence, separated reporting, and validation." }
  }
  [pscustomobject]@{
    rowType = "solver_gate"
    name = "prop_wall_selection_area_audit"
    status = $propWallSelectionAreaAuditStatus
    evidence = $propWallSelectionAreaAuditPath
    nextAction = if ($propWallSelectionAreaAuditReady) { $mrfPhysicsNextCommand } else { "Build the prop-wall selection area audit before another Fluent solve." }
  }
  [pscustomobject]@{
    rowType = "solver_gate"
    name = "mrf_initializer_physics"
    status = if ($readyForFluentMrf -and $mrfInitializerPhysics -and -not $mrfInitializerPhysicsFreshForCurrentMesh) { "stale_after_latest_mesh_preflight" } else { $mrfInitializerPhysicsStatus }
    evidence = $mrfInitializerPhysicsPath
    nextAction = if ($hubBoreRepairBlocked) { "Do not run more MRF; the latest topology gate still finds a large unclassified hub-bore/internal rotating wall. Repair CAESES geometry, re-export, remesh, and rerun topology/MRF setup audits first." } elseif ($readyForFluentMrf -and $mrfInitializerPhysics -and -not $mrfInitializerPhysicsFreshForCurrentMesh) { "Run the first-order MRF initializer from the latest accepted mesh and rebuild the physics gate." } elseif ($mrfInitializerPhysicsBlocked) { $mrfPhysicsNextCommand } elseif ($mrfInitializerPhysicsPass) { "Proceed to second-order MRF convergence." } else { "Run the first-order MRF initializer and build the physics gate." }
  }
  [pscustomobject]@{
    rowType = "validation"
    name = "regression"
    status = if ($regressionPass) { "pass" } else { "fail_or_missing" }
    evidence = $regressionPath
    nextAction = "Keep regression green after changing any gate or runner."
  }
)

$status = if ($hubBoreRepairBlocked) {
  "CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY"
} elseif ($mrfInitializerPhysicsBlocksCurrentRoute) {
  "CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS"
} elseif ($readyForSecondOrderMrf) {
  "CURRENT_BRANCH_STATUS_READY_FOR_SECOND_ORDER_MRF"
} elseif ($readyForFluentMrf) {
  "CURRENT_BRANCH_STATUS_READY_FOR_FLUENT_MRF"
} elseif ($meshPreflightBlockedInstalledSolidZone) {
  "CURRENT_BRANCH_STATUS_FLUID_ONLY_DOMAIN_READY_FOR_REMESH"
} elseif ($meshPreflightBlockedPropWallLabels) {
  "CURRENT_BRANCH_STATUS_BLOCKED_MRF_PROP_WALL_LABELS"
} elseif ($readyForMesh) {
  "CURRENT_BRANCH_STATUS_READY_FOR_MESH"
} elseif ($installedActNoSolvePass) {
  "CURRENT_BRANCH_STATUS_READY_FOR_MESH_PREFLIGHT"
} elseif ($geometryReady) {
  "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION"
} elseif ($shapeReady) {
  "CURRENT_BRANCH_STATUS_READY_FOR_DOMAIN_GATE"
} elseif ($waitingForManualSave) {
  "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
} else {
  "CURRENT_BRANCH_STATUS_BLOCKED_REVIEW_GEOMETRY_GATE"
}

$report = [ordered]@{
  status = $status
  generatedAtLocal = (Get-Date).ToString("s")
  runId = $RunId
  sourceProject = $sourceProject
  sourceProjectLastWriteUtcAtBlockedProbe = $sourceTimestampAtBlockedProbe
  sourceProjectLastWriteUtcLatestPreflight = $sourceLastWriteUtc
  actualSourceProjectExists = [bool]$actualSourceItem
  actualSourceProjectLastWriteUtc = $actualSourceLastWriteUtc
  actualSourceTimestampNewerThanBlockedProbe = $actualSourceTimestampNewerThanBlockedProbe
  latestPostsaveTimestampMatchesCurrentFdb = $latestPostsaveTimestampMatchesCurrentFdb
  latestPostsaveHasRemoteSourceEvidence = $latestPostsaveHasRemoteSourceEvidence
  actualSourceLooksLikeStaleMirror = $actualSourceLooksLikeStaleMirror
  sourceChangedSinceBlockedProbe = $sourceChangedSinceBlockedProbe
  latestPostsaveSourceProject = $latestPostsaveSourceProject
  latestPostsaveFdbLastWriteUtc = $latestPostsaveFdbLastWriteUtc
  latestPostsaveSourceMatchesCurrentBranch = $latestPostsaveSourceMatchesCurrentBranch
  latestPostsaveTimestampNewerThanBlockedProbe = $latestPostsaveTimestampNewerThanBlockedProbe
  currentSourceEvidenceFresh = $currentSourceEvidenceFresh
  caesesClosedForProbe = $caesesClosedForProbe
  latestWaitForSaveSummary = if ($latestWaitPath) { [string]$latestWaitPath.FullName } else { "" }
  latestWaitForSaveStatus = $latestWaitStatus
  latestWaitForSaveBlockedReasons = @($latestWaitBlockedReasons)
  latestProbeStatus = $latestProbeStatus
  postSaveProbeActuallyRan = $postSaveProbeActuallyRan
  latestPostsaveAutogateSummary = if ($latestPostsavePath) { [string]$latestPostsavePath.FullName } else { "" }
  latestGeometryStatus = $geometryStatus
  latestHandoffStatus = $handoffStatus
  caesesProcessCount = $caesesProcessCount
  pidExists = $pidExists
  geometryReadyForAct = $geometryReady
  installedSatScopeProofStatus = $installedSatScopeProof.status
  installedSatScopeProofPass = $installedSatScopeProofPass
  installedSatScopeProofFreshForCurrentSource = $installedSatScopeProofFreshForCurrentSource
  actNoSolveReadbackP1P13 = $actNoSolveReadbackP1P13
  actNoSolveDpReplayP1P13 = $actNoSolveDpReplayP1P13
  installedActNoSolvePass = $installedActNoSolvePass
  meshPreflightStatus = $meshPreflightStatus
  meshPreflightFreshForCurrentAct = $meshPreflightFreshForCurrentAct
  installedSatScopeProofLastWriteUtc = if ($installedSatScopeProofLastWriteUtc) { $installedSatScopeProofLastWriteUtc.ToString("o") } else { "" }
  meshPreflightLastWriteUtc = if ($meshPreflightLastWriteUtc) { $meshPreflightLastWriteUtc.ToString("o") } else { "" }
  meshPreflightBlockedMrfPropWallLabels = $meshPreflightBlockedPropWallLabels
  meshPreflightBlockedInstalledSolidZone = $meshPreflightBlockedInstalledSolidZone
  meshPreflightReadyForMesh = $meshPreflightReadyForMesh
  meshPreflightReadyForFluentMrf = $meshPreflightReadyForMrf
  mrfInitializerPhysicsStatus = $mrfInitializerPhysicsStatus
  mrfInitializerPhysicsLastWriteUtc = if ($mrfInitializerPhysicsLastWriteUtc) { $mrfInitializerPhysicsLastWriteUtc.ToString("o") } else { "" }
  mrfInitializerPhysicsFreshForCurrentMesh = $mrfInitializerPhysicsFreshForCurrentMesh
  mrfInitializerPhysicsBlocked = $mrfInitializerPhysicsBlocked
  mrfInitializerPhysicsBlocksCurrentRoute = $mrfInitializerPhysicsBlocksCurrentRoute
  mrfInitializerPhysicsPass = $mrfInitializerPhysicsPass
  mrfInitializerPhysicsGate = $mrfInitializerPhysicsPath
  mrfInitializerExpectedDirectionKT = if ($mrfInitializerPhysics) { $mrfInitializerPhysics.expectedDirectionKT } else { $null }
  mrfInitializerAbsKQFromMx = if ($mrfInitializerPhysics) { $mrfInitializerPhysics.absKQFromMx } else { $null }
  mrfInitializerAbsEta0 = if ($mrfInitializerPhysics) { $mrfInitializerPhysics.absEta0 } else { $null }
  mrfInitializerReverseFlow = if ($mrfInitializerPhysics) { $mrfInitializerPhysics.reverseFlow } else { $null }
  rotatingWallTopologyStatus = $rotatingWallTopologyStatus
  currentTopologyEvidenceMatchesFieldAudit = $currentTopologyEvidenceMatchesFieldAudit
  rotatingWallTopologyStaleAfterGeometryRepair = $rotatingWallTopologyStaleAfterGeometryRepair
  hubBoreRepairBlocked = $hubBoreRepairBlocked
  hubBoreRepairOperator = $hubBoreRepairOperatorPath
  hubBoreRepairChecklist = $hubBoreRepairChecklistPath
  readyForMeshBeforeTopologyGate = $readyForMeshBeforeTopologyGate
  readyForFluentMrfBeforeTopologyGate = $readyForFluentMrfBeforeTopologyGate
  readyForSecondOrderMrfBeforeTopologyGate = $readyForSecondOrderMrfBeforeTopologyGate
  mrfPropWallSelectionNamed = if ($meshFluentPreflight -and $meshFluentPreflight.checks) { [bool]$meshFluentPreflight.checks.mrfPropWallSelectionNamed } else { $null }
  mrfPropWallSelectionRepaired = if ($meshFluentPreflight -and $meshFluentPreflight.checks) { [bool]$meshFluentPreflight.checks.mrfPropWallSelectionRepaired } else { $null }
  mrfPropWallReportingClean = if ($meshFluentPreflight -and $meshFluentPreflight.checks) { [bool]$meshFluentPreflight.checks.mrfPropWallReportingClean } else { $null }
  installedMrfReportingPass = if ($meshFluentPreflight -and $meshFluentPreflight.checks) { [bool]$meshFluentPreflight.checks.installedMrfReportingPass } else { $null }
  readyForMesh = $readyForMesh
  readyForFluentMrf = $readyForFluentMrf
  readyForSecondOrderMrf = $readyForSecondOrderMrf
  readyForSolverDoeRso = $false
  regressionPass = $regressionPass
  shapeAcceptanceEvidenceAvailable = $shapeAcceptanceEvidenceAvailable
  shapeEvidencePass = $shapeEvidencePass
  shapeSmoothNoseRadiusProfile = $shapeSmoothNoseRadiusProfile
  shapeRadiusProfileMatchesIntendedEnvelope = $shapeRadiusProfileMatchesIntendedEnvelope
  shapeProfileMaxReverseGrowthMm = $shapeProfileMaxReverseGrowthMm
  shapeProfileMaxAdjacentDropMm = $shapeProfileMaxAdjacentDropMm
  shapeProfileEnvelopeMaxAbsErrorMm = $shapeProfileEnvelopeMaxAbsErrorMm
  shapeProfileMaxEnvelopeErrorMm = $shapeProfileMaxEnvelopeErrorMm
  gearcaseSeparatedForLoadAccounting = $gearcaseSeparatedForLoadAccounting
  modelFidelityClass = "axisymmetric_outboard_nose_cap"
  requiredObjectPath = $requiredObjectPath
  requiredWallName = $requiredWallName
  hubBoreProbeRadiusMm = $hubBoreProbeRadiusMm
  nextGate = $nextGate
  nextCommand = $nextCommand
  directPostSaveCommand = $directPostSaveCommand
  waitForSaveCommand = $waitForSaveWrapper
  nextAction = $nextAction
  rows = $rows
  industryDecision = "Use CAESES 4.4 as the geometry master; use the installed CAESES ACT bridge for no-solve P1-P13 geometry proof; run Fluent Meshing only after the current installed SAT, readback, DP replay, shape/domain, topology, and mesh preflight gates pass. MRF convergence may start only after clean propeller blade/hub wall reporting is proven, no large hub-bore/internal rotating wall remains, and the first-order initializer has physically possible coefficients with small pressure-outlet reverse flow; DesignXplorer, optiSLang, and RSO remain blocked until convergence, separated reporting, and validation pass."
}

New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
$jsonPath = Join-Path $OutputRoot "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
$csvPath = Join-Path $OutputRoot "CAESES44_CURRENT_BRANCH_STATUS_LATEST.csv"
$report | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $jsonPath -Encoding ASCII
$rows | Export-Csv -LiteralPath $csvPath -NoTypeInformation

$result = [pscustomobject]@{
  Status = $status
  RunId = $RunId
  SummaryPath = $jsonPath
  CsvPath = $csvPath
  SourceProject = $sourceProject
  GeometryStatus = $geometryStatus
  HandoffStatus = $handoffStatus
  RequiredObjectPath = $requiredObjectPath
  RequiredWallName = $requiredWallName
  NextGate = $nextGate
  NextCommand = $nextCommand
  DirectPostSaveCommand = $directPostSaveCommand
  WaitForSaveCommand = $waitForSaveWrapper
  NextAction = $nextAction
  ReadyForMesh = $readyForMesh
  ReadyForFluentMrf = $readyForFluentMrf
  ReadyForSecondOrderMrf = $readyForSecondOrderMrf
  ReadyForSolverDoeRso = $false
}

if ($PassThru) {
  return $result
}

$result | Format-List
