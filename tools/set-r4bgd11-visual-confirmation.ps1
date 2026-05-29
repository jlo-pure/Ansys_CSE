param(
  [ValidateSet("pending","pass","fail")]
  [string]$Status = "pending",
  [string]$Inspector = $env:USERNAME,
  [string]$Notes = "",
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_REV4_r4bgd11_visual_confirmation.json"),
  [string]$ChecklistPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_REV4_R4BGD11_VISUAL_INSPECTION_CHECKLIST.md")
)

$ErrorActionPreference = "Stop"

$record = [ordered]@{
  projectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN"
  candidate = "R4BGD11_000_D54_RV032_B28_PR314"
  status = $Status
  confirmed = ($Status -eq "pass")
  rejected = ($Status -eq "fail")
  inspector = $Inspector
  notes = $Notes
  checklistPath = $ChecklistPath
  projectPath = "C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj"
  visualItems = @(
    "7 main + 7 splitter layout is visible and credible",
    "shroud/exducer has no hook, cusp, reversed tail, or nonphysical tall wall",
    "hub and shroud are continuous through inlet, blade passage, exducer, and outlet",
    "splitters are staggered and do not collapse into main blades or casing",
    "LE throat, TE, tip, and exducer regions are meshable before CFX"
  )
  recordedAtLocal = (Get-Date).ToString("s")
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutputPath) | Out-Null
$record | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $OutputPath -Encoding ASCII
Get-Item -LiteralPath $OutputPath | Select-Object FullName,Length,LastWriteTime
