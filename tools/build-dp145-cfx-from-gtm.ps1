param(
  [Parameter(Mandatory=$true)][string]$MeshGtm,
  [string]$PhysicsCcl = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx\dp145_compressor_physics_sst.ccl"),
  [string]$OutputCaseBaseName = "CODEX_DP145_pytg_custom_sst_physics",
  [string]$ProjectKey = "CODEX_TT_650_67MM_3_DP145_FULL_PROCESS",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_build_runs"),
  [string]$RunId = ("cfxpre_gtm_build_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [int]$TimeoutSec = 300
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }
if (-not (Test-Path -LiteralPath $PhysicsCcl)) { throw "Physics CCL not found: $PhysicsCcl" }

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$cfxDir = Join-Path ([string]$project.filesPath) "dp0\TFF\CFX"
$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
$remoteCcl = Join-Path $branchRoot (Split-Path -Leaf $PhysicsCcl)

Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $PhysicsCcl -RemoteDirectory $branchRoot

$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxPreExe = Join-Path $versionRoot "CFX\bin\cfx5pre.exe"
$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfxPreExe = $cfxPreExe
  meshGtm = $MeshGtm
  ccl = $remoteCcl
  branchRoot = $branchRoot
  cfxDir = $cfxDir
  remoteRunDir = $remoteRunDir
  outputCfx = (Join-Path $cfxDir ($OutputCaseBaseName + ".cfx"))
  outputDef = (Join-Path $cfxDir ($OutputCaseBaseName + ".def"))
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path `$p.cfxDir | Out-Null
`$pre = Join-Path `$p.remoteRunDir "build_from_gtm.pre"
`$stdout = Join-Path `$p.remoteRunDir "cfxpre.stdout.txt"
`$stderr = Join-Path `$p.remoteRunDir "cfxpre.stderr.txt"
@(
  "COMMAND FILE:",
  "  CFX Pre Version = 25.2",
  "END",
  "",
  ">load filename=`$((`$p.meshGtm -replace '\\','/')), mode=gtm, recoverSession=no, replaceFlow=yes, overwrite=yes",
  "> update",
  ">importccl filename=`$((`$p.ccl -replace '\\','/')), mode = replace, autoLoadLibrary = none",
  "> update",
  ">writeCaseFile filename=`$((`$p.outputCfx -replace '\\','/'))",
  "> update",
  ">writeCaseFile filename=`$((`$p.outputDef -replace '\\','/')), operation=write def file",
  "> update",
  ">quit",
  "> update"
) | Set-Content -LiteralPath `$pre -Encoding ASCII
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
`$start = Get-Date
`$proc = Start-Process -FilePath `$p.cfxPreExe -ArgumentList @('-line','-session',`$pre) -WorkingDirectory `$p.branchRoot -NoNewWindow -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
`$timedOut = `$false
if (-not `$proc.WaitForExit([Math]::Max(1, [int]`$p.timeoutSec) * 1000)) {
  `$timedOut = `$true
  try { Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue } catch {}
  Start-Sleep -Seconds 2
  `$needle = [regex]::Escape(`$p.remoteRunDir)
  Get-CimInstance Win32_Process | Where-Object { `$_.CommandLine -match `$needle } | ForEach-Object {
    try { Stop-Process -Id `$_.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
  }
}
`$exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } elseif ((Test-Path -LiteralPath `$p.outputDef) -and (Test-Path -LiteralPath `$p.outputCfx)) { 0 } else { 9998 }
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  MeshGtm = `$p.meshGtm
  OutputCfx = `$p.outputCfx
  OutputDef = `$p.outputDef
  OutputCfxExists = Test-Path -LiteralPath `$p.outputCfx
  OutputDefExists = Test-Path -LiteralPath `$p.outputDef
  OutputCfxSize = if (Test-Path -LiteralPath `$p.outputCfx) { (Get-Item -LiteralPath `$p.outputCfx).Length } else { 0 }
  OutputDefSize = if (Test-Path -LiteralPath `$p.outputDef) { (Get-Item -LiteralPath `$p.outputDef).Length } else { 0 }
  RemoteRunDir = `$p.remoteRunDir
  StdoutTail = if (Test-Path -LiteralPath `$stdout) { (Get-Content -LiteralPath `$stdout -Tail 80) -join "`n" } else { "" }
  StderrTail = if (Test-Path -LiteralPath `$stderr) { (Get-Content -LiteralPath `$stderr -Tail 80) -join "`n" } else { "" }
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir "summary.json") -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
foreach ($name in @("summary.json", "build_from_gtm.pre", "cfxpre.stdout.txt", "cfxpre.stderr.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}
Get-Content -Raw -LiteralPath (Join-Path $localRunDir "summary.json") | ConvertFrom-Json
