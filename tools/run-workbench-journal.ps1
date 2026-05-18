param(
  [Parameter(Mandatory=$true)][string]$ProjectKey,
  [Parameter(Mandatory=$true)][string]$JournalPath,
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = (Get-Date -Format "yyyyMMdd_HHmmss"),
  [switch]$DryRun,
  [switch]$NoFetch
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Unknown ProjectKey: $ProjectKey" }
if (-not (Test-Path -LiteralPath $JournalPath)) { throw "Journal not found: $JournalPath" }

$remoteRunDir = Join-Path $config.remoteRunRoot ("workbench_" + $RunId)
$localRunDir = Join-Path $OutputRoot $RunId
$remoteJournal = Join-Path $remoteRunDir (Split-Path -Leaf $JournalPath)

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null" | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $JournalPath -RemoteDirectory $remoteRunDir

$remoteScript = @"
`$runDir = '$remoteRunDir'
`$runWb2 = '$($config.runWb2Exe)'
`$project = '$($project.projectPath)'
`$journal = '$remoteJournal'
`$stdout = Join-Path `$runDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$runDir 'runwb2.stderr.txt'
`$info = Join-Path `$runDir 'run-info.txt'
@(
  "Started: `$(Get-Date -Format o)",
  "Computer: `$env:COMPUTERNAME",
  "User: `$env:USERDOMAIN\`$env:USERNAME",
  "RunWB2: `$runWb2",
  "Project: `$project",
  "Journal: `$journal",
  "DryRun: $DryRun"
) | Set-Content -LiteralPath `$info -Encoding ASCII
if (-not (Test-Path -LiteralPath `$runWb2)) { throw "RunWB2 not found: `$runWb2" }
if (-not (Test-Path -LiteralPath `$project)) { throw "Project not found: `$project" }
if (-not (Test-Path -LiteralPath `$journal)) { throw "Journal not found: `$journal" }
if ('$DryRun' -eq 'True') {
  "DRY RUN ONLY" | Add-Content -LiteralPath `$info -Encoding ASCII
  [pscustomobject]@{ ProjectKey='$ProjectKey'; ExitCode=0; DryRun=`$true; RemoteRunDir=`$runDir } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path `$runDir 'summary.json') -Encoding ASCII
  return
}
`$sw = [Diagnostics.Stopwatch]::StartNew()
try {
  & `$runWb2 -F `$project -R `$journal -X > `$stdout 2> `$stderr
  `$exit = `$LASTEXITCODE
}
catch {
  `$exit = 9999
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
`$sw.Stop()
@(
  "ExitCode: `$exit",
  "ElapsedSec: `$([math]::Round(`$sw.Elapsed.TotalSeconds,2))",
  "Finished: `$(Get-Date -Format o)"
) | Add-Content -LiteralPath `$info -Encoding ASCII
[pscustomobject]@{
  ProjectKey = '$ProjectKey'
  ExitCode = `$exit
  ElapsedSec = [math]::Round(`$sw.Elapsed.TotalSeconds,2)
  RemoteRunDir = `$runDir
  Project = `$project
  Journal = `$journal
} | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path `$runDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir | Out-Null

if (-not $NoFetch) {
  New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
  foreach ($name in @("summary.json", "run-info.txt", "runwb2.stdout.txt", "runwb2.stderr.txt")) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
  }
}

Write-Host "Remote Workbench run dir: $remoteRunDir"
if (-not $NoFetch) { Write-Host "Local Workbench output dir: $localRunDir" }
