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

function Get-FirstAeroStrategy {
  param($Strategies)
  foreach ($strategy in @($Strategies)) {
    if ([string]$strategy.mode -ne "SETUP FIRST") { return $strategy }
  }
  return Get-FirstArrayItem $Strategies
}

function Get-GateCautions {
  param($Gates)
  $items = @()
  foreach ($gate in @($Gates)) {
    $status = [string]$gate.status
    $blocks = 0
    if ($null -ne $gate.blocks_doe) { $blocks = [int]$gate.blocks_doe }
    if ($blocks -eq 0 -and $status -ne "" -and $status -ne "PASS") {
      $items += $gate
    }
  }
  return $items
}

$trustGrade = [string]$handoff.trust.grade
$trustScore = [double]$handoff.trust.score
$doeInclude = [int]$handoff.doe_fit.include
$blockers = @($handoff.doe_blockers)
$topStrategy = Get-FirstAeroStrategy $handoff.optimization_strategy
$topAction = Get-FirstArrayItem $handoff.ranked_action_plan
$fingerprint = @($handoff.fingerprint) -join " | "
$gateCautions = Get-GateCautions $handoff.reliability_gates
$gateCautionText = @($gateCautions | ForEach-Object { "$($_.name) $($_.status)=$($_.value) limit $($_.limit)" }) -join "; "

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
    validation_metrics = @("GATE Power Error LE 0p025", "GATE Rothalpy Error LE 0p020", "GATE Eff Cross Check LE 0p030", "GATE Yplus Max LE 2 SST")
    stop_condition = "Do not resume aero DOE until no hard DOE blockers remain and trust is MEDIUM or HIGH."
    recommendation_type = "setup_fix"
  }
}
elseif ($topStrategy) {
  $watch = Join-WatchMetrics $topStrategy.watch
  if ($watch.Count -eq 0 -and $topAction) { $watch = @($topAction.label) }
  $validation = @($watch + @("GATE Power Error LE 0p025", "GATE Rothalpy Error LE 0p020", "GATE Eff Cross Check LE 0p030") | Select-Object -Unique)
  $cautionClause = if ($gateCautions.Count -gt 0) { " Non-blocking cautions to keep on the dashboard: $gateCautionText." } else { "" }
  $recommendation = [ordered]@{
    summary = "Proceed with the strongest aero move: $($topStrategy.mode)."
    confidence = if ($trustGrade -eq "HIGH") { "high" } else { "medium" }
    next_change = "Run a controlled aero perturbation: $([string]$topStrategy.change)"
    rationale = "DOE fit is enabled with trust $trustScore $trustGrade. Fingerprint is '$fingerprint'. The strongest non-setup strategy is $($topStrategy.mode) with priority $([math]::Round([double]$topStrategy.priority,2)).$cautionClause"
    validation_metrics = $validation
    stop_condition = "$([string]$topStrategy.stop_condition) Also stop if any reliability caution becomes a hard DOE blocker."
    recommendation_type = "aero_doe"
    selected_strategy = [ordered]@{
      mode = [string]$topStrategy.mode
      priority = [double]$topStrategy.priority
      rank = [int]$topStrategy.rank
    }
    reliability_cautions = @($gateCautions | ForEach-Object {
      [ordered]@{
        name = [string]$_.name
        status = [string]$_.status
        value = $_.value
        limit = [string]$_.limit
        action = [string]$_.action
      }
    })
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
    recommendation_type = "metric_target"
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
    recommendation_type = "exploratory_sweep"
  }
}

$recommendation | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $jsonOut -Encoding ASCII
@(
  "SUMMARY: $($recommendation.summary)",
  "CONFIDENCE: $($recommendation.confidence)",
  "TYPE: $($recommendation.recommendation_type)",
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
