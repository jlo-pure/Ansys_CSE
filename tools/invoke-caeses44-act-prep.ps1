param(
  [string]$SourceFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb",
  [string]$TargetProjectRoot = "",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [string]$CamberValue = "0.03",
  [string]$ChordAtHub = "0.32",
  [string]$ChordAtHubLower = "0.40",
  [string]$ChordAtHubUpper = "0.56",
  [string]$PitchDelta = "0.47855286751601",
  [string]$SkewTip = "0.30",
  [string]$RakeTip = "0.15",
  [string]$TipSmoothing = "0.20",
  [string]$TipSmoothingLower = "0.10",
  [string]$TipSmoothingUpper = "0.20",
  [string]$TipParameter = "0.15",
  [int]$TimeoutSec = 240,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }
if (-not $RunId) {
  $RunId = "caeses44_15x23p_act_prep_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}
if ([string]::IsNullOrWhiteSpace($TargetProjectRoot)) {
  $TargetProjectRoot = "C:\ansys_projects\$RunId"
}

$designVariables = @(
  [ordered]@{ Name = "CAMBER_VALUE"; Path = "|00_parameters|CAMBER_VALUE"; Value = $CamberValue; Lower = "0.02"; Upper = "0.04" },
  [ordered]@{ Name = "CHORD_AT_HUB"; Path = "|00_parameters|CHORD_AT_HUB"; Value = $ChordAtHub; Lower = $ChordAtHubLower; Upper = $ChordAtHubUpper },
  [ordered]@{ Name = "PITCH_DELTA"; Path = "|00_parameters|PITCH_DELTA"; Value = $PitchDelta; Lower = "0.45855"; Upper = "0.49855" },
  [ordered]@{ Name = "SKEW_TIP"; Path = "|00_parameters|SKEW_TIP"; Value = $SkewTip; Lower = "0.20"; Upper = "0.40" },
  [ordered]@{ Name = "RAKE_TIP"; Path = "|00_parameters|RAKE_TIP"; Value = $RakeTip; Lower = "0.10"; Upper = "0.22" },
  [ordered]@{ Name = "TIP_SMOOTHING"; Path = "|00_parameters|TIP_SMOOTHING"; Value = $TipSmoothing; Lower = $TipSmoothingLower; Upper = $TipSmoothingUpper }
)

$fixedParameters = @(
  [ordered]@{ Name = "RADIUS"; Path = "|00_parameters|RADIUS"; Value = "190.5" },
  [ordered]@{ Name = "NOB"; Path = "|00_parameters|NOB"; Value = "3" },
  [ordered]@{ Name = "RADIUS_HUB_NORMALIZED"; Path = "|00_parameters|RADIUS_HUB_NORMALIZED"; Value = "0.30" },
  [ordered]@{ Name = "TIP_PARAMETER"; Path = "|02_solid|tip|TIP_PARAMETER"; Value = $TipParameter }
)

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_act_prep"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  sourceFdbRemotePath = $SourceFdbRemotePath
  targetProjectRoot = $TargetProjectRoot
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  timeoutSec = $TimeoutSec
  designVariables = $designVariables
  fixedParameters = $fixedParameters
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ('Env:' + `$proxyName) -ErrorAction SilentlyContinue
}
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.sourceFdbRemotePath)) { throw "Source CAESES FDB not found: `$(`$p.sourceFdbRemotePath)" }
if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
if (Test-Path -LiteralPath `$p.targetProjectRoot) { throw "Target project root already exists: `$(`$p.targetProjectRoot)" }
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path `$p.targetProjectRoot | Out-Null

`$targetFdb = Join-Path `$p.targetProjectRoot 'propeller.fdb'
Copy-Item -LiteralPath `$p.sourceFdbRemotePath -Destination `$targetFdb -Force

`$fsc = Join-Path `$p.targetProjectRoot 'caeses44_15x23p_native_act_prep_apply.fsc'
`$actFsc = Join-Path `$p.targetProjectRoot 'caeses44_15x23p_native_act_bridge.fsc'
`$stdout = Join-Path `$p.remoteRunDir 'caeses_stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'caeses_stderr.txt'
`$summaryPath = Join-Path `$p.remoteRunDir 'act_prep_summary.json'

`$lines = [System.Collections.Generic.List[string]]::new()
`$lines.Add('openProject("propeller.fdb")')
foreach (`$item in @(`$p.fixedParameters)) {
  `$lines.Add(([string]`$item.Path + '.setValue(' + [string]`$item.Value + ')'))
  `$lines.Add(([string]`$item.Path + '.setIsDesignVariable(false)'))
}
foreach (`$item in @(`$p.designVariables)) {
  `$lines.Add(([string]`$item.Path + '.setValue(' + [string]`$item.Value + ')'))
  `$lines.Add(([string]`$item.Path + '.setIsDesignVariable(true)'))
  `$lines.Add(([string]`$item.Path + '.setLowerBound(' + [string]`$item.Lower + ')'))
  `$lines.Add(([string]`$item.Path + '.setUpperBound(' + [string]`$item.Upper + ')'))
}
foreach (`$item in @(`$p.fixedParameters + `$p.designVariables)) {
  `$escaped = ([string]`$item.Name).Replace('"', '\"')
  `$lines.Add(('echo("CODEX_PARAM|' + `$escaped + '|isDesignVariable")'))
  `$lines.Add(([string]`$item.Path + '.isDesignVariable()'))
  `$lines.Add(('echo("CODEX_PARAM|' + `$escaped + '|value")'))
  `$lines.Add(([string]`$item.Path + '.getValue()'))
}
foreach (`$item in @(`$p.designVariables)) {
  `$escaped = ([string]`$item.Name).Replace('"', '\"')
  `$lines.Add(('echo("CODEX_PARAM|' + `$escaped + '|lower")'))
  `$lines.Add(([string]`$item.Path + '.getLowerBound()'))
  `$lines.Add(('echo("CODEX_PARAM|' + `$escaped + '|upper")'))
  `$lines.Add(([string]`$item.Path + '.getUpperBound()'))
}
`$lines.Add('|02_solid|final.exportSat("propeller_final.sat")')
`$lines.Add('|02_solid|final.exportStep("propeller_final.step")')
`$lines.Add('saveProject()')
`$lines.Add('exit()')
Set-Content -LiteralPath `$fsc -Value `$lines -Encoding ASCII

`$actLines = [System.Collections.Generic.List[string]]::new()
`$actProjectPath = (Join-Path `$p.targetProjectRoot 'propeller.fdb') -replace '\\', '/'
`$actLines.Add('// CAESES Project ' + `$actProjectPath)
`$actLines.Add('// CAESES Executable C:/Program Files (x86)/FRIENDSHIP-SYSTEMS/CAESES/bin/win64/CAESES.exe')
`$actLines.Add('// Target: 15 in diameter, 23 in nominal pitch at 0.7R, 3 blades, 4.5 in hub diameter')
`$actLines.Add('// export file name of |02_solid|final: propeller_final.sat')
`$actLines.Add('openProject("propeller.fdb")')
foreach (`$item in @(`$p.fixedParameters + `$p.designVariables)) {
  `$actLines.Add(([string]`$item.Path + '.setValue(' + [string]`$item.Value + ')'))
}
`$actLines.Add('|02_solid|final.exportSat("propeller_final.sat")')
`$actLines.Add('exit()')
Set-Content -LiteralPath `$actFsc -Value `$actLines -Encoding ASCII

`$start = Get-Date
`$proc = Start-Process -FilePath `$p.caesesCrtExe -ArgumentList @('-non-interactive', `$fsc) -WorkingDirectory `$p.targetProjectRoot -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
`$timedOut = `$false
if (-not `$proc.WaitForExit([Math]::Max(60, [int]`$p.timeoutSec) * 1000)) {
  `$timedOut = `$true
  Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  `$proc.WaitForExit(10000) | Out-Null
}
`$proc.Refresh()
`$stdoutText = if (Test-Path -LiteralPath `$stdout) { Get-Content -Raw -LiteralPath `$stdout } else { '' }
`$stderrText = if (Test-Path -LiteralPath `$stderr) { Get-Content -Raw -LiteralPath `$stderr } else { '' }
`$commandError = (`$stdoutText -match '\*\*\* ERROR Command Control') -or (`$stdoutText -match 'Could not resolve command')
`$licenseBlocked = (`$stdoutText -match 'Maximum number of simultaneously instances reached') -or (`$stderrText -match 'Maximum number of simultaneously instances reached')

`$exportInputDir = Join-Path (Join-Path (Join-Path `$p.targetProjectRoot 'propeller') 'manual_results') 'baseline'
`$exportInputDir = Join-Path `$exportInputDir 'input'
`$fileMap = [ordered]@{
  'propeller.fdb' = Join-Path `$p.targetProjectRoot 'propeller.fdb'
  'caeses44_15x23p_native_act_prep_apply.fsc' = Join-Path `$p.targetProjectRoot 'caeses44_15x23p_native_act_prep_apply.fsc'
  'caeses44_15x23p_native_act_bridge.fsc' = Join-Path `$p.targetProjectRoot 'caeses44_15x23p_native_act_bridge.fsc'
  'propeller_final.sat' = Join-Path `$exportInputDir 'propeller_final.sat'
  'propeller_final.step' = Join-Path `$exportInputDir 'propeller_final.step'
}
`$files = @()
foreach (`$name in `$fileMap.Keys) {
  `$path = `$fileMap[`$name]
  `$exists = Test-Path -LiteralPath `$path
  `$files += [ordered]@{
    name = `$name
    path = `$path
    exists = `$exists
    bytes = if (`$exists) { (Get-Item -LiteralPath `$path).Length } else { 0 }
  }
}
`$satOk = [bool](`$files | Where-Object { `$_.name -eq 'propeller_final.sat' -and `$_.exists -and `$_.bytes -gt 0 } | Select-Object -First 1)
`$stepOk = [bool](`$files | Where-Object { `$_.name -eq 'propeller_final.step' -and `$_.exists -and `$_.bytes -gt 0 } | Select-Object -First 1)

`$summary = [ordered]@{
  runId = '$RunId'
  success = (-not `$timedOut) -and (-not `$commandError) -and (-not `$licenseBlocked) -and `$satOk -and `$stepOk
  exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
  timedOut = `$timedOut
  commandError = `$commandError
  licenseBlocked = `$licenseBlocked
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  sourceFdbRemotePath = `$p.sourceFdbRemotePath
  targetProjectRoot = `$p.targetProjectRoot
  remoteRunDir = `$p.remoteRunDir
  designVariables = `$p.designVariables
  fixedParameters = `$p.fixedParameters
  files = `$files
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 220) -join "`n" } else { "" }
  stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 80) -join "`n" } else { "" }
}
`$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_act_prep.ps1" | Out-Null

foreach ($name in @(
  "act_prep_summary.json",
  "caeses_stdout.txt",
  "caeses_stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

foreach ($name in @(
  "propeller.fdb",
  "caeses44_15x23p_native_act_prep_apply.fsc",
  "caeses44_15x23p_native_act_bridge.fsc"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $TargetProjectRoot $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$remoteExportDir = Join-Path (Join-Path (Join-Path (Join-Path $TargetProjectRoot "propeller") "manual_results") "baseline") "input"
foreach ($name in @("propeller_final.sat", "propeller_final.step")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteExportDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "act_prep_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
