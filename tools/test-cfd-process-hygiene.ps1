param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$BaselinePath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_PROCESS_BASELINE.json"),
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_PROCESS_HYGIENE_latest.json"),
  [switch]$UpdateBaseline,
  [switch]$NoWrite,
  [switch]$FailOnUnexpected,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function Get-ProcessIdentityKey {
  param($Row)
  return ("{0}|{1}|{2}" -f ([string]$Row.Name).ToLowerInvariant(), [int]$Row.ProcessId, [string]$Row.CreationDate)
}

function Test-CodexOwnedCommandLine {
  param([string]$CommandLine)
  if ([string]::IsNullOrWhiteSpace($CommandLine)) { return $false }
  $patterns = @(
    "C:\ansys_projects\codex_",
    "C:\Users\ohara\codex_cse_runs",
    "C:\AI_projects\Ansys_CSE",
    "CODEX_TT_650_67MM",
    "r4bgd11"
  )
  foreach ($pattern in $patterns) {
    if ($CommandLine.IndexOf($pattern, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
      return $true
    }
  }
  return $false
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$targetNames = @("cfx5solve.exe", "cfxtg.exe", "cfdpost.exe", "cfx5pre.exe", "RunWB2.exe", "AnsysFWW.exe")
$hardActiveNames = @("cfx5solve.exe", "cfxtg.exe", "cfdpost.exe")

$remoteScript = @"
`$targetNames = @("cfx5solve.exe", "cfxtg.exe", "cfdpost.exe", "cfx5pre.exe", "RunWB2.exe", "AnsysFWW.exe")
`$rows = @(
  Get-CimInstance Win32_Process |
    Where-Object { `$targetNames -contains `$_.Name } |
    ForEach-Object {
      `$created = `$null
      try {
        `$created = [Management.ManagementDateTimeConverter]::ToDateTime(`$_.CreationDate).ToString("o")
      }
      catch {
        `$created = [string]`$_.CreationDate
      }
      [pscustomobject]@{
        Name = `$_.Name
        ProcessId = [int]`$_.ProcessId
        ParentProcessId = [int]`$_.ParentProcessId
        CreationDate = `$created
        ExecutablePath = `$_.ExecutablePath
        CommandLine = `$_.CommandLine
      }
    } |
    Sort-Object Name, ProcessId
)
ConvertTo-Json -InputObject `$rows -Depth 5
"@

$remoteJson = (Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remoteScript) -join "`n"
$processes = @(ConvertFrom-CfdJsonArray -Json $remoteJson)

$baselineRows = @()
if (Test-Path -LiteralPath $BaselinePath) {
  $baseline = Get-Content -Raw -LiteralPath $BaselinePath | ConvertFrom-Json
  $baselineRows = @($baseline.processes)
}

$baselineKeys = @{}
foreach ($row in $baselineRows) {
  $baselineKeys[(Get-ProcessIdentityKey $row)] = $true
}

if ($UpdateBaseline) {
  $baselineObject = [ordered]@{
    generatedAtLocal = (Get-Date).ToString("s")
    sshHost = $config.sshHost
    note = "Known pre-existing ANSYS/CFX processes on the CFD host. Do not kill these from automation unless the user explicitly asks."
    processes = @(
      foreach ($row in $processes) {
        [ordered]@{
          Name = [string]$row.Name
          ProcessId = [int]$row.ProcessId
          ParentProcessId = [int]$row.ParentProcessId
          CreationDate = [string]$row.CreationDate
          ExecutablePath = [string]$row.ExecutablePath
          CommandLine = [string]$row.CommandLine
        }
      }
    )
  }
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $BaselinePath) | Out-Null
  $baselineObject | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $BaselinePath -Encoding ASCII
  $baselineRows = @($baselineObject.processes)
  $baselineKeys = @{}
  foreach ($row in $baselineRows) {
    $baselineKeys[(Get-ProcessIdentityKey $row)] = $true
  }
}

$classified = @(
  foreach ($row in $processes) {
    $name = ([string]$row.Name)
    $lowerName = $name.ToLowerInvariant()
    $key = Get-ProcessIdentityKey $row
    $isBaseline = $baselineKeys.ContainsKey($key)
    $isHardActive = $hardActiveNames -contains $lowerName
    $isCodexOwned = Test-CodexOwnedCommandLine -CommandLine ([string]$row.CommandLine)

    $severity = "info"
    $status = "baseline"
    if (-not $isBaseline -and $isCodexOwned) {
      $severity = "block"
      $status = "unexpected_codex_owned"
    }
    elseif (-not $isBaseline -and $isHardActive) {
      $severity = "warn"
      $status = "active_external_solver_or_post"
    }
    elseif (-not $isBaseline) {
      $severity = "warn"
      $status = "new_external_or_gui"
    }

    [pscustomobject][ordered]@{
      Name = $name
      ProcessId = [int]$row.ProcessId
      ParentProcessId = [int]$row.ParentProcessId
      CreationDate = [string]$row.CreationDate
      IsBaseline = [bool]$isBaseline
      IsCodexOwnedCommandLine = [bool]$isCodexOwned
      Severity = $severity
      Status = $status
      ExecutablePath = [string]$row.ExecutablePath
      CommandLine = [string]$row.CommandLine
    }
  }
)

$unexpected = @($classified | Where-Object { $_.Severity -eq "block" })
$warnings = @($classified | Where-Object { $_.Severity -eq "warn" })

$result = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  sshHost = $config.sshHost
  baselinePath = $BaselinePath
  baselineUpdated = [bool]$UpdateBaseline
  targetNames = $targetNames
  processCount = $classified.Count
  baselineProcessCount = $baselineRows.Count
  unexpectedCount = $unexpected.Count
  warningCount = $warnings.Count
  hasUnexpectedActiveCfdProcess = ($unexpected.Count -gt 0)
  summary = if ($unexpected.Count -gt 0) {
    "Unexpected Codex-owned CFD process found on CFD host."
  }
  elseif ($warnings.Count -gt 0) {
    "No unexpected Codex-owned CFD process found, but external solver/post or GUI ANSYS process exists."
  }
  else {
    "No unexpected CFD process found relative to baseline."
  }
  unexpected = $unexpected
  warnings = $warnings
  processes = $classified
}

if (-not $NoWrite) {
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutputPath) | Out-Null
  $result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $OutputPath -Encoding ASCII
}

if ($PassThru) { return [pscustomobject]$result }

[pscustomobject]$result | Format-List generatedAtLocal,sshHost,baselineUpdated,processCount,baselineProcessCount,unexpectedCount,warningCount,hasUnexpectedActiveCfdProcess,summary,baselinePath
if ($unexpected.Count -gt 0) {
  $unexpected | Format-Table Name,ProcessId,CreationDate,Status,IsCodexOwnedCommandLine -AutoSize
}
elseif ($warnings.Count -gt 0) {
  $warnings | Format-Table Name,ProcessId,CreationDate,Status,IsCodexOwnedCommandLine -AutoSize
}

if ($FailOnUnexpected -and $unexpected.Count -gt 0) {
  exit 1
}
