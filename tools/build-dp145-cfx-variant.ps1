param(
  [ValidateSet("sst","ke")][string]$Variant = "sst",
  [string]$ProjectKey = "CODEX_TT_650_67MM_3_DP145_FULL_PROCESS",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_build_runs"),
  [string]$RunId = ("dp145_" + $Variant + "_cfx_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$filesPath = [string]$project.filesPath
$meshDef = Join-Path $filesPath "dp0\TFF\TS\TFF.def"
$cfxDir = Join-Path $filesPath "dp0\TFF\CFX"
$outputStem = "CODEX_DP145_full_${Variant}_physics"
$outputCfx = Join-Path $cfxDir ($outputStem + ".cfx")
$outputDef = Join-Path $cfxDir ($outputStem + ".def")
$localCcl = Join-Path $repoRoot ("cfx\dp145_compressor_physics_{0}.ccl" -f $Variant)
$remoteCcl = Join-Path $branchRoot (Split-Path -Leaf $localCcl)
$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId

Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localCcl -RemoteDirectory $branchRoot

$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxPreExe = Join-Path $versionRoot "CFX\bin\cfx5pre.exe"

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfxPreExe = $cfxPreExe
  remoteRunDir = $remoteRunDir
  branchRoot = $branchRoot
  meshDef = $meshDef
  cfxDir = $cfxDir
  ccl = $remoteCcl
  outputDef = $outputDef
  outputCfx = $outputCfx
  variant = $Variant
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path `$p.cfxDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'cfx5pre.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'cfx5pre.stderr.txt'
`$pre = Join-Path `$p.remoteRunDir 'build.pre'
`$info = Join-Path `$p.remoteRunDir 'run-info.txt'
@(
  "COMMAND FILE:",
  "  CFX Pre Version = 25.2",
  "END",
  "",
  ">load filename=`$((`$p.meshDef -replace '\\','/')), mode=def, recoverSession=no, replaceFlow=yes, overwrite=yes",
  "> update",
  "",
  ">importccl filename=`$((`$p.ccl -replace '\\','/')), mode = replace, autoLoadLibrary = none",
  "> update",
  "",
  ">writeCaseFile filename=`$((`$p.outputCfx -replace '\\','/'))",
  "> update",
  "",
  ">writeCaseFile filename=`$((`$p.outputDef -replace '\\','/')), operation=write def file",
  "> update",
  "",
  ">close, deleteLibrary = On",
  "> update",
  "",
  ">quit",
  "> update"
) | Set-Content -LiteralPath `$pre -Encoding ASCII
@(
  "Started: `$(Get-Date -Format o)",
  "Computer: `$env:COMPUTERNAME",
  "User: `$env:USERDOMAIN\`$env:USERNAME",
  "Variant: `$(`$p.variant)",
  "CFXPre: `$(`$p.cfxPreExe)",
  "MeshDef: `$(`$p.meshDef)",
  "CCL: `$(`$p.ccl)",
  "OutputDef: `$(`$p.outputDef)",
  "OutputCfx: `$(`$p.outputCfx)"
) | Set-Content -LiteralPath `$info -Encoding ASCII
`$exit = 0
`$sw = [Diagnostics.Stopwatch]::StartNew()
try {
  if (-not (Test-Path -LiteralPath `$p.cfxPreExe)) { throw "CFX-Pre not found: `$(`$p.cfxPreExe)" }
  if (-not (Test-Path -LiteralPath `$p.meshDef)) { throw "Mesh def not found: `$(`$p.meshDef)" }
  if (-not (Test-Path -LiteralPath `$p.ccl)) { throw "Physics CCL not found: `$(`$p.ccl)" }
  Push-Location `$p.branchRoot
  try {
    & `$p.cfxPreExe -line -session `$pre > `$stdout 2> `$stderr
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
  Variant = `$p.variant
  ExitCode = `$exit
  ElapsedSec = [math]::Round(`$sw.Elapsed.TotalSeconds,2)
  OutputDefExists = `$outDefExists
  OutputCfxExists = `$outCfxExists
  OutputDef = `$p.outputDef
  OutputCfx = `$p.outputCfx
  RemoteRunDir = `$p.remoteRunDir
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null

if (-not $NoFetch) {
  New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
  foreach ($name in @("summary.json", "run-info.txt", "cfx5pre.stdout.txt", "cfx5pre.stderr.txt", "build.pre")) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
  }
  $summaryPath = Join-Path $localRunDir "summary.json"
  if (Test-Path -LiteralPath $summaryPath) {
    Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
  }
}

Write-Host "Remote CFX-Pre run dir: $remoteRunDir"
if (-not $NoFetch) { Write-Host "Local CFX-Pre output dir: $localRunDir" }
