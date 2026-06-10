param(
  [string]$SourceProjectPath = "C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj",
  [string]$TargetProjectRoot = "",
  [string]$TargetProjectName = "CAESES44_PROPELLER_ACT_NOSOLVE_READBACK.wbpj",
  [string]$ExpectedTableJsonPath = "",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 900,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 120) { throw "TimeoutSec must be at least 120." }
if (-not $RunId) {
  $RunId = "caeses44_act_nosolve_readback_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}
if ([string]::IsNullOrWhiteSpace($TargetProjectRoot)) {
  $TargetProjectRoot = "C:\ansys_projects\$RunId"
}

$defaultExpectedParameters = @(
  [ordered]@{ WorkbenchParameter = "P1"; Key = "00_parameters|RADIUS"; Name = "RADIUS"; Expected = "190.5" },
  [ordered]@{ WorkbenchParameter = "P2"; Key = "00_parameters|NOB"; Name = "NOB"; Expected = "3" },
  [ordered]@{ WorkbenchParameter = "P3"; Key = "00_parameters|RADIUS_HUB_NORMALIZED"; Name = "RADIUS_HUB_NORMALIZED"; Expected = "0.3" },
  [ordered]@{ WorkbenchParameter = "P4"; Key = "02_solid|tip|TIP_PARAMETER"; Name = "TIP_PARAMETER"; Expected = "0.15" },
  [ordered]@{ WorkbenchParameter = "P5"; Key = "00_parameters|CAMBER_VALUE"; Name = "CAMBER_VALUE"; Expected = "0.03" },
  [ordered]@{ WorkbenchParameter = "P6"; Key = "00_parameters|CHORD_AT_HUB"; Name = "CHORD_AT_HUB"; Expected = "0.32" },
  [ordered]@{ WorkbenchParameter = "P7"; Key = "00_parameters|PITCH_DELTA"; Name = "PITCH_DELTA"; Expected = "0.47855286751601" },
  [ordered]@{ WorkbenchParameter = "P8"; Key = "00_parameters|SKEW_TIP"; Name = "SKEW_TIP"; Expected = "0.3" },
  [ordered]@{ WorkbenchParameter = "P9"; Key = "00_parameters|RAKE_TIP"; Name = "RAKE_TIP"; Expected = "0.15" },
  [ordered]@{ WorkbenchParameter = "P10"; Key = "00_parameters|TIP_SMOOTHING"; Name = "TIP_SMOOTHING"; Expected = "0.15" }
)
$expectedParameters = $defaultExpectedParameters
$expectedMapSource = "default_p1_p10_tip015"
if (-not [string]::IsNullOrWhiteSpace($ExpectedTableJsonPath)) {
  if (-not (Test-Path -LiteralPath $ExpectedTableJsonPath)) {
    throw "Expected table JSON not found: $ExpectedTableJsonPath"
  }
  $expectedTable = Get-Content -Raw -LiteralPath $ExpectedTableJsonPath | ConvertFrom-Json
  if (-not $expectedTable.workbenchParameterMap) {
    throw "Expected table JSON missing workbenchParameterMap: $ExpectedTableJsonPath"
  }
  $expectedParameters = @()
  foreach ($item in @($expectedTable.workbenchParameterMap)) {
    $workbenchParameter = [string]$item.workbenchParameter
    $name = [string]$item.name
    $caesesPath = [string]$item.caesesPath
    if ([string]::IsNullOrWhiteSpace($workbenchParameter) -or [string]::IsNullOrWhiteSpace($name) -or [string]::IsNullOrWhiteSpace($caesesPath)) {
      throw "Expected table JSON has an incomplete workbenchParameterMap row: $ExpectedTableJsonPath"
    }
    $expectedParameters += [ordered]@{
      WorkbenchParameter = $workbenchParameter
      Key = $caesesPath.TrimStart([char]'|')
      Name = $name
      Expected = [string]$item.baseline
    }
  }
  $expectedMapSource = $ExpectedTableJsonPath
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_act_nosolve_readback"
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
  expectedMapSource = $expectedMapSource
  expectedTableJsonPath = $ExpectedTableJsonPath
  expectedParameterCount = @($expectedParameters).Count
  expectedParameters = $expectedParameters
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

`$preflightSummaryPath = Join-Path `$p.remoteRunDir 'preflight_summary.json'
`$caesesProcesses = @(Get-Process -Name 'CAESES*' -ErrorAction SilentlyContinue)
`$workbenchProcesses = @(Get-Process -Name 'AnsysWBU','RunWB2','Workbench' -ErrorAction SilentlyContinue)
`$sourceRoot = Split-Path -Parent `$p.sourceProjectPath
`$sourceStem = [IO.Path]::GetFileNameWithoutExtension([string]`$p.sourceProjectPath)
`$sourceFiles = Join-Path `$sourceRoot (`$sourceStem + '_files')
`$sourceLock = Join-Path `$sourceFiles '.lock'
`$preflight = [ordered]@{
  runId = '$RunId'
  sourceProjectPath = `$p.sourceProjectPath
  expectedMapSource = `$p.expectedMapSource
  expectedParameterCount = `$p.expectedParameterCount
  sourceFiles = `$sourceFiles
  sourceProjectExists = Test-Path -LiteralPath `$p.sourceProjectPath
  sourceFilesExists = Test-Path -LiteralPath `$sourceFiles
  sourceLockExists = Test-Path -LiteralPath `$sourceLock
  caesesProcessCount = `$caesesProcesses.Count
  workbenchProcessCount = `$workbenchProcesses.Count
  willLaunchRunWb2 = `$caesesProcesses.Count -eq 0
  preflightStatus = if (`$caesesProcesses.Count -eq 0) { 'PREFLIGHT_PASS' } else { 'PREFLIGHT_BLOCKED_CAESES_OPEN' }
}
`$preflight | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$preflightSummaryPath -Encoding ASCII
if (`$caesesProcesses.Count -gt 0) {
  `$summary = [ordered]@{
    runId = '$RunId'
    status = 'ACT_NOSOLVE_READBACK_BLOCKED_CAESES_OPEN'
    completed = `$false
    exitCode = `$null
    remoteRunDir = `$p.remoteRunDir
    targetProjectPath = `$p.targetProjectPath
    expectedMapSource = `$p.expectedMapSource
    expectedParameterCount = `$p.expectedParameterCount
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

`$journal = Join-Path `$p.remoteRunDir 'caeses44_act_nosolve_readback.wbjn'
`$report = Join-Path `$p.remoteRunDir 'caeses44_act_nosolve_readback_report.txt'
`$status = Join-Path `$p.remoteRunDir 'status.txt'
`$readbackCsv = Join-Path `$p.remoteRunDir 'parameter_readback.csv'
`$readbackAfterCsv = Join-Path `$p.remoteRunDir 'final_parameter_inventory_after.csv'
`$readbackSummary = Join-Path `$p.remoteRunDir 'readback_summary.json'
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'
foreach (`$old in @(`$report, `$status, `$readbackCsv, `$readbackAfterCsv, `$readbackSummary, `$stdout, `$stderr)) {
  Remove-Item -LiteralPath `$old -Force -ErrorAction SilentlyContinue
}

`$journalText = @'
# encoding: utf-8
SetScriptVersion(Version="25.2.170")
import csv, hashlib, json, math, os, shutil, traceback

REPORT = r"__REPORT__"
STATUS = r"__STATUS__"
CSV_PATH = r"__CSV__"
AFTER_CSV_PATH = r"__AFTER_CSV__"
SUMMARY_PATH = r"__SUMMARY__"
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

def iter_parameters():
    for index in range(1, 80):
        entity = "/Parameters/Parameter:P" + str(index)
        try:
            parameter = GetDataEntity(entity)
        except Exception:
            continue
        yield index, entity, parameter

def normalize_display(display):
    text = str(display)
    if text.startswith("CAESES :"):
        return text.replace("CAESES :", "", 1)
    return text

def parameter_inventory():
    rows = []
    for index, entity, parameter in iter_parameters():
        display = str(safe_get(parameter, "DisplayText", ""))
        rows.append({
            "workbenchParameter": "P" + str(index),
            "entity": entity,
            "displayText": display,
            "key": normalize_display(display),
            "expression": str(safe_get(parameter, "Expression", "")),
            "value": str(safe_get(parameter, "Value", "")),
        })
    return rows

def write_csv(path, rows):
    fields = ["workbenchParameter", "entity", "displayText", "key", "expression", "value", "expected", "matchesExpected", "issue"]
    with open(path, "w") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

def numeric_equal(actual, expected):
    try:
        return abs(float(str(actual)) - float(str(expected))) <= 1.0e-10
    except Exception:
        return str(actual).strip() == str(expected).strip()

def row_by_key(rows):
    result = {}
    for row in rows:
        result[row["key"]] = row
    return result

def set_expected_expressions(expected, rows_by_key):
    for item in expected:
        key = str(item["Key"])
        entity = rows_by_key[key]["entity"]
        parameter = GetDataEntity(entity)
        parameter.Expression = str(item["Expected"])

def update_geometry(system1, component, container, act_object):
    component.Update(AllDependencies=True)
    geo_path = str(safe_get(act_object, "caeses_geo_location", ""))
    geometry1 = system1.GetContainer(ComponentName="Geometry")
    geometry1.SetFile(geo_path)
    geometry1.Refresh()
    geometry1.Update()
    geometry_file_path = ""
    try:
        props = geometry1.GetGeometryProperties()
        geometry_file_path = str(props.GeometryFilePath)
    except Exception as exc:
        geometry_file_path = "ERR " + repr(exc)
    active_dir = container.GetActiveDirectory()
    geo_dir = os.path.dirname(geo_path) if geo_path else ""
    geo_name = os.path.basename(geo_path) if geo_path else ""
    geometry_copy = copy_if_exists(geo_path, "baseline_" + geo_name) if geo_name else ""
    prop_sat_copy = copy_if_exists(os.path.join(geo_dir, "propeller_final.sat"), "baseline_propeller_final.sat")
    prop_step_copy = copy_if_exists(os.path.join(geo_dir, "propeller_final.step"), "baseline_propeller_final.step")
    gearcase_sat_copy = copy_if_exists(os.path.join(geo_dir, "gearcase_final.sat"), "baseline_gearcase_final.sat")
    gearcase_step_copy = copy_if_exists(os.path.join(geo_dir, "gearcase_final.step"), "baseline_gearcase_final.step")
    fsc_copy = copy_if_exists(os.path.join(active_dir, "input.fsc"), "baseline_input.fsc")
    debug_copy = copy_if_exists(os.path.join(active_dir, "codex_caeses_act_debug.log"), "baseline_codex_caeses_act_debug.log")
    exists = bool(geo_path and os.path.exists(geo_path))
    return {
        "geoPath": geo_path,
        "geometryFilePath": geometry_file_path,
        "geometryCopy": geometry_copy,
        "satCopy": geometry_copy,
        "propellerSatCopy": prop_sat_copy,
        "propellerStepCopy": prop_step_copy,
        "gearcaseSatCopy": gearcase_sat_copy,
        "gearcaseStepCopy": gearcase_step_copy,
        "fscCopy": fsc_copy,
        "debugCopy": debug_copy,
        "exists": exists,
        "bytes": os.path.getsize(geo_path) if exists else 0,
        "sha256": sha256(geo_path) if exists else "",
    }

try:
    mark("journal-started")
    payload = json.loads(PAYLOAD_JSON)
    expected = payload["expectedParameters"]
    expected_map_source = payload.get("expectedMapSource", "")
    write_line("status=started")
    write_line("expected_map_source=" + str(expected_map_source))
    write_line("expected_parameter_count=" + str(len(expected)))
    write_line("PROJECT_PATH=" + PROJECT_PATH)
    Open(FilePath=PROJECT_PATH)
    write_line("open_project=OK")
    system1 = find_caeses_system()
    component = system1.GetComponent(Name="id_geom_task3")
    container = system1.GetContainer(ComponentName="id_geom_task3")
    act_object = GetDataEntity("/id_geom_task3/ACTObject:ACTObject")

    inventory = parameter_inventory()
    by_key = row_by_key(inventory)
    readback_rows = []
    mismatches = []
    missing = []
    stale_tip = False
    for item in expected:
        key = str(item["Key"])
        row = dict(by_key.get(key, {}))
        if not row:
            row = {
                "workbenchParameter": str(item["WorkbenchParameter"]),
                "entity": "",
                "displayText": "",
                "key": key,
                "expression": "",
                "value": "",
            }
            row["issue"] = "missing"
            row["matchesExpected"] = "False"
            missing.append(key)
        else:
            row["issue"] = ""
            row["matchesExpected"] = str(numeric_equal(row["expression"], item["Expected"]))
            if row["matchesExpected"] != "True":
                row["issue"] = "expression_mismatch"
                mismatches.append({"key": key, "actual": row["expression"], "expected": str(item["Expected"])})
            if key == "02_solid|tip|TIP_PARAMETER" and numeric_equal(row["expression"], "0.05"):
                stale_tip = True
                row["issue"] = "legacy_tip_parameter_0.05"
        row["expected"] = str(item["Expected"])
        readback_rows.append(row)

    write_csv(CSV_PATH, readback_rows)
    readback_ok = not missing and not mismatches and not stale_tip
    baseline = None
    gate_status = "ACT_NOSOLVE_READBACK_PASS" if readback_ok else "ACT_NOSOLVE_READBACK_FAIL_REFRESH_ACT_BRIDGE"
    if readback_ok:
        set_expected_expressions(expected, by_key)
        baseline = update_geometry(system1, component, container, act_object)
        after_rows = parameter_inventory()
        after_by_key = row_by_key(after_rows)
        after_expected_rows = []
        after_mismatches = []
        for item in expected:
            key = str(item["Key"])
            row = dict(after_by_key.get(key, {}))
            row["expected"] = str(item["Expected"])
            row["matchesExpected"] = str(numeric_equal(row.get("expression", ""), item["Expected"]))
            row["issue"] = "" if row["matchesExpected"] == "True" else "post_restore_mismatch"
            if row["matchesExpected"] != "True":
                after_mismatches.append({"key": key, "actual": row.get("expression", ""), "expected": str(item["Expected"])})
            after_expected_rows.append(row)
        write_csv(AFTER_CSV_PATH, after_expected_rows)
        if after_mismatches or not baseline.get("exists"):
            gate_status = "ACT_NOSOLVE_READBACK_FAIL_REFRESH_ACT_BRIDGE"
        Save(FilePath=PROJECT_PATH, Overwrite=True)
        write_line("final_save=OK")
    else:
        write_csv(AFTER_CSV_PATH, readback_rows)

    summary = {
        "status": gate_status,
        "projectPath": PROJECT_PATH,
        "expectedMapSource": expected_map_source,
        "expectedParameterCount": len(expected),
        "expectedWorkbenchParameters": [str(item.get("WorkbenchParameter", "")) for item in expected],
        "missing": missing,
        "mismatches": mismatches,
        "legacyTipParameter005": stale_tip,
        "baselineGeometry": baseline,
        "solverExecution": "none",
        "meshExecution": "none",
        "designXplorerExecution": "none",
        "rsoExecution": "none",
        "readbackCsv": CSV_PATH,
        "finalInventoryCsv": AFTER_CSV_PATH,
    }
    with open(SUMMARY_PATH, "w") as fh:
        fh.write(json.dumps(summary, indent=2, sort_keys=True))
    write_line("gate_status=" + gate_status)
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
`$journalText = `$journalText.Replace('__CSV__', (`$readbackCsv -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__AFTER_CSV__', (`$readbackAfterCsv -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__SUMMARY__', (`$readbackSummary -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__PROJECT__', (`$p.targetProjectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__RUN_DIR__', (`$p.remoteRunDir -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__PAYLOAD_JSON__', `$payloadForJournal)
`$journalText | Set-Content -LiteralPath `$journal -Encoding UTF8

`$start = Get-Date
`$proc = Start-Process -FilePath `$p.runWb2Exe -ArgumentList @('-B', '-R', `$journal) -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr -PassThru -WindowStyle Hidden
`$completed = `$proc.WaitForExit([Math]::Max(120, [int]`$p.timeoutSec) * 1000)
if (-not `$completed) {
  Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  'timeout' | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'timeout.txt') -Encoding ASCII
}
`$proc.Refresh()
`$readback = if (Test-Path -LiteralPath `$readbackSummary) { Get-Content -Raw -LiteralPath `$readbackSummary | ConvertFrom-Json } else { `$null }
`$summary = [ordered]@{
  runId = '$RunId'
  status = if (`$readback) { `$readback.status } elseif (`$completed) { 'ACT_NOSOLVE_READBACK_NO_SUMMARY' } else { 'ACT_NOSOLVE_READBACK_TIMEOUT' }
  remoteRunDir = `$p.remoteRunDir
  sourceProjectPath = `$p.sourceProjectPath
  targetProjectPath = `$p.targetProjectPath
  targetFiles = `$targetFiles
  expectedMapSource = `$p.expectedMapSource
  expectedTableJsonPath = `$p.expectedTableJsonPath
  expectedParameterCount = `$p.expectedParameterCount
  completed = `$completed
  exitCode = if (`$completed) { `$proc.ExitCode } else { `$null }
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  preflight = `$preflight
  readback = `$readback
  report = if (Test-Path -LiteralPath `$report) { [string](Get-Content -LiteralPath `$report -Raw) } else { "" }
  statusText = if (Test-Path -LiteralPath `$status) { [string](Get-Content -LiteralPath `$status -Raw) } else { "" }
  stdoutLength = if (Test-Path -LiteralPath `$stdout) { (Get-Item -LiteralPath `$stdout).Length } else { `$null }
  stderr = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -LiteralPath `$stderr -Raw) } else { "" }
}
`$summary | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_act_nosolve_readback.ps1" | Out-Null

foreach ($name in @(
  "summary.json",
  "preflight_summary.json",
  "caeses44_act_nosolve_readback.wbjn",
  "caeses44_act_nosolve_readback_report.txt",
  "parameter_readback.csv",
  "final_parameter_inventory_after.csv",
  "readback_summary.json",
  "status.txt",
  "runwb2.stdout.txt",
  "runwb2.stderr.txt",
  "baseline_installed_propeller_final.sat",
  "baseline_propeller_final.sat",
  "baseline_propeller_final.step",
  "baseline_gearcase_final.sat",
  "baseline_gearcase_final.step",
  "baseline_input.fsc",
  "baseline_codex_caeses_act_debug.log"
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
  $summary | Format-List runId,status,targetProjectPath,completed,exitCode,durationSec
}
