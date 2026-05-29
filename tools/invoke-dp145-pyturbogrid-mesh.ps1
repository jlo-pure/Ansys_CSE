param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_3_DP145_FULL_PROCESS",
  [string]$RunId = ("dp145_pytg_mesh_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "turbogrid_mesh_runs"),
  [int]$TargetYPlus = 75,
  [int]$HubYPlus = 0,
  [int]$ShroudYPlus = 0,
  [int]$BladeYPlus = 0,
  [int]$TipYPlus = 0,
  [double]$HubVertexDistanceCm = 0,
  [double]$ShroudVertexDistanceCm = 0,
  [double]$BladeVertexDistanceCm = 0,
  [double]$TipVertexDistanceCm = 0,
  [double]$BladeTipFirstElementFactor = 0,
  [string]$BgDirOverride = "",
  [string]$VenvPyOverride = "",
  [string]$MeshName = "pytg_yplus_mesh.gtm",
  [double]$GlobalSizeFactor = 1.15,
  [int]$BoundaryLayerElements = 5,
  [double]$BoundaryLayerExpansionRate = 1.2,
  [int]$EdgeBlElementCount = 21,
  [string]$EdgeBlMethod = "",
  [double]$EdgeFirstElementYPlus = 0,
  [double]$EdgeFirstElementOffset = 0,
  [string]$VertexOffsetSpecificationMode = "",
  [double]$ReynoldsNumber = 0,
  [double]$TeCutoffEdgeSplitFactor = 0,
  [double]$LeCutoffEdgeSplitFactor = 0,
  [double]$ShroudTipEndRatio = 0,
  [int]$ShroudTipElements = 0,
  [int]$LeShroudTipElements = 0,
  [int]$TeShroudTipElements = 0,
  [double]$BladeEndRatio = 0,
  [double]$OgridExpansionRate = 0,
  [switch]$FailOnUnstuckSettings,
  [int]$TimeoutSec = 900
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$bgDir = if ($BgDirOverride) { $BgDirOverride } else { Join-Path ([string]$project.filesPath) "dp0\BG\TS" }
$remoteRunDir = Join-Path (Join-Path $branchRoot "pyturbogrid_auto_mesh") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null" | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath (Join-Path $repoRoot "tools\run-pyturbogrid-yplus-mesh.py") -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  branchRoot = $branchRoot
  bgDir = $bgDir
  remoteRunDir = $remoteRunDir
  targetYPlus = $TargetYPlus
  hubYPlus = $HubYPlus
  shroudYPlus = $ShroudYPlus
  bladeYPlus = $BladeYPlus
  tipYPlus = $TipYPlus
  hubVertexDistanceCm = $HubVertexDistanceCm
  shroudVertexDistanceCm = $ShroudVertexDistanceCm
  bladeVertexDistanceCm = $BladeVertexDistanceCm
  tipVertexDistanceCm = $TipVertexDistanceCm
  bladeTipFirstElementFactor = $BladeTipFirstElementFactor
  globalSizeFactor = $GlobalSizeFactor
  boundaryLayerElements = $BoundaryLayerElements
  boundaryLayerExpansionRate = $BoundaryLayerExpansionRate
  edgeBlElementCount = $EdgeBlElementCount
  edgeBlMethod = $EdgeBlMethod
  edgeFirstElementYPlus = $EdgeFirstElementYPlus
  edgeFirstElementOffset = $EdgeFirstElementOffset
  vertexOffsetSpecificationMode = $VertexOffsetSpecificationMode
  reynoldsNumber = $ReynoldsNumber
  teCutoffEdgeSplitFactor = $TeCutoffEdgeSplitFactor
  leCutoffEdgeSplitFactor = $LeCutoffEdgeSplitFactor
  shroudTipEndRatio = $ShroudTipEndRatio
  shroudTipElements = $ShroudTipElements
  leShroudTipElements = $LeShroudTipElements
  teShroudTipElements = $TeShroudTipElements
  bladeEndRatio = $BladeEndRatio
  ogridExpansionRate = $OgridExpansionRate
  failOnUnstuckSettings = [bool]$FailOnUnstuckSettings
  timeoutSec = $TimeoutSec
  pyScript = (Join-Path $remoteRunDir "run-pyturbogrid-yplus-mesh.py")
  venvPy = if ($VenvPyOverride) { $VenvPyOverride } else { Join-Path $branchRoot ".venv_pyturbogrid_cp310\Scripts\python.exe" }
  cfxtg = "C:\Program Files\ANSYS Inc\v252\TurboGrid\bin\cfxtg.exe"
  meshName = $MeshName
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
`$stdout = Join-Path `$p.remoteRunDir 'pyturbogrid.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'pyturbogrid.stderr.txt'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--bg-dir', `$p.bgDir,
  '--cfxtg', `$p.cfxtg,
  '--target-yplus', [string]`$p.targetYPlus,
  '--global-size-factor', [string]`$p.globalSizeFactor,
  '--boundary-layer-elements', [string]`$p.boundaryLayerElements,
  '--boundary-layer-expansion-rate', [string]`$p.boundaryLayerExpansionRate,
  '--edge-bl-element-count', [string]`$p.edgeBlElementCount,
  '--mesh-name', `$p.meshName
)
if ([int]`$p.hubYPlus -gt 0) { `$args += @('--hub-yplus', [string]`$p.hubYPlus) }
if ([int]`$p.shroudYPlus -gt 0) { `$args += @('--shroud-yplus', [string]`$p.shroudYPlus) }
if ([int]`$p.bladeYPlus -gt 0) { `$args += @('--blade-yplus', [string]`$p.bladeYPlus) }
if ([int]`$p.tipYPlus -gt 0) { `$args += @('--tip-yplus', [string]`$p.tipYPlus) }
if ([double]`$p.hubVertexDistanceCm -gt 0) { `$args += @('--hub-vertex-distance-cm', [string]`$p.hubVertexDistanceCm) }
if ([double]`$p.shroudVertexDistanceCm -gt 0) { `$args += @('--shroud-vertex-distance-cm', [string]`$p.shroudVertexDistanceCm) }
if ([double]`$p.bladeVertexDistanceCm -gt 0) { `$args += @('--blade-vertex-distance-cm', [string]`$p.bladeVertexDistanceCm) }
if ([double]`$p.tipVertexDistanceCm -gt 0) { `$args += @('--tip-vertex-distance-cm', [string]`$p.tipVertexDistanceCm) }
if ([double]`$p.bladeTipFirstElementFactor -gt 0) { `$args += @('--blade-tip-first-element-factor', [string]`$p.bladeTipFirstElementFactor) }
if (-not [string]::IsNullOrWhiteSpace([string]`$p.vertexOffsetSpecificationMode)) { `$args += @('--vertex-offset-specification-mode', [string]`$p.vertexOffsetSpecificationMode) }
if ([double]`$p.reynoldsNumber -gt 0) { `$args += @('--reynolds-number', [string]`$p.reynoldsNumber) }
if (-not [string]::IsNullOrWhiteSpace([string]`$p.edgeBlMethod)) { `$args += @('--edge-bl-method', [string]`$p.edgeBlMethod) }
if ([double]`$p.edgeFirstElementYPlus -gt 0) { `$args += @('--edge-first-element-yplus', [string]`$p.edgeFirstElementYPlus) }
if ([double]`$p.edgeFirstElementOffset -gt 0) { `$args += @('--edge-first-element-offset', [string]`$p.edgeFirstElementOffset) }
if ([double]`$p.teCutoffEdgeSplitFactor -gt 0) { `$args += @('--te-cutoff-edge-split-factor', [string]`$p.teCutoffEdgeSplitFactor) }
if ([double]`$p.leCutoffEdgeSplitFactor -gt 0) { `$args += @('--le-cutoff-edge-split-factor', [string]`$p.leCutoffEdgeSplitFactor) }
if ([double]`$p.shroudTipEndRatio -gt 0) { `$args += @('--shroud-tip-end-ratio', [string]`$p.shroudTipEndRatio) }
if ([int]`$p.shroudTipElements -gt 0) { `$args += @('--shroud-tip-elements', [string]`$p.shroudTipElements) }
if ([int]`$p.leShroudTipElements -gt 0) { `$args += @('--le-shroud-tip-elements', [string]`$p.leShroudTipElements) }
if ([int]`$p.teShroudTipElements -gt 0) { `$args += @('--te-shroud-tip-elements', [string]`$p.teShroudTipElements) }
if ([double]`$p.bladeEndRatio -gt 0) { `$args += @('--blade-end-ratio', [string]`$p.bladeEndRatio) }
if ([double]`$p.ogridExpansionRate -gt 0) { `$args += @('--ogrid-expansion-rate', [string]`$p.ogridExpansionRate) }
if ([bool]`$p.failOnUnstuckSettings) { `$args += @('--fail-on-unstuck-settings') }
function ConvertTo-QuotedArgument([object]`$Value) {
  `$text = [string]`$Value
  return '"' + (`$text -replace '"', '\"') + '"'
}
`$argumentLine = (`$args | ForEach-Object { ConvertTo-QuotedArgument `$_ }) -join ' '
`$start = Get-Date
`$proc = Start-Process -FilePath `$p.venvPy -ArgumentList `$argumentLine -WorkingDirectory `$p.remoteRunDir -NoNewWindow -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
`$timedOut = `$false
if (-not `$proc.WaitForExit([Math]::Max(1, [int]`$p.timeoutSec) * 1000)) {
  `$timedOut = `$true
  try { Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue } catch {}
  `$proc.WaitForExit(10000) | Out-Null
}
`$proc.Refresh()
`$meshPath = Join-Path `$p.remoteRunDir `$p.meshName
`$summaryPath = Join-Path `$p.remoteRunDir 'pyturbogrid_yplus_summary.json'
`$exitCode = if (`$timedOut) {
  9999
} elseif (`$null -ne `$proc.ExitCode) {
  `$proc.ExitCode
} elseif ((Test-Path -LiteralPath `$summaryPath) -and (Test-Path -LiteralPath `$meshPath)) {
  0
} else {
  9998
}
[pscustomobject]@{
  RunDir = `$p.remoteRunDir
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  MeshPath = `$meshPath
  MeshExists = Test-Path -LiteralPath `$meshPath
  TargetYPlus = `$p.targetYPlus
  HubYPlus = `$p.hubYPlus
  ShroudYPlus = `$p.shroudYPlus
  BladeYPlus = `$p.bladeYPlus
  TipYPlus = `$p.tipYPlus
  HubVertexDistanceCm = `$p.hubVertexDistanceCm
  ShroudVertexDistanceCm = `$p.shroudVertexDistanceCm
  BladeVertexDistanceCm = `$p.bladeVertexDistanceCm
  TipVertexDistanceCm = `$p.tipVertexDistanceCm
  BladeTipFirstElementFactor = `$p.bladeTipFirstElementFactor
  GlobalSizeFactor = `$p.globalSizeFactor
  BoundaryLayerElements = `$p.boundaryLayerElements
  BoundaryLayerExpansionRate = `$p.boundaryLayerExpansionRate
  EdgeBlElementCount = `$p.edgeBlElementCount
  EdgeBlMethod = `$p.edgeBlMethod
  EdgeFirstElementYPlus = `$p.edgeFirstElementYPlus
  EdgeFirstElementOffset = `$p.edgeFirstElementOffset
  VertexOffsetSpecificationMode = `$p.vertexOffsetSpecificationMode
  ReynoldsNumber = `$p.reynoldsNumber
  TeCutoffEdgeSplitFactor = `$p.teCutoffEdgeSplitFactor
  LeCutoffEdgeSplitFactor = `$p.leCutoffEdgeSplitFactor
  ShroudTipEndRatio = `$p.shroudTipEndRatio
  ShroudTipElements = `$p.shroudTipElements
  LeShroudTipElements = `$p.leShroudTipElements
  TeShroudTipElements = `$p.teShroudTipElements
  BladeEndRatio = `$p.bladeEndRatio
  OgridExpansionRate = `$p.ogridExpansionRate
  FailOnUnstuckSettings = `$p.failOnUnstuckSettings
  SummaryPath = `$summaryPath
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'pyturbogrid-run-summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null

foreach ($name in @(
  "pyturbogrid-run-summary.json",
  "pyturbogrid_yplus_summary.json",
  "pytg_yplus_mesh_state.tst",
  "cfxtg_error.log",
  "PyClientConsole_codex_yplus.txt",
  "PyClientOutgoing_codex_yplus.txt",
  "TurboGridLog_codex_yplus.txt",
  "pyturbogrid.stdout.txt",
  "pyturbogrid.stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

Get-Content -Raw -LiteralPath (Join-Path $localRunDir "pyturbogrid-run-summary.json") | ConvertFrom-Json
