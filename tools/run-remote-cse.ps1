param(
  [ValidateSet("Both", "TW", "CW")]
  [string]$Mode = "Both",

  [string]$SshHost = "cfd",
  [string]$RemoteRunRoot = "C:\Users\ohara\codex_cse_runs",
  [string]$CfdPostExe = "C:\Program Files\ANSYS Inc\v252\CFD-Post\bin\cfdpost.exe",

  [string]$TwCsePath = (Join-Path (Split-Path -Parent $PSScriptRoot) "CSE_files\TW_7.cse"),
  [string]$CwCsePath = (Join-Path (Split-Path -Parent $PSScriptRoot) "CSE_files\CW_8.cse"),

  [string]$TwResultPath = "",
  [string]$CwResultPath = "",

  [string]$LocalOutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "remote_runs"),
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"

. (Join-Path $PSScriptRoot "cfd-common.ps1")

# Result paths default to the configured baseline cases so they cannot go stale
# (run-cfdpost-case.ps1 reads the same config). Override via -TwResultPath / -CwResultPath.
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

$repoRoot = Split-Path -Parent $PSScriptRoot
$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$localRunDir = Join-Path $LocalOutputRoot $runId

$jobs = New-Object System.Collections.Generic.List[object]
if ($Mode -in @("Both", "TW")) {
  [void]$jobs.Add([pscustomobject]@{
    Name = "TW_7"
    CsePath = $TwCsePath
    CseFile = Split-Path -Leaf $TwCsePath
    ResultPath = $TwResultPath
    WorkDir = Split-Path -Parent $TwResultPath
    HandoffJson = "TW_7_ai_handoff.json"
    HandoffTxt = "TW_7_ai_handoff.txt"
  })
}
if ($Mode -in @("Both", "CW")) {
  [void]$jobs.Add([pscustomobject]@{
    Name = "CW_8"
    CsePath = $CwCsePath
    CseFile = Split-Path -Leaf $CwCsePath
    ResultPath = $CwResultPath
    WorkDir = Split-Path -Parent $CwResultPath
    HandoffJson = "CW_8_ai_handoff.json"
    HandoffTxt = "CW_8_ai_handoff.txt"
  })
}

foreach ($job in $jobs) {
  if (-not (Test-Path -LiteralPath $job.CsePath)) {
    throw "Missing local CSE: $($job.CsePath)"
  }
}

$compatCases = @($jobs | ForEach-Object {
  $resolvedCsePath = (Resolve-Path -LiteralPath $_.CsePath).Path
  if (-not $resolvedCsePath.StartsWith($repoRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw "CSE path is outside repo root and cannot be converted for the config runner: $resolvedCsePath"
  }
  $relativeCsePath = $resolvedCsePath.Substring($repoRoot.Length).TrimStart('\', '/')
  [ordered]@{
    key = $_.Name
    component = if ($_.Name -like "TW*") { "turbine" } else { "compressor" }
    cse = $relativeCsePath
    result = $_.ResultPath
    workDir = $_.WorkDir
    handoffJson = $_.HandoffJson
    handoffTxt = $_.HandoffTxt
  }
})
$compatConfig = [ordered]@{
  sshHost = $SshHost
  remoteRunRoot = $RemoteRunRoot
  cfdPostExe = $CfdPostExe
  cfdpostCases = $compatCases
}
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
$compatConfigPath = Join-Path $localRunDir "run-remote-cse.compat-config.json"
$compatConfig | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $compatConfigPath -Encoding ASCII
& (Join-Path $PSScriptRoot "run-cfdpost-case.ps1") -ConfigPath $compatConfigPath -All -OutputRoot $LocalOutputRoot -RunId $runId
Write-Host "Delegated to run-cfdpost-case.ps1 (compat config: $compatConfigPath)"
