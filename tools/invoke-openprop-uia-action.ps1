param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$WindowTitlePattern = "A: Geometry - DesignModeler",
  [string]$FilterPattern = "NDF|BGD|Blade|FlowPath|Parameters|Generate|Import|Load|File|Open",
  [string]$InvokeName = "",
  [int]$WaitSeconds = 8,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($WaitSeconds -lt 3) { throw "WaitSeconds must be at least 3." }

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$runId = "openprop_uia_action_" + (Get-Date -Format "yyyyMMdd_HHmmss")
$localRunDir = Join-Path (Join-Path $repoRoot "workbench_runs") $runId
$remoteControlDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_uia_action") $runId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$settings = [ordered]@{
  windowTitlePattern = $WindowTitlePattern
  filterPattern = $FilterPattern
  invokeName = $InvokeName
}
$settingsJson = $settings | ConvertTo-Json -Depth 5 -Compress
$settingsB64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($settingsJson))

$remoteScript = @"
`$ErrorActionPreference = "Stop"
`$controlDir = '$remoteControlDir'
`$taskName = 'Codex_OpenProp_UIA_Action'
New-Item -ItemType Directory -Force -Path `$controlDir | Out-Null
`$launcher = Join-Path `$controlDir 'openprop_uia_action.ps1'
`$out = Join-Path `$controlDir 'openprop_uia_action.json'
`$log = Join-Path `$controlDir 'openprop_uia_action.log'
Remove-Item -LiteralPath `$out, `$log -Force -ErrorAction SilentlyContinue

`$launcherBody = @'
`$ErrorActionPreference = "Continue"
try {
  Add-Type -AssemblyName UIAutomationClient
  Add-Type -AssemblyName UIAutomationTypes
  `$settingsJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String("__SETTINGS_B64__"))
  `$settings = `$settingsJson | ConvertFrom-Json

  `$root = [System.Windows.Automation.AutomationElement]::RootElement
  `$children = `$root.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
  `$windows = @()
  `$win = `$null
  for (`$i = 0; `$i -lt `$children.Count; `$i++) {
    `$el = `$children.Item(`$i)
    `$name = [string]`$el.Current.Name
    `$row = [ordered]@{
      name = `$name
      class = [string]`$el.Current.ClassName
      processId = [int]`$el.Current.ProcessId
      automationId = [string]`$el.Current.AutomationId
      controlType = [string]`$el.Current.ControlType.ProgrammaticName
    }
    if (`$name -match `$settings.windowTitlePattern -or `$name -match 'DesignModeler|Workbench|OpenProp|OPENPROP|Geometry') {
      `$windows += [pscustomobject]`$row
    }
    if (-not `$win -and `$name -match `$settings.windowTitlePattern) {
      `$win = `$el
    }
  }

  `$controls = @()
  `$invokeResults = @()
  if (`$win) {
    try { `$win.SetFocus() } catch {}
    `$desc = `$win.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
    for (`$i = 0; `$i -lt `$desc.Count; `$i++) {
      `$el = `$desc.Item(`$i)
      `$name = [string]`$el.Current.Name
      `$aid = [string]`$el.Current.AutomationId
      `$ctype = [string]`$el.Current.ControlType.ProgrammaticName
      `$class = [string]`$el.Current.ClassName
      if (`$name -match `$settings.filterPattern -or `$aid -match `$settings.filterPattern -or `$class -match `$settings.filterPattern) {
        `$rect = `$el.Current.BoundingRectangle
        `$patterns = @()
        `$patternIds = @(
          [System.Windows.Automation.InvokePattern]::Pattern,
          [System.Windows.Automation.SelectionItemPattern]::Pattern,
          [System.Windows.Automation.ValuePattern]::Pattern
        )
        `$legacyPatternType = [type]::GetType('System.Windows.Automation.LegacyIAccessiblePattern, UIAutomationClient', `$false)
        if (`$legacyPatternType) {
          `$patternIds += `$legacyPatternType.GetField('Pattern').GetValue(`$null)
        }
        foreach (`$p in `$patternIds) {
          try {
            `$patternObject = `$el.GetCurrentPattern(`$p)
            if (`$patternObject) { `$patterns += `$p.ProgrammaticName }
          }
          catch {}
        }
        `$controls += [pscustomobject][ordered]@{
          name = `$name
          automationId = `$aid
          controlType = `$ctype
          class = `$class
          x = [double]`$rect.X
          y = [double]`$rect.Y
          width = [double]`$rect.Width
          height = [double]`$rect.Height
          patterns = `$patterns
        }
      }
    }

    if (-not [string]::IsNullOrWhiteSpace([string]`$settings.invokeName)) {
      `$targets = @()
      for (`$i = 0; `$i -lt `$desc.Count; `$i++) {
        `$el = `$desc.Item(`$i)
        `$name = [string]`$el.Current.Name
        `$aid = [string]`$el.Current.AutomationId
        if (`$name -match `$settings.invokeName -or `$aid -match `$settings.invokeName) {
          `$targets += `$el
        }
      }
      foreach (`$target in `$targets | Select-Object -First 3) {
        `$name = [string]`$target.Current.Name
        `$aid = [string]`$target.Current.AutomationId
        `$method = ''
        `$ok = `$false
        `$err = ''
        try { `$target.SetFocus() } catch {}
        Start-Sleep -Milliseconds 250
        try {
          `$invoke = `$target.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
          `$invoke.Invoke()
          `$method = 'InvokePattern'
          `$ok = `$true
        }
        catch {
          `$legacyPatternType = [type]::GetType('System.Windows.Automation.LegacyIAccessiblePattern, UIAutomationClient', `$false)
          if (`$legacyPatternType) {
            try {
              `$legacyPattern = `$legacyPatternType.GetField('Pattern').GetValue(`$null)
              `$legacy = `$target.GetCurrentPattern(`$legacyPattern)
              `$legacy.DoDefaultAction()
              `$method = 'LegacyIAccessiblePattern'
              `$ok = `$true
            }
            catch {
              `$err = `$_.Exception.Message
            }
          }
          else {
            `$err = `$_.Exception.Message
          }
        }
        `$invokeResults += [pscustomobject][ordered]@{
          name = `$name
          automationId = `$aid
          method = `$method
          ok = [bool]`$ok
          error = `$err
        }
        if (`$ok) { break }
      }
    }
  }

  [pscustomobject][ordered]@{
    settings = `$settings
    windows = `$windows
    targetWindowFound = [bool]`$win
    controls = `$controls
    invokeResults = `$invokeResults
  } | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath "__OUT__" -Encoding ASCII
  "ok" | Set-Content -LiteralPath "__LOG__" -Encoding ASCII
  exit 0
}
catch {
  `$_.Exception.ToString() | Set-Content -LiteralPath "__LOG__" -Encoding ASCII
  exit 1
}
'@
`$launcherBody = `$launcherBody.Replace('__SETTINGS_B64__', '$settingsB64').Replace('__OUT__', `$out).Replace('__LOG__', `$log)
`$launcherBody | Set-Content -LiteralPath `$launcher -Encoding ASCII

try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
`$action = New-ScheduledTaskAction -Execute (Join-Path `$env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe') -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + `$launcher + '"')
`$trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddMinutes(1))
`$principal = New-ScheduledTaskPrincipal -UserId `$env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName `$taskName -Action `$action -Trigger `$trigger -Principal `$principal -Force | Out-Null
Start-ScheduledTask -TaskName `$taskName
Start-Sleep -Seconds $WaitSeconds
`$task = Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue
`$info = if (`$task) { Get-ScheduledTaskInfo -TaskName `$taskName } else { `$null }
try { Unregister-ScheduledTask -TaskName `$taskName -Confirm:`$false -ErrorAction SilentlyContinue } catch {}
[pscustomobject][ordered]@{
  taskState = if (`$task) { `$task.State.ToString() } else { "" }
  taskLastResult = if (`$info) { [string]`$info.LastTaskResult } else { "" }
  taskExistsAfterCleanup = [bool](Get-ScheduledTask -TaskName `$taskName -ErrorAction SilentlyContinue)
  outputPath = `$out
  logPath = `$log
  output = if (Test-Path -LiteralPath `$out) { [string](Get-Content -LiteralPath `$out -Raw) } else { "" }
  log = if (Test-Path -LiteralPath `$log) { [string](Get-Content -LiteralPath `$log -Raw) } else { "" }
} | ConvertTo-Json -Depth 10
"@

$remoteJson = (Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteControlDir -ScriptName "run_openprop_uia_action.ps1") -join "`n"
$remoteResult = $remoteJson | ConvertFrom-Json

$uiaOutput = $null
if (-not [string]::IsNullOrWhiteSpace([string]$remoteResult.output)) {
  $uiaOutput = $remoteResult.output | ConvertFrom-Json
}

$result = [pscustomobject][ordered]@{
  RunId = $runId
  SshHost = [string]$config.sshHost
  LocalDirectory = $localRunDir
  RemoteControlDirectory = $remoteControlDir
  WindowTitlePattern = $WindowTitlePattern
  FilterPattern = $FilterPattern
  InvokeName = $InvokeName
  TaskLastResult = [string]$remoteResult.taskLastResult
  TaskLog = [string]$remoteResult.log
  Output = $uiaOutput
}

$result | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $localRunDir "summary.json") -Encoding ASCII

if ($PassThru) { return $result }

$result | Format-List RunId,SshHost,WindowTitlePattern,InvokeName,TaskLastResult,LocalDirectory
if ($uiaOutput -and $uiaOutput.controls) {
  $uiaOutput.controls | Select-Object name,automationId,controlType,class,x,y,width,height,@{Name="patterns";Expression={($_.patterns -join ",")}} | Format-Table -AutoSize
}
if ($uiaOutput -and $uiaOutput.invokeResults) {
  $uiaOutput.invokeResults | Format-Table -AutoSize
}
