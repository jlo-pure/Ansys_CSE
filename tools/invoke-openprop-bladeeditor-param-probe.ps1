param(
  [string]$ProjectPath = "C:\ansys_projects\openprop_ndf_parameter_audit_openprop_op_0057_20260522_104124_20260522_182634\OPENPROP_NDF_PARAMETER_AUDIT.wbpj",
  [string]$CandidateRemoteDir = "C:\Users\ohara\codex_cse_runs\openprop_candidates\openprop_op_0057_20260522_104124",
  [string]$NdfFileName = "op_0057_Ansys.ndf",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 600,
  [switch]$FreshImport,
  [switch]$TryPromote,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 60) { throw "TimeoutSec must be at least 60." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "openprop_bladeeditor_param_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

$remoteRunDir = Join-Path (Join-Path ([string]$config.remoteRunRoot) "openprop_bladeeditor_param_probe") $RunId
$remoteProjectDir = Join-Path ([string]$config.ansysProjectsRoot) $RunId
if ($FreshImport.IsPresent) {
  $ProjectPath = Join-Path $remoteProjectDir "OPENPROP_BLADEEDITOR_PARAM_PROBE.wbpj"
}
$remoteNdf = Join-Path $CandidateRemoteDir $NdfFileName
$remoteJournal = Join-Path $remoteRunDir "openprop_bladeeditor_param_probe.wbjn"
$remoteProbeDir = Join-Path $remoteRunDir "probe_output"
$remoteProbeScript = Join-Path $remoteProbeDir "openprop_bladeeditor_param_probe.js"
$remoteProbeLog = Join-Path $remoteProbeDir "openprop_bladeeditor_param_probe.log"
$remoteProbeSummary = Join-Path $remoteProbeDir "openprop_bladeeditor_param_probe_summary.json"
$localRunDir = Join-Path $OutputRoot $RunId
$tryPromoteLiteral = if ($TryPromote.IsPresent) { "true" } else { "false" }
$tryPromotePythonLiteral = if ($TryPromote.IsPresent) { "True" } else { "False" }
$freshImportPythonLiteral = if ($FreshImport.IsPresent) { "True" } else { "False" }

New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$journalPath = Join-Path $localRunDir "openprop_bladeeditor_param_probe.wbjn"
$journal = @"
# encoding: utf-8
# OpenProp NDF-loaded BladeEditor feature parameter probe.

SetScriptVersion(Version="25.2.170")

import os
import traceback

PROJECT_PATH = r"$ProjectPath"
NDF_PATH = r"$remoteNdf"
FRESH_IMPORT = $freshImportPythonLiteral
RUN_DIR = r"$remoteRunDir"
PROBE_DIR = r"$remoteProbeDir"
DM_SCRIPT_PATH = r"$remoteProbeScript"
STATUS_PATH = os.path.join(RUN_DIR, "workbench_status.txt")
ERROR_PATH = os.path.join(RUN_DIR, "workbench_error.txt")


def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


def write_status(message):
    handle = open(STATUS_PATH, "a")
    handle.write(str(message) + "\n")
    handle.close()


def js_string(path):
    return path.replace("\\", "\\\\")


def write_dm_script():
    script = r'''
var TRY_PROMOTE = __TRY_PROMOTE__;
var LOG_PATH = "__LOG__";
var SUMMARY_PATH = "__SUMMARY__";

var fso = CreateActiveXObject("Scripting.FileSystemObject");
var log = fso.OpenTextFile(LOG_PATH, 8, true);
var summary = {
  tryPromote: TRY_PROMOTE,
  agAvailable: false,
  bmAvailable: false,
  modelGenerated: null,
  featureCount: null,
  parameterCountBefore: null,
  parameterCountAfter: null,
  features: [],
  dimensionRefs: [],
  promoteAttempts: [],
  parameterRowsBefore: [],
  parameterRowsAfter: [],
  errors: []
};

function w(msg) {
  log.WriteLine(String(new Date()) + " " + msg);
  log.Close();
  log = fso.OpenTextFile(LOG_PATH, 8, true);
}

function esc(s) {
  if (s === null || typeof(s) == "undefined") return "";
  return String(s).replace(/\\/g, "\\\\").replace(/"/g, "\\\"").replace(/\r/g, " ").replace(/\n/g, " ");
}

function jsonValue(v) {
  if (v === null || typeof(v) == "undefined") return "null";
  if (typeof(v) == "number" || typeof(v) == "boolean") return String(v);
  if (v instanceof Array) {
    var parts = [];
    for (var i = 0; i < v.length; i++) parts.push(jsonValue(v[i]));
    return "[" + parts.join(",") + "]";
  }
  if (typeof(v) == "object") {
    var parts = [];
    for (var k in v) {
      try { parts.push("\"" + esc(k) + "\":" + jsonValue(v[k])); } catch(e) {}
    }
    return "{" + parts.join(",") + "}";
  }
  return "\"" + esc(v) + "\"";
}

function writeSummary() {
  var out = fso.OpenTextFile(SUMMARY_PATH, 2, true);
  out.Write(jsonValue(summary));
  out.Close();
}

function safe(label, fn) {
  try {
    var value = fn();
    w("OK " + label + " :: " + esc(value));
    return value;
  } catch (e) {
    var msg = label + " :: " + e.message;
    w("FAIL " + msg);
    summary.errors.push(msg);
    return null;
  }
}

function paramRows() {
  var rows = [];
  var pm = ag.m.ParameterMgr;
  var count = safe("ParameterMgr.ParamCount", function(){ return pm.ParamCount(); });
  if (count === null) return rows;
  for (var i = 0; i < count; i++) {
    var row = {index: i};
    row.key = safe("ParamKeyByIndex " + i, function(){ return pm.ParamKeyByIndex(i); });
    row.name = safe("ParamNameByIndex " + i, function(){ return pm.ParamNameByIndex(i); });
    row.promoted = safe("IsParamPromoted " + i, function(){ return pm.IsParamPromoted(i); });
    rows.push(row);
  }
  return rows;
}

function methodResult(obj, methodName) {
  try {
    if (typeof(obj[methodName]) == "unknown" || typeof(obj[methodName]) == "function") {
      return String(obj[methodName]());
    }
  } catch(e) {
    return "ERROR " + e.message;
  }
  return "";
}

function propResult(obj, propName) {
  try { return String(obj[propName]); } catch(e) { return "ERROR " + e.message; }
}

function addDimRef(source, featureIndex, featureName, obj, propName) {
  var dim = null;
  var dimType = null;
  try { dim = obj.GetDimensionReference(propName); } catch(e1) {}
  try { dimType = obj.GetDimensionReferenceType(propName); } catch(e2) {}
  if (dim === null || typeof(dim) == "undefined" || String(dim) == "") return false;
  var row = {
    source: source,
    featureIndex: featureIndex,
    featureName: featureName,
    propertyName: propName,
    dimensionReference: String(dim),
    dimensionReferenceType: String(dimType)
  };
  summary.dimensionRefs.push(row);
  if (TRY_PROMOTE) {
    var attempt = {
      source: source,
      featureIndex: featureIndex,
      featureName: featureName,
      propertyName: propName,
      parameterName: String(dim),
      ok: false,
      error: ""
    };
    try {
      obj.SetParameter(propName, String(dim), "", "", "", "", "", String(dim), true);
      attempt.ok = true;
      w("PROMOTED " + source + " feature=" + featureName + " prop=" + propName + " parameter=" + String(dim));
    } catch(e3) {
      attempt.error = e3.message;
      w("PROMOTE_FAIL " + source + " feature=" + featureName + " prop=" + propName + " :: " + e3.message);
    }
    summary.promoteAttempts.push(attempt);
  }
  return true;
}

try {
  w("START OpenProp BladeEditor parameter probe");
  summary.agAvailable = (typeof(ag) != "undefined");
  summary.bmAvailable = (typeof(bm) != "undefined");
  w("ag available=" + summary.agAvailable + " bm available=" + summary.bmAvailable);

  if (!summary.agAvailable) {
    writeSummary();
    throw new Error("DesignModeler ag object is not available.");
  }

  summary.modelGenerated = safe("ag.m.IsModelGenerated", function(){ return ag.m.IsModelGenerated; });
  try {
    if (!ag.m.IsModelGenerated) {
      safe("ag.gui.Regen", function(){ return ag.gui.Regen(); });
    }
  } catch(eRegen) {
    summary.errors.push("regen check :: " + eRegen.message);
  }

  summary.parameterRowsBefore = paramRows();
  summary.parameterCountBefore = summary.parameterRowsBefore.length;

  var candidateProps = [
    "Value", "CoordX", "CoordY",
    "ThetaAtRef", "ThetaBetaAtLE", "ThetaBetaAtTE",
    "HubExtension", "ShroudExtension",
    "LERatioAtHub", "LERatioAtShroud", "TERatioAtHub", "TERatioAtShroud",
    "HubLEGap", "HubTEGap", "HubButtonRadius",
    "ShroudLEGap", "ShroudTEGap", "ShroudButtonRadius",
    "RotationAngle", "RotationBaseX", "RotationBaseY", "RotationBaseZ",
    "RotationEndX", "RotationEndY", "RotationEndZ",
    "Pitch", "Chord", "Angle", "Beta", "Theta", "Rake", "Skew", "Radius", "Diameter",
    "NumPtAlongBlade", "NumPtForLE", "NumPtForTE"
  ];

  var count = safe("ag.fm.FeatureCount", function(){ return ag.fm.FeatureCount; });
  summary.featureCount = count;
  if (count !== null) {
    for (var i = 0; i < count; i++) {
      var f = safe("ag.fm.Feature " + i, function(){ return ag.fm.Feature(i); });
      if (f === null) continue;
      var row = {
        index: i,
        value: String(f),
        name: propResult(f, "Name"),
        featureType: methodResult(f, "FeatureType"),
        isGenerated: methodResult(f, "IsGenerated"),
        isActive: methodResult(f, "IsActive"),
        isSuppressed: methodResult(f, "isSuppressed"),
        state: propResult(f, "State"),
        bmClientAvailable: false,
        bmClientValue: "",
        bmClientFeatureType: "",
        bmClientName: ""
      };
      var client = null;
      if (summary.bmAvailable) {
        client = safe("bmGetBMClient " + i, function(){ return bmGetBMClient(f); });
        if (client !== null) {
          row.bmClientAvailable = true;
          row.bmClientValue = String(client);
          row.bmClientFeatureType = propResult(client, "FeatureType");
          row.bmClientName = propResult(client, "Name");
        }
      }
      summary.features.push(row);

      for (var p = 0; p < candidateProps.length; p++) {
        addDimRef("host", i, row.name, f, candidateProps[p]);
      }
      if (client !== null) {
        for (var q = 0; q < candidateProps.length; q++) {
          try {
            var cdim = client.GetDimensionReferenceByName(candidateProps[q]);
            if (cdim !== null && typeof(cdim) != "undefined" && String(cdim) != "") {
              summary.dimensionRefs.push({
                source: "bmClient",
                featureIndex: i,
                featureName: row.name,
                propertyName: candidateProps[q],
                dimensionReference: String(cdim),
                dimensionReferenceType: ""
              });
            }
          } catch(eClientDim) {}
        }
      }
    }
  }

  if (TRY_PROMOTE) {
    safe("ParameterMgr.UpdateCAD", function(){ return ag.m.ParameterMgr.UpdateCAD(); });
    safe("ag.m.Regen", function(){ return ag.m.Regen(); });
  }
  summary.parameterRowsAfter = paramRows();
  summary.parameterCountAfter = summary.parameterRowsAfter.length;
  writeSummary();
  w("DONE");
} catch(e) {
  summary.errors.push("FATAL :: " + e.message);
  writeSummary();
  w("FATAL " + e.message);
}
'''.replace("__TRY_PROMOTE__", "$tryPromoteLiteral").replace("__LOG__", js_string(r"$remoteProbeLog")).replace("__SUMMARY__", js_string(r"$remoteProbeSummary"))
    handle = open(DM_SCRIPT_PATH, "w")
    handle.write(script)
    handle.close()


try:
    ensure_dir(RUN_DIR)
    ensure_dir(PROBE_DIR)
    for path in [STATUS_PATH, ERROR_PATH]:
        if os.path.isfile(path):
            os.remove(path)
    write_status("START OpenProp BladeEditor parameter probe")
    write_status("Project: " + PROJECT_PATH)
    write_status("FreshImport: " + str(FRESH_IMPORT))
    write_status("NDF: " + NDF_PATH)
    write_status("TryPromote: " + str($tryPromotePythonLiteral))
    write_dm_script()

    geom = None
    if FRESH_IMPORT:
        template = GetTemplate(TemplateName="Geometry")
        system = template.CreateSystem()
        geom = system.GetContainer(ComponentName="Geometry")
        write_status("Created fresh Geometry system: " + str(system))
        geom.SetFile(NDF_PATH)
        write_status("SetFile complete")
        try:
            system.Update(AllDependencies=True)
            write_status("System update complete")
        except Exception as e_update:
            write_status("System update warning: " + str(e_update))
            try:
                geom.Update()
                write_status("Geometry update complete")
            except Exception as e_geom_update:
                write_status("Geometry update warning: " + str(e_geom_update))
        Save(FilePath=PROJECT_PATH, Overwrite=True)
        write_status("Fresh project saved before DM probe")
    else:
        for system in GetAllSystems():
            try:
                geom = system.GetComponent(Name="Geometry").GetContainer()
                write_status("Using geometry system: " + str(system))
                break
            except Exception:
                pass
    if geom is None:
        raise Exception("No Geometry container found.")

    ran = False
    for label, fn in [
        ("Geometry.RunScript(path)", lambda: geom.RunScript(DM_SCRIPT_PATH)),
        ("Geometry.RunScript(FilePath=path)", lambda: geom.RunScript(FilePath=DM_SCRIPT_PATH)),
        ("Geometry.RunScript(ScriptFile=path)", lambda: geom.RunScript(ScriptFile=DM_SCRIPT_PATH)),
    ]:
        if ran:
            break
        write_status("TRY " + label)
        try:
            result = fn()
            write_status("OK " + label + " result=" + str(result))
            ran = True
        except Exception as e:
            write_status("FAIL " + label + " :: " + str(e))
            write_status(traceback.format_exc())
    Save(FilePath=PROJECT_PATH, Overwrite=True)
    write_status("SAVED")
except Exception as e:
    ensure_dir(RUN_DIR)
    handle = open(ERROR_PATH, "w")
    handle.write(str(e) + "\n")
    handle.write(traceback.format_exc())
    handle.close()
    write_status("ERROR: " + str(e))
    raise
"@

Set-Content -LiteralPath $journalPath -Value $journal -Encoding UTF8

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
New-Item -ItemType Directory -Force -Path '$remoteProbeDir' | Out-Null
New-Item -ItemType Directory -Force -Path '$remoteProjectDir' | Out-Null
if ('$($FreshImport.IsPresent)' -ne 'True' -and -not (Test-Path -LiteralPath '$ProjectPath')) { throw 'Project not found: $ProjectPath' }
if ('$($FreshImport.IsPresent)' -eq 'True' -and -not (Test-Path -LiteralPath '$remoteNdf')) { throw 'NDF not found: $remoteNdf' }
"@ | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $journalPath -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  runWb2 = [string]$config.runWb2Exe
  projectPath = $ProjectPath
  freshImport = [bool]$FreshImport.IsPresent
  remoteRunDir = $remoteRunDir
  remoteJournal = $remoteJournal
  timeoutSec = $TimeoutSec
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'
`$info = Join-Path `$p.remoteRunDir 'run-info.txt'
`$summary = Join-Path `$p.remoteRunDir 'summary.json'
if (-not (Test-Path -LiteralPath `$p.runWb2)) { throw "RunWB2 not found: `$(`$p.runWb2)" }
if (-not [bool]`$p.freshImport -and -not (Test-Path -LiteralPath `$p.projectPath)) { throw "Project not found: `$(`$p.projectPath)" }
if (-not (Test-Path -LiteralPath `$p.remoteJournal)) { throw "Journal not found: `$(`$p.remoteJournal)" }
@(
  "Started: `$(Get-Date -Format o)",
  "RunWB2: `$(`$p.runWb2)",
  "Project: `$(`$p.projectPath)",
  "FreshImport: `$(`$p.freshImport)",
  "Journal: `$(`$p.remoteJournal)",
  "TimeoutSec: `$(`$p.timeoutSec)"
) | Set-Content -LiteralPath `$info -Encoding ASCII

function Get-ChildProcessIds {
  param([int]`$ParentId)
  `$children = @(Get-CimInstance Win32_Process | Where-Object { [int]`$_.ParentProcessId -eq `$ParentId })
  foreach (`$child in `$children) {
    [int]`$child.ProcessId
    Get-ChildProcessIds -ParentId ([int]`$child.ProcessId)
  }
}

function Stop-ProcessTree {
  param([int]`$RootProcessId)
  `$ids = @()
  `$ids += @(Get-ChildProcessIds -ParentId `$RootProcessId)
  `$ids += `$RootProcessId
  `$stopped = @()
  foreach (`$id in (`$ids | Select-Object -Unique | Sort-Object -Descending)) {
    `$proc = Get-Process -Id `$id -ErrorAction SilentlyContinue
    if (-not `$proc) { continue }
    Stop-Process -Id `$id -Force -ErrorAction SilentlyContinue
    `$stopped += [pscustomobject]@{ ProcessId = `$id; Name = `$proc.ProcessName }
  }
  return `$stopped
}

`$sw = [Diagnostics.Stopwatch]::StartNew()
`$timedOut = `$false
`$stopped = @()
`$exit = 0
try {
  `$projectDir = Split-Path -Parent `$p.projectPath
  `$args = if ([bool]`$p.freshImport) { @('-R', `$p.remoteJournal, '-X') } else { @('-F', `$p.projectPath, '-R', `$p.remoteJournal, '-X') }
  `$proc = Start-Process -FilePath `$p.runWb2 -ArgumentList `$args -WorkingDirectory `$projectDir -NoNewWindow -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
  if (-not `$proc.WaitForExit([Math]::Max(1, [int]`$p.timeoutSec) * 1000)) {
    `$timedOut = `$true
    `$stopped = @(Stop-ProcessTree -RootProcessId `$proc.Id)
  }
  `$proc.Refresh()
  `$exit = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { [int]`$proc.ExitCode } else { 0 }
}
catch {
  `$exit = 9998
  `$_.Exception.ToString() | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
`$sw.Stop()
[pscustomobject]@{
  ExitCode = `$exit
  TimedOut = `$timedOut
  ElapsedSec = [math]::Round(`$sw.Elapsed.TotalSeconds, 2)
  RemoteRunDir = `$p.remoteRunDir
  Project = `$p.projectPath
  Journal = `$p.remoteJournal
  WorkbenchStatusExists = Test-Path -LiteralPath (Join-Path `$p.remoteRunDir 'workbench_status.txt')
  WorkbenchErrorExists = Test-Path -LiteralPath (Join-Path `$p.remoteRunDir 'workbench_error.txt')
  ProbeSummaryExists = Test-Path -LiteralPath (Join-Path `$p.remoteRunDir 'probe_output\openprop_bladeeditor_param_probe_summary.json')
  StoppedProcesses = @(`$stopped)
} | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath `$summary -Encoding ASCII
"@

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_openprop_bladeeditor_param_probe.ps1" | Out-Null

foreach ($name in @("summary.json", "run-info.txt", "runwb2.stdout.txt", "runwb2.stderr.txt", "workbench_status.txt", "workbench_error.txt")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}
foreach ($name in @("openprop_bladeeditor_param_probe.js", "openprop_bladeeditor_param_probe.log", "openprop_bladeeditor_param_probe_summary.json")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteProbeDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "summary.json"
$summary = if (Test-Path -LiteralPath $summaryPath) { Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json } else { $null }
$probeSummaryPath = Join-Path $localRunDir "openprop_bladeeditor_param_probe_summary.json"
$probeSummary = if (Test-Path -LiteralPath $probeSummaryPath) { Get-Content -Raw -LiteralPath $probeSummaryPath | ConvertFrom-Json } else { $null }

if ($PassThru) {
  return [pscustomobject]@{
    RunSummary = $summary
    ProbeSummary = $probeSummary
    LocalRunDir = $localRunDir
  }
}

Write-Host "Local output dir: $localRunDir"
if ($summary) { $summary | Format-List }
if ($probeSummary) {
  Write-Host "ag available: $($probeSummary.agAvailable)"
  Write-Host "bm available: $($probeSummary.bmAvailable)"
  Write-Host "features: $($probeSummary.featureCount)"
  Write-Host "dimension refs: $(@($probeSummary.dimensionRefs).Count)"
  Write-Host "promote attempts: $(@($probeSummary.promoteAttempts).Count)"
  Write-Host "parameters before/after: $($probeSummary.parameterCountBefore) / $($probeSummary.parameterCountAfter)"
}
