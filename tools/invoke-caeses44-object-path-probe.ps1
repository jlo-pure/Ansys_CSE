param(
  [string]$PropFdbRemotePath = "C:\caeses\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [string[]]$CandidateObjectPath = @(
    "|02_solid|gearcase:gearcase_final",
    "|02_solid|gearcase:gearcase_solid",
    "|02_solid|gearcase_final",
    "|02_solid|gearcase|gearcase_final",
    "|02_solid|gearcase_solid",
    "|02_solid|gearcase|gearcase_solid",
    "|02_solid|gearcase",
    "|02_solid|gearcase|nose_surface",
    "|02_solid|nosecone",
    "|02_solid|nose_cone",
    "|02_solid|hub|gearcase",
    "|02_solid|hub|nosecone",
    "|02_solid|hub",
    "|02_solid|final"
  ),
  [ValidateSet("step", "sat")]
  [string]$ExportFormat = "step",
  [string]$OutputGeometryPrefix = "caeses_object_probe",
  [int]$TimeoutSec = 240,
  [int]$RemoteRunnerTimeoutSec = 0,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function ConvertTo-SafeFileStem {
  param([Parameter(Mandatory = $true)][string]$Value)
  $stem = ($Value -replace '^[|]+', '' -replace '[^A-Za-z0-9]+', '_').Trim('_')
  if ([string]::IsNullOrWhiteSpace($stem)) { $stem = "object" }
  if ($stem.Length -gt 80) { $stem = $stem.Substring(0, 80) }
  return $stem
}

function ConvertTo-SingleQuotedPowerShellLiteral {
  param([Parameter(Mandatory = $true)][string]$Value)
  return "'" + ($Value -replace "'", "''") + "'"
}

function Invoke-CfdRemotePowerShellFileDetached {
  param(
    [Parameter(Mandatory=$true)][string]$SshHost,
    [Parameter(Mandatory=$true)][string]$Script,
    [Parameter(Mandatory=$true)][string]$RemoteDirectory,
    [Parameter(Mandatory=$true)][string]$ScriptName,
    [Parameter(Mandatory=$true)][string]$CompletionPath,
    [int]$TimeoutSec = 300
  )
  $localTempDir = Join-Path ([IO.Path]::GetTempPath()) ("codex-remote-detached-" + [guid]::NewGuid().ToString("N"))
  $localScript = Join-Path $localTempDir $ScriptName
  $wrapped = @"
`$ProgressPreference = 'SilentlyContinue'
`$ErrorActionPreference = 'Stop'
$Script
"@
  try {
    New-Item -ItemType Directory -Force -Path $localTempDir | Out-Null
    Set-Content -LiteralPath $localScript -Value $wrapped -Encoding UTF8
    Invoke-CfdRemotePowerShell -SshHost $SshHost -Script "New-Item -ItemType Directory -Force -Path '$(($RemoteDirectory -replace "'", "''"))' | Out-Null" | Out-Null
    Copy-CfdToRemote -SshHost $SshHost -LocalPath $localScript -RemoteDirectory $RemoteDirectory
    $remoteScript = Join-Path $RemoteDirectory $ScriptName
    $pidPath = Join-Path $RemoteDirectory "probe_runner.pid.json"
    $launcherStatusPath = Join-Path $RemoteDirectory "probe_runner_launcher.json"
    $remoteScriptLiteral = ConvertTo-SingleQuotedPowerShellLiteral -Value $remoteScript
    $remoteDirLiteral = ConvertTo-SingleQuotedPowerShellLiteral -Value $RemoteDirectory
    $pidPathLiteral = ConvertTo-SingleQuotedPowerShellLiteral -Value $pidPath
    $launcherStatusLiteral = ConvertTo-SingleQuotedPowerShellLiteral -Value $launcherStatusPath
    $launchScript = @"
`$runner = Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$remoteScriptLiteral) -WorkingDirectory $remoteDirLiteral -WindowStyle Hidden -PassThru
`$payload = [pscustomobject]@{
  pid = [int]`$runner.Id
  startedUtc = (Get-Date).ToUniversalTime().ToString('o')
  remoteScript = $remoteScriptLiteral
  remoteDirectory = $remoteDirLiteral
}
`$payload | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $pidPathLiteral -Encoding ASCII
`$payload | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $launcherStatusLiteral -Encoding ASCII
`$payload | ConvertTo-Json -Depth 5
"@
    $launcherJson = (Invoke-CfdRemotePowerShell -SshHost $SshHost -Script $launchScript) -join "`n"
    $deadline = (Get-Date).AddSeconds([Math]::Max(30, $TimeoutSec))
    $lastStatus = $null
    $timedOut = $false
    $completionLiteral = ConvertTo-SingleQuotedPowerShellLiteral -Value $CompletionPath
    $checkpointLiteral = ConvertTo-SingleQuotedPowerShellLiteral -Value (Join-Path $RemoteDirectory "probe_checkpoints.log")
    while ($true) {
      $statusScript = @"
`$pidPath = $pidPathLiteral
`$completionPath = $completionLiteral
`$checkpointPath = $checkpointLiteral
`$pidInfo = if (Test-Path -LiteralPath `$pidPath) { Get-Content -Raw -LiteralPath `$pidPath | ConvertFrom-Json } else { `$null }
`$runnerPid = if (`$pidInfo -and `$pidInfo.pid) { [int]`$pidInfo.pid } else { 0 }
`$runnerAlive = if (`$runnerPid -gt 0) { `$null -ne (Get-Process -Id `$runnerPid -ErrorAction SilentlyContinue) } else { `$false }
`$completionExists = Test-Path -LiteralPath `$completionPath
`$checkpointTail = if (Test-Path -LiteralPath `$checkpointPath) { ((Get-Content -LiteralPath `$checkpointPath -Tail 20) -join "`n") } else { "" }
[pscustomobject]@{
  runnerPid = `$runnerPid
  runnerAlive = [bool]`$runnerAlive
  completionExists = [bool]`$completionExists
  checkpointTail = `$checkpointTail
} | ConvertTo-Json -Depth 5
"@
      $statusJson = (Invoke-CfdRemotePowerShell -SshHost $SshHost -Script $statusScript) -join "`n"
      $lastStatus = $statusJson | ConvertFrom-Json
      if ([bool]$lastStatus.completionExists -or -not [bool]$lastStatus.runnerAlive) { break }
      if ((Get-Date) -ge $deadline) {
        $timedOut = $true
        break
      }
      Start-Sleep -Seconds 2
    }
    if ($timedOut -and $lastStatus -and [int]$lastStatus.runnerPid -gt 0) {
      $killScript = @"
`$runnerPid = $([int]$lastStatus.runnerPid)
`$children = @(Get-CimInstance Win32_Process | Where-Object { `$_.ParentProcessId -eq `$runnerPid -and `$_.Name -in @('CAESES_crt.exe','CAESES.exe','powershell.exe') })
foreach (`$child in `$children) {
  Stop-Process -Id ([int]`$child.ProcessId) -Force -ErrorAction SilentlyContinue
}
Stop-Process -Id `$runnerPid -Force -ErrorAction SilentlyContinue
[pscustomobject]@{
  runnerPid = `$runnerPid
  killedChildPids = @(`$children | ForEach-Object { [int]`$_.ProcessId })
  killedUtc = (Get-Date).ToUniversalTime().ToString('o')
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $(ConvertTo-SingleQuotedPowerShellLiteral -Value (Join-Path $RemoteDirectory "probe_runner_kill.json")) -Encoding ASCII
"@
      Invoke-CfdRemotePowerShell -SshHost $SshHost -Script $killScript | Out-Null
    }
    return [pscustomobject]@{
      timedOut = $timedOut
      launcher = if ($launcherJson) { $launcherJson | ConvertFrom-Json } else { $null }
      lastStatus = $lastStatus
      pidPath = $pidPath
      launcherStatusPath = $launcherStatusPath
    }
  }
  finally {
    Remove-Item -LiteralPath $localTempDir -Recurse -Force -ErrorAction SilentlyContinue
  }
}

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }
if ($CandidateObjectPath.Count -eq 0) { throw "At least one CandidateObjectPath is required." }
if ([string]::IsNullOrWhiteSpace($OutputGeometryPrefix) -or $OutputGeometryPrefix.Contains("`n") -or $OutputGeometryPrefix.Contains("`r")) {
  throw "Invalid OutputGeometryPrefix: $OutputGeometryPrefix"
}
if ($RemoteRunnerTimeoutSec -le 0) { $RemoteRunnerTimeoutSec = [Math]::Max(120, $TimeoutSec + 90) }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_object_path_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$candidateSpecs = [System.Collections.Generic.List[object]]::new()
$seenFileStems = @{}
$index = 0
foreach ($path in @($CandidateObjectPath)) {
  if ([string]::IsNullOrWhiteSpace([string]$path) -or ([string]$path).Contains("`n") -or ([string]$path).Contains("`r") -or ([string]$path).Contains('"')) {
    throw "Invalid CandidateObjectPath entry: $path"
  }
  $index += 1
  $stem = ConvertTo-SafeFileStem -Value ([string]$path)
  if ($seenFileStems.ContainsKey($stem)) {
    $stem = "${stem}_${index}"
  }
  $seenFileStems[$stem] = $true
  $candidateSpecs.Add([ordered]@{
    index = $index
    objectPath = [string]$path
    fileName = "${OutputGeometryPrefix}_${index}_${stem}.${ExportFormat}"
  }) | Out-Null
}

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_object_path_probe"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
$localExportDir = Join-Path $localRunDir "exports"
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
New-Item -ItemType Directory -Force -Path $localExportDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  caesesCrtExe = $CaesesCrtExe
  remoteRunDir = $remoteRunDir
  candidates = @($candidateSpecs)
  exportFormat = $ExportFormat
  outputGeometryPrefix = $OutputGeometryPrefix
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
`$exportCommand = if (`$p.exportFormat -eq 'step') { 'exportStep' } else { 'exportSat' }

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
  `$line = (Get-Date).ToUniversalTime().ToString('o') + ' ' + `$Name
  Add-Content -LiteralPath (Join-Path `$p.remoteRunDir 'probe_checkpoints.log') -Value `$line -Encoding ASCII
}

function Invoke-CaesesFsc {
  param(
    [Parameter(Mandatory = `$true)][string]`$FscPath,
    [Parameter(Mandatory = `$true)][string]`$StdoutName,
    [Parameter(Mandatory = `$true)][string]`$StderrName
  )
  `$stdoutPath = Join-Path `$p.remoteRunDir `$StdoutName
  `$stderrPath = Join-Path `$p.remoteRunDir `$StderrName
  `$start = Get-Date
  Write-ProbeCheckpoint -Name ('before_start_' + [IO.Path]::GetFileNameWithoutExtension(`$FscPath))
  `$proc = Start-Process -FilePath `$p.caesesCrtExe -ArgumentList @('-non-interactive', `$FscPath) -WorkingDirectory `$p.remoteRunDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdoutPath -RedirectStandardError `$stderrPath
  Write-ProbeCheckpoint -Name ('after_start_' + [string]`$proc.Id)
  `$timedOut = `$false
  `$finishedByReady = `$false
  `$forcedAfterReady = `$false
  `$exitCode = `$null
  `$waitMs = [Math]::Max(30000, [int]`$p.timeoutSec * 1000)
  `$exited = `$false
  try {
    `$exited = [bool]`$proc.WaitForExit(`$waitMs)
  } catch {
    `$exited = `$false
  }
  Write-ProbeCheckpoint -Name ('after_wait_exited_' + [string]`$exited)
  if (-not `$exited) {
    try {
      [System.Diagnostics.Process]::GetProcessById([int]`$proc.Id).Kill()
      `$proc.WaitForExit(2000) | Out-Null
      `$forcedAfterReady = `$true
    } catch {
    }
  }
  Write-ProbeCheckpoint -Name 'before_read_stdout'
  `$stdoutText = Read-SharedText -Path `$stdoutPath
  `$stderrText = Read-SharedText -Path `$stderrPath
  Write-ProbeCheckpoint -Name 'after_read_stdout'
  `$finishedByReady = `$stdoutText -match "(?m)^ready\s*$"
  if (`$finishedByReady) {
    `$timedOut = `$false
    `$exitCode = 0
  } elseif (-not `$exited) {
    `$timedOut = `$true
    `$exitCode = 9999
  } else {
    try { `$exitCode = `$proc.ExitCode } catch { `$exitCode = `$null }
  }
  return [ordered]@{
    stdoutPath = `$stdoutPath
    stderrPath = `$stderrPath
    stdoutText = `$stdoutText
    stderrText = `$stderrText
    timedOut = `$timedOut
    finishedByReady = `$finishedByReady
    forcedAfterReady = `$forcedAfterReady
    exitCode = `$exitCode
    durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  }
}

`$inventoryFsc = Join-Path `$p.remoteRunDir 'object_path_inventory.fsc'
`$inventoryLines = @(
  '// CAESES object path inventory generated by Codex'
  ('// source project: ' + (`$p.propFdbRemotePath -replace '\\','/'))
  'openProject("propeller.fdb")'
  'echo("CODEX_INVENTORY|final_type")'
  '|02_solid|final.getTypeName()'
  'echo("CODEX_INVENTORY|final_suppliers")'
  '|02_solid|final.getSuppliers(true)'
  'echo("ready")'
  'exit()'
)
Set-Content -LiteralPath `$inventoryFsc -Value `$inventoryLines -Encoding ASCII
`$inventoryRun = Invoke-CaesesFsc -FscPath `$inventoryFsc -StdoutName 'caeses_inventory_stdout.txt' -StderrName 'caeses_inventory_stderr.txt'
Write-ProbeCheckpoint -Name 'after_inventory_run'

`$discoveredPathSet = @{}
foreach (`$match in [regex]::Matches([string]`$inventoryRun.stdoutText, '\|[A-Za-z0-9_]+(?:\|[A-Za-z0-9_]+)*')) {
  `$discoveredPathSet[[string]`$match.Value] = `$true
}
`$discoveredPathSet['|02_solid|final'] = `$true
Write-ProbeCheckpoint -Name ('after_inventory_parse_' + [string]`$discoveredPathSet.Count)

`$actualCandidates = @()
`$candidateResults = @()
foreach (`$candidate in @(`$p.candidates)) {
  `$objectPath = [string]`$candidate.objectPath
  if ([string]::IsNullOrWhiteSpace(`$objectPath) -or `$objectPath.IndexOf([char]10) -ge 0 -or `$objectPath.IndexOf([char]13) -ge 0 -or `$objectPath.Contains('"')) {
    throw "Invalid candidate object path: `$objectPath"
  }
  `$exactDiscovered = `$discoveredPathSet.ContainsKey(`$objectPath)
  `$scopeDiscovered = `$false
  foreach (`$key in `$discoveredPathSet.Keys) {
    if ([string]`$key -like (`$objectPath + '|*')) {
      `$scopeDiscovered = `$true
      break
    }
  }
  `$isActual = `$exactDiscovered -or `$scopeDiscovered
  if (`$isActual) { `$actualCandidates += `$candidate }
  `$candidateResults += [pscustomobject][ordered]@{
    index = [int]`$candidate.index
    objectPath = `$objectPath
    fileName = [string]`$candidate.fileName
    discoveredExact = `$exactDiscovered
    discoveredScope = `$scopeDiscovered
    selectedForExport = `$isActual
    selectionMode = if (`$isActual) { 'inventory' } else { 'not_selected' }
    directProbeAttempted = `$false
    directProbeCommandError = `$false
    directProbeTimedOut = `$false
    directProbeFinishedByReady = `$false
    directProbeForcedAfterReady = `$false
    geometryPath = `$null
    geometryExists = `$false
    geometryBytes = 0
  }
}

`$inputDir = Join-Path `$p.remoteRunDir 'propeller\manual_results\baseline\input'

`$exportFsc = Join-Path `$p.remoteRunDir 'object_path_probe.fsc'
`$exportLines = [System.Collections.Generic.List[string]]::new()
`$exportLines.Add('// CAESES object path export generated by Codex')
`$exportLines.Add(('// source project: ' + (`$p.propFdbRemotePath -replace '\\','/')))
`$exportLines.Add(('// export format: ' + `$p.exportFormat))
`$exportLines.Add('openProject("propeller.fdb")')
foreach (`$candidate in @(`$actualCandidates)) {
  `$objectPath = [string]`$candidate.objectPath
  `$fileName = [string]`$candidate.fileName
  `$exportLines.Add(('echo("CODEX_EXPORT|' + [string]`$candidate.index + '|' + `$objectPath + '")'))
  `$exportLines.Add((`$objectPath + '.getTypeName()'))
  `$exportLines.Add((`$objectPath + '.' + `$exportCommand + '("' + `$fileName + '")'))
}
`$exportLines.Add('echo("ready")')
`$exportLines.Add('exit()')
Set-Content -LiteralPath `$exportFsc -Value `$exportLines -Encoding ASCII
Write-ProbeCheckpoint -Name ('after_export_fsc_' + [string]@(`$actualCandidates).Count)

`$exportRun = [ordered]@{
  stdoutPath = Join-Path `$p.remoteRunDir 'caeses_stdout.txt'
  stderrPath = Join-Path `$p.remoteRunDir 'caeses_stderr.txt'
  stdoutText = ''
  stderrText = ''
  timedOut = `$false
  exitCode = `$null
  durationSec = 0.0
}
if (@(`$actualCandidates).Count -gt 0) {
  `$exportRun = Invoke-CaesesFsc -FscPath `$exportFsc -StdoutName 'caeses_stdout.txt' -StderrName 'caeses_stderr.txt'
}

function Test-IsDedicatedGearcaseCandidate {
  param([Parameter(Mandatory = `$true)][string]`$ObjectPath)
  if (`$ObjectPath -in @('|02_solid|hub', '|02_solid|final')) { return `$false }
  return `$ObjectPath -match '(?i)(gearcase|nose_?cone|nosecone)'
}

`$directProbeRuns = @()
for (`$i = 0; `$i -lt `$candidateResults.Count; `$i++) {
  `$candidate = `$candidateResults[`$i]
  if ([bool]`$candidate.selectedForExport) { continue }
  if (-not (Test-IsDedicatedGearcaseCandidate -ObjectPath ([string]`$candidate.objectPath))) { continue }

  `$objectPath = [string]`$candidate.objectPath
  `$fileName = [string]`$candidate.fileName
  `$directFsc = Join-Path `$p.remoteRunDir ('object_path_direct_' + [string]`$candidate.index + '.fsc')
  `$directLines = @(
    '// CAESES direct candidate export generated by Codex'
    ('// source project: ' + (`$p.propFdbRemotePath -replace '\\','/'))
    ('// candidate object path: ' + `$objectPath)
    'openProject("propeller.fdb")'
    ('echo("CODEX_DIRECT_EXPORT|' + [string]`$candidate.index + '|' + `$objectPath + '")')
    (`$objectPath + '.getTypeName()')
    (`$objectPath + '.' + `$exportCommand + '("' + `$fileName + '")')
    'echo("ready")'
    'exit()'
  )
  Set-Content -LiteralPath `$directFsc -Value `$directLines -Encoding ASCII

  `$stdoutName = 'caeses_direct_' + [string]`$candidate.index + '_stdout.txt'
  `$stderrName = 'caeses_direct_' + [string]`$candidate.index + '_stderr.txt'
  `$directRun = Invoke-CaesesFsc -FscPath `$directFsc -StdoutName `$stdoutName -StderrName `$stderrName
  `$directCommandError = ([string]`$directRun.stdoutText -match '\*\*\* ERROR Command Control') -or ([string]`$directRun.stdoutText -match 'Could not resolve command')
  `$candidate.directProbeAttempted = `$true
  `$candidate.directProbeCommandError = `$directCommandError
  `$candidate.directProbeTimedOut = [bool]`$directRun.timedOut
  `$candidate.directProbeFinishedByReady = [bool]`$directRun.finishedByReady
  `$candidate.directProbeForcedAfterReady = [bool]`$directRun.forcedAfterReady
  `$candidate.selectedForExport = `$true
  `$candidate.selectionMode = 'direct_candidate_probe'
  `$directProbeRuns += [pscustomobject][ordered]@{
    index = [int]`$candidate.index
    objectPath = `$objectPath
    fsc = `$directFsc
    stdoutPath = [string]`$directRun.stdoutPath
    stderrPath = [string]`$directRun.stderrPath
    timedOut = [bool]`$directRun.timedOut
    commandError = `$directCommandError
    finishedByReady = [bool]`$directRun.finishedByReady
    forcedAfterReady = [bool]`$directRun.forcedAfterReady
    durationSec = [double]`$directRun.durationSec
  }
}
Write-ProbeCheckpoint -Name 'after_direct_probe_loop'

for (`$i = 0; `$i -lt `$candidateResults.Count; `$i++) {
  `$candidate = `$candidateResults[`$i]
  `$geometryPath = Join-Path `$inputDir ([string]`$candidate.fileName)
  `$exists = Test-Path -LiteralPath `$geometryPath
  `$candidate.geometryPath = `$geometryPath
  `$candidate.geometryExists = `$exists
  `$candidate.geometryBytes = if (`$exists) { (Get-Item -LiteralPath `$geometryPath).Length } else { 0 }
}

`$stdoutText = [string]`$inventoryRun.stdoutText + [Environment]::NewLine + [string]`$exportRun.stdoutText
`$stderrText = [string]`$inventoryRun.stderrText + [Environment]::NewLine + [string]`$exportRun.stderrText
foreach (`$directRun in @(`$directProbeRuns)) {
  `$directStdoutText = Read-SharedText -Path ([string]`$directRun.stdoutPath)
  `$directStderrText = Read-SharedText -Path ([string]`$directRun.stderrPath)
  `$stdoutText += [Environment]::NewLine + `$directStdoutText
  `$stderrText += [Environment]::NewLine + `$directStderrText
}
`$commandError = ([string]`$exportRun.stdoutText -match '\*\*\* ERROR Command Control') -or ([string]`$exportRun.stdoutText -match 'Could not resolve command')
`$directProbeCommandErrorCount = @(`$directProbeRuns | Where-Object { [bool]`$_.commandError }).Count
`$directProbeTimedOutCount = @(`$directProbeRuns | Where-Object { [bool]`$_.timedOut }).Count
`$licenseBlocked = (`$stdoutText -match 'Maximum number of simultaneously instances reached') -or (`$stderrText -match 'Maximum number of simultaneously instances reached')
`$matchingCandidates = @(`$candidateResults | Where-Object { [bool]`$_.geometryExists -and [int64]`$_.geometryBytes -gt 0 })
`$preferred = if (`$matchingCandidates.Count -gt 0) { `$matchingCandidates[0] } else { `$null }
`$summary = [ordered]@{
  success = -not [bool]`$inventoryRun.timedOut -and -not [bool]`$exportRun.timedOut -and (`$directProbeTimedOutCount -eq 0) -and -not `$licenseBlocked -and (`$matchingCandidates.Count -gt 0)
  probeCompleted = -not [bool]`$inventoryRun.timedOut -and -not [bool]`$exportRun.timedOut -and (`$directProbeTimedOutCount -eq 0) -and -not `$licenseBlocked
  exitCode = if ([bool]`$inventoryRun.timedOut) { 9998 } elseif ([bool]`$exportRun.timedOut) { 9999 } elseif (`$directProbeTimedOutCount -gt 0) { 9997 } elseif (`$null -ne `$exportRun.exitCode) { `$exportRun.exitCode } else { `$inventoryRun.exitCode }
  timedOut = [bool]`$inventoryRun.timedOut -or [bool]`$exportRun.timedOut -or (`$directProbeTimedOutCount -gt 0)
  commandError = `$commandError
  commandErrorExpectedForMissingCandidates = `$directProbeCommandErrorCount -gt 0
  licenseBlocked = `$licenseBlocked
  durationSec = [math]::Round([double]`$inventoryRun.durationSec + [double]`$exportRun.durationSec + [double]((@(`$directProbeRuns) | Measure-Object -Property durationSec -Sum).Sum), 2)
  inventoryFinishedByReady = [bool]`$inventoryRun.finishedByReady
  exportFinishedByReady = [bool]`$exportRun.finishedByReady
  caesesCrtForcedAfterReady = [bool]`$inventoryRun.forcedAfterReady -or [bool]`$exportRun.forcedAfterReady -or (@(`$directProbeRuns | Where-Object { [bool]`$_.forcedAfterReady }).Count -gt 0)
  remoteRunDir = `$p.remoteRunDir
  inventoryFsc = `$inventoryFsc
  fsc = `$exportFsc
  exportFormat = `$p.exportFormat
  candidateCount = @(`$p.candidates).Count
  selectedForExportCount = @(`$candidateResults | Where-Object { [bool]`$_.selectedForExport }).Count
  directProbeEnabled = `$true
  directProbeAttemptCount = @(`$directProbeRuns).Count
  directProbeCommandErrorCount = `$directProbeCommandErrorCount
  directProbeTimedOutCount = `$directProbeTimedOutCount
  matchingCount = `$matchingCandidates.Count
  preferredObjectPath = if (`$null -ne `$preferred) { [string]`$preferred.objectPath } else { `$null }
  preferredGeometryPath = if (`$null -ne `$preferred) { [string]`$preferred.geometryPath } else { `$null }
  discoveredObjectPaths = @(`$discoveredPathSet.Keys | Sort-Object)
  directProbeRuns = `$directProbeRuns
  candidateResults = `$candidateResults
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split '\r?\n') | Select-Object -Last 180) -join "`n" } else { "" }
  stderrTail = if (`$stderrText) { ((`$stderrText -split '\r?\n') | Select-Object -Last 80) -join "`n" } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'object_path_probe_summary.json') -Encoding ASCII
Write-ProbeCheckpoint -Name 'after_summary_write'
"@

$remoteRunner = Invoke-CfdRemotePowerShellFileDetached `
  -SshHost $config.sshHost `
  -Script $remoteScript `
  -RemoteDirectory $remoteRunDir `
  -ScriptName "run_caeses44_object_path_probe.ps1" `
  -CompletionPath (Join-Path $remoteRunDir "object_path_probe_summary.json") `
  -TimeoutSec $RemoteRunnerTimeoutSec

foreach ($name in @(
  "object_path_probe_summary.json",
  "probe_checkpoints.log",
  "probe_runner.pid.json",
  "probe_runner_launcher.json",
  "probe_runner_kill.json",
  "object_path_inventory.fsc",
  "object_path_probe.fsc",
  "caeses_inventory_stdout.txt",
  "caeses_inventory_stderr.txt",
  "caeses_stdout.txt",
  "caeses_stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$remoteInputDir = Join-Path $remoteRunDir "propeller\manual_results\baseline\input"
$summaryPath = Join-Path $localRunDir "object_path_probe_summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
if (-not $summary) {
  $checkpointPath = Join-Path $localRunDir "probe_checkpoints.log"
  $checkpointTail = if (Test-Path -LiteralPath $checkpointPath) { ((Get-Content -LiteralPath $checkpointPath -Tail 40) -join "`n") } else { "" }
  $summary = [pscustomobject][ordered]@{
    success = $false
    probeCompleted = $false
    exitCode = 9996
    timedOut = [bool]$remoteRunner.timedOut
    remoteRunnerTimedOut = [bool]$remoteRunner.timedOut
    remoteRunnerPid = if ($remoteRunner.lastStatus) { [int]$remoteRunner.lastStatus.runnerPid } else { 0 }
    remoteRunnerAliveAtLastPoll = if ($remoteRunner.lastStatus) { [bool]$remoteRunner.lastStatus.runnerAlive } else { $false }
    remoteRunDir = $remoteRunDir
    candidateCount = @($candidateSpecs).Count
    matchingCount = 0
    preferredObjectPath = $null
    preferredGeometryPath = $null
    checkpointTail = $checkpointTail
    failureReason = "REMOTE_RUNNER_DID_NOT_WRITE_SUMMARY"
  }
  $summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $summaryPath -Encoding ASCII
}
$copyCandidates = if ($summary -and $summary.candidateResults) { @($summary.candidateResults) } else { @($candidateSpecs) }
$candidateRows = [System.Collections.Generic.List[object]]::new()
foreach ($candidate in @($copyCandidates)) {
  $shouldCopy = if ($candidate.PSObject.Properties.Name -contains "selectedForExport") { [bool]$candidate.selectedForExport } else { $true }
  $localGeometryPath = Join-Path $localExportDir ([string]$candidate.fileName)
  if ($shouldCopy) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteInputDir ([string]$candidate.fileName)) -LocalPath $localGeometryPath -Optional
  }
  $exists = Test-Path -LiteralPath $localGeometryPath
  $candidateRows.Add([pscustomobject]@{
    index = [int]$candidate.index
    objectPath = [string]$candidate.objectPath
    fileName = [string]$candidate.fileName
    selectedForExport = $shouldCopy
    selectionMode = if ($candidate.PSObject.Properties.Name -contains "selectionMode") { [string]$candidate.selectionMode } else { "" }
    directProbeAttempted = if ($candidate.PSObject.Properties.Name -contains "directProbeAttempted") { [bool]$candidate.directProbeAttempted } else { $false }
    directProbeCommandError = if ($candidate.PSObject.Properties.Name -contains "directProbeCommandError") { [bool]$candidate.directProbeCommandError } else { $false }
    directProbeTimedOut = if ($candidate.PSObject.Properties.Name -contains "directProbeTimedOut") { [bool]$candidate.directProbeTimedOut } else { $false }
    localGeometryPath = $localGeometryPath
    localGeometryExists = $exists
    localGeometryBytes = if ($exists) { (Get-Item -LiteralPath $localGeometryPath).Length } else { 0 }
  }) | Out-Null
}

$candidateCsv = Join-Path $localRunDir "object_path_probe_candidates.csv"
$candidateRows | Export-Csv -LiteralPath $candidateCsv -NoTypeInformation

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    CandidateCsv = $candidateCsv
    ExportDir = $localExportDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
Write-Host "Candidate CSV: $candidateCsv"
Write-Host "Export dir: $localExportDir"
if ($summary) { $summary | Format-List }
