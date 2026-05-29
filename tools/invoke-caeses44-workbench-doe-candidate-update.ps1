param(
  [string]$SourceProjectPath = "C:\ansys_projects\caeses44_propeller_15x23p_doe_screening_20260527_1255\CAESES44_PROPELLER_15X23P_DOE_SCREENING.wbpj",
  [string]$TargetProjectRoot = "",
  [string]$TargetProjectName = "CAESES44_PROPELLER_15X23P_DP_GATE.wbpj",
  [string]$CandidateLabel = "DP_PITCH_HIGH",
  [int]$CandidateIndex = -1,
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "workbench_runs"),
  [string]$RunId = "",
  [int]$TimeoutSec = 1200,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

if ($TimeoutSec -lt 120) { throw "TimeoutSec must be at least 120." }
if (-not $RunId) {
  $RunId = "caeses44_15x23p_doe_candidate_update_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}
if ([string]::IsNullOrWhiteSpace($TargetProjectRoot)) {
  $TargetProjectRoot = "C:\ansys_projects\$RunId"
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_workbench_doe_candidate_update"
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
  candidateLabel = $CandidateLabel
  candidateIndex = $CandidateIndex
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
if (-not (Test-Path -LiteralPath `$p.sourceProjectPath)) { throw "Source project not found: `$(`$p.sourceProjectPath)" }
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

`$journal = Join-Path `$p.remoteRunDir 'caeses44_workbench_doe_candidate_update.wbjn'
`$report = Join-Path `$p.remoteRunDir 'caeses44_workbench_doe_candidate_update_report.txt'
`$status = Join-Path `$p.remoteRunDir 'status.txt'
`$stdout = Join-Path `$p.remoteRunDir 'runwb2.stdout.txt'
`$stderr = Join-Path `$p.remoteRunDir 'runwb2.stderr.txt'

`$journalText = @'
# encoding: utf-8
SetScriptVersion(Version="25.2.170")
import fnmatch, hashlib, os, shutil, traceback

REPORT = r"__REPORT__"
STATUS = r"__STATUS__"
PROJECT_PATH = r"__PROJECT__"
PROJECT_FILES = r"__PROJECT_FILES__"
RUN_DIR = r"__RUN_DIR__"
CANDIDATE_LABEL = "__CANDIDATE_LABEL__"
CANDIDATE_INDEX = __CANDIDATE_INDEX__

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

def describe_design_points(points):
    for idx, dp in enumerate(points):
        fields = []
        for name in ("DisplayText", "Name", "Note", "UpdateOrder", "Retained", "Exported"):
            fields.append(name + "=" + str(safe_get(dp, name, "")))
        write_line("design_point[{0}] ".format(idx) + "; ".join(fields))

def pick_design_point(points):
    if CANDIDATE_INDEX >= 0:
        if CANDIDATE_INDEX >= len(points):
            raise Exception("CandidateIndex out of range")
        return CANDIDATE_INDEX, points[CANDIDATE_INDEX]
    needle = CANDIDATE_LABEL.lower()
    for idx, dp in enumerate(points):
        text = " ".join([
            str(safe_get(dp, "DisplayText", "")),
            str(safe_get(dp, "Name", "")),
            str(safe_get(dp, "Note", "")),
        ]).lower()
        if needle in text:
            return idx, dp
    raise Exception("Candidate label not found: " + CANDIDATE_LABEL)

def find_files(root, filename):
    matches = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            if fnmatch.fnmatch(name, filename):
                matches.append(os.path.join(dirpath, name))
    return matches

def copy_latest(root, filename, output_name):
    paths = [p for p in find_files(root, filename) if os.path.isfile(p)]
    if not paths:
        write_line(output_name + "_found=False")
        return None
    paths.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    src = paths[0]
    dst = os.path.join(RUN_DIR, output_name)
    shutil.copy2(src, dst)
    write_line(output_name + "_found=True")
    write_line(output_name + "_source=" + src)
    write_line(output_name + "_copy=" + dst)
    write_line(output_name + "_bytes=" + str(os.path.getsize(src)))
    write_line(output_name + "_sha256=" + sha256(src))
    return src

try:
    mark("journal-started")
    write_line("status=started")
    write_line("project_path=" + PROJECT_PATH)
    write_line("project_files=" + PROJECT_FILES)
    write_line("candidate_label=" + CANDIDATE_LABEL)
    write_line("candidate_index_request=" + str(CANDIDATE_INDEX))
    Open(FilePath=PROJECT_PATH)
    write_line("open_project=OK")
    points = list(Parameters.GetAllDesignPoints())
    write_line("design_point_count=" + str(len(points)))
    describe_design_points(points)
    selected_index, selected = pick_design_point(points)
    write_line("selected_index=" + str(selected_index))
    write_line("selected_display=" + str(safe_get(selected, "DisplayText", "")))
    write_line("selected_note=" + str(safe_get(selected, "Note", "")))
    UpdateAllDesignPoints(DesignPoints=[selected])
    write_line("update_design_point=OK")
    Save(FilePath=PROJECT_PATH, Overwrite=True)
    write_line("save_project=OK")
    copy_latest(PROJECT_FILES, "propeller_final.sat", "candidate_propeller_final.sat")
    copy_latest(PROJECT_FILES, "input.fsc", "candidate_input.fsc")
    copy_latest(PROJECT_FILES, "codex_caeses_act_debug.log", "candidate_codex_caeses_act_debug.log")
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
`$journalText = `$journalText.Replace('__PROJECT__', (`$p.targetProjectPath -replace '\\', '/'))
`$journalText = `$journalText.Replace('__PROJECT_FILES__', (`$targetFiles -replace '\\', '/'))
`$journalText = `$journalText.Replace('__RUN_DIR__', (`$p.remoteRunDir -replace '\\', '\\'))
`$journalText = `$journalText.Replace('__CANDIDATE_LABEL__', `$p.candidateLabel)
`$journalText = `$journalText.Replace('__CANDIDATE_INDEX__', [string]`$p.candidateIndex)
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
  targetProjectPath = `$p.targetProjectPath
  candidateLabel = `$p.candidateLabel
  candidateIndex = `$p.candidateIndex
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

Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteRunDir -ScriptName "run_caeses44_workbench_doe_candidate_update.ps1" | Out-Null

foreach ($name in @(
  "summary.json",
  "caeses44_workbench_doe_candidate_update.wbjn",
  "caeses44_workbench_doe_candidate_update_report.txt",
  "candidate_propeller_final.sat",
  "candidate_input.fsc",
  "candidate_codex_caeses_act_debug.log",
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
  $summary | Format-List runId,candidateLabel,targetProjectPath,completed,exitCode,durationSec,targetProjectExists,status
}
