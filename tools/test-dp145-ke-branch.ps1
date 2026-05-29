param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [switch]$SyncSupportFiles,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq "CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$meshDir = Join-Path ([string]$project.filesPath) "dp0\TFF\TS"
$cfxDir = Join-Path ([string]$project.filesPath) "dp0\TFF\CFX"
$controlDelta = Join-Path $branchRoot "mesh_controls\dp145_ke_yplus75_mesh_delta.tst"
$checklist = Join-Path $branchRoot "DP145_KE_TURBOGRID_GUI_CHECKLIST.txt"
$gtm = Join-Path $meshDir "TFF.gtm"
$meshDef = Join-Path $meshDir "TFF.def"
$caseDef = Join-Path $cfxDir "CODEX_DP145_ke_yplus50_compressor_physics.def"

if ($SyncSupportFiles) {
  foreach ($file in @(
    "cfx\dp145_compressor_physics.ccl",
    "cfx\dp145_ke_build_compressor_case.pre",
    "cfx\dp145_yplus_probe.cse"
  )) {
    Copy-CfdToRemote -SshHost $config.sshHost -LocalPath (Join-Path $repoRoot $file) -RemoteDirectory $branchRoot
  }
}

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  branchRoot = $branchRoot
  projectPath = [string]$project.projectPath
  filesPath = [string]$project.filesPath
  meshDir = $meshDir
  cfxDir = $cfxDir
  controlDelta = $controlDelta
  checklist = $checklist
  gtm = $gtm
  meshDef = $meshDef
  caseDef = $caseDef
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
function Get-PathStatus {
  param([string]`$Name, [string]`$Path)
  `$exists = Test-Path -LiteralPath `$Path
  `$item = if (`$exists) { Get-Item -LiteralPath `$Path } else { `$null }
  [pscustomobject]@{
    Name = `$Name
    Path = `$Path
    Exists = `$exists
    SizeMB = if (`$item -and -not `$item.PSIsContainer) { [math]::Round(`$item.Length / 1MB, 3) } else { `$null }
    LastWriteTime = if (`$item) { `$item.LastWriteTime } else { `$null }
  }
}
`$rows = @(
  Get-PathStatus 'project' `$p.projectPath
  Get-PathStatus 'mesh_gtm' `$p.gtm
  Get-PathStatus 'mesh_def' `$p.meshDef
  Get-PathStatus 'control_delta' `$p.controlDelta
  Get-PathStatus 'checklist' `$p.checklist
  Get-PathStatus 'prepared_case_def' `$p.caseDef
  Get-PathStatus 'physics_ccl' (Join-Path `$p.branchRoot 'dp145_compressor_physics.ccl')
  Get-PathStatus 'build_pre' (Join-Path `$p.branchRoot 'dp145_ke_build_compressor_case.pre')
  Get-PathStatus 'yplus_probe' (Join-Path `$p.branchRoot 'dp145_yplus_probe.cse')
)
`$meshReady = `$false
if ((Test-Path -LiteralPath `$p.gtm) -and (Test-Path -LiteralPath `$p.meshDef) -and (Test-Path -LiteralPath `$p.controlDelta)) {
  `$gtmItem = Get-Item -LiteralPath `$p.gtm
  `$defItem = Get-Item -LiteralPath `$p.meshDef
  `$deltaItem = Get-Item -LiteralPath `$p.controlDelta
  `$meshReady = (`$gtmItem.LastWriteTime -gt `$deltaItem.LastWriteTime) -and (`$defItem.LastWriteTime -gt `$deltaItem.LastWriteTime)
}
[pscustomobject]@{
  BranchRoot = `$p.branchRoot
  MeshReadyForCfxRebuild = `$meshReady
  Reason = if (`$meshReady) { 'TFF.gtm and TFF.def are newer than the yplus75 control delta.' } else { 'Regenerate Turbo Mesh in the isolated branch first; TFF.gtm/TFF.def are not newer than the yplus75 control delta.' }
  Paths = `$rows
} | ConvertTo-Json -Depth 6
"@

$remoteCheckDir = Join-Path $config.remoteRunRoot ("dp145_ke_check_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
try {
  $json = Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteCheckDir
}
finally {
  if ($remoteCheckDir -like "*\dp145_ke_check_*") {
    Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "Remove-Item -LiteralPath '$remoteCheckDir' -Recurse -Force -ErrorAction SilentlyContinue" | Out-Null
  }
}

$status = $json | ConvertFrom-Json
if ($PassThru) { return $status }

$status | Select-Object BranchRoot,MeshReadyForCfxRebuild,Reason | Format-List
$status.Paths | Format-Table Name,Exists,SizeMB,LastWriteTime,Path -AutoSize
