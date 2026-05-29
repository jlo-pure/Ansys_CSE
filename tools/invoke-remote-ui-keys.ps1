param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [Parameter(Mandatory=$true)][string]$Keys,
  [string]$WindowTitlePattern = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN|Workbench",
  [int]$WaitSeconds = 3,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 1) { throw "WaitSeconds must be at least 1." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "interactive_ui"
$taskName = "Codex_Interactive_UI_Keys"

function ConvertTo-RemoteSingleQuotedString {
  param([string]$Value)
  return "'" + ($Value -replace "'", "''") + "'"
}

$keysLiteral = ConvertTo-RemoteSingleQuotedString -Value $Keys
$windowPatternLiteral = ConvertTo-RemoteSingleQuotedString -Value $WindowTitlePattern

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$taskName = '$taskName'
New-Item -ItemType Directory -Force -Path `$controlDir | Out-Null
`$launcher = Join-Path `$controlDir 'codex_ui_keys.ps1'
`$log = Join-Path `$controlDir 'codex_ui_keys.log'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherLines = @(
  '`$ErrorActionPreference = "Continue"',
  '"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append',
  'Add-Type -AssemblyName System.Windows.Forms',
  'Add-Type @"',
  'using System;',
  'using System.Text;',
  'using System.Runtime.InteropServices;',
  'public static class CodexKeyWindowApi {',
  '  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);',
  '  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc enumProc, IntPtr lParam);',
  '  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);',
  '  [DllImport("user32.dll", SetLastError=true)] public static extern int GetWindowTextLength(IntPtr hWnd);',
  '  [DllImport("user32.dll", SetLastError=true)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);',
  '  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);',
  '}',
  '"@',
  '`$keys = __KEYS__',
  '`$pattern = __WINDOW_PATTERN__',
  '`$matched = `$null',
  '`$callback = [CodexKeyWindowApi+EnumWindowsProc]{',
  '  param([IntPtr]`$hWnd, [IntPtr]`$lParam)',
  '  if (-not [CodexKeyWindowApi]::IsWindowVisible(`$hWnd)) { return `$true }',
  '  `$length = [CodexKeyWindowApi]::GetWindowTextLength(`$hWnd)',
  '  if (`$length -lt 1) { return `$true }',
  '  `$sb = New-Object System.Text.StringBuilder (`$length + 1)',
  '  [void][CodexKeyWindowApi]::GetWindowText(`$hWnd, `$sb, `$sb.Capacity)',
  '  `$title = `$sb.ToString()',
  '  if (`$title -match `$pattern) { `$script:matched = [pscustomobject]@{ Handle=`$hWnd; Title=`$title }; return `$false }',
  '  return `$true',
  '}',
  '[void][CodexKeyWindowApi]::EnumWindows(`$callback, [IntPtr]::Zero)',
  'if (`$matched) {',
  '  [void][CodexKeyWindowApi]::SetForegroundWindow(`$matched.Handle)',
  '  Start-Sleep -Milliseconds 250',
  '  [System.Windows.Forms.SendKeys]::SendWait(`$keys)',
  '  "sent keys=`$keys to title=`$(`$matched.Title)" | Tee-Object -FilePath "__LOG__" -Append',
  '}',
  'else {',
  '  "no matching window for pattern=`$pattern" | Tee-Object -FilePath "__LOG__" -Append',
  '  exit 2',
  '}',
  'exit 0'
)
`$launcherBody = (`$launcherLines -join [Environment]::NewLine)
`$launcherBody = `$launcherBody.Replace('__LOG__', `$log).Replace('__KEYS__', $keysLiteral).Replace('__WINDOW_PATTERN__', $windowPatternLiteral)
`$launcherBody | Set-Content -LiteralPath `$launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
`$action = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + `$launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$taskName
Start-Sleep -Seconds $WaitSeconds

`$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
`$logText = if (Test-Path -LiteralPath `$log) { [string](Get-Content -LiteralPath `$log -Raw) } else { "" }
try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
[pscustomobject]@{
  keys = $keysLiteral
  windowTitlePattern = $windowPatternLiteral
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
$result | Format-List keys,windowTitlePattern,taskState,taskLastResult,taskExistsAfterCleanup,logPath,log
