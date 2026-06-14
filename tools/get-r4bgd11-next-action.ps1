param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [string]$ReadinessPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_REV4_r4bgd11_pre_cfx_readiness_latest.json"),
  [string]$VisualConfirmationPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_confirmation.json"),
  [string]$HealthPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_WORKSPACE_HEALTH_latest.json"),
  [int]$ElementCount = 1196001,
  [switch]$RefreshHealth,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

if ($RefreshHealth) {
  & (Join-Path $PSScriptRoot "test-ansys-cse-workspace-health.ps1") -FailOnError | Out-Null
}

if (-not (Test-Path -LiteralPath $ReadinessPath)) { throw "Readiness file not found: $ReadinessPath" }
$readiness = Get-Content -Raw -LiteralPath $ReadinessPath | ConvertFrom-Json

$visual = $null
if (Test-Path -LiteralPath $VisualConfirmationPath) {
  $visual = Get-Content -Raw -LiteralPath $VisualConfirmationPath | ConvertFrom-Json
}

$health = $null
if (Test-Path -LiteralPath $HealthPath) {
  $health = Get-Content -Raw -LiteralPath $HealthPath | ConvertFrom-Json
}

$latestFineYPlusProbe = $null
$latestCseHandoff = $null
$remoteRunsRoot = Join-Path $repoRoot "remote_runs"
if (Test-Path -LiteralPath $remoteRunsRoot) {
  $latestFineYPlusProbeDir = Get-ChildItem -LiteralPath $remoteRunsRoot -Directory -Filter "*r4bgd11*yplus_region_probe*" -ErrorAction SilentlyContinue |
    Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName "summary.json") } |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
  if ($latestFineYPlusProbeDir) {
    $latestFineYPlusProbe = Get-Content -Raw -LiteralPath (Join-Path $latestFineYPlusProbeDir.FullName "summary.json") | ConvertFrom-Json
  }

  $latestCseHandoffFile = Get-ChildItem -LiteralPath $remoteRunsRoot -Directory -Filter "r4bgd11*" -ErrorAction SilentlyContinue |
    ForEach-Object { Get-ChildItem -LiteralPath $_.FullName -Filter "*_CW_8_ai_handoff.json" -File -ErrorAction SilentlyContinue } |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
  if ($latestCseHandoffFile) {
    $latestCseHandoff = Get-Content -Raw -LiteralPath $latestCseHandoffFile.FullName | ConvertFrom-Json
    $sv = [string]$latestCseHandoff.schema_version
    if ($sv -ne "1.5") {
      Write-Warning "Latest CW_8 handoff has unexpected schema_version '$sv' (expected 1.5): $($latestCseHandoffFile.FullName). Metric reads below may be unreliable."
    }
    $latestCseHandoff | Add-Member -NotePropertyName localPath -NotePropertyValue $latestCseHandoffFile.FullName -Force
  }
}

function Get-HandoffMetricValue {
  param(
    [object]$Handoff,
    [string]$Name
  )
  if (-not $Handoff -or -not $Handoff.metrics) { return $null }
  $metric = @($Handoff.metrics | Where-Object { $_.name -eq $Name }) | Select-Object -First 1
  # A present-but-null metric value (uncomputable CEL expr -> JSON null) must return
  # $null, not coerce to 0.0 via [double]$null - otherwise lower-is-better gates read a
  # collapsed/uncomputed metric as a perfect 0 (mirrors analyze-cse-handoff.ps1's guard).
  if (-not $metric -or $null -eq $metric.value) { return $null }
  return [double]$metric.value
}

$localReport = Join-Path $repoRoot "visuals\bladegen_r4bgd11_000_promotion_20260520_002\R4BGD11_000_visual_inspection_report.html"
$localChecklist = Join-Path $repoRoot "plans\CODEX_TT_650_67MM_REV4_R4BGD11_VISUAL_INSPECTION_CHECKLIST.md"
$remotePackage = Join-Path ([string]$config.remoteRunRoot) "r4bgd11_000_visual_inspection_package"
$remoteReport = Join-Path $remotePackage "R4BGD11_000_visual_inspection_report.html"
$remoteChecklist = Join-Path $remotePackage "CODEX_TT_650_67MM_REV4_R4BGD11_VISUAL_INSPECTION_CHECKLIST.md"
$manifest = Join-Path $repoRoot "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_package_manifest_latest.json"

$nextAction = "REPAIR_GATE"
$nextActionDetail = "R4BGD11 is not ready for visual inspection. Run the workspace health gate and inspect readiness failures."
if ([bool]$readiness.ReadyForCfxKeDiagnostic) {
  $nextAction = "PREPARE_GUARDED_KE_DIAGNOSTIC"
  $nextActionDetail = "Visual gate is passed. Prepare only a guarded k-epsilon diagnostic first, not production SST validation."
  if ($latestFineYPlusProbe -and [int]$latestFineYPlusProbe.exitCode -eq 0) {
    $nextAction = "REPAIR_LOCAL_KE_YPLUS_LIMITERS"
    $nextActionDetail = "CFD-Post/CSE now runs on the PR2.2 diagnostic. Repair splitter/main TE, shroud-passage, and tip-GGI y+ limiters before DOE or PR ramp."
    $latestYPlusMax = @($latestFineYPlusProbe.topRegions | ForEach-Object { [double]$_.yplus_max } | Sort-Object -Descending | Select-Object -First 1)
    $latestYPlusAvg = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "yplus_ke_avg"
    $latestCseYPlusMax = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "yplus_ke_max"
    $latestPowerError = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "power_error"
    $latestRothalpyError = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "rothalpy_error"
    $latestMassFlowImbalance = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "mass_flow_imbalance"
    $effectiveYPlusMax = if ($null -ne $latestCseYPlusMax) {
      $latestCseYPlusMax
    }
    elseif ($latestYPlusMax.Count -gt 0) {
      [double]$latestYPlusMax[0]
    }
    else {
      $null
    }
    if (($null -ne $latestMassFlowImbalance -and $latestMassFlowImbalance -ge 0.95) -or
        ($null -ne $latestPowerError -and $latestPowerError -ge 0.95)) {
      $nextAction = "REJECT_BOUNDARY_MODE_AND_REPAIR_SETUP"
      $nextActionDetail = "Latest CSE handoff has scalar-sanity failure: mass flow or power balance collapsed. Do not use this boundary mode for DOE. Repair the outlet/inlet boundary strategy or add a real downstream extension before another PR or geometry ramp."
    }
    elseif ($null -ne $effectiveYPlusMax -and $effectiveYPlusMax -le 300) {
      $nextAction = "RAISE_KE_AVERAGE_AND_FIX_SETUP_GATES"
      $nextActionDetail = "Latest targeted mesh keeps max y+ below about 300, but the CW handoff still rejects average/region y+, power balance, or mass-flow consistency. Continue setup repair before DOE."
      if ($latestCseHandoff.localPath -match "outlet_ext_r50") {
        $nextAction = "REPAIR_R50_OUTLET_RECIRCULATION"
        $nextActionDetail = "Latest R50 outlet-extension mass-flow solve validates the outlet-block import path, but still wall-patches the outlet and has about 37.8% mass-flow imbalance. Keep geometry fixed; repair outlet recirculation/boundary strategy before geometry DOE."
      }
      if ($null -ne $latestYPlusAvg -and $latestYPlusAvg -ge 30 -and $latestYPlusAvg -le 150 -and
          $null -ne $latestPowerError -and $latestPowerError -le 0.05 -and
          $null -ne $latestRothalpyError -and $latestRothalpyError -le 0.05 -and
          $null -ne $latestMassFlowImbalance -and $latestMassFlowImbalance -le 0.05) {
        $nextAction = "PR_RAMP_OR_INITIALIZATION_CHECK"
        $nextActionDetail = "Latest mesh and setup gates are no longer hard-blocked. Continue with a controlled PR ramp/restart initialization before geometry DOE."
      }
    }
  }
}
elseif ([bool]$readiness.ReadyForVisualInspection -and -not [bool]$readiness.VisualConfirmed) {
  $nextAction = "OPEN_DESIGNMODELER_VISUAL_INSPECTION"
  $nextActionDetail = "Open the R4BGD11 Workbench project in DesignModeler/BladeEditor and inspect shroud/exducer geometry before any CFX setup."
}
elseif ([bool]$readiness.ReadyForVisualInspection -and [bool]$readiness.VisualConfirmed -and -not [bool]$readiness.ReadyForCfxKeDiagnostic) {
  $nextAction = "RERUN_READINESS"
  $nextActionDetail = "Visual record exists but readiness does not allow CFX. Rerun the visual workflow wrapper."
}

$passCommand = '.\tools\update-r4bgd11-visual-workflow.ps1 -Status pass -Inspector "<name>" -Notes "<short visual finding>" -ElementCount ' + $ElementCount
$failCommand = '.\tools\update-r4bgd11-visual-workflow.ps1 -Status fail -Inspector "<name>" -Notes "<short blocker>" -ElementCount ' + $ElementCount
$healthCommand = '.\tools\test-ansys-cse-workspace-health.ps1 -FailOnError'
$recommendedCores = [math]::Floor($ElementCount / 60000)
if ($recommendedCores -lt 1) { $recommendedCores = 1 }
if ($recommendedCores -gt 12) { $recommendedCores = 12 }

$result = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  projectKey = $ProjectKey
  candidate = if ($visual) { [string]$visual.candidate } else { "R4BGD11_000_D54_RV032_B28_PR314" }
  nextAction = $nextAction
  nextActionDetail = $nextActionDetail
  cfxBlocked = -not [bool]$readiness.ReadyForCfxKeDiagnostic
  readyForVisualInspection = [bool]$readiness.ReadyForVisualInspection
  visualConfirmed = [bool]$readiness.VisualConfirmed
  readyForCfxKeDiagnostic = [bool]$readiness.ReadyForCfxKeDiagnostic
  recommendedCores = $recommendedCores
  elementCount = $ElementCount
  reason = [string]$readiness.Reason
  latestFineYPlusProbe = if ($latestFineYPlusProbe) {
    [ordered]@{
      runId = [string]$latestFineYPlusProbe.runId
      exitCode = [int]$latestFineYPlusProbe.exitCode
      localRunDir = [string]$latestFineYPlusProbe.localRunDir
      topRegions = @($latestFineYPlusProbe.topRegions | Select-Object -First 5 region,yplus_avg,yplus_max)
    }
  } else { $null }
  latestCseHandoff = if ($latestCseHandoff) {
    [ordered]@{
      localPath = [string]$latestCseHandoff.localPath
      trustGrade = [string]$latestCseHandoff.trust.grade
      trustScore = [double]$latestCseHandoff.trust.score
      doeInclude = [int]$latestCseHandoff.doe_fit.include
      yplusKeAvg = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "yplus_ke_avg"
      yplusKeMax = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "yplus_ke_max"
      pressureRatioTt = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "pressure_ratio_tt"
      massFlow = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "mass_flow"
      massFlowInletAbs = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "mass_flow_inlet_abs"
      massFlowOutletAbs = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "mass_flow_outlet_abs"
      massFlowImbalance = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "mass_flow_imbalance"
      powerError = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "power_error"
      rothalpyError = Get-HandoffMetricValue -Handoff $latestCseHandoff -Name "rothalpy_error"
    }
  } else { $null }
  healthStatus = if ($health) { [string]$health.status } else { "missing" }
  healthSummary = if ($health) { [string]$health.summary } else { "Workspace health file missing." }
  openTargets = [ordered]@{
    workbenchProject = [string]$project.projectPath
    localVisualReport = $localReport
    localChecklist = $localChecklist
    remoteVisualPackage = $remotePackage
    remoteVisualReport = $remoteReport
    remoteChecklist = $remoteChecklist
    manifest = $manifest
  }
  recordCommands = [ordered]@{
    pass = $passCommand
    fail = $failCommand
    health = $healthCommand
  }
}

if ($PassThru) { return [pscustomobject]$result }

[pscustomobject]$result | Format-List `
  generatedAtLocal,projectKey,candidate,nextAction,nextActionDetail,cfxBlocked,readyForVisualInspection,visualConfirmed,readyForCfxKeDiagnostic,recommendedCores,elementCount,reason,healthStatus,healthSummary

if ($result.latestFineYPlusProbe) {
  Write-Host ""
  Write-Host "Latest fine y+ probe:" -ForegroundColor Cyan
  [pscustomobject]$result.latestFineYPlusProbe | Format-List runId,exitCode,localRunDir
  @($result.latestFineYPlusProbe.topRegions) | Format-Table -AutoSize
}

if ($result.latestCseHandoff) {
  Write-Host ""
  Write-Host "Latest CW_8 handoff:" -ForegroundColor Cyan
  [pscustomobject]$result.latestCseHandoff | Format-List
}

Write-Host ""
Write-Host "Open / inspect:" -ForegroundColor Cyan
[pscustomobject]$result.openTargets | Format-List

Write-Host "Record result:" -ForegroundColor Cyan
[pscustomobject]$result.recordCommands | Format-List
