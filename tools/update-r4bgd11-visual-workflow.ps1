param(
  [ValidateSet("pending","pass","fail")]
  [string]$Status = "pending",
  [string]$Inspector = $env:USERNAME,
  [string]$Notes = "",
  [int]$ElementCount = 324000,
  [switch]$NoSync,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

if ($Status -in @("pass", "fail") -and [string]::IsNullOrWhiteSpace($Notes)) {
  throw "Notes are required when Status is '$Status'. Include a short visual finding or blocker."
}
if ($ElementCount -lt 1) {
  throw "ElementCount must be >= 1."
}

$setScript = Join-Path $PSScriptRoot "set-r4bgd11-visual-confirmation.ps1"
$readinessScript = Join-Path $PSScriptRoot "test-r4bgd11-pre-cfx-readiness.ps1"
$reportScript = Join-Path $PSScriptRoot "build-r4bgd11-inspection-report.ps1"
$syncScript = Join-Path $PSScriptRoot "sync-r4bgd11-visual-package.ps1"

foreach ($script in @($setScript, $readinessScript, $reportScript)) {
  if (-not (Test-Path -LiteralPath $script)) { throw "Required script not found: $script" }
}
if (-not $NoSync -and -not (Test-Path -LiteralPath $syncScript)) { throw "Sync script not found: $syncScript" }

$recordFile = & $setScript -Status $Status -Inspector $Inspector -Notes $Notes
$readiness = & $readinessScript -ElementCount $ElementCount -PassThru
$report = & $reportScript
$sync = $null
if (-not $NoSync) {
  $sync = & $syncScript -PassThru
}

$result = [pscustomobject]@{
  Status = $Status
  Inspector = $Inspector
  Notes = $Notes
  ElementCount = $ElementCount
  RecommendedCores = $readiness.RecommendedCores
  ReadyForVisualInspection = [bool]$readiness.ReadyForVisualInspection
  VisualConfirmed = [bool]$readiness.VisualConfirmed
  ReadyForCfxKeDiagnostic = [bool]$readiness.ReadyForCfxKeDiagnostic
  Reason = $readiness.Reason
  VisualConfirmationFile = $recordFile.FullName
  ReadinessFile = $readiness.VisualConfirmationPath -replace "r4bgd11_visual_confirmation\.json$", "r4bgd11_pre_cfx_readiness_latest.json"
  ReportFile = $report.OutputPath
  RemotePackageDirectory = if ($sync) { $sync.RemoteDirectory } else { $null }
  RemotePackageFileCount = if ($sync) { $sync.FileCount } else { $null }
}

if ($PassThru) { return $result }
$result | Format-List

if (-not [bool]$readiness.ReadyForCfxKeDiagnostic) {
  Write-Host "CFX remains blocked." -ForegroundColor Yellow
}
else {
  Write-Host "Visual gate passed. CFX is allowed only as a guarded k-epsilon diagnostic, not production validation." -ForegroundColor Green
}
