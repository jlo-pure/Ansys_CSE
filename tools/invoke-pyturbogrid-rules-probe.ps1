param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [string]$RunId = ("pytg_rules_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "turbogrid_mesh_runs"),
  [string]$BgDirOverride = "",
  [string]$VenvPyOverride = "",
  [int]$TimeoutSec = 180
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$bgDir = if ($BgDirOverride) { $BgDirOverride } else { Join-Path ([string]$project.filesPath) "dp0\BG\TS" }
$remoteRunDir = Join-Path "C:\Users\ohara\codex_cse_runs" $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null" | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath (Join-Path $repoRoot "tools\probe-pyturbogrid-rules.py") -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  branchRoot = $branchRoot
  bgDir = $bgDir
  remoteRunDir = $remoteRunDir
  timeoutSec = $TimeoutSec
  pyScript = (Join-Path $remoteRunDir "probe-pyturbogrid-rules.py")
  out = (Join-Path $remoteRunDir "pyturbogrid_rules_probe.json")
  venvPy = if ($VenvPyOverride) { $VenvPyOverride } else { Join-Path $branchRoot ".venv_pyturbogrid_cp310\Scripts\python.exe" }
  cfxtg = "C:\Program Files\ANSYS Inc\v252\TurboGrid\bin\cfxtg.exe"
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
`$stdout = Join-Path `$p.remoteRunDir 'pyturbogrid_rules_probe.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'pyturbogrid_rules_probe.stderr.txt'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--bg-dir', `$p.bgDir,
  '--cfxtg', `$p.cfxtg,
  '--out', `$p.out
)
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
`$exitCode = if (`$timedOut) {
  9999
} elseif (`$null -ne `$proc.ExitCode) {
  `$proc.ExitCode
} elseif (Test-Path -LiteralPath `$p.out) {
  0
} else {
  9998
}
[pscustomobject]@{
  RunDir = `$p.remoteRunDir
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  ReportPath = `$p.out
  ReportExists = Test-Path -LiteralPath `$p.out
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'pyturbogrid-rules-probe-summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null

foreach ($name in @(
  "pyturbogrid-rules-probe-summary.json",
  "pyturbogrid_rules_probe.json",
  "pyturbogrid_rules.ccl",
  "pyturbogrid_state_from_get_state.ccl",
  "pyturbogrid_rules_probe.stdout.txt",
  "pyturbogrid_rules_probe.stderr.txt",
  "cfxtg_error.log",
  "PyClientConsole_rules_probe.txt",
  "PyClientOutgoing_rules_probe.txt",
  "TurboGridLog_rules_probe.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

Get-Content -Raw -LiteralPath (Join-Path $localRunDir "pyturbogrid-rules-probe-summary.json") | ConvertFrom-Json
