param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$PackageRunId = "caeses44_finite_tip_ansys_repair_handoff_20260528_001",
  [string]$LocalPackageRoot = "",
  [string]$RemotePackageRoot = "",
  [string]$RepairedStepRelativePath = "geometry\caeses44_15x23p_finite_tip_repaired_prop.step",
  [string]$JsonOut = "C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_FINITE_TIP_REPAIRED_TOPOLOGY_GATE_20260528.json",
  [string]$CsvOut = "C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_FINITE_TIP_REPAIRED_TOPOLOGY_GATE_20260528.csv",
  [string]$MdOut = "C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_FINITE_TIP_REPAIRED_TOPOLOGY_GATE_20260528.md",
  [string]$FreeCadCmd = "",
  [string]$ProbePoint = "188.525513,26.455306,28.158678",
  [int]$ClosestCount = 8,
  [switch]$FailOnReject,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function Write-GateReport {
  param(
    [Parameter(Mandatory=$true)]$Summary,
    [Parameter(Mandatory=$true)][string]$Path
  )

  $lines = @(
    "# CAESES 15x23p Finite-Tip Repaired Topology Gate",
    "",
    "Generated: $($Summary.generatedAt)",
    "",
    "## Verdict",
    "",
    ('`{0}`' -f $Summary.verdict),
    "",
    "## Paths",
    "",
    ('- Local repaired STEP: `{0}`' -f $Summary.localRepairedStep),
    ('- Remote repaired STEP: `{0}`' -f $Summary.remoteRepairedStep),
    ('- Topology JSON: `{0}`' -f $Summary.topologyJson),
    ('- Topology CSV: `{0}`' -f $Summary.topologyCsv),
    "",
    "## Gate",
    "",
    ('- repairedStepExists: `{0}`' -f $Summary.repairedStepExists),
    ('- topologyAuditRan: `{0}`' -f $Summary.topologyAuditRan),
    ('- topologyGatePass: `{0}`' -f $Summary.topologyGatePass),
    "- reason: $($Summary.reason)",
    "",
    "## Industry-Standard Decision",
    "",
    "This gate only checks CAD topology readiness. Passing it does not make the propeller DOE-ready; the repaired STEP must still pass open-water domain rebuild, mesh quality, Fluent mesh-check diagnostics, and a short real-operating-point MRF sanity run before any DOE/RSO work.",
    ""
  )

  if ($Summary.repairedObject) {
    $obj = $Summary.repairedObject
    $lines += @(
      "## Repaired Object Metrics",
      "",
      ('- object: `{0}`' -f $obj.object),
      ('- solids: `{0}`' -f $obj.solids),
      ('- faces: `{0}`' -f $obj.faces),
      ('- edges: `{0}`' -f $obj.edges),
      ('- minEdgeLengthMm: `{0}`' -f $obj.minEdgeLengthMm),
      ('- edgesLt0p1: `{0}`' -f $obj.edgesLt0p1),
      ('- edgesLt0p5: `{0}`' -f $obj.edgesLt0p5),
      ('- minFaceAreaMm2: `{0}`' -f $obj.minFaceAreaMm2),
      ('- facesLt0p1: `{0}`' -f $obj.facesLt0p1),
      ""
    )
  }

  $lines -join "`n" | Set-Content -LiteralPath $Path -Encoding ASCII
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath

if ([string]::IsNullOrWhiteSpace($LocalPackageRoot)) {
  $LocalPackageRoot = Join-Path (Join-Path $repoRoot "review_projects") $PackageRunId
}
if ([string]::IsNullOrWhiteSpace($RemotePackageRoot)) {
  $remoteBase = if ($config.PSObject.Properties.Name -contains "ansysProjectsRoot" -and -not [string]::IsNullOrWhiteSpace([string]$config.ansysProjectsRoot)) {
    [string]$config.ansysProjectsRoot
  } else {
    [string]$config.remoteRunRoot
  }
  $RemotePackageRoot = Join-Path $remoteBase $PackageRunId
}

$localRepairedStep = Join-Path $LocalPackageRoot $RepairedStepRelativePath
$remoteRepairedStep = Join-Path $RemotePackageRoot $RepairedStepRelativePath
$baselineStep = Join-Path $LocalPackageRoot "geometry\baseline_caeses_15x23p_prop.step"
$builder = Join-Path $PSScriptRoot "build-caeses44-tip-topology-audit.py"

if (-not (Test-Path -LiteralPath $builder)) { throw "Topology builder not found: $builder" }
if (-not (Test-Path -LiteralPath $baselineStep)) { throw "Baseline STEP not found in package: $baselineStep" }

$remoteExists = $false
try {
  $remoteExistsText = (Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "Test-Path -LiteralPath '$remoteRepairedStep'") -join "`n"
  $remoteExists = ($remoteExistsText.Trim() -eq "True")
}
catch {
  $remoteExists = $false
}

if ((-not (Test-Path -LiteralPath $localRepairedStep)) -and $remoteExists) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath $remoteRepairedStep -LocalPath $localRepairedStep
}

New-Item -ItemType Directory -Force -Path (Split-Path -Parent $JsonOut),(Split-Path -Parent $CsvOut),(Split-Path -Parent $MdOut) | Out-Null

$repairedExists = Test-Path -LiteralPath $localRepairedStep
if (-not $repairedExists) {
  $summary = [ordered]@{
    generatedAt = Get-Date -Format o
    verdict = "WAITING_FOR_REPAIRED_STEP"
    reason = "The expected repaired STEP does not exist yet. Open the handoff package in Discovery/SpaceClaim, repair the finite tips, and export the target STEP."
    packageRunId = $PackageRunId
    localPackageRoot = $LocalPackageRoot
    remotePackageRoot = $RemotePackageRoot
    localRepairedStep = $localRepairedStep
    remoteRepairedStep = $remoteRepairedStep
    repairedStepExists = $false
    topologyAuditRan = $false
    topologyGatePass = $false
    topologyJson = $JsonOut
    topologyCsv = $CsvOut
    remoteExists = $remoteExists
  }
  $summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $JsonOut -Encoding ASCII
  "case" | Set-Content -LiteralPath $CsvOut -Encoding ASCII
  Write-GateReport -Summary ([pscustomobject]$summary) -Path $MdOut
  if ($PassThru) { return [pscustomobject]$summary }
  [pscustomobject]$summary | Format-List
  if ($FailOnReject) { exit 1 }
  return
}

if ([string]::IsNullOrWhiteSpace($FreeCadCmd)) {
  $freeCadCommand = Get-Command freecadcmd -ErrorAction SilentlyContinue
  if ($freeCadCommand) {
    $FreeCadCmd = $freeCadCommand.Source
  }
  else {
    $knownPath = "C:\Users\ohara\AppData\Local\Programs\FreeCAD 1.1\bin\freecadcmd.exe"
    if (Test-Path -LiteralPath $knownPath) {
      $FreeCadCmd = $knownPath
    }
  }
}

if ([string]::IsNullOrWhiteSpace($FreeCadCmd) -or -not (Test-Path -LiteralPath $FreeCadCmd)) {
  throw "FreeCADCmd was not found. Pass -FreeCadCmd with the full path."
}

$argv = @(
  $builder,
  "--case", ("baseline_prop=" + $baselineStep),
  "--case", ("repaired_prop=" + $localRepairedStep),
  "--probe-point", $ProbePoint,
  "--json-out", $JsonOut,
  "--csv-out", $CsvOut,
  "--closest-count", [string]$ClosestCount
)

$pyArgv = $argv | ConvertTo-Json -Compress
$launcher = @"
import json, sys
sys.argv = json.loads(r'''$pyArgv''')
exec(open(r'''$builder''', 'r', encoding='utf-8').read())
"@

$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
  $freeCadOutput = $launcher | & $FreeCadCmd -c 2>&1
  $freeCadExit = $LASTEXITCODE
}
finally {
  $ErrorActionPreference = $previousErrorActionPreference
}

$topologyAudit = Get-Content -Raw -LiteralPath $JsonOut | ConvertFrom-Json
$rows = @(Import-Csv -LiteralPath $CsvOut | Where-Object { $_.case -eq "repaired_prop" })
$primary = $null
if ($rows.Count -gt 0) {
  $primary = $rows | Sort-Object `
    @{ Expression = { [double]($_.solids) }; Descending = $true },
    @{ Expression = { [double]($_.volume) }; Descending = $true } |
    Select-Object -First 1
}

$objectCount = $rows.Count
$topologyGatePass = $false
$reason = "Topology audit did not produce a repaired_prop row."
if ($null -ne $primary) {
  $isValid = [System.Convert]::ToBoolean($primary.isValid)
  $checkOk = [System.Convert]::ToBoolean($primary.checkOk)
  $solids = [int]$primary.solids
  $edgesLt0p1 = [int]$primary.edgesLt0p1
  $minEdge = [double]$primary.minEdgeLengthMm
  $topologyGatePass = (
    $topologyAudit.success -and
    $freeCadExit -eq 0 -and
    $objectCount -eq 1 -and
    $isValid -and
    $checkOk -and
    $solids -eq 1 -and
    $edgesLt0p1 -eq 0 -and
    $minEdge -ge 0.1
  )

  if ($topologyGatePass) {
    $reason = "Repaired STEP has one valid solid and no edges shorter than 0.1 mm."
  }
  else {
    $reason = "Repaired STEP failed topology acceptance: objectCount=$objectCount isValid=$isValid checkOk=$checkOk solids=$solids edgesLt0p1=$edgesLt0p1 minEdgeLengthMm=$minEdge freeCadExit=$freeCadExit."
  }
}

$summary = [ordered]@{
  generatedAt = Get-Date -Format o
  verdict = if ($topologyGatePass) { "TOPOLOGY_PASS_NEXT_DOMAIN_MESH_GATE" } else { "TOPOLOGY_REJECT_OR_REVIEW_REQUIRED" }
  reason = $reason
  packageRunId = $PackageRunId
  localPackageRoot = $LocalPackageRoot
  remotePackageRoot = $RemotePackageRoot
  localRepairedStep = $localRepairedStep
  remoteRepairedStep = $remoteRepairedStep
  repairedStepExists = $true
  topologyAuditRan = $true
  topologyGatePass = [bool]$topologyGatePass
  topologyJson = $JsonOut
  topologyCsv = $CsvOut
  freeCadCmd = $FreeCadCmd
  freeCadExitCode = $freeCadExit
  freeCadOutputTail = @($freeCadOutput | Select-Object -Last 20 | ForEach-Object { [string]$_ })
  repairedObject = $primary
}

$summaryPath = $JsonOut -replace "\.json$", ".summary.json"
$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $summaryPath -Encoding ASCII
Write-GateReport -Summary ([pscustomobject]$summary) -Path $MdOut

if ($PassThru) { return [pscustomobject]$summary }
[pscustomobject]$summary | Format-List generatedAt,verdict,reason,topologyGatePass,localRepairedStep,topologyJson,topologyCsv
if ($FailOnReject -and -not $topologyGatePass) { exit 1 }
