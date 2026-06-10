param(
  [string]$RunId = "",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [int]$PollIntervalSec = 30,
  [int]$MaxChecks = 20,
  [int]$MinFileAgeSec = 10,
  [int]$TimeoutSec = 240,
  [string]$FreeCadCmd = "",
  [switch]$RunDomainGate,
  [switch]$FailOnTimeout,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$propFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
$requiredNewerThanUtcText = "2026-05-30T06:52:00.1368947Z"
$postGearcasePipeline = Join-Path $PSScriptRoot "invoke-caeses44-current-branch-postgearcase-pipeline.ps1"

if (-not (Test-Path -LiteralPath $postGearcasePipeline)) {
  throw "Post-gearcase pipeline script not found: $postGearcasePipeline"
}
if ($PollIntervalSec -lt 1) { throw "PollIntervalSec must be at least 1." }
if ($MaxChecks -lt 1) { throw "MaxChecks must be at least 1." }
if ($MinFileAgeSec -lt 0) { throw "MinFileAgeSec cannot be negative." }

if (-not $RunId) {
  $RunId = "caeses44_current_branch_wait_for_save_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
$summaryPath = Join-Path $localRunDir "current_branch_wait_for_save_summary.json"
$csvPath = Join-Path $localRunDir "current_branch_wait_for_save_summary.csv"

function Write-WaitForSaveSummary {
  param(
    [Parameter(Mandatory = $true)]$Summary,
    [Parameter(Mandatory = $true)][string]$SummaryPath,
    [Parameter(Mandatory = $true)][string]$CsvPath
  )
  $Summary | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $SummaryPath -Encoding ASCII
  $rows = [System.Collections.Generic.List[object]]::new()
  $rows.Add([pscustomobject]@{ type = "summary"; name = "status"; status = [string]$Summary.Status; value = [string]$Summary.NextAction }) | Out-Null
  $rows.Add([pscustomobject]@{ type = "preflight"; name = "source_changed_since_blocked_probe"; status = [string]$Summary.SourceChangedSinceBlockedProbe; value = [string]$Summary.FdbLastWriteTimeUtc }) | Out-Null
  $rows.Add([pscustomobject]@{ type = "preflight"; name = "caeses_closed_for_probe"; status = [string]$Summary.CaesesClosedForProbe; value = [string]$Summary.CaesesProcessCount }) | Out-Null
  $rows.Add([pscustomobject]@{ type = "preflight"; name = "pid_exists"; status = [string]$Summary.PidExists; value = [string]$Summary.PidPath }) | Out-Null
  foreach ($reason in @($Summary.BlockedReasons)) {
    $rows.Add([pscustomobject]@{ type = "blocked_reason"; name = [string]$reason; status = "blocked"; value = "" }) | Out-Null
  }
  if ($Summary.PostSaveResultStatus) {
    $rows.Add([pscustomobject]@{ type = "postsave"; name = "postgearcase_pipeline"; status = [string]$Summary.PostSaveResultStatus; value = [string]$Summary.PostSaveResultSummaryPath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "postsave"; name = "next_gate"; status = [string]$Summary.PostSaveResultNextGate; value = [string]$Summary.PostSaveResultNextCommand }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "postsave_geometry"; name = "shape_evidence"; status = [string]$Summary.PostSaveShapeEvidencePass; value = [string]$Summary.PostSaveGeometryEvidence }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "postsave_geometry"; name = "smooth_nose_radius_profile"; status = [string]$Summary.PostSaveShapeSmoothNoseRadiusProfile; value = "" }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "postsave_geometry"; name = "intended_profile_envelope"; status = [string]$Summary.PostSaveShapeRadiusProfileMatchesIntendedEnvelope; value = "maxAbsErrorMm=$($Summary.PostSaveShapeProfileEnvelopeMaxAbsErrorMm); targetMaxErrorMm=$($Summary.PostSaveShapeProfileMaxEnvelopeErrorMm)" }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "postsave_geometry"; name = "separated_gearcase_load_accounting"; status = [string]$Summary.PostSaveGearcaseSeparatedForLoadAccounting; value = "" }) | Out-Null
  }
  $rows | Export-Csv -LiteralPath $CsvPath -NoTypeInformation
}

function Get-RemoteSavePreflight {
  $payload64 = ConvertTo-CfdBase64Json ([ordered]@{
    propFdbRemotePath = $propFdbRemotePath
    requiredNewerThanUtc = $requiredNewerThanUtcText
    minFileAgeSec = $MinFileAgeSec
  })
  $remotePreflightScript = @"
`$ErrorActionPreference = 'Stop'
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
`$fdbPath = [string]`$p.propFdbRemotePath
`$requiredUtc = [DateTime]::Parse([string]`$p.requiredNewerThanUtc).ToUniversalTime()
`$pidPath = [IO.Path]::ChangeExtension(`$fdbPath, '.pid')
`$nowUtc = [DateTime]::UtcNow
`$fdbItem = if (Test-Path -LiteralPath `$fdbPath) { Get-Item -LiteralPath `$fdbPath } else { `$null }
`$pidItem = if (Test-Path -LiteralPath `$pidPath) { Get-Item -LiteralPath `$pidPath } else { `$null }
`$processes = @(Get-Process -Name "CAESES*" -ErrorAction SilentlyContinue | ForEach-Object {
  `$startTimeText = ""
  try { `$startTimeText = `$_.StartTime.ToString('s') } catch { `$startTimeText = "" }
  [ordered]@{
    ProcessName = [string]`$_.ProcessName
    Id = [int]`$_.Id
    StartTime = `$startTimeText
    MainWindowTitle = [string]`$_.MainWindowTitle
  }
})
`$sourceChanged = `$false
if (`$fdbItem) { `$sourceChanged = `$fdbItem.LastWriteTimeUtc -gt `$requiredUtc }
`$fdbAgeSec = if (`$fdbItem) { [math]::Round((`$nowUtc - `$fdbItem.LastWriteTimeUtc).TotalSeconds, 3) } else { -1 }
`$caesesClosed = @(`$processes).Count -eq 0 -and `$null -eq `$pidItem
[ordered]@{
  host = `$env:COMPUTERNAME
  fdbPath = `$fdbPath
  fdbExists = `$null -ne `$fdbItem
  fdbLength = if (`$fdbItem) { [int64]`$fdbItem.Length } else { 0 }
  fdbLastWriteTimeUtc = if (`$fdbItem) { `$fdbItem.LastWriteTimeUtc.ToString('o') } else { "" }
  fdbAgeSec = `$fdbAgeSec
  requiredNewerThanUtc = `$requiredUtc.ToString('o')
  sourceChangedSinceBlockedProbe = `$sourceChanged
  pidPath = `$pidPath
  pidExists = `$null -ne `$pidItem
  pidLength = if (`$pidItem) { [int64]`$pidItem.Length } else { 0 }
  caesesProcessCount = @(`$processes).Count
  caesesClosedForProbe = `$caesesClosed
  caesesProcesses = `$processes
} | ConvertTo-Json -Depth 8
"@
  $preflightText = Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remotePreflightScript
  return (($preflightText -join [Environment]::NewLine) | ConvertFrom-Json)
}

$preflight = $null
$blockedReasons = @()
$postSaveResult = $null
$status = "WAIT_FOR_SAVE_TIMEOUT"
$nextAction = "Save and close the current CAESES branch, then rerun the wait-for-save helper or let it keep polling."

for ($checkIndex = 1; $checkIndex -le $MaxChecks; $checkIndex++) {
  $preflight = Get-RemoteSavePreflight
  $blocked = [System.Collections.Generic.List[string]]::new()
  if (-not [bool]$preflight.fdbExists) { $blocked.Add("fdb_missing") | Out-Null }
  if (-not [bool]$preflight.sourceChangedSinceBlockedProbe) { $blocked.Add("fdb_unchanged_since_blocked_probe") | Out-Null }
  if ([bool]$preflight.fdbExists -and [double]$preflight.fdbAgeSec -lt [double]$MinFileAgeSec) { $blocked.Add("fdb_recently_modified") | Out-Null }
  if (-not [bool]$preflight.caesesClosedForProbe) { $blocked.Add("caeses_or_pid_still_open") | Out-Null }

  $blockedReasons = @($blocked)
  if ($blocked.Count -eq 0) {
    $status = "WAIT_FOR_SAVE_READY_RUNNING_POSTSAVE"
    $postRunId = $RunId + "_postsave"
    $pipelineArgs = @{
      RunId = $postRunId
      ConfigPath = $ConfigPath
      OutputRoot = $OutputRoot
      TimeoutSec = $TimeoutSec
      MinFileAgeSec = $MinFileAgeSec
      FreeCadCmd = $FreeCadCmd
      PassThru = $true
    }
    if ($RunDomainGate) { $pipelineArgs.RunDomainGate = $true }
    $postSaveResult = & $postGearcasePipeline @pipelineArgs
    $status = "WAIT_FOR_SAVE_POSTSAVE_DONE"
    $nextAction = [string]$postSaveResult.NextAction
    break
  }

  if ($blocked -contains "caeses_or_pid_still_open") {
    $status = "WAIT_FOR_SAVE_BLOCKED_CAESES_OPEN"
    $nextAction = "Close CAESES and wait for the propeller.pid file to disappear before probing the saved model."
  } elseif ($blocked -contains "fdb_unchanged_since_blocked_probe") {
    $status = "WAIT_FOR_SAVE_WAITING_MANUAL_SAVE"
    $nextAction = "Save the current CAESES branch so propeller.fdb is newer than the last blocked probe timestamp."
  } elseif ($blocked -contains "fdb_recently_modified") {
    $status = "WAIT_FOR_SAVE_WAITING_FILE_AGE"
    $nextAction = "Wait for the saved propeller.fdb to age past the minimum file-age guard."
  } elseif ($blocked -contains "fdb_missing") {
    $status = "WAIT_FOR_SAVE_BLOCKED_FDB_MISSING"
    $nextAction = "Restore the expected current-branch propeller.fdb before probing."
  }

  if ($checkIndex -lt $MaxChecks) {
    Start-Sleep -Seconds $PollIntervalSec
  }
}

$summary = [pscustomobject]@{
  Status = $status
  RunId = $RunId
  SourceProject = $propFdbRemotePath
  RequiredNewerThanUtc = $requiredNewerThanUtcText
  PollIntervalSec = $PollIntervalSec
  MaxChecks = $MaxChecks
  MinFileAgeSec = $MinFileAgeSec
  RunDomainGate = [bool]$RunDomainGate
  FdbLastWriteTimeUtc = if ($preflight) { [string]$preflight.fdbLastWriteTimeUtc } else { "" }
  FdbAgeSec = if ($preflight) { [double]$preflight.fdbAgeSec } else { -1 }
  SourceChangedSinceBlockedProbe = if ($preflight) { [bool]$preflight.sourceChangedSinceBlockedProbe } else { $false }
  CaesesClosedForProbe = if ($preflight) { [bool]$preflight.caesesClosedForProbe } else { $false }
  CaesesProcessCount = if ($preflight) { [int]$preflight.caesesProcessCount } else { -1 }
  PidExists = if ($preflight) { [bool]$preflight.pidExists } else { $false }
  PidPath = if ($preflight) { [string]$preflight.pidPath } else { "" }
  BlockedReasons = @($blockedReasons)
  PostSaveResultStatus = if ($postSaveResult) { [string]$postSaveResult.Status } else { "" }
  PostSaveResultSummaryPath = if ($postSaveResult) { [string]$postSaveResult.SummaryPath } else { "" }
  PostSaveResultLocalRunDir = if ($postSaveResult) { [string]$postSaveResult.LocalRunDir } else { "" }
  PostSaveResultNextGate = if ($postSaveResult) { [string]$postSaveResult.NextGate } else { "" }
  PostSaveResultNextCommand = if ($postSaveResult) { [string]$postSaveResult.NextCommand } else { "" }
  PostSaveReadyForWorkbenchActContinuation = if ($postSaveResult) { [bool]$postSaveResult.ReadyForWorkbenchActContinuation } else { $false }
  PostSaveShapeEvidencePass = if ($postSaveResult) { [bool]$postSaveResult.CurrentBranchShapeEvidencePass } else { $false }
  PostSaveShapeSmoothNoseRadiusProfile = if ($postSaveResult) { [bool]$postSaveResult.CurrentBranchShapeSmoothNoseRadiusProfile } else { $false }
  PostSaveShapeRadiusProfileMatchesIntendedEnvelope = if ($postSaveResult) { [bool]$postSaveResult.CurrentBranchShapeRadiusProfileMatchesIntendedEnvelope } else { $false }
  PostSaveShapeProfileEnvelopeMaxAbsErrorMm = if ($postSaveResult) { $postSaveResult.CurrentBranchShapeProfileEnvelopeMaxAbsErrorMm } else { $null }
  PostSaveShapeProfileMaxEnvelopeErrorMm = if ($postSaveResult) { $postSaveResult.CurrentBranchShapeProfileMaxEnvelopeErrorMm } else { $null }
  PostSaveGearcaseSeparatedForLoadAccounting = if ($postSaveResult) { [bool]$postSaveResult.CurrentBranchGearcaseSeparatedForLoadAccounting } else { $false }
  PostSaveGeometryEvidence = if ($postSaveResult) { [string]$postSaveResult.CurrentBranchGeometryEvidence } else { "" }
  SummaryPath = $summaryPath
  CsvPath = $csvPath
  NextAction = $nextAction
  IndustryDecision = "The wait-for-save helper is a non-GUI guard. It only polls the remote CAESES file timestamp, pid, and CAESES process state, then runs the existing post-save geometry/domain pipeline after the same current-branch file is newer and closed."
}

Write-WaitForSaveSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath

if ($PassThru) {
  return $summary
}

$summary | Format-List
if ($FailOnTimeout -and ($status -like "WAIT_FOR_SAVE_WAITING*" -or $status -like "WAIT_FOR_SAVE_BLOCKED*" -or $status -eq "WAIT_FOR_SAVE_TIMEOUT")) {
  exit 3
}
