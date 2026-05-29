param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_build_runs"),
  [string]$RunId = ("dp145_ke_cfx_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq "CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }

$readiness = & (Join-Path $PSScriptRoot "test-dp145-ke-branch.ps1") -ConfigPath $ConfigPath -SyncSupportFiles -PassThru
if (-not [bool]$readiness.MeshReadyForCfxRebuild) {
  Write-Error ("DP145 KE branch is not ready for CFX rebuild. {0}" -f $readiness.Reason)
}

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$remotePre = Join-Path $branchRoot "dp145_ke_build_compressor_case.pre"
$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId

$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxPreExe = Join-Path $versionRoot "CFX\bin\cfx5pre.exe"

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfxPreExe = $cfxPreExe
  remotePre = $remotePre
  remoteRunDir = $remoteRunDir
  branchRoot = $branchRoot
  outputDef = (Join-Path ([string]$project.filesPath) "dp0\TFF\CFX\CODEX_DP145_ke_yplus50_compressor_physics.def")
  outputCfx = (Join-Path ([string]$project.filesPath) "dp0\TFF\CFX\CODEX_DP145_ke_yplus50_compressor_physics.cfx")
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'cfx5pre.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'cfx5pre.stderr.txt'
`$info = Join-Path `$p.remoteRunDir 'run-info.txt'
@(
  "Started: `$(Get-Date -Format o)",
  "Computer: `$env:COMPUTERNAME",
  "User: `$env:USERDOMAIN\`$env:USERNAME",
  "CFXPre: `$(`$p.cfxPreExe)",
  "PreFile: `$(`$p.remotePre)",
  "BranchRoot: `$(`$p.branchRoot)",
  "OutputDef: `$(`$p.outputDef)",
  "OutputCfx: `$(`$p.outputCfx)"
) | Set-Content -LiteralPath `$info -Encoding ASCII
`$exit = 0
`$sw = [Diagnostics.Stopwatch]::StartNew()
try {
  if (-not (Test-Path -LiteralPath `$p.cfxPreExe)) { throw "CFX-Pre not found: `$(`$p.cfxPreExe)" }
  if (-not (Test-Path -LiteralPath `$p.remotePre)) { throw "Pre file not found: `$(`$p.remotePre)" }
  Push-Location `$p.branchRoot
  try {
    & `$p.cfxPreExe -line -session `$p.remotePre > `$stdout 2> `$stderr
    `$exit = `$LASTEXITCODE
  }
  finally {
    Pop-Location
  }
}
catch {
  `$exit = 9999
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
`$sw.Stop()
`$outDefExists = Test-Path -LiteralPath `$p.outputDef
`$outCfxExists = Test-Path -LiteralPath `$p.outputCfx
@(
  "ExitCode: `$exit",
  "ElapsedSec: `$([math]::Round(`$sw.Elapsed.TotalSeconds,2))",
  "OutputDefExists: `$outDefExists",
  "OutputCfxExists: `$outCfxExists",
  "Finished: `$(Get-Date -Format o)"
) | Add-Content -LiteralPath `$info -Encoding ASCII
[pscustomobject]@{
  ExitCode = `$exit
  ElapsedSec = [math]::Round(`$sw.Elapsed.TotalSeconds,2)
  OutputDefExists = `$outDefExists
  OutputCfxExists = `$outCfxExists
  OutputDef = `$p.outputDef
  OutputCfx = `$p.outputCfx
  RemoteRunDir = `$p.remoteRunDir
} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null

if (-not $NoFetch) {
  New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
  foreach ($name in @("summary.json", "run-info.txt", "cfx5pre.stdout.txt", "cfx5pre.stderr.txt")) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
  }
}

if (-not $NoFetch -and (Test-Path -LiteralPath (Join-Path $localRunDir "summary.json"))) {
  Get-Content -Raw -LiteralPath (Join-Path $localRunDir "summary.json") | ConvertFrom-Json
}
Write-Host "Remote CFX-Pre run dir: $remoteRunDir"
if (-not $NoFetch) { Write-Host "Local CFX-Pre output dir: $localRunDir" }
