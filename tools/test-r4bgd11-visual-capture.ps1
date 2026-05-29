param(
  [string]$CaptureRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "scratch\remote_visual_captures"),
  [string]$MetadataPath,
  [switch]$FailOnRejected,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($MetadataPath)) {
  if (-not (Test-Path -LiteralPath $CaptureRoot)) {
    throw "Capture root not found: $CaptureRoot"
  }
  $latest = Get-ChildItem -LiteralPath $CaptureRoot -Directory |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
  if (-not $latest) {
    throw "No capture directories found under: $CaptureRoot"
  }
  $MetadataPath = Join-Path $latest.FullName "capture_metadata.json"
}

if (-not (Test-Path -LiteralPath $MetadataPath)) {
  throw "Capture metadata not found: $MetadataPath"
}

$metadata = Get-Content -Raw -LiteralPath $MetadataPath | ConvertFrom-Json
$captures = @($metadata.captures)
$targetCaptures = @($captures | Where-Object { $_.type -eq "window" -and [bool]$_.targetMatched })
$targetVisible = [bool]$metadata.targetVisible
$accepted = $targetVisible -and $targetCaptures.Count -gt 0

$reason = if ($accepted) {
  "R4BGD11 target window is visible and at least one target window capture exists."
}
elseif (-not $targetVisible) {
  "R4BGD11 target window is not visible in this capture."
}
else {
  "Capture metadata reports target visibility, but no target window PNG was captured."
}

$result = [pscustomobject][ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  metadataPath = (Resolve-Path -LiteralPath $MetadataPath).Path
  outputDir = [string]$metadata.outputDir
  acceptedAsVisualProof = [bool]$accepted
  targetVisible = [bool]$targetVisible
  captureStatus = [string]$metadata.captureStatus
  matchedTargetWindowCount = [int]$metadata.matchedTargetWindowCount
  matchedContextWindowCount = [int]$metadata.matchedContextWindowCount
  captureCount = $captures.Count
  targetCaptureCount = $targetCaptures.Count
  reason = $reason
  targetCaptures = $targetCaptures
}

if ($PassThru) { return $result }

$result | Format-List generatedAtLocal,metadataPath,acceptedAsVisualProof,targetVisible,captureStatus,matchedTargetWindowCount,matchedContextWindowCount,captureCount,targetCaptureCount,reason

if ($FailOnRejected -and -not $accepted) {
  exit 1
}
