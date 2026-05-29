param(
  [string]$ConfigPath = (Join-Path (Split-Path -Parent $PSScriptRoot) "config\cfd-pipeline.json"),
  [string]$ProjectKey = "CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN",
  [string]$OutputCaseBaseName = "CODEX_R4BGD11_000_ke_diagnostic_v4",
  [string]$OutputRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) "cfx_build_runs"),
  [string]$RunId = ("r4bgd11_ke_cfx_build_v4_" + (Get-Date -Format "yyyyMMdd_HHmmss")),
  [int]$ElementCount = 324000,
  [int]$TimeoutSec = 600,
  [int]$Passages = 7,
  [int]$Rpm = 122500,
  [double]$TotalMassFlowKgS = 0.255,
  [double]$InletTotalTemperatureK = 298.15,
  [ValidateSet("StaticPressureOutlet","MassFlowOutlet","MassFlowInletStaticPressureOutlet","TotalPressureInletOpeningOutlet","OpeningPressure")][string]$OperatingPointMode = "StaticPressureOutlet",
  [double]$OutletStaticPressureAbsPa = 318160.5,
  [double]$TimescaleFactor = 0.1,
  [int]$MaxIterations = 100,
  [ValidateSet("Auto","Gtm","Def")][string]$MeshSource = "Auto",
  [string]$MeshInputOverride = "",
  [switch]$IncludeOutletBlock,
  [switch]$PreOnly
)

$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "cfd-common.ps1")

function ConvertTo-CfxPath {
  param([Parameter(Mandatory=$true)][string]$Path)
  return ($Path -replace "\\", "/")
}

function New-R4bgd11KePhysicsCcl {
  param(
    [Parameter(Mandatory=$true)][int]$Passages,
    [Parameter(Mandatory=$true)][int]$Rpm,
    [Parameter(Mandatory=$true)][double]$PassageMassFlowKgS,
    [Parameter(Mandatory=$true)][double]$InletTotalTemperatureK,
    [Parameter(Mandatory=$true)][string]$OperatingPointMode,
    [Parameter(Mandatory=$true)][double]$OutletRelativePressurePa,
    [Parameter(Mandatory=$true)][double]$TimescaleFactor,
    [Parameter(Mandatory=$true)][int]$MaxIterations,
    [Parameter(Mandatory=$true)][bool]$IncludeOutletBlock
  )

  $massFlowText = "{0:R}" -f $PassageMassFlowKgS
  $tempText = "{0:R}" -f $InletTotalTemperatureK
  $outletPressureText = "{0:R}" -f $OutletRelativePressurePa
  $timescaleText = "{0:R}" -f $TimescaleFactor
  $maxIterationsText = [string]$MaxIterations
  $domainLocation = if ($IncludeOutletBlock) { "Inlet, Passage Main, Outlet" } else { "Inlet, Passage Main" }
  $outletLocation = if ($IncludeOutletBlock) { "OUTFLOW OUTBlock" } else { "OUTFLOW Passage" }
  $hubLocation = if ($IncludeOutletBlock) { "HUB Passage, HUB INBlock, HUB OUTBlock" } else { "HUB Passage, HUB INBlock" }
  $shroudLocation = if ($IncludeOutletBlock) { "SHROUD Passage, SHROUD INBlock, SHROUD OUTBlock" } else { "SHROUD Passage, SHROUD INBlock" }
  $periodicOutletInterfaceCcl = if ($IncludeOutletBlock) {
@"
  DOMAIN INTERFACE: R1 Periodic Outlet
    Filter Domain List1 = R1
    Filter Domain List2 = R1
    Interface Region List1 = PER1 OUTBlock
    Interface Region List2 = PER2 OUTBlock
    Interface Type = Fluid Fluid
    INTERFACE MODELS:
      Option = Rotational Periodicity
      AXIS DEFINITION:
        Option = Coordinate Axis
        Rotation Axis = Coord 0.3
      END
    END
    MESH CONNECTION:
      Option = Automatic
    END
  END
"@
  } else { "" }
  if ($OperatingPointMode -eq "OpeningPressure") {
    $inletBoundaryType = "OPENING"
    $outletBoundaryType = "OPENING"
    $inletHeatTransferCcl = @"
          Opening Temperature = $tempText [K]
          Option = Opening Temperature
"@
    $inletMomentumCcl = @"
          Option = Opening Pressure and Direction
          Relative Pressure = 0 [Pa]
"@
    $outletMomentumCcl = @"
          Option = Opening Pressure and Direction
          Relative Pressure = $outletPressureText [Pa]
"@
    $outletHeatTransferCcl = @"
        HEAT TRANSFER:
          Opening Temperature = $tempText [K]
          Option = Opening Temperature
        END
"@
    $outletFlowDirectionCcl = @"
        FLOW DIRECTION:
          Option = Normal to Boundary Condition
        END
"@
    $outletTurbulenceCcl = @"
        TURBULENCE:
          Option = Medium Intensity and Eddy Viscosity Ratio
        END
"@
  }
  elseif ($OperatingPointMode -eq "TotalPressureInletOpeningOutlet") {
    $inletBoundaryType = "INLET"
    $outletBoundaryType = "OPENING"
    $inletHeatTransferCcl = @"
          Option = Stationary Frame Total Temperature
          Stationary Frame Total Temperature = $tempText [K]
"@
    $inletMomentumCcl = @"
          Option = Stationary Frame Total Pressure
          Relative Pressure = 0 [Pa]
"@
    $outletMomentumCcl = @"
          Option = Opening Pressure and Direction
          Relative Pressure = $outletPressureText [Pa]
"@
    $outletHeatTransferCcl = @"
        HEAT TRANSFER:
          Opening Temperature = $tempText [K]
          Option = Opening Temperature
        END
"@
    $outletFlowDirectionCcl = @"
        FLOW DIRECTION:
          Option = Normal to Boundary Condition
        END
"@
    $outletTurbulenceCcl = @"
        TURBULENCE:
          Option = Medium Intensity and Eddy Viscosity Ratio
        END
"@
  }
  else {
    $inletBoundaryType = "INLET"
    $outletBoundaryType = "OUTLET"
    $inletHeatTransferCcl = @"
          Option = Stationary Frame Total Temperature
          Stationary Frame Total Temperature = $tempText [K]
"@
    if ($OperatingPointMode -eq "MassFlowInletStaticPressureOutlet") {
      $inletMomentumCcl = @"
          Mass Flow Rate = $massFlowText [kg s^-1]
          Mass Flow Rate Area = As Specified
          Option = Mass Flow Rate
"@
    }
    else {
      $inletMomentumCcl = @"
          Option = Stationary Frame Total Pressure
          Relative Pressure = 0 [Pa]
"@
    }
    $outletHeatTransferCcl = ""
    $outletFlowDirectionCcl = ""
    $outletTurbulenceCcl = ""
  }
  if ($OperatingPointMode -eq "StaticPressureOutlet" -or $OperatingPointMode -eq "MassFlowInletStaticPressureOutlet") {
    $outletMomentumCcl = @"
          Option = Average Static Pressure
          Relative Pressure = $outletPressureText [Pa]
"@
  }
  elseif ($OperatingPointMode -eq "MassFlowOutlet") {
    $outletMomentumCcl = @"
          Mass Flow Rate = $massFlowText [kg s^-1]
          Mass Flow Rate Area = As Specified
          Option = Mass Flow Rate
"@
  }

@"
FLOW: Flow Analysis 1
  ANALYSIS TYPE:
    Option = Steady State
  END
  DOMAIN: R1
    Coord Frame = Coord 0
    Domain Type = Fluid
    Location = $domainLocation
    Number of Passages in 360 = $Passages
    Number of Passages in Component = 1
    DOMAIN MODELS:
      BUOYANCY MODEL:
        Option = Non Buoyant
      END
      DOMAIN MOTION:
        Angular Velocity = $Rpm [rev min^-1]
        Option = Rotating
        AXIS DEFINITION:
          Option = Coordinate Axis
          Rotation Axis = Coord 0.3
        END
      END
      REFERENCE PRESSURE:
        Reference Pressure = 1 [atm]
      END
    END
    FLUID DEFINITION: Air Ideal Gas
      Material = Air Ideal Gas
      Option = Material Library
      MORPHOLOGY:
        Option = Continuous Fluid
      END
    END
    FLUID MODELS:
      COMBUSTION MODEL:
        Option = None
      END
      HEAT TRANSFER MODEL:
        Include Viscous Work Term = True
        Option = Total Energy
      END
      THERMAL RADIATION MODEL:
        Option = None
      END
      TURBULENCE MODEL:
        Option = k epsilon
      END
      TURBULENT WALL FUNCTIONS:
        Option = Scalable
      END
    END
    BOUNDARY: R1 Inlet
      Boundary Type = $inletBoundaryType
      Frame Type = Stationary
      Location = INFLOW INBlock
      BOUNDARY CONDITIONS:
        FLOW DIRECTION:
          Option = Normal to Boundary Condition
        END
        FLOW REGIME:
          Option = Subsonic
        END
        HEAT TRANSFER:
$inletHeatTransferCcl
        END
        MASS AND MOMENTUM:
$inletMomentumCcl
        END
        TURBULENCE:
          Option = Medium Intensity and Eddy Viscosity Ratio
        END
      END
    END
    BOUNDARY: R1 Outlet
      Boundary Type = $outletBoundaryType
      Frame Type = Stationary
      Location = $outletLocation
      BOUNDARY CONDITIONS:
$outletFlowDirectionCcl
        FLOW REGIME:
          Option = Subsonic
        END
$outletHeatTransferCcl
        MASS AND MOMENTUM:
$outletMomentumCcl
        END
$outletTurbulenceCcl
      END
    END
    BOUNDARY: R1 Hub
      Boundary Type = WALL
      Frame Type = Rotating
      Location = $hubLocation
      BOUNDARY CONDITIONS:
        HEAT TRANSFER:
          Option = Adiabatic
        END
        MASS AND MOMENTUM:
          Option = No Slip Wall
        END
        WALL ROUGHNESS:
          Option = Smooth Wall
        END
      END
    END
    BOUNDARY: R1 Shroud
      Boundary Type = WALL
      Frame Type = Rotating
      Location = $shroudLocation
      BOUNDARY CONDITIONS:
        HEAT TRANSFER:
          Option = Adiabatic
        END
        MASS AND MOMENTUM:
          Option = No Slip Wall
          WALL VELOCITY:
            Option = Counter Rotating Wall
          END
        END
        WALL ROUGHNESS:
          Option = Smooth Wall
        END
      END
    END
    BOUNDARY: R1 Blade
      Boundary Type = WALL
      Frame Type = Rotating
      Location = Main Blade LOW GEO LOW, Main Blade LOW GEO HIGH, Main Blade HIGH GEO LOW, Main Blade HIGH GEO HIGH, Main Blade SHROUD TIP, Main Blade TE, Splitter Blade 1 LOW GEO LOW, Splitter Blade 1 HIGH GEO LOW, Splitter Blade 1 HIGH GEO HIGH, Splitter Blade 1 SHROUD TIP, Splitter Blade 1 TE
      BOUNDARY CONDITIONS:
        HEAT TRANSFER:
          Option = Adiabatic
        END
        MASS AND MOMENTUM:
          Option = No Slip Wall
        END
        WALL ROUGHNESS:
          Option = Smooth Wall
        END
      END
    END
  END
  DOMAIN INTERFACE: R1 Main Blade Tip
    Filter Domain List1 = R1
    Filter Domain List2 = R1
    Interface Region List1 = Main Blade SHROUD TIP GGI SIDE 1
    Interface Region List2 = Main Blade SHROUD TIP GGI SIDE 2
    Interface Type = Fluid Fluid
    INTERFACE MODELS:
      Option = General Connection
      FRAME CHANGE:
        Option = None
      END
      PITCH CHANGE:
        Option = None
      END
    END
    MESH CONNECTION:
      Option = GGI
    END
  END
  DOMAIN INTERFACE: R1 Splitter Blade Tip
    Filter Domain List1 = R1
    Filter Domain List2 = R1
    Interface Region List1 = Splitter Blade 1 SHROUD TIP GGI SIDE 1
    Interface Region List2 = Splitter Blade 1 SHROUD TIP GGI SIDE 2
    Interface Type = Fluid Fluid
    INTERFACE MODELS:
      Option = General Connection
      FRAME CHANGE:
        Option = None
      END
      PITCH CHANGE:
        Option = None
      END
    END
    MESH CONNECTION:
      Option = GGI
    END
  END
  DOMAIN INTERFACE: R1 Periodic Passage
    Filter Domain List1 = R1
    Filter Domain List2 = R1
    Interface Region List1 = Passage PER1
    Interface Region List2 = Passage PER2
    Interface Type = Fluid Fluid
    INTERFACE MODELS:
      Option = Rotational Periodicity
      AXIS DEFINITION:
        Option = Coordinate Axis
        Rotation Axis = Coord 0.3
      END
    END
    MESH CONNECTION:
      Option = Automatic
    END
  END
  DOMAIN INTERFACE: R1 Periodic Inlet
    Filter Domain List1 = R1
    Filter Domain List2 = R1
    Interface Region List1 = INBlock PER1
    Interface Region List2 = INBlock PER2
    Interface Type = Fluid Fluid
    INTERFACE MODELS:
      Option = Rotational Periodicity
      AXIS DEFINITION:
        Option = Coordinate Axis
        Rotation Axis = Coord 0.3
      END
    END
    MESH CONNECTION:
      Option = Automatic
    END
  END
$periodicOutletInterfaceCcl
  OUTPUT CONTROL:
    RESULTS:
      File Compression Level = Default
      Option = Standard
    END
    MONITOR OBJECTS:
      MONITOR BALANCES:
        Option = Full
      END
      MONITOR FORCES:
        Option = Full
      END
      MONITOR RESIDUALS:
        Option = Full
      END
      MONITOR TOTALS:
        Option = Full
      END
    END
  END
  SOLVER CONTROL:
    Turbulence Numerics = First Order
    ADVECTION SCHEME:
      Option = High Resolution
    END
    CONVERGENCE CONTROL:
      Length Scale Option = Conservative
      Maximum Number of Iterations = $maxIterationsText
      Minimum Number of Iterations = 1
      Timescale Control = Auto Timescale
      Timescale Factor = $timescaleText
    END
    CONVERGENCE CRITERIA:
      Residual Target = 1.E-4
      Residual Type = RMS
    END
  END
  EXPERT PARAMETERS:
    highspeed wf mach threshold = 0.1
  END
END
"@
}

if ($Passages -lt 1) { throw "Passages must be positive." }
if ($TotalMassFlowKgS -le 0) { throw "TotalMassFlowKgS must be positive." }
if ($OutletStaticPressureAbsPa -le 101325) { throw "OutletStaticPressureAbsPa must be above the 101325 Pa reference pressure." }
if ($TimescaleFactor -le 0) { throw "TimescaleFactor must be positive." }
if ($MaxIterations -lt 1) { throw "MaxIterations must be positive." }

$readiness = & (Join-Path $PSScriptRoot "test-r4bgd11-pre-cfx-readiness.ps1") `
  -ConfigPath $ConfigPath `
  -ProjectKey $ProjectKey `
  -ElementCount $ElementCount `
  -VisualConfirmed `
  -PassThru
if (-not [bool]$readiness.ReadyForCfxKeDiagnostic) {
  throw "R4BGD11 is not ready for k-epsilon CFX build: $($readiness.Reason)"
}

$config = Get-CfdPipelineConfig -ConfigPath $ConfigPath
$project = @($config.projects | Where-Object { $_.key -eq $ProjectKey }) | Select-Object -First 1
if (-not $project) { throw "Configured project not found: $ProjectKey" }

$branchRoot = Split-Path -Parent ([string]$project.projectPath)
$filesPath = [string]$project.filesPath
$meshGtm = Join-Path $filesPath "dp0\TFF\TS\TFF.gtm"
$sourceDef = Join-Path $filesPath "dp0\TFF\TS\TFF.def"
$cfxDir = Join-Path $filesPath "dp0\TFF\CFX"
$outputCfx = Join-Path $cfxDir ($OutputCaseBaseName + ".cfx")
$outputDef = Join-Path $cfxDir ($OutputCaseBaseName + ".def")
$remoteRunDir = Join-Path ([string]$config.remoteRunRoot) $RunId
$localRunDir = Join-Path $OutputRoot $RunId
$passageMassFlowKgS = $TotalMassFlowKgS / [math]::Max(1, $Passages)
$outletRelativePressurePa = $OutletStaticPressureAbsPa - 101325.0

New-Item -ItemType Directory -Force -Path $localRunDir | Out-Null

$physicsLocal = Join-Path $localRunDir "r4bgd11_ke_full_physics.ccl"
$preLocal = Join-Path $localRunDir "build_r4bgd11_ke_from_gtm.pre"
$remotePhysics = Join-Path $remoteRunDir (Split-Path -Leaf $physicsLocal)
$remotePre = Join-Path $remoteRunDir (Split-Path -Leaf $preLocal)

$meshProbeJson = Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
[pscustomobject]@{
  GtmExists = Test-Path -LiteralPath '$meshGtm'
  DefExists = Test-Path -LiteralPath '$sourceDef'
  OverrideExists = if ('$MeshInputOverride') { Test-Path -LiteralPath '$MeshInputOverride' } else { `$false }
} | ConvertTo-Json -Depth 3
"@
$meshProbe = $meshProbeJson | ConvertFrom-Json
if ($MeshInputOverride) {
  if (-not [bool]$meshProbe.OverrideExists) {
    throw "MeshInputOverride does not exist on remote host: $MeshInputOverride"
  }
  if ($MeshSource -eq "Auto") {
    $ext = [IO.Path]::GetExtension($MeshInputOverride).ToLowerInvariant()
    if ($ext -eq ".gtm") {
      $resolvedMeshSource = "Gtm"
    }
    elseif ($ext -eq ".def") {
      $resolvedMeshSource = "Def"
    }
    else {
      throw "Cannot infer mesh source from MeshInputOverride extension: $MeshInputOverride"
    }
  }
  else {
    $resolvedMeshSource = $MeshSource
  }
}
elseif ($MeshSource -eq "Auto") {
  if ([bool]$meshProbe.GtmExists) {
    $resolvedMeshSource = "Gtm"
  }
  elseif ([bool]$meshProbe.DefExists) {
    $resolvedMeshSource = "Def"
  }
  else {
    throw "Neither TFF.gtm nor TFF.def exists for project $ProjectKey."
  }
}
else {
  $resolvedMeshSource = $MeshSource
}
if (-not $MeshInputOverride -and $resolvedMeshSource -eq "Gtm" -and -not [bool]$meshProbe.GtmExists) {
  throw "Requested GTM mesh source, but TFF.gtm does not exist: $meshGtm"
}
if (-not $MeshInputOverride -and $resolvedMeshSource -eq "Def" -and -not [bool]$meshProbe.DefExists) {
  throw "Requested DEF mesh source, but TFF.def does not exist: $sourceDef"
}
$meshInput = if ($MeshInputOverride) { $MeshInputOverride } elseif ($resolvedMeshSource -eq "Gtm") { $meshGtm } else { $sourceDef }
$meshLoadCommand = if ($resolvedMeshSource -eq "Gtm") {
  ">load filename=$(ConvertTo-CfxPath $meshInput), mode=gtm, recoverSession=no, replaceFlow=yes, overwrite=yes"
}
else {
  ">load filename=$(ConvertTo-CfxPath $meshInput), mode=def, recoverSession=no, replaceFlow=yes, overwrite=yes"
}

$physicsCcl = New-R4bgd11KePhysicsCcl `
  -Passages $Passages `
  -Rpm $Rpm `
  -PassageMassFlowKgS $passageMassFlowKgS `
  -InletTotalTemperatureK $InletTotalTemperatureK `
  -OperatingPointMode $OperatingPointMode `
  -OutletRelativePressurePa $outletRelativePressurePa `
  -TimescaleFactor $TimescaleFactor `
  -MaxIterations $MaxIterations `
  -IncludeOutletBlock ([bool]$IncludeOutletBlock)
$physicsCcl | Set-Content -LiteralPath $physicsLocal -Encoding ASCII

@(
  "COMMAND FILE:",
  "  CFX Pre Version = 25.2",
  "END",
  "",
  $meshLoadCommand,
  "> update",
  "",
  ">importccl filename=$(ConvertTo-CfxPath $remotePhysics), mode = replace, autoLoadLibrary = none",
  "> update",
  "",
  ">writeCaseFile filename=$(ConvertTo-CfxPath $outputCfx)",
  "> update",
  "",
  ">writeCaseFile filename=$(ConvertTo-CfxPath $outputDef), operation=write def file",
  "> update",
  "",
  ">close, deleteLibrary = On",
  "> update",
  "",
  ">quit",
  "> update"
) | Set-Content -LiteralPath $preLocal -Encoding ASCII

$versionRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent ([string]$config.cfdPostExe)))
$cfxPreExe = Join-Path $versionRoot "CFX\bin\cfx5pre.exe"

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
New-Item -ItemType Directory -Force -Path '$remoteRunDir' | Out-Null
New-Item -ItemType Directory -Force -Path '$cfxDir' | Out-Null
"@ | Out-Null
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $physicsLocal -RemoteDirectory $remoteRunDir
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $preLocal -RemoteDirectory $remoteRunDir

$payload64 = ConvertTo-CfdBase64Json ([ordered]@{
  cfxPreExe = $cfxPreExe
  remoteRunDir = $remoteRunDir
  branchRoot = $branchRoot
  meshInput = $meshInput
  meshSource = $resolvedMeshSource
  meshGtm = $meshGtm
  sourceDef = $sourceDef
  cfxDir = $cfxDir
  ccl = $remotePhysics
  pre = $remotePre
  outputCfx = $outputCfx
  outputDef = $outputDef
  timeoutSec = $TimeoutSec
  preOnly = [bool]$PreOnly
  passages = $Passages
  rpm = $Rpm
  totalMassFlowKgS = $TotalMassFlowKgS
  passageMassFlowKgS = $passageMassFlowKgS
  operatingPointMode = $OperatingPointMode
  outletStaticPressureAbsPa = $OutletStaticPressureAbsPa
  outletRelativePressurePa = $outletRelativePressurePa
  timescaleFactor = $TimescaleFactor
  maxIterations = $MaxIterations
  elementCount = $ElementCount
  recommendedCores = $readiness.RecommendedCores
  includeOutletBlock = [bool]$IncludeOutletBlock
})

$remoteScript = @"
`$payloadJson = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$payload64'))
`$p = `$payloadJson | ConvertFrom-Json
New-Item -ItemType Directory -Force -Path `$p.remoteRunDir | Out-Null
New-Item -ItemType Directory -Force -Path `$p.cfxDir | Out-Null
`$stdout = Join-Path `$p.remoteRunDir "cfxpre.stdout.txt"
`$stderr = Join-Path `$p.remoteRunDir "cfxpre.stderr.txt"
`$info = Join-Path `$p.remoteRunDir "run-info.txt"
foreach (`$proxyName in @('no_proxy','NO_PROXY','http_proxy','HTTP_PROXY','https_proxy','HTTPS_PROXY','all_proxy','ALL_PROXY')) {
  Remove-Item ("Env:" + `$proxyName) -ErrorAction SilentlyContinue
}
function Count-Text {
  param([string]`$Path, [string]`$Pattern)
  if (-not (Test-Path -LiteralPath `$Path)) { return 0 }
  try {
    `$text = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes(`$Path)) -replace "`0", ""
    return [regex]::Matches(`$text, [regex]::Escape(`$Pattern)).Count
  }
  catch {
    return -1
  }
}
`$guardFailures = New-Object System.Collections.Generic.List[string]
if (-not (Test-Path -LiteralPath `$p.cfxPreExe)) { `$guardFailures.Add("CFX-Pre not found: `$(`$p.cfxPreExe)") | Out-Null }
if (-not (Test-Path -LiteralPath `$p.meshInput)) { `$guardFailures.Add("Mesh input not found: `$(`$p.meshInput)") | Out-Null }
if (-not (Test-Path -LiteralPath `$p.ccl)) { `$guardFailures.Add("Physics CCL not found: `$(`$p.ccl)") | Out-Null }
if (-not (Test-Path -LiteralPath `$p.pre)) { `$guardFailures.Add("CFX-Pre command file not found: `$(`$p.pre)") | Out-Null }
`$sourceDefHashBefore = if (Test-Path -LiteralPath `$p.sourceDef) { (Get-FileHash -LiteralPath `$p.sourceDef -Algorithm SHA256).Hash } else { `$null }
@(
  "Started: `$(Get-Date -Format o)",
  "Computer: `$env:COMPUTERNAME",
  "User: `$env:USERDOMAIN\`$env:USERNAME",
  "Builder: direct load + importccl",
  "MeshSource: `$(`$p.meshSource)",
  "CFXPre: `$(`$p.cfxPreExe)",
  "MeshInput: `$(`$p.meshInput)",
  "CCL: `$(`$p.ccl)",
  "Pre: `$(`$p.pre)",
  "OutputCfx: `$(`$p.outputCfx)",
  "OutputDef: `$(`$p.outputDef)",
  "Passages: `$(`$p.passages)",
  "Rpm: `$(`$p.rpm)",
  "TotalMassFlowKgS: `$(`$p.totalMassFlowKgS)",
  "PassageMassFlowKgS: `$(`$p.passageMassFlowKgS)",
  "OperatingPointMode: `$(`$p.operatingPointMode)",
  "IncludeOutletBlock: `$(`$p.includeOutletBlock)",
  "OutletStaticPressureAbsPa: `$(`$p.outletStaticPressureAbsPa)",
  "OutletRelativePressurePa: `$(`$p.outletRelativePressurePa)",
  "TimescaleFactor: `$(`$p.timescaleFactor)",
  "MaxIterations: `$(`$p.maxIterations)"
) | Set-Content -LiteralPath `$info -Encoding ASCII
`$start = Get-Date
`$timedOut = `$false
`$exitCode = 0
if (`$guardFailures.Count -gt 0) {
  `$exitCode = 9001
  `$guardFailures | Set-Content -LiteralPath `$stderr -Encoding ASCII
}
elseif ([bool]`$p.preOnly) {
  `$exitCode = 0
  "PreOnly requested; CFX-Pre not launched." | Set-Content -LiteralPath `$stdout -Encoding ASCII
}
else {
  Remove-Item -LiteralPath `$p.outputCfx -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath `$p.outputDef -Force -ErrorAction SilentlyContinue
  `$proc = Start-Process -FilePath `$p.cfxPreExe -ArgumentList @('-line','-session',`$p.pre) -WorkingDirectory `$p.branchRoot -NoNewWindow -PassThru -RedirectStandardOutput `$stdout -RedirectStandardError `$stderr
  if (-not `$proc.WaitForExit([Math]::Max(1, [int]`$p.timeoutSec) * 1000)) {
    `$timedOut = `$true
    try { Stop-Process -Id `$proc.Id -Force -ErrorAction SilentlyContinue } catch {}
    Start-Sleep -Seconds 2
    `$needle = [regex]::Escape(`$p.remoteRunDir)
    Get-CimInstance Win32_Process | Where-Object { `$_.CommandLine -match `$needle } | ForEach-Object {
      try { Stop-Process -Id `$_.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
    }
  }
  `$exitCode = if (`$timedOut) { 9999 } elseif (`$null -ne `$proc.ExitCode) { `$proc.ExitCode } else { 0 }
}
`$sourceDefHashAfter = if (Test-Path -LiteralPath `$p.sourceDef) { (Get-FileHash -LiteralPath `$p.sourceDef -Algorithm SHA256).Hash } else { `$null }
`$validation = [ordered]@{
  DomainR1 = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN: R1"
  DefaultDomain = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN: Default Domain"
  DefaultDomainDefaultBoundary = Count-Text -Path `$p.outputCfx -Pattern "BOUNDARY: Default Domain Default"
  InletBoundary = Count-Text -Path `$p.outputCfx -Pattern "BOUNDARY: R1 Inlet"
  OutletBoundary = Count-Text -Path `$p.outputCfx -Pattern "BOUNDARY: R1 Outlet"
  HubBoundary = Count-Text -Path `$p.outputCfx -Pattern "BOUNDARY: R1 Hub"
  ShroudBoundary = Count-Text -Path `$p.outputCfx -Pattern "BOUNDARY: R1 Shroud"
  BladeBoundary = Count-Text -Path `$p.outputCfx -Pattern "BOUNDARY: R1 Blade"
  DomainInterface = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN INTERFACE:"
  MainTipInterface = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN INTERFACE: R1 Main Blade Tip"
  SplitterTipInterface = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN INTERFACE: R1 Splitter Blade Tip"
  PeriodicPassage = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN INTERFACE: R1 Periodic Passage"
  PeriodicInlet = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN INTERFACE: R1 Periodic Inlet"
  PeriodicOutlet = Count-Text -Path `$p.outputCfx -Pattern "DOMAIN INTERFACE: R1 Periodic Outlet"
  R1DefaultBoundary = Count-Text -Path `$p.outputCfx -Pattern "BOUNDARY: R1 Default"
  KEpsilon = Count-Text -Path `$p.outputCfx -Pattern "Option = k epsilon"
  ScalableWallFunctions = Count-Text -Path `$p.outputCfx -Pattern "Option = Scalable"
  MassFlowRate = Count-Text -Path `$p.outputCfx -Pattern "Mass Flow Rate ="
  AverageStaticPressure = Count-Text -Path `$p.outputCfx -Pattern "Option = Average Static Pressure"
  OpeningPressure = Count-Text -Path `$p.outputCfx -Pattern "Option = Opening Pressure and Direction"
  AngularVelocity = Count-Text -Path `$p.outputCfx -Pattern "Angular Velocity ="
  NumberOfPassages = Count-Text -Path `$p.outputCfx -Pattern "Number of Passages in 360 ="
}
`$hasOperatingPointBoundary = if (`$p.operatingPointMode -eq "StaticPressureOutlet") {
  `$validation.AverageStaticPressure -ge 1
}
elseif (`$p.operatingPointMode -eq "MassFlowInletStaticPressureOutlet") {
  `$validation.MassFlowRate -ge 1 -and `$validation.AverageStaticPressure -ge 1
}
elseif (`$p.operatingPointMode -eq "OpeningPressure") {
  `$validation.OpeningPressure -ge 2
}
elseif (`$p.operatingPointMode -eq "TotalPressureInletOpeningOutlet") {
  `$validation.OpeningPressure -ge 1
}
else {
  `$validation.MassFlowRate -ge 1
}
`$validSetup = (
  (Test-Path -LiteralPath `$p.outputCfx) -and
  (Test-Path -LiteralPath `$p.outputDef) -and
  `$validation.DomainR1 -ge 1 -and
  `$validation.InletBoundary -ge 1 -and
  `$validation.OutletBoundary -ge 1 -and
  `$validation.HubBoundary -ge 1 -and
  `$validation.ShroudBoundary -ge 1 -and
  `$validation.BladeBoundary -ge 1 -and
  `$validation.DomainInterface -ge 4 -and
  `$validation.MainTipInterface -ge 1 -and
  `$validation.SplitterTipInterface -ge 1 -and
  `$validation.PeriodicPassage -ge 1 -and
  `$validation.PeriodicInlet -ge 1 -and
  ((-not [bool]`$p.includeOutletBlock) -or `$validation.PeriodicOutlet -ge 1) -and
  `$validation.KEpsilon -ge 1 -and
  `$validation.ScalableWallFunctions -ge 1 -and
  `$hasOperatingPointBoundary -and
  `$validation.AngularVelocity -ge 1 -and
  `$validation.R1DefaultBoundary -eq 0 -and
  `$validation.DefaultDomainDefaultBoundary -eq 0
)
@(
  "ExitCode: `$exitCode",
  "TimedOut: `$timedOut",
  "ElapsedSec: `$([math]::Round(((Get-Date) - `$start).TotalSeconds, 2))",
  "OutputDefExists: `$(Test-Path -LiteralPath `$p.outputDef)",
  "OutputCfxExists: `$(Test-Path -LiteralPath `$p.outputCfx)",
  "ValidSetup: `$validSetup",
  "Finished: `$(Get-Date -Format o)"
) | Add-Content -LiteralPath `$info -Encoding ASCII
`$summary = [pscustomobject]@{
  ExitCode = `$exitCode
  TimedOut = `$timedOut
  DurationSec = [math]::Round(((Get-Date) - `$start).TotalSeconds, 2)
  PreOnly = [bool]`$p.preOnly
  Builder = "direct load + importccl"
  Project = (Join-Path `$p.branchRoot ((Get-ChildItem -LiteralPath `$p.branchRoot -Filter *.wbpj -ErrorAction SilentlyContinue | Select-Object -First 1).Name))
  MeshSource = `$p.meshSource
  MeshInput = `$p.meshInput
  MeshGtm = `$p.meshGtm
  SourceDef = `$p.sourceDef
  SourceDefHashBefore = `$sourceDefHashBefore
  SourceDefHashAfter = `$sourceDefHashAfter
  SourceDefUnchanged = (`$sourceDefHashBefore -eq `$sourceDefHashAfter)
  Ccl = `$p.ccl
  Pre = `$p.pre
  OutputCfx = `$p.outputCfx
  OutputDef = `$p.outputDef
  OutputCfxExists = Test-Path -LiteralPath `$p.outputCfx
  OutputDefExists = Test-Path -LiteralPath `$p.outputDef
  OutputCfxSize = if (Test-Path -LiteralPath `$p.outputCfx) { (Get-Item -LiteralPath `$p.outputCfx).Length } else { 0 }
  OutputDefSize = if (Test-Path -LiteralPath `$p.outputDef) { (Get-Item -LiteralPath `$p.outputDef).Length } else { 0 }
  Passages = [int]`$p.passages
  Rpm = [int]`$p.rpm
  TotalMassFlowKgS = [double]`$p.totalMassFlowKgS
  PassageMassFlowKgS = [double]`$p.passageMassFlowKgS
  OperatingPointMode = [string]`$p.operatingPointMode
  IncludeOutletBlock = [bool]`$p.includeOutletBlock
  OutletStaticPressureAbsPa = [double]`$p.outletStaticPressureAbsPa
  OutletRelativePressurePa = [double]`$p.outletRelativePressurePa
  TimescaleFactor = [double]`$p.timescaleFactor
  MaxIterations = [int]`$p.maxIterations
  ElementCount = [int]`$p.elementCount
  RecommendedCores = [int]`$p.recommendedCores
  Validation = [pscustomobject]`$validation
  ValidSetup = [bool]`$validSetup
  GuardFailures = @(`$guardFailures)
  RemoteRunDir = `$p.remoteRunDir
  StdoutTail = if (Test-Path -LiteralPath `$stdout) { (Get-Content -LiteralPath `$stdout -Tail 120) -join [Environment]::NewLine } else { "" }
  StderrTail = if (Test-Path -LiteralPath `$stderr) { (Get-Content -LiteralPath `$stderr -Tail 120) -join [Environment]::NewLine } else { "" }
}
`$summary | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path `$p.remoteRunDir "summary.json") -Encoding ASCII
"@
$remoteRunnerLocal = Join-Path $localRunDir "remote_cfxpre_runner.ps1"
$remoteRunner = Join-Path $remoteRunDir (Split-Path -Leaf $remoteRunnerLocal)
$remoteScript | Set-Content -LiteralPath $remoteRunnerLocal -Encoding ASCII
Copy-CfdToRemote -SshHost $config.sshHost -LocalPath $remoteRunnerLocal -RemoteDirectory $remoteRunDir

Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
Start-Process -FilePath powershell.exe -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File','$remoteRunner') -WorkingDirectory '$remoteRunDir' -WindowStyle Hidden | Out-Null
"@ | Out-Null

$summaryRemotePath = Join-Path $remoteRunDir "summary.json"
$deadline = (Get-Date).AddSeconds([math]::Max($TimeoutSec + 300, 600))
$lastRemoteState = "not polled"
do {
  Start-Sleep -Seconds 5
  $lastRemoteState = (Invoke-CfdRemotePowerShell -SshHost $config.sshHost -Script @"
`$summaryPath = '$summaryRemotePath'
`$runDir = '$remoteRunDir'
`$running = @(Get-CimInstance Win32_Process | Where-Object { `$_.CommandLine -and `$_.CommandLine.Contains(`$runDir) }).Count
if (Test-Path -LiteralPath `$summaryPath) {
  'READY'
}
elseif (`$running -gt 0) {
  'RUNNING'
}
else {
  'NO_SUMMARY_IDLE'
}
"@ | Select-Object -Last 1)
  if ($lastRemoteState -eq "READY") { break }
  if ($lastRemoteState -eq "NO_SUMMARY_IDLE") { break }
} while ((Get-Date) -lt $deadline)

if ($lastRemoteState -ne "READY") {
  throw "Remote CFX-Pre runner did not produce summary.json before polling ended. State: $lastRemoteState; RemoteRunDir: $remoteRunDir"
}
foreach ($name in @("summary.json", "run-info.txt", "cfxpre.stdout.txt", "cfxpre.stderr.txt", "r4bgd11_ke_full_physics.ccl", "build_r4bgd11_ke_from_gtm.pre")) {
  Copy-CfdFromRemote -SshHost $config.sshHost -RemotePath (Join-Path $remoteRunDir $name) -LocalPath (Join-Path $localRunDir $name) -Optional
}

$summaryPath = Join-Path $localRunDir "summary.json"
if (-not (Test-Path -LiteralPath $summaryPath)) {
  throw "CFX-Pre summary was not fetched: $summaryPath"
}
$summary = Get-Content -Raw -LiteralPath $summaryPath | ConvertFrom-Json
if (-not $PreOnly -and -not [bool]$summary.ValidSetup) {
  Write-Warning "R4BGD11 CFX setup validation failed. Do not solve this DEF until the CFX-Pre setup is repaired."
}
$summary
