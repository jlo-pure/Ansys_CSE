param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [Parameter(Mandatory=$true)][string]$ScriptPath,
  [string]$WindowTitlePattern = "^Script Editor$",
  [int]$EditorClickX = 80,
  [int]$EditorClickY = 110,
  [int]$RunClickX = -34,
  [int]$RunClickY = 43,
  [int]$WaitSeconds = 8,
  [switch]$NoRun,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if (-not (Test-Path -LiteralPath $ScriptPath)) { throw "Script file not found: $ScriptPath" }
if ($WaitSeconds -lt 3) { throw "WaitSeconds must be at least 3." }

function ConvertTo-RemoteSingleQuotedString {
  param([string]$Value)
  return "'" + ($Value -replace "'", "''") + "'"
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "interactive_ui\openprop_discovery_editor"
$taskName = "Codex_OpenProp_Discovery_Editor"
$scriptText = Get-Content -LiteralPath $ScriptPath -Raw
$scriptB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($scriptText))
$windowPatternLiteral = ConvertTo-RemoteSingleQuotedString -Value $WindowTitlePattern
$runLiteral = if ($NoRun) { '$false' } else { '$true' }

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$taskName = '$taskName'
New-Item -ItemType Directory -Force -Path `$controlDir | Out-Null

`$launcher = Join-Path `$controlDir 'codex_discovery_editor.ps1'
`$log = Join-Path `$controlDir 'codex_discovery_editor.log'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherBody = @'
`$ErrorActionPreference = "Continue"
"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append
try {
  Add-Type -AssemblyName System.Windows.Forms
  Add-Type -AssemblyName UIAutomationClient
  Add-Type -AssemblyName UIAutomationTypes
  `$typeDefinition = @(
    'using System;',
    'using System.Text;',
    'using System.Runtime.InteropServices;',
    'public static class CodexDiscoveryEditorApi {',
    '  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);',
    '  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc enumProc, IntPtr lParam);',
    '  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);',
    '  [DllImport("user32.dll", SetLastError=true)] public static extern int GetWindowTextLength(IntPtr hWnd);',
    '  [DllImport("user32.dll", SetLastError=true)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);',
    '  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);',
    '  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);',
    '  [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);',
    '  [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, UIntPtr dwExtraInfo);',
    '  [StructLayout(LayoutKind.Sequential)]',
    '  public struct RECT {',
    '    public int Left;',
    '    public int Top;',
    '    public int Right;',
    '    public int Bottom;',
    '  }',
    '}'
  ) -join [Environment]::NewLine
  Add-Type -TypeDefinition `$typeDefinition

  `$pattern = "__WINDOW_PATTERN__"
  `$scriptBytes = [Convert]::FromBase64String('__SCRIPT_B64__')
  `$scriptText = [Text.Encoding]::UTF8.GetString(`$scriptBytes)
  `$matched = `$null
  `$callback = [CodexDiscoveryEditorApi+EnumWindowsProc]{
    param([IntPtr]`$hWnd, [IntPtr]`$lParam)
    if (-not [CodexDiscoveryEditorApi]::IsWindowVisible(`$hWnd)) { return `$true }
    `$length = [CodexDiscoveryEditorApi]::GetWindowTextLength(`$hWnd)
    if (`$length -lt 1) { return `$true }
    `$sb = New-Object System.Text.StringBuilder (`$length + 1)
    [void][CodexDiscoveryEditorApi]::GetWindowText(`$hWnd, `$sb, `$sb.Capacity)
    `$title = `$sb.ToString()
    if (`$title -match `$pattern) {
      `$rect = New-Object CodexDiscoveryEditorApi+RECT
      [void][CodexDiscoveryEditorApi]::GetWindowRect(`$hWnd, [ref]`$rect)
      `$script:matched = [pscustomobject]@{ Handle=`$hWnd; Title=`$title; Left=`$rect.Left; Top=`$rect.Top; Right=`$rect.Right; Bottom=`$rect.Bottom }
      return `$false
    }
    return `$true
  }
  [void][CodexDiscoveryEditorApi]::EnumWindows(`$callback, [IntPtr]::Zero)
  if (-not `$matched) {
    "no matching window for pattern=`$pattern" | Tee-Object -FilePath "__LOG__" -Append
    exit 2
  }

  [void][CodexDiscoveryEditorApi]::SetForegroundWindow(`$matched.Handle)
  Start-Sleep -Milliseconds 250
  `$setViaValuePattern = `$false
  try {
    `$windowElement = [System.Windows.Automation.AutomationElement]::FromHandle(`$matched.Handle)
    `$syntaxCondition = New-Object System.Windows.Automation.PropertyCondition(
      [System.Windows.Automation.AutomationElement]::AutomationIdProperty,
      'SyntaxEditor'
    )
    `$syntaxEditor = `$windowElement.FindFirst(
      [System.Windows.Automation.TreeScope]::Descendants,
      `$syntaxCondition
    )
    if (`$syntaxEditor) {
      `$valuePattern = `$syntaxEditor.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
      `$valuePattern.SetValue(`$scriptText)
      `$setViaValuePattern = `$true
      "set SyntaxEditor ValuePattern chars=`$(`$scriptText.Length)" | Tee-Object -FilePath "__LOG__" -Append
    }
    else {
      "SyntaxEditor element not found; using clipboard fallback" | Tee-Object -FilePath "__LOG__" -Append
    }
  }
  catch {
    "SyntaxEditor ValuePattern failed: `$(`$_.Exception.Message)" | Tee-Object -FilePath "__LOG__" -Append
  }

  if (-not `$setViaValuePattern) {
    [System.Windows.Forms.Clipboard]::SetText(`$scriptText)
    "clipboard chars=`$(`$scriptText.Length)" | Tee-Object -FilePath "__LOG__" -Append

    `$editorX = [int]`$matched.Left + __EDITOR_CLICK_X__
    `$editorY = [int]`$matched.Top + __EDITOR_CLICK_Y__
    [void][CodexDiscoveryEditorApi]::SetCursorPos(`$editorX, `$editorY)
    Start-Sleep -Milliseconds 150
    [CodexDiscoveryEditorApi]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 60
    [CodexDiscoveryEditorApi]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 250
    [System.Windows.Forms.SendKeys]::SendWait('^a')
    Start-Sleep -Milliseconds 250
    [System.Windows.Forms.SendKeys]::SendWait('^v')
    Start-Sleep -Milliseconds 500
    "pasted to title=`$(`$matched.Title) editorClick=`$editorX,`$editorY" | Tee-Object -FilePath "__LOG__" -Append
  }

  if (__RUN_SCRIPT__) {
    if (__RUN_CLICK_X__ -lt 0) {
      `$runX = [int]`$matched.Right + __RUN_CLICK_X__
    }
    else {
      `$runX = [int]`$matched.Left + __RUN_CLICK_X__
    }
    `$runY = [int]`$matched.Top + __RUN_CLICK_Y__
    [void][CodexDiscoveryEditorApi]::SetCursorPos(`$runX, `$runY)
    Start-Sleep -Milliseconds 150
    [CodexDiscoveryEditorApi]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 60
    [CodexDiscoveryEditorApi]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
    "clicked run=`$runX,`$runY" | Tee-Object -FilePath "__LOG__" -Append
  }

  "launcher finished `$(Get-Date -Format s)" | Tee-Object -FilePath "__LOG__" -Append
  exit 0
}
catch {
  (`$_.Exception.Message) | Tee-Object -FilePath "__LOG__" -Append
  exit 1
}
'@
`$launcherBody = `$launcherBody.
  Replace('__LOG__', `$log).
  Replace('__WINDOW_PATTERN__', $windowPatternLiteral).
  Replace('__SCRIPT_B64__', '$scriptB64').
  Replace('__EDITOR_CLICK_X__', '$EditorClickX').
  Replace('__EDITOR_CLICK_Y__', '$EditorClickY').
  Replace('__RUN_CLICK_X__', '$RunClickX').
  Replace('__RUN_CLICK_Y__', '$RunClickY').
  Replace('__RUN_SCRIPT__', '$runLiteral')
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
`$taskState = if (`$task) { `$task.State.ToString() } else { '' }
`$taskLastResult = if (`$info) { `$info.LastTaskResult } else { '' }
`$logText = if (Test-Path -LiteralPath `$log) { [string](Get-Content -LiteralPath `$log -Raw) } else { '' }
try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
[pscustomobject]@{
  taskState = `$taskState
  taskLastResult = [string]`$taskLastResult
  taskExistsAfterCleanup = [bool](Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue)
  logPath = `$log
  log = `$logText
} | ConvertTo-Json -Depth 4
"@

$json = (Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteControlDir) -join "`n"
$result = $json | ConvertFrom-Json

if ($PassThru) { return $result }
$result | Format-List taskState,taskLastResult,taskExistsAfterCleanup,logPath,log
