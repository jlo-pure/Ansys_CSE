param(
  [string]$PropFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [string[]]$Command = @(),
  [int]$TimeoutSec = 180,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_native_command_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

if ($Command.Count -eq 0) {
  $Command = @(
    "|00_parameters|RADIUS.getValue()",
    "|00_parameters|NOB.getValue()",
    "|00_parameters|RADIUS_HUB_NORMALIZED.getValue()",
    "|00_parameters|PITCH_DELTA.getValue()",
    "|00_parameters|SKEW_TIP.getValue()",
    "|00_parameters|RAKE_TIP.getValue()",
    "|00_parameters|TIP_SMOOTHING.getValue()",
    "|01_blade|blade.getTypeName()",
    "|02_solid|tip|TIP_PARAMETER.getTypeName()",
    "|02_solid|tip|TIP_PARAMETER.getValue()",
    "|02_solid|tip|TIP_PARAMETER.getClients(true)",
    "|02_solid|tip|TIP_PARAMETER.getSuppliers(true)",
    "|02_solid|tip|surface.getTypeName()",
    "|02_solid|tip|surface.getSuppliers(true)",
    "|02_solid|tip|surface.getClients(true)",
    "propellertip.getTypeName()"
  )
}

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propeller_command_probe"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  commands = @($Command)
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ('Env:' + `$proxyName) -ErrorAction SilentlyContinue
}
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.propFdbRemotePath)) { throw "CAESES FDB not found: `$(`$p.propFdbRemotePath)" }
if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
Copy-Item -LiteralPath `$p.propFdbRemotePath -Destination (Join-Path `$p.remoteRunDir 'propeller.fdb') -Force
`$fsc = Join-Path `$p.remoteRunDir 'native_command_probe.fsc'
`$lines = [System.Collections.Generic.List[string]]::new()
`$lines.Add('openProject("propeller.fdb")')
`$index = 0
foreach (`$cmd in @(`$p.commands)) {
  `$index += 1
  if ([string]::IsNullOrWhiteSpace([string]`$cmd) -or ([string]`$cmd).Contains("`n") -or ([string]`$cmd).Contains("`r")) {
    throw "Invalid command entry at `$index."
  }
  `$escaped = ([string]`$cmd).Replace('\', '\\').Replace('"', '\"')
  `$lines.Add(('echo("CODEX_CMD|' + `$index + '|' + `$escaped + '")'))
  `$lines.Add([string]`$cmd)
}
`$lines.Add('exit()')
Set-Content -LiteralPath `$fsc -Value `$lines -Encoding ASCII
`$stdout = Join-Path `$p.remoteRunDir 'caeses_stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'caeses_stderr.txt'
`$start = Get-Date
`$proc = Start-Process -FilePath `$p.caesesCrtExe -ArgumentList @('-non-interactive', `$fsc) -WorkingDirectory `$p.remoteRunDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
`$timedOut = `$false
if (-not `$proc.WaitForExit([Math]::Max(30, [int]`$p.timeoutSec) * 1000)) {
  `$timedOut = `$true
  Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  `$proc.WaitForExit(10000) | Out-Null
}
`$proc.Refresh()
`$stdoutText = if (Test-Path -LiteralPath `$stdout) { Get-Content -Raw -LiteralPath `$stdout } else { '' }
`$stderrText = if (Test-Path -LiteralPath `$stderr) { Get-Content -Raw -LiteralPath `$stderr } else { '' }
`$commandError = (`$stdoutText -match '\*\*\* ERROR Command Control') -or (`$stdoutText -match 'Could not resolve command')
`$licenseBlocked = (`$stdoutText -match 'Maximum number of simultaneously instances reached') -or (`$stderrText -match 'Maximum number of simultaneously instances reached')
`$summary = [ordered]@{
  success = -not `$timedOut -and -not `$commandError -and -not `$licenseBlocked
  exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
  timedOut = `$timedOut
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  remoteRunDir = `$p.remoteRunDir
  fsc = `$fsc
  commandCount = @(`$p.commands).Count
  commandError = `$commandError
  licenseBlocked = `$licenseBlocked
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 180) -join "`n" } else { "" }
  stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 80) -join "`n" } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'native_command_probe_summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_native_command_probe.ps1" | Out-Null

foreach ($name in @(
  "native_command_probe_summary.json",
  "native_command_probe.fsc",
  "caeses_stdout.txt",
  "caeses_stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "native_command_probe_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
