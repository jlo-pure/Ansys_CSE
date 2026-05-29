param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [int]$WaitSeconds = 120,
  [int]$CaptureWaitSeconds = 12,
  [switch]$KeepOpenOnFailure,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 15) { throw "WaitSeconds must be at least 15." }
if ($CaptureWaitSeconds -lt 3) { throw "CaptureWaitSeconds must be at least 3." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$targetNames = @("RunWB2.exe", "AnsysFWW.exe", "AnsysWBU.exe", "ansyscl.exe")
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "r4bgd11_interactive_open"
$taskName = "Codex_R4BGD11_Open_Project_Once"

function Get-RemoteAnsysProcessSnapshot {
  param([string]$SshHost)
  $remoteScript = @"
`$targetNames = @("RunWB2.exe", "AnsysFWW.exe", "AnsysWBU.exe", "ansyscl.exe")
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

$projectPath = [string]$project.projectPath
$runWb2 = [string]$config.runWb2Exe
$projectDir = Split-Path -Parent $projectPath

$remoteScript = @"
`$controlDir = '$remoteControlDir'
`$taskName = '$taskName'
`$runWb2 = '$runWb2'
`$projectPath = '$projectPath'
`$projectDir = '$projectDir'
if (-not (Test-Path -LiteralPath `$runWb2)) { throw "RunWB2 not found: `$runWb2" }
if (-not (Test-Path -LiteralPath `$projectPath)) { throw "Project not found: `$projectPath" }

New-Item -ItemType Directory -Force -Path `$controlDir | Out-Null
`$launcher = Join-Path `$controlDir 'codex_open_r4bgd11_once.ps1'
`$log = Join-Path `$controlDir 'codex_open_r4bgd11_once.log'
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherBody = @'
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
`$launcherBody = `$launcherBody.Replace('__RUNWB2__', `$runWb2).Replace('__PROJECT__', `$projectPath).Replace('__PROJECTDIR__', `$projectDir).Replace('__LOG__', `$log)
`$launcherBody | Set-Content -LiteralPath `$launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
`$action = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + `$launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$taskName
Start-Sleep -Seconds 10

`$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
`$logText = if (Test-Path -LiteralPath `$log) { Get-Content -LiteralPath `$log -Raw } else { "" }
try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}

[pscustomobject]@{
  taskExistsAfterCleanup = [bool](Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue)
  taskLastResult = if (`$info) { [string]`$info.LastTaskResult } else { "" }
  taskState = if (`$task) { `$task.State.ToString() } else { "" }
  logPath = `$log
  log = `$logText
} | ConvertTo-Json -Depth 5
"@

$launchJson = (Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteControlDir) -join "`n"
$launch = $launchJson | ConvertFrom-Json

Start-Sleep -Seconds $WaitSeconds

$capture = & (Join-Path $PSScriptRoot "invoke-r4bgd11-interactive-capture.ps1") `
  -ConfigPath $ConfigPath `
  -ProjectKey $ProjectKey `
  -WaitSeconds $CaptureWaitSeconds `
  -PassThru

$afterRows = @(Get-RemoteAnsysProcessSnapshot -SshHost $config.sshHost)
$newRows = @(
  foreach ($row in $afterRows) {
    if (-not $beforeKeys.ContainsKey((Get-ProcessKey $row))) {
      $row
    }
  }
)

$closedRows = @()
if (-not [bool]$capture.VisualProofAccepted -and -not $KeepOpenOnFailure -and $newRows.Count -gt 0) {
  $idsToClose = @($newRows | Where-Object { $_.Name -in @("RunWB2.exe", "AnsysFWW.exe", "AnsysWBU.exe", "ansyscl.exe") } | Select-Object -ExpandProperty ProcessId -Unique)
  if ($idsToClose.Count -gt 0) {
    $idList = ($idsToClose | ForEach-Object { [int]$_ }) -join ","
    $closeScript = @"
`$ids = @($idList)
`$closed = @()
foreach (`$id in `$ids) {
  `$p = Get-Process -Id `$id -ErrorAction SilentlyContinue
  if (-not `$p) { continue }
  try {
    `$main = `$p.CloseMainWindow()
    Start-Sleep -Milliseconds 500
    `$still = Get-Process -Id `$id -ErrorAction SilentlyContinue
    if (`$still) { Stop-Process -Id `$id -Force -ErrorAction SilentlyContinue }
    `$closed += [pscustomobject]@{ ProcessId = [int]`$id; Name = `$p.ProcessName; CloseMainWindow = [bool]`$main; Forced = [bool]`$still }
  }
  catch {
    `$closed += [pscustomobject]@{ ProcessId = [int]`$id; Name = `$p.ProcessName; Error = `$_.Exception.Message }
  }
}
ConvertTo-Json -InputObject `$closed -Depth 5
"@
    $closedJson = (Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $closeScript) -join "`n"
    if (-not [string]::IsNullOrWhiteSpace($closedJson)) {
      $closedRows = @(ConvertFrom-CfdJsonArray -Json $closedJson)
    }
  }
}

$finalRows = @(Get-RemoteAnsysProcessSnapshot -SshHost $config.sshHost)
$remainingNewRows = @(
  foreach ($row in $finalRows) {
    if (-not $beforeKeys.ContainsKey((Get-ProcessKey $row))) {
      $row
    }
  }
)

$result = [pscustomobject][ordered]@{
  ProjectKey = $ProjectKey
  SshHost = $config.sshHost
  ProjectPath = $projectPath
  WaitSeconds = $WaitSeconds
  CaptureWaitSeconds = $CaptureWaitSeconds
  Launch = $launch
  VisualProofAccepted = [bool]$capture.VisualProofAccepted
  VisualProofReason = [string]$capture.VisualProofReason
  CaptureLocalDirectory = [string]$capture.LocalDirectory
  LatestRemoteCapture = [string]$capture.LatestRemoteCapture
  NewProcessCount = $newRows.Count
  NewProcesses = $newRows
  ClosedOnFailure = (-not [bool]$capture.VisualProofAccepted -and -not $KeepOpenOnFailure)
  ClosedProcesses = $closedRows
  RemainingNewProcessCount = $remainingNewRows.Count
  RemainingNewProcesses = $remainingNewRows
}

if ($PassThru) { return $result }

$result | Format-List ProjectKey,SshHost,ProjectPath,WaitSeconds,VisualProofAccepted,VisualProofReason,CaptureLocalDirectory,NewProcessCount,ClosedOnFailure,RemainingNewProcessCount
if ($newRows.Count -gt 0) { $newRows | Format-Table Name,ProcessId,ParentProcessId,CreationDate -AutoSize }
