param(
  [string]$PropFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb",
  [string]$FdfPath = (Join-Path $PSScriptRoot "GearcaseNoseConeBrep.fdf"),
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [int]$TimeoutSec = 180,
  [int]$PostCaesesQuietWaitSec = 30,
  [string]$RequireSourceLastWriteUtc = "2026-05-30T06:52:00.1368947Z",
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }
if (-not (Test-Path -LiteralPath $FdfPath)) { throw "FDF file not found: $FdfPath" }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_current_branch_apply_fdf_gearcase_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propeller_fdf_apply"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$remoteSetup = "New-Item -ItemType Directory -Force -Path '$($remoteRunDir -replace "'", "''")' | Out-Null"
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remoteSetup | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $FdfPath -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  fdfFileName = (Split-Path -Leaf $FdfPath)
  timeoutSec = $TimeoutSec
  postCaesesQuietWaitSec = $PostCaesesQuietWaitSec
  requireSourceLastWriteUtc = $RequireSourceLastWriteUtc
})

$remoteError = $null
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

function Get-SourceState {
  param([Parameter(Mandatory = `$true)][string]`$FdbPath)
  `$pidPath = [IO.Path]::ChangeExtension(`$FdbPath, '.pid')
  `$fdb = if (Test-Path -LiteralPath `$FdbPath) { Get-Item -LiteralPath `$FdbPath } else { `$null }
  `$pidItem = if (Test-Path -LiteralPath `$pidPath) { Get-Item -LiteralPath `$pidPath } else { `$null }
  `$processes = @(Get-Process -Name 'CAESES*' -ErrorAction SilentlyContinue | ForEach-Object {
    [ordered]@{
      ProcessName = [string]`$_.ProcessName
      Id = [int]`$_.Id
      MainWindowTitle = [string]`$_.MainWindowTitle
    }
  })
  [ordered]@{
    fdbPath = `$FdbPath
    fdbExists = `$null -ne `$fdb
    fdbLength = if (`$fdb) { [int64]`$fdb.Length } else { 0 }
    fdbLastWriteTimeUtc = if (`$fdb) { `$fdb.LastWriteTimeUtc.ToString('o') } else { "" }
    pidPath = `$pidPath
    pidExists = `$null -ne `$pidItem
    caesesProcessCount = @(`$processes).Count
    caesesProcesses = `$processes
  }
}

function Write-ApplyCheckpoint {
  param([Parameter(Mandatory = `$true)][string]`$Name)
  Add-Content -LiteralPath `$checkpoint -Value ((Get-Date).ToUniversalTime().ToString('o') + ' ' + `$Name) -Encoding ASCII
}

function Write-ApplySummary {
  param([Parameter(Mandatory = `$true)][hashtable]`$Extra)
  `$stdoutText = Read-SharedText -Path `$stdout
  `$stderrText = Read-SharedText -Path `$stderr
  `$exports = @('gearcase_child.step','gearcase_child.sat','gearcase_production_child.step','gearcase_production_child.sat','propeller_modified.fdb','active_source_backup.fdb') | ForEach-Object {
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
  `$wallColorInvalidDefault = (`$stdoutText -match 'Invalid default value .*wallColor')
  `$markers = [ordered]@{
    openedCopiedProject = (`$stdoutText -match 'CODEX_FDF_APPLY\|opened_copied_project')
    wallColorDefined = (`$stdoutText -match 'CODEX_FDF_APPLY\|wall_color_defined')
    createFeatureCommand = (`$stdoutText -match 'CODEX_FDF_APPLY\|create_feature_command')
    featureTypeReadback = (`$stdoutText -match 'CODEX_FDF_APPLY\|feature_type_readback')
    exportedChild = (`$stdoutText -match 'CODEX_FDF_APPLY\|exported_child')
    productionScopeMoved = (`$stdoutText -match 'CODEX_FDF_APPLY\|production_scope_moved')
    productionScopeChildReadback = (`$stdoutText -match 'CODEX_FDF_APPLY\|production_scope_child_readback')
    productionScopeChildExported = (`$stdoutText -match 'CODEX_FDF_APPLY\|production_scope_child_exported')
    savedCopiedProject = (`$stdoutText -match 'CODEX_FDF_APPLY\|saved_copied_project')
  }
  `$productionStepExport = `$exports | Where-Object { `$_.name -eq 'gearcase_production_child.step' } | Select-Object -First 1
  `$productionSatExport = `$exports | Where-Object { `$_.name -eq 'gearcase_production_child.sat' } | Select-Object -First 1
  `$modifiedProject = `$exports | Where-Object { `$_.name -eq 'propeller_modified.fdb' } | Select-Object -First 1
  `$backupProject = `$exports | Where-Object { `$_.name -eq 'active_source_backup.fdb' } | Select-Object -First 1
  `$copyValidated = (-not [bool]`$Extra.timedOut) -and (-not `$commandError) -and (-not `$licenseBlocked) -and (-not `$wallColorInvalidDefault) -and `$markers.wallColorDefined -and `$markers.productionScopeMoved -and `$markers.productionScopeChildReadback -and `$markers.productionScopeChildExported -and `$productionStepExport.exists -and `$productionSatExport.exists -and `$modifiedProject.exists
  `$sourceMutated = [bool]`$Extra.sourceMutated
  `$summary = [ordered]@{
    status = if (`$copyValidated -and `$sourceMutated) { 'CURRENT_BRANCH_ACTIVE_FDF_GEARCASE_APPLY_PASS' } elseif (`$copyValidated) { 'CURRENT_BRANCH_ACTIVE_FDF_GEARCASE_APPLY_READY_NOT_MUTATED' } else { 'CURRENT_BRANCH_ACTIVE_FDF_GEARCASE_APPLY_BLOCKED' }
    success = (`$copyValidated -and `$sourceMutated)
    copyValidated = [bool]`$copyValidated
    productionSourceMutated = `$sourceMutated
    sourceApplyAllowed = `$true
    readyForAct = `$false
    readyForMesh = `$false
    readyForDoeRso = `$false
    propFdbRemotePath = `$p.propFdbRemotePath
    backupRemotePath = [string]`$Extra.backupRemotePath
    copiedProjectPath = (Join-Path `$p.remoteRunDir 'propeller.fdb')
    modifiedProjectPath = (Join-Path `$p.remoteRunDir 'propeller_modified.fdb')
    remoteRunDir = `$p.remoteRunDir
    fdfFileName = `$p.fdfFileName
    fsc = `$fsc
    timeoutSec = [int]`$p.timeoutSec
    durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
    timedOut = [bool]`$Extra.timedOut
    exitCode = `$Extra.exitCode
    commandError = [bool]`$commandError
    licenseBlocked = [bool]`$licenseBlocked
    wallColorInvalidDefault = [bool]`$wallColorInvalidDefault
    beforeSourceState = `$Extra.beforeSourceState
    preReplaceSourceState = `$Extra.preReplaceSourceState
    afterSourceState = `$Extra.afterSourceState
    replaceGuardPassed = [bool]`$Extra.replaceGuardPassed
    replaceBlockedReason = [string]`$Extra.replaceBlockedReason
    markers = `$markers
    exports = `$exports
    rootFeaturePath = '|02_solid|gearcase'
    requiredObjectPath = '|02_solid|gearcase:gearcase_final'
    requiredWallName = 'gearcase_wall'
    stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 220) -join "`n" } else { "" }
    stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 100) -join "`n" } else { "" }
    checkpointTail = if (Test-Path -LiteralPath `$checkpoint) { (Get-Content -LiteralPath `$checkpoint -Tail 100) -join "`n" } else { "" }
    nextGate = if (`$sourceMutated) { 'run_current_branch_postgearcase_pipeline_probe' } else { 'inspect_apply_summary_before_retry' }
    industryDecision = 'Active source apply uses a validated copied project, then replaces the source only after CAESES is closed, the source timestamp is unchanged from preflight, and the production-scope STEP/SAT exports exist. The smooth gearcase remains a stationary gearcase_wall body, separate from prop shaft-torque surfaces.'
  }
  `$summary | ConvertTo-Json -Depth 14 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
}

`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
`$summaryPath = Join-Path `$p.remoteRunDir 'active_fdf_gearcase_apply_summary.json'
`$fsc = Join-Path `$p.remoteRunDir 'active_fdf_gearcase_apply.fsc'
`$stdout = Join-Path `$p.remoteRunDir 'caeses_stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'caeses_stderr.txt'
`$checkpoint = Join-Path `$p.remoteRunDir 'apply_checkpoints.log'
`$start = Get-Date
`$proc = `$null

try {
  if (-not (Test-Path -LiteralPath `$p.propFdbRemotePath)) { throw "CAESES FDB not found: `$(`$p.propFdbRemotePath)" }
  if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
  New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
  `$beforeSourceState = Get-SourceState -FdbPath `$p.propFdbRemotePath
  if (-not [bool]`$beforeSourceState.fdbExists) { throw "Source FDB missing before apply." }
  if ([bool]`$beforeSourceState.pidExists) { throw "Source PID exists before apply: `$(`$beforeSourceState.pidPath)" }
  if ([int]`$beforeSourceState.caesesProcessCount -gt 0) { throw "CAESES process is open before apply." }
  if (-not [string]::IsNullOrWhiteSpace([string]`$p.requireSourceLastWriteUtc) -and [string]`$beforeSourceState.fdbLastWriteTimeUtc -ne [string]`$p.requireSourceLastWriteUtc) {
    throw "Source timestamp changed before apply. Expected `$(`$p.requireSourceLastWriteUtc), got `$(`$beforeSourceState.fdbLastWriteTimeUtc)."
  }

  Copy-Item -LiteralPath `$p.propFdbRemotePath -Destination (Join-Path `$p.remoteRunDir 'propeller.fdb') -Force
  `$fdf = Join-Path `$p.remoteRunDir `$p.fdfFileName
  if (-not (Test-Path -LiteralPath `$fdf)) { throw "Remote FDF not found: `$fdf" }
  `$fdfCommandPath = (`$fdf -replace '\\', '/')
  `$lines = [System.Collections.Generic.List[string]]::new()
  `$lines.Add('openProject("propeller.fdb")')
  `$lines.Add('echo("CODEX_FDF_APPLY|opened_copied_project")')
  `$lines.Add('color gearcase_wall()')
  `$lines.Add('gearcase_wall.setR(80)')
  `$lines.Add('gearcase_wall.setG(220)')
  `$lines.Add('gearcase_wall.setB(120)')
  `$lines.Add('echo("CODEX_FDF_APPLY|wall_color_defined")')
  `$lines.Add('createFeature("' + `$fdfCommandPath + '",false)')
  `$lines.Add('echo("CODEX_FDF_APPLY|create_feature_command")')
  `$lines.Add('f1.getTypeName()')
  `$lines.Add('f1:gearcase_final.getTypeName()')
  `$lines.Add('echo("CODEX_FDF_APPLY|feature_type_readback")')
  `$lines.Add('f1:gearcase_final.exportStep("gearcase_child.step")')
  `$lines.Add('f1:gearcase_final.exportSat("gearcase_child.sat")')
  `$lines.Add('echo("CODEX_FDF_APPLY|exported_child")')
  `$lines.Add('f1.setName("gearcase")')
  `$lines.Add('gearcase.setScope(|02_solid)')
  `$lines.Add('echo("CODEX_FDF_APPLY|production_scope_moved")')
  `$lines.Add('|02_solid|gearcase.getTypeName()')
  `$lines.Add('|02_solid|gearcase:gearcase_final.getTypeName()')
  `$lines.Add('echo("CODEX_FDF_APPLY|production_scope_child_readback")')
  `$lines.Add('|02_solid|gearcase:gearcase_final.exportStep("gearcase_production_child.step")')
  `$lines.Add('|02_solid|gearcase:gearcase_final.exportSat("gearcase_production_child.sat")')
  `$lines.Add('echo("CODEX_FDF_APPLY|production_scope_child_exported")')
  `$lines.Add('saveProject()')
  `$lines.Add('echo("CODEX_FDF_APPLY|saved_copied_project")')
  `$lines.Add('exit()')
  Set-Content -LiteralPath `$fsc -Value `$lines -Encoding ASCII

  Write-ApplyCheckpoint -Name 'before_caeses_start'
  `$proc = Start-Process -FilePath `$p.caesesCrtExe -ArgumentList @('-non-interactive', `$fsc) -WorkingDirectory `$p.remoteRunDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
  Write-ApplyCheckpoint -Name ('after_caeses_start_pid_' + [string]`$proc.Id)
  `$timedOut = `$false
  if (-not `$proc.WaitForExit([Math]::Max(30, [int]`$p.timeoutSec) * 1000)) {
    `$timedOut = `$true
    Write-ApplyCheckpoint -Name 'caeses_timeout_stop'
    Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
    `$proc.WaitForExit(10000) | Out-Null
  }
  `$proc.Refresh()
  Write-ApplyCheckpoint -Name ('after_caeses_exit_' + [string]`$proc.ExitCode)

  Copy-Item -LiteralPath (Join-Path `$p.remoteRunDir 'propeller.fdb') -Destination (Join-Path `$p.remoteRunDir 'propeller_modified.fdb') -Force
  `$preSummaryExtra = @{
    timedOut = `$timedOut
    exitCode = if (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
    sourceMutated = `$false
    beforeSourceState = `$beforeSourceState
    preReplaceSourceState = `$null
    afterSourceState = `$null
    replaceGuardPassed = `$false
    replaceBlockedReason = ''
    backupRemotePath = ''
  }
  Write-ApplySummary -Extra `$preSummaryExtra
  `$summaryForDecision = Get-Content -Raw -LiteralPath `$summaryPath | ConvertFrom-Json
  `$sourceMutated = `$false
  `$backupRemotePath = ''
  `$replaceGuardPassed = `$false
  `$replaceBlockedReason = ''
  `$quietDeadline = (Get-Date).AddSeconds([Math]::Max(0, [int]`$p.postCaesesQuietWaitSec))
  do {
    `$quietState = Get-SourceState -FdbPath `$p.propFdbRemotePath
    if ([int]`$quietState.caesesProcessCount -eq 0) { break }
    Start-Sleep -Seconds 1
  } while ((Get-Date) -lt `$quietDeadline)
  `$preReplaceSourceState = Get-SourceState -FdbPath `$p.propFdbRemotePath
  if (-not [bool]`$summaryForDecision.copyValidated) {
    `$replaceBlockedReason = 'copy_validation_failed'
  } elseif ([bool]`$preReplaceSourceState.pidExists) {
    `$replaceBlockedReason = 'pid_file_present_before_replace'
  } elseif ([int]`$preReplaceSourceState.caesesProcessCount -gt 0) {
    `$replaceBlockedReason = 'caeses_process_open_before_replace'
  } elseif ([string]`$preReplaceSourceState.fdbLastWriteTimeUtc -ne [string]`$beforeSourceState.fdbLastWriteTimeUtc) {
    `$replaceBlockedReason = 'source_timestamp_changed_before_replace'
  } else {
    `$replaceGuardPassed = `$true
    `$sourceDir = Split-Path -Parent `$p.propFdbRemotePath
    `$backupRemotePath = Join-Path `$sourceDir ('propeller.codex_pre_gearcase_apply_' + `$env:COMPUTERNAME + '_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.fdb')
    Copy-Item -LiteralPath `$p.propFdbRemotePath -Destination `$backupRemotePath -Force
    Copy-Item -LiteralPath (Join-Path `$p.remoteRunDir 'propeller_modified.fdb') -Destination `$p.propFdbRemotePath -Force
    Copy-Item -LiteralPath `$backupRemotePath -Destination (Join-Path `$p.remoteRunDir 'active_source_backup.fdb') -Force
    `$sourceMutated = `$true
  }
  `$afterSourceState = Get-SourceState -FdbPath `$p.propFdbRemotePath
  Write-ApplySummary -Extra @{
    timedOut = `$timedOut
    exitCode = if (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
    sourceMutated = `$sourceMutated
    beforeSourceState = `$beforeSourceState
    preReplaceSourceState = `$preReplaceSourceState
    afterSourceState = `$afterSourceState
    replaceGuardPassed = `$replaceGuardPassed
    replaceBlockedReason = `$replaceBlockedReason
    backupRemotePath = `$backupRemotePath
  }
} catch {
  Write-ApplyCheckpoint -Name ('remote_exception_' + `$_.Exception.Message.Replace("`r"," ").Replace("`n"," "))
  if (`$proc -and -not `$proc.HasExited) {
    Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  }
  `$fallbackState = Get-SourceState -FdbPath `$p.propFdbRemotePath
  Write-ApplySummary -Extra @{
    timedOut = `$false
    exitCode = 9998
    sourceMutated = `$false
    beforeSourceState = `$fallbackState
    preReplaceSourceState = `$fallbackState
    afterSourceState = `$fallbackState
    replaceGuardPassed = `$false
    replaceBlockedReason = ('remote_exception: ' + `$_.Exception.Message)
    backupRemotePath = ''
  }
  throw
}
"@

try {
  Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_current_branch_apply_fdf_gearcase.ps1" | Out-Null
} catch {
  $remoteError = $_.Exception.Message
}

foreach ($name in @(
  "active_fdf_gearcase_apply_summary.json",
  "active_fdf_gearcase_apply.fsc",
  "GearcaseNoseConeBrep.fdf",
  "caeses_stdout.txt",
  "caeses_stderr.txt",
  "apply_checkpoints.log",
  "propeller_modified.fdb",
  "active_source_backup.fdb"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

foreach ($name in @("gearcase_child.step", "gearcase_child.sat", "gearcase_production_child.step", "gearcase_production_child.sat")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir (Join-Path "propeller\manual_results\baseline\input" $name)) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "active_fdf_gearcase_apply_summary.json"
if (-not (Test-Path -LiteralPath $summaryPath)) {
  [ordered]@{
    status = "CURRENT_BRANCH_ACTIVE_FDF_GEARCASE_APPLY_REMOTE_INVOCATION_FAILED"
    success = $false
    copyValidated = $false
    productionSourceMutated = $false
    sourceApplyAllowed = $true
    readyForAct = $false
    readyForMesh = $false
    readyForDoeRso = $false
    propFdbRemotePath = $PropFdbRemotePath
    remoteRunDir = $remoteRunDir
    localRunDir = $localRunDir
    remoteError = $remoteError
    nextGate = "inspect_remote_invocation_failure_before_retry"
  } | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $summaryPath -Encoding ASCII
}

$summary = Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
if ($PassThru) {
  return [pscustomObject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
    RemoteError = $remoteError
  }
}

Write-Host "Local output dir: $localRunDir"
$summary | Format-List
