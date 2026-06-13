param(
  [ValidateSet("Both", "TW", "CW")]
  [string]$Mode = "Both",

  [string]$CfdPostExe = "C:\Program Files\ANSYS Inc\v252\CFD-Post\bin\cfdpost.exe",
  [string]$TwResultPath = "",
  [string]$CwResultPath = "",
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "local_runs")
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

# Result paths default to the configured baseline cases (same config the other
# runners read) so they cannot go stale. Override via -TwResultPath / -CwResultPath.
if (-not $TwResultPath -or -not $CwResultPath) {
  $pipelineConfig = Get-CfdPipelineConfig
  if (-not $TwResultPath) {
    $twCase = @($pipelineConfig.cfdpostCases | Where-Object { $_.key -eq "TW_BASELINE" }) | Select-Object -First 1
    if (-not $twCase) { throw "TW_BASELINE not found in cfd-pipeline.json" }
    $TwResultPath = [string]$twCase.result
  }
  if (-not $CwResultPath) {
    $cwCase = @($pipelineConfig.cfdpostCases | Where-Object { $_.key -eq "CW_BASELINE" }) | Select-Object -First 1
    if (-not $cwCase) { throw "CW_BASELINE not found in cfd-pipeline.json" }
    $CwResultPath = [string]$cwCase.result
  }
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$cseRoot = Join-Path $projectRoot "CSE_files"
$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$runDir = Join-Path $OutputRoot $runId
New-Item -ItemType Directory -Force -Path $runDir | Out-Null

$jobs = New-Object System.Collections.Generic.List[object]
if ($Mode -in @("Both", "TW")) {
  [void]$jobs.Add([pscustomobject]@{
    Name = "TW_7"
    CsePath = Join-Path $cseRoot "TW_7.cse"
    ResultPath = $TwResultPath
    WorkDir = Split-Path -Parent $TwResultPath
    HandoffJson = "TW_7_ai_handoff.json"
    HandoffTxt = "TW_7_ai_handoff.txt"
  })
}
if ($Mode -in @("Both", "CW")) {
  [void]$jobs.Add([pscustomobject]@{
    Name = "CW_8"
    CsePath = Join-Path $cseRoot "CW_8.cse"
    ResultPath = $CwResultPath
    WorkDir = Split-Path -Parent $CwResultPath
    HandoffJson = "CW_8_ai_handoff.json"
    HandoffTxt = "CW_8_ai_handoff.txt"
  })
}

if (-not (Test-Path -LiteralPath $CfdPostExe)) {
  throw "CFD-Post executable not found: $CfdPostExe"
}

$summary = @()
foreach ($job in $jobs) {
  $jobDir = Join-Path $runDir $job.Name
  New-Item -ItemType Directory -Force -Path $jobDir | Out-Null

  $out = Join-Path $jobDir "cfdpost.stdout.txt"
  $err = Join-Path $jobDir "cfdpost.stderr.txt"
  $log = Join-Path $jobDir "run-info.txt"

  @(
    "Started: $(Get-Date -Format o)",
    "Computer: $env:COMPUTERNAME",
    "User: $env:USERDOMAIN\$env:USERNAME",
    "CFDPost: $CfdPostExe",
    "CSE: $($job.CsePath)",
    "Result: $($job.ResultPath)",
    "Work: $($job.WorkDir)"
  ) | Set-Content -LiteralPath $log -Encoding ASCII

  if (-not (Test-Path -LiteralPath $job.CsePath)) {
    "MISSING CSE" | Add-Content -LiteralPath $log -Encoding ASCII
    $summary += [pscustomobject]@{ Name=$job.Name; ExitCode=9004; ElapsedSec=0; JobDir=$jobDir; Work=$job.WorkDir }
    continue
  }
  if (-not (Test-Path -LiteralPath $job.ResultPath)) {
    "MISSING RESULT" | Add-Content -LiteralPath $log -Encoding ASCII
    $summary += [pscustomobject]@{ Name=$job.Name; ExitCode=9005; ElapsedSec=0; JobDir=$jobDir; Work=$job.WorkDir }
    continue
  }

  $sw = [Diagnostics.Stopwatch]::StartNew()
  Push-Location $job.WorkDir
  try {
    & $CfdPostExe -batch $job.CsePath $job.ResultPath > $out 2> $err
    $exit = $LASTEXITCODE
  }
  catch {
    $exit = 9999
    $_.Exception.ToString() | Set-Content -LiteralPath $err -Encoding ASCII
  }
  finally {
    Pop-Location
  }
  $sw.Stop()

  @(
    "ExitCode: $exit",
    "ElapsedSec: $([math]::Round($sw.Elapsed.TotalSeconds,2))",
    "Finished: $(Get-Date -Format o)"
  ) | Add-Content -LiteralPath $log -Encoding ASCII

  foreach ($artifact in @($job.HandoffJson, $job.HandoffTxt)) {
    $source = Join-Path $job.WorkDir $artifact
    if (Test-Path -LiteralPath $source) {
      Copy-Item -LiteralPath $source -Destination (Join-Path $runDir $artifact) -Force
      Get-Item -LiteralPath $source |
        Select-Object FullName,Length,LastWriteTime |
        Format-Table -AutoSize |
        Out-String |
        Add-Content -LiteralPath $log -Encoding ASCII
    }
  }

  $summary += [pscustomobject]@{
    Name = $job.Name
    ExitCode = $exit
    ElapsedSec = [math]::Round($sw.Elapsed.TotalSeconds,2)
    JobDir = $jobDir
    Work = $job.WorkDir
  }
}

$summary | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $runDir "summary.json") -Encoding ASCII
$summary | Format-Table -AutoSize
Write-Host "Run dir: $runDir"
