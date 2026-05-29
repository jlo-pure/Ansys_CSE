param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_solve_runs"),
  [string]$RunId = ("dp145_ke_solve_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$MaxElapsedTime = "30 [min]",
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq "CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: CODEX_TT_650_67MM_3_DP145_KE_YPLUS50" }

$readiness = & (Join-Path $PSScriptRoot "test-dp145-ke-branch.ps1") -ConfigPath $ConfigPath -PassThru
if (-not [bool]$readiness.MeshReadyForCfxRebuild) {
  throw ("DP145 KE branch is not ready for a solve. {0}" -f $readiness.Reason)
}

$filesPath = [string]$project.filesPath
$meshDef = Join-Path $filesPath "dp0\TFF\TS\TFF.def"
$cfxDir = Join-Path $filesPath "dp0\TFF\CFX"
$caseDef = Join-Path $cfxDir "CODEX_DP145_ke_yplus50_compressor_physics.def"
$runBase = Join-Path $cfxDir $RunId
$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId

$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxSolveExe = Join-Path $versionRoot "CFX\bin\cfx5solve.exe"

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfxSolveExe = $cfxSolveExe
  remoteRunDir = $remoteRunDir
  cfxDir = $cfxDir
  meshDef = $meshDef
  caseDef = $caseDef
  runBase = $runBase
  runId = $RunId
  maxElapsedTime = $MaxElapsedTime
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'cfx5solve.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'cfx5solve.stderr.txt'
`$info = Join-Path `$p.remoteRunDir 'run-info.txt'
`$summaryPath = Join-Path `$p.remoteRunDir 'summary.json'
`$outFile = "`$(`$p.runBase).out"
`$resFile = "`$(`$p.runBase).res"
`$exit = 0
`$guardFailures = New-Object System.Collections.Generic.List[string]
try {
  if (-not (Test-Path -LiteralPath `$p.cfxSolveExe)) { `$guardFailures.Add("CFX Solver not found: `$(`$p.cfxSolveExe)") }
  if (-not (Test-Path -LiteralPath `$p.meshDef)) { `$guardFailures.Add("Mesh def not found: `$(`$p.meshDef)") }
  if (-not (Test-Path -LiteralPath `$p.caseDef)) { `$guardFailures.Add("Prepared CFX def not found. Run tools/build-dp145-ke-cfx-case.ps1 after regenerating Turbo Mesh.") }
  if (`$guardFailures.Count -eq 0) {
    `$meshItem = Get-Item -LiteralPath `$p.meshDef
    `$caseItem = Get-Item -LiteralPath `$p.caseDef
    if (`$caseItem.LastWriteTime -lt `$meshItem.LastWriteTime) {
      `$guardFailures.Add("Prepared CFX def is older than TFF.def. Re-run tools/build-dp145-ke-cfx-case.ps1 before solving.")
    }
  }
  @(
    "Started: `$(Get-Date -Format o)",
    "Computer: `$env:COMPUTERNAME",
    "User: `$env:USERDOMAIN\`$env:USERNAME",
    "CFXSolve: `$(`$p.cfxSolveExe)",
    "CaseDef: `$(`$p.caseDef)",
    "RunBase: `$(`$p.runBase)",
    "MaxElapsedTime: `$(`$p.maxElapsedTime)"
  ) | Set-Content -LiteralPath `$info -Encoding ASCII
  if (`$guardFailures.Count -gt 0) {
    `$exit = 9001
    `$guardFailures | Set-Content -LiteralPath `$stderr -Encoding ASCII
  }
  else {
    `$sw = [Diagnostics.Stopwatch]::StartNew()
    Push-Location `$p.cfxDir
    try {
      & `$p.cfxSolveExe -batch -def `$p.caseDef -fullname `$p.runBase -chdir `$p.cfxDir -maxet `$p.maxElapsedTime > `$stdout 2> `$stderr
      `$exit = `$LASTEXITCODE
    }
    finally {
      Pop-Location
      `$sw.Stop()
    }
  }
}
catch {
  `$exit = 9999
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
`$resultExists = Test-Path -LiteralPath `$resFile
`$outExists = Test-Path -LiteralPath `$outFile
@(
  "ExitCode: `$exit",
  "ResultExists: `$resultExists",
  "OutExists: `$outExists",
  "ResultFile: `$resFile",
  "OutFile: `$outFile",
  "Finished: `$(Get-Date -Format o)"
) | Add-Content -LiteralPath `$info -Encoding ASCII
[pscustomobject]@{
  ExitCode = `$exit
  ResultExists = `$resultExists
  OutExists = `$outExists
  ResultFile = `$resFile
  OutFile = `$outFile
  RemoteRunDir = `$p.remoteRunDir
  GuardFailures = @(`$guardFailures)
} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null

if (-not $NoFetch) {
  New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
  foreach ($name in @("summary.json", "run-info.txt", "cfx5solve.stdout.txt", "cfx5solve.stderr.txt")) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
  }
  $summaryPath = Join-Path $localRunDir "summary.json"
  if (Test-Path -LiteralPath $summaryPath) {
    $summary = Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
    if ($summary.OutExists) {
      Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath $summary.OutFile -LocalPath (Join-Path $localRunDir (Split-Path -Leaf $summary.OutFile)) -Optional
    }
    $summary
  }
}

Write-Host "Remote CFX solve run dir: $remoteRunDir"
if (-not $NoFetch) { Write-Host "Local CFX solve output dir: $localRunDir" }
