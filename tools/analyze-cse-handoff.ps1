param(
  [Parameter(Mandatory=$true)]
  [string]$HandoffJson,

  [string]$OutputDirectory = "",
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $HandoffJson)) {
  throw "Handoff JSON not found: $HandoffJson"
}

$handoff = Get-Content -Raw -LiteralPath $HandoffJson | ConvertFrom-Json

# Contract guard: refuse to emit a confident-looking recommendation from a
# handoff whose schema we do not understand. Without this, a renamed/missing
# key silently coerces to 0 below ([double]/[int]) and looks authoritative.
$AcceptedSchemaVersion = "1.5"
$sv = [string]$handoff.schema_version
if ($sv -ne $AcceptedSchemaVersion) {
  throw "Unsupported ai_handoff schema_version '$sv' (expected $AcceptedSchemaVersion): $HandoffJson"
}
if ($null -eq $handoff.trust -or $null -eq $handoff.trust.score -or $null -eq $handoff.trust.grade) {
  throw "ai_handoff missing required 'trust' (score/grade): $HandoffJson"
}
if ($null -eq $handoff.doe_fit -or $null -eq $handoff.doe_fit.include) {
  throw "ai_handoff missing required 'doe_fit.include': $HandoffJson"
}

if (-not $OutputDirectory) {
  $OutputDirectory = Split-Path -Parent (Resolve-Path -LiteralPath $HandoffJson)
}
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null

$baseName = [IO.Path]::GetFileNameWithoutExtension($HandoffJson) -replace '_ai_handoff$',''
$jsonOut = Join-Path $OutputDirectory ($baseName + "_ai_recommendation.json")
$txtOut = Join-Path $OutputDirectory ($baseName + "_ai_recommendation.txt")

function Get-FirstArrayItem {
  param($Value)
  if ($null -eq $Value) { return $null }
  $items = @($Value)
  if ($items.Count -eq 0) { return $null }
  return $items[0]
}

function Join-WatchMetrics {
  param([string]$Watch)
  if (-not $Watch) { return @() }
  return @($Watch -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
}

$trustGrade = [string]$handoff.trust.grade
$trustScore = [double]$handoff.trust.score
$doeInclude = [int]$handoff.doe_fit.include
# Pick the y+ gate to cite by the run's turbulence model (KE default) so we do
# not tell a wall-function operator to chase y+ <= 2.
$turbModel = [string]$handoff.turbulence_model
if (-not $turbModel) { $turbModel = "ke" }
$yplusGateMetric = if ($turbModel -eq "sst") { "GATE Yplus Max LE 2 SST" } else { "GATE Yplus Max kE LE 300" }
$blockers = @($handoff.doe_blockers)
$topStrategy = Get-FirstArrayItem $handoff.optimization_strategy
$topAction = Get-FirstArrayItem $handoff.ranked_action_plan
$fingerprint = @($handoff.fingerprint) -join " | "

if ($blockers.Count -gt 0 -or $trustGrade -eq "REJECT" -or $doeInclude -eq 0) {
  $blockerNames = @($blockers | ForEach-Object { $_.name }) -join ", "
  if (-not $blockerNames) { $blockerNames = "trust/DOE gate" }
  $blockerActions = @($blockers | ForEach-Object { $_.action }) -join "; "
  if (-not $blockerActions) { $blockerActions = "clear failed reliability gates before geometry changes" }

  $recommendation = [ordered]@{
    summary = "Reject this CFD result for geometry optimization until reliability gates are cleared."
    confidence = "high"
    next_change = "Keep geometry fixed and rerun/setup-fix the case to clear: $blockerNames."
    rationale = "Trust is $trustScore $trustGrade and DOE fit is '$($handoff.doe_fit.text)'. Required setup actions: $blockerActions."
    validation_metrics = @("GATE Power Error LE 0p025", "GATE Rothalpy Error LE 0p020", "GATE Eff Cross Check LE 0p030", $yplusGateMetric)
    stop_condition = "Do not resume aero DOE until no hard DOE blockers remain and trust is MEDIUM or HIGH."
  }
}
elseif ($topStrategy) {
  $watch = Join-WatchMetrics $topStrategy.watch
  if ($watch.Count -eq 0 -and $topAction) { $watch = @($topAction.label) }
  $recommendation = [ordered]@{
    summary = "Use the top CSE strategy index for the next controlled perturbation."
    confidence = if ($trustGrade -eq "HIGH") { "high" } else { "medium" }
    next_change = [string]$topStrategy.change
    rationale = "Trust is $trustScore $trustGrade, DOE fit is enabled, fingerprint is '$fingerprint', and the top strategy is $($topStrategy.mode) with priority $([math]::Round([double]$topStrategy.priority,2))."
    validation_metrics = $watch
    stop_condition = [string]$topStrategy.stop_condition
  }
}
elseif ($topAction) {
  $recommendation = [ordered]@{
    summary = "Use the highest-ranked failing metric as the next perturbation target."
    confidence = "medium"
    next_change = [string]$topAction.lever
    rationale = "Trust is $trustScore $trustGrade and the top failing action is $($topAction.label)."
    validation_metrics = @($topAction.label)
    stop_condition = "Stop if the target metric improves while total efficiency or reliability gates degrade."
  }
}
else {
  $recommendation = [ordered]@{
    summary = "No dominant lever was detected."
    confidence = "low"
    next_change = "Run a small local sensitivity sweep around the current design point."
    rationale = "The handoff did not contain a dominant strategy or ranked action."
    validation_metrics = @("health", "trust", "efficiency", "first_move_severity")
    stop_condition = "Stop when one strategy index becomes dominant or any reliability gate fails."
  }
}

$recommendation | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $jsonOut -Encoding ASCII
@(
  "SUMMARY: $($recommendation.summary)",
  "CONFIDENCE: $($recommendation.confidence)",
  "NEXT CHANGE: $($recommendation.next_change)",
  "RATIONALE: $($recommendation.rationale)",
  "VALIDATION METRICS: $($recommendation.validation_metrics -join '; ')",
  "STOP CONDITION: $($recommendation.stop_condition)"
) | Set-Content -LiteralPath $txtOut -Encoding ASCII

if ($PassThru) {
  [pscustomobject]@{
    HandoffJson = (Resolve-Path -LiteralPath $HandoffJson).Path
    RecommendationJson = $jsonOut
    RecommendationTxt = $txtOut
    Confidence = $recommendation.confidence
    NextChange = $recommendation.next_change
  }
}
else {
  Write-Host "Wrote $jsonOut"
  Write-Host "Wrote $txtOut"
}
