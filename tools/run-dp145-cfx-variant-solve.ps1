param(
  [ValidateSet("sst","ke")][string]$Variant = "sst",
  [string]$ProjectKey = "CODEX_TT_650_67MM_3_DP145_FULL_PROCESS",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_solve_runs"),
  [string]$RunId = ("dp145_" + $Variant + "_solve_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [string]$MaxElapsedTime = "30 [min]",
  [switch]$AllowKeUnverifiedMesh,
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$filesPath = [string]$project.filesPath
$cfxDir = Join-Path $filesPath "dp0\TFF\CFX"
$caseDef = Join-Path $cfxDir ("CODEX_DP145_full_{0}_physics.def" -f $Variant)
$runBase = Join-Path $cfxDir $RunId
$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId

$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxSolveExe = Join-Path $versionRoot "CFX\bin\cfx5solve.exe"

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfxSolveExe = $cfxSolveExe
  remoteRunDir = $remoteRunDir
  cfxDir = $cfxDir
  caseDef = $caseDef
  runBase = $runBase
  runId = $RunId
  maxElapsedTime = $MaxElapsedTime
  variant = $Variant
  allowKeUnverifiedMesh = [bool]$AllowKeUnverifiedMesh
  yplusCsv = (Join-Path $cfxDir "dp145_yplus_probe.csv")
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
function Get-YplusValue {
  param([string]`$CsvPath, [string]`$Name)
  if (-not (Test-Path -LiteralPath `$CsvPath)) { return `$null }
  try {
    `$rows = Import-Csv -LiteralPath `$CsvPath
    `$row = `$rows | Where-Object { `$_.expression -eq `$Name } | Select-Object -First 1
    if (`$row -and `$row.value -ne `$null -and `$row.value -ne '') { return [double]`$row.value }
  }
  catch {}
  return `$null
}
try {
  if (-not (Test-Path -LiteralPath `$p.cfxSolveExe)) { `$guardFailures.Add("CFX Solver not found: `$(`$p.cfxSolveExe)") }
  if (-not (Test-Path -LiteralPath `$p.caseDef)) { `$guardFailures.Add("Prepared CFX def not found: `$(`$p.caseDef). Run tools/build-dp145-cfx-variant.ps1 -Variant `$(`$p.variant).") }
  `$ypMin = Get-YplusValue `$p.yplusCsv 'Yplus Min All Walls'
  `$ypAve = Get-YplusValue `$p.yplusCsv 'Yplus Ave All Walls'
  `$ypMax = Get-YplusValue `$p.yplusCsv 'Yplus Max All Walls'
  if (`$p.variant -eq 'ke' -and -not `$p.allowKeUnverifiedMesh) {
    if (`$null -eq `$ypMin -or `$null -eq `$ypAve -or `$null -eq `$ypMax) {
      `$guardFailures.Add("k-epsilon solve blocked: no prior y+ probe found for this mesh. Run an SST/y+ verification first or pass -AllowKeUnverifiedMesh intentionally.")
    }
    elseif (`$ypMin -lt 30 -or `$ypAve -lt 30 -or `$ypAve -gt 150 -or `$ypMax -gt 300) {
      `$guardFailures.Add(("k-epsilon solve blocked: y+ not in wall-function screening band. min={0}, ave={1}, max={2}; required min>=30, ave 30-150, max<=300." -f `$ypMin, `$ypAve, `$ypMax))
    }
  }
  @(
    "Started: `$(Get-Date -Format o)",
    "Computer: `$env:COMPUTERNAME",
    "User: `$env:USERDOMAIN\`$env:USERNAME",
    "Variant: `$(`$p.variant)",
    "CFXSolve: `$(`$p.cfxSolveExe)",
    "CaseDef: `$(`$p.caseDef)",
    "RunBase: `$(`$p.runBase)",
    "MaxElapsedTime: `$(`$p.maxElapsedTime)",
    "YplusCsv: `$(`$p.yplusCsv)",
    "YplusMin: `$ypMin",
    "YplusAve: `$ypAve",
    "YplusMax: `$ypMax"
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
  Variant = `$p.variant
  ExitCode = `$exit
  ResultExists = `$resultExists
  OutExists = `$outExists
  ResultFile = `$resFile
  OutFile = `$outFile
  RemoteRunDir = `$p.remoteRunDir
  GuardFailures = @(`$guardFailures)
  Yplus = @{ min=`$ypMin; ave=`$ypAve; max=`$ypMax }
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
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
