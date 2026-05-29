param(
  [string]$JsonOut = "C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP_TOPOLOGY_AUDIT_20260527.json",
  [string]$CsvOut = "C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP_TOPOLOGY_AUDIT_20260527.csv",
  [string]$FreeCadCmd = "",
  [string]$ProbePoint = "188.525513,26.455306,28.158678",
  [int]$ClosestCount = 8,
  [switch]$FailOnError
)

$ErrorActionPreference = "Stop"

$builder = Join-Path $PSScriptRoot "build-caeses44-tip-topology-audit.py"
if (-not (Test-Path -LiteralPath $builder)) {
  throw "Audit builder not found: $builder"
}

if ([string]::IsNullOrWhiteSpace($FreeCadCmd)) {
  $freeCadCommand = Get-Command freecadcmd -ErrorAction SilentlyContinue
  if ($freeCadCommand) {
    $FreeCadCmd = $freeCadCommand.Source
  }
  else {
    $knownPath = "C:\Users\ohara\AppData\Local\Programs\FreeCAD 1.1\bin\freecadcmd.exe"
    if (Test-Path -LiteralPath $knownPath) {
      $FreeCadCmd = $knownPath
    }
  }
}

if ([string]::IsNullOrWhiteSpace($FreeCadCmd) -or -not (Test-Path -LiteralPath $FreeCadCmd)) {
  throw "FreeCADCmd was not found. Pass -FreeCadCmd with the full path."
}

$cases = @(
  "baseline_prop=C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_step_export_syntax_probe_20260527_024022\caeses_15x23p_final_exportStep.step",
  "baseline_domain=C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_15x23p_full_openwater_20260527_1009\caeses44_15x23p_openwater_domain.step",
  "skew_low_prop=C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_micro_skew_low005_step_20260527_1559\micro_skew_low005_final.step",
  "skew_low_domain=C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_15x23p_micro_skew_low005_openwater_20260527_1559\caeses44_15x23p_openwater_domain.step",
  "skew_high_prop=C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_15x23p_micro_skew_high005_step_20260527_1603\micro_skew_high005_final.step",
  "skew_high_domain=C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_15x23p_micro_skew_high005_openwater_20260527_1603\caeses44_15x23p_openwater_domain.step"
)

foreach ($case in $cases) {
  $path = $case.Split("=", 2)[1]
  if (-not (Test-Path -LiteralPath $path)) {
    throw "Audit STEP input not found: $path"
  }
}

$argv = @($builder)
foreach ($case in $cases) {
  $argv += @("--case", $case)
}
$argv += @("--probe-point", $ProbePoint, "--json-out", $JsonOut, "--csv-out", $CsvOut, "--closest-count", [string]$ClosestCount)

$pyArgv = $argv | ConvertTo-Json -Compress
$launcher = @"
import json, sys
sys.argv = json.loads(r'''$pyArgv''')
exec(open(r'''$builder''', 'r', encoding='utf-8').read())
"@

$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
  $freeCadOutput = $launcher | & $FreeCadCmd -c 2>&1
  $freeCadExit = $LASTEXITCODE
}
finally {
  $ErrorActionPreference = $previousErrorActionPreference
}

$result = [pscustomobject]@{
  generatedAtLocal = (Get-Date).ToString("s")
  status = if ($freeCadExit -eq 0 -and (Test-Path -LiteralPath $JsonOut) -and (Test-Path -LiteralPath $CsvOut)) { "pass" } else { "fail" }
  jsonOut = $JsonOut
  csvOut = $CsvOut
  freeCadCmd = $FreeCadCmd
  freeCadExitCode = $freeCadExit
  freeCadOutput = @($freeCadOutput | ForEach-Object { [string]$_ })
}

$result | Format-List generatedAtLocal,status,jsonOut,csvOut,freeCadExitCode
if ($FailOnError -and $result.status -ne "pass") {
  exit 1
}
