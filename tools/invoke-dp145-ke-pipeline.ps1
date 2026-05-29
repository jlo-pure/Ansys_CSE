param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "dp145_ke_pipeline_runs"),
  [string]$RunId = ("dp145_ke_pipeline_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$MaxElapsedTime = "30 [min]",
  [switch]$SkipSolve,
  [switch]$SkipCse
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function New-PipelineStatus {
  param(
    [string]$Stage,
    [string]$Status,
    [string]$NextAction,
    [object]$Details
  )
  [pscustomobject]@{
    RunId = $RunId
    Stage = $Stage
    Status = $Status
    NextAction = $NextAction
    Details = $Details
  }
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq "CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }

$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$cfxDir = Join-Path ([string]$project.filesPath) "dp0\TFF\CFX"
$preparedDef = Join-Path $cfxDir "CODEX_DP145_ke_yplus50_compressor_physics.def"
$resultFile = Join-Path $cfxDir "$RunId.res"

$status = New-PipelineStatus -Stage "readiness" -Status "STARTED" -NextAction "Checking mesh/control timestamps." -Details $null
$status | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $localRunDir "pipeline-status.json") -Encoding ASCII

$readiness = & (Join-Path $PSScriptRoot "test-dp145-ke-branch.ps1") -ConfigPath $ConfigPath -SyncSupportFiles -PassThru
if (-not [bool]$readiness.MeshReadyForCfxRebuild) {
  $status = New-PipelineStatus `
    -Stage "readiness" `
    -Status "BLOCKED" `
    -NextAction "Open the isolated branch in Workbench/Turbo Mesh and regenerate TFF.gtm plus TFF.def so both are newer than mesh_controls\dp145_ke_yplus75_mesh_delta.tst." `
    -Details $readiness
  $status | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $localRunDir "pipeline-status.json") -Encoding ASCII
  $status
  return
}

$build = & (Join-Path $PSScriptRoot "build-dp145-ke-cfx-case.ps1") -ConfigPath $ConfigPath -RunId "${RunId}_build" -OutputRoot (Join-Path $localRunDir "build")
if (-not $build.OutputDefExists) {
  $status = New-PipelineStatus `
    -Stage "cfx-pre" `
    -Status "BLOCKED" `
    -NextAction "Inspect the fetched CFX-Pre logs, then rebuild the prepared CFX def before solving." `
    -Details $build
  $status | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $localRunDir "pipeline-status.json") -Encoding ASCII
  $status
  return
}

if ($SkipSolve) {
  $status = New-PipelineStatus `
    -Stage "solve" `
    -Status "SKIPPED" `
    -NextAction "Run this pipeline again without -SkipSolve to create a verification result." `
    -Details $build
  $status | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $localRunDir "pipeline-status.json") -Encoding ASCII
  $status
  return
}

$solve = & (Join-Path $PSScriptRoot "run-dp145-ke-solve.ps1") -ConfigPath $ConfigPath -RunId $RunId -MaxElapsedTime $MaxElapsedTime -OutputRoot (Join-Path $localRunDir "solve")
if (-not $solve.ResultExists) {
  $status = New-PipelineStatus `
    -Stage "solve" `
    -Status "BLOCKED" `
    -NextAction "Inspect the fetched CFX solver stdout/stderr and .out file; do not run CSE optimization until a .res exists." `
    -Details $solve
  $status | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $localRunDir "pipeline-status.json") -Encoding ASCII
  $status
  return
}
$resultFile = [string]$solve.ResultFile

$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath (Join-Path $repoRoot "cfx\dp145_yplus_probe.cse") -RemoteDirectory $remoteRunDir
if (-not $SkipCse) {
  Copy-CfdToRemote -SshHost $config.sshHost -LocalPath (Join-Path $repoRoot "CSE_files\CW_8.cse") -RemoteDirectory $remoteRunDir
}

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfdPostExe = [string]$config.cfdPostExe
  resultFile = $resultFile
  remoteRunDir = $remoteRunDir
  yplusCse = (Join-Path $remoteRunDir "dp145_yplus_probe.cse")
  cwCse = (Join-Path $remoteRunDir "CW_8.cse")
  runCse = (-not $SkipCse)
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$yplusStdout = Join-Path `$p.remoteRunDir 'yplus_probe.stdout.txt'
`$yplusStderr = Join-Path `$p.remoteRunDir 'yplus_probe.stderr.txt'
`$cwStdout = Join-Path `$p.remoteRunDir 'cw_cse.stdout.txt'
`$cwStderr = Join-Path `$p.remoteRunDir 'cw_cse.stderr.txt'
`$summary = [ordered]@{
  YplusExitCode = `$null
  YplusCsv = Join-Path `$p.remoteRunDir 'dp145_yplus_probe.csv'
  CseExitCode = `$null
  HandoffJson = Join-Path `$p.remoteRunDir 'CW_8_ai_handoff.json'
  HandoffTxt = Join-Path `$p.remoteRunDir 'CW_8_ai_handoff.txt'
}
Push-Location `$p.remoteRunDir
try {
  & `$p.cfdPostExe -batch `$p.yplusCse `$p.resultFile > `$yplusStdout 2> `$yplusStderr
  `$summary.YplusExitCode = `$LASTEXITCODE
  if (`$p.runCse) {
    `$env:CSE_DISABLE_OPTIONAL_VISUALS = '1'
    & `$p.cfdPostExe -batch `$p.cwCse `$p.resultFile > `$cwStdout 2> `$cwStderr
    `$summary.CseExitCode = `$LASTEXITCODE
    Remove-Item Env:CSE_DISABLE_OPTIONAL_VISUALS -ErrorAction SilentlyContinue
  }
}
finally {
  Pop-Location
}
`$summary | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'post-summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null

foreach ($name in @(
  "post-summary.json",
  "dp145_yplus_probe.csv",
  "yplus_probe.stdout.txt",
  "yplus_probe.stderr.txt",
  "cw_cse.stdout.txt",
  "cw_cse.stderr.txt",
  "CW_8_ai_handoff.json",
  "CW_8_ai_handoff.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$postSummaryPath = Join-Path $localRunDir "post-summary.json"
$postSummary = if (Test-Path -LiteralPath $postSummaryPath) { Get-Content -Raw -LiteralPath $postSummaryPath | ConvertFrom-Json } else { $null }
if ((-not $SkipCse) -and (Test-Path -LiteralPath (Join-Path $localRunDir "CW_8_ai_handoff.json"))) {
  & (Join-Path $PSScriptRoot "analyze-cse-handoff.ps1") -HandoffJson (Join-Path $localRunDir "CW_8_ai_handoff.json") | Out-Host
}

$status = New-PipelineStatus `
  -Stage "complete" `
  -Status "DONE" `
  -NextAction "Review dp145_yplus_probe.csv and CW_8 recommendation outputs before promoting the k-epsilon branch." `
  -Details ([ordered]@{ Build = $build; Solve = $solve; Post = $postSummary; LocalRunDir = $localRunDir; PreparedDef = $preparedDef; ResultFile = $resultFile })
$status | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $localRunDir "pipeline-status.json") -Encoding ASCII
$status
