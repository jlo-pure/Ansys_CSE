param(
  [string]$OutputRoot = (Join-Path $PSScriptRoot "r4bgd11_visual_captures"),
  [string]$TargetTitlePattern = "R4BGD11|CODEX_TT_650_67MM_4_R4BGD11|codex_tt_650_67mm_rev4_r4bgd11",
  [string]$WindowTitlePattern = "DesignModeler|BladeEditor|Workbench|Turbo|AnsysFWW|RunWB2",
  [string]$VisualWindowPattern = "DesignModeler|BladeEditor|AnsysWBU|Geometry Editor",
  [string]$VisualProcessAllowPattern = "AnsysFWW|AnsysWBU|DesignModeler|BladeEditor|agt|dm",
  [switch]$NoFullDesktopCapture
)

$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

Add-Type @"
using System;
using System.Text;
using System.Runtime.InteropServices;

public static class CodexWindowApi {
  public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

  [DllImport("user32.dll")]
  public static extern bool EnumWindows(EnumWindowsProc enumProc, IntPtr lParam);

  [DllImport("user32.dll")]
  public static extern bool IsWindowVisible(IntPtr hWnd);

  [DllImport("user32.dll", SetLastError=true)]
  public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);

  [DllImport("user32.dll", SetLastError=true)]
  public static extern int GetWindowTextLength(IntPtr hWnd);

  [DllImport("user32.dll")]
  public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);

  [DllImport("user32.dll")]
  public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);

  [StructLayout(LayoutKind.Sequential)]
  public struct RECT {
    public int Left;
    public int Top;
    public int Right;
    public int Bottom;
  }
}
"@

function ConvertTo-SafeFileName {
  param([string]$Value)
  $safe = $Value -replace '[\\/:*?"<>|]+', '_'
  $safe = $safe -replace '\s+', '_'
  if ($safe.Length -gt 80) { $safe = $safe.Substring(0, 80) }
  if ([string]::IsNullOrWhiteSpace($safe)) { return "window" }
  return $safe.Trim("_")
}

function Save-ScreenRect {
  param(
    [Parameter(Mandatory=$true)][int]$Left,
    [Parameter(Mandatory=$true)][int]$Top,
    [Parameter(Mandatory=$true)][int]$Width,
    [Parameter(Mandatory=$true)][int]$Height,
    [Parameter(Mandatory=$true)][string]$Path
  )
  if ($Width -lt 1 -or $Height -lt 1) {
    throw "Invalid capture rectangle ${Left},${Top},${Width},${Height}"
  }
  $bmp = New-Object System.Drawing.Bitmap $Width, $Height
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  try {
    $g.CopyFromScreen($Left, $Top, 0, 0, (New-Object System.Drawing.Size $Width, $Height))
    $bmp.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
  }
  finally {
    $g.Dispose()
    $bmp.Dispose()
  }
}

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$outputDir = Join-Path $OutputRoot ("r4bgd11_visual_capture_" + $timestamp)
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null

$windows = New-Object System.Collections.Generic.List[object]
$callback = [CodexWindowApi+EnumWindowsProc]{
  param([IntPtr]$hWnd, [IntPtr]$lParam)

  if (-not [CodexWindowApi]::IsWindowVisible($hWnd)) { return $true }
  $length = [CodexWindowApi]::GetWindowTextLength($hWnd)
  if ($length -lt 1) { return $true }

  $sb = New-Object System.Text.StringBuilder ($length + 1)
  [void][CodexWindowApi]::GetWindowText($hWnd, $sb, $sb.Capacity)
  $title = $sb.ToString()
  if ([string]::IsNullOrWhiteSpace($title)) { return $true }

  $rect = New-Object CodexWindowApi+RECT
  if (-not [CodexWindowApi]::GetWindowRect($hWnd, [ref]$rect)) { return $true }
  $width = [int]($rect.Right - $rect.Left)
  $height = [int]($rect.Bottom - $rect.Top)
  if ($width -lt 100 -or $height -lt 100) { return $true }

  $windowProcessId = 0
  [void][CodexWindowApi]::GetWindowThreadProcessId($hWnd, [ref]$windowProcessId)
  $processName = $null
  try { $processName = (Get-Process -Id ([int]$windowProcessId) -ErrorAction Stop).ProcessName } catch {}

  $targetMatched = ($title -match $TargetTitlePattern -or [string]$processName -match $TargetTitlePattern)
  $contextMatched = ($title -match $WindowTitlePattern -or [string]$processName -match $WindowTitlePattern)
  $visualTitleMatched = ($title -match $VisualWindowPattern)
  $visualProcessMatched = ([string]$processName -match $VisualWindowPattern)
  $visualProcessAllowed = ([string]$processName -match $VisualProcessAllowPattern)
  $visualMatched = ($visualProcessMatched -or ($visualTitleMatched -and $visualProcessAllowed))

  $script:windows.Add([ordered]@{
    handle = $hWnd.ToInt64()
    title = $title
    processId = [int]$windowProcessId
    processName = $processName
    left = [int]$rect.Left
    top = [int]$rect.Top
    right = [int]$rect.Right
    bottom = [int]$rect.Bottom
    width = $width
    height = $height
    targetMatched = [bool]$targetMatched
    contextMatched = [bool]$contextMatched
    visualMatched = [bool]$visualMatched
    matched = [bool]($targetMatched -or $contextMatched -or $visualMatched)
  }) | Out-Null

  return $true
}

[void][CodexWindowApi]::EnumWindows($callback, [IntPtr]::Zero)

$captures = New-Object System.Collections.Generic.List[object]
$captureErrors = New-Object System.Collections.Generic.List[object]

if (-not $NoFullDesktopCapture) {
  $bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $path = Join-Path $outputDir "desktop_full.png"
  try {
    Save-ScreenRect -Left $bounds.Left -Top $bounds.Top -Width $bounds.Width -Height $bounds.Height -Path $path
    $captures.Add([ordered]@{
      type = "desktop"
      path = $path
      left = $bounds.Left
      top = $bounds.Top
      width = $bounds.Width
      height = $bounds.Height
    }) | Out-Null
  }
  catch {
    $captureErrors.Add([ordered]@{
      type = "desktop"
      error = $_.Exception.Message
    }) | Out-Null
  }
}

$targetWindows = @($windows | Where-Object { [bool]$_.targetMatched } | Sort-Object width,height -Descending)
$visualWindows = @($windows | Where-Object { [bool]$_.visualMatched } | Sort-Object width,height -Descending)
$contextWindows = @($windows | Where-Object { [bool]$_.contextMatched -and -not [bool]$_.targetMatched } | Sort-Object width,height -Descending)
$matchedWindows = @()
$seenWindows = @{}
foreach ($group in @($targetWindows, $visualWindows, $contextWindows)) {
  foreach ($window in @($group)) {
    $key = [string]$window.handle
    if (-not $seenWindows.ContainsKey($key)) {
      $seenWindows[$key] = $true
      $matchedWindows += $window
    }
  }
}
$index = 0
foreach ($window in $matchedWindows) {
  $index++
  $safeTitle = ConvertTo-SafeFileName -Value ([string]$window.title)
  $path = Join-Path $outputDir ("window_{0:00}_{1}.png" -f $index, $safeTitle)
  try {
    Save-ScreenRect -Left ([int]$window.left) -Top ([int]$window.top) -Width ([int]$window.width) -Height ([int]$window.height) -Path $path
    $captures.Add([ordered]@{
      type = "window"
      path = $path
      title = $window.title
      processId = $window.processId
      processName = $window.processName
      targetMatched = [bool]$window.targetMatched
      contextMatched = [bool]$window.contextMatched
      visualMatched = [bool]$window.visualMatched
      left = $window.left
      top = $window.top
      width = $window.width
      height = $window.height
    }) | Out-Null
  }
  catch {
    $captureErrors.Add([ordered]@{
      type = "window"
      title = $window.title
      processId = $window.processId
      error = $_.Exception.Message
    }) | Out-Null
  }
}

$metadata = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  outputDir = $outputDir
  machine = $env:COMPUTERNAME
  user = $env:USERNAME
  targetTitlePattern = $TargetTitlePattern
  windowTitlePattern = $WindowTitlePattern
  visualWindowPattern = $VisualWindowPattern
  visualProcessAllowPattern = $VisualProcessAllowPattern
  targetVisible = ($targetWindows.Count -gt 0)
  visualVisible = ($visualWindows.Count -gt 0)
  matchedTargetWindowCount = $targetWindows.Count
  matchedVisualWindowCount = $visualWindows.Count
  matchedContextWindowCount = $contextWindows.Count
  captureStatus = if ($targetWindows.Count -gt 0 -and $visualWindows.Count -gt 0) { "visual_editor_and_target_visible" } elseif ($targetWindows.Count -gt 0) { "target_context_only_no_visual_editor" } elseif ($visualWindows.Count -gt 0) { "visual_editor_only_target_not_visible" } elseif ($contextWindows.Count -gt 0) { "context_only_target_not_visible" } else { "desktop_only_target_not_visible" }
  note = "Run this script inside the interactive RDP session on the CFD PC after opening the R4BGD11 DesignModeler/BladeEditor geometry. A context-only capture is not visual proof."
  allWindows = @($windows.ToArray())
  matchedWindowCount = $matchedWindows.Count
  captures = @($captures.ToArray())
  captureErrors = @($captureErrors.ToArray())
}

$metadataPath = Join-Path $outputDir "capture_metadata.json"
$metadata | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $metadataPath -Encoding ASCII

if ($captures.Count -eq 0) {
  Write-Host "No screenshots captured. If the error says the handle is invalid, run this script inside the active RDP session, not through SSH." -ForegroundColor Yellow
}
elseif ($visualWindows.Count -eq 0) {
  Write-Host "R4BGD11 target/context was captured, but no DesignModeler/BladeEditor visual editor window was visible. Capture is context only and is not visual proof." -ForegroundColor Yellow
}
elseif ($targetWindows.Count -eq 0) {
  Write-Host "R4BGD11 target window was not visible. Capture is context only and is not visual proof." -ForegroundColor Yellow
}

[pscustomobject]@{
  OutputDir = $outputDir
  MetadataPath = $metadataPath
  TargetVisible = ($targetWindows.Count -gt 0)
  VisualVisible = ($visualWindows.Count -gt 0)
  MatchedWindowCount = $matchedWindows.Count
  MatchedTargetWindowCount = $targetWindows.Count
  MatchedVisualWindowCount = $visualWindows.Count
  CaptureStatus = $metadata["captureStatus"]
  CaptureCount = $captures.Count
  ErrorCount = $captureErrors.Count
}
