param(
  [string]$PropFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb",
  [string]$FdfPath = (Join-Path $PSScriptRoot "GearcaseNoseConeBrep.fdf"),
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [int]$TimeoutSec = 180,
  [switch]$ProductionScopeProbe,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }
if (-not (Test-Path -LiteralPath $FdfPath)) { throw "FDF file not found: $FdfPath" }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_current_branch_fdf_load_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propeller_fdf_probe"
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
  productionScopeProbe = [bool]$ProductionScopeProbe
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

`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
`$summaryPath = Join-Path `$p.remoteRunDir 'fdf_load_probe_summary.json'
`$fsc = Join-Path `$p.remoteRunDir 'fdf_load_probe.fsc'
`$stdout = Join-Path `$p.remoteRunDir 'caeses_stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'caeses_stderr.txt'
`$checkpoint = Join-Path `$p.remoteRunDir 'probe_checkpoints.log'
`$start = Get-Date
`$proc = `$null

function Write-ProbeCheckpoint {
  param([Parameter(Mandatory = `$true)][string]`$Name)
  Add-Content -LiteralPath `$checkpoint -Value ((Get-Date).ToUniversalTime().ToString('o') + ' ' + `$Name) -Encoding ASCII
}

function Write-ProbeSummary {
  param([Parameter(Mandatory = `$true)][hashtable]`$Extra)
  `$stdoutText = Read-SharedText -Path `$stdout
  `$stderrText = Read-SharedText -Path `$stderr
  `$exports = @('gearcase_child.step','gearcase_child.sat','gearcase_production_child.step','gearcase_production_child.sat','propeller.fdb') | ForEach-Object {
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
    openedProject = (`$stdoutText -match 'CODEX_FDF_PROBE\|opened_project')
    wallColorDefined = (`$stdoutText -match 'CODEX_FDF_PROBE\|wall_color_defined')
    createFeatureCommand = (`$stdoutText -match 'CODEX_FDF_PROBE\|create_feature_command')
    featureTypeReadback = (`$stdoutText -match 'CODEX_FDF_PROBE\|feature_type_readback')
    exportedChild = (`$stdoutText -match 'CODEX_FDF_PROBE\|exported_child')
    productionScopeMoved = (`$stdoutText -match 'CODEX_FDF_PROBE\|production_scope_moved')
    productionScopeChildReadback = (`$stdoutText -match 'CODEX_FDF_PROBE\|production_scope_child_readback')
    productionScopeChildExported = (`$stdoutText -match 'CODEX_FDF_PROBE\|production_scope_child_exported')
    savedProject = (`$stdoutText -match 'CODEX_FDF_PROBE\|saved_project')
  }
  `$stepExport = `$exports | Where-Object { `$_.name -eq 'gearcase_child.step' } | Select-Object -First 1
  `$satExport = `$exports | Where-Object { `$_.name -eq 'gearcase_child.sat' } | Select-Object -First 1
  `$productionStepExport = `$exports | Where-Object { `$_.name -eq 'gearcase_production_child.step' } | Select-Object -First 1
  `$productionSatExport = `$exports | Where-Object { `$_.name -eq 'gearcase_production_child.sat' } | Select-Object -First 1
  `$productionScopeOk = if ([bool]`$p.productionScopeProbe) {
    `$markers.productionScopeMoved -and `$markers.productionScopeChildReadback -and `$markers.productionScopeChildExported -and `$productionStepExport.exists -and `$productionSatExport.exists
  } else {
    `$true
  }
  `$summary = [ordered]@{
    status = if ((-not [bool]`$Extra.timedOut) -and (-not `$commandError) -and (-not `$licenseBlocked) -and (-not `$wallColorInvalidDefault) -and `$markers.wallColorDefined -and `$markers.exportedChild -and `$stepExport.exists -and `$satExport.exists -and `$productionScopeOk) { if ([bool]`$p.productionScopeProbe) { 'CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY_PRODUCTION_SCOPE' } else { 'CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY' } } else { 'CURRENT_BRANCH_FDF_LOAD_PROBE_NOT_READY_COPY_ONLY' }
    success = ((-not [bool]`$Extra.timedOut) -and (-not `$commandError) -and (-not `$licenseBlocked) -and (-not `$wallColorInvalidDefault) -and `$markers.wallColorDefined -and `$markers.exportedChild -and `$stepExport.exists -and `$satExport.exists -and `$productionScopeOk)
    copyOnly = `$true
    productionScopeProbe = [bool]`$p.productionScopeProbe
    productionSourceMutated = `$false
    sourceApplyAllowed = `$false
    readyForSourceApply = `$false
    readyForAct = `$false
    readyForMesh = `$false
    readyForDoeRso = `$false
    propFdbRemotePath = `$p.propFdbRemotePath
    copiedProjectPath = (Join-Path `$p.remoteRunDir 'propeller.fdb')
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
    markers = `$markers
    exports = `$exports
    stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 220) -join "`n" } else { "" }
    stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 100) -join "`n" } else { "" }
    checkpointTail = if (Test-Path -LiteralPath `$checkpoint) { (Get-Content -LiteralPath `$checkpoint -Tail 80) -join "`n" } else { "" }
    nextGate = if ([bool]`$p.productionScopeProbe) { 'ask_user_before_active_source_apply_with_production_scope' } else { 'fix_fdf_load_or_feature_syntax_until_copy_probe_exports_gearcase_child' }
    industryDecision = 'Keep CAESES as geometry master. Use a stationary smooth gearcase/nose-cone BRep with separated wall identity; do not proceed to ANSYS meshing until copy-only CAESES export proves a real body.'
  }
  `$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
}

try {
  if (-not (Test-Path -LiteralPath `$p.propFdbRemotePath)) { throw "CAESES FDB not found: `$(`$p.propFdbRemotePath)" }
  if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
  New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
  Copy-Item -LiteralPath `$p.propFdbRemotePath -Destination (Join-Path `$p.remoteRunDir 'propeller.fdb') -Force

  `$fdf = Join-Path `$p.remoteRunDir `$p.fdfFileName
  if (-not (Test-Path -LiteralPath `$fdf)) { throw "Remote FDF not found: `$fdf" }
  `$fdfCommandPath = (`$fdf -replace '\\', '/')
  `$lines = [System.Collections.Generic.List[string]]::new()
  `$lines.Add('openProject("propeller.fdb")')
  `$lines.Add('echo("CODEX_FDF_PROBE|opened_project")')
  `$lines.Add('color gearcase_wall()')
  `$lines.Add('gearcase_wall.setR(80)')
  `$lines.Add('gearcase_wall.setG(220)')
  `$lines.Add('gearcase_wall.setB(120)')
  `$lines.Add('echo("CODEX_FDF_PROBE|wall_color_defined")')
  `$lines.Add('createFeature("' + `$fdfCommandPath + '",false)')
  `$lines.Add('echo("CODEX_FDF_PROBE|create_feature_command")')
  `$lines.Add('f1.getTypeName()')
  `$lines.Add('f1:gearcase_final.getTypeName()')
  `$lines.Add('echo("CODEX_FDF_PROBE|feature_type_readback")')
  `$lines.Add('f1:gearcase_final.exportStep("gearcase_child.step")')
  `$lines.Add('f1:gearcase_final.exportSat("gearcase_child.sat")')
  `$lines.Add('echo("CODEX_FDF_PROBE|exported_child")')
  if ([bool]`$p.productionScopeProbe) {
    `$lines.Add('f1.setName("gearcase")')
    `$lines.Add('gearcase.setScope(|02_solid)')
    `$lines.Add('echo("CODEX_FDF_PROBE|production_scope_moved")')
    `$lines.Add('|02_solid|gearcase.getTypeName()')
    `$lines.Add('|02_solid|gearcase:gearcase_final.getTypeName()')
    `$lines.Add('echo("CODEX_FDF_PROBE|production_scope_child_readback")')
    `$lines.Add('|02_solid|gearcase:gearcase_final.exportStep("gearcase_production_child.step")')
    `$lines.Add('|02_solid|gearcase:gearcase_final.exportSat("gearcase_production_child.sat")')
    `$lines.Add('echo("CODEX_FDF_PROBE|production_scope_child_exported")')
  }
  `$lines.Add('saveProject()')
  `$lines.Add('echo("CODEX_FDF_PROBE|saved_project")')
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

try {
  Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_current_branch_fdf_load_probe.ps1" | Out-Null
} catch {
  $remoteError = $_.Exception.Message
}

foreach ($name in @(
  "fdf_load_probe_summary.json",
  "fdf_load_probe.fsc",
  "GearcaseNoseConeBrep.fdf",
  "caeses_stdout.txt",
  "caeses_stderr.txt",
  "probe_checkpoints.log",
  "gearcase_child.step",
  "gearcase_child.sat",
  "gearcase_production_child.step",
  "gearcase_production_child.sat",
  "propeller.fdb"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

foreach ($name in @("gearcase_child.step", "gearcase_child.sat", "gearcase_production_child.step", "gearcase_production_child.sat")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir (Join-Path "propeller\manual_results\baseline\input" $name)) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "fdf_load_probe_summary.json"
if (-not (Test-Path -LiteralPath $summaryPath)) {
  [ordered]@{
    status = "CURRENT_BRANCH_FDF_LOAD_PROBE_REMOTE_INVOCATION_FAILED"
    success = $false
    copyOnly = $true
    productionSourceMutated = $false
    sourceApplyAllowed = $false
    readyForSourceApply = $false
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
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
    RemoteError = $remoteError
  }
}

Write-Host "Local output dir: $localRunDir"
$summary | Format-List
