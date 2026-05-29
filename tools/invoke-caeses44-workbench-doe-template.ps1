param(
  [string]$SourceProjectPath = "C:\ansys_projects\caeses44_propeller_15x23p_act_bridge_20260527_0127\CAESES44_PROPELLER_ACT_SETFILE.wbpj",
  [string]$TargetProjectRoot = "C:\ansys_projects\caeses44_propeller_15x23p_doe_screening_20260527_1238",
  [string]$TargetProjectName = "CAESES44_PROPELLER_15X23P_DOE_SCREENING.wbpj",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 900,
  [switch]$UpdateBaseDesignPoint,
  [switch]$OpenSourceDirect,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }
if (-not $RunId) {
  $RunId = "caeses44_15x23p_doe_template_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$candidateRows = @(
  [ordered]@{ label = "DP_BASE_15X23P"; note = "Baseline 15x23p anchor"; values = [ordered]@{ CAMBER_VALUE = "0.030"; CHORD_AT_HUB = "0.320"; PITCH_DELTA = "0.225918"; SKEW_TIP = "0.200" } },
  [ordered]@{ label = "DP_CAMBER_LOW"; note = "Lower camber single-factor screen"; values = [ordered]@{ CAMBER_VALUE = "0.025"; CHORD_AT_HUB = "0.320"; PITCH_DELTA = "0.225918"; SKEW_TIP = "0.200" } },
  [ordered]@{ label = "DP_CAMBER_HIGH"; note = "Higher camber single-factor screen"; values = [ordered]@{ CAMBER_VALUE = "0.035"; CHORD_AT_HUB = "0.320"; PITCH_DELTA = "0.225918"; SKEW_TIP = "0.200" } },
  [ordered]@{ label = "DP_CHORD_HUB_LOW"; note = "Reduced root chord screen"; values = [ordered]@{ CAMBER_VALUE = "0.030"; CHORD_AT_HUB = "0.280"; PITCH_DELTA = "0.225918"; SKEW_TIP = "0.200" } },
  [ordered]@{ label = "DP_CHORD_HUB_HIGH"; note = "Increased root chord screen"; values = [ordered]@{ CAMBER_VALUE = "0.030"; CHORD_AT_HUB = "0.360"; PITCH_DELTA = "0.225918"; SKEW_TIP = "0.200" } },
  [ordered]@{ label = "DP_PITCH_LOW"; note = "Lower 0.7R pitch screen"; values = [ordered]@{ CAMBER_VALUE = "0.030"; CHORD_AT_HUB = "0.320"; PITCH_DELTA = "0.205918"; SKEW_TIP = "0.200" } },
  [ordered]@{ label = "DP_PITCH_HIGH"; note = "Higher 0.7R pitch screen"; values = [ordered]@{ CAMBER_VALUE = "0.030"; CHORD_AT_HUB = "0.320"; PITCH_DELTA = "0.245918"; SKEW_TIP = "0.200" } },
  [ordered]@{ label = "DP_SKEW_LOW"; note = "Lower tip skew screen"; values = [ordered]@{ CAMBER_VALUE = "0.030"; CHORD_AT_HUB = "0.320"; PITCH_DELTA = "0.225918"; SKEW_TIP = "0.150" } },
  [ordered]@{ label = "DP_SKEW_HIGH"; note = "Higher tip skew screen"; values = [ordered]@{ CAMBER_VALUE = "0.030"; CHORD_AT_HUB = "0.320"; PITCH_DELTA = "0.225918"; SKEW_TIP = "0.250" } },
  [ordered]@{ label = "DP_BALANCED_LIGHT"; note = "Combined lighter-loading corner"; values = [ordered]@{ CAMBER_VALUE = "0.027"; CHORD_AT_HUB = "0.300"; PITCH_DELTA = "0.215918"; SKEW_TIP = "0.175" } },
  [ordered]@{ label = "DP_BALANCED_HEAVY"; note = "Combined heavier-loading corner"; values = [ordered]@{ CAMBER_VALUE = "0.033"; CHORD_AT_HUB = "0.340"; PITCH_DELTA = "0.235918"; SKEW_TIP = "0.225" } }
)

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_workbench_doe_template"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  runWb2Exe = [string]$config.runWb2Exe
  sourceProjectPath = $SourceProjectPath
  targetProjectRoot = $TargetProjectRoot
  targetProjectName = $TargetProjectName
  targetProjectPath = (Join-Path $TargetProjectRoot $TargetProjectName)
  remoteRunDir = $remoteRunDir
  timeoutSec = $TimeoutSec
  updateBaseDesignPoint = [bool]$UpdateBaseDesignPoint
  openSourceDirect = [bool]$OpenSourceDirect
  candidates = $candidateRows
  lockedParameters = [ordered]@{
    RADIUS = "190.5"
    NOB = "3"
    RADIUS_HUB_NORMALIZED = "0.3"
  }
  screeningMesh = "BL2/0.15 baseline: 594043 cells, min OQ 0.13, SurfaceMaxSize=45, SurfaceMinSize=0.8, VolumeMaxCellLength=160"
  baselineCase = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl2fh015_mrf_cont25_from275_20260527_1115\op_0057_mrf_smoke.cas.h5"
  fineValidationCase = "C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl2fh015_fine_g35v120_mrf_cont75_from225_chunk25_20260527_1148\op_0057_mrf_smoke.cas.h5"
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.runWb2Exe)) { throw "RunWB2 not found: `$(`$p.runWb2Exe)" }
if (-not (Test-Path -LiteralPath `$p.sourceProjectPath)) { throw "Source project not found: `$(`$p.sourceProjectPath)" }
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path `$p.targetProjectRoot | Out-Null

`$openProjectPath = `$p.sourceProjectPath
if (-not [bool]`$p.openSourceDirect) {
  `$sourceRoot = Split-Path -Parent `$p.sourceProjectPath
  `$sourceStem = [IO.Path]::GetFileNameWithoutExtension([string]`$p.sourceProjectPath)
  `$sourceFiles = Join-Path `$sourceRoot (`$sourceStem + '_files')
  `$targetStem = [IO.Path]::GetFileNameWithoutExtension([string]`$p.targetProjectPath)
  `$targetFiles = Join-Path `$p.targetProjectRoot (`$targetStem + '_files')
  if (-not (Test-Path -LiteralPath `$sourceFiles)) { throw "Source project files folder not found: `$sourceFiles" }
  Copy-Item -LiteralPath `$p.sourceProjectPath -Destination `$p.targetProjectPath -Force
  New-Item -ItemType Directory -Force -Path `$targetFiles | Out-Null
  Get-ChildItem -LiteralPath `$sourceFiles -Force | Where-Object { `$_.Name -ne '.lock' } | ForEach-Object {
    Copy-Item -LiteralPath `$_.FullName -Destination `$targetFiles -Recurse -Force
  }
  `$targetLock = Join-Path `$targetFiles '.lock'
  if (Test-Path -LiteralPath `$targetLock) {
    Remove-Item -LiteralPath `$targetLock -Force
  }
  `$openProjectPath = `$p.targetProjectPath
}

`$journal = Join-Path `$p.remoteRunDir 'caeses44_workbench_doe_template.wbjn'
`$report = Join-Path `$p.remoteRunDir 'caeses44_workbench_doe_template_report.txt'
`$candidateCsv = Join-Path `$p.remoteRunDir 'caeses44_15x23p_doe_candidates.csv'
`$operatorMd = Join-Path `$p.remoteRunDir 'CAESES44_15X23P_DOE_SCREENING_README.md'
`$status = Join-Path `$p.remoteRunDir 'status.txt'
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'

`$journalText = @'
# encoding: utf-8
SetScriptVersion(Version="25.2.170")
import csv, json, os, traceback

REPORT = r"__REPORT__"
STATUS = r"__STATUS__"
CANDIDATE_CSV = r"__CANDIDATE_CSV__"
OPERATOR_MD = r"__OPERATOR_MD__"
SOURCE_PROJECT = r"__SOURCE_PROJECT__"
OPEN_PROJECT = r"__OPEN_PROJECT__"
TARGET_PROJECT = r"__TARGET_PROJECT__"
TARGET_ROOT = r"__TARGET_ROOT__"
PAYLOAD_JSON = r"""__PAYLOAD_JSON__"""

def write_line(text):
    folder = os.path.dirname(REPORT)
    if folder and not os.path.exists(folder):
        os.makedirs(folder)
    with open(REPORT, "a") as fh:
        fh.write(str(text) + "\n")

def mark(text):
    with open(STATUS, "a") as fh:
        fh.write(str(text) + "\n")

def safe_get(obj, name, default=""):
    try:
        return getattr(obj, name)
    except Exception:
        return default

def parameter_map():
    mapping = {}
    inventory = []
    for index in range(1, 65):
        entity = "/Parameters/Parameter:P" + str(index)
        try:
            parameter = GetDataEntity(entity)
        except Exception:
            continue
        display = str(safe_get(parameter, "DisplayText", ""))
        expression = str(safe_get(parameter, "Expression", ""))
        value = str(safe_get(parameter, "Value", ""))
        adapter_key = display.split("|")[-1] if "|" in display else display
        mapping[adapter_key] = parameter
        inventory.append((entity, adapter_key, display, expression, value))
        write_line("parameter_inventory={0},{1},{2},{3},{4}".format(entity, adapter_key, display, expression, value))
    return mapping, inventory

def get_base_design_point():
    points = list(Parameters.GetAllDesignPoints())
    if not points:
        raise Exception("No Workbench design points found")
    return points[0]

def set_dp_properties(dp, label, note, order):
    for props in (
        {"Retained": True, "Exported": False, "UpdateOrder": order, "Note": note},
        {"DisplayText": label, "Retained": True, "Exported": False, "UpdateOrder": order, "Note": note},
    ):
        try:
            dp.SetEntityProperties(Properties=props)
            return
        except Exception:
            pass
    write_line("design_point_property_warning={0}".format(label))

def write_candidate_csv(candidates, inventory):
    fields = ["label", "note", "CAMBER_VALUE", "CHORD_AT_HUB", "PITCH_DELTA", "SKEW_TIP", "RADIUS", "NOB", "RADIUS_HUB_NORMALIZED"]
    with open(CANDIDATE_CSV, "w") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for candidate in candidates:
            row = {"label": candidate["label"], "note": candidate["note"]}
            for name, value in candidate["values"].items():
                row[name] = value
            for name, value in payload["lockedParameters"].items():
                row[name] = value
            writer.writerow(row)

def write_operator_readme(candidates, inventory):
    lines = [
        "# CAESES 4.4 15x23P DOE Screening Template",
        "",
        "Project:",
        "",
        "`" + TARGET_PROJECT + "`",
        "",
        "## Purpose",
        "",
        "This Workbench project is an input-side DOE screening template. Workbench design points drive CAESES 4.4 geometry parameters, and CAESES regenerates the downstream ANSYS Geometry CAD.",
        "",
        "The CFD screening mesh is the validated BL2/0.15 baseline grid: " + str(payload["screeningMesh"]) + ".",
        "",
        "Use this project for DOE screening only. Final optimized candidates still need fine-grid confirmation and, if unsteady blade loading matters, transient/sliding-mesh validation.",
        "",
        "## Locked Target Specs",
        "",
        "- Diameter: 15 in (`RADIUS=190.5 mm`)",
        "- Blades: 3 (`NOB=3`)",
        "- Hub diameter: 4.5 in (`RADIUS_HUB_NORMALIZED=0.3`)",
        "",
        "## DOE Inputs",
        "",
        "| Label | Camber | Chord at hub | Pitch delta | Tip skew | Note |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for candidate in candidates:
        values = candidate["values"]
        lines.append(
            "| {0} | {1} | {2} | {3} | {4} | {5} |".format(
                candidate["label"],
                values.get("CAMBER_VALUE", ""),
                values.get("CHORD_AT_HUB", ""),
                values.get("PITCH_DELTA", ""),
                values.get("SKEW_TIP", ""),
                candidate["note"],
            )
        )
    lines.extend([
        "",
        "## Screen Gates",
        "",
        "- Run steady MRF at the selected open-water operating point before RSO ranking.",
        "- Accept a design point only if case/data write, prop wall reporting, mass imbalance under 0.01%, y+ p95 under 80, and force/torque monitor stability pass.",
        "- Use `KT`, `KQ`, and `eta0` as the response quantities, not raw force alone.",
        "- Re-run the final optimized candidate on the fine grid before treating the result as a design recommendation.",
        "",
        "## Current Validated References",
        "",
        "- Baseline screening case: `" + str(payload["baselineCase"]) + "`",
        "- Fine-grid validation case: `" + str(payload["fineValidationCase"]) + "`",
    ])
    with open(OPERATOR_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")

try:
    mark("journal-started")
    payload = json.loads(PAYLOAD_JSON)
    write_line("status=started")
    write_line("source_project=" + SOURCE_PROJECT)
    write_line("open_project=" + OPEN_PROJECT)
    write_line("target_project=" + TARGET_PROJECT)
    write_line("update_base_design_point=" + str(payload.get("updateBaseDesignPoint")))
    write_line("candidate_count=" + str(len(payload["candidates"])))

    Open(FilePath=OPEN_PROJECT)
    write_line("open_project=OK")
    mapping, inventory = parameter_map()

    required = ["CAMBER_VALUE", "CHORD_AT_HUB", "PITCH_DELTA", "SKEW_TIP", "RADIUS", "NOB", "RADIUS_HUB_NORMALIZED"]
    missing = [name for name in required if name not in mapping]
    if missing:
        raise Exception("Missing expected CAESES Workbench parameters: " + ", ".join(missing))

    base_dp = get_base_design_point()
    created = []
    failed = []
    for idx, candidate in enumerate(payload["candidates"]):
        label = candidate["label"]
        note = label + ": " + candidate["note"]
        dp = base_dp if idx == 0 else base_dp.Duplicate()
        set_dp_properties(dp, label, note, idx + 1)
        expressions = {}
        for name, expr in candidate["values"].items():
            expressions[mapping[name]] = str(expr)
        for name, expr in payload["lockedParameters"].items():
            expressions[mapping[name]] = str(expr)
        try:
            dp.SetParameterExpressions(ParameterExpressions=expressions)
            created.append(label)
            write_line("design_point_created={0}".format(label))
        except Exception as exc:
            failed.append(label)
            write_line("design_point_failed={0}: {1}".format(label, repr(exc)))

    try:
        Parameters.SetDesignPointsOutOfDate()
        write_line("set_design_points_out_of_date=OK")
    except Exception as exc:
        write_line("set_design_points_out_of_date=WARNING " + repr(exc))

    if payload.get("updateBaseDesignPoint"):
        try:
            UpdateAllDesignPoints(DesignPoints=[base_dp])
            write_line("base_design_point_update=OK")
        except Exception as exc:
            failed.append("base_update")
            write_line("base_design_point_update=FAILED " + repr(exc))

    if not os.path.isdir(TARGET_ROOT):
        os.makedirs(TARGET_ROOT)
    Save(FilePath=TARGET_PROJECT, Overwrite=True)
    write_line("save_target=OK")

    write_candidate_csv(payload["candidates"], inventory)
    write_operator_readme(payload["candidates"], inventory)
    write_line("candidate_csv=" + CANDIDATE_CSV)
    write_line("operator_readme=" + OPERATOR_MD)
    write_line("created_labels=" + ", ".join(created))
    write_line("failed_labels=" + ", ".join(failed))
    write_line("status=ok")
    mark("journal-finished-ok")
except Exception:
    write_line("status=error")
    write_line(traceback.format_exc())
    mark("journal-error")
    raise
'@

`$payloadForJournal = (`$payloadJson -replace '\\', '\\' -replace '"""', '\"\"\"')
`$journalText = `$journalText.Replace('__REPORT__', (`$report -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__STATUS__', (`$status -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__CANDIDATE_CSV__', (`$candidateCsv -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__OPERATOR_MD__', (`$operatorMd -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__SOURCE_PROJECT__', (`$p.sourceProjectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__OPEN_PROJECT__', (`$openProjectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__TARGET_PROJECT__', (`$p.targetProjectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__TARGET_ROOT__', (`$p.targetProjectRoot -replace '\\', '/'))
`$journalText = `$journalText.Replace('__PAYLOAD_JSON__', `$payloadForJournal)
`$journalText | Set-Content -LiteralPath `$journal -Encoding UTF8

`$start = Get-Date
`$proc = Start-Process -FilePath `$p.runWb2Exe -ArgumentList @('-B', '-R', `$journal) -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr -PassThru -WindowStyle Hidden
`$completed = `$proc.WaitForExit([Math]::Max(60, [int]`$p.timeoutSec) * 1000)
if (-not `$completed) {
  Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  'timeout' | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'timeout.txt') -Encoding ASCII
}
`$proc.Refresh()
`$summary = [ordered]@{
  runId = '$RunId'
  remoteRunDir = `$p.remoteRunDir
  sourceProjectPath = `$p.sourceProjectPath
  openProjectPath = `$openProjectPath
  targetProjectPath = `$p.targetProjectPath
  completed = `$completed
  exitCode = if (`$completed) { `$proc.ExitCode } else { `$null }
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  report = if (Test-Path -LiteralPath `$report) { [string](Get-Content -LiteralPath `$report -Raw) } else { "" }
  status = if (Test-Path -LiteralPath `$status) { [string](Get-Content -LiteralPath `$status -Raw) } else { "" }
  targetProjectExists = Test-Path -LiteralPath `$p.targetProjectPath
  candidateCsvExists = Test-Path -LiteralPath `$candidateCsv
  operatorReadmeExists = Test-Path -LiteralPath `$operatorMd
  stdoutLength = if (Test-Path -LiteralPath `$stdout) { (Get-Item -LiteralPath `$stdout).Length } else { `$null }
  stderr = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -LiteralPath `$stderr -Raw) } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_workbench_doe_template.ps1" | Out-Null

foreach ($name in @(
  "summary.json",
  "caeses44_workbench_doe_template.wbjn",
  "caeses44_workbench_doe_template_report.txt",
  "caeses44_15x23p_doe_candidates.csv",
  "CAESES44_15X23P_DOE_SCREENING_README.md",
  "status.txt",
  "runwb2.stdout.txt",
  "runwb2.stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) {
  Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
} else {
  $null
}

if ($PassThru) {
  return [pscustomobject]@{
    LocalRunDir = $localRunDir
    Summary = $summary
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) {
  $summary | Format-List runId,sourceProjectPath,targetProjectPath,completed,exitCode,durationSec,targetProjectExists,candidateCsvExists,operatorReadmeExists,status
}
