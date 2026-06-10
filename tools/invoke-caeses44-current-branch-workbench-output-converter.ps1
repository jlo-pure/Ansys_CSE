param(
  [string]$MrfSummary = "",
  [string]$DesignPointId = "DP_PENDING_CONVERGED_MRF",
  [string]$OutputDir = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_PREVIEW_20260531"),
  [string]$PythonExe = "C:\Users\ohara\AppData\Local\Programs\Python\Python313\python.exe",
  [switch]$AllowRejected,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$converter = Join-Path $PSScriptRoot "convert-caeses44-current-branch-mrf-to-workbench-outputs.py"
if (-not (Test-Path -LiteralPath $converter)) {
  throw "Workbench output converter not found: $converter"
}
if (-not (Test-Path -LiteralPath $PythonExe)) {
  throw "Python executable not found: $PythonExe"
}
if (-not [string]::IsNullOrWhiteSpace($MrfSummary) -and -not (Test-Path -LiteralPath $MrfSummary)) {
  throw "MRF summary not found: $MrfSummary"
}

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

$args = @(
  $converter,
  "--design-point-id", $DesignPointId,
  "--out-dir", $OutputDir
)
if (-not [string]::IsNullOrWhiteSpace($MrfSummary)) {
  $args += @("--mrf-summary", $MrfSummary)
}

$env:PYTHONDONTWRITEBYTECODE = "1"
& $PythonExe @args
if ($LASTEXITCODE -ne 0) {
  throw "Workbench output converter failed with exit code $LASTEXITCODE."
}

$jsonPath = Join-Path $OutputDir "workbench_outputs.json"
$csvPath = Join-Path $OutputDir "workbench_outputs.csv"
if (-not (Test-Path -LiteralPath $jsonPath)) {
  throw "Expected converter JSON output was not written: $jsonPath"
}
if (-not (Test-Path -LiteralPath $csvPath)) {
  throw "Expected converter CSV output was not written: $csvPath"
}

$result = Get-Content -Raw -LiteralPath $jsonPath | ConvertFrom-Json
$rowStatus = [string]$result.row.rowStatus
if ($rowStatus -ne "accepted" -and -not $AllowRejected) {
  $reason = [string]$result.row.rowRejectReason
  throw "Workbench output row rejected: $reason"
}

$summary = [ordered]@{
  Status = [string]$result.status
  RowStatus = $rowStatus
  RowRejectReason = [string]$result.row.rowRejectReason
  JsonPath = $jsonPath
  CsvPath = $csvPath
  PropLoadHistory = (Join-Path $OutputDir "prop_load_history.csv")
  GearcaseLoadHistory = (Join-Path $OutputDir "gearcase_load_history.csv")
  QualityHistory = (Join-Path $OutputDir "quality_history.csv")
  ReadyForWorkbenchImport = ($rowStatus -eq "accepted")
  ReadyForDoeRso = ($rowStatus -eq "accepted")
}

if ($PassThru) {
  [pscustomobject]$summary
} else {
  Write-Host ("Workbench output row status: {0}" -f $summary.RowStatus)
  if ($summary.RowRejectReason) {
    Write-Host ("Reject reason: {0}" -f $summary.RowRejectReason)
  }
  Write-Host ("CSV: {0}" -f $summary.CsvPath)
}
