param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$LocalOutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$CapturePrefix = "openprop_discovery_capture",
  [string]$TargetTitlePattern = "Ansys Discovery|Discovery|Script Editor",
  [string]$WindowTitlePattern = "Ansys Discovery|Discovery|Script Editor|Workbench",
  [string]$VisualWindowPattern = "Ansys Discovery|Discovery|Script Editor",
  [string]$VisualProcessAllowPattern = "Discovery|SpaceClaim",
  [int]$KeepLatest = 4,
  [int]$WaitSeconds = 10,
  [switch]$NoFullDesktopCapture,
  [switch]$NoPull,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($KeepLatest -lt 1) { throw "KeepLatest must be at least 1." }
if ($WaitSeconds -lt 3) { throw "WaitSeconds must be at least 3." }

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
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "interactive_ui\openprop_discovery_capture"
$remoteCaptureRoot = Join-Path $remoteControlDir "captures"
$taskName = "Codex_OpenProp_Discovery_Capture"
$helperLocal = Join-Path $PSScriptRoot "capture-r4bgd11-visual-proof.ps1"
if (-not (Test-Path -LiteralPath $helperLocal)) { throw "Capture helper not found: $helperLocal" }

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteControlDir' | Out-Null" | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $helperLocal -RemoteDirectory $remoteControlDir

$targetPattern = ConvertTo-RemoteSingleQuotedString -Value $TargetTitlePattern
$windowPattern = ConvertTo-RemoteSingleQuotedString -Value $WindowTitlePattern
$visualPattern = ConvertTo-RemoteSingleQuotedString -Value $VisualWindowPattern
$allowPattern = ConvertTo-RemoteSingleQuotedString -Value $VisualProcessAllowPattern
$remoteCaptureRootLiteral = ConvertTo-RemoteSingleQuotedString -Value $remoteCaptureRoot
$capturePrefixLiteral = ConvertTo-RemoteSingleQuotedString -Value $CapturePrefix
$noFullDesktop = if ($NoFullDesktopCapture) { " -NoFullDesktopCapture" } else { "" }

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$taskName = '$taskName'
`$helper = Join-Path `$controlDir 'capture-r4bgd11-visual-proof.ps1'
`$captureRoot = $remoteCaptureRootLiteral
`$capturePrefix = $capturePrefixLiteral
New-Item -ItemType Directory -Force -Path `$controlDir,`$captureRoot | Out-Null

`$launcher = Join-Path `$controlDir 'codex_openprop_discovery_capture_once.ps1'
`$log = Join-Path `$controlDir 'codex_openprop_discovery_capture_once.log'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherBody = @'
`$ErrorActionPreference = "Continue"
"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append
try {
  & "__HELPER__" -OutputRoot "__CAPTURE_ROOT__" -TargetTitlePattern "__TARGET_PATTERN__" -WindowTitlePattern "__WINDOW_PATTERN__" -VisualWindowPattern "__VISUAL_PATTERN__" -VisualProcessAllowPattern "__ALLOW_PATTERN__"__NO_FULL_DESKTOP__ *>&1 | Tee-Object -FilePath "__LOG__" -Append
  Get-ChildItem -LiteralPath "__CAPTURE_ROOT__" -Directory -Filter "r4bgd11_visual_capture_*" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -Skip __KEEP_LATEST__ |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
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
  Replace('__HELPER__', `$helper).
  Replace('__CAPTURE_ROOT__', `$captureRoot).
  Replace('__CAPTURE_PREFIX__', `$capturePrefix).
  Replace('__TARGET_PATTERN__', $targetPattern).
  Replace('__WINDOW_PATTERN__', $windowPattern).
  Replace('__VISUAL_PATTERN__', $visualPattern).
  Replace('__ALLOW_PATTERN__', $allowPattern).
  Replace('__NO_FULL_DESKTOP__', '$noFullDesktop').
  Replace('__KEEP_LATEST__', '$KeepLatest')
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
`$latest = if (Test-Path -LiteralPath `$captureRoot) {
  Get-ChildItem -LiteralPath `$captureRoot -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1
} else {
  `$null
}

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
  $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
  $localDir = Join-Path $LocalOutputRoot ($CapturePrefix + "_" + $timestamp)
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
  RemoteControlDirectory = $remoteControlDir
  RemoteCaptureRoot = Get-LineValue -Name "CAPTURE_ROOT"
  TaskLastResult = Get-LineValue -Name "TASK_LAST_RESULT"
  TaskState = Get-LineValue -Name "TASK_STATE"
  TaskExistsAfterCleanup = Get-LineValue -Name "TASK_EXISTS_AFTER_CLEANUP"
  LatestRemoteCapture = $latestRemote
  RemoteFileCount = $fileRows.Count
  RemoteFiles = $fileRows
  Pulled = (-not $NoPull -and $null -ne $localDir)
  LocalDirectory = $localDir
  LocalFiles = $localFiles
  KeepLatest = $KeepLatest
}

if ($PassThru) { return $result }
$result | Format-List SshHost,RemoteControlDirectory,TaskLastResult,TaskState,TaskExistsAfterCleanup,LatestRemoteCapture,RemoteFileCount,Pulled,LocalDirectory,KeepLatest
if ($localFiles.Count -gt 0) { $localFiles | Format-Table Name,Length,FullName -AutoSize }
