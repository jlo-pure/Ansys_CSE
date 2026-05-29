param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CODEX_TT_650_67MM_ANSYS_PROCESS_REPORT_latest.json"),
  [switch]$NoWrite,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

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

function Get-AnsysComponent {
  param([string]$Name, [string]$CommandLine)
  $lowerName = ([string]$Name).ToLowerInvariant()
  $line = [string]$CommandLine

  if ($lowerName -eq "cfx5solve.exe") { return "CFX Solver" }
  if ($lowerName -eq "cfx5pre.exe") { return "CFX-Pre" }
  if ($lowerName -eq "preengine.exe") { return "CFX-Pre engine" }
  if ($lowerName -eq "cfdpost.exe") { return "CFD-Post" }
  if ($lowerName -eq "cfxtg.exe") { return "TurboGrid" }
  if ($lowerName -eq "runwb2.exe") { return "Workbench launcher" }
  if ($lowerName -eq "ansysfww.exe") { return "Workbench UI" }
  if ($lowerName -eq "ansyswbu.exe") { return "Workbench utility" }
  if ($lowerName -eq "ansyscl.exe") { return "ANSYS license client" }
  if ($lowerName -eq "ansyslmd.exe" -or $lowerName -eq "lmgrd.exe" -or $lowerName -eq "tomcat10.exe") { return "ANSYS licensing service" }
  if ($lowerName -eq "perl.exe" -and $line -match "cfx5pre\.pl") { return "CFX-Pre Perl wrapper" }
  if ($lowerName -eq "cmd.exe" -and $line -match "cfx5pre\.exe") { return "CFX-Pre command wrapper" }
  if ($lowerName -eq "python.exe" -and $line -match "ansys") { return "ANSYS Python helper" }
  return "ANSYS/CFX helper"
}

function Get-FirstReferencedPath {
  param([string]$CommandLine)
  if ([string]::IsNullOrWhiteSpace($CommandLine)) { return $null }

  $patterns = @(
    '[A-Za-z]:\\[^"<>|]+?\.wbpj',
    '[A-Za-z]:\\[^"<>|]+?\.res',
    '[A-Za-z]:\\[^"<>|]+?\.cfx',
    '[A-Za-z]:\\[^"<>|]+?\.def',
    '[A-Za-z]:\\[^"<>|]+?\.gtm',
    '[A-Za-z]:\\[^"<>|]+?\.pre',
    '[A-Za-z]:\\[^"<>|]+?\.agdb',
    '[A-Za-z]:\\[^"<>|]+?\.mshdb',
    '[A-Za-z]:\\[^"<>|]+?\.bgd',
    '[A-Za-z]:\\ansys_projects\\[^"\s<>|]+',
    '[A-Za-z]:\\Users\\ohara\\OneDrive\\Desktop\\Ansys\\[^"\s<>|]+',
    '[A-Za-z]:\\ansys_jobs\\[^"\s<>|]+'
  )

  foreach ($pattern in $patterns) {
    $match = [regex]::Match($CommandLine, $pattern, [Text.RegularExpressions.RegexOptions]::IgnoreCase)
    if ($match.Success) {
      return $match.Value.TrimEnd("\", "'", " ")
    }
  }
  return $null
}

function Get-ProjectHintFromPath {
  param([string]$Path, [string]$Component)
  if ([string]::IsNullOrWhiteSpace($Path)) {
    if ($Component -like "ANSYS licensing*") { return "ANSYS licensing service" }
    if ($Component -like "Workbench*") { return "Workbench GUI - project not visible in command line" }
    return "No project path in command line"
  }

  $p = $Path
  if ($p.IndexOf("codex_tt_650_67mm_rev4_r4bgd11_000_bladegen", [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    return "Codex R4BGD11 active project"
  }
  if ($p.IndexOf("codex_tt_650_67mm", [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    return "Codex TT 650/67 project"
  }
  if ($p.IndexOf("CW_IE_HP_files", [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    return "User CW_IE_HP CFX case"
  }
  if ($p.IndexOf("TW_files", [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    return "User TW CFX case"
  }
  if ($p.IndexOf("IE_CW", [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    return "User IE_CW project/case"
  }
  if ($p.IndexOf("ansys_jobs", [StringComparison]::OrdinalIgnoreCase) -ge 0) {
    return "ANSYS job helper/session file"
  }
  return $p
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath

$remoteScript = @"
`$namePattern = '^(ansyscl|ansyslmd|ansysfww|ansysfw|ansyswbu|runwb2|cfx5pre|cfx5solve|cfdpost|cfxtg|preengine|perl|cmd|python|lmgrd|tomcat10)\.exe$'
`$linePattern = 'ANSYS Inc|\\ANSYS\\|\\ansys_projects\\|\\ansys_jobs\\|CFX|cfx|\.wbpj|\.cfx|\.res|\.def|\.gtm'
`$rows = @(
  Get-CimInstance Win32_Process |
    Where-Object {
      `$_.Name -match `$namePattern -or ([string]`$_.CommandLine) -match `$linePattern
    } |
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
ConvertTo-Json -InputObject `$rows -Depth 6
"@

$remoteJson = (Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remoteScript) -join "`n"
$rows = @(ConvertFrom-CfdJsonArray -Json $remoteJson)

$byPid = @{}
foreach ($row in $rows) {
  $byPid[[int]$row.ProcessId] = $row
}

$classified = @(
  foreach ($row in $rows) {
    $component = Get-AnsysComponent -Name ([string]$row.Name) -CommandLine ([string]$row.CommandLine)
    $path = Get-FirstReferencedPath -CommandLine ([string]$row.CommandLine)
    $hint = Get-ProjectHintFromPath -Path $path -Component $component
    $codexOwned = Test-CodexOwnedCommandLine -CommandLine ([string]$row.CommandLine)

    [pscustomobject][ordered]@{
      Name = [string]$row.Name
      ProcessId = [int]$row.ProcessId
      ParentProcessId = [int]$row.ParentProcessId
      CreationDate = [string]$row.CreationDate
      Component = $component
      ReferencedPath = $path
      ProjectHint = $hint
      IsCodexOwnedCommandLine = [bool]$codexOwned
      ExecutablePath = [string]$row.ExecutablePath
      CommandLine = [string]$row.CommandLine
    }
  }
)

$classifiedByPid = @{}
foreach ($row in $classified) {
  $classifiedByPid[[int]$row.ProcessId] = $row
}

# Inherit a useful project hint from parents for helper processes like ansyscl.exe.
foreach ($row in $classified) {
  if ($row.ProjectHint -ne "No project path in command line" -and $row.ProjectHint -ne "ANSYS licensing service") {
    continue
  }
  $seen = @{}
  $parentId = [int]$row.ParentProcessId
  while ($parentId -gt 0 -and $classifiedByPid.ContainsKey($parentId) -and -not $seen.ContainsKey($parentId)) {
    $seen[$parentId] = $true
    $parent = $classifiedByPid[$parentId]
    if ($parent.ProjectHint -ne "No project path in command line" -and $parent.ProjectHint -ne "ANSYS licensing service") {
      $row.ProjectHint = $parent.ProjectHint
      if ([string]::IsNullOrWhiteSpace($row.ReferencedPath)) {
        $row.ReferencedPath = $parent.ReferencedPath
      }
      break
    }
    $parentId = [int]$parent.ParentProcessId
  }
}

$activeSolver = @($classified | Where-Object { $_.Name -in @("cfx5solve.exe", "cfxtg.exe", "cfdpost.exe") })
$codexOwned = @($classified | Where-Object { $_.IsCodexOwnedCommandLine })
$licenseHelpers = @($classified | Where-Object { $_.Component -like "ANSYS license*" -or $_.Component -eq "ANSYS licensing service" })

$groups = @(
  $classified |
    Group-Object ProjectHint |
    Sort-Object @{ Expression = "Count"; Descending = $true }, @{ Expression = "Name"; Descending = $false } |
    ForEach-Object {
      $items = @($_.Group)
      [ordered]@{
        ProjectHint = $_.Name
        Count = [int]$_.Count
        Components = @($items | Group-Object Component | Sort-Object @{ Expression = "Count"; Descending = $true }, @{ Expression = "Name"; Descending = $false } | ForEach-Object { "{0} x {1}" -f $_.Count, $_.Name })
        ProcessIds = @($items | Sort-Object ProcessId | ForEach-Object { [int]$_.ProcessId })
        ReferencedPaths = @($items | Where-Object { -not [string]::IsNullOrWhiteSpace($_.ReferencedPath) } | Select-Object -ExpandProperty ReferencedPath -Unique)
        CodexOwnedCount = @($items | Where-Object { $_.IsCodexOwnedCommandLine }).Count
      }
    }
)

$result = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  sshHost = $config.sshHost
  outputPath = $OutputPath
  processCount = $classified.Count
  groupCount = $groups.Count
  activeSolverProcessCount = $activeSolver.Count
  codexOwnedProcessCount = $codexOwned.Count
  licenseHelperProcessCount = $licenseHelpers.Count
  summary = if ($codexOwned.Count -gt 0) {
    "Codex-owned ANSYS/CFX process found. Review before starting new automation."
  }
  elseif ($activeSolver.Count -gt 0) {
    "No Codex-owned ANSYS/CFX process found, but active solver/post/TurboGrid processes exist."
  }
  else {
    "No Codex-owned ANSYS/CFX process found. Listed processes are user/baseline GUI, CFX-Pre, or licensing/helper processes."
  }
  groups = $groups
  processes = @($classified | Sort-Object ProjectHint, Component, ProcessId)
}

if (-not $NoWrite) {
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutputPath) | Out-Null
  $result | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $OutputPath -Encoding ASCII
}

if ($PassThru) { return [pscustomobject]$result }

[pscustomobject]$result | Format-List generatedAtLocal,sshHost,processCount,groupCount,activeSolverProcessCount,codexOwnedProcessCount,licenseHelperProcessCount,summary,outputPath
$groups | Format-Table ProjectHint,Count,CodexOwnedCount -AutoSize
