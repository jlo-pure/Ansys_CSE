param(
  [string]$PropFdbRemotePath = "C:\caeses\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [double]$Radius = 190.5,
  [int]$BladeCount = 3,
  [double]$RadiusHubNormalized = 0.3,
  [double]$CamberValue = 0.03,
  [double]$ChordAtHub = 0.32,
  [double]$PitchDelta = 0.225918,
  [double]$SkewTip = 0.3,
  [double]$RakeTip = 0.15,
  [double]$BladeRadiusNormalized = 0.0,
  [string]$BladeRadiusObjectPath = "|01_blade|blade",
  [double]$TipParameter = 0.0,
  [double]$TipSmoothing = 0.0,
  [double]$ChordTipP05Y = 0.0,
  [string]$ExportObjectPath = "|02_solid|final",
  [ValidateSet("sat", "step")]
  [string]$ExportFormat = "sat",
  [string]$OutputSatName = "propeller_final.sat",
  [string]$OutputGeometryName = "",
  [int]$TimeoutSec = 240,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_propeller_${ExportFormat}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

if ([string]::IsNullOrWhiteSpace($OutputGeometryName)) {
  if ($ExportFormat -eq "step") {
    $OutputGeometryName = [IO.Path]::ChangeExtension($OutputSatName, ".step")
  }
  else {
    $OutputGeometryName = $OutputSatName
  }
}

$bladeRadiusNormalizedSupplied = $PSBoundParameters.ContainsKey("BladeRadiusNormalized")
$tipParameterSupplied = $PSBoundParameters.ContainsKey("TipParameter")
$tipSmoothingSupplied = $PSBoundParameters.ContainsKey("TipSmoothing")
$chordTipP05YSupplied = $PSBoundParameters.ContainsKey("ChordTipP05Y")

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propeller_batch"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  radius = $Radius
  bladeCount = $BladeCount
  radiusHubNormalized = $RadiusHubNormalized
  camberValue = $CamberValue
  chordAtHub = $ChordAtHub
  pitchDelta = $PitchDelta
  skewTip = $SkewTip
  rakeTip = $RakeTip
  bladeRadiusNormalized = $BladeRadiusNormalized
  bladeRadiusObjectPath = $BladeRadiusObjectPath
  bladeRadiusNormalizedSupplied = $bladeRadiusNormalizedSupplied
  tipParameter = $TipParameter
  tipParameterSupplied = $tipParameterSupplied
  tipSmoothing = $TipSmoothing
  tipSmoothingSupplied = $tipSmoothingSupplied
  chordTipP05Y = $ChordTipP05Y
  chordTipP05YSupplied = $chordTipP05YSupplied
  exportObjectPath = $ExportObjectPath
  exportFormat = $ExportFormat
  outputSatName = $OutputSatName
  outputGeometryName = $OutputGeometryName
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.propFdbRemotePath)) { throw "CAESES FDB not found: `$(`$p.propFdbRemotePath)" }
if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$projectCopy = Join-Path `$p.remoteRunDir 'propeller.fdb'
Copy-Item -LiteralPath `$p.propFdbRemotePath -Destination `$projectCopy -Force
`$fsc = Join-Path `$p.remoteRunDir ('export_propeller_' + `$p.exportFormat + '.fsc')
`$exportCommand = if (`$p.exportFormat -eq 'step') { 'exportStep' } else { 'exportSat' }
if ([string]::IsNullOrWhiteSpace([string]`$p.exportObjectPath) -or ([string]`$p.exportObjectPath).Contains("`n") -or ([string]`$p.exportObjectPath).Contains("`r")) {
  throw "Invalid exportObjectPath: `$(`$p.exportObjectPath)"
}
`$lines = @(
  ('// CAESES Project ' + (`$p.propFdbRemotePath -replace '\\','/'))
  '// CAESES Executable C:/Program Files (x86)/FRIENDSHIP-SYSTEMS/CAESES/bin/win64/CAESES.exe'
  ('// export object path: ' + `$p.exportObjectPath)
  ('// export file name: ' + `$p.outputGeometryName)
  'openProject("propeller.fdb")'
  ('|00_parameters|CAMBER_VALUE.setValue(' + [string]`$p.camberValue + ')')
  ('|00_parameters|RADIUS.setValue(' + [string]`$p.radius + ')')
  ('|00_parameters|NOB.setValue(' + [string]`$p.bladeCount + ')')
  ('|00_parameters|RADIUS_HUB_NORMALIZED.setValue(' + [string]`$p.radiusHubNormalized + ')')
  ('|00_parameters|CHORD_AT_HUB.setValue(' + [string]`$p.chordAtHub + ')')
  ('|00_parameters|PITCH_DELTA.setValue(' + [string]`$p.pitchDelta + ')')
  ('|00_parameters|SKEW_TIP.setValue(' + [string]`$p.skewTip + ')')
  ('|00_parameters|RAKE_TIP.setValue(' + [string]`$p.rakeTip + ')')
)
if ([bool]`$p.bladeRadiusNormalizedSupplied) {
  if ([string]::IsNullOrWhiteSpace([string]`$p.bladeRadiusObjectPath) -or ([string]`$p.bladeRadiusObjectPath).Contains("`n") -or ([string]`$p.bladeRadiusObjectPath).Contains("`r")) {
    throw "Invalid bladeRadiusObjectPath: `$(`$p.bladeRadiusObjectPath)"
  }
  `$lines += ([string]`$p.bladeRadiusObjectPath + '.setradius(' + [string]`$p.bladeRadiusNormalized + ')')
}
if ([bool]`$p.tipParameterSupplied) {
  `$lines += ('|02_solid|tip|TIP_PARAMETER.setValue(' + [string]`$p.tipParameter + ')')
}
if ([bool]`$p.tipSmoothingSupplied) {
  `$lines += ('|00_parameters|TIP_SMOOTHING.setValue(' + [string]`$p.tipSmoothing + ')')
}
if ([bool]`$p.chordTipP05YSupplied) {
  `$lines += ('|01_blade|functions|chord|auxiliary|p05.setY(' + [string]`$p.chordTipP05Y + ')')
}
`$lines += @(
  ([string]`$p.exportObjectPath + '.' + `$exportCommand + '("' + `$p.outputGeometryName + '")')
  'exit()'
)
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
`$geometryPath = Join-Path (Join-Path (Join-Path (Join-Path (Join-Path `$p.remoteRunDir 'propeller') 'manual_results') 'baseline') 'input') `$p.outputGeometryName
`$satPath = if (`$p.exportFormat -eq 'sat') { `$geometryPath } else { "" }
`$stepPath = if (`$p.exportFormat -eq 'step') { `$geometryPath } else { "" }
`$stdoutText = if (Test-Path -LiteralPath `$stdout) { [string](Get-Content -Raw -LiteralPath `$stdout) } else { "" }
`$stderrText = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -Raw -LiteralPath `$stderr) } else { "" }
`$commandError = (`$stdoutText -match '\*\*\* ERROR Command Control') -or (`$stdoutText -match 'Could not resolve command')
`$licenseBlocked = (`$stdoutText -match 'Maximum number of simultaneously instances reached') -or (`$stderrText -match 'Maximum number of simultaneously instances reached')
`$summary = [ordered]@{
  success = (Test-Path -LiteralPath `$geometryPath) -and -not `$timedOut -and -not `$commandError -and -not `$licenseBlocked
  exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
  timedOut = `$timedOut
  commandError = `$commandError
  licenseBlocked = `$licenseBlocked
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  remoteRunDir = `$p.remoteRunDir
  fsc = `$fsc
  fscLineCount = if (Test-Path -LiteralPath `$fsc) { @((Get-Content -LiteralPath `$fsc)).Count } else { 0 }
  exportObjectPath = `$p.exportObjectPath
  exportFormat = `$p.exportFormat
  outputGeometryName = `$p.outputGeometryName
  geometryPath = `$geometryPath
  geometryExists = Test-Path -LiteralPath `$geometryPath
  geometryBytes = if (Test-Path -LiteralPath `$geometryPath) { (Get-Item -LiteralPath `$geometryPath).Length } else { 0 }
  satPath = `$satPath
  satExists = if (`$satPath) { Test-Path -LiteralPath `$satPath } else { `$false }
  satBytes = if (`$satPath -and (Test-Path -LiteralPath `$satPath)) { (Get-Item -LiteralPath `$satPath).Length } else { 0 }
  stepPath = `$stepPath
  stepExists = if (`$stepPath) { Test-Path -LiteralPath `$stepPath } else { `$false }
  stepBytes = if (`$stepPath -and (Test-Path -LiteralPath `$stepPath)) { (Get-Item -LiteralPath `$stepPath).Length } else { 0 }
  parameters = [ordered]@{
    CAMBER_VALUE = `$p.camberValue
    RADIUS = `$p.radius
    NOB = `$p.bladeCount
    RADIUS_HUB_NORMALIZED = `$p.radiusHubNormalized
    CHORD_AT_HUB = `$p.chordAtHub
    PITCH_DELTA = `$p.pitchDelta
    SKEW_TIP = `$p.skewTip
    RAKE_TIP = `$p.rakeTip
    BLADE_RADIUS_NORMALIZED = if ([bool]`$p.bladeRadiusNormalizedSupplied) { `$p.bladeRadiusNormalized } else { `$null }
    BLADE_RADIUS_OBJECT_PATH = if ([bool]`$p.bladeRadiusNormalizedSupplied) { `$p.bladeRadiusObjectPath } else { `$null }
    TIP_PARAMETER = if ([bool]`$p.tipParameterSupplied) { `$p.tipParameter } else { `$null }
    TIP_SMOOTHING = if ([bool]`$p.tipSmoothingSupplied) { `$p.tipSmoothing } else { `$null }
    CHORD_TIP_P05_Y = if ([bool]`$p.chordTipP05YSupplied) { `$p.chordTipP05Y } else { `$null }
    EXPORT_OBJECT_PATH = `$p.exportObjectPath
  }
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 100) -join "`n" } else { "" }
  stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 100) -join "`n" } else { "" }
}
`$summaryPath = Join-Path `$p.remoteRunDir 'caeses_propeller_batch_summary.json'
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_propeller_sat_export.ps1" | Out-Null

foreach ($name in @(
  "caeses_propeller_batch_summary.json",
  "caeses_stdout.txt",
  "caeses_stderr.txt",
  "export_propeller_$ExportFormat.fsc",
  "propeller\manual_results\baseline\input\$OutputGeometryName"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir (Split-Path -Leaf $name)) -Optional
}

$summaryPath = Join-Path $localRunDir "caeses_propeller_batch_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) {
  Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
} else {
  $null
}

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
