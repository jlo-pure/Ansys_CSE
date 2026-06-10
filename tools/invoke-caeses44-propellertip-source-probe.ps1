param(
  [string]$PropFdbRemotePath = "C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb",
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "caeses_runs"),
  [string]$RunId = "",
  [string]$CaesesCrtExe = "C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\bin\win64\CAESES_crt.exe",
  [string]$FreeCadCmd = "",
  [int]$TimeoutSec = 240,
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function New-PropellertipSource {
  param(
    [Parameter(Mandatory=$true)][string]$TerminalBlock,
    [Parameter(Mandatory=$true)][int]$VDegree
  )
  $template = @'
// ***************************************
// CAESES Feature Definition
// Author: FRIENDSHIP SYSTEMS | jp, cf
// ***************************************

// expect a generic blade or similar normalized surface
// where the v-direction is the radial direction
// and the u-direction the section-wise one

bool showAll(false)

imagecurve bladecurve(surface.getEdge2()).setVisible(showAll)

double refPos1(bladecurve.getParameterAtArcLength(0.25))
double refPos2(bladecurve.getParameterAtArcLength(0.75))

point p1tmp(bladecurve.getPos(refPos1)).setVisible(showAll)
point p2tmp(bladecurve.getpos(refPos2)).setVisible(showAll)

line dom1([refPos1,0,0],[refPos1,1,0]).setVisible(showAll)
surfacecurve surfCurve1(dom1,surface).setVisible(showAll)

line dom2([refPos2,0,0],[refPos2,1,0]).setVisible(showAll)
surfacecurve surfCurve2(dom2,surface).setVisible(showAll)

point Pmid(surfCurve1:end-(surfCurve1:end-surfCurve2:end)*0.5).setVisible(showAll)

double factor(100)

point ps1(surfCurve1:end+surfCurve1.gettanvec(1)*factor).setVisible(showAll)
point ps2(surfCurve2:end+surfCurve2.gettanvec(1)*factor).setVisible(showAll)
point singTmp(ps1-(ps1-ps2)*0.5)

line ext1(Pmid,singTmp).setVisible(showAll)

point singularityPoint(ext1.getpos(ext1.getParameterAtRadius(radius))).setVisible(showAll)

vector pn([singularityPoint:x,singularityPoint:y,0])

nurbssurface nurbs( surface )
nurbs.setVisible(showAll)

unsigned nu( nurbs.getNumberOfPointsUDir() )
unsigned nv( nurbs.getNumberOfPointsVDir() )

objectlist last    ( nurbs.getPointsOfColumn(nv-1) )
objectlist previous( nurbs.getPointsOfColumn(nv-2) )

unsigned nlp( last.getCount() )

objectlist columns()

loop (nlp)
  
  beginPersistentSection()
  
  point tmp1( last.at($$i).castto(FVector3) )
  point tmp2( previous.at($$i).castto(FVector3) )
  
  fvector3 dir( tmp1 - tmp2 )
  
  double A( dotproduct( dir, pn ) )
  double B( dotproduct( pn,  singularityPoint ) - dotproduct( pn, tmp1 ) )
  
  double tp( B / A )
  
  point is( tmp1 + dir * tp )
  
  line conn( tmp1, is )
  
  objectlist row()
  
  row.add( tmp1 )
  row.add( is   )
__TERMINAL_BLOCK__
  
  columns.add(row)
  
__VISUAL_BLOCK__
  
  tmp1.setVisible(showall)
  tmp2.setVisible(showall)
  
  tmp3.setColor(200,200,200)
  tmp3.setVisible(showall)
  
  is.setVisible(showall)
  
  conn.setVisible(false)
  conn.setStipplePattern("dash line")
  conn.setColor(200,100,100)
  
  endPersistentSection()
  
endloop

FDoubleSeries knots(nurbs.getUKnotvector())

bsplinesurface s( columns, nurbs.getUDegree(), __VDEGREE__ )
s.setUKnotvector(knots)
s.setResolution(200,50)
'@
  $visual = if ($TerminalBlock -match "tipTarget") {
    "  bsplinecurve tmp3( [tmp1,is,tipMid,tipTarget] )`r`n  tipMid.setVisible(showall)`r`n  tipTarget.setVisible(showall)"
  }
  elseif ($TerminalBlock -match "tipMid") {
    "  bsplinecurve tmp3( [tmp1,is,tipMid] )`r`n  tipMid.setVisible(showall)"
  }
  else {
    "  bsplinecurve tmp3( [tmp1,is,singularityPoint] )"
  }
  return $template.Replace("__TERMINAL_BLOCK__", $TerminalBlock).Replace("__VISUAL_BLOCK__", $visual).Replace("__VDEGREE__", [string]$VDegree)
}

if ($TimeoutSec -lt 30) { throw "TimeoutSec must be at least 30." }

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
if (-not $RunId) {
  $RunId = "caeses44_propellertip_source_probe_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

if ([string]::IsNullOrWhiteSpace($FreeCadCmd)) {
  $freeCadCommand = Get-Command freecadcmd -ErrorAction SilentlyContinue
  if ($freeCadCommand) {
    $FreeCadCmd = $freeCadCommand.Source
  }
  else {
    $knownPath = "C:\Users\ohara\AppData\Local\Programs\FreeCAD 1.1\bin\freecadcmd.exe"
    if (Test-Path -LiteralPath $knownPath) { $FreeCadCmd = $knownPath }
  }
}
if ([string]::IsNullOrWhiteSpace($FreeCadCmd) -or -not (Test-Path -LiteralPath $FreeCadCmd)) {
  throw "FreeCADCmd was not found. Pass -FreeCadCmd with the full path."
}

$remoteRunRoot = Join-Path ([string]$config.remoteRunRoot) "caeses_propellertip_source_probe"
$remoteRunDir = Join-Path $remoteRunRoot $RunId
$localRunDir = Join-Path $OutputRoot $RunId
New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$baseFdb = Join-Path $localRunDir "active_base_propeller.fdb"
Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath $PropFdbRemotePath -LocalPath $baseFdb

$cases = @(
  [pscustomobject]@{
    Label = "current_smooth_reference"
    Source = $null
    AddPoints = @()
  },
  [pscustomobject]@{
    Label = "singular_tail_e001"
    Source = New-PropellertipSource -VDegree 3 -TerminalBlock @'
  double tipSmooth(smoothing)
  point tipMid( singularityPoint + (is - singularityPoint) * tipSmooth )
  point tipTarget( singularityPoint + (is - singularityPoint) * 0.010000 )
  row.add( tipMid   )
  row.add( tipTarget   )
  row.add( singularityPoint   )
'@
    AddPoints = @("tipMid", "tipTarget")
  },
  [pscustomobject]@{
    Label = "singular_tail_e0025"
    Source = New-PropellertipSource -VDegree 3 -TerminalBlock @'
  double tipSmooth(smoothing)
  point tipMid( singularityPoint + (is - singularityPoint) * tipSmooth )
  point tipTarget( singularityPoint + (is - singularityPoint) * 0.025000 )
  row.add( tipMid   )
  row.add( tipTarget   )
  row.add( singularityPoint   )
'@
    AddPoints = @("tipMid", "tipTarget")
  },
  [pscustomobject]@{
    Label = "terminal_tipmid_s015"
    Source = New-PropellertipSource -VDegree 2 -TerminalBlock @'
  double tipSmooth(smoothing)
  point tipMid( singularityPoint + (is - singularityPoint) * tipSmooth )
  row.add( tipMid   )
'@
    AddPoints = @("tipMid")
  },
  [pscustomobject]@{
    Label = "terminal_is_e001"
    Source = New-PropellertipSource -VDegree 3 -TerminalBlock @'
  double tipSmooth(smoothing)
  point tipMid( singularityPoint + (is - singularityPoint) * tipSmooth )
  point tipTarget( singularityPoint + (is - singularityPoint) * 0.010000 )
  row.add( tipMid   )
  row.add( tipTarget   )
'@
    AddPoints = @("tipMid", "tipTarget")
  },
  [pscustomobject]@{
    Label = "terminal_is_e0025"
    Source = New-PropellertipSource -VDegree 3 -TerminalBlock @'
  double tipSmooth(smoothing)
  point tipMid( singularityPoint + (is - singularityPoint) * tipSmooth )
  point tipTarget( singularityPoint + (is - singularityPoint) * 0.025000 )
  row.add( tipMid   )
  row.add( tipTarget   )
'@
    AddPoints = @("tipMid", "tipTarget")
  },
  [pscustomobject]@{
    Label = "terminal_is_e005"
    Source = New-PropellertipSource -VDegree 3 -TerminalBlock @'
  double tipSmooth(smoothing)
  point tipMid( singularityPoint + (is - singularityPoint) * tipSmooth )
  point tipTarget( singularityPoint + (is - singularityPoint) * 0.050000 )
  row.add( tipMid   )
  row.add( tipTarget   )
'@
    AddPoints = @("tipMid", "tipTarget")
  }
)

$patcher = Join-Path $PSScriptRoot "patch-caeses-fdb-propellertip-source.py"
$exportSummaries = @()
$stepCases = @()

foreach ($case in $cases) {
  $caseLocalDir = Join-Path $localRunDir $case.Label
  New-Item -ItemType Directory -Force -Path $caseLocalDir | Out-Null
  $caseFdb = Join-Path $caseLocalDir "propeller.fdb"
  Copy-Item -LiteralPath $baseFdb -Destination $caseFdb -Force

  if ($case.Source) {
    $sourcePath = Join-Path $caseLocalDir ($case.Label + "_source.fsc")
    Set-Content -LiteralPath $sourcePath -Value $case.Source -Encoding UTF8
    $patchArgs = @($patcher, "--fdb", $caseFdb, "--source", $sourcePath, "--summary-out", (Join-Path $caseLocalDir "patch_summary.json"))
    foreach ($pointName in @($case.AddPoints)) {
      $patchArgs += @("--add-point", $pointName)
    }
    & python @patchArgs | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Failed to patch CAESES FDB for $($case.Label)." }
  }

  $stepName = $case.Label + ".step"
  $fscPath = Join-Path $caseLocalDir "export_propeller_step.fsc"
  $exportLines = @(
    'openProject("propeller.fdb")',
    '|00_parameters|CAMBER_VALUE.setValue(0.03)',
    '|00_parameters|RADIUS.setValue(190.5)',
    '|00_parameters|NOB.setValue(3)',
    '|00_parameters|RADIUS_HUB_NORMALIZED.setValue(0.3)',
    '|00_parameters|CHORD_AT_HUB.setValue(0.32)',
    '|00_parameters|PITCH_DELTA.setValue(0.47855286751601)',
    '|00_parameters|SKEW_TIP.setValue(0.3)',
    '|00_parameters|RAKE_TIP.setValue(0.15)',
    '|02_solid|tip|TIP_PARAMETER.setValue(0.05)',
    '|00_parameters|TIP_SMOOTHING.setValue(0.15)',
    ('|02_solid|final.exportStep("' + $stepName + '")'),
    'exit()'
  )
  Set-Content -LiteralPath $fscPath -Value $exportLines -Encoding ASCII

  $remoteCaseDir = Join-Path $remoteRunDir $case.Label
  Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script "New-Item -ItemType Directory -Force -Path '$remoteCaseDir' | Out-Null" | Out-Null
  Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $caseFdb -RemoteDirectory $remoteCaseDir
  Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $fscPath -RemoteDirectory $remoteCaseDir

  $payload64 = ConvertTo-CfdBase64Json ([ordered]@{
    label = $case.Label
    caesesCrtExe = $CaesesCrtExe
    remoteCaseDir = $remoteCaseDir
    fscName = "export_propeller_step.fsc"
    stepName = $stepName
    timeoutSec = $TimeoutSec
  })
  $remoteScript = @"
`$ErrorActionPreference = 'Stop'
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ('Env:' + `$proxyName) -ErrorAction SilentlyContinue
}
`$p = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64')) | ConvertFrom-Json
if (-not (Test-Path -LiteralPath `$p.caesesCrtExe)) { throw "CAESES_crt.exe not found: `$(`$p.caesesCrtExe)" }
`$stdout = Join-Path `$p.remoteCaseDir 'caeses_stdout.txt'
`$stderr = Join-Path `$p.remoteCaseDir 'caeses_stderr.txt'
`$start = Get-Date
`$proc = Start-Process -FilePath `$p.caesesCrtExe -ArgumentList @('-non-interactive', (Join-Path `$p.remoteCaseDir `$p.fscName)) -WorkingDirectory `$p.remoteCaseDir -WindowStyle Hidden -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
`$timedOut = `$false
if (-not `$proc.WaitForExit([Math]::Max(30, [int]`$p.timeoutSec) * 1000)) {
  `$timedOut = `$true
  Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue
  `$proc.WaitForExit(10000) | Out-Null
}
`$proc.Refresh()
`$geometryPath = Join-Path (Join-Path (Join-Path (Join-Path (Join-Path `$p.remoteCaseDir 'propeller') 'manual_results') 'baseline') 'input') `$p.stepName
`$stdoutText = if (Test-Path -LiteralPath `$stdout) { [string](Get-Content -Raw -LiteralPath `$stdout) } else { '' }
`$stderrText = if (Test-Path -LiteralPath `$stderr) { [string](Get-Content -Raw -LiteralPath `$stderr) } else { '' }
`$commandError = (`$stdoutText -match '\*\*\* ERROR Command Control') -or (`$stdoutText -match 'Could not resolve command')
`$licenseBlocked = (`$stdoutText -match 'Maximum number of simultaneously instances reached') -or (`$stderrText -match 'Maximum number of simultaneously instances reached')
`$summary = [ordered]@{
  label = `$p.label
  success = (Test-Path -LiteralPath `$geometryPath) -and -not `$timedOut -and -not `$commandError -and -not `$licenseBlocked
  exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { `$null }
  timedOut = `$timedOut
  commandError = `$commandError
  licenseBlocked = `$licenseBlocked
  durationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  geometryPath = `$geometryPath
  geometryExists = Test-Path -LiteralPath `$geometryPath
  geometryBytes = if (Test-Path -LiteralPath `$geometryPath) { (Get-Item -LiteralPath `$geometryPath).Length } else { 0 }
  stdoutTail = if (`$stdoutText) { ((`$stdoutText -split "`r?`n") | Select-Object -Last 80) -join "`n" } else { "" }
  stderrTail = if (`$stderrText) { ((`$stderrText -split "`r?`n") | Select-Object -Last 80) -join "`n" } else { "" }
}
`$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path `$p.remoteCaseDir 'case_summary.json') -Encoding ASCII
"@
  Invoke-CfdRemotePowerShellFile -SshHost $config.sshHost -Script $remoteScript -RemoteDirectory $remoteCaseDir -ScriptName "run_case.ps1" | Out-Null

  foreach ($name in @("case_summary.json", "caeses_stdout.txt", "caeses_stderr.txt", "propeller\manual_results\baseline\input\$stepName")) {
    Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteCaseDir $name) -LocalPath (Join-Path $caseLocalDir (Split-Path -Leaf $name)) -Optional
  }

  $caseSummaryPath = Join-Path $caseLocalDir "case_summary.json"
  $caseSummary = if (Test-Path -LiteralPath $caseSummaryPath) { Get-Content -Raw -LiteralPath $caseSummaryPath | ConvertFrom-Json } else { $null }
  $exportSummaries += $caseSummary
  $localStep = Join-Path $caseLocalDir $stepName
  if (Test-Path -LiteralPath $localStep) {
    $stepCases += ("{0}={1}" -f $case.Label, $localStep)
  }
}

$exportSummaryPath = Join-Path $localRunDir "source_probe_export_summary.json"
$exportSummaries | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $exportSummaryPath -Encoding ASCII

$auditJson = Join-Path $localRunDir "topology_audit.json"
$auditCsv = Join-Path $localRunDir "topology_audit.csv"
$builder = Join-Path $PSScriptRoot "build-caeses44-tip-topology-audit.py"
$argv = @($builder)
foreach ($caseArg in $stepCases) {
  $argv += @("--case", $caseArg)
}
$argv += @("--json-out", $auditJson, "--csv-out", $auditCsv, "--closest-count", "8")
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
$freeCadOutput | Set-Content -LiteralPath (Join-Path $localRunDir "freecad_audit_stdout.txt") -Encoding UTF8

$result = [pscustomobject]@{
  localRunDir = $localRunDir
  remoteRunDir = $remoteRunDir
  exportSummary = $exportSummaryPath
  topologyCsv = $auditCsv
  topologyJson = $auditJson
  freeCadExitCode = $freeCadExit
}
$result | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $localRunDir "source_probe_summary.json") -Encoding ASCII

if ($PassThru) {
  return $result
}

$result | Format-List
