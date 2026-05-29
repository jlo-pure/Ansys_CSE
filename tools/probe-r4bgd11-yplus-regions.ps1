param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.tmp.r4bgd11_tipfac045_pr220_cse.json"),
  [string]$ResultFile = "",
  [string]$CsePath = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx\r4bgd11_yplus_region_probe.cse"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "remote_runs"),
  [string]$RunId = ("r4bgd11_yplus_region_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$case = @($config.cfdpostCases | Where-Object { $_.component -eq "compressor" } | Select-Object -First 1)
if (-not $case) {
  $case = @($config.cfdpostCases | Select-Object -First 1)
}
if (-not $case -and [string]::IsNullOrWhiteSpace($ResultFile)) {
  throw "No CFD-Post case found in $ConfigPath and no ResultFile was supplied."
}

if ([string]::IsNullOrWhiteSpace($ResultFile)) {
  $ResultFile = [string]$case.result
}
$workDir = Split-Path -Parent $ResultFile
if (-not (Test-Path -LiteralPath $CsePath)) {
  throw "Missing local CSE probe: $CsePath"
}

$sshHost = [string]$config.sshHost
$remoteRunRoot = if ($config.remoteRunRoot) { [string]$config.remoteRunRoot } else { "C:\Users\ohara\codex_cse_runs" }
$cfdPostExe = [string]$config.cfdPostExe
$remoteRunDir = Join-Path $remoteRunRoot ("cfdpost_" + $RunId)
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

Invoke-CfdRemotePowerShell -SshHost $sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null" | Out-Null
Copy-CfdToRemote -SshHost $sshHost -LocalPath $CsePath -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfdPostExe = $cfdPostExe
  resultFile = $ResultFile
  workDir = $workDir
  remoteCse = (Join-Path $remoteRunDir (Split-Path -Leaf $CsePath))
  remoteRunDir = $remoteRunDir
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
`$ErrorActionPreference = 'Continue'
`$stdout = Join-Path `$p.remoteRunDir 'cfdpost.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'cfdpost.stderr.txt'
`$info = Join-Path `$p.remoteRunDir 'run-info.txt'
@(
  "Started: `$(Get-Date -Format o)",
  "Computer: `$env:COMPUTERNAME",
  "User: `$env:USERDOMAIN\`$env:USERNAME",
  "CFDPost: `$(`$p.cfdPostExe)",
  "CSE: `$(`$p.remoteCse)",
  "Result: `$(`$p.resultFile)",
  "Work: `$(`$p.workDir)"
) | Set-Content -LiteralPath `$info -Encoding ASCII

Push-Location `$p.workDir
try {
  & `$p.cfdPostExe -batch `$p.remoteCse `$p.resultFile > `$stdout 2> `$stderr
  `$exit = `$LASTEXITCODE
}
finally {
  Pop-Location
}

`$csv = Join-Path `$p.workDir 'r4bgd11_yplus_region_probe.csv'
`$remoteCsv = Join-Path `$p.remoteRunDir 'r4bgd11_yplus_region_probe.csv'
if (Test-Path -LiteralPath `$csv) {
  Copy-Item -LiteralPath `$csv -Destination `$remoteCsv -Force
}
@(
  "ExitCode: `$exit",
  "Csv: `$remoteCsv",
  "Finished: `$(Get-Date -Format o)"
) | Add-Content -LiteralPath `$info -Encoding ASCII
[pscustomobject]@{
  ExitCode = `$exit
  RemoteRunDir = `$p.remoteRunDir
  RemoteCsv = `$remoteCsv
  ResultFile = `$p.resultFile
  WorkDir = `$p.workDir
} | ConvertTo-Json -Depth 5
"@

$remoteSummaryText = (Invoke-CfdRemotePowerShell -SshHost $sshHost -Script $remoteScript) -join "`n"
$remoteSummary = $remoteSummaryText | ConvertFrom-Json

Copy-CfdFromRemote -SshHost $sshHost -RemotePath (Join-Path $remoteRunDir "r4bgd11_yplus_region_probe.csv") -LocalPath (Join-Path $localRunDir "r4bgd11_yplus_region_probe.csv")
Copy-CfdFromRemote -SshHost $sshHost -RemotePath (Join-Path $remoteRunDir "run-info.txt") -LocalPath (Join-Path $localRunDir "run-info.txt") -Optional
Copy-CfdFromRemote -SshHost $sshHost -RemotePath (Join-Path $remoteRunDir "cfdpost.stdout.txt") -LocalPath (Join-Path $localRunDir "cfdpost.stdout.txt") -Optional
Copy-CfdFromRemote -SshHost $sshHost -RemotePath (Join-Path $remoteRunDir "cfdpost.stderr.txt") -LocalPath (Join-Path $localRunDir "cfdpost.stderr.txt") -Optional

$csvPath = Join-Path $localRunDir "r4bgd11_yplus_region_probe.csv"
$rows = @(Import-Csv -LiteralPath $csvPath)
$ranked = @(
  $rows |
    Where-Object { $_.status -eq "OK" -and -not [string]::IsNullOrWhiteSpace($_.yplus_max) } |
    Sort-Object { [double]$_.yplus_max } -Descending
)

$summary = [ordered]@{
  generatedAtLocal = (Get-Date -Format s)
  runId = $RunId
  resultFile = $ResultFile
  localRunDir = (Resolve-Path -LiteralPath $localRunDir).Path
  remoteRunDir = [string]$remoteSummary.RemoteRunDir
  exitCode = [int]$remoteSummary.ExitCode
  topRegions = @($ranked | Select-Object -First 12 region, area_m2, yplus_avg, yplus_max)
}
$summaryPath = Join-Path $localRunDir "summary.json"
$summary | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $summaryPath -Encoding ASCII

$summaryObject = [pscustomobject]$summary
$summaryObject | Format-List generatedAtLocal,runId,resultFile,localRunDir,remoteRunDir,exitCode
$ranked | Select-Object -First 12 region, area_m2, yplus_avg, yplus_max | Format-Table -AutoSize
