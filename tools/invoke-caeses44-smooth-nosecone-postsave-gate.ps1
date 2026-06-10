param(
  [string]$PropFdbRemotePath = "C:\caeses\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [string[]]$CandidateObjectPath = @(
    "|02_solid|gearcase:gearcase_final",
    "|02_solid|gearcase:gearcase_solid",
    "|02_solid|gearcase_final",
    "|02_solid|gearcase|gearcase_final",
    "|02_solid|gearcase_solid",
    "|02_solid|gearcase|gearcase_solid",
    "|02_solid|gearcase",
    "|02_solid|gearcase|nose_surface",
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
  [int]$TimeoutSec = 240,
  [int]$MinFileAgeSec = 10,
  [switch]$AllowOpenCaeses,
  [switch]$AllowPidFile,
  [switch]$PreflightOnly,
  [switch]$RunDomainGate,
  [string]$FreeCadCmd = "",
  [string]$PropStep = "",
  [string]$GearcaseStep = "",
  [switch]$FailOnBlocked,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function ConvertTo-PlainObject {
  param([Parameter(Mandatory = $true)]$Value)
  return ($Value | ConvertTo-Json -Depth 30 | ConvertFrom-Json)
}

function Test-TruthyCsvValue {
  param($Value)
  if ($Value -is [bool]) { return [bool]$Value }
  return ([string]$Value).Trim().ToLowerInvariant() -eq "true"
}

function Resolve-FreeCadCmd {
  param([string]$Requested)
  if (-not [string]::IsNullOrWhiteSpace($Requested)) {
    if (Test-Path -LiteralPath $Requested) { return $Requested }
    throw "FreeCADCmd was not found: $Requested"
  }
  $freeCadCommand = Get-Command freecadcmd -ErrorAction SilentlyContinue
  if ($freeCadCommand) { return $freeCadCommand.Source }
  $knownPath = "C:\Users\ohara\AppData\Local\Programs\FreeCAD 1.1\bin\freecadcmd.exe"
  if (Test-Path -LiteralPath $knownPath) { return $knownPath }
  return ""
}

function Write-PostSaveSummary {
  param(
    [Parameter(Mandatory = $true)]$Summary,
    [Parameter(Mandatory = $true)][string]$SummaryPath,
    [Parameter(Mandatory = $true)][string]$CsvPath
  )
  $Summary | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $SummaryPath -Encoding ASCII
  $rows = [System.Collections.Generic.List[object]]::new()
  foreach ($reason in @($Summary.blockedReasons)) {
    $rows.Add([pscustomobject]@{ type = "blocked_reason"; name = [string]$reason; status = "blocked"; value = "" }) | Out-Null
  }
  if ($Summary.preflight) {
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "fdb"; status = if ($Summary.preflight.fdbExists) { "present" } else { "missing" }; value = [string]$Summary.preflight.fdbPath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "pid"; status = if ($Summary.preflight.pidExists) { "present" } else { "absent" }; value = [string]$Summary.preflight.pidPath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "caeses_process_count"; status = if ([int]$Summary.preflight.caesesProcessCount -gt 0) { "open" } else { "clear" }; value = [string]$Summary.preflight.caesesProcessCount }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "preflight"; name = "fdb_age_sec"; status = if ([double]$Summary.preflight.fdbAgeSec -ge [double]$MinFileAgeSec) { "old_enough" } else { "too_recent" }; value = [string]$Summary.preflight.fdbAgeSec }) | Out-Null
  }
  if ($Summary.probe) {
    $rows.Add([pscustomobject]@{ type = "probe"; name = "object_path_probe"; status = [string]$Summary.probe.status; value = [string]$Summary.probe.summaryPath }) | Out-Null
    $rows.Add([pscustomobject]@{ type = "probe"; name = "dedicated_gearcase_found"; status = if ($Summary.probe.dedicatedGearcaseFound) { "pass" } else { "blocked" }; value = [string]$Summary.probe.productionObjectPath }) | Out-Null
  }
  if ($Summary.shapeGate) {
    $rows.Add([pscustomobject]@{ type = "shape_gate"; name = "build-caeses44-gearcase-shape-acceptance-gate.py"; status = [string]$Summary.shapeGate.status; value = [string]$Summary.shapeGate.summaryPath }) | Out-Null
  }
  if ($Summary.domainGate) {
    $rows.Add([pscustomobject]@{ type = "domain_gate"; name = "invoke-caeses44-gearcase-domain-gate.ps1"; status = [string]$Summary.domainGate.status; value = [string]$Summary.domainGate.summaryPath }) | Out-Null
  }
  $rows | Export-Csv -LiteralPath $CsvPath -NoTypeInformation
}

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }
if ($MinFileAgeSec -lt 0) { throw "MinFileAgeSec cannot be negative." }
if ($CandidateObjectPath.Count -eq 0) { throw "At least one CandidateObjectPath is required." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_smooth_nosecone_postsave_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
$summaryPath = Join-Path $localRunDir "smooth_nosecone_postsave_summary.json"
$csvPath = Join-Path $localRunDir "smooth_nosecone_postsave_summary.csv"

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  propFdbRemotePath = $PropFdbRemotePath
  minFileAgeSec = $MinFileAgeSec
})

$remotePreflightScript = @"
`$ErrorActionPreference = 'Stop'
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
`$fdbPath = [string]`$p.propFdbRemotePath
`$pidPath = [IO.Path]::ChangeExtension(`$fdbPath, '.pid')
`$nowUtc = [DateTime]::UtcNow
`$fdbItem = if (Test-Path -LiteralPath `$fdbPath) { Get-Item -LiteralPath `$fdbPath } else { `$null }
`$pidItem = if (Test-Path -LiteralPath `$pidPath) { Get-Item -LiteralPath `$pidPath } else { `$null }
`$processes = @(Get-Process -Name "CAESES*" -ErrorAction SilentlyContinue | ForEach-Object {
  `$startTimeText = ""
  try { `$startTimeText = `$_.StartTime.ToString('s') } catch { `$startTimeText = "" }
  [ordered]@{
    ProcessName = [string]`$_.ProcessName
    Id = [int]`$_.Id
    StartTime = `$startTimeText
    MainWindowTitle = [string]`$_.MainWindowTitle
  }
})
[ordered]@{
  host = `$env:COMPUTERNAME
  fdbPath = `$fdbPath
  fdbExists = `$null -ne `$fdbItem
  fdbLength = if (`$fdbItem) { [int64]`$fdbItem.Length } else { 0 }
  fdbLastWriteTimeUtc = if (`$fdbItem) { `$fdbItem.LastWriteTimeUtc.ToString('o') } else { "" }
  fdbAgeSec = if (`$fdbItem) { [math]::Round((`$nowUtc - `$fdbItem.LastWriteTimeUtc).TotalSeconds, 3) } else { -1 }
  pidPath = `$pidPath
  pidExists = `$null -ne `$pidItem
  pidLength = if (`$pidItem) { [int64]`$pidItem.Length } else { 0 }
  pidLastWriteTimeUtc = if (`$pidItem) { `$pidItem.LastWriteTimeUtc.ToString('o') } else { "" }
  caesesProcessCount = @(`$processes).Count
  caesesProcesses = `$processes
} | ConvertTo-Json -Depth 8
"@

$preflightText = Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script $remotePreflightScript
$preflight = ($preflightText -join [Environment]::NewLine) | ConvertFrom-Json

$blockedReasons = [System.Collections.Generic.List[string]]::new()
if (-not [bool]$preflight.fdbExists) { $blockedReasons.Add("fdb_missing") | Out-Null }
if ([int]$preflight.caesesProcessCount -gt 0 -and -not $AllowOpenCaeses) { $blockedReasons.Add("caeses_process_open") | Out-Null }
if ([bool]$preflight.pidExists -and -not $AllowPidFile) { $blockedReasons.Add("pid_file_present") | Out-Null }
if ([bool]$preflight.fdbExists -and [double]$preflight.fdbAgeSec -lt [double]$MinFileAgeSec) { $blockedReasons.Add("fdb_recently_modified") | Out-Null }

$status = "PREFLIGHT_READY"
if ($blockedReasons.Count -gt 0) {
  if ($blockedReasons -contains "fdb_missing") {
    $status = "BLOCKED_FDB_MISSING"
  } elseif ($blockedReasons -contains "caeses_process_open") {
    $status = "BLOCKED_CAESES_PROCESS_OPEN"
  } elseif ($blockedReasons -contains "pid_file_present") {
    $status = "BLOCKED_PID_FILE_PRESENT"
  } elseif ($blockedReasons -contains "fdb_recently_modified") {
    $status = "BLOCKED_FDB_RECENTLY_MODIFIED"
  } else {
    $status = "BLOCKED_PREFLIGHT"
  }
}

$summary = [ordered]@{
  generatedAtLocal = (Get-Date).ToString("s")
  status = $status
  runId = $RunId
  localRunDir = $localRunDir
  propFdbRemotePath = $PropFdbRemotePath
  minFileAgeSec = $MinFileAgeSec
  allowOpenCaeses = [bool]$AllowOpenCaeses
  allowPidFile = [bool]$AllowPidFile
  preflightOnly = [bool]$PreflightOnly
  runDomainGate = [bool]$RunDomainGate
  blockedReasons = @($blockedReasons)
  preflight = ConvertTo-PlainObject $preflight
  probe = $null
  shapeGate = $null
  domainGate = $null
  industryDecision = "Use CAESES as geometry master, but only probe/export the smooth outboard nose-cone after CAESES is closed and the .fdb is stable. Keep the nose-cone/gearcase as a stationary, separately reportable object; do not merge it into shaft torque."
}

if ($blockedReasons.Count -gt 0) {
  Write-PostSaveSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath
  if ($PassThru) {
    return [pscustomobject]@{ LocalRunDir = $localRunDir; SummaryPath = $summaryPath; CsvPath = $csvPath; Summary = ($summary | ConvertTo-Json -Depth 30 | ConvertFrom-Json) }
  }
  [pscustomobject]$summary | Format-List
  if ($FailOnBlocked) { exit 2 }
  return
}

if ($PreflightOnly) {
  $summary.status = "PREFLIGHT_READY_NO_PROBE"
  Write-PostSaveSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath
  if ($PassThru) {
    return [pscustomobject]@{ LocalRunDir = $localRunDir; SummaryPath = $summaryPath; CsvPath = $csvPath; Summary = ($summary | ConvertTo-Json -Depth 30 | ConvertFrom-Json) }
  }
  [pscustomobject]$summary | Format-List
  return
}

$probeRunId = "${RunId}_object_path_probe"
$probeScript = Join-Path $PSScriptRoot "invoke-caeses44-object-path-probe.ps1"
$probeResult = & $probeScript `
  -PropFdbRemotePath $PropFdbRemotePath `
  -ConfigPath $ConfigPath `
  -OutputRoot $OutputRoot `
  -RunId $probeRunId `
  -CaesesCrtExe $CaesesCrtExe `
  -CandidateObjectPath $CandidateObjectPath `
  -ExportFormat $ExportFormat `
  -OutputGeometryPrefix $OutputGeometryPrefix `
  -TimeoutSec $TimeoutSec `
  -PassThru

$candidateRows = if ($probeResult.CandidateCsv -and (Test-Path -LiteralPath $probeResult.CandidateCsv)) { @(Import-Csv -LiteralPath $probeResult.CandidateCsv) } else { @() }
$productionRows = @($candidateRows | Where-Object {
  (Test-TruthyCsvValue $_.localGeometryExists) -and
  [int64]$_.localGeometryBytes -gt 0 -and
  [string]$_.objectPath -notin @("|02_solid|hub", "|02_solid|final")
})
$finalRows = @($candidateRows | Where-Object {
  (Test-TruthyCsvValue $_.localGeometryExists) -and [string]$_.objectPath -eq "|02_solid|final"
})
$preferredProduction = if ($productionRows.Count -gt 0) { $productionRows[0] } else { $null }
$dedicatedGearcaseFound = $null -ne $preferredProduction
$probeStatus = if ($dedicatedGearcaseFound) { "DEDICATED_GEARCASE_FOUND" } else { "BLOCKED_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT" }

$summary.status = if ($dedicatedGearcaseFound) { "PREFLIGHT_READY_PROBE_RAN_DEDICATED_GEARCASE_FOUND" } else { "PREFLIGHT_READY_PROBE_RAN_NO_DEDICATED_GEARCASE" }
$summary.probe = [ordered]@{
  status = $probeStatus
  runId = $probeRunId
  localRunDir = [string]$probeResult.LocalRunDir
  summaryPath = Join-Path ([string]$probeResult.LocalRunDir) "object_path_probe_summary.json"
  candidateCsv = [string]$probeResult.CandidateCsv
  exportDir = [string]$probeResult.ExportDir
  dedicatedGearcaseFound = $dedicatedGearcaseFound
  productionObjectPath = if ($preferredProduction) { [string]$preferredProduction.objectPath } else { "" }
  productionStep = if ($preferredProduction) { [string]$preferredProduction.localGeometryPath } else { "" }
  diagnosticPropStep = if ($finalRows.Count -gt 0) { [string]$finalRows[0].localGeometryPath } else { "" }
}

$resolvedPropStep = if (-not [string]::IsNullOrWhiteSpace($PropStep)) { $PropStep } elseif ($finalRows.Count -gt 0) { [string]$finalRows[0].localGeometryPath } else { "" }
$resolvedGearcaseStep = if (-not [string]::IsNullOrWhiteSpace($GearcaseStep)) { $GearcaseStep } elseif ($preferredProduction) { [string]$preferredProduction.localGeometryPath } else { "" }
$shapeGateReady = $false

if (-not $dedicatedGearcaseFound) {
  $summary.shapeGate = [ordered]@{
    status = "SHAPE_GATE_BLOCKED_NO_DEDICATED_GEARCASE_EXPORT"
    runId = ""
    localRunDir = ""
    summaryPath = ""
    gearcaseStep = ""
    readyForDomainGate = $false
  }
} elseif ([string]::IsNullOrWhiteSpace($resolvedGearcaseStep) -or -not (Test-Path -LiteralPath $resolvedGearcaseStep)) {
  $summary.shapeGate = [ordered]@{
    status = "SHAPE_GATE_BLOCKED_MISSING_GEARCASE_STEP"
    runId = ""
    localRunDir = ""
    summaryPath = ""
    gearcaseStep = $resolvedGearcaseStep
    readyForDomainGate = $false
  }
} else {
  $shapeScript = Join-Path $PSScriptRoot "build-caeses44-gearcase-shape-acceptance-gate.py"
  $resolvedFreeCadCmd = Resolve-FreeCadCmd -Requested $FreeCadCmd
  if ([string]::IsNullOrWhiteSpace($resolvedFreeCadCmd)) {
    $summary.shapeGate = [ordered]@{
      status = "SHAPE_GATE_BLOCKED_FREECADCMD_MISSING"
      runId = ""
      localRunDir = ""
      summaryPath = ""
      gearcaseStep = $resolvedGearcaseStep
      readyForDomainGate = $false
    }
  } elseif (-not (Test-Path -LiteralPath $shapeScript)) {
    $summary.shapeGate = [ordered]@{
      status = "SHAPE_GATE_BLOCKED_SCRIPT_MISSING"
      runId = ""
      localRunDir = ""
      summaryPath = ""
      gearcaseStep = $resolvedGearcaseStep
      readyForDomainGate = $false
    }
  } else {
    $shapeRunId = "${RunId}_shape_gate"
    $shapeRunDir = Join-Path $localRunDir $shapeRunId
    New-Item -ItemType Directory -Force -Path $shapeRunDir | Out-Null
    $shapeOutStem = Join-Path $shapeRunDir "gearcase_shape_acceptance_gate"
    $shapeSummaryPath = "$shapeOutStem.json"
    $probeSummaryPath = Join-Path ([string]$probeResult.LocalRunDir) "object_path_probe_summary.json"
    $oldShapeEnv = @{
      ObjectProbeSummary = $env:CAESES_GEARCASE_OBJECT_PROBE_SUMMARY
      GearcaseStep = $env:CAESES_GEARCASE_STEP
      ShapeOutStem = $env:CAESES_GEARCASE_SHAPE_OUT_STEM
      SourceAxis = $env:CAESES_GEARCASE_SOURCE_AXIS
    }
    try {
      $env:CAESES_GEARCASE_OBJECT_PROBE_SUMMARY = $probeSummaryPath
      $env:CAESES_GEARCASE_STEP = $resolvedGearcaseStep
      $env:CAESES_GEARCASE_SHAPE_OUT_STEM = $shapeOutStem
      $env:CAESES_GEARCASE_SOURCE_AXIS = "negativez"
      $shapeRunner = Join-Path $shapeRunDir "run_shape_gate.py"
      $shapeRunnerLines = @(
        "import runpy"
        "import sys"
        "sys.argv = [r'$shapeScript']"
        "runpy.run_path(r'$shapeScript', run_name='__main__')"
      )
      Set-Content -LiteralPath $shapeRunner -Value $shapeRunnerLines -Encoding ASCII
      $previousErrorActionPreference = $ErrorActionPreference
      $ErrorActionPreference = "Continue"
      try {
        $shapeOutput = & $resolvedFreeCadCmd $shapeRunner 2>&1
        $shapeExit = $LASTEXITCODE
      }
      finally {
        $ErrorActionPreference = $previousErrorActionPreference
      }
    }
    finally {
      if ($null -eq $oldShapeEnv.ObjectProbeSummary) { Remove-Item Env:\CAESES_GEARCASE_OBJECT_PROBE_SUMMARY -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_OBJECT_PROBE_SUMMARY = $oldShapeEnv.ObjectProbeSummary }
      if ($null -eq $oldShapeEnv.GearcaseStep) { Remove-Item Env:\CAESES_GEARCASE_STEP -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_STEP = $oldShapeEnv.GearcaseStep }
      if ($null -eq $oldShapeEnv.ShapeOutStem) { Remove-Item Env:\CAESES_GEARCASE_SHAPE_OUT_STEM -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_SHAPE_OUT_STEM = $oldShapeEnv.ShapeOutStem }
      if ($null -eq $oldShapeEnv.SourceAxis) { Remove-Item Env:\CAESES_GEARCASE_SOURCE_AXIS -ErrorAction SilentlyContinue } else { $env:CAESES_GEARCASE_SOURCE_AXIS = $oldShapeEnv.SourceAxis }
    }
    $shapeSummary = if (Test-Path -LiteralPath $shapeSummaryPath) { Get-Content -Raw -LiteralPath $shapeSummaryPath | ConvertFrom-Json } else { $null }
    $shapeStatus = if ($shapeSummary) { [string]$shapeSummary.status } elseif ($shapeExit -ne 0) { "SHAPE_GATE_FAILED_TO_RUN" } else { "SHAPE_GATE_MISSING_SUMMARY" }
    $shapeGateReady = $shapeStatus -eq "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE"
    $summary.shapeGate = [ordered]@{
      status = $shapeStatus
      runId = $shapeRunId
      localRunDir = $shapeRunDir
      summaryPath = $shapeSummaryPath
      gearcaseStep = $resolvedGearcaseStep
      readyForDomainGate = $shapeGateReady
      freeCadCmd = $resolvedFreeCadCmd
      exitCode = $shapeExit
      outputTail = (@($shapeOutput) | Select-Object -Last 20) -join "`n"
    }
  }
}

if ($RunDomainGate) {
  if (-not $shapeGateReady) {
    $summary.domainGate = [ordered]@{
      status = "BLOCKED_SHAPE_GATE_NOT_READY"
      runId = ""
      localRunDir = ""
      summaryPath = ""
      propStep = $resolvedPropStep
      gearcaseStep = $resolvedGearcaseStep
      shapeGateStatus = if ($summary.shapeGate) { [string]$summary.shapeGate.status } else { "" }
    }
  } elseif ($resolvedPropStep -and $resolvedGearcaseStep -and (Test-Path -LiteralPath $resolvedPropStep) -and (Test-Path -LiteralPath $resolvedGearcaseStep)) {
    $domainScript = Join-Path $PSScriptRoot "invoke-caeses44-gearcase-domain-gate.ps1"
    $domainRunId = "${RunId}_domain_gate"
    $domainResult = & $domainScript -PropStep $resolvedPropStep -GearcaseStep $resolvedGearcaseStep -FreeCadCmd $FreeCadCmd -RunId $domainRunId -PassThru
    $summary.domainGate = [ordered]@{
      status = [string]$domainResult.Summary.status
      runId = $domainRunId
      localRunDir = [string]$domainResult.LocalRunDir
      summaryPath = [string]$domainResult.SummaryPath
      propStep = $resolvedPropStep
      gearcaseStep = $resolvedGearcaseStep
      checks = $domainResult.Summary.checks
      readyForWorkbenchActContinuation = [bool]$domainResult.Summary.checks.readyForWorkbenchActContinuation
      readyForFluentMeshGate = [bool]$domainResult.Summary.checks.readyForFluentMeshGate
    }
  } else {
    $summary.domainGate = [ordered]@{
      status = "BLOCKED_MISSING_PROP_OR_GEARCASE_STEP"
      runId = ""
      localRunDir = ""
      summaryPath = ""
      propStep = $resolvedPropStep
      gearcaseStep = $resolvedGearcaseStep
    }
  }
}

Write-PostSaveSummary -Summary $summary -SummaryPath $summaryPath -CsvPath $csvPath

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    SummaryPath = $summaryPath
    CsvPath = $csvPath
    Summary = ($summary | ConvertTo-Json -Depth 30 | ConvertFrom-Json)
  }
}

[pscustomobject]$summary | Format-List
if ($FailOnBlocked -and -not $dedicatedGearcaseFound) {
  exit 3
}
