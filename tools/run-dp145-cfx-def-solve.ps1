param(
  [Parameter(Mandatory=$true)][string]$CaseDef,
  [string]$RunId = ("dp145_cfx_solve_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$ProjectKey = "CODEX_TT_650_67MM_3_DP145_FULL_PROCESS",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_solve_runs"),
  [string]$MaxElapsedTime = "30 [min]",
  [int]$ElementCount = 0,
  [int]$ElementsPerCore = 60000,
  [int]$MinCores = 1,
  [int]$MaxCores = 12,
  [int]$Cores = 0,
  [string]$InitialFile = "",
  [ValidateSet("InitialFile","ContinueFromFile")][string]$RestartMode = "InitialFile",
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$cfxDir = Join-Path ([string]$project.filesPath) "dp0\TFF\CFX"
$runBase = Join-Path $cfxDir $RunId
$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxSolveExe = Join-Path $versionRoot "CFX\bin\cfx5solve.exe"

if ($MinCores -lt 1) { throw "MinCores must be at least 1." }
if ($MaxCores -lt $MinCores) { throw "MaxCores must be >= MinCores." }
if ($Cores -lt 0) { throw "Cores cannot be negative." }
if ($InitialFile -and $InitialFile.Trim().Length -eq 0) { $InitialFile = "" }
if ($Cores -eq 0) {
  if ($ElementCount -gt 0) {
    if ($ElementsPerCore -lt 1) { throw "ElementsPerCore must be positive." }
    $Cores = [math]::Floor($ElementCount / $ElementsPerCore)
  }
  else {
    $Cores = $MinCores
  }
}
if ($Cores -lt $MinCores) { $Cores = $MinCores }
if ($Cores -gt $MaxCores) { $Cores = $MaxCores }

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfxSolveExe = $cfxSolveExe
  caseDef = $CaseDef
  cfxDir = $cfxDir
  runBase = $runBase
  remoteRunDir = $remoteRunDir
  maxElapsedTime = $MaxElapsedTime
  elementCount = $ElementCount
  elementsPerCore = $ElementsPerCore
  minCores = $MinCores
  maxCores = $MaxCores
  cores = $Cores
  initialFile = $InitialFile
  restartMode = $RestartMode
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir "cfx5solve.stdout.txt"
`$stderr = Join-Path `$p.remoteRunDir "cfx5solve.stderr.txt"
`$info = Join-Path `$p.remoteRunDir "run-info.txt"
`$outFile = "`$(`$p.runBase).out"
`$resFile = "`$(`$p.runBase).res"
`$exit = 0
`$failures = New-Object System.Collections.Generic.List[string]
if (-not (Test-Path -LiteralPath `$p.cfxSolveExe)) { `$failures.Add("CFX Solver not found: `$(`$p.cfxSolveExe)") }
if (-not (Test-Path -LiteralPath `$p.caseDef)) { `$failures.Add("CFX def not found: `$(`$p.caseDef)") }
if (-not [string]::IsNullOrWhiteSpace([string]`$p.initialFile) -and -not (Test-Path -LiteralPath `$p.initialFile)) { `$failures.Add("Initial result file not found: `$(`$p.initialFile)") }
@(
  "Started: `$(Get-Date -Format o)",
  "CaseDef: `$(`$p.caseDef)",
  "RunBase: `$(`$p.runBase)",
  "MaxElapsedTime: `$(`$p.maxElapsedTime)",
  "ElementCount: `$(`$p.elementCount)",
  "Cores: `$(`$p.cores)",
  "InitialFile: `$(`$p.initialFile)",
  "RestartMode: `$(`$p.restartMode)"
) | Set-Content -LiteralPath `$info -Encoding ASCII
try {
  if (`$failures.Count -gt 0) {
    `$exit = 9001
    `$failures | Set-Content -LiteralPath `$stderr -Encoding ASCII
  }
  else {
    `$sw = [Diagnostics.Stopwatch]::StartNew()
    Push-Location `$p.cfxDir
    try {
      `$solveArgs = @("-batch", "-def", `$p.caseDef, "-fullname", `$p.runBase, "-chdir", `$p.cfxDir, "-maxet", `$p.maxElapsedTime)
      if (-not [string]::IsNullOrWhiteSpace([string]`$p.initialFile)) {
        if ([string]`$p.restartMode -eq "ContinueFromFile") {
          `$solveArgs += @("-continue-from-file", [string]`$p.initialFile)
        }
        else {
          `$solveArgs += @("-initial-file", [string]`$p.initialFile)
        }
      }
      if ([int]`$p.cores -gt 1) {
        `$solveArgs += @("-parallel", "-par-local", "-partition", [string]`$p.cores)
      }
      & `$p.cfxSolveExe @solveArgs > `$stdout 2> `$stderr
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
`$summary = [pscustomobject]@{
  ExitCode = `$exit
  ResultExists = Test-Path -LiteralPath `$resFile
  OutExists = Test-Path -LiteralPath `$outFile
  ResultFile = `$resFile
  OutFile = `$outFile
  CaseDef = `$p.caseDef
  RemoteRunDir = `$p.remoteRunDir
  ElementCount = [int]`$p.elementCount
  Cores = [int]`$p.cores
  InitialFile = [string]`$p.initialFile
  RestartMode = [string]`$p.restartMode
  Parallel = ([int]`$p.cores -gt 1)
  GuardFailures = @(`$failures)
}
@(
  "ExitCode: `$exit",
  "ResultExists: `$(`$summary.ResultExists)",
  "OutExists: `$(`$summary.OutExists)",
  "ResultFile: `$resFile",
  "OutFile: `$outFile",
  "Cores: `$(`$p.cores)",
  "InitialFile: `$(`$p.initialFile)",
  "RestartMode: `$(`$p.restartMode)",
  "Finished: `$(Get-Date -Format o)"
) | Add-Content -LiteralPath `$info -Encoding ASCII
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir "summary.json") -Encoding ASCII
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
