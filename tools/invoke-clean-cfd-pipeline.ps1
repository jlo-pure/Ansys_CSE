param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string[]]$ProjectKey = @(),
  [string[]]$CaseKey = @("TW_BASELINE", "CW_BASELINE"),
  [switch]$Inventory,
  [switch]$Harvest,
  [switch]$RunCfdPost,
  [switch]$AllCfdPostCases,
  [int]$TailRows = 0
)

$ErrorActionPreference = "Stop"

if (-not $Inventory -and -not $Harvest -and -not $RunCfdPost) {
  $Inventory = $true
  $Harvest = $true
}

if ($Inventory) {
  & (Join-Path $PSScriptRoot "get-cfd-project-inventory.ps1") -ConfigPath $ConfigPath -ProjectKey $ProjectKey
}

if ($Harvest) {
  & (Join-Path $PSScriptRoot "export-designpoint-log.ps1") -ConfigPath $ConfigPath -ProjectKey $ProjectKey -TailRows $TailRows
}

if ($RunCfdPost) {
  if ($AllCfdPostCases) {
    & (Join-Path $PSScriptRoot "run-cfdpost-case.ps1") -ConfigPath $ConfigPath -All
  }
  else {
    & (Join-Path $PSScriptRoot "run-cfdpost-case.ps1") -ConfigPath $ConfigPath -CaseKey $CaseKey
  }
}
