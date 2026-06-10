param(
  [string]$PropFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [int]$TimeoutSec = 180,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_current_branch_installed_scope_export_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propeller_installed_scope_probe"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ('Env:' + `$proxyName) -ErrorAction SilentlyContinue
}

function Read-SharedText {
  param([Parameter(Mandatory = `$true)][string]`$Path)
  if (-not (Test-Path -LiteralPath `$Path)) { return "" }
  `$stream = `$null
  `$reader = `$null
  try {
    `$share = [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete
    `$stream = [IO.File]::Open(`$Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, `$share)
    `$reader = [IO.StreamReader]::new(`$stream)
    return [string]`$reader.ReadToEnd()
  } catch {
    return ""
  } finally {
    if (`$reader) { `$reader.Dispose() }
    elseif (`$stream) { `$stream.Dispose() }
  }
}

function Write-ProbeCheckpoint {
  param([Parameter(Mandatory = `$true)][string]`$Name)
  Add-Content -LiteralPath `$checkpoint -Value ((Get-Date).ToUniversalTime().ToString('o') + ' ' + `$Name) -Encoding ASCII
}

function Write-ProbeSummary {
  param([Parameter(Mandatory = `$true)][hashtable]`$Extra)
  `$stdoutText = Read-SharedText -Path `$stdout
  `$stderrText = Read-SharedText -Path `$stderr
  `$exportNames = @(
    'installed_propeller_final.sat',
    'installed_propeller_final.step',
    'propeller_final.sat',
    'gearcase_final.sat',
    'propeller_final.step',
    'gearcase_final.step',
    'propeller.fdb'
  )
  `$exports = `$exportNames | ForEach-Object {
    `$name = `$_.ToString()
    `$candidatePaths = @(
      (Join-Path `$p.remoteRunDir `$name),
      (Join-Path `$p.remoteRunDir (Join-Path 'propeller\manual_results\baseline\input' `$name))
    )
    `$path = `$candidatePaths | Where-Object { Test-Path -LiteralPath `$_ } | Select-Object -First 1
    [ordered]@{
      name = `$name
      exists = [bool]`$path
      remotePath = if (`$path) { [string]`$path } else { "" }
      length = if (`$path) { [int64](Get-Item -LiteralPath `$path).Length } else { 0 }
    }
  }
  `$commandError = (`$stdoutText -match '\*\*\* ERROR Command Control') -or (`$stdoutText -match 'Could not resolve command') -or (`$stdoutText -match 'Syntax error') -or (`$stdoutText -match 'Could not resolve creator')
  `$licenseBlocked = (`$stdoutText -match 'Maximum number of simultaneously instances reached') -or (`$stderrText -match 'Maximum number of simultaneously instances reached')
  `$installedSat = `$exports | Where-Object { `$_.name -eq 'installed_propeller_final.sat' } | Select-Object -First 1
  `$installedStep = `$exports | Where-Object { `$_.name -eq 'installed_propeller_final.step' } | Select-Object -First 1
  `$propSat = `$exports | Where-Object { `$_.name -eq 'propeller_final.sat' } | Select-Object -First 1
  `$gearcaseSat = `$exports | Where-Object { `$_.name -eq 'gearcase_final.sat' } | Select-Object -First 1
  `$propStep = `$exports | Where-Object { `$_.name -eq 'propeller_final.step' } | Select-Object -First 1
  `$gearcaseStep = `$exports | Where-Object { `$_.name -eq 'gearcase_final.step' } | Select-Object -First 1
  `$markers = [ordered]@{
    openedProject = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|opened_project')
    parameterSet = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|parameters_set')
    objectReadback = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|object_readback')
    sidecarsExported = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|sidecars_exported')
    scopeCreated = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|scope_created')
    bodiesMoved = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|bodies_moved')
    scopeReadback = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|scope_readback')
    installedExported = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|installed_exported')
    installedStepExported = (`$stdoutText -match 'CODEX_INSTALLED_SCOPE\|installed_step_exported')
  }
  `$success = (-not [bool]`$Extra.timedOut) -and (-not `$commandError) -and (-not `$licenseBlocked) -and `$markers.openedProject -and `$markers.parameterSet -and `$markers.objectReadback -and `$markers.sidecarsExported -and `$markers.scopeCreated -and `$markers.bodiesMoved -and `$markers.scopeReadback -and `$markers.installedExported -and `$markers.installedStepExported -and `$installedSat.exists -and (`$installedSat.length -gt 0) -and `$installedStep.exists -and (`$installedStep.length -gt 0) -and `$propSat.exists -and (`$propSat.length -gt 0) -and `$gearcaseSat.exists -and (`$gearcaseSat.length -gt 0) -and `$propStep.exists -and (`$propStep.length -gt 0) -and `$gearcaseStep.exists -and (`$gearcaseStep.length -gt 0)
  `$summary = [ordered]@{
    status = if (`$success) { 'CURRENT_BRANCH_INSTALLED_SCOPE_EXPORT_PROBE_PASS_COPY_ONLY' } else { 'CURRENT_BRANCH_INSTALLED_SCOPE_EXPORT_PROBE_BLOCKED' }
    success = [bool]`$success
    copyOnly = `$true
    sourceMutated = `$false
    propFdbRemotePath = `$p.propFdbRemotePath
    copiedProjectPath = (Join-Path `$p.remoteRunDir 'propeller.fdb')
    remoteRunDir = `$p.remoteRunDir
    fsc = `$fsc
    timeoutSec = [int]`$p.timeoutSec
    durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
    timedOut = [bool]`$Extra.timedOut
    exitCode = `$Extra.exitCode
    commandError = [bool]`$commandError
    licenseBlocked = [bool]`$licenseBlocked
    markers = `$markers
    exports = `$exports
    installedSat = `$installedSat
    installedStep = `$installedStep
    propellerSat = `$propSat
    gearcaseSat = `$gearcaseSat
    propellerStep = `$propStep
    gearcaseStep = `$gearcaseStep
    dynamicScopeName = '|02_solid|ansys_installed_export'
    dynamicScopeContentsAfterMove = @('|02_solid|ansys_installed_export|final','|02_solid|ansys_installed_export|gearcase:gearcase_final')
    readyForActFscPatch = [bool]`$success
    readyForMesh = `$false
    readyForDoeRso = `$false
    stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 240) -join "`n" } else { "" }
    stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 100) -join "`n" } else { "" }
    checkpointTail = if (Test-Path -LiteralPath `$checkpoint) { (Get-Content -LiteralPath `$checkpoint -Tail 80) -join "`n" } else { "" }
    nextGate = if (`$success) { 'patch_postgearcase_act_fsc_to_create_dynamic_installed_scope' } else { 'fix_dynamic_scope_export_fsc_before_workbench_bridge' }
    industryDecision = 'Use a temporary CAESES export scope in the Workbench/CAESES execution copy to produce one installed SAT and one installed STEP containing the rotating propeller body and stationary gearcase/nose body. Keep the combined installed SAT as the first SAT export for the installed ACT app, then write the combined STEP and sidecars from the moved execution-copy paths. Keep gearcase_wall separated from prop-only reports.'
  }
  `$summary | ConvertTo-Json -Depth 14 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
}

`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
`$summaryPath = Join-Path `$p.remoteRunDir 'installed_scope_export_probe_summary.json'
`$fsc = Join-Path `$p.remoteRunDir 'installed_scope_export_probe.fsc'
`$stdout = Join-Path `$p.remoteRunDir 'caeses_stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'caeses_stderr.txt'
`$checkpoint = Join-Path `$p.remoteRunDir 'probe_checkpoints.log'
`$start = Get-Date
`$proc = `$null

try {
  if (-not (Test-Path -LiteralPath `$p.propFdbRemotePath)) { throw "CAESES FDB not found: `$(`$p.propFdbRemotePath)" }
  if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
  New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
  Copy-Item -LiteralPath `$p.propFdbRemotePath -Destination (Join-Path `$p.remoteRunDir 'propeller.fdb') -Force

  `$lines = [System.Collections.Generic.List[string]]::new()
  `$lines.Add('openProject("propeller.fdb")')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|opened_project")')
  `$lines.Add('|00_parameters|RADIUS.setValue(190.5)')
  `$lines.Add('|00_parameters|NOB.setValue(3)')
  `$lines.Add('|00_parameters|RADIUS_HUB_NORMALIZED.setValue(0.30)')
  `$lines.Add('|00_parameters|CAMBER_VALUE.setValue(0.03)')
  `$lines.Add('|00_parameters|CHORD_AT_HUB.setValue(0.32)')
  `$lines.Add('|00_parameters|PITCH_DELTA.setValue(0.47855286751601)')
  `$lines.Add('|00_parameters|SKEW_TIP.setValue(0.30)')
  `$lines.Add('|00_parameters|RAKE_TIP.setValue(0.15)')
  `$lines.Add('|00_parameters|TIP_SMOOTHING.setValue(0.15)')
  `$lines.Add('|02_solid|tip|TIP_PARAMETER.setValue(0.15)')
  `$lines.Add('parameter(142.875).setName("GEARCASE_NOSE_LENGTH")')
  `$lines.Add('|GEARCASE_NOSE_LENGTH.setScope(|00_parameters)')
  `$lines.Add('parameter(5.0).setName("GEARCASE_TIP_RADIUS")')
  `$lines.Add('|GEARCASE_TIP_RADIUS.setScope(|00_parameters)')
  `$lines.Add('parameter(7.5).setName("GEARCASE_BLEND_LENGTH")')
  `$lines.Add('|GEARCASE_BLEND_LENGTH.setScope(|00_parameters)')
  `$lines.Add('|00_parameters|GEARCASE_NOSE_LENGTH.setValue(142.875)')
  `$lines.Add('|00_parameters|GEARCASE_TIP_RADIUS.setValue(5.0)')
  `$lines.Add('|00_parameters|GEARCASE_BLEND_LENGTH.setValue(7.5)')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|parameters_set")')
  `$lines.Add('|02_solid|final.getTypeName()')
  `$lines.Add('|02_solid|gearcase:gearcase_final.getTypeName()')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|object_readback")')
  `$lines.Add('scope().setName("ansys_installed_export")')
  `$lines.Add('ansys_installed_export.setScope(|02_solid)')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|scope_created")')
  `$lines.Add('|02_solid|final.setScope(|02_solid|ansys_installed_export)')
  `$lines.Add('|02_solid|gearcase.setScope(|02_solid|ansys_installed_export)')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|bodies_moved")')
  `$lines.Add('|02_solid|ansys_installed_export.getTypeName()')
  `$lines.Add('|02_solid|ansys_installed_export|final.getTypeName()')
  `$lines.Add('|02_solid|ansys_installed_export|gearcase:gearcase_final.getTypeName()')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|scope_readback")')
  `$lines.Add('|02_solid|ansys_installed_export.exportSat("installed_propeller_final.sat")')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|installed_exported")')
  `$lines.Add('|02_solid|ansys_installed_export.exportStep("installed_propeller_final.step")')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|installed_step_exported")')
  `$lines.Add('|02_solid|ansys_installed_export|final.exportSat("propeller_final.sat")')
  `$lines.Add('|02_solid|ansys_installed_export|gearcase:gearcase_final.exportSat("gearcase_final.sat")')
  `$lines.Add('|02_solid|ansys_installed_export|final.exportStep("propeller_final.step")')
  `$lines.Add('|02_solid|ansys_installed_export|gearcase:gearcase_final.exportStep("gearcase_final.step")')
  `$lines.Add('echo("CODEX_INSTALLED_SCOPE|sidecars_exported")')
  `$lines.Add('exit()')
  Set-Content -LiteralPath `$fsc -Value `$lines -Encoding ASCII

  Write-ProbeCheckpoint -Name 'before_caeses_start'
  `$proc = Start-Process -FilePath `$p.caesesCrtExe -ArgumentList @('-non-interactive', `$fsc) -WorkingDirectory `$p.remoteRunDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
  Write-ProbeCheckpoint -Name ('after_caeses_start_pid_' + [string]`$proc.Id)
  `$timedOut = `$false
  if (-not `$proc.WaitForExit([Math]::Max(30, [int]`$p.timeoutSec) * 1000)) {
    `$timedOut = `$true
    Write-ProbeCheckpoint -Name 'caeses_timeout_stop'
    Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
    `$proc.WaitForExit(10000) | Out-Null
  }
  `$proc.Refresh()
  Write-ProbeCheckpoint -Name ('after_caeses_exit_' + [string]`$proc.ExitCode)
  Write-ProbeSummary -Extra @{ timedOut = `$timedOut; exitCode = if (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null } }
} catch {
  Write-ProbeCheckpoint -Name ('remote_exception_' + `$_.Exception.Message.Replace("`r"," ").Replace("`n"," "))
  if (`$proc -and -not `$proc.HasExited) {
    Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  }
  Write-ProbeSummary -Extra @{ timedOut = `$false; exitCode = 9998 }
  throw
}
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_current_branch_installed_scope_export_probe.ps1" | Out-Null

foreach ($name in @(
  "installed_scope_export_probe_summary.json",
  "installed_scope_export_probe.fsc",
  "caeses_stdout.txt",
  "caeses_stderr.txt",
  "probe_checkpoints.log",
  "propeller.fdb"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "installed_scope_export_probe_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
if ($summary -and $summary.exports) {
  foreach ($export in $summary.exports) {
    if ($export.remotePath -and $export.name -and $export.name -ne "propeller.fdb") {
      Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath ([string]$export.remotePath) -LocalPath (Join-Path $localRunDir ([string]$export.name)) -Optional
    }
  }
}

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
