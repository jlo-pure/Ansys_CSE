param(
  [string[]]$CaseKey = @("TW_BASELINE", "CW_BASELINE"),
  [switch]$All,
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "remote_runs"),
  [string]$RunId = (Get-Date -Format "yyyyMMdd_HHmmss"),
  [switch]$NoFetch,
  [switch]$NoAnalyze,
  [switch]$DetachedWorkDir
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$cases = @($config.cfdpostCases)
if (-not $All) {
  $wanted = @{}
  foreach ($key in $CaseKey) { $wanted[$key] = $true }
  $cases = @($cases | Where-Object { $wanted.ContainsKey($_.key) })
}
if ($cases.Count -eq 0) { throw "No configured CFD-Post cases matched." }

$remoteRunDir = Join-Path $config.remoteRunRoot ("cfdpost_" + $RunId)
$localRunDir = Join-Path $OutputRoot $RunId
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null" | Out-Null

foreach ($case in $cases) {
  $localCse = Join-Path $repoRoot $case.cse
  Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localCse -RemoteDirectory $remoteRunDir
}

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{ cases = $cases })
$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$payload = `$payloadJson | ConvertFrom-Json
`$runDir = '$remoteRunDir'
`$cfdPost = '$($config.cfdPostExe)'
`$summary = @()
foreach (`$case in @(`$payload.cases)) {
  `$caseDir = Join-Path `$runDir `$case.key
  New-Item -ItemType Directory -Force -Path `$caseDir | Out-Null
  `$remoteCse = Join-Path `$runDir ([IO.Path]::GetFileName([string]`$case.cse))
  `$stdout = Join-Path `$caseDir 'cfdpost.stdout.txt'
  `$stderr = Join-Path `$caseDir 'cfdpost.stderr.txt'
  `$info = Join-Path `$caseDir 'run-info.txt'
  `$sw = `$null
  `$rawExit = `$null
  `$hasErrorText = `$false
  `$executionWorkDir = if ('$DetachedWorkDir' -eq 'True') { `$caseDir } else { [string]`$case.workDir }
  `$handoffJsonPath = Join-Path `$executionWorkDir `$case.handoffJson
  `$handoffTxtPath = Join-Path `$executionWorkDir `$case.handoffTxt
  `$disableOptionalVisuals = (`$case.PSObject.Properties.Name -contains 'disableOptionalVisuals') -and [bool]`$case.disableOptionalVisuals
  @(
    "Started: `$(Get-Date -Format o)",
    "Case: `$(`$case.key)",
    "Component: `$(`$case.component)",
    "Computer: `$env:COMPUTERNAME",
    "User: `$env:USERDOMAIN\`$env:USERNAME",
    "CFDPost: `$cfdPost",
    "CSE: `$remoteCse",
    "Result: `$(`$case.result)",
    "ConfiguredWork: `$(`$case.workDir)",
    "ExecutionWork: `$executionWorkDir",
    "DetachedWorkDir: $DetachedWorkDir",
    "DisableOptionalVisuals: `$disableOptionalVisuals"
  ) | Set-Content -LiteralPath `$info -Encoding ASCII
  if (-not (Test-Path -LiteralPath `$cfdPost)) { `$exit = 9003 }
  elseif (-not (Test-Path -LiteralPath `$remoteCse)) { `$exit = 9004 }
  elseif (-not (Test-Path -LiteralPath `$case.result)) { `$exit = 9005 }
  elseif (-not (Test-Path -LiteralPath `$executionWorkDir)) { `$exit = 9006 }
  else {
    `$sw = [Diagnostics.Stopwatch]::StartNew()
    Push-Location `$executionWorkDir
    try {
      if (`$disableOptionalVisuals) {
        `$env:CSE_DISABLE_OPTIONAL_VISUALS = '1'
      }
      else {
        Remove-Item Env:CSE_DISABLE_OPTIONAL_VISUALS -ErrorAction SilentlyContinue
      }
      & `$cfdPost -batch `$remoteCse `$case.result > `$stdout 2> `$stderr
      `$rawExit = `$LASTEXITCODE
    }
    catch {
      `$rawExit = 9999
      `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
    }
    finally {
      Pop-Location
    }
    `$sw.Stop()
    `$stdoutText = if (Test-Path -LiteralPath `$stdout) { Get-Content -Raw -LiteralPath `$stdout } else { '' }
    `$stderrText = if (Test-Path -LiteralPath `$stderr) { Get-Content -Raw -LiteralPath `$stderr } else { '' }
    `$hasErrorText = (`$stdoutText -match '-- ERROR --') -or (`$stderrText -match 'Batch run .* failed|-- ERROR --|error loading|does not exist or is not readable')
    `$exit = if (`$rawExit -eq 0 -and `$hasErrorText) { 9100 } else { `$rawExit }
  }
  if (`$null -eq `$rawExit) { `$rawExit = `$exit }
  if (`$null -eq `$hasErrorText) { `$hasErrorText = `$false }
  if (-not `$sw) { `$elapsed = 0 } else { `$elapsed = [math]::Round(`$sw.Elapsed.TotalSeconds,2) }
  @(
    "RawExitCode: `$rawExit",
    "ExitCode: `$exit",
    "HasErrorText: `$hasErrorText",
    "ElapsedSec: `$elapsed",
    "Finished: `$(Get-Date -Format o)"
  ) | Add-Content -LiteralPath `$info -Encoding ASCII
  `$summary += [pscustomobject]@{
    Case = `$case.key
    Component = `$case.component
    ExitCode = `$exit
    RawExitCode = `$rawExit
    HasErrorText = `$hasErrorText
    ElapsedSec = `$elapsed
    JobDir = `$caseDir
    ConfiguredWork = `$case.workDir
    ExecutionWork = `$executionWorkDir
    HandoffJson = `$handoffJsonPath
    HandoffTxt = `$handoffTxtPath
    DisableOptionalVisuals = `$disableOptionalVisuals
  }
}
`$summary | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path `$runDir 'summary.json') -Encoding ASCII
`$summary | Format-Table -AutoSize
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir

if (-not $NoFetch) {
  New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir "summary.json") -LocalPath (Join-Path $localRunDir "summary.json") -Optional
  $caseStatuses = @()
  foreach ($case in $cases) {
    $caseName = [string]$case.key
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir "$($case.key)\run-info.txt") -LocalPath (Join-Path $localRunDir "$($case.key)_run-info.txt") -Optional
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir "$($case.key)\cfdpost.stdout.txt") -LocalPath (Join-Path $localRunDir "$($case.key)_cfdpost.stdout.txt") -Optional
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir "$($case.key)\cfdpost.stderr.txt") -LocalPath (Join-Path $localRunDir "$($case.key)_cfdpost.stderr.txt") -Optional
    if ($DetachedWorkDir) {
      $remoteHandoffDir = Join-Path (Join-Path $remoteRunDir $case.key) ""
    }
    else {
      $remoteHandoffDir = $case.workDir
    }
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteHandoffDir $case.handoffJson) -LocalPath (Join-Path $localRunDir "$($case.key)_$($case.handoffJson)") -Optional
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteHandoffDir $case.handoffTxt) -LocalPath (Join-Path $localRunDir "$($case.key)_$($case.handoffTxt)") -Optional
    $handoff = Join-Path $localRunDir "$($case.key)_$($case.handoffJson)"
    $runInfo = Join-Path $localRunDir "$($case.key)_run-info.txt"
    $stdoutLog = Join-Path $localRunDir "$($case.key)_cfdpost.stdout.txt"
    $stderrLog = Join-Path $localRunDir "$($case.key)_cfdpost.stderr.txt"
    $exitCode = $null
    if (Test-Path -LiteralPath $runInfo) {
      $exitLine = Get-Content -LiteralPath $runInfo | Where-Object { $_ -match '^ExitCode:\s*(-?\d+)' } | Select-Object -Last 1
      if ($exitLine -match '^ExitCode:\s*(-?\d+)') { $exitCode = [int]$Matches[1] }
    }
    $hasHandoff = Test-Path -LiteralPath $handoff
    $trustGrade = ""
    $trustScore = $null
    $doeInclude = $null
    $blockerCount = 0
    $status = "UNKNOWN"
    $statusReason = "No local status evidence was available."
    $checklistPath = ""
    if ($hasHandoff) {
      $handoffData = Get-Content -Raw -LiteralPath $handoff | ConvertFrom-Json
      $trustGrade = [string]$handoffData.trust.grade
      if ($null -ne $handoffData.trust.score) { $trustScore = [double]$handoffData.trust.score }
      if ($null -ne $handoffData.doe_fit.include) { $doeInclude = [int]$handoffData.doe_fit.include }
      $blockers = @($handoffData.doe_blockers)
      $blockerCount = $blockers.Count
      if ($exitCode -eq 0 -and $trustGrade -ne "REJECT" -and $doeInclude -ne 0 -and $blockerCount -eq 0) {
        $status = "CFDPOST_OK"
        $statusReason = "CFD-Post exited cleanly and the handoff permits DOE use."
      }
      elseif ($trustGrade -eq "REJECT" -or $doeInclude -eq 0 -or $blockerCount -gt 0) {
        $status = "HANDOFF_REJECTED_RESULT"
        $statusReason = "A handoff was generated, but CSE reliability gates reject this result for geometry optimization."
        $checklistPath = Join-Path $localRunDir "$($case.key)_setup_fix_checklist.txt"
        $gateLines = @()
        foreach ($blocker in $blockers) {
          $gateLines += "- $($blocker.name): $($blocker.status) $($blocker.value) against $($blocker.limit). Action: $($blocker.action)"
        }
        if ($gateLines.Count -eq 0) {
          $gateLines += "- Trust/DOE gate: clear failed reliability gates before geometry changes."
        }
        @(
          "SETUP-FIX CHECKLIST: $($case.key)",
          "STATUS: $status",
          "CFDPOST_EXIT_CODE: $exitCode",
          "TRUST: $trustGrade $trustScore",
          "DOE_INCLUDE: $doeInclude",
          "RESULT: $($case.result)",
          "WORK_DIR: $($case.workDir)",
          "",
          "DO NOT CHANGE GEOMETRY YET",
          "The CSE handoff exists, but this result is rejected for DOE or optimization use.",
          "",
          "FAILED / BLOCKING GATES",
          $gateLines,
          "",
          "VALIDATE AFTER SETUP FIX",
          "- GATE Power Error LE 0p025",
          "- GATE Rothalpy Error LE 0p020",
          "- GATE Eff Cross Check LE 0p030",
          "- GATE Yplus Max LE 2 SST",
          "",
          "LOGS",
          "- stdout: $stdoutLog",
          "- stderr: $stderrLog",
          "- handoff: $handoff",
          "",
          "STOP CONDITION",
          "Resume aero DOE only when no hard DOE blockers remain and trust is MEDIUM or HIGH."
        ) | Set-Content -LiteralPath $checklistPath -Encoding ASCII
      }
      elseif ($exitCode -ne 0) {
        $status = "HANDOFF_GENERATED_EXIT_NONZERO"
        $statusReason = "A handoff was generated despite a nonzero CFD-Post exit; inspect logs before trusting report publishing."
      }
      else {
        $status = "HANDOFF_GENERATED"
        $statusReason = "A handoff was generated, but status gates did not map to a stronger status."
      }
    }
    elseif ($exitCode -eq 0) {
      $status = "CFDPOST_OK_NO_HANDOFF"
      $statusReason = "CFD-Post exited cleanly but no handoff file was found."
    }
    elseif ($null -ne $exitCode) {
      $status = "CFDPOST_FAILED_NO_HANDOFF"
      $statusReason = "CFD-Post returned a nonzero exit and no handoff was found."
    }
    $caseStatuses += [pscustomobject]@{
      Case = $caseName
      Component = [string]$case.component
      ExitCode = $exitCode
      Status = $status
      StatusReason = $statusReason
      TrustGrade = $trustGrade
      TrustScore = $trustScore
      DoeInclude = $doeInclude
      BlockerCount = $blockerCount
      HandoffJson = if ($hasHandoff) { (Resolve-Path -LiteralPath $handoff).Path } else { "" }
      SetupFixChecklist = $checklistPath
      StdoutLog = $stdoutLog
      StderrLog = $stderrLog
    }
    if (-not $NoAnalyze) {
      if (Test-Path -LiteralPath $handoff) {
        & (Join-Path $PSScriptRoot "analyze-cse-handoff.ps1") -HandoffJson $handoff | Out-Host
      }
    }
  }
  if ($caseStatuses.Count -gt 0) {
    $caseStatuses | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $localRunDir "case-status.json") -Encoding ASCII
    $caseStatuses | Export-Csv -NoTypeInformation -LiteralPath (Join-Path $localRunDir "case-status.csv") -Encoding ASCII
    $caseStatuses | Select-Object Case,ExitCode,Status,TrustGrade,TrustScore,DoeInclude,BlockerCount | Format-Table -AutoSize
  }
}

Write-Host "Remote CFD-Post run dir: $remoteRunDir"
if (-not $NoFetch) { Write-Host "Local CFD-Post output dir: $localRunDir" }
