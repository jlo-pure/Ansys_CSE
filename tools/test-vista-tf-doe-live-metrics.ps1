param(
  [string]$ProjectKey = "IE_CW_VTF",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$RemoteDoeCsv = "C:\ansys_projects\codex_cse_macros\doe.csv",
  [string]$RemoteMacroPath = "C:\ansys_projects\codex_cse_macros\VistaTFCentrifugalCompressorReport.cse",
  [int]$ExpectedMacroBuildId = 2236,
  [int]$MinRowsForVariation = 2,
  [string]$OutputPrefix = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\VISTA_TF_DOE_LIVE_METRIC_RECHECK_latest"),
  [switch]$KeepScratch,
  [switch]$FailOnError,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function ConvertFrom-RemoteJsonObject {
  param([Parameter(Mandatory=$true)][string[]]$Output)
  $text = ($Output -join [Environment]::NewLine)
  $start = $text.IndexOf("{")
  $end = $text.LastIndexOf("}")
  if ($start -lt 0 -or $end -lt $start) {
    throw "Remote command did not return a JSON object. Output: $text"
  }
  return ($text.Substring($start, $end - $start + 1) | ConvertFrom-Json)
}

function Get-NumericStats {
  param([object[]]$Values)
  $numeric = New-Object System.Collections.Generic.List[double]
  foreach ($value in $Values) {
    $parsed = 0.0
    if ([double]::TryParse([string]$value, [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$parsed)) {
      if (-not [double]::IsNaN($parsed) -and -not [double]::IsInfinity($parsed)) { $numeric.Add($parsed) | Out-Null }
    }
  }
  if ($numeric.Count -eq 0) { return $null }
  $measure = $numeric | Measure-Object -Minimum -Maximum -Average
  $uniqueCount = @($numeric | ForEach-Object { [math]::Round($_, 12) } | Sort-Object -Unique).Count
  return [ordered]@{
    count = $numeric.Count
    uniqueCount = $uniqueCount
    min = [double]$measure.Minimum
    max = [double]$measure.Maximum
    range = [double]$measure.Maximum - [double]$measure.Minimum
    average = [double]$measure.Average
  }
}

function Read-VistaTfDoeCsv {
  param([Parameter(Mandatory=$true)][string]$Path)
  $lines = Get-Content -LiteralPath $Path
  $mapping = [ordered]@{}
  $mappingLine = @($lines | Where-Object { $_ -like "# ,P*" } | Select-Object -First 1)
  if ($mappingLine) {
    foreach ($part in (($mappingLine -replace "^#\s*,", "") -split ",")) {
      if ($part -match "^\s*(P\d+)\s+-\s+(.+?)\s*$") {
        $mapping[$matches[1]] = $matches[2]
      }
    }
  }

  $headerIndex = -1
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -like "Name,*") {
      $headerIndex = $i
      break
    }
  }
  if ($headerIndex -lt 0) { throw "DOE CSV has no Name,* header: $Path" }

  $csvText = (($lines[$headerIndex..($lines.Count - 1)] | Where-Object { $_ -and -not $_.StartsWith("#") }) -join [Environment]::NewLine)
  $rows = @($csvText | ConvertFrom-Csv)
  return [pscustomobject]@{
    Path = $Path
    ParameterMap = $mapping
    Rows = $rows
  }
}

function Get-ParameterForLabel {
  param(
    [Parameter(Mandatory=$true)]$ParameterMap,
    [Parameter(Mandatory=$true)][string]$Label
  )
  foreach ($entry in $ParameterMap.GetEnumerator()) {
    if ([string]$entry.Value -eq $Label) { return [string]$entry.Key }
  }
  return $null
}

function Get-DoeLabelStats {
  param(
    [Parameter(Mandatory=$true)]$Doe,
    [Parameter(Mandatory=$true)][string]$Label
  )
  $parameter = Get-ParameterForLabel -ParameterMap $Doe.ParameterMap -Label $Label
  $values = @()
  if ($parameter) {
    $values = @($Doe.Rows | ForEach-Object { $_.$parameter })
  }
  return [ordered]@{
    parameter = $parameter
    label = $Label
    stats = if ($parameter) { Get-NumericStats -Values $values } else { $null }
  }
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey } | Select-Object -First 1)
if (-not $project) { throw "Unknown ProjectKey: $ProjectKey" }

$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$scratchRoot = Join-Path $repoRoot ("scratch\vista_tf_doe_live_metrics_{0}" -f $runId)
$localDoeCsv = Join-Path $scratchRoot "doe.csv"
$remoteScratchRoot = Join-Path $config.remoteRunRoot ("vista_tf_doe_live_metrics_{0}" -f $runId)

try {
  New-Item -ItemType Directory -Force -Path $scratchRoot | Out-Null

  $remoteScript = @"
function Get-FileSummary([string]`$Path) {
  if (Test-Path -LiteralPath `$Path) {
    `$item = Get-Item -LiteralPath `$Path
    return [pscustomobject]@{
      path = `$item.FullName
      exists = `$true
      length = `$item.Length
      mtime = `$item.LastWriteTime.ToString('s')
      hash = if (-not `$item.PSIsContainer) { (Get-FileHash -LiteralPath `$item.FullName -Algorithm SHA256).Hash } else { `$null }
    }
  }
  return [pscustomobject]@{ path = `$Path; exists = `$false; length = `$null; mtime = `$null; hash = `$null }
}

`$projectRoot = '$($project.filesPath)'
`$remoteMacro = '$RemoteMacroPath'
`$remoteDoe = '$RemoteDoeCsv'
`$macroText = if (Test-Path -LiteralPath `$remoteMacro) { Get-Content -LiteralPath `$remoteMacro -Raw } else { '' }
`$macroBuildId = `$null
if (`$macroText -match '\`$macroBuildId\s*=\s*''(?<id>\d+)''') { `$macroBuildId = [int]`$matches['id'] }
`$macroLabelIds = @([regex]::Matches(`$macroText, 'Macro Build \d{8}p(?<id>\d+)') | ForEach-Object { [int]`$_.Groups['id'].Value } | Sort-Object -Unique)
`$dpData = @(Get-ChildItem -LiteralPath `$projectRoot -Directory -Filter 'dp*' -ErrorAction SilentlyContinue | Where-Object { `$_.Name -match '^dp\d+$' } | Sort-Object { [int](`$_.Name -replace '^dp','') } | ForEach-Object {
  `$vtf = Join-Path `$_.FullName 'VTF\VTF'
  `$loading = Join-Path `$vtf 'row_01_loading_VTF.csv'
  `$tip = Join-Path `$vtf 'row_01_tip_VTF.csv'
  `$global = Join-Path `$vtf 'global_VTF.csv'
  `$dp = Join-Path `$_.FullName 'designPoint.wbdp'
  [pscustomobject]@{
    dp = `$_.Name
    hasVtf = Test-Path -LiteralPath `$vtf
    hasGlobal = Test-Path -LiteralPath `$global
    hasLoading = Test-Path -LiteralPath `$loading
    hasTip = Test-Path -LiteralPath `$tip
    designPointMtime = if (Test-Path -LiteralPath `$dp) { (Get-Item -LiteralPath `$dp).LastWriteTime.ToString('s') } else { `$null }
    loadingMtime = if (Test-Path -LiteralPath `$loading) { (Get-Item -LiteralPath `$loading).LastWriteTime.ToString('s') } else { `$null }
    tipMtime = if (Test-Path -LiteralPath `$tip) { (Get-Item -LiteralPath `$tip).LastWriteTime.ToString('s') } else { `$null }
  }
})
`$processes = @(Get-Process -Name RunWB2,AnsysFWW -ErrorAction SilentlyContinue | Select-Object ProcessName,Id,StartTime,MainWindowTitle)
[pscustomobject]@{
  generatedAtRemote = (Get-Date).ToString('s')
  computer = `$env:COMPUTERNAME
  user = "`$env:USERDOMAIN\`$env:USERNAME"
  projectKey = '$ProjectKey'
  projectRoot = `$projectRoot
  doeCsv = Get-FileSummary `$remoteDoe
  macro = Get-FileSummary `$remoteMacro
  macroBuildId = `$macroBuildId
  macroLabelIds = `$macroLabelIds
  projectLock = Get-FileSummary (Join-Path `$projectRoot '.lock')
  dpDataAvailability = `$dpData
  workbenchProcesses = `$processes
} | ConvertTo-Json -Depth 10
"@

  $localRemoteScriptRoot = Join-Path ([IO.Path]::GetTempPath()) ("vista-tf-doe-remote-" + [guid]::NewGuid().ToString("N"))
  $localRemoteScriptPath = Join-Path $localRemoteScriptRoot "collect-vista-tf-doe-meta.ps1"
  New-Item -ItemType Directory -Force -Path $localRemoteScriptRoot | Out-Null
  try {
    $wrappedRemoteScript = @"
`$ProgressPreference = 'SilentlyContinue'
`$ErrorActionPreference = 'Stop'
$remoteScript
"@
    Set-Content -LiteralPath $localRemoteScriptPath -Value $wrappedRemoteScript -Encoding UTF8
    Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteScratchRoot' | Out-Null" | Out-Null
    Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $localRemoteScriptPath -RemoteDirectory $remoteScratchRoot
    $remoteCollector = Join-Path $remoteScratchRoot "collect-vista-tf-doe-meta.ps1"
    $remoteMetaOutput = Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "& '$remoteCollector' 2>&1 | ForEach-Object { [string]`$_ }"
  }
  finally {
    Remove-Item -LiteralPath $localRemoteScriptRoot -Recurse -Force -ErrorAction SilentlyContinue
  }
  $remoteMeta = ConvertFrom-RemoteJsonObject -Output $remoteMetaOutput
  if (-not [bool]$remoteMeta.doeCsv.exists) { throw "Remote DOE CSV not found: $RemoteDoeCsv" }
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath $RemoteDoeCsv -LocalPath $localDoeCsv

  $doe = Read-VistaTfDoeCsv -Path $localDoeCsv
  $keyLabels = @(
    "VTF 08 CON De Haller Ave GE 0p72",
    "VTF 09 CON Tip Suction Mach Max LE 1p10",
    "VTF 10 CON Choke Margin Min GE 0"
  )
  $contextLabels = @(
    "VTF 06 CON TE Rake Fwd 20to30deg",
    "VTF 11 CON Row Source Fresh EQ 1",
    "VTF 12 CON LE Shroud Rel Mach LE 1p10",
    "VTF 94 INFO Row Live Object Source",
    "VTF 95 INFO Row Source Age sec",
    "VTF 96 INFO DesignPoint Source DP",
    "VTF 97 INFO Geo Source DP",
    "VTF 98 INFO Row Source DP",
    "VTF 99 INFO Macro Build 20260526p2236"
  )
  $referenceLabels = @(
    "VTF 00 OBJ Etap tt pct MAX",
    "VTF 01 CON PRtt 2p00 to 4p00",
    "VTF 02 CON Tip Mach LE 1p25",
    "VTF 03 CON Flow Coeff 0p04 to 0p16",
    "VTF 04 CON Discharge Temp C LE 210",
    "VTF 05 CON Cordier Dev pct ABS LE 15",
    "VTF 20 INFO Corrected Mass Flow lbm min",
    "VTF 21 INFO Corrected Speed krpm",
    "VTF 22 INFO Shaft Power hp"
  )

  $keyMetricStats = @($keyLabels | ForEach-Object { [pscustomobject](Get-DoeLabelStats -Doe $doe -Label $_) })
  $contextMetricStats = @($contextLabels | ForEach-Object { [pscustomobject](Get-DoeLabelStats -Doe $doe -Label $_) })
  $referenceMetricStats = @($referenceLabels | ForEach-Object { [pscustomobject](Get-DoeLabelStats -Doe $doe -Label $_) })

  $hardFailures = New-Object System.Collections.Generic.List[string]
  $warnings = New-Object System.Collections.Generic.List[string]

  if ([int]$remoteMeta.macroBuildId -ne $ExpectedMacroBuildId) {
    $hardFailures.Add("Remote macro build id is $($remoteMeta.macroBuildId), expected $ExpectedMacroBuildId.") | Out-Null
  }
  foreach ($labelId in @($remoteMeta.macroLabelIds)) {
    if ([int]$labelId -ne $ExpectedMacroBuildId) {
      $hardFailures.Add("Remote macro label id $labelId does not match expected $ExpectedMacroBuildId.") | Out-Null
    }
  }

  if ($remoteMeta.doeCsv.mtime -and $remoteMeta.macro.mtime) {
    $doeTime = [datetime]::Parse([string]$remoteMeta.doeCsv.mtime, [Globalization.CultureInfo]::InvariantCulture)
    $macroTime = [datetime]::Parse([string]$remoteMeta.macro.mtime, [Globalization.CultureInfo]::InvariantCulture)
    if ($doeTime -lt $macroTime) {
      $hardFailures.Add("DOE CSV is older than deployed macro; rerun Workbench/Vista TF after loading the fixed macro.") | Out-Null
    }
  }

  if ($doe.Rows.Count -lt $MinRowsForVariation) {
    $hardFailures.Add("DOE CSV has only $($doe.Rows.Count) row(s); need at least $MinRowsForVariation to prove metric movement.") | Out-Null
  }

  foreach ($metric in $keyMetricStats) {
    if (-not $metric.parameter) {
      $hardFailures.Add("Missing DOE column for $($metric.label).") | Out-Null
    }
    elseif (-not $metric.stats -or [int]$metric.stats.uniqueCount -le 1) {
      $hardFailures.Add("Frozen DOE metric: $($metric.label) ($($metric.parameter)) uniqueCount=$($metric.stats.uniqueCount).") | Out-Null
    }
  }

  $movingReferenceCount = @($referenceMetricStats | Where-Object { $_.stats -and [int]$_.stats.uniqueCount -gt 1 }).Count
  if ($movingReferenceCount -eq 0) {
    $warnings.Add("No reference output columns varied; this may not be a valid DOE export.") | Out-Null
  }

  $rowExportDpCount = @($remoteMeta.dpDataAvailability | Where-Object { [bool]$_.hasLoading -and [bool]$_.hasTip }).Count
  if ($rowExportDpCount -lt 2) {
    $warnings.Add("Only $rowExportDpCount DP folder(s) contain both VTF row loading and tip CSV exports. DOE columns can still prove movement, but row-file fallback coverage is limited.") | Out-Null
  }
  if ([bool]$remoteMeta.projectLock.exists) {
    $warnings.Add("Project lock file exists; this tool did not start Workbench or modify the project.") | Out-Null
  }
  if (@($remoteMeta.workbenchProcesses).Count -gt 0) {
    $warnings.Add("Active Workbench processes detected; this tool stayed read-only.") | Out-Null
  }

  $result = [ordered]@{
    generatedAtLocal = (Get-Date).ToString("s")
    status = if ($hardFailures.Count -eq 0) { "pass" } else { "fail" }
    hardFailureCount = $hardFailures.Count
    warningCount = $warnings.Count
    hardFailures = @($hardFailures.ToArray())
    warnings = @($warnings.ToArray())
    projectKey = $ProjectKey
    remote = $remoteMeta
    localScratch = if ($KeepScratch) { $scratchRoot } else { $null }
    doeRowCount = $doe.Rows.Count
    keyMetricStats = $keyMetricStats
    contextMetricStats = $contextMetricStats
    referenceMetricStats = $referenceMetricStats
  }

  $outputJson = "$OutputPrefix.json"
  $outputMarkdown = "$OutputPrefix.md"
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $outputJson) | Out-Null
  $result | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $outputJson -Encoding ASCII

  $md = New-Object System.Collections.Generic.List[string]
  $md.Add("# Vista TF DOE Live Metric Recheck") | Out-Null
  $md.Add("") | Out-Null
  $md.Add(('- Generated: `{0}`' -f $result.generatedAtLocal)) | Out-Null
  $md.Add(('- Status: `{0}`' -f $result.status)) | Out-Null
  $md.Add(('- DOE rows: `{0}`' -f $result.doeRowCount)) | Out-Null
  $md.Add(('- Remote macro build: `{0}`' -f $remoteMeta.macroBuildId)) | Out-Null
  $md.Add(('- DOE CSV mtime: `{0}`' -f $remoteMeta.doeCsv.mtime)) | Out-Null
  $md.Add(('- Macro mtime: `{0}`' -f $remoteMeta.macro.mtime)) | Out-Null
  $md.Add("") | Out-Null
  if ($hardFailures.Count -gt 0) {
    $md.Add("## Hard Failures") | Out-Null
    $md.Add("") | Out-Null
    foreach ($failure in $hardFailures) { $md.Add("- $failure") | Out-Null }
    $md.Add("") | Out-Null
  }
  if ($warnings.Count -gt 0) {
    $md.Add("## Warnings") | Out-Null
    $md.Add("") | Out-Null
    foreach ($warning in $warnings) { $md.Add("- $warning") | Out-Null }
    $md.Add("") | Out-Null
  }
  $md.Add("## Key Row-Derived Metrics") | Out-Null
  $md.Add("") | Out-Null
  foreach ($metric in $keyMetricStats) {
    $stats = $metric.stats
    $md.Add(('- `{0}` (`{1}`): unique `{2}`, range `{3}`, min `{4}`, max `{5}`' -f $metric.label, $metric.parameter, $stats.uniqueCount, $stats.range, $stats.min, $stats.max)) | Out-Null
  }
  $md.Add("") | Out-Null
  $md.Add("## Context Metrics") | Out-Null
  $md.Add("") | Out-Null
  foreach ($metric in $contextMetricStats) {
    if ($metric.parameter) {
      $stats = $metric.stats
      $md.Add(('- `{0}` (`{1}`): unique `{2}`, range `{3}`' -f $metric.label, $metric.parameter, $stats.uniqueCount, $stats.range)) | Out-Null
    }
    else {
      $md.Add(('- `{0}`: missing from DOE CSV' -f $metric.label)) | Out-Null
    }
  }
  $md.Add("") | Out-Null
  $md.Add("## Moving Reference Outputs") | Out-Null
  $md.Add("") | Out-Null
  foreach ($metric in $referenceMetricStats) {
    if ($metric.stats -and [int]$metric.stats.uniqueCount -gt 1) {
      $stats = $metric.stats
      $md.Add(('- `{0}` (`{1}`): unique `{2}`, range `{3}`' -f $metric.label, $metric.parameter, $stats.uniqueCount, $stats.range)) | Out-Null
    }
  }
  $md.Add("") | Out-Null
  $md.Add("## DP Row Export Coverage") | Out-Null
  $md.Add("") | Out-Null
  foreach ($dp in @($remoteMeta.dpDataAvailability)) {
    $md.Add(('- `{0}`: VTF `{1}`, loading `{2}`, tip `{3}`' -f $dp.dp, $dp.hasVtf, $dp.hasLoading, $dp.hasTip)) | Out-Null
  }
  $md.Add("") | Out-Null
  $md.Add("## Interpretation") | Out-Null
  $md.Add("") | Out-Null
  if ($hardFailures.Count -eq 0) {
    $md.Add("The compact Vista TF row-derived DOE columns are moving in the current remote DOE export. This is the expected post-regeneration state.") | Out-Null
  }
  else {
    $md.Add("The current remote DOE export is not yet acceptable for row-derived optimization constraints. Regenerate the DOE/results in Workbench/Vista TF with the deployed macro loaded, then rerun this tool.") | Out-Null
  }
  $md | Set-Content -LiteralPath $outputMarkdown -Encoding ASCII

  if ($PassThru) { return [pscustomobject]$result }

  [pscustomobject]$result | Format-List generatedAtLocal,status,hardFailureCount,warningCount,doeRowCount
  Write-Host "Wrote $outputJson"
  Write-Host "Wrote $outputMarkdown"

  if ($FailOnError -and $hardFailures.Count -gt 0) { exit 1 }
}
finally {
  if (-not $KeepScratch) {
    Remove-Item -LiteralPath $scratchRoot -Recurse -Force -ErrorAction SilentlyContinue
    if ($remoteScratchRoot) {
      Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "Remove-Item -LiteralPath '$remoteScratchRoot' -Recurse -Force -ErrorAction SilentlyContinue" | Out-Null
    }
  }
}
