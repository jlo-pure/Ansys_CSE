param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [Parameter(Mandatory=$true)][string]$RemotePythonPath,
  [Parameter(Mandatory=$true)][string]$RemoteScriptPath,
  [string[]]$Arguments = @(),
  [string]$RemoteWorkingDirectory = "",
  [int]$WaitSeconds = 240,
  [switch]$CleanupCodexDiscoveryBackend,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 5) { throw "WaitSeconds must be at least 5." }

function ConvertTo-RemoteSingleQuotedString {
  param([string]$Value)
  return "'" + ($Value -replace "'", "''") + "'"
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if ([string]::IsNullOrWhiteSpace($RemoteWorkingDirectory)) {
  $RemoteWorkingDirectory = Join-Path ([string]$config.remoteRunRoot) "interactive_python"
}
$taskName = "Codex_Interactive_Python"
$remoteControlDir = Join-Path ([string]$config.remoteRunRoot) "interactive_python_control"

$argList = @($Arguments | ForEach-Object { ConvertTo-RemoteSingleQuotedString -Value $_ })
$argArrayLiteral = "@(" + ($argList -join ",") + ")"
$argArrayLiteralEscaped = $argArrayLiteral -replace "'", "''"
$cleanupLiteral = if ($CleanupCodexDiscoveryBackend) { '$true' } else { '$false' }

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$workDir = '$RemoteWorkingDirectory'
`$taskName = '$taskName'
New-Item -ItemType Directory -Force -Path `$controlDir,`$workDir | Out-Null
`$launcher = Join-Path `$controlDir 'codex_interactive_python.ps1'
`$log = Join-Path `$controlDir 'codex_interactive_python.log'
Remove-Item -LiteralPath `$log -Force -ErrorAction SilentlyContinue

`$launcherLines = @(
  '`$ErrorActionPreference = "Continue"',
  '"launcher started `$(Get-Date -Format s) user=`$env:USERNAME session=`$env:SESSIONNAME" | Tee-Object -FilePath "__LOG__" -Append',
  'Set-Location -LiteralPath "__WORK_DIR__"',
  '`$py = "__PYTHON__"',
  '`$script = "__SCRIPT__"',
  '`$argsForScript = __ARGS__',
  '& `$py `$script @argsForScript *>&1 | Tee-Object -FilePath "__LOG__" -Append',
  '"python exit=`$LASTEXITCODE" | Tee-Object -FilePath "__LOG__" -Append',
  '"launcher finished `$(Get-Date -Format s)" | Tee-Object -FilePath "__LOG__" -Append',
  'exit `$LASTEXITCODE'
)
`$launcherBody = (`$launcherLines -join [Environment]::NewLine)
`$launcherBody = `$launcherBody.
  Replace('__LOG__', `$log).
  Replace('__WORK_DIR__', `$workDir).
  Replace('__PYTHON__', '$RemotePythonPath').
  Replace('__SCRIPT__', '$RemoteScriptPath').
  Replace('__ARGS__', '$argArrayLiteralEscaped')
`$launcherBody | Set-Content -LiteralPath `$launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
`$powerShellExe = Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
`$action = New-ScheduledTaskAction -Execute `$powerShellExe -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + `$launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddDays(7))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$taskName

`$deadline = (Get-Date).AddSeconds($WaitSeconds)
do {
  Start-Sleep -Seconds 3
  `$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
} while (`$task -and `$task.State -eq 'Running' -and (Get-Date) -lt `$deadline)

`$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}

if ($cleanupLiteral) {
  Get-CimInstance Win32_Process |
    Where-Object { `$_.Name -eq 'Discovery.exe' -and `$_.CommandLine -match 'ADDINMANIFESTFILE|transport-mode|ApiServer' } |
    ForEach-Object { Stop-Process -Id `$_.ProcessId -Force -ErrorAction SilentlyContinue }
}

[pscustomobject]@{
  taskState = if (`$task) { `$task.State.ToString() } else { "" }
  taskLastResult = if (`$info) { [string]`$info.LastTaskResult } else { "" }
  taskExistsAfterCleanup = [bool](Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue)
  logPath = `$log
  log = if (Test-Path -LiteralPath `$log) { [string](Get-Content -LiteralPath `$log -Raw) } else { "" }
} | ConvertTo-Json -Depth 5
"@

$json = (Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -RemoteDirectory $remoteControlDir -Script $remoteScript) -join "`n"
$result = $json | ConvertFrom-Json

if ($PassThru) { return $result }
$result | Format-List taskState,taskLastResult,taskExistsAfterCleanup,logPath,log
