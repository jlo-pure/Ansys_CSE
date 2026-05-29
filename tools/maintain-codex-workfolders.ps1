param(
  [switch]$Apply,
  [switch]$SkipRemote,
  [string]$AcceptedVisualCaptureName = "r4bgd11_visual_capture_20260521_201519",
  [int]$KeepLatestVisualCaptures = 0,
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_WORKFOLDER_MAINTENANCE_latest.json"),
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$actions = New-Object System.Collections.Generic.List[object]
$kept = New-Object System.Collections.Generic.List[object]
$warnings = New-Object System.Collections.Generic.List[object]

function Get-TreeSizeBytes {
  param([Parameter(Mandatory=$true)][string]$Path)
  if (-not (Test-Path -LiteralPath $Path)) { return 0L }
  $sum = (Get-ChildItem -LiteralPath $Path -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
  if ($null -eq $sum) { return 0L }
  return [int64]$sum
}

function Assert-UnderRoot {
  param(
    [Parameter(Mandatory=$true)][string]$Path,
    [Parameter(Mandatory=$true)][string]$Root
  )
  $fullPath = [IO.Path]::GetFullPath($Path)
  $fullRoot = [IO.Path]::GetFullPath($Root).TrimEnd("\")
  if (-not ($fullPath.StartsWith($fullRoot + "\", [StringComparison]::OrdinalIgnoreCase))) {
    throw "Refusing cleanup outside allowed root. Path=$fullPath Root=$fullRoot"
  }
}

function Add-CleanupAction {
  param(
    [Parameter(Mandatory=$true)][string]$Scope,
    [Parameter(Mandatory=$true)][string]$Path,
    [Parameter(Mandatory=$true)][string]$Root,
    [Parameter(Mandatory=$true)][string]$Reason
  )
  Assert-UnderRoot -Path $Path -Root $Root
  $bytes = Get-TreeSizeBytes -Path $Path
  $actions.Add([ordered]@{
    scope = $Scope
    path = $Path
    root = $Root
    reason = $Reason
    bytes = $bytes
    applied = $false
  }) | Out-Null
}

function Add-KeepRecord {
  param([string]$Path, [string]$Reason)
  $kept.Add([ordered]@{ path = $Path; reason = $Reason }) | Out-Null
}

$captureRoot = Join-Path $repoRoot "scratch\remote_visual_captures"
if (Test-Path -LiteralPath $captureRoot) {
  $captures = @(Get-ChildItem -LiteralPath $captureRoot -Directory | Sort-Object LastWriteTime -Descending)
  $latest = @($captures | Select-Object -First $KeepLatestVisualCaptures | ForEach-Object { $_.Name })
  foreach ($capture in $captures) {
    if ($capture.Name -eq "cfd_screen_watch") {
      Add-KeepRecord -Path $capture.FullName -Reason "bounded CFD screen-watch capture root; pruned by watch-cfd-screen.ps1"
    }
    elseif ($capture.Name -eq $AcceptedVisualCaptureName) {
      Add-KeepRecord -Path $capture.FullName -Reason "accepted R4BGD11 visual proof"
    }
    elseif ($latest -contains $capture.Name) {
      Add-KeepRecord -Path $capture.FullName -Reason "latest capture retained by policy"
    }
    else {
      Add-CleanupAction -Scope "local" -Path $capture.FullName -Root $captureRoot -Reason "superseded visual capture"
    }
  }
}

$workbenchRoot = Join-Path $repoRoot "workbench_runs"
if (Test-Path -LiteralPath $workbenchRoot) {
  foreach ($dir in @(Get-ChildItem -LiteralPath $workbenchRoot -Directory | Where-Object { $_.Name -match "dryrun" })) {
    Add-CleanupAction -Scope "local" -Path $dir.FullName -Root $workbenchRoot -Reason "superseded Workbench dry-run folder"
  }
}

foreach ($rootName in @("scratch", "workbench_runs", "cfx_build_runs", "cfx_solve_runs", "turbogrid_mesh_runs", "dp145_ke_pipeline_runs")) {
  $root = Join-Path $repoRoot $rootName
  if (-not (Test-Path -LiteralPath $root)) { continue }
  foreach ($dir in @(Get-ChildItem -LiteralPath $root -Recurse -Force -Directory -ErrorAction SilentlyContinue | Sort-Object FullName -Descending)) {
    $children = @(Get-ChildItem -LiteralPath $dir.FullName -Force -ErrorAction SilentlyContinue)
    if ($children.Count -eq 0) {
      Add-CleanupAction -Scope "local" -Path $dir.FullName -Root $root -Reason "empty generated folder"
    }
  }
}

$toolsRoot = Join-Path $repoRoot "tools"
if (Test-Path -LiteralPath $toolsRoot) {
  foreach ($dir in @(Get-ChildItem -LiteralPath $toolsRoot -Recurse -Force -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending)) {
    Add-CleanupAction -Scope "local" -Path $dir.FullName -Root $toolsRoot -Reason "Python bytecode cache folder"
  }
}

if ($Apply) {
  foreach ($action in $actions) {
    if ($action.scope -ne "local") { continue }
    if (Test-Path -LiteralPath $action.path) {
      Remove-Item -LiteralPath $action.path -Recurse -Force
      $action.applied = $true
    }
  }
}

$remote = $null
if (-not $SkipRemote) {
  $remoteScript = @"
`$apply = `$$([bool]$Apply)
`$accepted = '$AcceptedVisualCaptureName'
`$runRoot = 'C:\Users\ohara\codex_cse_runs'
`$actions = New-Object System.Collections.Generic.List[object]
function Get-TreeSizeBytes {
  param([string]`$Path)
  if (-not (Test-Path -LiteralPath `$Path)) { return 0L }
  `$sum = (Get-ChildItem -LiteralPath `$Path -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
  if (`$null -eq `$sum) { return 0L }
  return [int64]`$sum
}
function Assert-UnderRoot {
  param([string]`$Path, [string]`$Root)
  `$fullPath = [IO.Path]::GetFullPath(`$Path)
  `$fullRoot = [IO.Path]::GetFullPath(`$Root).TrimEnd('\')
  if (-not (`$fullPath.StartsWith(`$fullRoot + '\', [StringComparison]::OrdinalIgnoreCase))) {
    throw "Refusing cleanup outside allowed remote root. Path=`$fullPath Root=`$fullRoot"
  }
}
function Add-Action {
  param([string]`$Path, [string]`$Root, [string]`$Reason)
  Assert-UnderRoot -Path `$Path -Root `$Root
  `$bytes = Get-TreeSizeBytes -Path `$Path
  `$actions.Add([ordered]@{ scope='remote'; path=`$Path; root=`$Root; reason=`$Reason; bytes=`$bytes; applied=`$false }) | Out-Null
}
if (Test-Path -LiteralPath `$runRoot) {
  `$captureRoot = Join-Path `$runRoot 'r4bgd11_000_visual_inspection_package\r4bgd11_visual_captures'
  if (Test-Path -LiteralPath `$captureRoot) {
    foreach (`$dir in @(Get-ChildItem -LiteralPath `$captureRoot -Directory)) {
      if (`$dir.Name -ne `$accepted) {
        Add-Action -Path `$dir.FullName -Root `$captureRoot -Reason 'superseded remote visual capture'
      }
    }
  }
  `$interactiveUiRoot = Join-Path `$runRoot 'interactive_ui'
  if (Test-Path -LiteralPath `$interactiveUiRoot) {
    foreach (`$dir in @(Get-ChildItem -LiteralPath `$interactiveUiRoot -Directory | Where-Object { `$_.Name -ne 'cfd_screen_watch' })) {
      Add-Action -Path `$dir.FullName -Root `$interactiveUiRoot -Reason 'superseded interactive helper scratch folder'
    }
  }
  foreach (`$name in @('r4bgd11_interactive_capture','r4bgd11_interactive_dialog','r4bgd11_interactive_open','screen_probe')) {
    `$path = Join-Path `$runRoot `$name
    if (Test-Path -LiteralPath `$path) {
      Add-Action -Path `$path -Root `$runRoot -Reason 'superseded interactive helper scratch folder'
    }
  }
  foreach (`$dir in @(Get-ChildItem -LiteralPath `$runRoot -Directory | Where-Object { `$_.Name -match 'dryrun' })) {
    Add-Action -Path `$dir.FullName -Root `$runRoot -Reason 'superseded remote dry-run folder'
  }
}
if (`$apply) {
  foreach (`$action in `$actions) {
    if (Test-Path -LiteralPath `$action.path) {
      Remove-Item -LiteralPath `$action.path -Recurse -Force
      `$action.applied = `$true
    }
  }
}
@(`$actions.ToArray()) | ConvertTo-Json -Depth 8
"@
  try {
    $remoteJson = Invoke-CfdRemotePowerShell -SshHost "cfd" -Script $remoteScript
    if ($remoteJson) {
      $remote = @($remoteJson | ConvertFrom-Json)
      foreach ($item in $remote) {
        $actions.Add([ordered]@{
          scope = "remote"
          path = [string]$item.path
          root = [string]$item.root
          reason = [string]$item.reason
          bytes = [int64]$item.bytes
          applied = [bool]$item.applied
        }) | Out-Null
      }
    }
  }
  catch {
    $warnings.Add([ordered]@{ scope = "remote"; warning = $_.Exception.Message }) | Out-Null
  }
}

$totalBytes = 0L
foreach ($action in $actions) { $totalBytes += [int64]$action.bytes }
$appliedCount = @($actions | Where-Object { [bool]$_.applied }).Count

$result = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  repoRoot = $repoRoot
  mode = if ($Apply) { "apply" } else { "dry-run" }
  acceptedVisualCapture = $AcceptedVisualCaptureName
  actionCount = $actions.Count
  appliedCount = $appliedCount
  candidateBytes = $totalBytes
  candidateMB = [math]::Round($totalBytes / 1MB, 2)
  warningCount = $warnings.Count
  actions = @($actions.ToArray())
  kept = @($kept.ToArray())
  warnings = @($warnings.ToArray())
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutputPath) | Out-Null
$result | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $OutputPath -Encoding ASCII

if ($PassThru) { return [pscustomobject]$result }

[pscustomobject]$result | Format-List generatedAtLocal,mode,acceptedVisualCapture,actionCount,appliedCount,candidateMB,warningCount
