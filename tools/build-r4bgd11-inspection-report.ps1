param(
  [string]$ReadinessPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_REV4_r4bgd11_pre_cfx_readiness_latest.json"),
  [string]$VisualDir = (Join-Path (Split-Path -Parent $PSScriptRoot) "visuals\bladegen_r4bgd11_000_promotion_20260520_002"),
  [string]$DmCaptureStatusPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_REV4_R4BGD11_DM_CAPTURE_STATUS.md"),
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "visuals\bladegen_r4bgd11_000_promotion_20260520_002\R4BGD11_000_visual_inspection_report.html")
)

$ErrorActionPreference = "Stop"

function H {
  param($Value)
  return [System.Net.WebUtility]::HtmlEncode([string]$Value)
}

function StatusPill {
  param([bool]$Ok, [string]$TrueText, [string]$FalseText)
  if ($Ok) {
    return "<span class='pill pass'>" + (H $TrueText) + "</span>"
  }
  return "<span class='pill block'>" + (H $FalseText) + "</span>"
}

if (-not (Test-Path -LiteralPath $ReadinessPath)) { throw "Readiness file not found: $ReadinessPath" }
if (-not (Test-Path -LiteralPath $VisualDir)) { throw "Visual directory not found: $VisualDir" }

$readiness = Get-Content -Raw -LiteralPath $ReadinessPath | ConvertFrom-Json
$gate = $readiness.BgdGate
$confirmation = $readiness.VisualConfirmation
$dmStatus = if (Test-Path -LiteralPath $DmCaptureStatusPath) { Get-Content -Raw -LiteralPath $DmCaptureStatusPath } else { "" }

$decision = if ([bool]$readiness.ReadyForCfxKeDiagnostic) { "READY FOR GUARDED K-EPSILON DIAGNOSTIC" } else { "CFX BLOCKED" }
$decisionClass = if ([bool]$readiness.ReadyForCfxKeDiagnostic) { "pass" } else { "block" }
$generatedAt = Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz"

$reportDir = Split-Path -Parent $OutputPath
New-Item -ItemType Directory -Force -Path $reportDir | Out-Null

$html = @"
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>R4BGD11_000 Visual Inspection Report</title>
  <style>
    body { font-family: "Segoe UI", Arial, sans-serif; margin: 24px; color: #202124; line-height: 1.42; }
    h1, h2 { margin: 0 0 12px; }
    h1 { font-size: 26px; }
    h2 { font-size: 18px; margin-top: 28px; border-bottom: 1px solid #ddd; padding-bottom: 6px; }
    .meta { color: #5f6368; margin-bottom: 18px; }
    .pill { display: inline-block; padding: 4px 9px; border-radius: 4px; font-weight: 600; font-size: 12px; margin: 2px 4px 2px 0; }
    .pass { background: #e6f4ea; color: #137333; }
    .warn { background: #fef7e0; color: #9a6700; }
    .block { background: #fce8e6; color: #a50e0e; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 12px; }
    .box { border: 1px solid #ddd; border-radius: 6px; padding: 14px; background: #fff; }
    table { border-collapse: collapse; width: 100%; }
    th, td { text-align: left; border-bottom: 1px solid #eee; padding: 7px 8px; vertical-align: top; }
    th { background: #f8f9fa; }
    img { max-width: 100%; border: 1px solid #ddd; border-radius: 6px; background: #fff; }
    pre { white-space: pre-wrap; background: #f8f9fa; border: 1px solid #ddd; border-radius: 6px; padding: 12px; }
    code { font-family: Consolas, monospace; }
    .decision { font-size: 16px; margin-bottom: 12px; }
  </style>
</head>
<body>
  <h1>R4BGD11_000 Visual Inspection Report</h1>
  <div class="meta">Generated $([System.Net.WebUtility]::HtmlEncode($generatedAt)) from local readiness state.</div>
  <div class="decision"><span class="pill $decisionClass">$([System.Net.WebUtility]::HtmlEncode($decision))</span></div>

  <div class="grid">
    <div class="box">
      <h2>Status</h2>
      <p>
        $(StatusPill ([bool]$readiness.BgdGatePassed) "BGD gate passed" "BGD gate failed")
        $(StatusPill ([bool]$readiness.RequiredArtifactsPresent) "Workbench artifacts present" "Missing Workbench artifacts")
        $(StatusPill ([bool]$readiness.ReadyForVisualInspection) "Ready for visual inspection" "Not ready for visual inspection")
        $(StatusPill ([bool]$readiness.VisualConfirmed) "Visual confirmed" "Visual pending")
        $(StatusPill ([bool]$readiness.ReadyForCfxKeDiagnostic) "CFX diagnostic allowed" "CFX blocked")
      </p>
      <table>
        <tr><th>Project key</th><td>$(H $readiness.ProjectKey)</td></tr>
        <tr><th>Candidate</th><td>$(H $confirmation.candidate)</td></tr>
        <tr><th>Element count</th><td>$(H $readiness.ElementCount)</td></tr>
        <tr><th>Recommended cores</th><td>$(H $readiness.RecommendedCores)</td></tr>
        <tr><th>Reason</th><td>$(H $readiness.Reason)</td></tr>
      </table>
    </div>

    <div class="box">
      <h2>BGD Gate</h2>
      <table>
        <tr><th>TE axial span</th><td>$(H $gate.te_axial_span_mm) mm, gate <= $(H $gate.max_te_span_gate_mm) mm</td></tr>
        <tr><th>Max flowpath radius</th><td>$(H $gate.max_flowpath_radius_mm) mm, gate <= $(H $gate.max_flowpath_radius_gate_mm) mm</td></tr>
        <tr><th>Hub points</th><td>$(H $gate.hub_points)</td></tr>
        <tr><th>Shroud points</th><td>$(H $gate.shroud_points)</td></tr>
        <tr><th>Curve sets</th><td>$(H $gate.curve_sets)</td></tr>
      </table>
    </div>
  </div>

  <h2>Visual Aids</h2>
  <div class="grid">
    <div>
      <p><strong>BGD meridional audit</strong></p>
      <img src="R4BGD11_000_Blade_meridional_audit.png" alt="R4BGD11_000 BGD meridional audit">
    </div>
    <div>
      <p><strong>BGD-derived wheel preview, not CAD proof</strong></p>
      <img src="R4BGD11_000_wheel_preview.png" alt="R4BGD11_000 wheel preview">
    </div>
  </div>

  <h2>Pass Criteria</h2>
  <pre>1. The wheel is visibly 7 main + 7 splitter, not 16 full blades.
2. The shroud/exducer exit is compact and physically smooth.
3. There is no shroud hook, cusp, reversed tail, or sudden nonphysical wall step.
4. Hub and shroud are continuous from inlet through exducer/outlet.
5. Splitters are staggered normally and do not collapse into main blades, casing, hub, or each other.
6. LE throat, TE, tip, and exducer regions look meshable.
7. No obvious surface self-intersection, negative passage, blocked throat, or twisted outlet face is visible.</pre>

  <h2>Record Result</h2>
  <p>Pass:</p>
  <pre><code>.\tools\set-r4bgd11-visual-confirmation.ps1 -Status pass -Inspector "&lt;name&gt;" -Notes "&lt;short visual finding&gt;"</code></pre>
  <p>Fail:</p>
  <pre><code>.\tools\set-r4bgd11-visual-confirmation.ps1 -Status fail -Inspector "&lt;name&gt;" -Notes "&lt;short blocker&gt;"</code></pre>
  <p>Then rerun:</p>
  <pre><code>.\tools\test-r4bgd11-pre-cfx-readiness.ps1 -ElementCount 324000</code></pre>

  <h2>Unattended Capture Status</h2>
  <pre>$(H $dmStatus)</pre>
</body>
</html>
"@

$html | Set-Content -LiteralPath $OutputPath -Encoding UTF8
[pscustomobject]@{
  OutputPath = $OutputPath
  Bytes = (Get-Item -LiteralPath $OutputPath).Length
  ReadyForCfxKeDiagnostic = [bool]$readiness.ReadyForCfxKeDiagnostic
  RecommendedCores = $readiness.RecommendedCores
}
