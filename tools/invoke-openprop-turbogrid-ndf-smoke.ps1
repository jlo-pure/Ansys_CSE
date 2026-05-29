param(
  [string]$CandidateRemoteDir = "C:\Users\ohara\codex_cse_runs\openprop_candidates\openprop_op_0057_20260522_104124",
  [string]$NdfFileName = "op_0057_Ansys.ndf",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "turbogrid_ndf_runs"),
  [string]$RunId = "",
  [string]$VenvPy = "C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\.venv_pyturbogrid_cp310\Scripts\python.exe",
  [string]$FlowPath = "",
  [string]$BladeRow = "",
  [string]$BladeName = "",
  [int]$TimeoutSec = 420,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$repoRoot = Split-Path -Parent $PSScriptRoot
$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxtg = Join-Path $versionRoot "TurboGrid\bin\cfxtg.exe"
$remoteNdf = Join-Path $CandidateRemoteDir $NdfFileName

if (-not $RunId) {
  $candidateLeaf = Split-Path -Leaf $CandidateRemoteDir
  $RunId = "openprop_tg_ndf_${candidateLeaf}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_turbogrid_ndf_smoke") $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$localRunner = Join-Path $repoRoot "tools\run-openprop-turbogrid-ndf-smoke.py"
if (-not (Test-Path -LiteralPath $localRunner)) {
  throw "Runner not found: $localRunner"
}

$preflight = @"
if (-not (Test-Path -LiteralPath '$CandidateRemoteDir')) { throw 'CandidateRemoteDir not found: $CandidateRemoteDir' }
if (-not (Test-Path -LiteralPath '$remoteNdf')) { throw 'NDF not found: $remoteNdf' }
if (-not (Test-Path -LiteralPath '$cfxtg')) { throw 'TurboGrid not found: $cfxtg' }
if (-not (Test-Path -LiteralPath '$VenvPy')) { throw 'PyTurboGrid Python not found: $VenvPy' }
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
"@
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $preflight | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRunner -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  venvPy = $VenvPy
  cfxtg = $cfxtg
  remoteRunDir = $remoteRunDir
  remoteNdf = $remoteNdf
  pyScript = (Join-Path $remoteRunDir "run-openprop-turbogrid-ndf-smoke.py")
  timeoutSec = $TimeoutSec
  flowPath = $FlowPath
  bladeRow = $BladeRow
  bladeName = $BladeName
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'openprop_turbogrid_ndf.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'openprop_turbogrid_ndf.stderr.txt'
`$runSummaryPath = Join-Path `$p.remoteRunDir 'openprop_turbogrid_ndf_run_summary.json'
`$pythonSummaryPath = Join-Path `$p.remoteRunDir 'openprop_turbogrid_ndf_summary.json'
`$archivePath = Join-Path `$p.remoteRunDir 'openprop_turbogrid_ndf_artifacts.zip'
`$args = @(
  `$p.pyScript,
  '--run-dir', `$p.remoteRunDir,
  '--ndf', `$p.remoteNdf,
  '--cfxtg', `$p.cfxtg
)
if (-not [string]::IsNullOrWhiteSpace([string]`$p.flowPath)) { `$args += @('--flowpath', [string]`$p.flowPath) }
if (-not [string]::IsNullOrWhiteSpace([string]`$p.bladeRow)) { `$args += @('--bladerow', [string]`$p.bladeRow) }
if (-not [string]::IsNullOrWhiteSpace([string]`$p.bladeName)) { `$args += @('--bladename', [string]`$p.bladeName) }
function ConvertTo-QuotedArgument([object]`$Value) {
  `$text = [string]`$Value
  return '"' + (`$text -replace '"', '\"') + '"'
}
`$argumentLine = (`$args | ForEach-Object { ConvertTo-QuotedArgument `$_ }) -join ' '
`$start = Get-Date
`$timedOut = `$false
`$exitCode = 0
try {
  `$proc = Start-Process -FilePath `$p.venvPy -ArgumentList `$argumentLine -WorkingDirectory `$p.remoteRunDir -NoNewWindow -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
  if (-not `$proc.WaitForExit([Math]::Max(1, [int]`$p.timeoutSec) * 1000)) {
    `$timedOut = `$true
    try { Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue } catch {}
    `$proc.WaitForExit(10000) | Out-Null
  }
  `$proc.Refresh()
  if (`$timedOut) {
    `$exitCode = 9999
  } elseif (`$null -ne `$proc.ExitCode) {
    `$exitCode = [int]`$proc.ExitCode
  } elseif (Test-Path -LiteralPath `$pythonSummaryPath) {
    try {
      `$pythonSummary = Get-Content -Raw -LiteralPath `$pythonSummaryPath | ConvertFrom-Json
      `$exitCode = if ([bool]`$pythonSummary.success) { 0 } else { 1 }
    } catch {
      `$exitCode = 9998
    }
  } else {
    `$exitCode = 9998
  }
}
catch {
  `$exitCode = 9997
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
`$filesForArchive = @(Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Where-Object { `$_.FullName -ne `$archivePath })
if (`$filesForArchive.Count -gt 0) {
  Compress-Archive -LiteralPath @(`$filesForArchive | ForEach-Object { `$_.FullName }) -DestinationPath `$archivePath -Force
}
[pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  Ndf = `$p.remoteNdf
  Cfxtg = `$p.cfxtg
  Python = `$p.venvPy
  PythonSummary = `$pythonSummaryPath
  PythonSummaryExists = Test-Path -LiteralPath `$pythonSummaryPath
  Archive = `$archivePath
  ArchiveExists = Test-Path -LiteralPath `$archivePath
  Stdout = `$stdout
  Stderr = `$stderr
  Files = Get-ChildItem -LiteralPath `$p.remoteRunDir -File | Select-Object Name,Length,LastWriteTime
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$runSummaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_turbogrid_ndf_smoke.ps1" | Out-Null

foreach ($name in @(
  "openprop_turbogrid_ndf_run_summary.json",
  "openprop_turbogrid_ndf_summary.json",
  "openprop_turbogrid_ndf.stdout.txt",
  "openprop_turbogrid_ndf.stderr.txt",
  "openprop_turbogrid_ndf_artifacts.zip"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "openprop_turbogrid_ndf_run_summary.json"
$summaryPath = Join-Path $localRunDir "openprop_turbogrid_ndf_summary.json"
$runSummary = if (Test-Path -LiteralPath $runSummaryPath) { Get-Content -Raw -LiteralPath $runSummaryPath | ConvertFrom-Json } else { $null }
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    RunSummary = $runSummary
    ImportSummary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($summary) {
  Write-Host "NDF profile-state imported: $($summary.profileStateImported)"
  Write-Host "TurboGrid CAD gate passed: $($summary.cadGatePassed)"
  Write-Host "CAD exists: $($summary.cadExists)"
  Write-Host "State exists: $($summary.stateExists)"
  if ($summary.cadGenerationError) {
    Write-Host "CAD generation error: $($summary.cfxtgErrorLog)"
  }
  Write-Host "Errors: $(@($summary.errors) -join ', ')"
}

if ($runSummary -and [int]$runSummary.ExitCode -ne 0) {
  exit ([int]$runSummary.ExitCode)
}
