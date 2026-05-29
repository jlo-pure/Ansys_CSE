param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [string]$RemotePackageName = "r4bgd11_000_visual_inspection_package",
  [string]$LocalOutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "scratch\remote_visual_captures"),
  [int]$WaitSeconds = 15,
  [switch]$NoPull,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 3) { throw "WaitSeconds must be at least 3." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$remoteDir = Join-Path ([string]$project.filesPath) (Join-Path "user_files" $RemotePackageName)
$taskName = "Codex_R4BGD11_Capture_Once"

$remoteScript = @"
`$remoteDir = '$remoteDir'
`$taskName = '$taskName'
`$helper = Join-Path `$remoteDir 'capture-r4bgd11-visual-proof.ps1'
if (-not (Test-Path -LiteralPath `$helper)) { throw "Capture helper not found: `$helper" }

`$launcher = Join-Path `$remoteDir 'codex_capture_once.ps1'
`$log = Join-Path `$remoteDir 'codex_capture_once.log'
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherBody = @'
`$ErrorActionPreference = "Continue"
"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append
Set-Location -LiteralPath "__REMOTE_DIR__"
try {
  & "__HELPER__" *>&1 | Tee-Object -FilePath "__LOG__" -Append
  "launcher finished `$(Get-Date -Format s)" | Tee-Object -FilePath "__LOG__" -Append
  exit 0
}
catch {
  (`$_.Exception.Message) | Tee-Object -FilePath "__LOG__" -Append
  exit 1
}
'@
`$launcherBody = `$launcherBody.Replace('__REMOTE_DIR__', `$remoteDir).Replace('__HELPER__', `$helper).Replace('__LOG__', `$log)
`$launcherBody | Set-Content -LiteralPath `$launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}

`$action = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + `$launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$taskName
Start-Sleep -Seconds $WaitSeconds

`$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
`$captureRoot = Join-Path `$remoteDir 'r4bgd11_visual_captures'
`$latest = if (Test-Path -LiteralPath `$captureRoot) {
  Get-ChildItem -LiteralPath `$captureRoot -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
} else {
  `$null
}

Write-Output ('TASK_EXISTS=' + [bool]`$task)
`$taskState = if (`$task) { `$task.State.ToString() } else { '' }
`$taskLastResult = if (`$info) { `$info.LastTaskResult } else { '' }
`$latestPath = if (`$latest) { `$latest.FullName } else { '' }
Write-Output ('TASK_STATE=' + `$taskState)
Write-Output ('TASK_LAST_RESULT=' + `$taskLastResult)
Write-Output ('CAPTURE_ROOT=' + `$captureRoot)
Write-Output ('LATEST=' + `$latestPath)
if (`$latest) {
  Get-ChildItem -LiteralPath `$latest.FullName -File | Sort-Object Name | ForEach-Object {
    Write-Output ('FILE=' + `$_.FullName + '|LEN=' + `$_.Length)
  }
}

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
Write-Output ('TASK_EXISTS_AFTER_CLEANUP=' + [bool](Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue))
"@

$lines = @(Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remoteScript)

function Get-LineValue {
  param([string]$Name)
  $line = $lines | Where-Object { $_ -like "$Name=*" } | Select-Object -First 1
  if (-not $line) { return $null }
  return ($line -replace ("^" + [regex]::Escape($Name + "=")), "")
}

$latestRemote = Get-LineValue -Name "LATEST"
$fileRows = @($lines | Where-Object { $_ -like "FILE=*" } | ForEach-Object {
  $raw = $_ -replace "^FILE=", ""
  $parts = $raw -split "\|LEN=", 2
  [pscustomobject]@{
    RemotePath = $parts[0]
    Length = if ($parts.Count -gt 1) { [int64]$parts[1] } else { $null }
  }
})

$localDir = $null
$localFiles = @()
if (-not $NoPull -and -not [string]::IsNullOrWhiteSpace($latestRemote) -and $fileRows.Count -gt 0) {
  $localDir = Join-Path $LocalOutputRoot (Split-Path -Leaf $latestRemote)
  New-Item -ItemType Directory -Force -Path $localDir | Out-Null
  foreach ($row in $fileRows) {
    $localPath = Join-Path $localDir (Split-Path -Leaf $row.RemotePath)
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath $row.RemotePath -LocalPath $localPath
  }
  $localFiles = @(Get-ChildItem -LiteralPath $localDir -File | Sort-Object Name | Select-Object Name,Length,FullName)
}

$result = [pscustomobject]@{
  ProjectKey = $ProjectKey
  SshHost = $config.sshHost
  RemotePackageDirectory = $remoteDir
  TaskLastResult = Get-LineValue -Name "TASK_LAST_RESULT"
  TaskState = Get-LineValue -Name "TASK_STATE"
  TaskExistsAfterCleanup = Get-LineValue -Name "TASK_EXISTS_AFTER_CLEANUP"
  CaptureRoot = Get-LineValue -Name "CAPTURE_ROOT"
  LatestRemoteCapture = $latestRemote
  RemoteFileCount = $fileRows.Count
  RemoteFiles = $fileRows
  Pulled = (-not $NoPull -and $null -ne $localDir)
  LocalDirectory = $localDir
  LocalFiles = $localFiles
}

if ($PassThru) { return $result }
$result | Format-List ProjectKey,SshHost,RemotePackageDirectory,TaskLastResult,TaskState,TaskExistsAfterCleanup,CaptureRoot,LatestRemoteCapture,RemoteFileCount,Pulled,LocalDirectory
if ($localFiles.Count -gt 0) { $localFiles | Format-Table Name,Length,FullName -AutoSize }
