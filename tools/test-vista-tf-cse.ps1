param(
  [string]$CsePath = (Join-Path $PSScriptRoot '..\CSE_files\save\VistaTFCentrifugalCompressorReport.cse'),
  [switch]$FailOnError
)

$ErrorActionPreference = 'Stop'

$resolvedCse = Resolve-Path -LiteralPath $CsePath
$text = Get-Content -LiteralPath $resolvedCse -Raw
$issues = New-Object System.Collections.Generic.List[string]

$macroBuildMatches = [regex]::Matches($text, "\`$macroBuildId\s*=\s*'(?<id>\d+)'")
if ($macroBuildMatches.Count -ne 1) {
  $issues.Add("Expected exactly one `$macroBuildId assignment, found $($macroBuildMatches.Count).")
}
else {
  $buildId = $macroBuildMatches[0].Groups['id'].Value
  $labelIds = [regex]::Matches($text, 'Macro Build \d{8}p(?<id>\d+)') | ForEach-Object { $_.Groups['id'].Value } | Sort-Object -Unique
  foreach ($labelId in $labelIds) {
    if ($labelId -ne $buildId) {
      $issues.Add("Macro build label id $labelId does not match `$macroBuildId $buildId.")
    }
  }
}

if ($text -match 'CUEPost::evaluate') {
  $issues.Add('Direct CUEPost::evaluate calls are not allowed in this Vista TF macro; they can write CFD-Post error-log entries for row reductions.')
}

if ($text -match '<<"CCL"' -or $text -match '(?m)^CCL\s*$') {
  $issues.Add('Embedded Perl heredoc CCL blocks are not allowed here; use concatenated Perl strings so CSE parsing cannot split the heredoc terminator.')
}

$compactTableEmits = ([regex]::Matches($text, 'PlotToolsExt::CreateResultsTable\(\s*\$tableName')).Count
if ($compactTableEmits -ne 1) {
  $issues.Add("Expected exactly one compact handoff table emission, found $compactTableEmits.")
}

foreach ($required in @(
  'Export Chart Name = $chartName',
  'de_haller',
  'choke_margin',
  'M_s',
  'row metric live object source',
  'row metric source fresh'
)) {
  if ($text -notlike "*$required*") {
    $issues.Add("Required Vista TF guard text not found: $required")
  }
}

$perlExe = 'C:\Program Files\Git\usr\bin\perl.exe'
if (-not (Test-Path -LiteralPath $perlExe)) {
  $perlCmd = Get-Command perl -ErrorAction SilentlyContinue
  if ($perlCmd) { $perlExe = $perlCmd.Source }
}

if (-not (Test-Path -LiteralPath $perlExe)) {
  $issues.Add('Perl executable not found for embedded macro syntax check.')
}
else {
  $tempRoot = Join-Path ([IO.Path]::GetTempPath()) ("vista_tf_cse_check_{0}" -f ([guid]::NewGuid().ToString('N')))
  New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null
  try {
    Set-Content -LiteralPath (Join-Path $tempRoot 'PlotToolsExt.pm') -Value 'package PlotToolsExt; 1;' -Encoding ASCII
    Set-Content -LiteralPath (Join-Path $tempRoot 'VistaTFChartExt.pm') -Value 'package VistaTFChartExt; sub new { bless {}, shift } sub Caption {} sub AddLine {} sub Plot {} 1;' -Encoding ASCII
    $perlLines = Get-Content -LiteralPath $resolvedCse | Where-Object { $_.StartsWith('!') } | ForEach-Object { $_.Substring(1) }
    $macroPath = Join-Path $tempRoot 'macro.pl'
    Set-Content -LiteralPath $macroPath -Value $perlLines -Encoding ASCII
    $oldErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $compile = & $perlExe '-I' $tempRoot '-c' $macroPath 2>&1
    $compileExitCode = $LASTEXITCODE
    $ErrorActionPreference = $oldErrorActionPreference
    if ($compileExitCode -ne 0) {
      $issues.Add("Embedded Perl syntax check failed: $($compile -join ' ')")
    }
  }
  finally {
    Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
  }
}

$result = [pscustomobject]@{
  generatedAtLocal = (Get-Date).ToString('s')
  csePath = $resolvedCse.Path
  status = if ($issues.Count -eq 0) { 'pass' } else { 'fail' }
  issueCount = $issues.Count
  issues = @($issues)
}

$result

if ($FailOnError -and $issues.Count -gt 0) {
  exit 1
}
