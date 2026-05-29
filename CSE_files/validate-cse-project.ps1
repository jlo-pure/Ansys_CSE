param(
  [switch]$SkipVistaTf,
  [switch]$WorkspaceHealth,
  [switch]$BaselineRun,
  [string[]]$CaseKey = @("TW_BASELINE", "CW_BASELINE")
)

$ErrorActionPreference = "Stop"

$cseRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $cseRoot

$helperCse = Join-Path $cseRoot "automotive_helpers.cse"
if (-not (Test-Path -LiteralPath $helperCse)) {
  throw "Missing required helper: $helperCse"
}

$env:AUTOMOTIVE_HELPERS_CSE = ((Resolve-Path -LiteralPath $helperCse).Path -replace "\\", "/")

function Invoke-CheckedBlock {
  param(
    [Parameter(Mandatory = $true)][string]$Label,
    [Parameter(Mandatory = $true)][scriptblock]$Block
  )

  Write-Host ""
  Write-Host "== $Label =="
  $global:LASTEXITCODE = 0
  & $Block
  if ($LASTEXITCODE -ne 0) {
    throw "$Label failed with exit code $LASTEXITCODE"
  }
}

$checkCse = Join-Path $repoRoot "tools\check-cse.ps1"
$cseFiles = @(
  (Join-Path $cseRoot "CW_8.cse"),
  (Join-Path $cseRoot "TW_7.cse"),
  $helperCse,
  (Join-Path $cseRoot "VistaTF_AutomotiveCW_OutputOverlay_1.cse")
)

if (-not (Test-Path -LiteralPath $checkCse)) {
  throw "Missing CSE checker: $checkCse"
}

Invoke-CheckedBlock -Label "CSE static syntax" -Block {
  & $checkCse -Files $cseFiles
}

if (-not $SkipVistaTf) {
  $vistaTest = Join-Path $repoRoot "tools\test-vista-tf-cse.ps1"
  if (-not (Test-Path -LiteralPath $vistaTest)) {
    throw "Missing Vista TF test script: $vistaTest"
  }
  Invoke-CheckedBlock -Label "Vista TF macro regression" -Block {
    & $vistaTest -FailOnError
  }
}

if ($WorkspaceHealth) {
  $healthTest = Join-Path $repoRoot "tools\test-ansys-cse-workspace-health.ps1"
  if (-not (Test-Path -LiteralPath $healthTest)) {
    throw "Missing workspace health script: $healthTest"
  }
  Invoke-CheckedBlock -Label "Workspace health" -Block {
    & $healthTest -FailOnError
  }
}

if ($BaselineRun) {
  $runId = "cse_project_validate_{0}" -f (Get-Date -Format "yyyyMMdd_HHmmss")
  $baselineRunner = Join-Path $repoRoot "tools\run-cfdpost-case.ps1"
  if (-not (Test-Path -LiteralPath $baselineRunner)) {
    throw "Missing CFX-Post baseline runner: $baselineRunner"
  }
  Invoke-CheckedBlock -Label "CFX-Post baseline cases" -Block {
    & $baselineRunner -CaseKey $CaseKey -RunId $runId
  }
  $summaryPath = Join-Path (Join-Path $repoRoot "remote_runs") (Join-Path $runId "summary.json")
  if (-not (Test-Path -LiteralPath $summaryPath)) {
    throw "Baseline runner did not produce summary: $summaryPath"
  }
  $summary = Get-Content -LiteralPath $summaryPath -Raw | ConvertFrom-Json
  $failedCases = @($summary | Where-Object { [int]$_.ExitCode -ne 0 })
  if ($failedCases.Count -gt 0) {
    $failedText = ($failedCases | ForEach-Object { "$($_.Case) exit $($_.ExitCode)" }) -join ", "
    throw "CFX-Post baseline case failure(s): $failedText"
  }
}

Write-Host ""
Write-Host "CSE project validation passed."
Write-Host "AUTOMOTIVE_HELPERS_CSE=$env:AUTOMOTIVE_HELPERS_CSE"
