param(
  [string]$SourceProjectPath = "C:\ansys_projects\caeses44_act_bridge_refresh_tip015_20260530_002\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_TIP015.wbpj",
  [string]$TableJsonPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "plans\CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_20260530.json"),
  [string]$TargetProjectRoot = "",
  [string]$TargetProjectName = "CAESES44_PROPELLER_ACT_NOSOLVE_DP_TABLE.wbpj",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 1800,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 300) { throw "TimeoutSec must be at least 300." }
if (-not (Test-Path -LiteralPath $TableJsonPath)) { throw "Table JSON not found: $TableJsonPath" }
if (-not $RunId) {
  $RunId = "caeses44_act_nosolve_dp_table_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}
if ([string]::IsNullOrWhiteSpace($TargetProjectRoot)) {
  $TargetProjectRoot = "C:\ansys_projects\$RunId"
}

$table = Get-Content -Raw -LiteralPath $TableJsonPath | ConvertFrom-Json
if ([string]$table.solverExecution -ne "none") { throw "Refusing to run table with solverExecution=$($table.solverExecution)" }
$expectedRowCount = [int]$table.rowCount
if ($expectedRowCount -lt 3) { throw "Expected at least baseline, one perturbation, and restore rows; found $expectedRowCount" }
if (@($table.designPointRows).Count -ne $expectedRowCount) {
  throw "Design-point row count mismatch: rowCount=$expectedRowCount actual=$(@($table.designPointRows).Count)"
}

$baselineValues = [ordered]@{}
foreach ($item in $table.workbenchParameterMap) {
  $key = ([string]$item.caesesPath).TrimStart("|")
  $baselineValues[$key] = [string]$item.baseline
}

$cases = @()
foreach ($row in $table.designPointRows) {
  if ([string]$row.solverExecution -ne "none") {
    throw "Refusing design point $($row.designPoint) because solverExecution=$($row.solverExecution)"
  }
  $values = [ordered]@{}
  foreach ($item in $table.workbenchParameterMap) {
    $key = ([string]$item.caesesPath).TrimStart("|")
    $propName = ("{0}_{1}" -f [string]$item.workbenchParameter, [string]$item.name)
    $prop = $row.PSObject.Properties[$propName]
    if ($null -eq $prop) { throw "Design point $($row.designPoint) missing value $propName" }
    $values[$key] = [string]$prop.Value
  }
  $cases += [ordered]@{
    Label = [string]$row.designPoint
    Action = [string]$row.action
    ParameterUnderTest = [string]$row.parameterUnderTest
    Perturbation = [string]$row.perturbation
    Note = [string]$row.note
    Values = $values
  }
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_act_nosolve_dp_table"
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
  expectedRowCount = $expectedRowCount
  baselineValues = $baselineValues
  cases = $cases
  expectedParameterMap = $table.workbenchParameterMap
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

`$preflightPath = Join-Path `$p.remoteRunDir 'preflight_summary.json'
`$caesesProcesses = @(Get-Process -Name 'CAESES*' -ErrorAction SilentlyContinue)
`$workbenchProcesses = @(Get-Process -Name 'AnsysWBU','RunWB2','Workbench' -ErrorAction SilentlyContinue)
`$sourceRoot = Split-Path -Parent `$p.sourceProjectPath
`$sourceStem = [IO.Path]::GetFileNameWithoutExtension([string]`$p.sourceProjectPath)
`$sourceFiles = Join-Path `$sourceRoot (`$sourceStem + '_files')
`$sourceLock = Join-Path `$sourceFiles '.lock'
`$preflight = [ordered]@{
  runId = '$RunId'
  sourceProjectPath = `$p.sourceProjectPath
  sourceFiles = `$sourceFiles
  sourceProjectExists = Test-Path -LiteralPath `$p.sourceProjectPath
  sourceFilesExists = Test-Path -LiteralPath `$sourceFiles
  sourceLockExists = Test-Path -LiteralPath `$sourceLock
  caesesProcessCount = `$caesesProcesses.Count
  workbenchProcessCount = `$workbenchProcesses.Count
  willLaunchRunWb2 = `$caesesProcesses.Count -eq 0
  preflightStatus = if (`$caesesProcesses.Count -eq 0) { 'PREFLIGHT_PASS' } else { 'PREFLIGHT_BLOCKED_CAESES_OPEN' }
}
`$preflight | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$preflightPath -Encoding ASCII
if (`$caesesProcesses.Count -gt 0) {
  `$summary = [ordered]@{
    runId = '$RunId'
    status = 'ACT_NOSOLVE_DP_TABLE_BLOCKED_CAESES_OPEN'
    completed = `$false
    exitCode = `$null
    remoteRunDir = `$p.remoteRunDir
    targetProjectPath = `$p.targetProjectPath
    preflight = `$preflight
  }
  `$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
  return
}
if (-not (Test-Path -LiteralPath `$sourceFiles)) { throw "Source project files folder not found: `$sourceFiles" }

New-Item -ItemType Directory -Force -Path `$p.targetProjectRoot | Out-Null
`$targetStem = [IO.Path]::GetFileNameWithoutExtension([string]`$p.targetProjectPath)
`$targetFiles = Join-Path `$p.targetProjectRoot (`$targetStem + '_files')
Copy-Item -LiteralPath `$p.sourceProjectPath -Destination `$p.targetProjectPath -Force
New-Item -ItemType Directory -Force -Path `$targetFiles | Out-Null
Get-ChildItem -LiteralPath `$sourceFiles -Force | Where-Object { `$_.Name -ne '.lock' } | ForEach-Object {
  Copy-Item -LiteralPath `$_.FullName -Destination `$targetFiles -Recurse -Force
}
`$targetLock = Join-Path `$targetFiles '.lock'
if (Test-Path -LiteralPath `$targetLock) { Remove-Item -LiteralPath `$targetLock -Force }

`$journal = Join-Path `$p.remoteRunDir 'caeses44_act_nosolve_dp_table.wbjn'
`$report = Join-Path `$p.remoteRunDir 'caeses44_act_nosolve_dp_table_report.txt'
`$csv = Join-Path `$p.remoteRunDir 'caeses44_act_nosolve_dp_table_results.csv'
`$manifest = Join-Path `$p.remoteRunDir 'caeses44_act_nosolve_dp_table_manifest.json'
`$readbackCsv = Join-Path `$p.remoteRunDir 'parameter_inventory.csv'
`$status = Join-Path `$p.remoteRunDir 'status.txt'
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'
foreach (`$old in @(`$report, `$csv, `$manifest, `$readbackCsv, `$status, `$stdout, `$stderr)) {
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
READBACK_CSV_PATH = r"__READBACK_CSV__"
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

def clean_label(label):
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in str(label))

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

def max_expected_parameter_index(expected_map):
    max_index = 10
    for item in expected_map:
        token = str(item.get("workbenchParameter", ""))
        if token.startswith("P"):
            try:
                max_index = max(max_index, int(token[1:]))
            except Exception:
                pass
    return max_index

def parameter_inventory(expected_map):
    rows = []
    mapping = {}
    for index in range(1, max_expected_parameter_index(expected_map) + 1):
        entity = "/Parameters/Parameter:P" + str(index)
        try:
            parameter = GetDataEntity(entity)
        except Exception:
            continue
        display = str(safe_get(parameter, "DisplayText", ""))
        key = display.replace("CAESES :", "", 1) if display.startswith("CAESES :") else display
        row = {
            "workbenchParameter": "P" + str(index),
            "entity": entity,
            "key": key,
            "display": display,
            "expression": str(safe_get(parameter, "Expression", "")),
            "value": str(safe_get(parameter, "Value", "")),
        }
        rows.append(row)
        mapping[key] = parameter
        write_line("parameter_inventory={0},{1},{2},{3},{4}".format(entity, key, display, row["expression"], row["value"]))
    return mapping, rows

def numeric_equal(actual, expected):
    try:
        return abs(float(str(actual)) - float(str(expected))) <= 1.0e-10
    except Exception:
        return str(actual).strip() == str(expected).strip()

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

def write_inventory_csv(path, rows, expected_map):
    expected_by_key = {}
    for item in expected_map:
        key = str(item["caesesPath"]).lstrip("|")
        expected_by_key[key] = str(item["baseline"])
    with open(path, "w") as fh:
        fh.write("workbenchParameter,entity,key,display,expression,value,expected,matchesExpected\n")
        for row in rows:
            expected = expected_by_key.get(row["key"], "")
            matches = str(numeric_equal(row["expression"], expected)) if expected else ""
            values = [
                row["workbenchParameter"],
                row["entity"],
                row["key"],
                row["display"],
                row["expression"],
                row["value"],
                expected,
                matches,
            ]
            fh.write(",".join(['"' + str(value).replace('"', '""') + '"' for value in values]) + "\n")

def assert_expected_readback(inventory, expected_map):
    by_key = {row["key"]: row for row in inventory}
    missing = []
    mismatches = []
    legacy_tip = False
    for item in expected_map:
        key = str(item["caesesPath"]).lstrip("|")
        expected = str(item["baseline"])
        row = by_key.get(key)
        if row is None:
            missing.append(key)
            continue
        if not numeric_equal(row["expression"], expected):
            mismatches.append({"key": key, "actual": row["expression"], "expected": expected})
        if key == "02_solid|tip|TIP_PARAMETER" and numeric_equal(row["expression"], "0.05"):
            legacy_tip = True
    if missing or mismatches or legacy_tip:
        raise Exception("Readback failed before DP table. missing={0} mismatches={1} legacy_tip={2}".format(missing, mismatches, legacy_tip))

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
    geo_dir = os.path.dirname(geo_path) if geo_path else ""
    geo_name = os.path.basename(geo_path) if geo_path else ""
    prefix = clean_label(label)
    geometry_copy = copy_if_exists(geo_path, prefix + "_" + geo_name) if geo_name else ""
    prop_sat_copy = copy_if_exists(os.path.join(geo_dir, "propeller_final.sat"), prefix + "_propeller_final.sat")
    prop_step_copy = copy_if_exists(os.path.join(geo_dir, "propeller_final.step"), prefix + "_propeller_final.step")
    gearcase_sat_copy = copy_if_exists(os.path.join(geo_dir, "gearcase_final.sat"), prefix + "_gearcase_final.sat")
    gearcase_step_copy = copy_if_exists(os.path.join(geo_dir, "gearcase_final.step"), prefix + "_gearcase_final.step")
    fsc_copy = copy_if_exists(os.path.join(active_dir, "input.fsc"), prefix + "_input.fsc")
    debug_copy = copy_if_exists(os.path.join(active_dir, "codex_caeses_act_debug.log"), prefix + "_codex_caeses_act_debug.log")
    exists = bool(geo_path and os.path.exists(geo_path))
    row = {
        "label": label,
        "geo_path": geo_path,
        "geometry_file_path": geometry_file_path,
        "geometry_copy": geometry_copy,
        "sat_copy": geometry_copy,
        "propeller_sat_copy": prop_sat_copy,
        "propeller_step_copy": prop_step_copy,
        "gearcase_sat_copy": gearcase_sat_copy,
        "gearcase_step_copy": gearcase_step_copy,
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
    Open(FilePath=PROJECT_PATH)
    write_line("open_project=OK")
    system1 = find_caeses_system()
    component = system1.GetComponent(Name="id_geom_task3")
    container = system1.GetContainer(ComponentName="id_geom_task3")
    act_object = GetDataEntity("/id_geom_task3/ACTObject:ACTObject")
    mapping, inventory = parameter_inventory(payload["expectedParameterMap"])
    write_line("before_write_inventory_csv")
    write_inventory_csv(READBACK_CSV_PATH, inventory, payload["expectedParameterMap"])
    write_line("after_write_inventory_csv")
    write_line("before_assert_expected_readback")
    assert_expected_readback(inventory, payload["expectedParameterMap"])
    write_line("initial_readback=PASS")
    rows = []
    manifest = {
        "projectPath": PROJECT_PATH,
        "runDir": RUN_DIR,
        "parameterInventory": inventory,
        "cases": [],
        "solverExecution": "none",
        "meshExecution": "none",
        "designXplorerExecution": "none",
        "rsoExecution": "none",
    }
    cases = payload["cases"]
    write_line("case_count=" + str(len(cases)))
    for case in cases:
        label = str(case["Label"])
        values = object_to_dict(case["Values"])
        set_case_values(mapping, values, label)
        row = update_geometry(system1, component, container, act_object, label)
        row["action"] = str(case.get("Action", ""))
        row["parameterUnderTest"] = str(case.get("ParameterUnderTest", ""))
        row["perturbation"] = str(case.get("Perturbation", ""))
        row["note"] = str(case.get("Note", ""))
        for key in sorted(values.keys()):
            row[key] = values[key]
        rows.append(row)
        manifest["cases"].append(row)
    Save(FilePath=PROJECT_PATH, Overwrite=True)
    write_line("final_save=OK")
    fieldnames = [
        "label", "action", "parameterUnderTest", "perturbation", "note", "exists", "bytes", "sha256",
        "geo_path", "geometry_file_path", "sat_copy", "propeller_step_copy",
        "gearcase_sat_copy", "gearcase_step_copy", "fsc_copy", "debug_copy",
    ]
    for item in payload["expectedParameterMap"]:
        key = str(item["caesesPath"]).lstrip("|")
        if key not in fieldnames:
            fieldnames.append(key)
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
`$journalText = `$journalText.Replace('__READBACK_CSV__', (`$readbackCsv -replace '\\', '\\'))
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
`$manifestObj = if (Test-Path -LiteralPath `$manifest) { Get-Content -Raw -LiteralPath `$manifest | ConvertFrom-Json } else { `$null }
`$caseCount = if (`$manifestObj -and `$manifestObj.cases) { @(`$manifestObj.cases).Count } else { 0 }
`$allCasesExist = if (`$manifestObj -and `$manifestObj.cases) { -not (@(`$manifestObj.cases) | Where-Object { `$_.exists -ne 'True' }) } else { `$false }
`$allSidecarsExist = if (`$manifestObj -and `$manifestObj.cases) { -not (@(`$manifestObj.cases) | Where-Object { -not `$_.propeller_step_copy -or -not `$_.gearcase_sat_copy -or -not `$_.gearcase_step_copy }) } else { `$false }
`$summaryStatus = if (-not `$completed) { 'ACT_NOSOLVE_DP_TABLE_TIMEOUT' } elseif (`$manifestObj -and `$caseCount -eq [int]`$p.expectedRowCount -and `$allCasesExist -and `$allSidecarsExist) { 'ACT_NOSOLVE_DP_TABLE_PASS' } else { 'ACT_NOSOLVE_DP_TABLE_FAIL' }
`$summary = [ordered]@{
  runId = '$RunId'
  status = `$summaryStatus
  remoteRunDir = `$p.remoteRunDir
  sourceProjectPath = `$p.sourceProjectPath
  targetProjectPath = `$p.targetProjectPath
  targetFiles = `$targetFiles
  completed = `$completed
  exitCode = if (`$completed) { `$proc.ExitCode } else { `$null }
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  preflight = `$preflight
  caseCount = `$caseCount
  allCasesExist = `$allCasesExist
  allSidecarsExist = `$allSidecarsExist
  report = if (Test-Path -LiteralPath `$report) { [string](Get-Content -LiteralPath `$report -Raw) } else { "" }
  statusText = if (Test-Path -LiteralPath `$status) { [string](Get-Content -LiteralPath `$status -Raw) } else { "" }
  csvExists = Test-Path -LiteralPath `$csv
  manifestExists = Test-Path -LiteralPath `$manifest
  readbackCsvExists = Test-Path -LiteralPath `$readbackCsv
  stdoutLength = if (Test-Path -LiteralPath `$stdout) { (Get-Item -LiteralPath `$stdout).Length } else { `$null }
  stderr = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -LiteralPath `$stderr -Raw) } else { "" }
}
`$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_act_nosolve_dp_table.ps1" | Out-Null

foreach ($name in @(
  "summary.json",
  "preflight_summary.json",
  "caeses44_act_nosolve_dp_table.wbjn",
  "caeses44_act_nosolve_dp_table_report.txt",
  "caeses44_act_nosolve_dp_table_results.csv",
  "caeses44_act_nosolve_dp_table_manifest.json",
  "parameter_inventory.csv",
  "status.txt",
  "runwb2.stdout.txt",
  "runwb2.stderr.txt"
)) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

foreach ($case in $cases) {
  $label = [string]$case.Label
  foreach ($suffix in @("installed_propeller_final.sat", "propeller_final.sat", "propeller_final.step", "gearcase_final.sat", "gearcase_final.step", "input.fsc", "codex_caeses_act_debug.log")) {
    $name = $label + "_" + $suffix
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
  }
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
  $summary | Format-List runId,status,targetProjectPath,completed,exitCode,durationSec,caseCount,allCasesExist,allSidecarsExist
}
