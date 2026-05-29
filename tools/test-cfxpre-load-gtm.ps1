param(
  [Parameter(Mandatory=$true)][string]$MeshGtm,
  [string]$PhysicsCcl = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx\dp145_compressor_physics_sst.ccl"),
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_3_DP145_FULL_PROCESS",
  [string]$RunId = ("cfxpre_gtm_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_build_runs")
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }
if (-not (Test-Path -LiteralPath $PhysicsCcl)) { throw "Physics CCL not found: $PhysicsCcl" }

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$remoteRunRoot = Join-Path $config.remoteRunRoot $RunId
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
  remoteRunRoot = $remoteRunRoot
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunRoot | Out-Null
`$modes = [ordered]@{
  nomode = ">load filename=`$((`$p.meshGtm -replace '\\','/')), recoverSession=no, replaceFlow=yes, overwrite=yes"
  mesh = ">load filename=`$((`$p.meshGtm -replace '\\','/')), mode=mesh, recoverSession=no, replaceFlow=yes, overwrite=yes"
  gtm = ">load filename=`$((`$p.meshGtm -replace '\\','/')), mode=gtm, recoverSession=no, replaceFlow=yes, overwrite=yes"
  def = ">load filename=`$((`$p.meshGtm -replace '\\','/')), mode=def, recoverSession=no, replaceFlow=yes, overwrite=yes"
}
`$results = @()
foreach (`$kv in `$modes.GetEnumerator()) {
  `$dir = Join-Path `$p.remoteRunRoot `$kv.Key
  New-Item -ItemType Directory -Force -Path `$dir | Out-Null
  `$outCfx = Join-Path `$dir ("probe_" + `$kv.Key + ".cfx")
  `$outDef = Join-Path `$dir ("probe_" + `$kv.Key + ".def")
  `$pre = Join-Path `$dir "probe.pre"
  `$stdout = Join-Path `$dir "stdout.txt"
  `$stderr = Join-Path `$dir "stderr.txt"
  @(
    "COMMAND FILE:",
    "  CFX Pre Version = 25.2",
    "END",
    "",
    `$kv.Value,
    "> update",
    ">importccl filename=`$((`$p.ccl -replace '\\','/')), mode = replace, autoLoadLibrary = none",
    "> update",
    ">writeCaseFile filename=`$((`$outCfx -replace '\\','/'))",
    "> update",
    ">writeCaseFile filename=`$((`$outDef -replace '\\','/')), operation=write def file",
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
  if (-not `$proc.WaitForExit(180000)) {
    `$timedOut = `$true
    try { Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue } catch {}
    `$proc.WaitForExit(10000) | Out-Null
  }
  `$results += [pscustomobject]@{
    Mode = `$kv.Key
    ExitCode = if (`$timedOut) { 9999 } else { `$proc.ExitCode }
    TimedOut = `$timedOut
    DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
    OutCfxExists = Test-Path -LiteralPath `$outCfx
    OutDefExists = Test-Path -LiteralPath `$outDef
    OutCfxSize = if (Test-Path -LiteralPath `$outCfx) { (Get-Item -LiteralPath `$outCfx).Length } else { 0 }
    OutDefSize = if (Test-Path -LiteralPath `$outDef) { (Get-Item -LiteralPath `$outDef).Length } else { 0 }
    StdoutTail = if (Test-Path -LiteralPath `$stdout) { (Get-Content -LiteralPath `$stdout -Tail 40) -join "`n" } else { "" }
    StderrTail = if (Test-Path -LiteralPath `$stderr) { (Get-Content -LiteralPath `$stderr -Tail 40) -join "`n" } else { "" }
    Dir = `$dir
  }
}
[pscustomobject]@{
  MeshGtm = `$p.meshGtm
  RemoteRunRoot = `$p.remoteRunRoot
  Results = `$results
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunRoot "summary.json") -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunRoot | Out-Null
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunRoot "summary.json") -LocalPath (Join-Path $localRunDir "summary.json")
Get-Content -Raw -LiteralPath (Join-Path $localRunDir "summary.json") | ConvertFrom-Json
