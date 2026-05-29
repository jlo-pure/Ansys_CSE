param(
  [Parameter(Mandatory=$true)][string]$ResultFile,
  [string]$ProjectKey = "CODEX_TT_650_67MM_3_DP145_FULL_PROCESS",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_solve_runs"),
  [string]$RunId = ("dp145_yplus_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$remoteRunDir = Join-Path $config.remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null" | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath (Join-Path $repoRoot "cfx\dp145_yplus_probe.cse") -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfdPostExe = [string]$config.cfdPostExe
  result = $ResultFile
  remoteRunDir = $remoteRunDir
  cse = (Join-Path $remoteRunDir "dp145_yplus_probe.cse")
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
`$stdout = Join-Path `$p.remoteRunDir "yplus_probe.stdout.txt"
`$stderr = Join-Path `$p.remoteRunDir "yplus_probe.stderr.txt"
`$info = Join-Path `$p.remoteRunDir "run-info.txt"
`$csv = Join-Path `$p.remoteRunDir "dp145_yplus_probe.csv"
`$exit = 0
@("Started: `$(Get-Date -Format o)", "Result: `$(`$p.result)", "CSE: `$(`$p.cse)") | Set-Content -LiteralPath `$info -Encoding ASCII
try {
  Push-Location `$p.remoteRunDir
  try {
    & `$p.cfdPostExe -batch `$p.cse `$p.result > `$stdout 2> `$stderr
    `$exit = `$LASTEXITCODE
  }
  finally {
    Pop-Location
  }
}
catch {
  `$exit = 9999
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
`$rows = @()
if (Test-Path -LiteralPath `$csv) {
  try { `$rows = @(Import-Csv -LiteralPath `$csv) } catch {}
}
function GetVal([string]`$name) {
  `$row = `$rows | Where-Object { `$_.expression -eq `$name } | Select-Object -First 1
  if (`$row -and `$row.value -ne '') { return [double]`$row.value }
  return `$null
}
`$ypMin = GetVal 'Yplus Min All Walls'
`$ypAve = GetVal 'Yplus Ave All Walls'
`$ypMax = GetVal 'Yplus Max All Walls'
`$keAccept = (`$ypMin -ne `$null -and `$ypAve -ne `$null -and `$ypMax -ne `$null -and `$ypMin -ge 30 -and `$ypAve -ge 30 -and `$ypAve -le 150 -and `$ypMax -le 300)
`$kePreferred = (`$ypMin -ne `$null -and `$ypAve -ne `$null -and `$ypMax -ne `$null -and `$ypMin -ge 30 -and `$ypAve -ge 50 -and `$ypAve -le 100 -and `$ypMax -le 150)
`$summary = [pscustomobject]@{
  ExitCode = `$exit
  CsvExists = Test-Path -LiteralPath `$csv
  Csv = `$csv
  ResultFile = `$p.result
  Yplus = @{ min = `$ypMin; ave = `$ypAve; max = `$ypMax }
  KEPassAcceptable = `$keAccept
  KEPassPreferred = `$kePreferred
  Recommendation = if (`$ypAve -ne `$null -and `$ypAve -lt 30) { "Mesh is too fine for high-Re k-epsilon wall functions; increase first-layer target and rerun SST/y+ probe." } elseif (`$ypMax -ne `$null -and `$ypMax -gt 300) { "Mesh has excessive local y+; reduce local first-layer target or use SST only." } elseif (`$keAccept) { "Acceptable for high-Re k-epsilon screening; preferred if average is 50-100 and max <=150." } else { "Y+ probe incomplete or out of screening range." }
}
@("ExitCode: `$exit", "CsvExists: `$(`$summary.CsvExists)", "YplusMin: `$ypMin", "YplusAve: `$ypAve", "YplusMax: `$ypMax", "Finished: `$(Get-Date -Format o)") | Add-Content -LiteralPath `$info -Encoding ASCII
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir "summary.json") -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
foreach ($name in @("summary.json", "run-info.txt", "dp145_yplus_probe.csv", "yplus_probe.stdout.txt", "yplus_probe.stderr.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}
Get-Content -Raw -LiteralPath (Join-Path $localRunDir "summary.json") | ConvertFrom-Json
