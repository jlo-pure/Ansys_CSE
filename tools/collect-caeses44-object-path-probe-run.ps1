param(
  [Parameter(Mandatory = $true)]
  [string]$RemoteRunId,
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string[]]$CandidateObjectPath = @(
    "|02_solid|gearcase_final",
    "|02_solid|gearcase_solid",
    "|02_solid|gearcase",
    "|02_solid|nosecone",
    "|02_solid|nose_cone",
    "|02_solid|hub|gearcase",
    "|02_solid|hub|nosecone",
    "|02_solid|hub",
    "|02_solid|final"
  ),
  [ValidateSet("step", "sat")]
  [string]$ExportFormat = "step",
  [string]$OutputGeometryPrefix = "smooth_nosecone_probe",
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function ConvertTo-SafeFileStem {
  param([Parameter(Mandatory = $true)][string]$Value)
  $stem = ($Value -replace '^[|]+', '' -replace '[^A-Za-z0-9]+', '_').Trim('_')
  if ([string]::IsNullOrWhiteSpace($stem)) { $stem = "object" }
  if ($stem.Length -gt 80) { $stem = $stem.Substring(0, 80) }
  return $stem
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "caeses_object_path_probe") $RemoteRunId
$remoteInputDir = Join-Path (Join-Path (Join-Path (Join-Path $remoteRunDir "propeller") "manual_results") "baseline") "input"
$localRunDir = Join-Path $OutputRoot $RemoteRunId
$localExportDir = Join-Path $localRunDir "exports"
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
New-Item -ItemType Directory -Force -Path $localExportDir | Out-Null

$remoteInventoryScript = @"
`$run = '$remoteRunDir'
`$inputDir = '$remoteInputDir'
[ordered]@{
  runDir = `$run
  runExists = Test-Path -LiteralPath `$run
  inputDir = `$inputDir
  inputExists = Test-Path -LiteralPath `$inputDir
  files = if (Test-Path -LiteralPath `$run) {
    @(Get-ChildItem -File -Recurse -LiteralPath `$run | Select-Object FullName,Name,Length,LastWriteTimeUtc)
  } else { @() }
} | ConvertTo-Json -Depth 8
"@

$remoteInventoryText = Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remoteInventoryScript
$remoteInventory = ($remoteInventoryText -join [Environment]::NewLine) | ConvertFrom-Json
if (-not [bool]$remoteInventory.runExists) {
  throw "Remote CAESES object-path probe run not found: $remoteRunDir"
}

foreach ($name in @(
  "object_path_probe_summary.json",
  "object_path_inventory.fsc",
  "object_path_probe.fsc",
  "caeses_inventory_stdout.txt",
  "caeses_inventory_stderr.txt",
  "caeses_stdout.txt",
  "caeses_stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$candidateSpecs = [System.Collections.Generic.List[object]]::new()
$seenFileStems = @{}
$index = 0
foreach ($path in @($CandidateObjectPath)) {
  $index += 1
  $stem = ConvertTo-SafeFileStem -Value ([string]$path)
  if ($seenFileStems.ContainsKey($stem)) {
    $stem = "${stem}_${index}"
  }
  $seenFileStems[$stem] = $true
  $candidateSpecs.Add([ordered]@{
    index = $index
    objectPath = [string]$path
    fileName = "${OutputGeometryPrefix}_${index}_${stem}.${ExportFormat}"
  }) | Out-Null
}

$candidateRows = [System.Collections.Generic.List[object]]::new()
foreach ($candidate in @($candidateSpecs)) {
  $localGeometryPath = Join-Path $localExportDir ([string]$candidate.fileName)
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteInputDir ([string]$candidate.fileName)) -LocalPath $localGeometryPath -Optional
  $exists = Test-Path -LiteralPath $localGeometryPath
  $isDiagnostic = [string]$candidate.objectPath -in @("|02_solid|hub", "|02_solid|final")
  $candidateRows.Add([pscustomobject]@{
    index = [int]$candidate.index
    objectPath = [string]$candidate.objectPath
    fileName = [string]$candidate.fileName
    selectedForExport = $exists
    localGeometryPath = $localGeometryPath
    localGeometryExists = $exists
    localGeometryBytes = if ($exists) { (Get-Item -LiteralPath $localGeometryPath).Length } else { 0 }
    diagnosticOnly = $isDiagnostic
  }) | Out-Null
}

$candidateCsv = Join-Path $localRunDir "object_path_probe_candidates.csv"
$candidateRows | Export-Csv -LiteralPath $candidateCsv -NoTypeInformation

$matchingRows = @($candidateRows | Where-Object { [bool]$_.localGeometryExists -and [int64]$_.localGeometryBytes -gt 0 })
$productionRows = @($matchingRows | Where-Object { -not [bool]$_.diagnosticOnly })
$diagnosticRows = @($matchingRows | Where-Object { [bool]$_.diagnosticOnly })
$preferredProduction = if ($productionRows.Count -gt 0) { $productionRows[0] } else { $null }
$inventoryStdoutPath = Join-Path $localRunDir "caeses_inventory_stdout.txt"
$exportStdoutPath = Join-Path $localRunDir "caeses_stdout.txt"
$stdoutText = ""
if (Test-Path -LiteralPath $inventoryStdoutPath) { $stdoutText += [string](Get-Content -Raw -LiteralPath $inventoryStdoutPath) }
if (Test-Path -LiteralPath $exportStdoutPath) { $stdoutText += [Environment]::NewLine + [string](Get-Content -Raw -LiteralPath $exportStdoutPath) }

$summary = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  recoveredFromRemoteOutput = $true
  remoteRunDir = $remoteRunDir
  localRunDir = $localRunDir
  success = $matchingRows.Count -gt 0
  probeCompleted = $stdoutText -match "(?m)^ready\s*$"
  dedicatedGearcaseFound = $productionRows.Count -gt 0
  domainGateStatus = if ($productionRows.Count -gt 0) { "READY_FOR_GEARCASE_DOMAIN_GATE" } else { "BLOCKED_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT" }
  matchingCount = $matchingRows.Count
  productionMatchingCount = $productionRows.Count
  diagnosticMatchingCount = $diagnosticRows.Count
  preferredObjectPath = if ($preferredProduction) { [string]$preferredProduction.objectPath } else { "" }
  preferredGeometryPath = if ($preferredProduction) { [string]$preferredProduction.localGeometryPath } else { "" }
  diagnosticExportedObjectPaths = @($diagnosticRows | ForEach-Object { [string]$_.objectPath })
  candidateResults = @($candidateRows)
  stdoutTail = if ($stdoutText) { (($stdoutText -split '\r?\n') | Select-Object -Last 120) -join "`n" } else { "" }
  industryDecision = "Recovered evidence only. Use a dedicated stationary gearcase/nose-cone STEP for the outboard branch; do not treat |02_solid|hub or |02_solid|final as the stationary gearcase object."
}

$summaryPath = Join-Path $localRunDir "object_path_probe_summary.json"
$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $summaryPath -Encoding ASCII

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    SummaryPath = $summaryPath
    CandidateCsv = $candidateCsv
    ExportDir = $localExportDir
    Summary = ($summary | ConvertTo-Json -Depth 12 | ConvertFrom-Json)
  }
}

[pscustomobject]$summary | Format-List
