param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [Parameter(Mandatory=$true)][string]$RemoteRunDir,
  [Parameter(Mandatory=$true)][string]$RemoteJournal,
  [Parameter(Mandatory=$true)][string]$SourceDef,
  [Parameter(Mandatory=$true)][string]$OutputCfx,
  [Parameter(Mandatory=$true)][string]$OutputDef,
  [string]$LocalOutputDir = (Join-Path (Split-Path -Parent $PSScriptRoot) (Join-Path "cfx_build_runs" (Split-Path -Leaf $RemoteRunDir))),
  [int]$TimeoutSec = 600,
  [int]$JournalStartDeadlineSec = 180,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }
if ($JournalStartDeadlineSec -lt 30) { throw "JournalStartDeadlineSec must be at least 30." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$taskName = "Codex_R4BGD11_KE_Build_Once"
$runWb2 = [string]$config.runWb2Exe
$projectPath = [string]$project.projectPath
$projectDir = Split-Path -Parent $projectPath
$remoteLauncher = Join-Path $RemoteRunDir "codex_interactive_workbench_journal_once.ps1"

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  taskName = $taskName
  runWb2 = $runWb2
  projectPath = $projectPath
  projectDir = $projectDir
  remoteRunDir = $RemoteRunDir
  remoteJournal = $RemoteJournal
  sourceDef = $SourceDef
  outputCfx = $OutputCfx
  outputDef = $OutputDef
  timeoutSec = $TimeoutSec
  journalStartDeadlineSec = $JournalStartDeadlineSec
  launcher = $remoteLauncher
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
if (-not (Test-Path -LiteralPath `$p.runWb2)) { throw "RunWB2 not found: `$(`$p.runWb2)" }
if (-not (Test-Path -LiteralPath `$p.projectPath)) { throw "Project not found: `$(`$p.projectPath)" }
if (-not (Test-Path -LiteralPath `$p.remoteJournal)) { throw "Journal not found: `$(`$p.remoteJournal)" }
if (-not (Test-Path -LiteralPath `$p.sourceDef)) { throw "Source DEF not found: `$(`$p.sourceDef)" }

foreach (`$staleName in @(
  "interactive_summary.json",
  "interactive_launcher.log",
  "runwb2.interactive.stdout.txt",
  "runwb2.interactive.stderr.txt",
  "workbench_status.txt",
  "workbench_error.txt"
)) {
  Remove-Item -LiteralPath (Join-Path `$p.remoteRunDir `$staleName) -Force -ErrorAction SilentlyContinue
}

`$launcherBody = @'
`$ErrorActionPreference = "Continue"
`$ProgressPreference = "SilentlyContinue"
`$runWb2 = "__RUNWB2__"
`$projectPath = "__PROJECT__"
`$projectDir = "__PROJECTDIR__"
`$journal = "__JOURNAL__"
`$runDir = "__RUNDIR__"
`$sourceDef = "__SOURCEDEF__"
`$outputCfx = "__OUTPUTCFX__"
`$outputDef = "__OUTPUTDEF__"
`$timeoutSec = __TIMEOUTSEC__
`$journalStartDeadlineSec = __STARTDEADLINESEC__
`$stdout = Join-Path `$runDir "runwb2.interactive.stdout.txt"
`$stderr = Join-Path `$runDir "runwb2.interactive.stderr.txt"
`$launcherLog = Join-Path `$runDir "interactive_launcher.log"
`$summaryPath = Join-Path `$runDir "interactive_summary.json"
`$statusPath = Join-Path `$runDir "workbench_status.txt"
`$errorPath = Join-Path `$runDir "workbench_error.txt"

function Write-Log {
  param([string]`$Message)
  ("[{0}] {1}" -f (Get-Date -Format o), `$Message) | Tee-Object -FilePath `$launcherLog -Append
}

function Get-ChildProcessIds {
  param([int]`$ParentId)
  `$children = @(Get-CimInstance Win32_Process | Where-Object { [int]`$_.ParentProcessId -eq `$ParentId })
  foreach (`$child in `$children) {
    [int]`$child.ProcessId
    Get-ChildProcessIds -ParentId ([int]`$child.ProcessId)
  }
}

function Stop-ProcessTree {
  param([int]`$RootProcessId)
  `$ids = @()
  `$ids += @(Get-ChildProcessIds -ParentId `$RootProcessId)
  `$ids += `$RootProcessId
  `$stopped = @()
  foreach (`$id in (`$ids | Select-Object -Unique | Sort-Object -Descending)) {
    `$proc = Get-Process -Id `$id -ErrorAction SilentlyContinue
    if (-not `$proc) { continue }
    try {
      Stop-Process -Id `$id -Force -ErrorAction SilentlyContinue
      `$stopped += [pscustomobject]@{ ProcessId = `$id; Name = `$proc.ProcessName }
    }
    catch {
      `$stopped += [pscustomobject]@{ ProcessId = `$id; Name = `$proc.ProcessName; Error = `$_.Exception.Message }
    }
  }
  return `$stopped
}

function Write-Summary {
  param(
    [int]`$ExitCode,
    [bool]`$TimedOut,
    [bool]`$JournalStarted,
    [string]`$FailureReason,
    [object[]]`$StoppedProcesses,
    [datetime]`$StartedAt,
    [int]`$WorkbenchProcessId
  )
  `$sourceHashAfter = if (Test-Path -LiteralPath `$sourceDef) { (Get-FileHash -LiteralPath `$sourceDef -Algorithm SHA256).Hash } else { `$null }
  `$summary = [pscustomobject]@{
    ExitCode = `$ExitCode
    TimedOut = `$TimedOut
    JournalStarted = `$JournalStarted
    FailureReason = `$FailureReason
    DurationSec = [math]::Round(((Get-Date) - `$StartedAt).TotalSeconds, 2)
    LaunchMode = "InteractiveScheduledTask"
    User = "`$env:USERDOMAIN\`$env:USERNAME"
    SessionName = `$env:SESSIONNAME
    RunWB2 = `$runWb2
    Project = `$projectPath
    Journal = `$journal
    RemoteRunDir = `$runDir
    SourceDef = `$sourceDef
    SourceDefHashBefore = `$script:sourceHashBefore
    SourceDefHashAfter = `$sourceHashAfter
    SourceDefUnchanged = (`$script:sourceHashBefore -eq `$sourceHashAfter)
    OutputCfx = `$outputCfx
    OutputDef = `$outputDef
    OutputCfxExists = Test-Path -LiteralPath `$outputCfx
    OutputDefExists = Test-Path -LiteralPath `$outputDef
    OutputCfxSize = if (Test-Path -LiteralPath `$outputCfx) { (Get-Item -LiteralPath `$outputCfx).Length } else { 0 }
    OutputDefSize = if (Test-Path -LiteralPath `$outputDef) { (Get-Item -LiteralPath `$outputDef).Length } else { 0 }
    WorkbenchProcessId = `$WorkbenchProcessId
    StoppedProcesses = @(`$StoppedProcesses)
    WorkbenchStatusTail = if (Test-Path -LiteralPath `$statusPath) { (Get-Content -LiteralPath `$statusPath -Tail 160) -join [Environment]::NewLine } else { "" }
    WorkbenchErrorTail = if (Test-Path -LiteralPath `$errorPath) { (Get-Content -LiteralPath `$errorPath -Tail 160) -join [Environment]::NewLine } else { "" }
    StdoutTail = if (Test-Path -LiteralPath `$stdout) { (Get-Content -LiteralPath `$stdout -Tail 160) -join [Environment]::NewLine } else { "" }
    StderrTail = if (Test-Path -LiteralPath `$stderr) { (Get-Content -LiteralPath `$stderr -Tail 160) -join [Environment]::NewLine } else { "" }
  }
  `$summary | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath `$summaryPath -Encoding ASCII
}

`$startedAt = Get-Date
`$script:sourceHashBefore = if (Test-Path -LiteralPath `$sourceDef) { (Get-FileHash -LiteralPath `$sourceDef -Algorithm SHA256).Hash } else { `$null }
`$stoppedProcesses = @()
try {
  Remove-Item -LiteralPath `$summaryPath, `$stdout, `$stderr, `$launcherLog -Force -ErrorAction SilentlyContinue
  foreach (`$proxyName in @("no_proxy","NO_PROXY","http_proxy","HTTP_PROXY","https_proxy","HTTPS_PROXY","all_proxy","ALL_PROXY")) {
    Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
  }
  Write-Log "launcher started user=`$env:USERDOMAIN\`$env:USERNAME session=`$env:SESSIONNAME"
  `$args = @("-F", `$projectPath, "-R", `$journal, "-X")
  `$proc = Start-Process -FilePath `$runWb2 -ArgumentList `$args -WorkingDirectory `$projectDir -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr -WindowStyle Normal
  Write-Log ("started RunWB2 pid={0}" -f `$proc.Id)
  `$journalStarted = `$false
  `$deadline = (Get-Date).AddSeconds(`$journalStartDeadlineSec)
  while ((Get-Date) -lt `$deadline) {
    if (Test-Path -LiteralPath `$statusPath) {
      `$journalStarted = `$true
      Write-Log "journal status file detected"
      break
    }
    if (`$proc.HasExited) { break }
    Start-Sleep -Seconds 2
    try { `$proc.Refresh() } catch {}
  }
  if (-not `$journalStarted) {
    `$stoppedProcesses = @(Stop-ProcessTree -RootProcessId `$proc.Id)
    Write-Log "journal did not start before deadline; process tree stopped"
    Write-Summary -ExitCode 9102 -TimedOut:`$false -JournalStarted:`$false -FailureReason "Workbench journal did not create workbench_status.txt before deadline." -StoppedProcesses `$stoppedProcesses -StartedAt `$startedAt -WorkbenchProcessId `$proc.Id
    exit 2
  }
  if (-not `$proc.WaitForExit([Math]::Max(1, `$timeoutSec) * 1000)) {
    `$stoppedProcesses = @(Stop-ProcessTree -RootProcessId `$proc.Id)
    Write-Log "Workbench timed out; process tree stopped"
    Write-Summary -ExitCode 9999 -TimedOut:`$true -JournalStarted:`$true -FailureReason "Workbench did not exit before TimeoutSec." -StoppedProcesses `$stoppedProcesses -StartedAt `$startedAt -WorkbenchProcessId `$proc.Id
    exit 3
  }
  `$exitCode = if (`$null -ne `$proc.ExitCode) { [int]`$proc.ExitCode } else { 0 }
  Write-Log ("Workbench exited code={0}" -f `$exitCode)
  `$failure = if (`$exitCode -eq 0) { "" } else { "RunWB2 exited nonzero." }
  Write-Summary -ExitCode `$exitCode -TimedOut:`$false -JournalStarted:`$true -FailureReason `$failure -StoppedProcesses @() -StartedAt `$startedAt -WorkbenchProcessId `$proc.Id
  exit `$exitCode
}
catch {
  Write-Log ("launcher exception: " + `$_.Exception.Message)
  Write-Summary -ExitCode 9998 -TimedOut:`$false -JournalStarted:(Test-Path -LiteralPath `$statusPath) -FailureReason `$_.Exception.Message -StoppedProcesses `$stoppedProcesses -StartedAt `$startedAt -WorkbenchProcessId 0
  exit 4
}
'@

`$launcherBody = `$launcherBody.Replace('__RUNWB2__', `$p.runWb2).
  Replace('__PROJECT__', `$p.projectPath).
  Replace('__PROJECTDIR__', `$p.projectDir).
  Replace('__JOURNAL__', `$p.remoteJournal).
  Replace('__RUNDIR__', `$p.remoteRunDir).
  Replace('__SOURCEDEF__', `$p.sourceDef).
  Replace('__OUTPUTCFX__', `$p.outputCfx).
  Replace('__OUTPUTDEF__', `$p.outputDef).
  Replace('__TIMEOUTSEC__', [string]`$p.timeoutSec).
  Replace('__STARTDEADLINESEC__', [string]`$p.journalStartDeadlineSec)
`$launcherBody | Set-Content -LiteralPath `$p.launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$p.taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
`$action = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + `$p.launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$p.taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$p.taskName

`$summary = Join-Path `$p.remoteRunDir "interactive_summary.json"
`$pollDeadline = (Get-Date).AddSeconds([Math]::Max([int]`$p.timeoutSec, [int]`$p.journalStartDeadlineSec) + 45)
while ((Get-Date) -lt `$pollDeadline) {
  if (Test-Path -LiteralPath `$summary) { break }
  Start-Sleep -Seconds 2
}
`$task = Get-ScheduledTask -TaskName `$p.taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$p.taskName } else { `$null }
try { Unregister-ScheduledTask -TaskName `$p.taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}

if (-not (Test-Path -LiteralPath `$summary)) {
  `$needleJournal = [regex]::Escape(`$p.remoteJournal)
  `$needleProject = [regex]::Escape(`$p.projectPath)
  `$roots = @(Get-CimInstance Win32_Process | Where-Object {
    `$cmd = [string]`$_.CommandLine
    `$cmd -match `$needleJournal -or (`$cmd -match `$needleProject -and `$_.Name -in @("RunWB2.exe","AnsysFW.exe","AnsysFWW.exe"))
  })
  `$ids = New-Object System.Collections.Generic.HashSet[int]
  foreach (`$r in `$roots) { [void]`$ids.Add([int]`$r.ProcessId) }
  `$changed = `$true
  while (`$changed) {
    `$changed = `$false
    foreach (`$proc in @(Get-CimInstance Win32_Process)) {
      if (`$ids.Contains([int]`$proc.ParentProcessId) -and -not `$ids.Contains([int]`$proc.ProcessId)) {
        [void]`$ids.Add([int]`$proc.ProcessId)
        `$changed = `$true
      }
    }
  }
  `$stopped = @()
  foreach (`$id in `$ids) {
    `$proc = Get-Process -Id `$id -ErrorAction SilentlyContinue
    if (-not `$proc) { continue }
    Stop-Process -Id `$id -Force -ErrorAction SilentlyContinue
    `$stopped += [pscustomobject]@{ ProcessId = `$id; Name = `$proc.ProcessName }
  }
  [pscustomobject]@{
    ExitCode = 9101
    TimedOut = `$true
    JournalStarted = Test-Path -LiteralPath (Join-Path `$p.remoteRunDir "workbench_status.txt")
    FailureReason = "Interactive scheduled task did not write interactive_summary.json before polling deadline."
    LaunchMode = "InteractiveScheduledTask"
    Project = `$p.projectPath
    Journal = `$p.remoteJournal
    RemoteRunDir = `$p.remoteRunDir
    TaskState = if (`$task) { `$task.State.ToString() } else { "" }
    TaskLastResult = if (`$info) { `$info.LastTaskResult } else { "" }
    StoppedProcesses = @(`$stopped)
  } | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$summary -Encoding ASCII
}
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $RemoteRunDir | Out-Null

New-Item -ItemType Directory -Force -Path $LocalOutputDir | Out-Null
foreach ($name in @(
    "interactive_summary.json",
    "interactive_launcher.log",
    "runwb2.interactive.stdout.txt",
    "runwb2.interactive.stderr.txt",
    "workbench_status.txt",
    "workbench_error.txt"
  )) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $RemoteRunDir $name) -LocalPath (Join-Path $LocalOutputDir $name) -Optional
}

$summaryPath = Join-Path $LocalOutputDir "interactive_summary.json"
if (-not (Test-Path -LiteralPath $summaryPath)) {
  throw "Interactive Workbench summary was not fetched: $summaryPath"
}

$summary = Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
if ($PassThru) { return $summary }
$summary
