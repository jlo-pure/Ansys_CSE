param(
  [string]$SourceProjectPath = "C:\ansys_projects\caeses44_propeller_15x23p_act_bridge_20260527_0127\CAESES44_PROPELLER_ACT_SETFILE.wbpj",
  [string]$FscRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\caeses44_15x23p_native_act_bridge.fsc",
  [string]$GeometryName = "propeller_final.sat",
  [string]$TargetProjectRoot = "",
  [string]$TargetProjectName = "CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [string]$CamberValue = "0.03",
  [string]$ChordAtHub = "0.32",
  [string]$PitchDelta = "0.47855286751601",
  [string]$SkewTip = "0.30",
  [string]$RakeTip = "0.15",
  [string]$TipSmoothing = "0.20",
  [string]$TipParameter = "0.15",
  [string]$GearcaseNoseLength = "142.875",
  [string]$GearcaseTipRadius = "5.0",
  [string]$GearcaseBlendLength = "7.5",
  [int]$TimeoutSec = 900,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 120) { throw "TimeoutSec must be at least 120." }
if (-not $RunId) {
  $RunId = "caeses44_native_act_bridge_prep_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}
if ([string]::IsNullOrWhiteSpace($TargetProjectRoot)) {
  $TargetProjectRoot = "C:\ansys_projects\$RunId"
}

$parameterRows = @(
  [ordered]@{ Key = "00_parameters|CAMBER_VALUE"; Expression = $CamberValue },
  [ordered]@{ Key = "00_parameters|RADIUS"; Expression = "190.5" },
  [ordered]@{ Key = "00_parameters|NOB"; Expression = "3" },
  [ordered]@{ Key = "00_parameters|RADIUS_HUB_NORMALIZED"; Expression = "0.30" },
  [ordered]@{ Key = "00_parameters|CHORD_AT_HUB"; Expression = $ChordAtHub },
  [ordered]@{ Key = "00_parameters|PITCH_DELTA"; Expression = $PitchDelta },
  [ordered]@{ Key = "00_parameters|SKEW_TIP"; Expression = $SkewTip },
  [ordered]@{ Key = "02_solid|tip|TIP_PARAMETER"; Expression = $TipParameter },
  [ordered]@{ Key = "00_parameters|RAKE_TIP"; Expression = $RakeTip },
  [ordered]@{ Key = "00_parameters|TIP_SMOOTHING"; Expression = $TipSmoothing },
  [ordered]@{ Key = "00_parameters|GEARCASE_NOSE_LENGTH"; Expression = $GearcaseNoseLength },
  [ordered]@{ Key = "00_parameters|GEARCASE_TIP_RADIUS"; Expression = $GearcaseTipRadius },
  [ordered]@{ Key = "00_parameters|GEARCASE_BLEND_LENGTH"; Expression = $GearcaseBlendLength }
)

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_workbench_native_act_bridge_prep"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  runWb2Exe = [string]$config.runWb2Exe
  sourceProjectPath = $SourceProjectPath
  fscRemotePath = $FscRemotePath
  geometryName = $GeometryName
  targetProjectRoot = $TargetProjectRoot
  targetProjectName = $TargetProjectName
  targetProjectPath = (Join-Path $TargetProjectRoot $TargetProjectName)
  remoteRunDir = $remoteRunDir
  timeoutSec = $TimeoutSec
  parameterRows = $parameterRows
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
if (-not (Test-Path -LiteralPath `$p.fscRemotePath)) { throw "FSC not found: `$(`$p.fscRemotePath)" }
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

`$journal = Join-Path `$p.remoteRunDir 'caeses44_workbench_native_act_bridge_prep.wbjn'
`$report = Join-Path `$p.remoteRunDir 'caeses44_workbench_native_act_bridge_prep_report.txt'
`$status = Join-Path `$p.remoteRunDir 'status.txt'
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'
foreach (`$old in @(`$report, `$status, `$stdout, `$stderr)) {
  Remove-Item -LiteralPath `$old -Force -ErrorAction SilentlyContinue
}

`$journalText = @'
# encoding: utf-8
SetScriptVersion(Version="25.2.170")
import hashlib, json, os, shutil, traceback

REPORT = r"__REPORT__"
STATUS = r"__STATUS__"
PROJECT_PATH = r"__PROJECT__"
PROJECT_FILES = r"__PROJECT_FILES__"
RUN_DIR = r"__RUN_DIR__"
FSC_PATH = r"__FSC__"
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

def find_parameter_by_key(key):
    display = "CAESES :" + key
    for index, entity, parameter in iter_parameters():
        if str(safe_get(parameter, "DisplayText", "")) == display:
            return index, entity, parameter
    return None, None, None

def write_parameter_inventory(prefix):
    count = 0
    for index, entity, parameter in iter_parameters():
        count += 1
        write_line(prefix + "_parameter={0},{1},{2},{3}".format(
            entity,
            str(safe_get(parameter, "DisplayText", "")),
            str(safe_get(parameter, "Expression", "")),
            str(safe_get(parameter, "Value", "")),
        ))
    write_line(prefix + "_parameter_count=" + str(count))

def delete_existing_caeses_parameters(container):
    deleted = []
    for parameter_ref in list(container.GetAllParameters()):
        display = str(safe_get(parameter_ref, "DisplayText", ""))
        if not display.startswith("CAESES :"):
            continue
        try:
            entity_props = parameter_ref.GetAssociatedEntityProperties(Container=container)
            for data_ref in entity_props:
                properties = entity_props[data_ref]
                for property_name in properties:
                    parameter_ref.Disassociate(data_ref, property_name)
        except Exception as exc:
            write_line("parameter_disassociate_warning=" + display + " " + repr(exc))
        try:
            parameter_ref.Delete()
            deleted.append(display)
        except Exception as exc:
            write_line("parameter_delete_warning=" + display + " " + repr(exc))
    write_line("deleted_caeses_parameters=" + ",".join(deleted))

def set_act_value(act_object, name, value):
    try:
        setattr(act_object, name, value)
        write_line("set_act_attr_" + name + "=OK")
        return
    except Exception as exc:
        write_line("set_act_attr_" + name + "=WARN " + repr(exc))
    try:
        act_object.SetProperty(name, value)
        write_line("set_act_property_" + name + "=OK")
        return
    except Exception as exc:
        write_line("set_act_property_" + name + "=WARN " + repr(exc))
    raise Exception("Could not set ACT property " + name)

def file_state(label, path):
    write_line(label + "_path=" + str(path))
    if path and os.path.exists(path):
        write_line(label + "_exists=True")
        write_line(label + "_bytes=" + str(os.path.getsize(path)))
        write_line(label + "_sha256=" + sha256(path))
    else:
        write_line(label + "_exists=False")

def copy_if_exists(path, output_name):
    if path and os.path.exists(path):
        dst = os.path.join(RUN_DIR, output_name)
        shutil.copy2(path, dst)
        write_line("copied_" + output_name + "=" + dst)

try:
    mark("journal-started")
    payload = json.loads(PAYLOAD_JSON)
    write_line("status=started")
    write_line("PROJECT_PATH=" + PROJECT_PATH)
    write_line("PROJECT_FILES=" + PROJECT_FILES)
    write_line("FSC_PATH=" + FSC_PATH)
    Open(FilePath=PROJECT_PATH)
    write_line("open_project=OK")

    system1 = find_caeses_system()
    component = system1.GetComponent(Name="id_geom_task3")
    container = system1.GetContainer(ComponentName="id_geom_task3")
    active_dir = container.GetActiveDirectory()
    write_line("active_dir=" + active_dir)
    act_object = GetDataEntity("/id_geom_task3/ACTObject:ACTObject")
    write_line("before_id_caeses_file=" + str(safe_get(act_object, "id_caeses_file", "")))
    write_line("before_caeses_project_name=" + str(safe_get(act_object, "caeses_project_name", "")))
    write_line("before_geometry_name=" + str(safe_get(act_object, "geometry_name", "")))
    set_act_value(act_object, "id_caeses_file", FSC_PATH)
    requested_geometry_name = str(payload.get("geometryName", "propeller_final.sat"))
    write_line("requested_geometry_name=" + requested_geometry_name)
    try:
        set_act_value(act_object, "geometry_name", requested_geometry_name)
    except Exception as exc:
        write_line("geometry_name_set_optional=READ_ONLY_OR_EXTENSION_CONTROLLED " + repr(exc))
    write_line("after_geometry_name=" + str(safe_get(act_object, "geometry_name", "")))

    write_parameter_inventory("before")
    delete_existing_caeses_parameters(container)
    write_parameter_inventory("after_delete")
    try:
        Parameters.SetDesignPointsOutOfDate()
        write_line("set_design_points_out_of_date=OK")
    except Exception as exc:
        write_line("set_design_points_out_of_date=WARNING " + repr(exc))

    component.Update(AllDependencies=True)
    write_line("caeses_component_update=OK")
    write_parameter_inventory("after_update")
    missing_after_update = []
    for row in payload["parameterRows"]:
        key = str(row["Key"])
        index, entity, parameter = find_parameter_by_key(key)
        if parameter is None:
            missing_after_update.append(key)
        else:
            write_line("parameter_ready={0},{1},{2},{3}".format(key, entity, str(safe_get(parameter, "Expression", "")), str(safe_get(parameter, "Value", ""))))
    if missing_after_update:
        raise Exception("Parameters missing after ACT update: " + ", ".join(missing_after_update))

    for row in payload["parameterRows"]:
        key = str(row["Key"])
        expression = str(row["Expression"])
        index, entity, parameter = find_parameter_by_key(key)
        if parameter is None:
            raise Exception("Parameter disappeared before expression set: " + key)
        parameter.Expression = expression
        write_line("parameter_expression_set={0},{1},{2},{3}".format(key, entity, expression, str(safe_get(parameter, "Value", ""))))
    try:
        Parameters.SetDesignPointsOutOfDate()
        write_line("set_design_points_out_of_date_after_expression_set=OK")
    except Exception as exc:
        write_line("set_design_points_out_of_date_after_expression_set=WARNING " + repr(exc))

    component.Update(AllDependencies=True)
    write_line("caeses_component_update_after_expression_set=OK")
    write_parameter_inventory("after_expression_set_update")

    geo_path = str(safe_get(act_object, "caeses_geo_location", ""))
    write_line("caeses_geo_location=" + geo_path)
    file_state("generated_geometry", geo_path)
    generated_geometry_name = os.path.basename(geo_path) if geo_path else ""
    write_line("generated_geometry_name=" + generated_geometry_name)
    if requested_geometry_name and generated_geometry_name.lower() != requested_geometry_name.lower():
        raise Exception("Generated geometry name mismatch: requested {0}, got {1}".format(requested_geometry_name, generated_geometry_name))
    if not (geo_path and os.path.exists(geo_path)):
        raise Exception("Generated geometry file missing: " + str(geo_path))

    geometry1 = system1.GetContainer(ComponentName="Geometry")
    geometry1.SetFile(geo_path)
    write_line("geometry_setfile=OK")
    geometry1.Refresh()
    write_line("geometry_refresh=OK")
    geometry1.Update()
    write_line("geometry_update=OK")
    try:
        props = geometry1.GetGeometryProperties()
        write_line("geometry_file_path=" + str(props.GeometryFilePath))
    except Exception as exc:
        write_line("geometry_file_path=ERR " + repr(exc))

    geo_dir = os.path.dirname(geo_path) if geo_path else ""
    geo_name = os.path.basename(geo_path) if geo_path else ""
    if geo_name:
        copy_if_exists(geo_path, "baseline_" + geo_name)
    if geo_name.lower().endswith(".sat"):
        copy_if_exists(os.path.join(geo_dir, geo_name[:-4] + ".step"), "baseline_" + geo_name[:-4] + ".step")
    copy_if_exists(os.path.join(geo_dir, "propeller_final.sat"), "baseline_propeller_final.sat")
    copy_if_exists(os.path.join(geo_dir, "gearcase_final.sat"), "baseline_gearcase_final.sat")
    copy_if_exists(os.path.join(geo_dir, "propeller_final.step"), "baseline_propeller_final.step")
    copy_if_exists(os.path.join(geo_dir, "gearcase_final.step"), "baseline_gearcase_final.step")
    copy_if_exists(os.path.join(active_dir, "input.fsc"), "baseline_input.fsc")
    copy_if_exists(os.path.join(active_dir, "codex_caeses_act_debug.log"), "baseline_codex_caeses_act_debug.log")
    Save(FilePath=PROJECT_PATH, Overwrite=True)
    write_line("final_save=OK")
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
`$journalText = `$journalText.Replace('__PROJECT__', (`$p.targetProjectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__PROJECT_FILES__', (`$targetFiles -replace '\\', '/'))
`$journalText = `$journalText.Replace('__RUN_DIR__', (`$p.remoteRunDir -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__FSC__', (`$p.fscRemotePath -replace '\\', '\\'))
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
`$summary = [ordered]@{
  runId = '$RunId'
  remoteRunDir = `$p.remoteRunDir
  sourceProjectPath = `$p.sourceProjectPath
  fscRemotePath = `$p.fscRemotePath
  targetProjectPath = `$p.targetProjectPath
  targetFiles = `$targetFiles
  completed = `$completed
  exitCode = if (`$completed) { `$proc.ExitCode } else { `$null }
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  report = if (Test-Path -LiteralPath `$report) { [string](Get-Content -LiteralPath `$report -Raw) } else { "" }
  status = if (Test-Path -LiteralPath `$status) { [string](Get-Content -LiteralPath `$status -Raw) } else { "" }
  targetProjectExists = Test-Path -LiteralPath `$p.targetProjectPath
  stdoutLength = if (Test-Path -LiteralPath `$stdout) { (Get-Item -LiteralPath `$stdout).Length } else { `$null }
  stderr = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -LiteralPath `$stderr -Raw) } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_workbench_native_act_bridge_prep.ps1" | Out-Null

foreach ($name in @(
  "summary.json",
  "caeses44_workbench_native_act_bridge_prep.wbjn",
  "caeses44_workbench_native_act_bridge_prep_report.txt",
  "baseline_installed_propeller_final.sat",
  "baseline_installed_propeller_final.step",
  "baseline_propeller_final.sat",
  "baseline_gearcase_final.sat",
  "baseline_propeller_final.step",
  "baseline_gearcase_final.step",
  "baseline_input.fsc",
  "baseline_codex_caeses_act_debug.log",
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
  $summary | Format-List runId,targetProjectPath,fscRemotePath,completed,exitCode,durationSec,targetProjectExists,status
}
