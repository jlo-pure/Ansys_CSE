param(
  [string]$PropFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [int]$Samples = 81,
  [double]$PitchDelta = 0.0,
  [double]$PitchP00Y = 0.0,
  [double]$PitchP01Y = 0.0,
  [double]$PitchP02Y = 0.0,
  [int]$TimeoutSec = 180,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($Samples -lt 5) { throw "Samples must be at least 5." }
if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }

$repoRoot = Get-CfdRepoRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_source_curve_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$pitchDeltaSupplied = $PSBoundParameters.ContainsKey("PitchDelta")
$pitchP00YSupplied = $PSBoundParameters.ContainsKey("PitchP00Y")
$pitchP01YSupplied = $PSBoundParameters.ContainsKey("PitchP01Y")
$pitchP02YSupplied = $PSBoundParameters.ContainsKey("PitchP02Y")

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propeller_curve_probe"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$curveSpecs = @(
  [ordered]@{ Name = "pitch"; Path = "|01_blade|functions|pitch|curve" },
  [ordered]@{ Name = "chord"; Path = "|01_blade|functions|chord|curve" },
  [ordered]@{ Name = "rake"; Path = "|01_blade|functions|rake|curve" },
  [ordered]@{ Name = "skew"; Path = "|01_blade|functions|skew|curve" },
  [ordered]@{ Name = "camber"; Path = "|01_blade|functions|camber|shape" },
  [ordered]@{ Name = "thickness"; Path = "|01_blade|functions|thickness|curve" }
)

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  samples = $Samples
  timeoutSec = $TimeoutSec
  curveSpecs = $curveSpecs
  pitchDelta = $PitchDelta
  pitchDeltaSupplied = $pitchDeltaSupplied
  pitchP00Y = $PitchP00Y
  pitchP00YSupplied = $pitchP00YSupplied
  pitchP01Y = $PitchP01Y
  pitchP01YSupplied = $pitchP01YSupplied
  pitchP02Y = $PitchP02Y
  pitchP02YSupplied = $pitchP02YSupplied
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
`$fsc = Join-Path `$p.remoteRunDir 'source_curve_probe.fsc'
`$lines = [System.Collections.Generic.List[string]]::new()
`$lines.Add('openProject("propeller.fdb")')
if ([bool]`$p.pitchDeltaSupplied) {
  `$lines.Add(('|00_parameters|PITCH_DELTA.setValue(' + [string]`$p.pitchDelta + ')'))
}
if ([bool]`$p.pitchP00YSupplied) {
  `$lines.Add(('|01_blade|functions|pitch|auxiliary|p00.setY(' + [string]`$p.pitchP00Y + ')'))
}
if ([bool]`$p.pitchP01YSupplied) {
  `$lines.Add(('|01_blade|functions|pitch|auxiliary|p01.setY(' + [string]`$p.pitchP01Y + ')'))
}
if ([bool]`$p.pitchP02YSupplied) {
  `$lines.Add(('|01_blade|functions|pitch|auxiliary|p02.setY(' + [string]`$p.pitchP02Y + ')'))
}
`$lines.Add('echo("CODEX_PARAM|RADIUS")')
`$lines.Add('|00_parameters|RADIUS.getValue()')
`$lines.Add('echo("CODEX_PARAM|PITCH_DELTA")')
`$lines.Add('|00_parameters|PITCH_DELTA.getValue()')
`$lines.Add('echo("CODEX_PARAM|SKEW_TIP")')
`$lines.Add('|00_parameters|SKEW_TIP.getValue()')
`$lines.Add('echo("CODEX_PARAM|RAKE_TIP")')
`$lines.Add('|00_parameters|RAKE_TIP.getValue()')
`$lines.Add('echo("CODEX_PARAM|TIP_SMOOTHING")')
`$lines.Add('|00_parameters|TIP_SMOOTHING.getValue()')
for (`$i = 0; `$i -lt [int]`$p.samples; `$i++) {
  `$t = if ([int]`$p.samples -eq 1) { 0.0 } else { [double]`$i / ([double]`$p.samples - 1.0) }
  `$tText = `$t.ToString('0.000000', [Globalization.CultureInfo]::InvariantCulture)
  foreach (`$curve in `$p.curveSpecs) {
    `$lines.Add(('echo("CODEX_SAMPLE|' + `$curve.Name + '|' + `$tText + '")'))
    `$lines.Add(([string]`$curve.Path + '.getPos(' + `$tText + ')'))
  }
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
`$commandError = (`$stdoutText -match '\*\*\* ERROR Command Control') -or (`$stdoutText -match 'Could not resolve command')
`$licenseBlocked = (`$stdoutText -match 'Maximum number of simultaneously instances reached')
`$summary = [ordered]@{
  success = -not `$timedOut -and -not `$commandError -and -not `$licenseBlocked
  exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
  timedOut = `$timedOut
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  remoteRunDir = `$p.remoteRunDir
  fsc = `$fsc
  samples = [int]`$p.samples
  commandError = `$commandError
  licenseBlocked = `$licenseBlocked
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 120) -join "`n" } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'source_curve_probe_summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_source_curve_probe.ps1" | Out-Null

foreach ($name in @(
  "source_curve_probe_summary.json",
  "source_curve_probe.fsc",
  "caeses_stdout.txt",
  "caeses_stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$stdoutPath = Join-Path $localRunDir "caeses_stdout.txt"
$sampleCsv = Join-Path $localRunDir "source_curve_samples.csv"
$paramCsv = Join-Path $localRunDir "source_curve_parameters.csv"
$samplesOut = [System.Collections.Generic.List[object]]::new()
$paramsOut = [System.Collections.Generic.List[object]]::new()
$pending = $null
foreach ($line in (Get-Content -LiteralPath $stdoutPath -ErrorAction SilentlyContinue)) {
  if ($line -match '^CODEX_SAMPLE\|([^|]+)\|([0-9.]+)') {
    $pending = [ordered]@{ Kind = "sample"; Function = $Matches[1]; T = [double]$Matches[2] }
    continue
  }
  if ($line -match '^CODEX_PARAM\|(.+)$') {
    $pending = [ordered]@{ Kind = "param"; Name = $Matches[1] }
    continue
  }
  if ($null -eq $pending) { continue }
  if ($pending.Kind -eq "sample" -and $line -match '^\[([-+0-9.eE]+),([-+0-9.eE]+),([-+0-9.eE]+)\]$') {
    $samplesOut.Add([pscustomobject]@{
      function = $pending.Function
      t = $pending.T
      x_r_over_R = [double]$Matches[1]
      y_value = [double]$Matches[2]
      z = [double]$Matches[3]
    }) | Out-Null
    $pending = $null
    continue
  }
  if ($pending.Kind -eq "param" -and $line -match '^[-+0-9.eE]+$') {
    $paramsOut.Add([pscustomobject]@{
      name = $pending.Name
      value = [double]$line
    }) | Out-Null
    $pending = $null
    continue
  }
}

$samplesOut | Export-Csv -LiteralPath $sampleCsv -NoTypeInformation
$paramsOut | Export-Csv -LiteralPath $paramCsv -NoTypeInformation

$summaryPath = Join-Path $localRunDir "source_curve_probe_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    SampleCsv = $sampleCsv
    ParameterCsv = $paramCsv
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
Write-Host "Sample CSV: $sampleCsv"
Write-Host "Parameter CSV: $paramCsv"
if ($summary) { $summary | Format-List }
