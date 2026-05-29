param(
  [string]$CandidateRemoteDir = "C:\Users\ohara\codex_cse_runs\openprop_candidates\openprop_op_0057_20260522_104124",
  [string]$StepFileName = "op_0057_Ansys.step",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 600,
  [switch]$TryWriteNdf,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteStep = Join-Path $CandidateRemoteDir $StepFileName
if (-not $RunId) {
  $candidateLeaf = Split-Path -Leaf $CandidateRemoteDir
  $RunId = "openprop_step_geometry_${candidateLeaf}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_step_geometry_smoke") $RunId
$remoteProjectDir = Join-Path ([string]$config.ansysProjectsRoot) $RunId
$remoteProjectPath = Join-Path $remoteProjectDir "OPENPROP_STEP_GEOMETRY_SMOKE.wbpj"
$remoteJournal = Join-Path $remoteRunDir "openprop_step_geometry_smoke.wbjn"
$localRunDir = Join-Path $OutputRoot $RunId
$tryWriteNdfLiteral = if ($TryWriteNdf.IsPresent) { "True" } else { "False" }
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$journalPath = Join-Path $localRunDir "openprop_step_geometry_smoke.wbjn"
$journal = @"
# encoding: utf-8
# OpenProp STEP Workbench/DesignModeler geometry smoke test.

SetScriptVersion(Version="25.2.170")

import json
import os
import traceback

PROJECT_DIR = r"$remoteProjectDir"
PROJECT_PATH = r"$remoteProjectPath"
STEP_PATH = r"$remoteStep"
TRY_WRITE_NDF = $tryWriteNdfLiteral
STATUS_PATH = os.path.join(PROJECT_DIR, "openprop_step_geometry_status.txt")
ERROR_PATH = os.path.join(PROJECT_DIR, "openprop_step_geometry_error.txt")
SUMMARY_PATH = os.path.join(PROJECT_DIR, "openprop_step_geometry_summary.json")
EXPORT_DIR = os.path.join(PROJECT_DIR, "geometry_exports")

events = []
import_success = False
import_method = ""
update_success = False
export_results = []
geometry_properties = []
geometry_files = []
ndf_write_results = []


def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


def write_status(message):
    text = str(message)
    events.append(text)
    handle = open(STATUS_PATH, "a")
    handle.write(text + "\n")
    handle.close()


def stringify(value):
    return str(value).replace("\n", " ").replace("\r", " ")[:2000]


def record(label, ok, detail):
    write_status(("OK " if ok else "FAIL ") + label + " :: " + stringify(detail))


def try_call(label, fn):
    write_status("TRY " + label)
    try:
        value = fn()
        record(label, True, value)
        return True, value
    except Exception as e:
        record(label, False, e)
        write_status(traceback.format_exc())
        return False, None


def try_workbench_preferences():
    write_status("")
    write_status("Workbench preference probe")
    pref_names = ["Show_Beta_Options", "PID_Show_Beta_Options"]
    for pref_name in pref_names:
        method = globals().get("GetPreferenceValue")
        if method is not None:
            try_call("GetPreferenceValue " + pref_name, lambda method=method, pref_name=pref_name: method(pref_name))
        method = globals().get("SetPreferenceValue")
        if method is not None:
            for value in ["1", 1, True, "Yes"]:
                try_call("SetPreferenceValue " + pref_name + "=" + stringify(value), lambda method=method, pref_name=pref_name, value=value: method(pref_name, value))
        method = globals().get("SetPreference")
        if method is not None:
            for value in ["1", 1, True, "Yes"]:
                try_call("SetPreference " + pref_name + "=" + stringify(value), lambda method=method, pref_name=pref_name, value=value: method(Name=pref_name, Value=value))


def dump_filtered_dir(label, obj):
    write_status("")
    write_status("DIR " + label + " :: " + stringify(obj) + " :: " + str(type(obj)))
    keys = ["import", "load", "open", "read", "file", "path", "geometry", "cad", "export", "refresh", "update", "property", "container"]
    try:
        names = [name for name in dir(obj) if not name.startswith("_")]
    except Exception as e:
        record("dir " + label, False, e)
        return
    for name in sorted(names):
        low = name.lower()
        if any(key in low for key in keys):
            try:
                attr = getattr(obj, name)
                write_status("  " + name + " -> " + stringify(attr))
            except Exception as e:
                write_status("  " + name + " -> ERROR " + stringify(e))


def list_systems(label):
    write_status("")
    write_status(label)
    systems = []
    try:
        systems = GetAllSystems()
    except Exception as e:
        record("GetAllSystems", False, e)
        return []
    for system in systems:
        try:
            write_status("SYSTEM " + str(system.Name) + " :: " + str(system.DisplayText) + " :: " + str(system))
        except Exception:
            write_status("SYSTEM " + str(system))
        for cname in ["Geometry", "Mesh", "Setup", "Solution", "Results"]:
            try:
                component = system.GetComponent(Name=cname)
                write_status("  COMPONENT " + cname + " -> " + stringify(component))
            except Exception:
                pass
            try:
                container = system.GetContainer(ComponentName=cname)
                write_status("  CONTAINER " + cname + " -> " + stringify(container))
            except Exception:
                pass
    return systems


def collect_candidate_objects(system):
    objects = [("system", system)]
    for cname in ["Geometry", "Mesh", "Setup"]:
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


def try_import_methods(objects):
    global import_success, import_method
    method_names = [
        "SetFile", "SetFilePath", "SetGeometryFile", "SetCADFile",
        "ImportGeometry", "ImportCAD", "ImportCad", "ImportFile", "Import",
        "LoadGeometry", "LoadCAD", "LoadCad", "LoadFile", "Load",
        "OpenFile", "Open", "ReadFile", "Read", "AttachFile", "ReplaceFile"
    ]
    call_variants = [
        ("positional", lambda method: method(STEP_PATH)),
        ("FilePath", lambda method: method(FilePath=STEP_PATH)),
        ("Filename", lambda method: method(Filename=STEP_PATH)),
        ("FileName", lambda method: method(FileName=STEP_PATH)),
        ("Path", lambda method: method(Path=STEP_PATH)),
        ("GeometryFile", lambda method: method(GeometryFile=STEP_PATH)),
        ("GeometryFileName", lambda method: method(GeometryFileName=STEP_PATH)),
        ("CADFile", lambda method: method(CADFile=STEP_PATH)),
        ("CadFile", lambda method: method(CadFile=STEP_PATH)),
        ("SourceFile", lambda method: method(SourceFile=STEP_PATH)),
    ]
    for label, obj in objects:
        dump_filtered_dir(label, obj)
        for method_name in method_names:
            if not hasattr(obj, method_name):
                continue
            try:
                method = getattr(obj, method_name)
            except Exception as e:
                record(label + "." + method_name + " getattr", False, e)
                continue
            for variant_label, variant in call_variants:
                ok, value = try_call(label + "." + method_name + " " + variant_label, lambda method=method, variant=variant: variant(method))
                if ok:
                    import_success = True
                    import_method = label + "." + method_name + " " + variant_label
                    return True
    return False


def try_property_paths(objects):
    global import_success, import_method
    for label, obj in objects:
        for getter_name in ["GetProperties", "GetEntityProperties"]:
            if not hasattr(obj, getter_name):
                continue
            ok, props = try_call(label + "." + getter_name + "()", lambda obj=obj, getter_name=getter_name: getattr(obj, getter_name)())
            if not ok or props is None:
                continue
            dump_filtered_dir(label + "." + getter_name, props)
            try:
                names = [name for name in dir(props) if not name.startswith("_")]
            except Exception:
                names = []
            for name in sorted(names):
                low = name.lower()
                if not ("file" in low or "path" in low or "geometry" in low or "cad" in low or "import" in low):
                    continue
                ok, value = try_call(label + "." + getter_name + "." + name + " read", lambda props=props, name=name: getattr(props, name))
                if ok:
                    ok_set, _ = try_call(label + "." + getter_name + "." + name + " set STEP", lambda props=props, name=name: setattr(props, name, STEP_PATH))
                    if ok_set:
                        import_success = True
                        import_method = label + "." + getter_name + "." + name + " property"
                        return True
    return False


def try_updates(system, objects):
    global update_success
    update_targets = [("system", system)] + objects
    for label, obj in update_targets:
        for method_name in ["Refresh", "Update"]:
            if not hasattr(obj, method_name):
                continue
            method = getattr(obj, method_name)
            for variant_label, fn in [
                ("empty", lambda method=method: method()),
                ("AllDependencies", lambda method=method: method(AllDependencies=True)),
            ]:
                ok, _ = try_call(label + "." + method_name + " " + variant_label, fn)
                update_success = update_success or ok


def try_exports(objects):
    global export_results
    ensure_dir(EXPORT_DIR)
    for label, obj in objects:
        if not hasattr(obj, "Export"):
            continue
        clean_label = label.replace(" ", "_").replace("/", "_")
        for ext in ["step", "x_t", "iges"]:
            path = os.path.join(EXPORT_DIR, clean_label + "_export." + ext)
            ok, _ = try_call(label + ".Export " + ext, lambda obj=obj, path=path: obj.Export(FilePath=path))
            exists = os.path.isfile(path)
            size = os.path.getsize(path) if exists else 0
            export_results.append({"label": label, "extension": ext, "path": path, "ok": ok, "exists": exists, "size": size})


def try_geometry_introspection(objects):
    global geometry_properties, geometry_files, ndf_write_results
    ensure_dir(EXPORT_DIR)
    for label, obj in objects:
        clean_label = label.replace(" ", "_").replace("/", "_")
        if hasattr(obj, "GetFiles"):
            ok, value = try_call(label + ".GetFiles()", lambda obj=obj: obj.GetFiles())
            geometry_files.append({"label": label, "ok": ok, "value": stringify(value)})
        if hasattr(obj, "GetGeometryProperties"):
            ok, value = try_call(label + ".GetGeometryProperties()", lambda obj=obj: obj.GetGeometryProperties())
            row = {"label": label, "ok": ok, "value": stringify(value)}
            if ok and value is not None:
                try:
                    row["properties"] = stringify(value.GetProperties())
                except Exception as e:
                    row["getPropertiesError"] = stringify(e)
                try:
                    names = [name for name in dir(value) if not name.startswith("_")]
                    interesting = {}
                    for name in names:
                        low = name.lower()
                        if any(key in low for key in ["file", "geometry", "blade", "model", "import", "cad", "unit", "source"]):
                            try:
                                interesting[name] = stringify(getattr(value, name))
                            except Exception as e:
                                interesting[name] = "ERROR " + stringify(e)
                    row["interestingAttributes"] = interesting
                except Exception as e:
                    row["dirError"] = stringify(e)
            geometry_properties.append(row)
        if hasattr(obj, "UpdateCAD"):
            try_call(label + ".UpdateCAD()", lambda obj=obj: obj.UpdateCAD())
        if TRY_WRITE_NDF and hasattr(obj, "WriteNDFFile"):
            for ext in ["ndf", "xml"]:
                path = os.path.join(EXPORT_DIR, clean_label + "_rewritten." + ext)
                ok, _ = try_call(label + ".WriteNDFFile " + ext + " FilePath", lambda obj=obj, path=path: obj.WriteNDFFile(FilePath=path))
                exists = os.path.isfile(path)
                size = os.path.getsize(path) if exists else 0
                ndf_write_results.append({"label": label, "extension": ext, "variant": "FilePath", "path": path, "ok": ok, "exists": exists, "size": size})
                path_pos = os.path.join(EXPORT_DIR, clean_label + "_rewritten_positional." + ext)
                ok, _ = try_call(label + ".WriteNDFFile " + ext + " positional", lambda obj=obj, path=path_pos: obj.WriteNDFFile(path))
                exists = os.path.isfile(path_pos)
                size = os.path.getsize(path_pos) if exists else 0
                ndf_write_results.append({"label": label, "extension": ext, "variant": "positional", "path": path_pos, "ok": ok, "exists": exists, "size": size})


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


def write_summary(exit_reason):
    source_size = os.path.getsize(STEP_PATH) if os.path.isfile(STEP_PATH) else 0
    meaningful_exports = [row for row in export_results if row.get("exists") and row.get("size", 0) > 0]
    files = file_rows(PROJECT_DIR)
    agdb_files = [row for row in files if row.get("relativePath", "").lower().endswith(".agdb") and row.get("length", 0) > 0]
    rewritten_ndf = [row for row in ndf_write_results if row.get("exists") and row.get("size", 0) > 0]
    summary = {
        "exitReason": exit_reason,
        "projectDir": PROJECT_DIR,
        "projectPath": PROJECT_PATH,
        "stepPath": STEP_PATH,
        "stepExists": os.path.isfile(STEP_PATH),
        "stepBytes": source_size,
        "importSuccess": import_success,
        "importMethod": import_method,
        "updateSuccess": update_success,
        "exportResults": export_results,
        "geometryProperties": geometry_properties,
        "geometryFiles": geometry_files,
        "ndfWriteResults": ndf_write_results,
        "meaningfulExportCount": len(meaningful_exports),
        "agdbFileCount": len(agdb_files),
        "rewrittenNdfCount": len(rewritten_ndf),
        "geometryGatePassed": import_success and (update_success or len(meaningful_exports) > 0 or len(agdb_files) > 0 or len(rewritten_ndf) > 0),
        "files": files,
        "eventCount": len(events),
        "eventTail": events[-100:],
    }
    handle = open(SUMMARY_PATH, "w")
    json.dump(summary, handle, indent=2)
    handle.close()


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

    write_status("START OpenProp STEP geometry smoke")
    write_status("Project: " + PROJECT_PATH)
    write_status("STEP: " + STEP_PATH)
    write_status("STEP exists: " + str(os.path.isfile(STEP_PATH)))
    if os.path.isfile(STEP_PATH):
        write_status("STEP bytes: " + str(os.path.getsize(STEP_PATH)))
    try_workbench_preferences()

    template_labels = [
        ("Geometry", None),
        ("Geometry", "DesignModeler"),
        ("Geometry", "SpaceClaim"),
    ]
    templates = []
    for template_name, solver in template_labels:
        if solver is None:
            ok, template = try_call("GetTemplate " + template_name, lambda template_name=template_name: GetTemplate(TemplateName=template_name))
            label = template_name
        else:
            ok, template = try_call("GetTemplate " + template_name + " Solver=" + solver, lambda template_name=template_name, solver=solver: GetTemplate(TemplateName=template_name, Solver=solver))
            label = template_name + "/" + solver
        if ok and template is not None:
            templates.append((label, template))
            dump_filtered_dir("template " + label, template)

    geometry_system = None
    for label, template in templates:
        ok, system = try_call("CreateSystem " + label, lambda template=template: template.CreateSystem())
        if ok and system is not None:
            geometry_system = system
            write_status("Created system from " + label)
            break

    if geometry_system is None:
        list_systems("Systems after template attempts:")
        write_summary("no-geometry-system")
        Save(FilePath=PROJECT_PATH, Overwrite=True)
    else:
        list_systems("Systems after CreateSystem:")
        objects = collect_candidate_objects(geometry_system)
        if not try_import_methods(objects):
            try_property_paths(objects)
        try_updates(geometry_system, objects)
        try_geometry_introspection(objects)
        try_exports(objects)
        list_systems("Systems after import/update/export attempts:")
        Save(FilePath=PROJECT_PATH, Overwrite=True)
        write_summary("completed")
        write_status("SAVED")
except Exception as e:
    ensure_dir(PROJECT_DIR)
    handle = open(ERROR_PATH, "w")
    handle.write(str(e) + "\n")
    handle.write(traceback.format_exc())
    handle.close()
    try:
        write_status("ERROR: " + stringify(e))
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
if (-not (Test-Path -LiteralPath '$remoteStep')) { throw 'STEP not found: $remoteStep' }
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
`$projectSummary = Join-Path `$p.remoteProjectDir 'openprop_step_geometry_summary.json'
`$projectStatus = Join-Path `$p.remoteProjectDir 'openprop_step_geometry_status.txt'
`$projectError = Join-Path `$p.remoteProjectDir 'openprop_step_geometry_error.txt'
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

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_step_geometry_smoke.ps1" | Out-Null

foreach ($name in @("summary.json", "run-info.txt", "runwb2.stdout.txt", "runwb2.stderr.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}
foreach ($name in @("openprop_step_geometry_summary.json", "openprop_step_geometry_status.txt", "openprop_step_geometry_error.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteProjectDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
$projectSummaryPath = Join-Path $localRunDir "openprop_step_geometry_summary.json"
$projectSummary = if (Test-Path -LiteralPath $projectSummaryPath) { Get-Content -Raw -LiteralPath $projectSummaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    RunSummary = $summary
    GeometrySummary = $projectSummary
    LocalRunDir = $localRunDir
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
if ($projectSummary) {
  Write-Host "STEP import success: $($projectSummary.importSuccess)"
  Write-Host "Import method: $($projectSummary.importMethod)"
  Write-Host "Update success: $($projectSummary.updateSuccess)"
  Write-Host "Meaningful exports: $($projectSummary.meaningfulExportCount)"
  Write-Host "Geometry gate passed: $($projectSummary.geometryGatePassed)"
  Write-Host "Event count: $($projectSummary.eventCount)"
}
