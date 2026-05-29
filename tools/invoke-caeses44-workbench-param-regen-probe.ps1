param(
  [string]$ProjectPath = "C:\ansys_projects\caeses44_propeller_15x23p_act_bridge_20260527_0127\CAESES44_PROPELLER_ACT_SETFILE.wbpj",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [string]$ParameterEntity = "/Parameters/Parameter:P1",
  [string]$AdapterEntity = "/id_geom_task3/ParameterAdapter1:ParameterAdapter1",
  [string]$VariantExpression = "0.035",
  [string]$RestoreExpression = "0.03",
  [int]$TimeoutSec = 900,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }
if (-not $RunId) {
  $RunId = "caeses44_workbench_param_regen_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_workbench_param_regen"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  runWb2Exe = [string]$config.runWb2Exe
  projectPath = $ProjectPath
  remoteRunDir = $remoteRunDir
  parameterEntity = $ParameterEntity
  adapterEntity = $AdapterEntity
  actEntity = "/id_geom_task3/ACTObject:ACTObject"
  variantExpression = $VariantExpression
  restoreExpression = $RestoreExpression
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.runWb2Exe)) { throw "RunWB2 not found: `$(`$p.runWb2Exe)" }
if (-not (Test-Path -LiteralPath `$p.projectPath)) { throw "Project not found: `$(`$p.projectPath)" }
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null

`$journal = Join-Path `$p.remoteRunDir 'caeses44_workbench_param_regen_probe.wbjn'
`$report = Join-Path `$p.remoteRunDir 'caeses44_workbench_param_regen_probe_report.txt'
`$status = Join-Path `$p.remoteRunDir 'status.txt'
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'

`$journalText = @'
# encoding: utf-8
SetScriptVersion(Version="25.2.170")
import os, shutil, hashlib, traceback, time

REPORT = r"__REPORT__"
STATUS = r"__STATUS__"
PROJECT_PATH = r"__PROJECT__"
RUN_DIR = r"__RUN_DIR__"
PARAM_ENTITY = "__PARAM_ENTITY__"
ADAPTER_ENTITY = "__ADAPTER_ENTITY__"
ACT_ENTITY = "__ACT_ENTITY__"
VARIANT_EXPRESSION = "__VARIANT_EXPRESSION__"
RESTORE_EXPRESSION = "__RESTORE_EXPRESSION__"

def write_line(text):
    folder = os.path.dirname(REPORT)
    if folder and not os.path.exists(folder):
        os.makedirs(folder)
    with open(REPORT, "a") as fh:
        fh.write(str(text) + "\n")

def mark(text):
    with open(STATUS, "a") as fh:
        fh.write(str(text) + "\n")

def safe_get(obj, name):
    try:
        return getattr(obj, name)
    except Exception as exc:
        return "<unavailable: " + repr(exc) + ">"

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def file_state(label, path):
    if not path or not os.path.exists(path):
        write_line(label + "_exists=False")
        return {"exists": False, "path": path}
    stat = os.stat(path)
    digest = sha256(path)
    write_line(label + "_exists=True")
    write_line(label + "_path=" + path)
    write_line(label + "_bytes=" + str(stat.st_size))
    write_line(label + "_mtime=" + time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime)))
    write_line(label + "_sha256=" + digest)
    return {"exists": True, "path": path, "bytes": stat.st_size, "sha256": digest}

def copy_evidence(src, name):
    if src and os.path.exists(src):
        dst = os.path.join(RUN_DIR, name)
        shutil.copy2(src, dst)
        write_line("copied_" + name + "=" + dst)

def find_caeses_system():
    systems = GetAllSystems()
    names = []
    for sys in systems:
        try:
            names.append(str(sys.Name))
        except Exception:
            names.append(str(sys))
        try:
            sys.GetComponent(Name="id_geom_task3")
            write_line("selected_system=" + str(safe_get(sys, "Name")))
            write_line("all_systems=" + ",".join(names))
            return sys
        except Exception:
            pass
    write_line("all_systems=" + ",".join(names))
    raise Exception("No system with component id_geom_task3 found")

def describe_parameters():
    found = 0
    for index in range(1, 33):
        entity = "/Parameters/Parameter:P" + str(index)
        try:
            parameter = GetDataEntity(entity)
        except Exception:
            continue
        found += 1
        write_line("parameter[" + str(index) + "].entity=" + entity)
        write_line("parameter[" + str(index) + "].DisplayText=" + str(safe_get(parameter, "DisplayText")))
        write_line("parameter[" + str(index) + "].Expression=" + str(safe_get(parameter, "Expression")))
        write_line("parameter[" + str(index) + "].Value=" + str(safe_get(parameter, "Value")))
    write_line("parameter_count=" + str(found))

def update_caeses_and_geometry(system1, component, container, act_object, label):
    parameter = GetDataEntity(PARAM_ENTITY)
    adapter = GetDataEntity(ADAPTER_ENTITY)
    write_line(label + "_parameter_expression_before_update=" + str(safe_get(parameter, "Expression")))
    write_line(label + "_adapter_value_before_update=" + str(safe_get(adapter, "Value")))
    component.Update(AllDependencies=True)
    geo_path = str(act_object.caeses_geo_location)
    write_line(label + "_caeses_geo_location=" + geo_path)
    geometry1 = system1.GetContainer(ComponentName="Geometry")
    geometry1.SetFile(geo_path)
    geometry1.Refresh()
    geometry1.Update()
    try:
        props = geometry1.GetGeometryProperties()
        write_line(label + "_geometry_file_path=" + str(props.GeometryFilePath))
    except Exception as exc:
        write_line(label + "_geometry_file_path=ERR " + repr(exc))
    return geo_path

try:
    mark("journal-started")
    write_line("status=started")
    write_line("PROJECT_PATH=" + PROJECT_PATH)
    write_line("RUN_DIR=" + RUN_DIR)
    write_line("PARAM_ENTITY=" + PARAM_ENTITY)
    write_line("ADAPTER_ENTITY=" + ADAPTER_ENTITY)
    write_line("VARIANT_EXPRESSION=" + VARIANT_EXPRESSION)
    write_line("RESTORE_EXPRESSION=" + RESTORE_EXPRESSION)

    Open(FilePath=PROJECT_PATH)
    write_line("open_project=OK")
    system1 = find_caeses_system()
    component = system1.GetComponent(Name="id_geom_task3")
    container = system1.GetContainer(ComponentName="id_geom_task3")
    act_object = GetDataEntity(ACT_ENTITY)
    parameter = GetDataEntity(PARAM_ENTITY)
    adapter = GetDataEntity(ADAPTER_ENTITY)

    describe_parameters()
    write_line("target_parameter_display_text=" + str(safe_get(parameter, "DisplayText")))
    write_line("original_parameter_expression=" + str(safe_get(parameter, "Expression")))
    write_line("original_parameter_value=" + str(safe_get(parameter, "Value")))
    write_line("adapter_parameter_name=" + str(safe_get(adapter, "ParameterName")))
    write_line("adapter_original_value=" + str(safe_get(adapter, "Value")))

    baseline_path = str(act_object.caeses_geo_location)
    baseline_state = file_state("baseline", baseline_path)
    copy_evidence(baseline_path, "baseline_propeller_final.sat")

    parameter.Expression = VARIANT_EXPRESSION
    write_line("variant_parameter_expression_set=" + str(safe_get(parameter, "Expression")))
    variant_path = update_caeses_and_geometry(system1, component, container, act_object, "variant")
    variant_state = file_state("variant", variant_path)
    copy_evidence(variant_path, "variant_propeller_final.sat")
    active_dir = container.GetActiveDirectory()
    copy_evidence(os.path.join(active_dir, "input.fsc"), "variant_input.fsc")
    copy_evidence(os.path.join(active_dir, "codex_caeses_act_debug.log"), "variant_codex_caeses_act_debug.log")

    changed = bool(baseline_state.get("sha256") and variant_state.get("sha256") and baseline_state.get("sha256") != variant_state.get("sha256"))
    write_line("variant_hash_changed=" + str(changed))

    parameter.Expression = RESTORE_EXPRESSION
    write_line("restore_parameter_expression_set=" + str(safe_get(parameter, "Expression")))
    restore_path = update_caeses_and_geometry(system1, component, container, act_object, "restore")
    restore_state = file_state("restore", restore_path)
    copy_evidence(restore_path, "restore_propeller_final.sat")
    copy_evidence(os.path.join(active_dir, "input.fsc"), "restore_input.fsc")
    restore_same_bytes = bool(baseline_state.get("bytes") and restore_state.get("bytes") and baseline_state.get("bytes") == restore_state.get("bytes"))
    write_line("restore_bytes_match_baseline=" + str(restore_same_bytes))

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

`$journalText = `$journalText.Replace('__REPORT__', (`$report -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__STATUS__', (`$status -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__PROJECT__', (`$p.projectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__RUN_DIR__', (`$p.remoteRunDir -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__PARAM_ENTITY__', `$p.parameterEntity)
`$journalText = `$journalText.Replace('__ADAPTER_ENTITY__', `$p.adapterEntity)
`$journalText = `$journalText.Replace('__ACT_ENTITY__', `$p.actEntity)
`$journalText = `$journalText.Replace('__VARIANT_EXPRESSION__', `$p.variantExpression)
`$journalText = `$journalText.Replace('__RESTORE_EXPRESSION__', `$p.restoreExpression)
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
  projectPath = `$p.projectPath
  parameterEntity = `$p.parameterEntity
  adapterEntity = `$p.adapterEntity
  variantExpression = `$p.variantExpression
  restoreExpression = `$p.restoreExpression
  pid = `$proc.Id
  completed = `$completed
  exitCode = if (`$completed) { `$proc.ExitCode } else { `$null }
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  report = if (Test-Path -LiteralPath `$report) { [string](Get-Content -LiteralPath `$report -Raw) } else { "" }
  status = if (Test-Path -LiteralPath `$status) { [string](Get-Content -LiteralPath `$status -Raw) } else { "" }
  stdoutLength = if (Test-Path -LiteralPath `$stdout) { (Get-Item -LiteralPath `$stdout).Length } else { `$null }
  stderr = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -LiteralPath `$stderr -Raw) } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir 'summary.json') -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_workbench_param_regen_probe.ps1" | Out-Null

foreach ($name in @(
  "summary.json",
  "caeses44_workbench_param_regen_probe.wbjn",
  "caeses44_workbench_param_regen_probe_report.txt",
  "status.txt",
  "runwb2.stdout.txt",
  "runwb2.stderr.txt",
  "baseline_propeller_final.sat",
  "variant_propeller_final.sat",
  "restore_propeller_final.sat",
  "variant_input.fsc",
  "restore_input.fsc",
  "variant_codex_caeses_act_debug.log"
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
if ($summary) { $summary | Format-List runId,projectPath,parameterEntity,adapterEntity,variantExpression,restoreExpression,completed,exitCode,durationSec,status }
