param(
  [string]$PropFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [double]$PitchDelta = 0.47855286751601,
  [string]$OutputStepName = "propeller_15x23p_pitch23_direct_curve.step",
  [int]$TimeoutSec = 240,
  [switch]$AllowRunningCaeses,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }
if ($PitchDelta -le 0) { throw "PitchDelta must be positive." }
if ([string]::IsNullOrWhiteSpace($OutputStepName) -or $OutputStepName.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0) {
  throw "OutputStepName must be a valid file name."
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_pitch_delta_inplace_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propeller_batch"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  pitchDelta = $PitchDelta
  outputStepName = $OutputStepName
  timeoutSec = $TimeoutSec
  allowRunningCaeses = [bool]$AllowRunningCaeses
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ('Env:' + `$proxyName) -ErrorAction SilentlyContinue
}
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.propFdbRemotePath)) { throw "CAESES FDB not found: `$(`$p.propFdbRemotePath)" }
if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
`$running = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { `$_.ProcessName -like 'CAESES*' -or `$_.ProcessName -like '*CAESES*' })
if (`$running.Count -gt 0 -and -not [bool]`$p.allowRunningCaeses) {
  `$runningText = (`$running | Select-Object Id, ProcessName, MainWindowTitle | ConvertTo-Json -Compress)
  throw "CAESES appears to be running. Close CAESES before in-place FDB edits. Running processes: `$runningText"
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$projectDir = Split-Path -Parent `$p.propFdbRemotePath
`$stem = [IO.Path]::GetFileNameWithoutExtension(`$p.propFdbRemotePath)
`$backup = Join-Path `$projectDir (`$stem + '.before_pitch_delta_' + (Get-Date -Format 'yyyyMMdd_HHmmss') + '.fdb')
Copy-Item -LiteralPath `$p.propFdbRemotePath -Destination `$backup -Force
`$stepPath = Join-Path `$projectDir ([string]`$p.outputStepName)
`$fsc = Join-Path `$p.remoteRunDir 'apply_pitch_delta_inplace.fsc'
`$propPathFsc = ([string]`$p.propFdbRemotePath) -replace '\\','/'
`$stepPathFsc = ([string]`$stepPath) -replace '\\','/'
`$lines = @(
  ('openProject("' + `$propPathFsc + '")')
  'echo("TAG|target")'
  ('echo("' + `$propPathFsc + '")')
  'echo("TAG|backup")'
  ('echo("' + (([string]`$backup) -replace '\\','/') + '")')
  'echo("TAG|pitch_delta_before")'
  '|00_parameters|PITCH_DELTA.getValue()'
  ('|00_parameters|PITCH_DELTA.setValue(' + [string]`$p.pitchDelta + ')')
  'echo("TAG|pitch_delta_after")'
  '|00_parameters|PITCH_DELTA.getValue()'
  'saveProject()'
  ('|02_solid|final.exportStep("' + `$stepPathFsc + '")')
  'exit()'
)
Set-Content -LiteralPath `$fsc -Value `$lines -Encoding ASCII
`$stdout = Join-Path `$p.remoteRunDir 'apply_stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'apply_stderr.txt'
`$start = Get-Date
`$proc = Start-Process -FilePath `$p.caesesCrtExe -ArgumentList @('-non-interactive', `$fsc) -WorkingDirectory `$projectDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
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
`$summary = [ordered]@{
  success = -not `$timedOut -and -not `$commandError -and (Test-Path -LiteralPath `$stepPath)
  timedOut = `$timedOut
  exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
  commandError = `$commandError
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  targetFdb = `$p.propFdbRemotePath
  backupFdb = `$backup
  pitchDelta = `$p.pitchDelta
  outputStep = `$stepPath
  outputStepExists = Test-Path -LiteralPath `$stepPath
  outputStepBytes = if (Test-Path -LiteralPath `$stepPath) { (Get-Item -LiteralPath `$stepPath).Length } else { 0 }
  fsc = `$fsc
  stdout = `$stdout
  stderr = `$stderr
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 120) -join "`n" } else { "" }
  stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 80) -join "`n" } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'apply_summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_apply_pitch_delta_inplace.ps1" | Out-Null

foreach ($name in @(
  "apply_summary.json",
  "apply_pitch_delta_inplace.fsc",
  "apply_stdout.txt",
  "apply_stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "apply_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
if ($summary -and $summary.outputStep) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath ([string]$summary.outputStep) -LocalPath (Join-Path $localRunDir (Split-Path -Leaf ([string]$summary.outputStep))) -Optional
}

if ($summary -and -not $summary.success) {
  throw "Pitch-delta in-place edit failed. See $summaryPath"
}

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
