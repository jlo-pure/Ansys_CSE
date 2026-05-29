param(
  [string]$CandidateRemoteDir = "C:\Users\ohara\codex_cse_runs\pyansys_geometry_probe\named_selection_full360_dsco_20260526_1940",
  [string]$GeometryFileName = "op_0057_full360_named_selection_probe.dsco",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 1200,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 120) { throw "TimeoutSec must be at least 120." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteGeometry = Join-Path $CandidateRemoteDir $GeometryFileName
if (-not $RunId) {
  $RunId = "openprop_wb_mesh_transfer_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_workbench_mesh_transfer") $RunId
$remoteProjectDir = Join-Path ([string]$config.ansysProjectsRoot) $RunId
$remoteProjectPath = Join-Path $remoteProjectDir "OPENPROP_WB_MESH_TRANSFER.wbpj"
$remoteJournal = Join-Path $remoteRunDir "openprop_workbench_mesh_transfer.wbjn"
$localRunDir = Join-Path $OutputRoot $RunId

New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null
$journalPath = Join-Path $localRunDir "openprop_workbench_mesh_transfer.wbjn"

$journal = @"
# encoding: utf-8
# OpenProp Workbench mesh-transfer probe for native named selections.

SetScriptVersion(Version="25.2.170")

import json
import os
import traceback

PROJECT_DIR = r"$remoteProjectDir"
PROJECT_PATH = r"$remoteProjectPath"
GEOMETRY_PATH = r"$remoteGeometry"
STATUS_PATH = os.path.join(PROJECT_DIR, "openprop_wb_mesh_transfer_status.txt")
ERROR_PATH = os.path.join(PROJECT_DIR, "openprop_wb_mesh_transfer_error.txt")
SUMMARY_PATH = os.path.join(PROJECT_DIR, "openprop_wb_mesh_transfer_summary.json")
EXPORT_DIR = os.path.join(PROJECT_DIR, "mesh_transfer_exports")

TARGET_NAMES = [
    "inlet",
    "outlet",
    "farfield",
    "mrf_interface",
    "prop_wall_all",
    "prop_hub_wall",
    "prop_blade_01_wall",
    "prop_blade_02_wall",
    "prop_blade_03_wall",
]

events = []
template_attempts = []
system_created = False
system_label = ""
geometry_import_success = False
geometry_import_method = ""
geometry_update_success = False
mesh_component_present = False
mesh_update_success = False
mesh_export_results = []
object_introspection = []
geometry_import_property_results = []


def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


def stringify(value, limit=4000):
    return str(value).replace("\n", " ").replace("\r", " ")[:limit]


def write_status(message):
    text = str(message)
    events.append(text)
    with open(STATUS_PATH, "a") as handle:
        handle.write(text + "\n")


def record(label, ok, detail):
    write_status(("OK " if ok else "FAIL ") + label + " :: " + stringify(detail))


def try_call(label, fn):
    write_status("TRY " + label)
    try:
        value = fn()
        record(label, True, value)
        return True, value
    except Exception as exc:
        record(label, False, exc)
        write_status(traceback.format_exc())
        return False, None


def file_rows(root):
    rows = []
    if not os.path.isdir(root):
        return rows
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        for name in filenames:
            path = os.path.join(dirpath, name)
            rel = path.replace(root, "").lstrip("\\/")
            try:
                rows.append({"relativePath": rel, "length": os.path.getsize(path)})
            except Exception:
                rows.append({"relativePath": rel})
    return rows


def scan_target_tokens(root):
    hits = []
    encoded_names = [(name, name.encode("utf-8")) for name in TARGET_NAMES]
    for row in file_rows(root):
        rel = row.get("relativePath", "")
        length = int(row.get("length") or 0)
        if length <= 0 or length > 50 * 1024 * 1024:
            continue
        path = os.path.join(root, rel)
        try:
            with open(path, "rb") as handle:
                blob = handle.read()
        except Exception:
            continue
        found = [name for name, token in encoded_names if token in blob]
        if found:
            hits.append({"relativePath": rel, "length": length, "targetNames": found})
    return hits


def dump_object(label, obj):
    entry = {"label": label, "repr": stringify(obj), "type": stringify(type(obj)), "methods": [], "properties": [], "calls": []}
    keys = ["named", "selection", "mesh", "file", "path", "geometry", "cad", "export", "refresh", "update", "property", "container", "transfer", "import"]
    try:
        names = [name for name in dir(obj) if not name.startswith("_")]
    except Exception as exc:
        entry["dirError"] = stringify(exc)
        object_introspection.append(entry)
        return
    for name in sorted(names):
        low = name.lower()
        if any(key in low for key in keys):
            try:
                attr = getattr(obj, name)
                row = {"name": name, "repr": stringify(attr)}
                if callable(attr):
                    entry["methods"].append(row)
                else:
                    entry["properties"].append(row)
            except Exception as exc:
                entry["properties"].append({"name": name, "error": stringify(exc)})
    for method_name in [
        "GetFiles",
        "GetProperties",
        "GetEntityProperties",
        "GetGeometryProperties",
        "GetMeshProperties",
        "GetNamedSelections",
        "GetAllNamedSelections",
        "NamedSelections",
    ]:
        if hasattr(obj, method_name):
            ok, value = try_call(label + "." + method_name + "()", lambda obj=obj, method_name=method_name: getattr(obj, method_name)())
            entry["calls"].append({"method": method_name, "ok": ok, "value": stringify(value)})
    object_introspection.append(entry)


def list_systems(label):
    write_status("")
    write_status(label)
    try:
        systems = GetAllSystems()
    except Exception as exc:
        record("GetAllSystems", False, exc)
        return []
    for system in systems:
        write_status("SYSTEM " + stringify(system))
        for cname in ["Geometry", "Mesh", "Setup", "Solution", "Results"]:
            try:
                write_status("  COMPONENT " + cname + " -> " + stringify(system.GetComponent(Name=cname)))
            except Exception:
                pass
            try:
                write_status("  CONTAINER " + cname + " -> " + stringify(system.GetContainer(ComponentName=cname)))
            except Exception:
                pass
    return systems


def get_template_candidates():
    candidates = [
        ("Fluid Flow/Fluent", lambda: GetTemplate(TemplateName="Fluid Flow", Solver="Fluent")),
        ("Fluid Flow (Fluent)", lambda: GetTemplate(TemplateName="Fluid Flow (Fluent)")),
        ("Fluid Flow", lambda: GetTemplate(TemplateName="Fluid Flow")),
        ("Mesh", lambda: GetTemplate(TemplateName="Mesh")),
        ("Geometry", lambda: GetTemplate(TemplateName="Geometry")),
    ]
    try:
        names = GetAllTemplateNames()
        template_attempts.append({"label": "GetAllTemplateNames", "ok": True, "value": stringify(names)})
    except Exception as exc:
        template_attempts.append({"label": "GetAllTemplateNames", "ok": False, "value": stringify(exc)})
    return candidates


def create_candidate_system():
    global system_created, system_label
    for label, getter in get_template_candidates():
        ok, template = try_call("GetTemplate " + label, getter)
        template_attempts.append({"label": label, "ok": ok, "template": stringify(template)})
        if not ok or template is None:
            continue
        dump_object("template " + label, template)
        ok, system = try_call("CreateSystem " + label, lambda template=template: template.CreateSystem())
        if ok and system is not None:
            system_created = True
            system_label = label
            return system
    return None


def collect_objects(system):
    objects = [("system", system)]
    for cname in ["Geometry", "Mesh", "Setup", "Solution", "Results"]:
        try:
            component = system.GetComponent(Name=cname)
            objects.append(("component " + cname, component))
        except Exception:
            pass
        try:
            container = system.GetContainer(ComponentName=cname)
            objects.append(("container " + cname, container))
        except Exception:
            pass
    return objects


def import_geometry(objects):
    global geometry_import_success, geometry_import_method
    for label, obj in objects:
        if not ("Geometry" in label or label == "system"):
            continue
        for method_name in ["SetFile", "SetFilePath", "SetGeometryFile", "ImportGeometry", "ImportFile", "Import", "LoadFile", "OpenFile"]:
            if not hasattr(obj, method_name):
                continue
            method = getattr(obj, method_name)
            variants = [
                ("positional", lambda method=method: method(GEOMETRY_PATH)),
                ("FilePath", lambda method=method: method(FilePath=GEOMETRY_PATH)),
                ("Filename", lambda method=method: method(Filename=GEOMETRY_PATH)),
                ("Path", lambda method=method: method(Path=GEOMETRY_PATH)),
            ]
            for variant_label, fn in variants:
                ok, _ = try_call(label + "." + method_name + " " + variant_label, fn)
                if ok:
                    geometry_import_success = True
                    geometry_import_method = label + "." + method_name + " " + variant_label
                    return True
    return False


def configure_geometry_import(objects, stage):
    for label, obj in objects:
        if "Geometry" not in label or not hasattr(obj, "GetGeometryProperties"):
            continue
        ok, props = try_call(label + ".GetGeometryProperties() for import options " + stage, lambda obj=obj: obj.GetGeometryProperties())
        row = {"stage": stage, "label": label, "ok": ok, "settings": []}
        if not ok or props is None:
            geometry_import_property_results.append(row)
            continue
        for name, value in [
            ("GeometryImportNamedSelections", True),
            ("GeometryImportCadAttributes", True),
            ("GeometryImportPhysicsDefinition", True),
            ("GeometryImportCoordinateSystems", True),
            ("GeometryImportSavePartFile", True),
            ("GeometryImportCleanGeometryOnImport", False),
            ("GeometryImportSurfaceBodies", True),
            ("GeometryImportSolidBodies", True),
            ("GeometryImportLineBodies", True),
        ]:
            setting = {"name": name, "value": stringify(value)}
            try:
                old_value = getattr(props, name)
                setattr(props, name, value)
                new_value = getattr(props, name)
                setting.update({"ok": True, "old": stringify(old_value), "new": stringify(new_value)})
            except Exception as exc:
                setting.update({"ok": False, "error": stringify(exc)})
            row["settings"].append(setting)
        geometry_import_property_results.append(row)


def update_targets(objects):
    global geometry_update_success, mesh_component_present, mesh_update_success
    for label, obj in objects:
        if "Mesh" in label:
            mesh_component_present = True
        if not ("Geometry" in label or "Mesh" in label):
            continue
        for method_name in ["Refresh", "Update"]:
            if not hasattr(obj, method_name):
                continue
            method = getattr(obj, method_name)
            variants = [("empty", lambda method=method: method())]
            if method_name == "Update":
                variants.append(("AllDependencies", lambda method=method: method(AllDependencies=True)))
            for variant_label, fn in variants:
                ok, _ = try_call(label + "." + method_name + " " + variant_label, fn)
                if ok and "Geometry" in label:
                    geometry_update_success = True
                if ok and "Mesh" in label:
                    mesh_update_success = True


def try_mesh_exports(objects):
    ensure_dir(EXPORT_DIR)
    for label, obj in objects:
        if "Mesh" not in label or not hasattr(obj, "Export"):
            continue
        for ext in ["msh", "msh.h5", "pmdb"]:
            path = os.path.join(EXPORT_DIR, label.replace(" ", "_") + "_export." + ext)
            ok, _ = try_call(label + ".Export " + ext, lambda obj=obj, path=path: obj.Export(FilePath=path))
            exists = os.path.isfile(path)
            size = os.path.getsize(path) if exists else 0
            mesh_export_results.append({"label": label, "extension": ext, "path": path, "ok": ok, "exists": exists, "size": size})


def write_summary(exit_reason):
    files = file_rows(PROJECT_DIR)
    token_hits = scan_target_tokens(PROJECT_DIR)
    mesh_files = [
        row for row in files
        if row.get("relativePath", "").lower().endswith((".msh", ".msh.h5", ".pmdb", ".mshdb", ".cmdb", ".dat"))
    ]
    dsco_files = [row for row in files if row.get("relativePath", "").lower().endswith(".dsco")]
    mesh_token_hits = [
        hit for hit in token_hits
        if "\\mesh" in hit.get("relativePath", "").lower()
        or hit.get("relativePath", "").lower().endswith((".msh", ".msh.h5", ".pmdb", ".mshdb", ".cmdb"))
    ]
    target_names_in_mesh_path = sorted(set(name for hit in mesh_token_hits for name in hit.get("targetNames", [])))
    target_names_anywhere = sorted(set(name for hit in token_hits for name in hit.get("targetNames", [])))
    summary = {
        "exitReason": exit_reason,
        "projectDir": PROJECT_DIR,
        "projectPath": PROJECT_PATH,
        "geometryPath": GEOMETRY_PATH,
        "geometryExists": os.path.isfile(GEOMETRY_PATH),
        "geometryBytes": os.path.getsize(GEOMETRY_PATH) if os.path.isfile(GEOMETRY_PATH) else 0,
        "systemCreated": system_created,
        "systemLabel": system_label,
        "geometryImportSuccess": geometry_import_success,
        "geometryImportMethod": geometry_import_method,
        "geometryUpdateSuccess": geometry_update_success,
        "meshComponentPresent": mesh_component_present,
        "meshUpdateSuccess": mesh_update_success,
        "meshFileCount": len(mesh_files),
        "dscoFileCount": len(dsco_files),
        "targetNamesAnywhere": target_names_anywhere,
        "targetNamesInMeshPath": target_names_in_mesh_path,
        "meshNamedSelectionTokenPass": sorted(TARGET_NAMES) == target_names_in_mesh_path,
        "workbenchMeshTransferProbePass": bool(geometry_import_success and geometry_update_success and mesh_component_present and mesh_update_success and sorted(TARGET_NAMES) == target_names_in_mesh_path),
        "templateAttempts": template_attempts,
        "geometryImportPropertyResults": geometry_import_property_results,
        "meshExportResults": mesh_export_results,
        "objectIntrospection": object_introspection,
        "meshFiles": mesh_files,
        "dscoFiles": dsco_files,
        "tokenHits": token_hits,
        "files": files,
        "eventCount": len(events),
        "eventTail": events[-120:],
    }
    with open(SUMMARY_PATH, "w") as handle:
        json.dump(summary, handle, indent=2)


try:
    ensure_dir(PROJECT_DIR)
    ensure_dir(EXPORT_DIR)
    for path in [STATUS_PATH, ERROR_PATH, SUMMARY_PATH]:
        if os.path.isfile(path):
            os.remove(path)
    try:
        import System
        for proxy_name in ["no_proxy", "NO_PROXY", "http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"]:
            System.Environment.SetEnvironmentVariable(proxy_name, None, System.EnvironmentVariableTarget.Process)
    except Exception:
        pass

    write_status("START OpenProp Workbench mesh-transfer probe")
    write_status("Project: " + PROJECT_PATH)
    write_status("Geometry: " + GEOMETRY_PATH)
    write_status("Geometry exists: " + str(os.path.isfile(GEOMETRY_PATH)))
    system = create_candidate_system()
    if system is None:
        list_systems("Systems after failed template attempts")
        write_summary("no-system")
        Save(FilePath=PROJECT_PATH, Overwrite=True)
    else:
        list_systems("Systems after CreateSystem")
        objects = collect_objects(system)
        for label, obj in objects:
            dump_object(label, obj)
        configure_geometry_import(objects, "before_import")
        import_geometry(objects)
        configure_geometry_import(objects, "after_import")
        update_targets(objects)
        objects = collect_objects(system)
        for label, obj in objects:
            dump_object("after update " + label, obj)
        try_mesh_exports(objects)
        list_systems("Systems after import/update")
        Save(FilePath=PROJECT_PATH, Overwrite=True)
        write_summary("completed")
except Exception as exc:
    ensure_dir(PROJECT_DIR)
    with open(ERROR_PATH, "w") as handle:
        handle.write(str(exc) + "\n")
        handle.write(traceback.format_exc())
    try:
        write_status("ERROR: " + stringify(exc))
        write_summary("exception")
    except Exception:
        pass
    raise
"@

Set-Content -LiteralPath $journalPath -Value $journal -Encoding UTF8

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
New-Item -ItemType Directory -Force -Path '$remoteProjectDir' | Out-Null
if (-not (Test-Path -LiteralPath '$CandidateRemoteDir')) { throw 'CandidateRemoteDir not found: $CandidateRemoteDir' }
if (-not (Test-Path -LiteralPath '$remoteGeometry')) { throw 'Geometry file not found: $remoteGeometry' }
"@ | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $journalPath -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  runWb2 = [string]$config.runWb2Exe
  remoteRunDir = $remoteRunDir
  remoteProjectDir = $remoteProjectDir
  remoteProjectPath = $remoteProjectPath
  remoteJournal = $remoteJournal
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path `$p.remoteProjectDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'
`$info = Join-Path `$p.remoteRunDir 'run-info.txt'
`$runSummary = Join-Path `$p.remoteRunDir 'summary.json'
if (-not (Test-Path -LiteralPath `$p.runWb2)) { throw "RunWB2 not found: `$(`$p.runWb2)" }
if (-not (Test-Path -LiteralPath `$p.remoteJournal)) { throw "Journal not found: `$(`$p.remoteJournal)" }
@(
  "Started: `$(Get-Date -Format o)",
  "RunWB2: `$(`$p.runWb2)",
  "Journal: `$(`$p.remoteJournal)",
  "ProjectDir: `$(`$p.remoteProjectDir)",
  "ProjectPath: `$(`$p.remoteProjectPath)",
  "TimeoutSec: `$(`$p.timeoutSec)"
) | Set-Content -LiteralPath `$info -Encoding ASCII
`$sw = [Diagnostics.Stopwatch]::StartNew()
`$timedOut = `$false
`$exit = 0
try {
  `$proc = Start-Process -FilePath `$p.runWb2 -ArgumentList @('-R', `$p.remoteJournal, '-X') -WorkingDirectory `$p.remoteProjectDir -NoNewWindow -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
  if (-not `$proc.WaitForExit([Math]::Max(1, [int]`$p.timeoutSec) * 1000)) {
    `$timedOut = `$true
    try { Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue } catch {}
    `$proc.WaitForExit(10000) | Out-Null
  }
  `$proc.Refresh()
  `$exit = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { [int]`$proc.ExitCode } else { 0 }
}
catch {
  `$exit = 9998
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
`$sw.Stop()
`$projectSummary = Join-Path `$p.remoteProjectDir 'openprop_wb_mesh_transfer_summary.json'
`$projectStatus = Join-Path `$p.remoteProjectDir 'openprop_wb_mesh_transfer_status.txt'
`$projectError = Join-Path `$p.remoteProjectDir 'openprop_wb_mesh_transfer_error.txt'
[pscustomobject]@{
  ExitCode = `$exit
  TimedOut = `$timedOut
  ElapsedSec = [math]::Round(`$sw.Elapsed.TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  RemoteProjectDir = `$p.remoteProjectDir
  RemoteProjectPath = `$p.remoteProjectPath
  Journal = `$p.remoteJournal
  ProjectExists = Test-Path -LiteralPath `$p.remoteProjectPath
  ProjectSummaryExists = Test-Path -LiteralPath `$projectSummary
  ProjectStatusExists = Test-Path -LiteralPath `$projectStatus
  ProjectErrorExists = Test-Path -LiteralPath `$projectError
  Stdout = `$stdout
  Stderr = `$stderr
  ProjectSummary = `$projectSummary
  ProjectStatus = `$projectStatus
  ProjectError = `$projectError
} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath `$runSummary -Encoding ASCII
@(
  "ExitCode: `$exit",
  "TimedOut: `$timedOut",
  "ElapsedSec: `$([math]::Round(`$sw.Elapsed.TotalSeconds, 2))",
  "ProjectExists: `$(Test-Path -LiteralPath `$p.remoteProjectPath)",
  "ProjectSummaryExists: `$(Test-Path -LiteralPath `$projectSummary)",
  "Finished: `$(Get-Date -Format o)"
) | Add-Content -LiteralPath `$info -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_workbench_mesh_transfer.ps1" | Out-Null

foreach ($name in @("summary.json", "run-info.txt", "runwb2.stdout.txt", "runwb2.stderr.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}
foreach ($name in @("openprop_wb_mesh_transfer_summary.json", "openprop_wb_mesh_transfer_status.txt", "openprop_wb_mesh_transfer_error.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteProjectDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$runSummaryPath = Join-Path $localRunDir "summary.json"
$runSummary = if (Test-Path -LiteralPath $runSummaryPath) { Get-Content -Raw -LiteralPath $runSummaryPath | ConvertFrom-Json } else { $null }
$probeSummaryPath = Join-Path $localRunDir "openprop_wb_mesh_transfer_summary.json"
$probeSummary = if (Test-Path -LiteralPath $probeSummaryPath) { Get-Content -Raw -LiteralPath $probeSummaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    RunSummary = $runSummary
    ProbeSummary = $probeSummary
    LocalRunDir = $localRunDir
  }
}

Write-Host "Local output dir: $localRunDir"
if ($runSummary) { $runSummary | Format-List }
if ($probeSummary) {
  Write-Host "System: $($probeSummary.systemLabel)"
  Write-Host "Geometry import success: $($probeSummary.geometryImportSuccess)"
  Write-Host "Mesh component present: $($probeSummary.meshComponentPresent)"
  Write-Host "Mesh update success: $($probeSummary.meshUpdateSuccess)"
  Write-Host "Target names in mesh path: $($probeSummary.targetNamesInMeshPath -join ', ')"
  Write-Host "Probe pass: $($probeSummary.workbenchMeshTransferProbePass)"
}
