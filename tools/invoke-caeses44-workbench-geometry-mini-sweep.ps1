param(
  [string]$SourceProjectPath = "C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj",
  [string]$TargetProjectRoot = "",
  [string]$TargetProjectName = "CAESES44_PROPELLER_NATIVE_GEOM_SWEEP.wbpj",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 1800,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 300) { throw "TimeoutSec must be at least 300." }
if (-not $RunId) {
  $RunId = "caeses44_native_geometry_mini_sweep_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}
if ([string]::IsNullOrWhiteSpace($TargetProjectRoot)) {
  $TargetProjectRoot = "C:\ansys_projects\$RunId"
}

$baselineValues = [ordered]@{
  "00_parameters|CHORD_AT_HUB" = "0.32"
  "00_parameters|PITCH_DELTA" = "0.47855286751601"
  "00_parameters|SKEW_TIP" = "0.30"
  "00_parameters|RAKE_TIP" = "0.15"
}

$cases = @(
  [ordered]@{ Label = "baseline"; Values = [ordered]@{}; Note = "Baseline restored native 15x23P geometry." },
  [ordered]@{ Label = "pitch_low"; Values = [ordered]@{ "00_parameters|PITCH_DELTA" = "0.45855" }; Note = "Lower 0.7R pitch delta within initial ACT bounds." },
  [ordered]@{ Label = "pitch_high"; Values = [ordered]@{ "00_parameters|PITCH_DELTA" = "0.49855" }; Note = "Higher 0.7R pitch delta within initial ACT bounds." },
  [ordered]@{ Label = "skew_low"; Values = [ordered]@{ "00_parameters|SKEW_TIP" = "0.25" }; Note = "Reduced swept-back blade skew for geometry sensitivity." },
  [ordered]@{ Label = "skew_high"; Values = [ordered]@{ "00_parameters|SKEW_TIP" = "0.35" }; Note = "Increased swept-back blade skew for geometry sensitivity." },
  [ordered]@{ Label = "rake_low"; Values = [ordered]@{ "00_parameters|RAKE_TIP" = "0.12" }; Note = "Reduced tip rake within initial ACT bounds." },
  [ordered]@{ Label = "rake_high"; Values = [ordered]@{ "00_parameters|RAKE_TIP" = "0.18" }; Note = "Increased tip rake, matching the proved single-parameter RAKE_TIP update." },
  [ordered]@{ Label = "chord_hub_low"; Values = [ordered]@{ "00_parameters|CHORD_AT_HUB" = "0.30" }; Note = "Reduced hub chord, conservative topology check." },
  [ordered]@{ Label = "chord_hub_high"; Values = [ordered]@{ "00_parameters|CHORD_AT_HUB" = "0.34" }; Note = "Increased hub chord, conservative topology check." }
)

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_workbench_geometry_mini_sweep"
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
  baselineValues = $baselineValues
  cases = $cases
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
if (Test-Path -LiteralPath `$p.targetProjectRoot) { throw "Target project root already exists: `$(`$p.targetProjectRoot)" }
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path `$p.targetProjectRoot | Out-Null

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
if (Test-Path -LiteralPath `$targetLock) { Remove-Item -LiteralPath `$targetLock -Force }

`$journal = Join-Path `$p.remoteRunDir 'caeses44_workbench_geometry_mini_sweep.wbjn'
`$report = Join-Path `$p.remoteRunDir 'caeses44_workbench_geometry_mini_sweep_report.txt'
`$csv = Join-Path `$p.remoteRunDir 'caeses44_workbench_geometry_mini_sweep_results.csv'
`$manifest = Join-Path `$p.remoteRunDir 'caeses44_workbench_geometry_mini_sweep_manifest.json'
`$status = Join-Path `$p.remoteRunDir 'status.txt'
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'
foreach (`$old in @(`$report, `$csv, `$manifest, `$status, `$stdout, `$stderr)) {
  Remove-Item -LiteralPath `$old -Force -ErrorAction SilentlyContinue
}

`$journalText = @'
# encoding: utf-8
SetScriptVersion(Version="25.2.170")
import csv, hashlib, json, os, shutil, traceback

REPORT = r"__REPORT__"
STATUS = r"__STATUS__"
CSV_PATH = r"__CSV__"
MANIFEST_PATH = r"__MANIFEST__"
PROJECT_PATH = r"__PROJECT__"
RUN_DIR = r"__RUN_DIR__"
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

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def copy_if_exists(src, dst_name):
    if src and os.path.exists(src):
        dst = os.path.join(RUN_DIR, dst_name)
        shutil.copy2(src, dst)
        return dst
    return ""

def find_caeses_system():
    systems = list(GetAllSystems())
    names = []
    for sys in systems:
        names.append(str(safe_get(sys, "Name", sys)))
        try:
            sys.GetComponent(Name="id_geom_task3")
            write_line("selected_system=" + str(safe_get(sys, "Name", sys)))
            write_line("all_systems=" + ",".join(names))
            return sys
        except Exception:
            pass
    write_line("all_systems=" + ",".join(names))
    raise Exception("No system with component id_geom_task3 found")

def parameter_map():
    mapping = {}
    inventory = []
    for index in range(1, 11):
        entity = "/Parameters/Parameter:P" + str(index)
        try:
            parameter = GetDataEntity(entity)
        except Exception:
            continue
        display = str(safe_get(parameter, "DisplayText", ""))
        key = display.replace("CAESES :", "", 1) if display.startswith("CAESES :") else display
        mapping[key] = parameter
        inventory.append({
            "entity": entity,
            "key": key,
            "display": display,
            "expression": str(safe_get(parameter, "Expression", "")),
            "value": str(safe_get(parameter, "Value", "")),
        })
        write_line("parameter_inventory={0},{1},{2},{3},{4}".format(entity, key, display, str(safe_get(parameter, "Expression", "")), str(safe_get(parameter, "Value", ""))))
    return mapping, inventory

def object_to_dict(obj):
    if hasattr(obj, "items"):
        result = {}
        for key, value in obj.items():
            result[str(key)] = str(value)
        return result
    result = {}
    for prop in obj.PSObject.Properties:
        result[str(prop.Name)] = str(prop.Value)
    return result

def merged_values(payload, case):
    values = object_to_dict(payload["baselineValues"])
    case_values = object_to_dict(case["Values"])
    for key, value in case_values.items():
        values[key] = value
    return values

def set_case_values(mapping, values, label):
    missing = []
    for key, expression in values.items():
        parameter = mapping.get(key)
        if parameter is None:
            missing.append(key)
            continue
        write_line("case_parameter_about_to_set={0},{1},{2}".format(label, key, str(expression)))
        parameter.Expression = str(expression)
        write_line("case_parameter_set={0},{1},{2},{3}".format(label, key, str(expression), str(safe_get(parameter, "Value", ""))))
    if missing:
        raise Exception("Missing Workbench CAESES parameters for " + label + ": " + ", ".join(missing))

def update_geometry(system1, component, container, act_object, label):
    component.Update(AllDependencies=True)
    geo_path = str(safe_get(act_object, "caeses_geo_location", ""))
    geometry1 = system1.GetContainer(ComponentName="Geometry")
    geometry1.SetFile(geo_path)
    geometry1.Refresh()
    geometry1.Update()
    try:
        props = geometry1.GetGeometryProperties()
        geometry_file_path = str(props.GeometryFilePath)
    except Exception as exc:
        geometry_file_path = "ERR " + repr(exc)
    active_dir = container.GetActiveDirectory()
    sat_copy = copy_if_exists(geo_path, label + "_propeller_final.sat")
    fsc_copy = copy_if_exists(os.path.join(active_dir, "input.fsc"), label + "_input.fsc")
    debug_copy = copy_if_exists(os.path.join(active_dir, "codex_caeses_act_debug.log"), label + "_codex_caeses_act_debug.log")
    exists = bool(geo_path and os.path.exists(geo_path))
    row = {
        "label": label,
        "geo_path": geo_path,
        "geometry_file_path": geometry_file_path,
        "sat_copy": sat_copy,
        "fsc_copy": fsc_copy,
        "debug_copy": debug_copy,
        "exists": str(exists),
        "bytes": str(os.path.getsize(geo_path) if exists else 0),
        "sha256": sha256(geo_path) if exists else "",
    }
    write_line("case_result={0},exists={1},bytes={2},sha256={3}".format(label, row["exists"], row["bytes"], row["sha256"]))
    return row

try:
    mark("journal-started")
    payload = json.loads(PAYLOAD_JSON)
    write_line("status=started")
    write_line("PROJECT_PATH=" + PROJECT_PATH)
    write_line("RUN_DIR=" + RUN_DIR)
    Open(FilePath=PROJECT_PATH)
    write_line("open_project=OK")
    system1 = find_caeses_system()
    component = system1.GetComponent(Name="id_geom_task3")
    container = system1.GetContainer(ComponentName="id_geom_task3")
    act_object = GetDataEntity("/id_geom_task3/ACTObject:ACTObject")
    mapping, inventory = parameter_map()
    write_line("parameter_map_complete=True")
    write_line("payload_keys=" + ",".join([str(key) for key in payload.keys()]))
    write_line("case_count=" + str(len(payload.get("cases", []))))
    rows = []
    manifest = {
        "projectPath": PROJECT_PATH,
        "runDir": RUN_DIR,
        "parameterInventory": inventory,
        "cases": [],
    }
    for case in payload["cases"]:
        label = str(case["Label"])
        note = str(case["Note"])
        values = merged_values(payload, case)
        set_case_values(mapping, values, label)
        row = update_geometry(system1, component, container, act_object, label)
        row["note"] = note
        for key in sorted(values.keys()):
            row[key] = values[key]
        rows.append(row)
        manifest["cases"].append(row)

    baseline_values = object_to_dict(payload["baselineValues"])
    set_case_values(mapping, baseline_values, "final_restore")
    restore = update_geometry(system1, component, container, act_object, "final_restore")
    manifest["finalRestore"] = restore
    Save(FilePath=PROJECT_PATH, Overwrite=True)
    write_line("final_save=OK")

    fieldnames = [
        "label", "note", "exists", "bytes", "sha256", "geo_path", "geometry_file_path", "sat_copy", "fsc_copy",
        "00_parameters|PITCH_DELTA", "00_parameters|SKEW_TIP", "00_parameters|RAKE_TIP", "00_parameters|CHORD_AT_HUB",
        "00_parameters|CAMBER_VALUE", "00_parameters|RADIUS", "00_parameters|NOB", "00_parameters|RADIUS_HUB_NORMALIZED",
        "02_solid|tip|TIP_PARAMETER", "00_parameters|TIP_SMOOTHING",
    ]
    with open(CSV_PATH, "w") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with open(MANIFEST_PATH, "w") as fh:
        fh.write(json.dumps(manifest, indent=2, sort_keys=True))
    write_line("csv=" + CSV_PATH)
    write_line("manifest=" + MANIFEST_PATH)
    write_line("status=ok")
    mark("journal-finished-ok")
except BaseException:
    write_line("status=error")
    write_line(traceback.format_exc())
    mark("journal-error")
    raise
'@

`$payloadForJournal = (`$payloadJson -replace '\\', '\\' -replace '"""', '\"\"\"')
`$journalText = `$journalText.Replace('__REPORT__', (`$report -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__STATUS__', (`$status -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__CSV__', (`$csv -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__MANIFEST__', (`$manifest -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__PROJECT__', (`$p.targetProjectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__RUN_DIR__', (`$p.remoteRunDir -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__PAYLOAD_JSON__', `$payloadForJournal)
`$journalText | Set-Content -LiteralPath `$journal -Encoding UTF8

`$start = Get-Date
`$proc = Start-Process -FilePath `$p.runWb2Exe -ArgumentList @('-B', '-R', `$journal) -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr -PassThru -WindowStyle Hidden
`$completed = `$proc.WaitForExit([Math]::Max(300, [int]`$p.timeoutSec) * 1000)
if (-not `$completed) {
  Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  'timeout' | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'timeout.txt') -Encoding ASCII
}
`$proc.Refresh()
`$summary = [ordered]@{
  runId = '$RunId'
  remoteRunDir = `$p.remoteRunDir
  sourceProjectPath = `$p.sourceProjectPath
  targetProjectPath = `$p.targetProjectPath
  targetFiles = `$targetFiles
  completed = `$completed
  exitCode = if (`$completed) { `$proc.ExitCode } else { `$null }
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  report = if (Test-Path -LiteralPath `$report) { [string](Get-Content -LiteralPath `$report -Raw) } else { "" }
  status = if (Test-Path -LiteralPath `$status) { [string](Get-Content -LiteralPath `$status -Raw) } else { "" }
  targetProjectExists = Test-Path -LiteralPath `$p.targetProjectPath
  csvExists = Test-Path -LiteralPath `$csv
  manifestExists = Test-Path -LiteralPath `$manifest
  stdoutLength = if (Test-Path -LiteralPath `$stdout) { (Get-Item -LiteralPath `$stdout).Length } else { `$null }
  stderr = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -LiteralPath `$stderr -Raw) } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_workbench_geometry_mini_sweep.ps1" | Out-Null

foreach ($name in @(
  "summary.json",
  "caeses44_workbench_geometry_mini_sweep.wbjn",
  "caeses44_workbench_geometry_mini_sweep_report.txt",
  "caeses44_workbench_geometry_mini_sweep_results.csv",
  "caeses44_workbench_geometry_mini_sweep_manifest.json",
  "status.txt",
  "runwb2.stdout.txt",
  "runwb2.stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

foreach ($case in $cases) {
  $label = [string]$case.Label
  foreach ($suffix in @("propeller_final.sat", "input.fsc", "codex_caeses_act_debug.log")) {
    $name = $label + "_" + $suffix
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
  }
}
foreach ($suffix in @("propeller_final.sat", "input.fsc", "codex_caeses_act_debug.log")) {
  $name = "final_restore_" + $suffix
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
  $summary | Format-List runId,targetProjectPath,completed,exitCode,durationSec,targetProjectExists,csvExists,manifestExists,status
}
