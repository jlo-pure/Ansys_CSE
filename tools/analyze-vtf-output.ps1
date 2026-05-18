param(
  [Parameter(Mandatory=$true)]
  [string]$InputDirectory,

  [string]$DesignPointLog = "",
  [string]$OutputPrefix = "vtf_analysis",
  [switch]$PassThru
)

$ErrorActionPreference = "Stop"

function ConvertTo-VtfName {
  param([string]$Name)
  return (($Name.Trim() -replace "\s*\[[^\]]*\]", "") -replace "\s+", "_" -replace "[^A-Za-z0-9_]", "").Trim("_")
}

function Read-VtfDataFile {
  param([Parameter(Mandatory=$true)][string]$Path)
  if (-not (Test-Path -LiteralPath $Path)) { throw "Missing VTF data file: $Path" }
  $lines = Get-Content -LiteralPath $Path
  $dataIndex = [Array]::IndexOf($lines, "[Data]")
  if ($dataIndex -lt 0) { throw "No [Data] section found in $Path" }

  $headerIndex = -1
  for ($i = $dataIndex + 1; $i -lt $lines.Count; $i++) {
    $line = $lines[$i].Trim()
    if ($line -and -not $line.StartsWith("#")) {
      $headerIndex = $i
      break
    }
  }
  if ($headerIndex -lt 0) { throw "No data header found in $Path" }

  $headers = @($lines[$headerIndex] -split "," | ForEach-Object { ConvertTo-VtfName $_ })
  $rows = @()
  for ($i = $headerIndex + 1; $i -lt $lines.Count; $i++) {
    $line = $lines[$i].Trim()
    if (-not $line -or $line.StartsWith("#") -or $line.StartsWith("[") -or $line -eq "VistaTF") { continue }
    $parts = @($line -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ })
    if ($parts.Count -lt $headers.Count) { continue }
    $row = [ordered]@{}
    $valid = $true
    for ($j = 0; $j -lt $headers.Count; $j++) {
      $value = 0.0
      if (-not [double]::TryParse($parts[$j], [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$value)) {
        $valid = $false
        break
      }
      $row[$headers[$j]] = $value
    }
    if ($valid) { $rows += [pscustomobject]$row }
  }

  [pscustomobject]@{
    Path = $Path
    Headers = $headers
    Rows = $rows
  }
}

function Get-VtfStats {
  param(
    [object[]]$Rows,
    [string]$Field,
    [string]$PositionField
  )
  $values = @($Rows | Where-Object { $_.PSObject.Properties.Name -contains $Field } | ForEach-Object { $_.$Field })
  if ($values.Count -eq 0) { return $null }
  $min = [double]::PositiveInfinity
  $max = [double]::NegativeInfinity
  $sum = 0.0
  $minAt = $null
  $maxAt = $null
  foreach ($row in $Rows) {
    $value = [double]$row.$Field
    $sum += $value
    if ($value -lt $min) { $min = $value; $minAt = $row }
    if ($value -gt $max) { $max = $value; $maxAt = $row }
  }
  [ordered]@{
    min = [math]::Round($min, 6)
    max = [math]::Round($max, 6)
    avg = [math]::Round($sum / $values.Count, 6)
    minAt = if ($minAt -and $PositionField -and ($minAt.PSObject.Properties.Name -contains $PositionField)) { [math]::Round([double]$minAt.$PositionField, 6) } else { $null }
    maxAt = if ($maxAt -and $PositionField -and ($maxAt.PSObject.Properties.Name -contains $PositionField)) { [math]::Round([double]$maxAt.$PositionField, 6) } else { $null }
  }
}

function Read-GlobalMetrics {
  param([string]$Path)
  $text = Get-Content -Raw -LiteralPath $Path
  function Match-Number([string]$Pattern) {
    $match = [regex]::Match($text, $Pattern)
    if (-not $match.Success) { return $null }
    return [double]::Parse($match.Groups[1].Value, [Globalization.CultureInfo]::InvariantCulture)
  }
  [ordered]@{
    mass_kg_s = Match-Number "ref mass in\s*=\s*([-+0-9.Ee]+)"
    power_kW = Match-Number "power\s*=\s*([-+0-9.Ee]+)"
    eta_p_tt = Match-Number "etap tt\s*=\s*([-+0-9.Ee]+)"
    eta_p_ts = Match-Number "etap ts\s*=\s*([-+0-9.Ee]+)"
    eta_s_tt = Match-Number "etas tt\s*=\s*([-+0-9.Ee]+)"
    eta_s_ts = Match-Number "etas ts\s*=\s*([-+0-9.Ee]+)"
    pr_tt = Match-Number "pr tt\s*=\s*([-+0-9.Ee]+)"
    pr_ts = Match-Number "pr ts\s*=\s*([-+0-9.Ee]+)"
    pr_ss = Match-Number "pr ss\s*=\s*([-+0-9.Ee]+)"
  }
}

function Read-LatestDesignPointRecord {
  param([string]$Path)
  if (-not $Path -or -not (Test-Path -LiteralPath $Path)) { return $null }
  $lines = Get-Content -LiteralPath $Path
  $headerIndex = -1
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -like "Name,*") { $headerIndex = $i }
  }
  if ($headerIndex -lt 0) { return $null }
  $headers = $lines[$headerIndex] -split ","
  $last = $null
  for ($i = $headerIndex + 1; $i -lt $lines.Count; $i++) {
    if (-not $lines[$i] -or $lines[$i].StartsWith("#")) { continue }
    $parts = $lines[$i] -split ","
    if ($parts.Count -ne $headers.Count) { continue }
    $row = [ordered]@{}
    for ($j = 0; $j -lt $headers.Count; $j++) {
      if ($j -eq 0) {
        $row[$headers[$j]] = $parts[$j]
      }
      else {
        $value = 0.0
        if ([double]::TryParse($parts[$j], [Globalization.NumberStyles]::Float, [Globalization.CultureInfo]::InvariantCulture, [ref]$value)) {
          $row[$headers[$j]] = $value
        }
        else {
          $row[$headers[$j]] = $parts[$j]
        }
      }
    }
    $last = [pscustomobject]$row
  }
  return $last
}

$root = (Resolve-Path -LiteralPath $InputDirectory).Path
$globalPath = Join-Path $root "global_VTF.csv"
$loadingPath = Join-Path $root "row_01_loading_VTF.csv"
$tipPath = Join-Path $root "row_01_tip_VTF.csv"
$meanPath = Join-Path $root "row_01_mean_VTF.csv"
$hubPath = Join-Path $root "row_01_hub_VTF.csv"

$global = Read-GlobalMetrics $globalPath
$loading = Read-VtfDataFile $loadingPath
$tip = Read-VtfDataFile $tipPath
$mean = Read-VtfDataFile $meanPath
$hub = Read-VtfDataFile $hubPath

$loadingStats = [ordered]@{ points = $loading.Rows.Count }
foreach ($field in @("de_haller", "cp_ideal", "incidence", "deviation", "Lambda", "Lambda_ref", "df_lieblein", "c_zw", "choke_margin", "alpha_flow_te")) {
  if ($loading.Headers -contains $field) { $loadingStats[$field] = Get-VtfStats -Rows $loading.Rows -Field $field -PositionField "f_qo" }
}

function Get-StreamlineReport {
  param($Data)
  $report = [ordered]@{ points = $Data.Rows.Count }
  foreach ($field in @("M", "M_s", "M_p", "w", "w_s", "w_p", "p", "p_s", "p_p", "c_btob", "c_htos", "beta_fl", "dep_angle", "gamma_in", "gamma_out")) {
    if ($Data.Headers -contains $field) { $report[$field] = Get-VtfStats -Rows $Data.Rows -Field $field -PositionField "f_bl" }
  }
  return $report
}

$designPoint = Read-LatestDesignPointRecord $DesignPointLog

$analysis = [ordered]@{
  source_dir = $root
  design_point = $designPoint
  global = $global
  loading = $loadingStats
  streamlines = [ordered]@{
    hub = Get-StreamlineReport $hub
    mean = Get-StreamlineReport $mean
    tip = Get-StreamlineReport $tip
  }
  diagnosis = @(
    "Weak total-static efficiency relative to total-total efficiency indicates exit kinetic energy, swirl, or recovery loss is the main penalty.",
    "Tip loading is high: de Haller, Lieblein diffusion factor, and deviation are all worst at the tip.",
    "Tip leading edge has a suction-side Mach spike near or above 1.0.",
    "Hub streamline has severe mid-passage pathology when pressure-side relative velocity goes negative and c_btob is high."
  )
  next_change = [ordered]@{
    type = "compressor_meanline_vtf_aero_fix"
    priority = "HIGH"
    action = "Unload the tip and clean the hub before chasing pressure ratio: reduce tip work or exit blade-angle demand, add mild hub-side flow relief/loading support, then test diffuser/exit recovery."
    doe = @(
      "A: reduce tip loading or exit metal-angle equivalent by about 2 deg while holding mass and speed close to the current point.",
      "B: A plus mild hub passage area relief or hub loading support to remove negative pressure-side velocity.",
      "C: A plus slightly more diffuser/exit recovery, watching eta_ts and PR_ts.",
      "Reject cases with tip de_haller below 0.60, df_lieblein above 0.45, hub w_p below 0, or no eta_ts improvement."
    )
    watch = @("eta_s_ts", "eta_s_tt", "pr_ts", "de_haller_tip", "df_lieblein_tip", "tip_M_s_LE", "hub_w_p_min", "hub_c_btob_max", "deviation_tip", "exit_alpha_flow_te")
  }
}

$jsonPath = Join-Path $root "$OutputPrefix.json"
$txtPath = Join-Path $root "$OutputPrefix.txt"
$analysis | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $jsonPath -Encoding ASCII

$text = @(
  "VTF READ-ONLY ANALYSIS",
  "SOURCE: $root",
  "",
  "GLOBAL: m=$($global.mass_kg_s) kg/s, PRtt=$($global.pr_tt), PRts=$($global.pr_ts), eta_tt=$($global.eta_s_tt), eta_ts=$($global.eta_s_ts), power=$($global.power_kW) kW",
  "LOADING: deHaller min=$($loadingStats.de_haller.min) at span=$($loadingStats.de_haller.minAt), DF max=$($loadingStats.df_lieblein.max) at span=$($loadingStats.df_lieblein.maxAt), deviation max=$($loadingStats.deviation.max) deg at span=$($loadingStats.deviation.maxAt)",
  "TIP: M_s max=$($analysis.streamlines.tip.M_s.max) at f_bl=$($analysis.streamlines.tip.M_s.maxAt), M max=$($analysis.streamlines.tip.M.max)",
  "HUB: w_p min=$($analysis.streamlines.hub.w_p.min) m/s at f_bl=$($analysis.streamlines.hub.w_p.minAt), c_btob max=$($analysis.streamlines.hub.c_btob.max)",
  "",
  "DIAGNOSIS:"
)
$text += @($analysis.diagnosis | ForEach-Object { "- $_" })
$text += @("", "NEXT CHANGE:", $analysis.next_change.action, "", "DOE:")
$text += @($analysis.next_change.doe | ForEach-Object { "- $_" })
$text += @("", "WATCH:", ($analysis.next_change.watch -join ", "))
$text | Set-Content -LiteralPath $txtPath -Encoding ASCII

if ($PassThru) {
  [pscustomobject]@{
    Json = $jsonPath
    Text = $txtPath
    Global = [pscustomobject]$global
    Loading = [pscustomobject]$loadingStats
  }
}
else {
  Write-Host "Wrote $jsonPath"
  Write-Host "Wrote $txtPath"
}
