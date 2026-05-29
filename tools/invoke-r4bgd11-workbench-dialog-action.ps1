param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$WindowTitlePattern = "Ansys Workbench",
  [string]$ButtonText = "Yes",
  [int]$WaitSeconds = 5,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 1) { throw "WaitSeconds must be at least 1." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "r4bgd11_interactive_dialog"
$taskName = "Codex_R4BGD11_Workbench_Dialog_Action"

$escapedTitlePattern = $WindowTitlePattern.Replace("'", "''")
$escapedButtonText = $ButtonText.Replace("'", "''")

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$taskName = '$taskName'
`$windowTitlePattern = '$escapedTitlePattern'
`$buttonText = '$escapedButtonText'
New-Item -ItemType Directory -Force -Path `$controlDir | Out-Null
`$launcher = Join-Path `$controlDir 'codex_workbench_dialog_action.ps1'
`$log = Join-Path `$controlDir 'codex_workbench_dialog_action.log'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherLines = @(
  '`$ErrorActionPreference = "Continue"',
  '"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append',
  '`$windowTitlePattern = "__TITLE_PATTERN__"',
  '`$buttonText = "__BUTTON_TEXT__"',
  'Add-Type @"',
  'using System;',
  'using System.Text;',
  'using System.Runtime.InteropServices;',
  'public class CodexUiApi {',
  '  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);',
  '  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);',
  '  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);',
  '  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);',
  '  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr hwndParent, IntPtr hwndChildAfter, string lpszClass, string lpszWindow);',
  '  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);',
  '  [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr hWnd, UInt32 Msg, IntPtr wParam, IntPtr lParam);',
  '}',
  '"@',
  'function Get-WindowTextValue([IntPtr]`$Handle) {',
  '  `$sb = New-Object System.Text.StringBuilder 512',
  '  [void][CodexUiApi]::GetWindowText(`$Handle, `$sb, `$sb.Capacity)',
  '  return `$sb.ToString()',
  '}',
  '`$windows = New-Object System.Collections.ArrayList',
  '`$callback = [CodexUiApi+EnumWindowsProc]{',
  '  param([IntPtr]`$hWnd, [IntPtr]`$lParam)',
  '  if ([CodexUiApi]::IsWindowVisible(`$hWnd)) {',
  '    `$title = Get-WindowTextValue `$hWnd',
  '    if (`$title -match `$windowTitlePattern) {',
  '      [void]`$windows.Add([pscustomobject]@{ Handle = `$hWnd; Title = `$title })',
  '    }',
  '  }',
  '  return `$true',
  '}',
  '[void][CodexUiApi]::EnumWindows(`$callback, [IntPtr]::Zero)',
  '"matched windows=`$(`$windows.Count)" | Tee-Object -FilePath "__LOG__" -Append',
  '`$clicked = `$false',
  'foreach (`$window in `$windows) {',
  '  "window title=`$(`$window.Title) handle=`$(`$window.Handle)" | Tee-Object -FilePath "__LOG__" -Append',
  '  foreach (`$label in @(`$buttonText, ("&" + `$buttonText))) {',
  '    `$button = [CodexUiApi]::FindWindowEx(`$window.Handle, [IntPtr]::Zero, "Button", `$label)',
  '    if (`$button -ne [IntPtr]::Zero) {',
  '      [void][CodexUiApi]::SetForegroundWindow(`$window.Handle)',
  '      Start-Sleep -Milliseconds 200',
  '      [void][CodexUiApi]::SendMessage(`$button, 0x00F5, [IntPtr]::Zero, [IntPtr]::Zero)',
  '      "clicked label=`$label button=`$button" | Tee-Object -FilePath "__LOG__" -Append',
  '      `$clicked = `$true',
  '      break',
  '    }',
  '  }',
  '  if (`$clicked) { break }',
  '}',
  '"clicked=`$clicked" | Tee-Object -FilePath "__LOG__" -Append',
  'exit 0'
)
`$launcherBody = (`$launcherLines -join [Environment]::NewLine)
`$launcherBody = `$launcherBody.Replace('__LOG__', `$log).Replace('__TITLE_PATTERN__', `$windowTitlePattern).Replace('__BUTTON_TEXT__', `$buttonText)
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
  windowTitlePattern = `$windowTitlePattern
  buttonText = `$buttonText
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
$result | Format-List windowTitlePattern,buttonText,taskState,taskLastResult,taskExistsAfterCleanup,logPath,log
