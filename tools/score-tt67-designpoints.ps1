param(
  [Parameter(Mandatory=$true)][string]$InputCsv,
  [Parameter(Mandatory=$true)][int]$FirstDesignPoint,
  [Parameter(Mandatory=$true)][int]$LastDesignPoint,
  [Parameter(Mandatory=$true)][string]$OutputPrefix
)

$ErrorActionPreference = "Stop"

function Get-Number {
  param($Value)
  if ($null -eq $Value -or $Value -eq "") { return $null }
  return [double]::Parse([string]$Value, [Globalization.CultureInfo]::InvariantCulture)
}

function Get-DpIndex {
  param([string]$Name)
  $m = [regex]::Match($Name, "\d+")
  if (-not $m.Success) { return -1 }
  return [int]$m.Value
}

function Round-N {
  param([double]$Value, [int]$Digits)
  if ([double]::IsNaN($Value) -or [double]::IsInfinity($Value)) { return $Value }
  return [math]::Round($Value, $Digits)
}

$gamma = 1.4
$gasR = 287.05
$cp = 1005.0
$ambientK = 298.15
$drivetrain = 0.88
$kgpsToLbMin = 132.277357
$tipMachLimit = 1.25
$leShroudMachLimit = 1.10
$speedOfSound = [math]::Sqrt($gamma * $gasR * $ambientK)

$records = Import-Csv -LiteralPath $InputCsv
$rows = foreach ($record in $records) {
  $dpIndex = Get-DpIndex $record.Name
  if ($dpIndex -lt $FirstDesignPoint -or $dpIndex -gt $LastDesignPoint) { continue }

  $pr = Get-Number $record.P1
  $massFlow = Get-Number $record.P2
  $rpm = Get-Number $record.P3
  $relVelRatio = Get-Number $record.P4
  $d3 = Get-Number $record.P5
  $d3Hub = Get-Number $record.P6
  $beta3 = Get-Number $record.P7
  $beta5 = Get-Number $record.P8
  $rake = Get-Number $record.P9
  $nMain = Get-Number $record.P10
  $etaIsen = Get-Number $record.P11
  $etaPoly = Get-Number $record.P12
  $power = Get-Number $record.P14
  $machU5 = Get-Number $record.P15
  $d5 = Get-Number $record.P18
  $vistaU5 = Get-Number $record.P19
  $mrelLEshr = Get-Number $record.P21
  $mrelLErms = Get-Number $record.P22
  $throat = Get-Number $record.P23
  $incHub = Get-Number $record.P24
  $incShr = Get-Number $record.P25

  $flowLbMin = $massFlow * $kgpsToLbMin
  $totalFlowLbMin = 2.0 * $flowLbMin
  $whpLow = $totalFlowLbMin * 9.5 * $drivetrain
  $whpHigh = $totalFlowLbMin * 10.5 * $drivetrain
  $idealHead = $cp * $ambientK * ([math]::Pow($pr, ($gamma - 1.0) / $gamma) - 1.0)
  $specificWork = $idealHead / [math]::Max($etaIsen, 0.01)
  $outletK = $ambientK + ($specificWork / $cp)
  $tipSpeedD3 = [math]::PI * ($d3 / 1000.0) * $rpm / 60.0
  $mechanicalTipMach = $tipSpeedD3 / $speedOfSound
  $area = [math]::PI * [math]::Pow($d3 / 2000.0, 2.0)
  $phi = $massFlow / [math]::Max($area * $tipSpeedD3, 1.0e-12)
  $psiIsen = $idealHead / [math]::Max($tipSpeedD3 * $tipSpeedD3, 1.0e-12)
  $psiActual = $specificWork / [math]::Max($tipSpeedD3 * $tipSpeedD3, 1.0e-12)
  $omega = 2.0 * [math]::PI * $rpm / 60.0
  $q = $massFlow / 1.184
  $ns = $omega * [math]::Sqrt([math]::Max($q, 1.0e-12)) / [math]::Pow([math]::Max($idealHead, 1.0e-9), 0.75)
  $ds = ($d3 / 1000.0) * [math]::Pow([math]::Max($idealHead, 1.0e-9), 0.25) / [math]::Sqrt([math]::Max($q, 1.0e-12))

  $passTip = $machU5 -le $tipMachLimit
  $passLE = $mrelLEshr -le $leShroudMachLimit
  $status = @()
  if ($pr -lt 3.45) { $status += "PR_OUT" }
  if ($flowLbMin -lt 35.0) { $status += "FLOW_OUT" }
  if (-not $passTip) { $status += "TIP_SPEED_MACH_OVER_1p25" }
  if (-not $passLE) { $status += "LE_SHROUD_MACH_OVER_1p10" }
  if ($status.Count -eq 0) { $status += "PASS_TARGET_WINDOW" }

  $score = 0.0
  $score += [math]::Min(30.0, [math]::Max(0.0, ($pr - 3.0) / 0.45 * 30.0))
  $score += [math]::Min(25.0, [math]::Max(0.0, ($flowLbMin - 30.0) / 5.0 * 25.0))
  $score += [math]::Min(20.0, [math]::Max(0.0, ($etaIsen - 0.76) / 0.05 * 20.0))
  $score += [math]::Min(15.0, [math]::Max(0.0, ($tipMachLimit - $machU5) / 0.05 * 15.0))
  $score += [math]::Min(10.0, [math]::Max(0.0, ($leShroudMachLimit - $mrelLEshr) / 0.15 * 10.0))
  if (-not $passTip) { $score -= 20.0 * [math]::Min(1.0, ($machU5 - $tipMachLimit) / 0.05) }
  if (-not $passLE) { $score -= 20.0 * [math]::Min(1.0, ($mrelLEshr - $leShroudMachLimit) / 0.10) }

  [pscustomobject]@{
    DesignPoint = $record.Name
    PressureRatio = Round-N $pr 3
    MassFlow_kg_s = Round-N $massFlow 4
    CorrectedFlow_lb_min_per_turbo = Round-N $flowLbMin 2
    CorrectedFlow_lb_min_total = Round-N $totalFlowLbMin 2
    EstimatedWhp_total_low_at_88pct = [int][math]::Round($whpLow)
    EstimatedWhp_total_high_at_88pct = [int][math]::Round($whpHigh)
    CorrectedSpeed_krpm = Round-N ($rpm / 1000.0) 1
    RelVelRatio = Round-N $relVelRatio 3
    D3ShrUser_mm = Round-N $d3 2
    D3Hub_mm = Round-N $d3Hub 2
    D5_mm = Round-N $d5 2
    TrimProxy_D5_D3_sq_pct = Round-N (100.0 * $d5 * $d5 / [math]::Max($d3 * $d3, 1.0e-12)) 1
    Beta3Shr_deg = Round-N $beta3 2
    Beta5_deg = Round-N $beta5 2
    Rake_deg = Round-N $rake 2
    NMain = Round-N $nMain 0
    EtaIsen = Round-N $etaIsen 4
    EtaPoly = Round-N $etaPoly 4
    CompressorPower_kW_per_turbo = Round-N $power 2
    SpecificWork_kJ_kg = Round-N ($specificWork / 1000.0) 1
    IdealHead_kJ_kg = Round-N ($idealHead / 1000.0) 1
    EstOutletTemp_C_at_25C_inlet = Round-N ($outletK - 273.15) 1
    EstOutletTemp_F_at_77F_inlet = Round-N (($outletK - 273.15) * 9.0 / 5.0 + 32.0) 0
    TipSpeed_D3_m_s = Round-N $tipSpeedD3 1
    MechanicalTipMach_D3_at_25C = Round-N $mechanicalTipMach 3
    Vista_U5_m_s = Round-N $vistaU5 1
    MachU5 = Round-N $machU5 4
    TipSpeedMachMarginTo1p25 = Round-N ($tipMachLimit - $machU5) 4
    MrelLEshr = Round-N $mrelLEshr 4
    LEShroudMachMarginTo1p10 = Round-N ($leShroudMachLimit - $mrelLEshr) 4
    MrelLErms = Round-N $mrelLErms 4
    FlowCoeff_global_phi = Round-N $phi 4
    LoadingCoeff_isentropic_psi = Round-N $psiIsen 4
    LoadingCoeff_actual_psi = Round-N $psiActual 4
    SpecificSpeed_Ns = Round-N $ns 4
    SpecificDiameter_Ds = Round-N $ds 4
    ThroatAreaLE_mm2 = Round-N $throat 1
    IncLEhub_deg = Round-N $incHub 2
    IncLEshr_deg = Round-N $incShr 2
    PassTipSpeedMach1p25 = $passTip
    PassLEShroudMach1p10 = $passLE
    PassSplitMachGates = ($passTip -and $passLE)
    AutomotiveGateStatus = ($status -join ";")
    AutomotiveScore = [int][math]::Round([math]::Max(0.0, $score))
  }
}

$rows = @($rows | Sort-Object {[int](Get-DpIndex $_.DesignPoint)})
$csvPath = "$OutputPrefix.csv"
$jsonPath = "$OutputPrefix.json"
$summary = [pscustomobject]@{
  generated_at = (Get-Date).ToString("s")
  source = $InputCsv
  first_design_point = $FirstDesignPoint
  last_design_point = $LastDesignPoint
  hard_constraints = [pscustomobject]@{
    D3ShrUser_mm = 67.0
    MachU5_tip_speed_mach = "<= 1.25"
    MrelLEshr = "<= 1.10"
    note = "MechanicalTipMach_D3_at_25C is tracked separately; Vista MachU5 is used as the tip-speed Mach gate."
  }
  rows = $rows
  best_passing_by_pr_flow = @($rows | Where-Object { $_.PassSplitMachGates } | Sort-Object @{Expression="PressureRatio";Descending=$true}, @{Expression="MassFlow_kg_s";Descending=$true}, @{Expression="AutomotiveScore";Descending=$true} | Select-Object -First 5)
  best_score = @($rows | Sort-Object @{Expression="AutomotiveScore";Descending=$true}, @{Expression="PressureRatio";Descending=$true}, @{Expression="MassFlow_kg_s";Descending=$true} | Select-Object -First 5)
}

$rows | Export-Csv -LiteralPath $csvPath -NoTypeInformation -Encoding ASCII
$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $jsonPath -Encoding ASCII

[pscustomobject]@{
  Csv = (Resolve-Path -LiteralPath $csvPath).Path
  Json = (Resolve-Path -LiteralPath $jsonPath).Path
  Rows = $rows.Count
  BestPassing = $summary.best_passing_by_pr_flow | Select-Object -First 1
} | Format-List
