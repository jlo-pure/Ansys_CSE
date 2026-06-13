param(
  [string[]]$CaseKey = @("TW_BASELINE", "CW_BASELINE"),
  [switch]$All,
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "remote_runs"),
  [string]$RunId = (Get-Date -Format "yyyyMMdd_HHmmss"),
  [switch]$NoFetch,
  [switch]$NoAnalyze
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$cases = @($config.cfdpostCases)
if (-not $All) {
  $known = @{}
  foreach ($c in $cases) { $known[$c.key] = $true }
  # Detect typo'd / unknown keys instead of silently running the subset that
  # happened to match (e.g. -CaseKey TW_BASELINE,CW_BASLINE would run TW only).
  $missing = @($CaseKey | Where-Object { -not $known.ContainsKey($_) })
  if ($missing.Count -gt 0) {
    throw "Unknown -CaseKey value(s): $($missing -join ', '). Known cases: $(@($cases | ForEach-Object { $_.key }) -join ', ')."
  }
  $wanted = @{}
  foreach ($key in $CaseKey) { $wanted[$key] = $true }
  $cases = @($cases | Where-Object { $wanted.ContainsKey($_.key) })
}
if ($cases.Count -eq 0) { throw "No configured CFD-Post cases matched." }

$remoteRunDir = Join-Path $config.remoteRunRoot ("cfdpost_" + $RunId)
$localRunDir = Join-Path $OutputRoot $RunId
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null" | Out-Null

$helperCse = Join-Path $repoRoot "CSE_files\automotive_helpers.cse"
if (-not (Test-Path -LiteralPath $helperCse)) {
  throw "Missing automotive helper CSE: $helperCse"
}
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $helperCse -RemoteDirectory $remoteRunDir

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
`$helperCse = Join-Path `$runDir 'automotive_helpers.cse'
`$env:AUTOMOTIVE_HELPERS_CSE = (`$helperCse -replace '\\','/')
`$summary = @()
foreach (`$case in @(`$payload.cases)) {
  `$sw = `$null   # reset per case: a guard-skipped run (9003-9006) must not report the prior case's ElapsedSec
  `$caseDir = Join-Path `$runDir `$case.key
  New-Item -ItemType Directory -Force -Path `$caseDir | Out-Null
  # Per-case turbulence model selects the CSE y+ grading band (KE default).
  `$tm = if (`$case.turbulenceModel) { [string]`$case.turbulenceModel } else { 'ke' }
  `$env:CSE_TURBULENCE_MODEL = `$tm
  `$remoteCse = Join-Path `$runDir ([IO.Path]::GetFileName([string]`$case.cse))
  `$stdout = Join-Path `$caseDir 'cfdpost.stdout.txt'
  `$stderr = Join-Path `$caseDir 'cfdpost.stderr.txt'
  `$info = Join-Path `$caseDir 'run-info.txt'
  @(
    "Started: `$(Get-Date -Format o)",
    "Case: `$(`$case.key)",
    "Component: `$(`$case.component)",
    "TurbulenceModel: `$tm",
    "Computer: `$env:COMPUTERNAME",
    "User: `$env:USERDOMAIN\`$env:USERNAME",
    "CFDPost: `$cfdPost",
    "CSE: `$remoteCse",
    "AutomotiveHelpers: `$env:AUTOMOTIVE_HELPERS_CSE",
    "Result: `$(`$case.result)",
    "Work: `$(`$case.workDir)"
  ) | Set-Content -LiteralPath `$info -Encoding ASCII
  if (-not (Test-Path -LiteralPath `$cfdPost)) { `$exit = 9003 }
  elseif (-not (Test-Path -LiteralPath `$remoteCse)) { `$exit = 9004 }
  elseif (-not (Test-Path -LiteralPath `$case.result)) { `$exit = 9005 }
  elseif (-not (Test-Path -LiteralPath `$helperCse)) { `$exit = 9006 }
  else {
    `$sw = [Diagnostics.Stopwatch]::StartNew()
    Push-Location `$case.workDir
    `$prevEap = `$ErrorActionPreference
    try {
      # The remote wrapper injects EAP='Stop'; a benign cfdpost stderr line
      # (license chatter) would otherwise wrap as a NativeCommandError and
      # mis-classify a good run as exit 9999. Drop to Continue for the native call.
      `$ErrorActionPreference = 'Continue'
      & `$cfdPost -batch `$remoteCse `$case.result > `$stdout 2> `$stderr
      `$exit = `$LASTEXITCODE
    }
    catch {
      `$exit = 9999
      `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
    }
    finally {
      `$ErrorActionPreference = `$prevEap
      Pop-Location
    }
    `$sw.Stop()
  }
  if (-not `$sw) { `$elapsed = 0 } else { `$elapsed = [math]::Round(`$sw.Elapsed.TotalSeconds,2) }
  @(
    "ExitCode: `$exit",
    "ElapsedSec: `$elapsed",
    "Finished: `$(Get-Date -Format o)"
  ) | Add-Content -LiteralPath `$info -Encoding ASCII
  `$summary += [pscustomobject]@{
    Case = `$case.key
    Component = `$case.component
    ExitCode = `$exit
    ElapsedSec = `$elapsed
    JobDir = `$caseDir
    Work = `$case.workDir
    HandoffJson = Join-Path `$case.workDir `$case.handoffJson
    HandoffTxt = Join-Path `$case.workDir `$case.handoffTxt
  }
}
`$summary | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path `$runDir 'summary.json') -Encoding ASCII
`$summary | ConvertTo-Json -Depth 5
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Host

if (-not $NoFetch) {
  New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir "summary.json") -LocalPath (Join-Path $localRunDir "summary.json") -Optional
  foreach ($case in $cases) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir "$($case.key)\run-info.txt") -LocalPath (Join-Path $localRunDir "$($case.key)_run-info.txt") -Optional
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $case.workDir $case.handoffJson) -LocalPath (Join-Path $localRunDir "$($case.key)_$($case.handoffJson)") -Optional
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $case.workDir $case.handoffTxt) -LocalPath (Join-Path $localRunDir "$($case.key)_$($case.handoffTxt)") -Optional
    if (-not $NoAnalyze) {
      $handoff = Join-Path $localRunDir "$($case.key)_$($case.handoffJson)"
      if (Test-Path -LiteralPath $handoff) {
        & (Join-Path $PSScriptRoot "analyze-cse-handoff.ps1") -HandoffJson $handoff | Out-Host
      }
    }
  }
}

Write-Host "Remote CFD-Post run dir: $remoteRunDir"
if (-not $NoFetch) { Write-Host "Local CFD-Post output dir: $localRunDir" }
