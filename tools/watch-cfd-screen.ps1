param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$LocalOutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "scratch\remote_visual_captures\cfd_screen_watch"),
  [string]$CapturePrefix = "cfd_screen_watch",
  [string]$WindowTitlePattern = "CFX|CFD-Post|Macro Calculator|Workbench|DesignModeler|BladeEditor|Turbo|Vista|Ansys|RunWB2",
  [int]$CaptureCount = 3,
  [int]$IntervalSeconds = 5,
  [int]$WaitBufferSeconds = 8,
  [int]$TaskPollSeconds = 1,
  [int]$MaxExtraWaitSeconds = 90,
  [int]$KeepLatest = 6,
  [switch]$NoFullDesktopCapture,
  [switch]$NoPull,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($CaptureCount -lt 1 -or $CaptureCount -gt 120) { throw "CaptureCount must be between 1 and 120." }
if ($IntervalSeconds -lt 1 -or $IntervalSeconds -gt 3600) { throw "IntervalSeconds must be between 1 and 3600." }
if ($WaitBufferSeconds -lt 1) { throw "WaitBufferSeconds must be at least 1." }
if ($TaskPollSeconds -lt 1 -or $TaskPollSeconds -gt 30) { throw "TaskPollSeconds must be between 1 and 30." }
if ($MaxExtraWaitSeconds -lt 0 -or $MaxExtraWaitSeconds -gt 600) { throw "MaxExtraWaitSeconds must be between 0 and 600." }
if ($KeepLatest -lt 1) { throw "KeepLatest must be at least 1." }
if ($CapturePrefix -notmatch '^[A-Za-z0-9_.-]+$') { throw "CapturePrefix must contain only letters, numbers, underscore, dot, or dash." }

function ConvertTo-RemoteSingleQuotedString {
  param([string]$Value)
  return "'" + ($Value -replace "'", "''") + "'"
}

function Remove-OldCaptureDirectories {
  param(
    [Parameter(Mandatory=$true)][string]$Root,
    [Parameter(Mandatory=$true)][string]$Prefix,
    [Parameter(Mandatory=$true)][int]$Keep
  )
  if (-not (Test-Path -LiteralPath $Root)) { return }
  $old = @(Get-ChildItem -LiteralPath $Root -Directory -Filter ($Prefix + "_*") |
    Sort-Object LastWriteTime -Descending |
    Select-Object -Skip $Keep)
  foreach ($dir in $old) {
    Remove-Item -LiteralPath $dir.FullName -Recurse -Force -ErrorAction SilentlyContinue
  }
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "interactive_ui\cfd_screen_watch"
$remoteCaptureRoot = Join-Path $remoteControlDir "captures"
$taskName = "Codex_CFD_Screen_Watch"
$waitSeconds = (($CaptureCount - 1) * $IntervalSeconds) + $WaitBufferSeconds

$captureRootLiteral = ConvertTo-RemoteSingleQuotedString -Value $remoteCaptureRoot
$capturePrefixLiteral = ConvertTo-RemoteSingleQuotedString -Value $CapturePrefix
$windowPatternLiteral = ConvertTo-RemoteSingleQuotedString -Value $WindowTitlePattern
$captureRootForLauncher = $remoteCaptureRoot -replace "'", "''"
$capturePrefixForLauncher = $CapturePrefix -replace "'", "''"
$windowPatternForLauncher = $WindowTitlePattern -replace "'", "''"
$noFullDesktopLiteral = if ($NoFullDesktopCapture) { '$true' } else { '$false' }

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$taskName = '$taskName'
`$captureRoot = $captureRootLiteral
`$capturePrefix = $capturePrefixLiteral
New-Item -ItemType Directory -Force -Path `$controlDir, `$captureRoot | Out-Null

`$launcher = Join-Path `$controlDir 'codex_cfd_screen_watch.ps1'
`$log = Join-Path `$controlDir 'codex_cfd_screen_watch.log'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherBody = @'
`$ErrorActionPreference = "Continue"
`$ProgressPreference = "SilentlyContinue"
`$captureRoot = '__CAPTURE_ROOT__'
`$capturePrefix = '__CAPTURE_PREFIX__'
`$windowPattern = '__WINDOW_PATTERN__'
`$captureCount = __CAPTURE_COUNT__
`$intervalSeconds = __INTERVAL_SECONDS__
`$keepLatest = __KEEP_LATEST__
`$noFullDesktop = __NO_FULL_DESKTOP__
`$log = "__LOG__"

"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath `$log -Append
New-Item -ItemType Directory -Force -Path `$captureRoot | Out-Null

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

`$csharp = @(
  'using System;',
  'using System.Text;',
  'using System.Runtime.InteropServices;',
  '',
  'public static class CodexScreenWatchWindowApi {',
  '  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);',
  '  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc enumProc, IntPtr lParam);',
  '  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);',
  '  [DllImport("user32.dll", SetLastError=true)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);',
  '  [DllImport("user32.dll", SetLastError=true)] public static extern int GetWindowTextLength(IntPtr hWnd);',
  '  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);',
  '  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);',
  '  [StructLayout(LayoutKind.Sequential)] public struct RECT {',
  '    public int Left;',
  '    public int Top;',
  '    public int Right;',
  '    public int Bottom;',
  '  }',
  '}'
) -join [Environment]::NewLine
Add-Type `$csharp

function ConvertTo-SafeFileName {
  param([string]`$Value)
  `$safe = `$Value -replace '[\\/:*?"<>|]+', '_'
  `$safe = `$safe -replace '\s+', '_'
  if (`$safe.Length -gt 80) { `$safe = `$safe.Substring(0, 80) }
  if ([string]::IsNullOrWhiteSpace(`$safe)) { return "window" }
  return `$safe.Trim("_")
}

function Save-ScreenRect {
  param(
    [Parameter(Mandatory=`$true)][int]`$Left,
    [Parameter(Mandatory=`$true)][int]`$Top,
    [Parameter(Mandatory=`$true)][int]`$Width,
    [Parameter(Mandatory=`$true)][int]`$Height,
    [Parameter(Mandatory=`$true)][string]`$Path
  )
  if (`$Width -lt 1 -or `$Height -lt 1) {
    throw "Invalid capture rectangle `${Left},`${Top},`${Width},`${Height}"
  }
  `$bmp = New-Object System.Drawing.Bitmap `$Width, `$Height
  `$g = [System.Drawing.Graphics]::FromImage(`$bmp)
  try {
    `$g.CopyFromScreen(`$Left, `$Top, 0, 0, (New-Object System.Drawing.Size `$Width, `$Height))
    `$bmp.Save(`$Path, [System.Drawing.Imaging.ImageFormat]::Png)
  }
  finally {
    `$g.Dispose()
    `$bmp.Dispose()
  }
}

function Get-VisibleWindows {
  `$windows = New-Object System.Collections.Generic.List[object]
  `$callback = [CodexScreenWatchWindowApi+EnumWindowsProc]{
    param([IntPtr]`$hWnd, [IntPtr]`$lParam)

    if (-not [CodexScreenWatchWindowApi]::IsWindowVisible(`$hWnd)) { return `$true }
    `$length = [CodexScreenWatchWindowApi]::GetWindowTextLength(`$hWnd)
    if (`$length -lt 1) { return `$true }

    `$sb = New-Object System.Text.StringBuilder (`$length + 1)
    [void][CodexScreenWatchWindowApi]::GetWindowText(`$hWnd, `$sb, `$sb.Capacity)
    `$title = `$sb.ToString()
    if ([string]::IsNullOrWhiteSpace(`$title)) { return `$true }

    `$rect = New-Object CodexScreenWatchWindowApi+RECT
    if (-not [CodexScreenWatchWindowApi]::GetWindowRect(`$hWnd, [ref]`$rect)) { return `$true }
    `$width = [int](`$rect.Right - `$rect.Left)
    `$height = [int](`$rect.Bottom - `$rect.Top)
    if (`$width -lt 80 -or `$height -lt 80) { return `$true }

    `$windowProcessId = 0
    [void][CodexScreenWatchWindowApi]::GetWindowThreadProcessId(`$hWnd, [ref]`$windowProcessId)
    `$processName = `$null
    try { `$processName = (Get-Process -Id ([int]`$windowProcessId) -ErrorAction Stop).ProcessName } catch {}

    `$matched = (`$title -match `$windowPattern -or [string]`$processName -match `$windowPattern)
    `$windows.Add([ordered]@{
      handle = `$hWnd.ToInt64()
      title = `$title
      processId = [int]`$windowProcessId
      processName = `$processName
      left = [int]`$rect.Left
      top = [int]`$rect.Top
      right = [int]`$rect.Right
      bottom = [int]`$rect.Bottom
      width = `$width
      height = `$height
      matched = [bool]`$matched
    }) | Out-Null

    return `$true
  }
  [void][CodexScreenWatchWindowApi]::EnumWindows(`$callback, [IntPtr]::Zero)
  return @(`$windows.ToArray())
}

`$runStamp = Get-Date -Format "yyyyMMdd_HHmmss"
`$outputDir = Join-Path `$captureRoot ("`$capturePrefix" + "_" + `$runStamp)
New-Item -ItemType Directory -Force -Path `$outputDir | Out-Null

`$samples = New-Object System.Collections.Generic.List[object]
`$captureErrors = New-Object System.Collections.Generic.List[object]

for (`$sampleIndex = 1; `$sampleIndex -le `$captureCount; `$sampleIndex++) {
  `$sampleStamp = Get-Date -Format "yyyyMMdd_HHmmss"
  `$sampleLabel = "sample_{0:000}" -f `$sampleIndex
  `$windows = @(Get-VisibleWindows)
  `$matchedWindows = @(`$windows | Where-Object { [bool]`$_.matched } | Sort-Object width,height -Descending)
  `$files = New-Object System.Collections.Generic.List[object]

  if (-not `$noFullDesktop) {
    `$bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
    `$desktopPath = Join-Path `$outputDir ("`$sampleLabel" + "_desktop_full.png")
    try {
      Save-ScreenRect -Left `$bounds.Left -Top `$bounds.Top -Width `$bounds.Width -Height `$bounds.Height -Path `$desktopPath
      `$files.Add([ordered]@{
        type = "desktop"
        path = `$desktopPath
        left = `$bounds.Left
        top = `$bounds.Top
        width = `$bounds.Width
        height = `$bounds.Height
      }) | Out-Null
    }
    catch {
      `$captureErrors.Add([ordered]@{ sample = `$sampleIndex; type = "desktop"; error = `$_.Exception.Message }) | Out-Null
    }
  }

  `$windowIndex = 0
  foreach (`$window in `$matchedWindows) {
    `$windowIndex++
    `$safeTitle = ConvertTo-SafeFileName -Value ([string]`$window.title)
    `$windowPath = Join-Path `$outputDir ("`$sampleLabel" + "_window_{0:00}_{1}.png" -f `$windowIndex, `$safeTitle)
    try {
      Save-ScreenRect -Left ([int]`$window.left) -Top ([int]`$window.top) -Width ([int]`$window.width) -Height ([int]`$window.height) -Path `$windowPath
      `$files.Add([ordered]@{
        type = "window"
        path = `$windowPath
        title = `$window.title
        processId = `$window.processId
        processName = `$window.processName
        left = `$window.left
        top = `$window.top
        width = `$window.width
        height = `$window.height
      }) | Out-Null
    }
    catch {
      `$captureErrors.Add([ordered]@{ sample = `$sampleIndex; type = "window"; title = `$window.title; error = `$_.Exception.Message }) | Out-Null
    }
  }

  `$samples.Add([ordered]@{
    sample = `$sampleIndex
    timestamp = `$sampleStamp
    windowPattern = `$windowPattern
    visibleWindowCount = `$windows.Count
    matchedWindowCount = `$matchedWindows.Count
    matchedWindows = @(`$matchedWindows)
    files = @(`$files.ToArray())
  }) | Out-Null

  if (`$sampleIndex -lt `$captureCount) { Start-Sleep -Seconds `$intervalSeconds }
}

`$metadata = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  outputDir = `$outputDir
  machine = `$env:COMPUTERNAME
  user = `$env:USERNAME
  session = `$env:SESSIONNAME
  capturePrefix = `$capturePrefix
  captureCount = `$captureCount
  intervalSeconds = `$intervalSeconds
  noFullDesktopCapture = [bool]`$noFullDesktop
  windowTitlePattern = `$windowPattern
  samples = @(`$samples.ToArray())
  captureErrors = @(`$captureErrors.ToArray())
}
`$metadataPath = Join-Path `$outputDir "capture_metadata.json"
`$metadata | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath `$metadataPath -Encoding ASCII

Get-ChildItem -LiteralPath `$captureRoot -Directory -Filter ("`$capturePrefix" + "_*") |
  Sort-Object LastWriteTime -Descending |
  Select-Object -Skip `$keepLatest |
  Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

"launcher finished `$(Get-Date -Format s) output=`$outputDir files=`$((Get-ChildItem -LiteralPath `$outputDir -File).Count)" | Tee-Object -FilePath `$log -Append
exit 0
'@

`$launcherBody = `$launcherBody.
  Replace('__CAPTURE_ROOT__', '$captureRootForLauncher').
  Replace('__CAPTURE_PREFIX__', '$capturePrefixForLauncher').
  Replace('__WINDOW_PATTERN__', '$windowPatternForLauncher').
  Replace('__CAPTURE_COUNT__', '$CaptureCount').
  Replace('__INTERVAL_SECONDS__', '$IntervalSeconds').
  Replace('__KEEP_LATEST__', '$KeepLatest').
  Replace('__NO_FULL_DESKTOP__', '$noFullDesktopLiteral').
  Replace('__LOG__', `$log)
`$launcherBody | Set-Content -LiteralPath `$launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
`$action = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + `$launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$taskName
`$deadline = (Get-Date).AddSeconds($($waitSeconds + $MaxExtraWaitSeconds))
`$taskTimedOut = `$false
`$pollCount = 0
do {
  Start-Sleep -Seconds $TaskPollSeconds
  `$pollCount++
  `$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
  `$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
  `$latest = if (Test-Path -LiteralPath `$captureRoot) {
    Get-ChildItem -LiteralPath `$captureRoot -Directory -Filter (`$capturePrefix + "_*") | Sort-Object LastWriteTime -Descending | Select-Object -First 1
  } else {
    `$null
  }
  `$latestFileCount = if (`$latest) { @(Get-ChildItem -LiteralPath `$latest.FullName -File -ErrorAction SilentlyContinue).Count } else { 0 }
  `$taskStateText = ''
  if (`$task) { `$taskStateText = `$task.State.ToString() }
  if (`$latestFileCount -gt 0 -and `$taskStateText -ne 'Running') { break }
} while ((Get-Date) -lt `$deadline)

`$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
if (`$task -and `$task.State.ToString() -eq 'Running') {
  `$taskTimedOut = `$true
  Stop-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 2
  `$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
  `$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
}
`$latest = if (Test-Path -LiteralPath `$captureRoot) {
  Get-ChildItem -LiteralPath `$captureRoot -Directory -Filter (`$capturePrefix + "_*") | Sort-Object LastWriteTime -Descending | Select-Object -First 1
} else {
  `$null
}

`$taskStateText = ''
if (`$task) { `$taskStateText = `$task.State.ToString() }
`$taskLastResultText = ''
if (`$info) { `$taskLastResultText = [string]`$info.LastTaskResult }
`$latestPathText = ''
if (`$latest) { `$latestPathText = `$latest.FullName }
Write-Output ('TASK_STATE=' + `$taskStateText)
Write-Output ('TASK_LAST_RESULT=' + `$taskLastResultText)
Write-Output ('TASK_TIMED_OUT=' + [bool]`$taskTimedOut)
Write-Output ('TASK_POLL_COUNT=' + `$pollCount)
Write-Output ('CONTROL_DIR=' + `$controlDir)
Write-Output ('CAPTURE_ROOT=' + `$captureRoot)
Write-Output ('LATEST=' + `$latestPathText)
Write-Output ('LOG=' + `$log)
if (`$latest) {
  Get-ChildItem -LiteralPath `$latest.FullName -File | Sort-Object Name | ForEach-Object {
    Write-Output ('FILE=' + `$_.FullName + '|LEN=' + `$_.Length)
  }
}

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
Write-Output ('TASK_EXISTS_AFTER_CLEANUP=' + [bool](Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue))
"@

$lines = @(Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteControlDir)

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

New-Item -ItemType Directory -Force -Path $LocalOutputRoot | Out-Null
Remove-OldCaptureDirectories -Root $LocalOutputRoot -Prefix $CapturePrefix -Keep $KeepLatest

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
  Remove-OldCaptureDirectories -Root $LocalOutputRoot -Prefix $CapturePrefix -Keep $KeepLatest
}

$result = [pscustomobject]@{
  SshHost = $config.sshHost
  RemoteControlDirectory = Get-LineValue -Name "CONTROL_DIR"
  RemoteCaptureRoot = Get-LineValue -Name "CAPTURE_ROOT"
  RemoteLog = Get-LineValue -Name "LOG"
  TaskLastResult = Get-LineValue -Name "TASK_LAST_RESULT"
  TaskState = Get-LineValue -Name "TASK_STATE"
  TaskTimedOut = Get-LineValue -Name "TASK_TIMED_OUT"
  TaskPollCount = Get-LineValue -Name "TASK_POLL_COUNT"
  TaskExistsAfterCleanup = Get-LineValue -Name "TASK_EXISTS_AFTER_CLEANUP"
  LatestRemoteCapture = $latestRemote
  RemoteFileCount = $fileRows.Count
  RemoteFiles = $fileRows
  Pulled = (-not $NoPull -and $null -ne $localDir)
  LocalDirectory = $localDir
  LocalFiles = $localFiles
  CaptureCount = $CaptureCount
  IntervalSeconds = $IntervalSeconds
  TaskPollSeconds = $TaskPollSeconds
  MaxExtraWaitSeconds = $MaxExtraWaitSeconds
  KeepLatest = $KeepLatest
}

if ($PassThru) { return $result }
$result | Format-List SshHost,RemoteControlDirectory,TaskLastResult,TaskState,TaskTimedOut,TaskPollCount,TaskExistsAfterCleanup,LatestRemoteCapture,RemoteFileCount,Pulled,LocalDirectory,CaptureCount,IntervalSeconds,TaskPollSeconds,MaxExtraWaitSeconds,KeepLatest
if ($localFiles.Count -gt 0) { $localFiles | Format-Table Name,Length,FullName -AutoSize }
