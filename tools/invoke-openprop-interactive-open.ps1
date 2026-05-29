param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectPath = "C:\ansys_projects\openprop_bladeeditor_param_probe_20260522_191503\OPENPROP_BLADEEDITOR_PARAM_PROBE.wbpj",
  [int]$WaitSeconds = 120,
  [int]$CaptureWaitSeconds = 15,
  [switch]$CaptureOnly,
  [switch]$NoCapture,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 10) { throw "WaitSeconds must be at least 10." }
if ($CaptureWaitSeconds -lt 3) { throw "CaptureWaitSeconds must be at least 3." }

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$runId = "openprop_interactive_open_" + (Get-Date -Format "yyyyMMdd_HHmmss")
$localRunDir = Join-Path (Join-Path $repoRoot "workbench_runs") $runId
$remoteControlDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_interactive_open") $runId
$localHelper = Join-Path $PSScriptRoot "capture-r4bgd11-visual-proof.ps1"
$remoteHelper = Join-Path $remoteControlDir (Split-Path -Leaf $localHelper)

New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

function ConvertTo-RemoteSingleQuotedString {
  param([string]$Value)
  return "'" + ($Value -replace "'", "''") + "'"
}

function Get-RemoteAnsysProcessSnapshot {
  param([string]$SshHost)
  $remoteScript = @"
`$targetNames = @("RunWB2.exe", "AnsysFWW.exe", "AnsysWBU.exe", "ansyscl.exe", "DesignModeler.exe", "BladeEditor.exe", "agt.exe", "dm.exe")
`$rows = @(
  Get-CimInstance Win32_Process |
    Where-Object { `$targetNames -contains `$_.Name } |
    ForEach-Object {
      `$created = `$null
      try {
        if (`$_.CreationDate -is [datetime]) {
          `$created = `$_.CreationDate.ToString("o")
        }
        else {
          `$created = [Management.ManagementDateTimeConverter]::ToDateTime([string]`$_.CreationDate).ToString("o")
        }
      }
      catch {
        `$created = [string]`$_.CreationDate
      }
      [pscustomobject]@{
        Name = `$_.Name
        ProcessId = [int]`$_.ProcessId
        ParentProcessId = [int]`$_.ParentProcessId
        CreationDate = `$created
        CommandLine = `$_.CommandLine
      }
    } |
    Sort-Object Name, ProcessId
)
ConvertTo-Json -InputObject `$rows -Depth 6
"@
  $json = (Invoke-CfdRemotePowerShell -SshHost $SshHost -Script $remoteScript) -join "`n"
  return @(ConvertFrom-CfdJsonArray -Json $json)
}

function Get-ProcessKey {
  param($Row)
  return ("{0}|{1}|{2}" -f ([string]$Row.Name).ToLowerInvariant(), [int]$Row.ProcessId, [string]$Row.CreationDate)
}

$beforeRows = @(Get-RemoteAnsysProcessSnapshot -SshHost $config.sshHost)
$beforeKeys = @{}
foreach ($row in $beforeRows) {
  $beforeKeys[(Get-ProcessKey $row)] = $true
}

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteControlDir' | Out-Null" | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localHelper -RemoteDirectory $remoteControlDir

$runWb2Literal = ConvertTo-RemoteSingleQuotedString -Value ([string]$config.runWb2Exe)
$projectPathLiteral = ConvertTo-RemoteSingleQuotedString -Value $ProjectPath
$projectDirLiteral = ConvertTo-RemoteSingleQuotedString -Value (Split-Path -Parent $ProjectPath)
$controlDirLiteral = ConvertTo-RemoteSingleQuotedString -Value $remoteControlDir
$helperLiteral = ConvertTo-RemoteSingleQuotedString -Value $remoteHelper
$openTaskLiteral = ConvertTo-RemoteSingleQuotedString -Value ("Codex_OpenProp_Open_" + (Get-Date -Format "HHmmss"))
$captureTaskLiteral = ConvertTo-RemoteSingleQuotedString -Value ("Codex_OpenProp_Capture_" + (Get-Date -Format "HHmmss"))
$targetPatternLiteral = ConvertTo-RemoteSingleQuotedString -Value "OPENPROP_BLADEEDITOR_PARAM_PROBE|OPENPROP_NDF_PARAMETER_AUDIT|openprop_bladeeditor|OpenProp|op_0057"
$windowPatternLiteral = ConvertTo-RemoteSingleQuotedString -Value "DesignModeler|BladeEditor|Workbench|Geometry Editor|AnsysFWW|RunWB2"
$visualPatternLiteral = ConvertTo-RemoteSingleQuotedString -Value "DesignModeler|BladeEditor|AnsysWBU|Geometry Editor"
$allowPatternLiteral = ConvertTo-RemoteSingleQuotedString -Value "AnsysFWW|AnsysWBU|DesignModeler|BladeEditor|agt|dm|RunWB2"
$noCaptureLiteral = if ($NoCapture.IsPresent) { '$true' } else { '$false' }
$captureOnlyLiteral = if ($CaptureOnly.IsPresent) { '$true' } else { '$false' }

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = $controlDirLiteral
`$runWb2 = $runWb2Literal
`$projectPath = $projectPathLiteral
`$projectDir = $projectDirLiteral
`$helper = $helperLiteral
`$openTaskName = $openTaskLiteral
`$captureTaskName = $captureTaskLiteral
`$targetPattern = $targetPatternLiteral
`$windowPattern = $windowPatternLiteral
`$visualPattern = $visualPatternLiteral
`$allowPattern = $allowPatternLiteral
`$skipCapture = $noCaptureLiteral
`$captureOnly = $captureOnlyLiteral
`$captureRoot = Join-Path `$controlDir 'captures'
`$openLog = Join-Path `$controlDir 'open_project.log'
`$captureLog = Join-Path `$controlDir 'capture.log'
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'

if (-not `$captureOnly -and -not (Test-Path -LiteralPath `$runWb2)) { throw "RunWB2 not found: `$runWb2" }
if (-not `$captureOnly -and -not (Test-Path -LiteralPath `$projectPath)) { throw "Project not found: `$projectPath" }
if (-not `$skipCapture -and -not (Test-Path -LiteralPath `$helper)) { throw "Capture helper not found: `$helper" }

New-Item -ItemType Directory -Force -Path `$controlDir | Out-Null
Remove-Item -LiteralPath `$openLog, `$captureLog -Force -ErrorAction SilentlyContinue

`$openTask = `$null
`$openInfo = `$null
if (-not `$captureOnly) {
  `$openLauncher = Join-Path `$controlDir 'codex_open_openprop_project_once.ps1'
  `$openBody = @'
`$ErrorActionPreference = "Continue"
"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append
try {
  `$args = @("-F", "__PROJECT__")
  `$proc = Start-Process -FilePath "__RUNWB2__" -ArgumentList `$args -WorkingDirectory "__PROJECTDIR__" -PassThru -WindowStyle Normal
  "started RunWB2 pid=`$(`$proc.Id)" | Tee-Object -FilePath "__LOG__" -Append
  exit 0
}
catch {
  (`$_.Exception.Message) | Tee-Object -FilePath "__LOG__" -Append
  exit 1
}
'@
  `$openBody = `$openBody.Replace('__RUNWB2__', `$runWb2).Replace('__PROJECT__', `$projectPath).Replace('__PROJECTDIR__', `$projectDir).Replace('__LOG__', `$openLog)
  `$openBody | Set-Content -LiteralPath `$openLauncher -Encoding ASCII

  try { Unregister-ScheduledTask -TaskName `$openTaskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
  `$openAction = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + `$openLauncher + '"')
  `$openTrigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
  `$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
  Register-ScheduledTask -TaskName `$openTaskName -Action `$openAction -Trigger `$openTrigger -Principal `$principal -Force | Out-Null
  Start-ScheduledTask -TaskName `$openTaskName
  Start-Sleep -Seconds 10

  `$openTask = Get-ScheduledTask -TaskName `$openTaskName -ErrorAction SilentlyContinue
  `$openInfo = if (`$openTask) { Get-ScheduledTaskInfo -TaskName `$openTaskName } else { `$null }
  try { Unregister-ScheduledTask -TaskName `$openTaskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
}
else {
  "capture-only mode `$(Get-Date -Format s)" | Set-Content -LiteralPath `$openLog -Encoding ASCII
  `$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
}

Start-Sleep -Seconds $WaitSeconds

`$captureFiles = @()
`$latestCapture = ''
`$captureTask = `$null
`$captureInfo = `$null
if (-not `$skipCapture) {
  `$captureLauncher = Join-Path `$controlDir 'codex_capture_openprop_once.ps1'
  `$captureBody = @'
`$ErrorActionPreference = "Continue"
"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append
try {
  & "__HELPER__" -OutputRoot "__CAPTURE_ROOT__" -TargetTitlePattern "__TARGET_PATTERN__" -WindowTitlePattern "__WINDOW_PATTERN__" -VisualWindowPattern "__VISUAL_PATTERN__" -VisualProcessAllowPattern "__ALLOW_PATTERN__" *>&1 | Tee-Object -FilePath "__LOG__" -Append
  "launcher finished `$(Get-Date -Format s)" | Tee-Object -FilePath "__LOG__" -Append
  exit 0
}
catch {
  (`$_.Exception.Message) | Tee-Object -FilePath "__LOG__" -Append
  exit 1
}
'@
  `$captureBody = `$captureBody.Replace('__HELPER__', `$helper).Replace('__CAPTURE_ROOT__', `$captureRoot).Replace('__TARGET_PATTERN__', `$targetPattern).Replace('__WINDOW_PATTERN__', `$windowPattern).Replace('__VISUAL_PATTERN__', `$visualPattern).Replace('__ALLOW_PATTERN__', `$allowPattern).Replace('__LOG__', `$captureLog)
  `$captureBody | Set-Content -LiteralPath `$captureLauncher -Encoding ASCII

  try { Unregister-ScheduledTask -TaskName `$captureTaskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
  `$captureAction = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + `$captureLauncher + '"')
  `$captureTrigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
  Register-ScheduledTask -TaskName `$captureTaskName -Action `$captureAction -Trigger `$captureTrigger -Principal `$principal -Force | Out-Null
  Start-ScheduledTask -TaskName `$captureTaskName
  Start-Sleep -Seconds $CaptureWaitSeconds
  `$captureTask = Get-ScheduledTask -TaskName `$captureTaskName -ErrorAction SilentlyContinue
  `$captureInfo = if (`$captureTask) { Get-ScheduledTaskInfo -TaskName `$captureTaskName } else { `$null }
  `$latest = if (Test-Path -LiteralPath `$captureRoot) { Get-ChildItem -LiteralPath `$captureRoot -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1 } else { `$null }
  if (`$latest) {
    `$latestCapture = `$latest.FullName
    `$captureFiles = @(Get-ChildItem -LiteralPath `$latest.FullName -File | Sort-Object Name | ForEach-Object {
      [pscustomobject]@{ RemotePath = `$_.FullName; Length = [int64]`$_.Length }
    })
  }
}

`$logFiles = @()
foreach (`$path in @(`$openLog, `$captureLog)) {
  if (Test-Path -LiteralPath `$path) {
    `$item = Get-Item -LiteralPath `$path
    `$logFiles += [pscustomobject]@{ RemotePath = `$item.FullName; Length = [int64]`$item.Length }
  }
}

try { Unregister-ScheduledTask -TaskName `$openTaskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
try { Unregister-ScheduledTask -TaskName `$captureTaskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}

[pscustomobject]@{
  projectPath = `$projectPath
  controlDir = `$controlDir
  openTaskState = if (`$openTask) { `$openTask.State.ToString() } else { "" }
  openTaskLastResult = if (`$openInfo) { [string]`$openInfo.LastTaskResult } else { "" }
  openLog = if (Test-Path -LiteralPath `$openLog) { [string](Get-Content -LiteralPath `$openLog -Raw) } else { "" }
  captureSkipped = [bool]`$skipCapture
  captureTaskState = if (`$captureTask) { `$captureTask.State.ToString() } else { "" }
  captureTaskLastResult = if (`$captureInfo) { [string]`$captureInfo.LastTaskResult } else { "" }
  captureLog = if (Test-Path -LiteralPath `$captureLog) { [string](Get-Content -LiteralPath `$captureLog -Raw) } else { "" }
  latestCapture = `$latestCapture
  remoteFiles = @(`$logFiles + `$captureFiles)
  taskExistsAfterCleanup = [bool]((Get-ScheduledTask -TaskName `$openTaskName -ErrorAction SilentlyContinue) -or (Get-ScheduledTask -TaskName `$captureTaskName -ErrorAction SilentlyContinue))
} | ConvertTo-Json -Depth 8
"@

$remoteJson = (Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteControlDir -ScriptName "run_openprop_interactive_open.ps1") -join "`n"
$remoteResult = $remoteJson | ConvertFrom-Json

$pulledFiles = @()
foreach ($row in @($remoteResult.remoteFiles)) {
  if (-not $row.RemotePath) { continue }
  $leaf = Split-Path -Leaf ([string]$row.RemotePath)
  $localPath = Join-Path $localRunDir $leaf
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath ([string]$row.RemotePath) -LocalPath $localPath -Optional
  if (Test-Path -LiteralPath $localPath) {
    $pulledFiles += Get-Item -LiteralPath $localPath | Select-Object Name,Length,FullName
  }
}

$afterRows = @(Get-RemoteAnsysProcessSnapshot -SshHost $config.sshHost)
$newRows = @(
  foreach ($row in $afterRows) {
    if (-not $beforeKeys.ContainsKey((Get-ProcessKey $row))) { $row }
  }
)

$result = [pscustomobject][ordered]@{
  RunId = $runId
  SshHost = [string]$config.sshHost
  ProjectPath = $ProjectPath
  LocalDirectory = $localRunDir
  RemoteControlDirectory = $remoteControlDir
  WaitSeconds = $WaitSeconds
  CaptureWaitSeconds = if ($NoCapture.IsPresent) { 0 } else { $CaptureWaitSeconds }
  OpenTaskLastResult = [string]$remoteResult.openTaskLastResult
  OpenLog = [string]$remoteResult.openLog
  CaptureSkipped = [bool]$remoteResult.captureSkipped
  CaptureTaskLastResult = [string]$remoteResult.captureTaskLastResult
  LatestRemoteCapture = [string]$remoteResult.latestCapture
  TaskExistsAfterCleanup = [bool]$remoteResult.taskExistsAfterCleanup
  PulledFiles = $pulledFiles
  NewProcessCount = $newRows.Count
  NewProcesses = $newRows
}

$result | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $localRunDir "summary.json") -Encoding ASCII

if ($PassThru) { return $result }

$result | Format-List RunId,SshHost,ProjectPath,LocalDirectory,RemoteControlDirectory,OpenTaskLastResult,CaptureTaskLastResult,LatestRemoteCapture,NewProcessCount
if ($newRows.Count -gt 0) { $newRows | Format-Table Name,ProcessId,ParentProcessId,CreationDate -AutoSize }
if ($pulledFiles.Count -gt 0) { $pulledFiles | Format-Table Name,Length,FullName -AutoSize }
