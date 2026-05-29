param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [Parameter(Mandatory=$true)][int]$X,
  [Parameter(Mandatory=$true)][int]$Y,
  [ValidateSet("left","right")][string]$Button = "left",
  [ValidateSet("single","double")][string]$Click = "single",
  [int]$WaitSeconds = 4,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 1) { throw "WaitSeconds must be at least 1." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "interactive_ui"
$taskName = "Codex_Interactive_UI_Click"
$clickCount = if ($Click -eq "double") { 2 } else { 1 }
$downFlag = if ($Button -eq "right") { "0x0008" } else { "0x0002" }
$upFlag = if ($Button -eq "right") { "0x0010" } else { "0x0004" }

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$taskName = '$taskName'
New-Item -ItemType Directory -Force -Path `$controlDir | Out-Null
`$launcher = Join-Path `$controlDir 'codex_ui_click.ps1'
`$log = Join-Path `$controlDir 'codex_ui_click.log'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherLines = @(
  '`$ErrorActionPreference = "Continue"',
  '"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append',
  'Add-Type @"',
  'using System;',
  'using System.Runtime.InteropServices;',
  'public class CodexMouseApi {',
  '  [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);',
  '  [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, UIntPtr dwExtraInfo);',
  '}',
  '"@',
  '`$x = __X__',
  '`$y = __Y__',
  '`$clickCount = __CLICK_COUNT__',
  '`$downFlag = __DOWN_FLAG__',
  '`$upFlag = __UP_FLAG__',
  '[CodexMouseApi]::SetCursorPos(`$x, `$y) | Out-Null',
  'Start-Sleep -Milliseconds 150',
  'for (`$i = 0; `$i -lt `$clickCount; `$i++) {',
  '  [CodexMouseApi]::mouse_event(`$downFlag, 0, 0, 0, [UIntPtr]::Zero)',
  '  Start-Sleep -Milliseconds 60',
  '  [CodexMouseApi]::mouse_event(`$upFlag, 0, 0, 0, [UIntPtr]::Zero)',
  '  Start-Sleep -Milliseconds 160',
  '}',
  '"clicked x=`$x y=`$y button=__BUTTON__ count=`$clickCount" | Tee-Object -FilePath "__LOG__" -Append',
  'exit 0'
)
`$launcherBody = (`$launcherLines -join [Environment]::NewLine)
`$launcherBody = `$launcherBody.Replace('__LOG__', `$log).Replace('__X__', '$X').Replace('__Y__', '$Y').Replace('__CLICK_COUNT__', '$clickCount').Replace('__DOWN_FLAG__', '$downFlag').Replace('__UP_FLAG__', '$upFlag').Replace('__BUTTON__', '$Button')
`$launcherBody | Set-Content -LiteralPath `$launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
`$action = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -ExecutionPolicy Bypass -File "' + `$launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$taskName
Start-Sleep -Seconds $WaitSeconds

`$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
`$logText = if (Test-Path -LiteralPath `$log) { Get-Content -LiteralPath `$log -Raw } else { "" }
try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
[pscustomobject]@{
  x = $X
  y = $Y
  button = '$Button'
  click = '$Click'
  clickCount = $clickCount
  taskState = if (`$task) { `$task.State.ToString() } else { "" }
  taskLastResult = if (`$info) { [string]`$info.LastTaskResult } else { "" }
  taskExistsAfterCleanup = [bool](Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue)
  logPath = `$log
  log = `$logText
} | ConvertTo-Json -Depth 5
"@

$json = (Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteControlDir) -join "`n"
$result = $json | ConvertFrom-Json

if ($PassThru) { return $result }
$result | Format-List x,y,button,click,taskState,taskLastResult,taskExistsAfterCleanup,logPath,log
