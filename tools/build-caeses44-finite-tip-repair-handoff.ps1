param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "review_projects"),
  [string]$RunId = "",
  [string]$BaselinePropStep = "",
  [string]$SectionCurvesStep = "",
  [string]$CapPreviewStep = "",
  [string]$SectionCurveAuditJson = "",
  [string]$SectionCurveAuditCsv = "",
  [string]$CapPreviewSummaryJson = "",
  [string]$CapPreviewCsv = "",
  [string]$ReconstructionReport = "",
  [string]$WorkflowPlan = "",
  [switch]$StageRemote,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

$repoRoot = Split-Path -Parent $PSScriptRoot
if (-not $RunId) {
  $RunId = "caeses44_finite_tip_ansys_repair_handoff_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$inputs = [ordered]@{
  baselinePropStep = if ($BaselinePropStep) { $BaselinePropStep } else { Join-Path $repoRoot "caeses_runs\caeses44_15x23p_step_export_syntax_probe_20260527_024022\caeses_15x23p_final_exportStep.step" }
  sectionCurvesStep = if ($SectionCurvesStep) { $SectionCurvesStep } else { Join-Path $repoRoot "caeses_runs\caeses44_15x23p_tip_section_curves_20260528_001\tip_section_curves.step" }
  capPreviewStep = if ($CapPreviewStep) { $CapPreviewStep } else { Join-Path $repoRoot "caeses_runs\caeses44_15x23p_section_tip_loft_cap_preview_bestfix_20260528_001\section_loft_o1_b0p05_s0p6.step" }
  sectionCurveAuditJson = if ($SectionCurveAuditJson) { $SectionCurveAuditJson } else { Join-Path $repoRoot "plans\CAESES44_15X23P_TIP_SECTION_CURVE_AUDIT_20260528.json" }
  sectionCurveAuditCsv = if ($SectionCurveAuditCsv) { $SectionCurveAuditCsv } else { Join-Path $repoRoot "plans\CAESES44_15X23P_TIP_SECTION_CURVE_AUDIT_20260528.csv" }
  capPreviewSummaryJson = if ($CapPreviewSummaryJson) { $CapPreviewSummaryJson } else { Join-Path $repoRoot "caeses_runs\caeses44_15x23p_section_tip_loft_cap_preview_bestfix_20260528_001\section_tip_loft_cap_preview_bestfix_summary.json" }
  capPreviewCsv = if ($CapPreviewCsv) { $CapPreviewCsv } else { Join-Path $repoRoot "plans\CAESES44_15X23P_SECTION_TIP_LOFT_CAP_BESTFIX_20260528.csv" }
  reconstructionReport = if ($ReconstructionReport) { $ReconstructionReport } else { Join-Path $repoRoot "plans\CAESES44_15X23P_TIP_SECTION_CURVE_RECON_PROBE_20260528.md" }
  workflowPlan = if ($WorkflowPlan) { $WorkflowPlan } else { Join-Path $repoRoot "plans\OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md" }
}

foreach ($entry in $inputs.GetEnumerator()) {
  if (-not (Test-Path -LiteralPath $entry.Value -PathType Leaf)) {
    throw "Required input '$($entry.Key)' not found: $($entry.Value)"
  }
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRoot = $null
if ($StageRemote) {
  $remoteBase = if ($config.PSObject.Properties.Name -contains "ansysProjectsRoot" -and -not [string]::IsNullOrWhiteSpace([string]$config.ansysProjectsRoot)) {
    [string]$config.ansysProjectsRoot
  } else {
    [string]$config.remoteRunRoot
  }
  $remoteRoot = Join-Path $remoteBase $RunId
}

$localRoot = Join-Path $OutputRoot $RunId
$geometryDir = Join-Path $localRoot "geometry"
$evidenceDir = Join-Path $localRoot "evidence"
$operatorDir = Join-Path $localRoot "operator"
New-Item -ItemType Directory -Force -Path $geometryDir,$evidenceDir,$operatorDir | Out-Null

$copyPlan = @(
  [ordered]@{ Source = $inputs.baselinePropStep; RelativePath = "geometry\baseline_caeses_15x23p_prop.step"; Role = "baseline CAESES 15x23p propeller STEP, singular tip still present" },
  [ordered]@{ Source = $inputs.sectionCurvesStep; RelativePath = "geometry\tip_section_curves_reference.step"; Role = "closed inboard section-loop reference curves extracted from the three blade tips" },
  [ordered]@{ Source = $inputs.capPreviewStep; RelativePath = "geometry\finite_tip_cap_preview_reference.step"; Role = "standalone valid finite terminal-loop cap preview; reference only, not a CFD prop" },
  [ordered]@{ Source = $inputs.sectionCurveAuditJson; RelativePath = "evidence\tip_section_curve_audit.json"; Role = "section-loop extraction diagnostics" },
  [ordered]@{ Source = $inputs.sectionCurveAuditCsv; RelativePath = "evidence\tip_section_curve_audit.csv"; Role = "section-loop extraction diagnostics table" },
  [ordered]@{ Source = $inputs.capPreviewSummaryJson; RelativePath = "evidence\cap_preview_summary.json"; Role = "finite-tip cap preview geometry metrics" },
  [ordered]@{ Source = $inputs.capPreviewCsv; RelativePath = "evidence\cap_preview_bestfix.csv"; Role = "accepted cap preview settings and edge metric" },
  [ordered]@{ Source = $inputs.reconstructionReport; RelativePath = "evidence\section_curve_reconstruction_probe.md"; Role = "source report and decision gate" },
  [ordered]@{ Source = $inputs.workflowPlan; RelativePath = "evidence\openprop_to_ansys_prop_cfd_workflow_snapshot.md"; Role = "current workflow snapshot" }
)

foreach ($item in $copyPlan) {
  $target = Join-Path $localRoot $item.RelativePath
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
  Copy-Item -LiteralPath $item.Source -Destination $target -Force
}

$expectedRepairedStep = Join-Path $geometryDir "caeses44_15x23p_finite_tip_repaired_prop.step"
$readmePath = Join-Path $operatorDir "README_FINITE_TIP_REPAIR.md"
$scriptEditorPath = Join-Path $operatorDir "discovery_spaceclaim_import_reference.py"

$readme = @"
# CAESES 4.4 15x23p Finite-Tip Repair Handoff

Generated: $(Get-Date -Format o)

## Purpose

This package is for an Ansys-native geometry repair pass in Discovery or SpaceClaim. The current CAESES 4.4 sample propeller has a singular blade-tip construction: the installed `propellertip` feature collapses each tip surface to a point, leaving three zero/near-zero tip edges. That topology is the active blocker for reliable DOE/RSO perturbations.

## Files

- `geometry\baseline_caeses_15x23p_prop.step`: source 15 in diameter, 23 pitch, 3 blade, 4.5 in hub CAESES STEP. This is the prop to repair.
- `geometry\tip_section_curves_reference.step`: extracted closed section loops just inboard of each blade tip.
- `geometry\finite_tip_cap_preview_reference.step`: standalone finite terminal-loop cap preview. Use as a visual/shape reference only; do not mesh this by itself.
- `evidence\*`: audit reports proving why this gate exists and what was validated.

## Operator Repair Target

Create one watertight repaired propeller solid and export it as:

`geometry\caeses44_15x23p_finite_tip_repaired_prop.step`

The repaired solid should preserve the original blade envelope as closely as practical while replacing each singular collapsed point tip with a small finite rounded/lofted terminal cap.

## Suggested Ansys Discovery or SpaceClaim Workflow

1. Open or import `geometry\baseline_caeses_15x23p_prop.step`.
2. Import `geometry\tip_section_curves_reference.step` and `geometry\finite_tip_cap_preview_reference.step` as references.
3. For each of the three blade tips, remove or isolate only the singular collapsed tip region.
4. Use the inboard section loop and finite terminal-loop preview to create a smooth surface fill, blend, or loft that closes the tip without creating sub-0.1 mm edges.
5. Stitch/merge/heal the blade and hub bodies into one watertight propeller solid.
6. Run Ansys geometry checks. The output must have no zero-length/sliver tip edges and no unstitched gaps.
7. Export the repaired propeller STEP to the target path above.

## Acceptance Gate After Export

After the repaired STEP exists, the next automated checks are:

1. FreeCAD/OpenCascade topology audit: solid validity, edge minimum, short-edge count, and tip-region face proximity.
2. Open-water domain rebuild using the corrected explicit axis/flow tooling.
3. BL2/0.15 mesh gate and Fluent mesh-check diagnostic.
4. Short real-operating-point MRF smoke at 29 mph and 1520 rpm.
5. Only if that smoke returns to the accepted baseline coefficient order of magnitude, continue toward DOE/RSO.

## Industry-Standard Decision

This package intentionally stops at CAD repair. For propeller CFD/optimization, a meshable shape is not enough: geometry changes must preserve local blade loading and then pass topology, mesh, mass-balance, y+, residual, and thrust/torque sanity gates. The standalone cap preview is therefore a reference part, not a CFD candidate.
"@
$readme | Set-Content -LiteralPath $readmePath -Encoding ASCII

$scriptEditor = @"
# Python Script, API Version = V252
# Optional helper for Ansys Discovery/SpaceClaim Script Editor.
# This imports the baseline propeller and records basic body counts. It does not perform the repair.

import os
import traceback

package_dir = r"$localRoot"
remote_package_dir = r"$remoteRoot"
if (remote_package_dir and not os.path.isdir(package_dir) and os.path.isdir(remote_package_dir)):
    package_dir = remote_package_dir
baseline_step = os.path.join(package_dir, "geometry", "baseline_caeses_15x23p_prop.step")
section_curves_step = os.path.join(package_dir, "geometry", "tip_section_curves_reference.step")
cap_preview_step = os.path.join(package_dir, "geometry", "finite_tip_cap_preview_reference.step")
out_dir = os.path.join(package_dir, "operator", "discovery_import_probe")
if not os.path.isdir(out_dir):
    os.makedirs(out_dir)

status_path = os.path.join(out_dir, "status.txt")
error_path = os.path.join(out_dir, "error.txt")

def count_items(value):
    try:
        return len(list(value))
    except:
        try:
            return value.Count
        except:
            return -1

def get_bodies(part):
    for expr in ("part.GetDescendants[IDesignBody]()", "part.GetChildren[IDesignBody]()", "part.Bodies"):
        try:
            return list(eval(expr))
        except:
            pass
    return []

try:
    with open(status_path, "w") as handle:
        for path in (baseline_step, section_curves_step, cap_preview_step):
            handle.write("exists=%s %s\n" % (os.path.isfile(path), path))

        result = DocumentOpen.Execute(baseline_step, ImportOptions.Create())
        handle.write("baseline_open_success=%s\n" % getattr(result, "Success", "unknown"))

        root = GetRootPart()
        bodies = get_bodies(root)
        handle.write("baseline_body_count=%d\n" % len(bodies))
        for index, body in enumerate(bodies):
            face_count = count_items(getattr(body, "Faces", []))
            edge_count = count_items(getattr(body, "Edges", []))
            name = getattr(body, "Name", "") or getattr(body, "DisplayName", "") or str(body)
            handle.write("body_%02d=%s faces=%s edges=%s\n" % (index, name, face_count, edge_count))

        handle.write("manual_step=Import the reference STEP files next, then repair/export the finite-tip prop.\n")
except Exception as exc:
    with open(error_path, "w") as handle:
        handle.write(str(exc) + "\n")
        handle.write(traceback.format_exc())
    raise
"@
$scriptEditor | Set-Content -LiteralPath $scriptEditorPath -Encoding ASCII

$manifestFiles = @()
foreach ($file in Get-ChildItem -LiteralPath $localRoot -Recurse -File | Sort-Object FullName) {
  $relative = $file.FullName.Substring($localRoot.Length).TrimStart("\","/")
  $hash = Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256
  $manifestFiles += [ordered]@{
    relativePath = $relative
    localPath = $file.FullName
    length = $file.Length
    sha256 = $hash.Hash.ToLowerInvariant()
  }
}

$manifest = [ordered]@{
  created = Get-Date -Format o
  runId = $RunId
  localRoot = $localRoot
  remoteHost = if ($StageRemote) { [string]$config.sshHost } else { $null }
  remoteRoot = $remoteRoot
  expectedRepairedStep = $expectedRepairedStep
  expectedRemoteRepairedStep = if ($remoteRoot) { Join-Path $remoteRoot "geometry\caeses44_15x23p_finite_tip_repaired_prop.step" } else { $null }
  sourceInputs = $inputs
  files = $manifestFiles
  acceptanceGate = [ordered]@{
    repairedSolidRequired = $true
    standaloneCapPreviewIsCfdCandidate = $false
    nextAutomation = "topology_audit_then_openwater_domain_mesh_mrf_smoke"
  }
}

$manifestPath = Join-Path $localRoot "manifest.json"
$manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $manifestPath -Encoding ASCII

$remoteValidationPath = $null
if ($StageRemote) {
  Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteRoot' | Out-Null" | Out-Null
  foreach ($file in Get-ChildItem -LiteralPath $localRoot -Recurse -File | Sort-Object FullName) {
    $relative = $file.FullName.Substring($localRoot.Length).TrimStart("\","/")
    $relativeDir = Split-Path -Parent $relative
    $remoteDir = if ($relativeDir) { Join-Path $remoteRoot $relativeDir } else { $remoteRoot }
    Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteDir' | Out-Null" | Out-Null
    Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $file.FullName -RemoteDirectory $remoteDir
  }

  $payload64 = ConvertTo-CfdBase64Json ([ordered]@{ remoteRoot = $remoteRoot })
  $remoteValidation = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$payload = `$payloadJson | ConvertFrom-Json
`$remoteRoot = [string]`$payload.remoteRoot
`$files = Get-ChildItem -LiteralPath `$remoteRoot -Recurse -File | Sort-Object FullName
[pscustomobject]@{
  timestamp = Get-Date -Format o
  remoteRoot = `$remoteRoot
  fileCount = @(`$files).Count
  totalBytes = (`$files | Measure-Object -Property Length -Sum).Sum
  hasBaselineStep = [bool]@(`$files | Where-Object { `$_.Name -eq 'baseline_caeses_15x23p_prop.step' }).Count
  hasSectionCurves = [bool]@(`$files | Where-Object { `$_.Name -eq 'tip_section_curves_reference.step' }).Count
  hasCapPreview = [bool]@(`$files | Where-Object { `$_.Name -eq 'finite_tip_cap_preview_reference.step' }).Count
  hasReadme = [bool]@(`$files | Where-Object { `$_.Name -eq 'README_FINITE_TIP_REPAIR.md' }).Count
  expectedRepairedStep = Join-Path `$remoteRoot 'geometry\caeses44_15x23p_finite_tip_repaired_prop.step'
  repairedStepExists = Test-Path -LiteralPath (Join-Path `$remoteRoot 'geometry\caeses44_15x23p_finite_tip_repaired_prop.step')
  files = `$files | ForEach-Object {
    [pscustomobject]@{
      relativePath = `$_.FullName.Substring(`$remoteRoot.Length).TrimStart('\','/')
      length = `$_.Length
      lastWriteTime = `$_.LastWriteTime
    }
  }
} | ConvertTo-Json -Depth 6
"@
  $validationJson = Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteValidation -RemoteDirectory $remoteRoot -ScriptName "validate_finite_tip_handoff.ps1"
  $remoteValidationPath = Join-Path $localRoot "remote_stage_validation.json"
  $validationJson | Set-Content -LiteralPath $remoteValidationPath -Encoding ASCII
}

$result = [pscustomobject]@{
  RunId = $RunId
  LocalRoot = $localRoot
  Manifest = $manifestPath
  Readme = $readmePath
  ScriptEditorProbe = $scriptEditorPath
  ExpectedRepairedStep = $expectedRepairedStep
  RemoteHost = if ($StageRemote) { [string]$config.sshHost } else { $null }
  RemoteRoot = $remoteRoot
  RemoteValidation = $remoteValidationPath
  FileCount = @(Get-ChildItem -LiteralPath $localRoot -Recurse -File).Count
}

if ($PassThru) {
  return $result
}

$result | Format-List
