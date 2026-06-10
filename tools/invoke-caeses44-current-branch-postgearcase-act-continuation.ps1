param(
  [string]$GeometryGateSummaryPath = "",
  [string]$RunId = "",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [switch]$RunBridgeRefresh,
  [switch]$RunReadback,
  [switch]$RunDpTable,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$cfdCommon = Join-Path $PSScriptRoot "cfd-common.ps1"
$caesesRunRoot = Join-Path $repoRoot "caeses_runs"
$sourceProject = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
$sourceProjectLastWriteUtcAtProbe = "2026-05-30T06:52:00.1368947Z"
$localFscPath = Join-Path $PSScriptRoot "caeses44-current-branch-postgearcase-act-export.fsc"
$remoteFscPath = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\caeses44-current-branch-postgearcase-act-export.fsc"
$installedGeometryName = "installed_propeller_final.sat"
$validatedPreGearcaseBridge = "C:\ansys_projects\caeses44_act_bridge_refresh_tip015_20260530_002\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_TIP015.wbpj"
$bridgePrep = Join-Path $PSScriptRoot "invoke-caeses44-workbench-native-act-bridge-prep.ps1"
$readback = Join-Path $PSScriptRoot "invoke-caeses44-act-nosolve-readback.ps1"
$dpTable = Join-Path $PSScriptRoot "invoke-caeses44-act-nosolve-dp-table.ps1"
$postGearcaseDpTablePath = Join-Path $repoRoot "plans\CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json"

foreach ($requiredPath in @($cfdCommon, $localFscPath, $bridgePrep, $readback, $dpTable, $postGearcaseDpTablePath)) {
  if (-not (Test-Path -LiteralPath $requiredPath)) {
    throw "Required continuation file not found: $requiredPath"
  }
}
. $cfdCommon

function ConvertTo-PowerShellSingleQuotedArg {
  param([string]$Text)
  return "'" + ([string]$Text).Replace("'", "''") + "'"
}

function Get-BridgeTargetProjectPath {
  param($BridgeOutput)
  if ($null -eq $BridgeOutput) { return "" }
  if ($BridgeOutput.PSObject.Properties["targetProjectPath"]) {
    return [string]$BridgeOutput.targetProjectPath
  }
  if ($BridgeOutput.PSObject.Properties["TargetProjectPath"]) {
    return [string]$BridgeOutput.TargetProjectPath
  }
  if ($BridgeOutput.PSObject.Properties["Summary"] -and $BridgeOutput.Summary) {
    if ($BridgeOutput.Summary.PSObject.Properties["targetProjectPath"]) {
      return [string]$BridgeOutput.Summary.targetProjectPath
    }
    if ($BridgeOutput.Summary.PSObject.Properties["TargetProjectPath"]) {
      return [string]$BridgeOutput.Summary.TargetProjectPath
    }
  }
  return ""
}

if (-not $RunId) {
  $RunId = "caeses44_current_branch_postgearcase_act_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

if ([string]::IsNullOrWhiteSpace($GeometryGateSummaryPath)) {
  $latest = Get-ChildItem -LiteralPath $caesesRunRoot -Recurse -Filter "postsave_autogate_summary.json" -ErrorAction SilentlyContinue |
    Where-Object {
      $_.FullName -like "*caeses44_current_branch_postgearcase*" -or
      $_.FullName -like "*openprop_post_caeses_repair_domain*"
    } |
    Sort-Object LastWriteTimeUtc -Descending |
    Select-Object -First 1
  if ($latest) {
    $GeometryGateSummaryPath = [string]$latest.FullName
  }
}

$geometryGate = $null
if (-not [string]::IsNullOrWhiteSpace($GeometryGateSummaryPath) -and (Test-Path -LiteralPath $GeometryGateSummaryPath)) {
  $geometryGate = Get-Content -Raw -LiteralPath $GeometryGateSummaryPath | ConvertFrom-Json
}

$geometryGateReady = $false
$geometryGateStatus = "missing"
$geometryGateModelFidelityClass = ""
$geometryGateNotFullLowerUnit = $null
$modelFidelityReady = $false
$geometryGateSourceProject = ""
$geometryGateFdbLastWriteTimeUtc = ""
$geometryGateSourcePathReady = $false
$geometryGateSourceTimestampReady = $false
$geometryGateShapeEvidenceAvailable = $false
$geometryGateCenterBoreClosedAtRoot = $false
$geometryGateRootEndCoversHubFace = $false
$geometryGateSmoothNoseRadiusProfile = $false
$geometryGateRadiusProfileMatchesIntendedEnvelope = $false
$geometryGateSolidBody = $false
$geometryGateShapeEvidenceReady = $false
$geometryGateGearcaseSeparatedForLoadAccounting = $false
if ($geometryGate) {
  $geometryGateStatus = [string]$geometryGate.status
  $geometryGateSourceProject = [string]$geometryGate.sourceProject
  if ($geometryGate.preflight -and $geometryGate.preflight.fdbLastWriteTimeUtc) {
    $geometryGateFdbLastWriteTimeUtc = [string]$geometryGate.preflight.fdbLastWriteTimeUtc
  }
  $shapeEvidence = $geometryGate.shapeAcceptanceEvidence
  if ($shapeEvidence) {
    $geometryGateModelFidelityClass = [string]$shapeEvidence.modelFidelityClass
    $geometryGateNotFullLowerUnit = $shapeEvidence.modelFidelityNotFullLowerUnit
    $geometryGateShapeEvidenceAvailable = [bool]$shapeEvidence.evidenceAvailable
    $geometryGateCenterBoreClosedAtRoot = [bool]$shapeEvidence.centerBoreClosedAtRoot
    $geometryGateRootEndCoversHubFace = [bool]$shapeEvidence.rootEndCoversHubFace
    $geometryGateSmoothNoseRadiusProfile = [bool]$shapeEvidence.smoothNoseRadiusProfile
    $geometryGateRadiusProfileMatchesIntendedEnvelope = [bool]$shapeEvidence.radiusProfileMatchesIntendedEnvelope
    $geometryGateSolidBody = [bool]$shapeEvidence.isSolidBody
  }
  $domainGateEvidence = $geometryGate.domainGate
  $domainGateChecks = if ($domainGateEvidence) { $domainGateEvidence.checks } else { $null }
  $domainGateLoadAccounting = if ($domainGateEvidence) { $domainGateEvidence.loadAccounting } else { $null }
  $geometryGateGearcaseSeparatedForLoadAccounting = [bool](
    ($domainGateChecks -and [bool]$domainGateChecks.gearcaseSeparatedForLoadAccounting) -or
    ($domainGateLoadAccounting -and [bool]$domainGateLoadAccounting.readyForSeparatedInstalledReporting)
  )
  $geometryGateNotFullLowerUnitExplicitFalse = $false
  if ($null -ne $geometryGateNotFullLowerUnit) {
    $geometryGateNotFullLowerUnitExplicitFalse = (
      [string]$geometryGateNotFullLowerUnit
    ).Trim().Equals("false", [StringComparison]::OrdinalIgnoreCase)
  }
  $modelFidelityReady = (
    $geometryGateModelFidelityClass -eq "axisymmetric_outboard_nose_cap" -and
    (-not $geometryGateNotFullLowerUnitExplicitFalse)
  )
  $geometryGateShapeEvidenceReady = [bool](
    $geometryGateShapeEvidenceAvailable -and
    $geometryGateCenterBoreClosedAtRoot -and
    $geometryGateRootEndCoversHubFace -and
    $geometryGateSmoothNoseRadiusProfile -and
    $geometryGateRadiusProfileMatchesIntendedEnvelope -and
    $geometryGateSolidBody
  )
  $geometryGateSourcePathReady = [StringComparer]::OrdinalIgnoreCase.Equals($geometryGateSourceProject, $sourceProject)
  if (-not [string]::IsNullOrWhiteSpace($geometryGateFdbLastWriteTimeUtc)) {
    try {
      $geometryGateSourceTimestampReady = (
        [DateTimeOffset]::Parse($geometryGateFdbLastWriteTimeUtc).UtcDateTime -gt
        [DateTimeOffset]::Parse($sourceProjectLastWriteUtcAtProbe).UtcDateTime
      )
    } catch {
      $geometryGateSourceTimestampReady = ([string]$geometryGateFdbLastWriteTimeUtc -gt [string]$sourceProjectLastWriteUtcAtProbe)
    }
  }
  $geometryGateReady = (
    (
      ([bool]$geometryGate.readyForWorkbenchActContinuation -and [string]$geometryGate.status -eq "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION") -or
      ([bool]$geometryGate.readyForFluentMeshGate -and [string]$geometryGate.status -eq "POSTSAVE_AUTOGATE_READY_FOR_FLUENT_MESH_GATE")
    ) -and
    [string]$geometryGate.handoffStatus -eq "GEARCASE_HANDOFF_DOMAIN_GATE_PASS" -and
    $modelFidelityReady -and
    $geometryGateSourcePathReady -and
    $geometryGateSourceTimestampReady -and
    $geometryGateShapeEvidenceReady -and
    $geometryGateGearcaseSeparatedForLoadAccounting
  )
}

$targetBridgeRoot = "C:\ansys_projects\${RunId}_bridge"
$targetReadbackRoot = "C:\ansys_projects\${RunId}_readback"
$targetDpRoot = "C:\ansys_projects\${RunId}_dp_table"
$targetBridgeProject = Join-Path $targetBridgeRoot "CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_POSTGEARCASE.wbpj"
$targetReadbackProject = Join-Path $targetReadbackRoot "CAESES44_PROPELLER_ACT_NOSOLVE_READBACK_POSTGEARCASE.wbpj"
$targetDpProject = Join-Path $targetDpRoot "CAESES44_PROPELLER_ACT_NOSOLVE_DP_TABLE_POSTGEARCASE.wbpj"

$commands = [ordered]@{
  deployFsc = "Copy $localFscPath to $remoteFscPath on the left CFD PC before bridge refresh."
  bridgeRefresh = "$bridgePrep -SourceProjectPath '$validatedPreGearcaseBridge' -FscRemotePath '$remoteFscPath' -GeometryName '$installedGeometryName' -TargetProjectRoot '$targetBridgeRoot' -TargetProjectName 'CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_POSTGEARCASE.wbpj' -RunId '${RunId}_bridge' -TipSmoothing 0.15 -TipParameter 0.15 -PassThru"
  noSolveReadback = "$readback -SourceProjectPath '$targetBridgeProject' -ExpectedTableJsonPath '$postGearcaseDpTablePath' -TargetProjectRoot '$targetReadbackRoot' -TargetProjectName 'CAESES44_PROPELLER_ACT_NOSOLVE_READBACK_POSTGEARCASE.wbpj' -RunId '${RunId}_readback' -PassThru"
  noSolveDpTable = "$dpTable -SourceProjectPath '$targetBridgeProject' -TableJsonPath '$postGearcaseDpTablePath' -TargetProjectRoot '$targetDpRoot' -TargetProjectName 'CAESES44_PROPELLER_ACT_NOSOLVE_DP_TABLE_POSTGEARCASE.wbpj' -RunId '${RunId}_dp_table' -PassThru"
}

$status = if ($geometryGateReady) {
  "POSTGEARCASE_ACT_CONTINUATION_READY_NO_SOLVE"
} else {
  "POSTGEARCASE_ACT_CONTINUATION_BLOCKED_GEOMETRY_GATE"
}

$outputs = [ordered]@{
  deployFsc = $null
  bridgeRefresh = $null
  noSolveReadback = $null
  noSolveDpTable = $null
}

if (($RunBridgeRefresh -or $RunReadback -or $RunDpTable) -and -not $geometryGateReady) {
  $result = [pscustomobject]@{
    Status = $status
    RunId = $RunId
    SourceProject = $sourceProject
    SourceProjectLastWriteUtcAtProbe = $sourceProjectLastWriteUtcAtProbe
    InstalledGeometryName = $installedGeometryName
    GeometryGateSummaryPath = $GeometryGateSummaryPath
    GeometryGateStatus = $geometryGateStatus
    GeometryGateReady = $geometryGateReady
    GeometryGateSourceProject = $geometryGateSourceProject
    GeometryGateFdbLastWriteTimeUtc = $geometryGateFdbLastWriteTimeUtc
    GeometryGateSourcePathReady = $geometryGateSourcePathReady
    GeometryGateSourceTimestampReady = $geometryGateSourceTimestampReady
    GeometryGateModelFidelityClass = $geometryGateModelFidelityClass
    GeometryGateNotFullLowerUnit = $geometryGateNotFullLowerUnit
    ModelFidelityReady = $modelFidelityReady
    GeometryGateShapeEvidenceAvailable = $geometryGateShapeEvidenceAvailable
    GeometryGateCenterBoreClosedAtRoot = $geometryGateCenterBoreClosedAtRoot
    GeometryGateRootEndCoversHubFace = $geometryGateRootEndCoversHubFace
    GeometryGateSmoothNoseRadiusProfile = $geometryGateSmoothNoseRadiusProfile
    GeometryGateRadiusProfileMatchesIntendedEnvelope = $geometryGateRadiusProfileMatchesIntendedEnvelope
    GeometryGateSolidBody = $geometryGateSolidBody
    GeometryGateShapeEvidenceReady = $geometryGateShapeEvidenceReady
    GeometryGateGearcaseSeparatedForLoadAccounting = $geometryGateGearcaseSeparatedForLoadAccounting
    Commands = $commands
    Outputs = $outputs
    ReadyForMesh = $false
    ReadyForSolverDoeRso = $false
    NextAction = "Run the current-branch post-gearcase probe/domain wrapper after saving |02_solid|gearcase_final; ACT refresh stays blocked until that gate proves source freshness, smoothNoseRadiusProfile, intended profile-envelope match, hub-face/bore coverage, separated gearcase_wall load accounting, and axisymmetric_outboard_nose_cap fidelity evidence."
    IndustryDecision = "ANSYS Workbench ACT is only allowed after a dedicated stationary gearcase export, separated domain/wall identity, smooth nose radius profile, intended smooth outboard nose-cone envelope match, center-bore coverage, and axisymmetric_outboard_nose_cap fidelity evidence are proven. This prevents solver DOE/RSO from using stale, prop-only, blunt, or mismatched installed geometry."
  }
  if ($PassThru) { return $result }
  $result | Format-List
  return
}

if ($RunBridgeRefresh) {
  $config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
  $remoteFscDir = Split-Path -Parent $remoteFscPath
  Invoke-CfdRemotePowerShell `
    -SshHost $config.sshHost `
    -Script ("New-Item -ItemType Directory -Force -Path {0} | Out-Null" -f (ConvertTo-PowerShellSingleQuotedArg $remoteFscDir)) | Out-Null
  Copy-CfdToRemote `
    -SshHost $config.sshHost `
    -LocalPath $localFscPath `
    -RemoteDirectory $remoteFscDir
  $outputs.deployFsc = [ordered]@{
    sshHost = [string]$config.sshHost
    localPath = $localFscPath
    remotePath = $remoteFscPath
    completed = $true
  }
  $outputs.bridgeRefresh = & $bridgePrep `
    -SourceProjectPath $validatedPreGearcaseBridge `
    -FscRemotePath $remoteFscPath `
    -GeometryName $installedGeometryName `
    -TargetProjectRoot $targetBridgeRoot `
    -TargetProjectName "CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_POSTGEARCASE.wbpj" `
    -RunId "${RunId}_bridge" `
    -TipSmoothing "0.15" `
    -TipParameter "0.15" `
    -PassThru
}

if ($RunReadback) {
  $readbackSource = if ($outputs.bridgeRefresh) { Get-BridgeTargetProjectPath -BridgeOutput $outputs.bridgeRefresh } else { $targetBridgeProject }
  if ([string]::IsNullOrWhiteSpace($readbackSource)) {
    throw "Bridge refresh did not return a target project path for no-solve readback."
  }
  $outputs.noSolveReadback = & $readback `
    -SourceProjectPath $readbackSource `
    -ExpectedTableJsonPath $postGearcaseDpTablePath `
    -TargetProjectRoot $targetReadbackRoot `
    -TargetProjectName "CAESES44_PROPELLER_ACT_NOSOLVE_READBACK_POSTGEARCASE.wbpj" `
    -RunId "${RunId}_readback" `
    -PassThru
}

if ($RunDpTable) {
  $dpSource = if ($outputs.bridgeRefresh) { Get-BridgeTargetProjectPath -BridgeOutput $outputs.bridgeRefresh } else { $targetBridgeProject }
  if ([string]::IsNullOrWhiteSpace($dpSource)) {
    throw "Bridge refresh did not return a target project path for no-solve DP replay."
  }
  $outputs.noSolveDpTable = & $dpTable `
    -SourceProjectPath $dpSource `
    -TableJsonPath $postGearcaseDpTablePath `
    -TargetProjectRoot $targetDpRoot `
    -TargetProjectName "CAESES44_PROPELLER_ACT_NOSOLVE_DP_TABLE_POSTGEARCASE.wbpj" `
    -RunId "${RunId}_dp_table" `
    -PassThru
}

$result = [pscustomobject]@{
  Status = $status
  RunId = $RunId
  SourceProject = $sourceProject
  SourceProjectLastWriteUtcAtProbe = $sourceProjectLastWriteUtcAtProbe
  LocalFscPath = $localFscPath
  RemoteFscPath = $remoteFscPath
  InstalledGeometryName = $installedGeometryName
  PostGearcaseDpTablePath = $postGearcaseDpTablePath
  GeometryGateSummaryPath = $GeometryGateSummaryPath
  GeometryGateStatus = $geometryGateStatus
  GeometryGateReady = $geometryGateReady
  GeometryGateSourceProject = $geometryGateSourceProject
  GeometryGateFdbLastWriteTimeUtc = $geometryGateFdbLastWriteTimeUtc
  GeometryGateSourcePathReady = $geometryGateSourcePathReady
  GeometryGateSourceTimestampReady = $geometryGateSourceTimestampReady
  GeometryGateModelFidelityClass = $geometryGateModelFidelityClass
  GeometryGateNotFullLowerUnit = $geometryGateNotFullLowerUnit
  ModelFidelityReady = $modelFidelityReady
  GeometryGateShapeEvidenceAvailable = $geometryGateShapeEvidenceAvailable
  GeometryGateCenterBoreClosedAtRoot = $geometryGateCenterBoreClosedAtRoot
  GeometryGateRootEndCoversHubFace = $geometryGateRootEndCoversHubFace
  GeometryGateSmoothNoseRadiusProfile = $geometryGateSmoothNoseRadiusProfile
  GeometryGateRadiusProfileMatchesIntendedEnvelope = $geometryGateRadiusProfileMatchesIntendedEnvelope
  GeometryGateSolidBody = $geometryGateSolidBody
  GeometryGateShapeEvidenceReady = $geometryGateShapeEvidenceReady
  GeometryGateGearcaseSeparatedForLoadAccounting = $geometryGateGearcaseSeparatedForLoadAccounting
  InstalledActPreferred = $true
  CustomActFallbackOnly = $true
  Commands = $commands
  Outputs = $outputs
  ReadyForMesh = $false
  ReadyForSolverDoeRso = $false
  NextAction = if ($geometryGateReady) {
    "Deploy the post-gearcase ACT FSC beside the CAESES source, refresh the installed ACT bridge on a copied Workbench project with geometry_name installed_propeller_final.sat, then run no-solve readback and no-solve DP replay."
  } else {
    "Save |02_solid|gearcase_final with gearcase_wall, run the post-gearcase probe/domain wrapper, then rerun this ACT continuation gate; it also requires smoothNoseRadiusProfile, intended profile-envelope match, hub-face/bore coverage, separated gearcase_wall load accounting, and axisymmetric_outboard_nose_cap fidelity evidence."
  }
  IndustryDecision = "Use the installed CAESES-to-ANSYS ACT extension first because it already passed copied-project no-solve parameter regeneration. Keep custom ACT/App Builder as fallback only if post-gearcase bridge refresh cannot preserve gearcase_wall/current parameters after the current-source, smooth-nose, intended-envelope, separated-load-accounting geometry gate passes."
}

if ($PassThru) {
  return $result
}

$result | Format-List
