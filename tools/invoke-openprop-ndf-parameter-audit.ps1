param(
  [string]$CandidateRemoteDir = "C:\Users\ohara\codex_cse_runs\openprop_candidates\openprop_op_0057_20260522_104124",
  [string]$NdfFileName = "op_0057_Ansys.ndf",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 600,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteNdf = Join-Path $CandidateRemoteDir $NdfFileName
if (-not $RunId) {
  $candidateLeaf = Split-Path -Leaf $CandidateRemoteDir
  $RunId = "openprop_ndf_parameter_audit_${candidateLeaf}_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_ndf_parameter_audit") $RunId
$remoteProjectDir = Join-Path ([string]$config.ansysProjectsRoot) $RunId
$remoteProjectPath = Join-Path $remoteProjectDir "OPENPROP_NDF_PARAMETER_AUDIT.wbpj"
$remoteJournal = Join-Path $remoteRunDir "openprop_ndf_parameter_audit.wbjn"
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$journalPath = Join-Path $localRunDir "openprop_ndf_parameter_audit.wbjn"
$journal = @"
# encoding: utf-8
# OpenProp NDF Workbench Geometry parameter audit.

SetScriptVersion(Version="25.2.170")

import json
import os
import traceback

PROJECT_DIR = r"$remoteProjectDir"
PROJECT_PATH = r"$remoteProjectPath"
NDF_PATH = r"$remoteNdf"
STATUS_PATH = os.path.join(PROJECT_DIR, "openprop_ndf_parameter_status.txt")
ERROR_PATH = os.path.join(PROJECT_DIR, "openprop_ndf_parameter_error.txt")
SUMMARY_PATH = os.path.join(PROJECT_DIR, "openprop_ndf_parameter_summary.json")

events = []
import_success = False
import_method = ""
update_success = False
geometry_property_sources = []
geometry_files = []
parameter_create_results = []
object_parameter_rows = []
parameters_before = []
parameters_after = []


def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


def stringify(value, limit=2000):
    try:
        text = str(value)
    except Exception:
        text = "<unstringifiable>"
    return text.replace("\n", " ").replace("\r", " ")[:limit]


def write_status(message):
    text = stringify(message, 4000)
    events.append(text)
    handle = open(STATUS_PATH, "a")
    handle.write(text + "\n")
    handle.close()


def try_call(label, fn):
    write_status("TRY " + label)
    try:
        value = fn()
        write_status("OK " + label + " :: " + stringify(value))
        return True, value
    except Exception as e:
        write_status("FAIL " + label + " :: " + stringify(e))
        write_status(traceback.format_exc())
        return False, None


def blade_like(name):
    low = name.lower()
    tokens = [
        "blade", "pitch", "chord", "camber", "thick", "theta", "beta",
        "rake", "skew", "lean", "sweep", "hub", "shroud", "profile",
        "span", "merid", "flow", "angle", "radius", "diameter"
    ]
    return any(token in low for token in tokens)


def object_attrs(label, obj):
    row = {"label": label, "type": stringify(type(obj)), "value": stringify(obj), "attrs": {}}
    keys = ["file", "geometry", "blade", "model", "import", "cad", "unit", "source", "parameter", "prop"]
    try:
        for name in sorted([name for name in dir(obj) if not name.startswith("_")]):
            low = name.lower()
            if any(key in low for key in keys):
                try:
                    row["attrs"][name] = stringify(getattr(obj, name))
                except Exception as e:
                    row["attrs"][name] = "ERROR " + stringify(e)
    except Exception as e:
        row["dirError"] = stringify(e)
    return row


def get_property_names(props):
    names = []
    errors = []
    try:
        raw = props.GetProperties()
        if hasattr(raw, "Keys"):
            for key in raw.Keys:
                names.append(str(key))
        elif hasattr(raw, "keys"):
            for key in raw.keys():
                names.append(str(key))
        else:
            try:
                for key in raw:
                    names.append(str(key))
            except Exception:
                errors.append("GetProperties iterable failed: " + stringify(raw))
    except Exception as e:
        errors.append("GetProperties failed: " + stringify(e))
    if not names:
        try:
            for name in dir(props):
                if name.startswith("_"):
                    continue
                low = name.lower()
                if any(key in low for key in ["geometry", "import", "cad", "file", "blade", "hub", "shroud", "pitch", "chord", "camber", "thick"]):
                    names.append(name)
        except Exception as e:
            errors.append("dir fallback failed: " + stringify(e))
    unique = []
    seen = set()
    for name in names:
        if name and name not in seen:
            unique.append(name)
            seen.add(name)
    return unique, errors


def parameter_rows(method_name):
    rows = []
    try:
        method = getattr(Parameters, method_name)
        values = method()
        for parameter in values:
            row = {"method": method_name, "type": stringify(type(parameter)), "value": stringify(parameter)}
            for attr in ["Name", "DisplayText", "Expression", "Value", "IsInput", "IsOutput", "ParameterType", "Units"]:
                try:
                    row[attr] = stringify(getattr(parameter, attr))
                except Exception:
                    pass
            rows.append(row)
    except Exception as e:
        rows.append({"method": method_name, "error": stringify(e)})
    return rows


def all_parameter_rows():
    rows = []
    for method_name in ["GetAllParameters", "GetAllInputParameters", "GetAllOutputParameters"]:
        rows.extend(parameter_rows(method_name))
    return rows


def collect_objects(system):
    objects = [("system", system)]
    for cname in ["Geometry", "Mesh", "Setup"]:
        try:
            objects.append(("component " + cname, system.GetComponent(Name=cname)))
        except Exception:
            pass
        try:
            objects.append(("container " + cname, system.GetContainer(ComponentName=cname)))
        except Exception:
            pass
    return objects


def try_import(objects):
    global import_success, import_method
    for label, obj in objects:
        for method_name in ["SetFile", "SetFilePath", "SetGeometryFile", "ImportGeometry", "ImportCAD", "ImportFile", "LoadFile", "OpenFile"]:
            if not hasattr(obj, method_name):
                continue
            try:
                method = getattr(obj, method_name)
            except Exception as e:
                write_status("SKIP " + label + "." + method_name + " :: " + stringify(e))
                continue
            variants = [
                ("positional", lambda method=method: method(NDF_PATH)),
                ("FilePath", lambda method=method: method(FilePath=NDF_PATH)),
                ("Filename", lambda method=method: method(Filename=NDF_PATH)),
                ("FileName", lambda method=method: method(FileName=NDF_PATH)),
                ("Path", lambda method=method: method(Path=NDF_PATH)),
            ]
            for variant_label, fn in variants:
                ok, _ = try_call(label + "." + method_name + " " + variant_label, fn)
                if ok:
                    import_success = True
                    import_method = label + "." + method_name + " " + variant_label
                    return True
    return False


def try_update(system, objects):
    global update_success
    targets = [("system", system)] + objects
    for label, obj in targets:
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


def collect_geometry_sources(objects):
    sources = []
    for label, obj in objects:
        try:
            geometry_files.append({"label": label, "files": stringify(obj.GetFiles())})
        except Exception:
            pass
        if hasattr(obj, "GetGeometryProperties"):
            ok, props = try_call(label + ".GetGeometryProperties()", lambda obj=obj: obj.GetGeometryProperties())
            row = object_attrs(label + ".GetGeometryProperties", props) if ok and props is not None else {"label": label, "ok": ok}
            row["ok"] = ok
            if ok and props is not None:
                names, errors = get_property_names(props)
                row["propertyNames"] = names
                row["propertyErrors"] = errors
                row["bladeLikePropertyNames"] = [name for name in names if blade_like(name)]
                sources.append((label, props, names))
            geometry_property_sources.append(row)
    return sources


def collect_object_parameters(objects):
    for label, obj in objects:
        if hasattr(obj, "GetAllParameters"):
            ok, value = try_call(label + ".GetAllParameters()", lambda obj=obj: obj.GetAllParameters())
            row = {"label": label, "ok": ok, "value": stringify(value)}
            if ok and value is not None:
                try:
                    row["items"] = [stringify(item) for item in value]
                    row["count"] = len(row["items"])
                except Exception as e:
                    row["iterationError"] = stringify(e)
            object_parameter_rows.append(row)


def create_parameters_from_sources(sources):
    seen = set()
    for label, props, names in sources:
        for name in names:
            key = label + "|" + name
            if key in seen:
                continue
            seen.add(key)
            row = {"sourceLabel": label, "propertyName": name, "bladeLike": blade_like(name), "isDirectOutput": False}
            try:
                row["hasAssociatedParameter"] = stringify(props.HasAssociatedParameter(PropertyName=name))
            except Exception as e:
                row["hasAssociatedParameterError"] = stringify(e)
            ok, value = try_call("Parameters.CreateParameter " + label + "." + name, lambda props=props, name=name: Parameters.CreateParameter(Entity=props, PropertyName=name, IsDirectOutput=False, DisplayText=name))
            row["ok"] = ok
            row["value"] = stringify(value)
            parameter_create_results.append(row)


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
    created = [row for row in parameter_create_results if row.get("ok")]
    blade_created = [row for row in created if row.get("bladeLike")]
    blade_like_exposed = []
    for row in geometry_property_sources:
        blade_like_exposed.extend(row.get("bladeLikePropertyNames", []))
    files = file_rows(PROJECT_DIR)
    agdb_files = [row for row in files if row.get("relativePath", "").lower().endswith(".agdb") and row.get("length", 0) > 0]
    summary = {
        "exitReason": exit_reason,
        "projectDir": PROJECT_DIR,
        "projectPath": PROJECT_PATH,
        "ndfPath": NDF_PATH,
        "ndfExists": os.path.isfile(NDF_PATH),
        "ndfBytes": os.path.getsize(NDF_PATH) if os.path.isfile(NDF_PATH) else 0,
        "importSuccess": import_success,
        "importMethod": import_method,
        "updateSuccess": update_success,
        "agdbFileCount": len(agdb_files),
        "geometryFiles": geometry_files,
        "geometryPropertySources": geometry_property_sources,
        "bladeLikeExposedPropertyNames": sorted(list(set(blade_like_exposed))),
        "objectParameterRows": object_parameter_rows,
        "parameterCreateResults": parameter_create_results,
        "createdParameterCount": len(created),
        "createdBladeLikeParameterCount": len(blade_created),
        "parameterGatePassed": import_success and update_success and len(created) > 0,
        "nativeBladeParameterGatePassed": import_success and update_success and len(blade_created) > 0,
        "parametersBefore": parameters_before,
        "parametersAfter": parameters_after,
        "files": files,
        "eventCount": len(events),
        "eventTail": events[-120:],
    }
    handle = open(SUMMARY_PATH, "w")
    json.dump(summary, handle, indent=2)
    handle.close()


try:
    ensure_dir(PROJECT_DIR)
    for path in [STATUS_PATH, ERROR_PATH, SUMMARY_PATH]:
        if os.path.isfile(path):
            os.remove(path)

    try:
        import System
        for proxy_name in ["no_proxy", "NO_PROXY", "http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"]:
            System.Environment.SetEnvironmentVariable(proxy_name, None, System.EnvironmentVariableTarget.Process)
    except Exception:
        pass

    write_status("START OpenProp NDF parameter audit")
    write_status("Project: " + PROJECT_PATH)
    write_status("NDF: " + NDF_PATH)
    write_status("NDF exists: " + str(os.path.isfile(NDF_PATH)))
    if os.path.isfile(NDF_PATH):
        write_status("NDF bytes: " + str(os.path.getsize(NDF_PATH)))

    template = GetTemplate(TemplateName="Geometry")
    geometry_system = template.CreateSystem()
    objects = collect_objects(geometry_system)
    for label, obj in objects:
        geometry_property_sources.append(object_attrs(label, obj))

    try_import(objects)
    try_update(geometry_system, objects)
    sources = collect_geometry_sources(objects)
    collect_object_parameters(objects)
    parameters_before[:] = all_parameter_rows()
    create_parameters_from_sources(sources)
    parameters_after[:] = all_parameter_rows()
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
if (-not (Test-Path -LiteralPath '$remoteNdf')) { throw 'NDF not found: $remoteNdf' }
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
`$projectSummary = Join-Path `$p.remoteProjectDir 'openprop_ndf_parameter_summary.json'
`$projectStatus = Join-Path `$p.remoteProjectDir 'openprop_ndf_parameter_status.txt'
`$projectError = Join-Path `$p.remoteProjectDir 'openprop_ndf_parameter_error.txt'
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

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_ndf_parameter_audit.ps1" | Out-Null

foreach ($name in @("summary.json", "run-info.txt", "runwb2.stdout.txt", "runwb2.stderr.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}
foreach ($name in @("openprop_ndf_parameter_summary.json", "openprop_ndf_parameter_status.txt", "openprop_ndf_parameter_error.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteProjectDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
$projectSummaryPath = Join-Path $localRunDir "openprop_ndf_parameter_summary.json"
$projectSummary = if (Test-Path -LiteralPath $projectSummaryPath) { Get-Content -Raw -LiteralPath $projectSummaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    RunSummary = $summary
    ParameterSummary = $projectSummary
    LocalRunDir = $localRunDir
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
if ($projectSummary) {
  Write-Host "NDF import success: $($projectSummary.importSuccess)"
  Write-Host "Import method: $($projectSummary.importMethod)"
  Write-Host "Update success: $($projectSummary.updateSuccess)"
  Write-Host "AGDB files: $($projectSummary.agdbFileCount)"
  Write-Host "Created parameters: $($projectSummary.createdParameterCount)"
  Write-Host "Created blade-like parameters: $($projectSummary.createdBladeLikeParameterCount)"
  Write-Host "Native blade parameter gate passed: $($projectSummary.nativeBladeParameterGatePassed)"
}
