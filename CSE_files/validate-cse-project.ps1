param(
  [switch]$SkipVistaTf,
  [switch]$WorkspaceHealth,
  [switch]$BaselineRun,
  [string[]]$CaseKey = @("TW_BASELINE", "CW_BASELINE")
)

$ErrorActionPreference = "Stop"

$cseRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $cseRoot

$helperCse = Join-Path $cseRoot "automotive_helpers.cse"
if (-not (Test-Path -LiteralPath $helperCse)) {
  throw "Missing required helper: $helperCse"
}

$env:AUTOMOTIVE_HELPERS_CSE = ((Resolve-Path -LiteralPath $helperCse).Path -replace "\\", "/")
$env:PYTHONDONTWRITEBYTECODE = "1"

function Invoke-CheckedBlock {
  param(
    [Parameter(Mandatory = $true)][string]$Label,
    [Parameter(Mandatory = $true)][scriptblock]$Block
  )

  Write-Host ""
  Write-Host "== $Label =="
  $global:LASTEXITCODE = 0
  & $Block
  if ($LASTEXITCODE -ne 0) {
    throw "$Label failed with exit code $LASTEXITCODE"
  }
}

function Test-CseAliasHandoff {
  param(
    [Parameter(Mandatory = $true)][string]$Path,
    [Parameter(Mandatory = $true)][string]$Prefix
  )

  if (-not (Test-Path -LiteralPath $Path)) {
    throw "Missing CSE file for alias audit: $Path"
  }

  $lines = Get-Content -LiteralPath $Path
  $definitions = @{}
  $aliases = @()
  $aiMetrics = @()

  for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = [string]$lines[$i]
    $lineNo = $i + 1

    if ($line -match '^\s{2,}([^=!#][^=]*?)\s*=\s*(.+?)\s*$') {
      $name = $Matches[1].Trim()
      if ($name -notmatch '^[A-Z]+\d+$') {
        $definitions[$name] = $lineNo
      }
    }

    if ($line -match ("^\s+(" + [regex]::Escape($Prefix) + "\d{2}\s+[^=]+?)\s*=\s*(.+?)\s*$")) {
      $aliasName = $Matches[1].Trim()
      $rhs = $Matches[2].Trim()
      $num = [int]$aliasName.Substring(1, 2)
      $aliases += [pscustomobject]@{
        Line = $lineNo
        Number = $num
        Name = $aliasName
        Rhs = $rhs
      }
    }

    foreach ($match in [regex]::Matches($line, 'aiMetric\("([^"]+)"\s*,\s*"([^"]+)"\)')) {
      $aiMetrics += [pscustomobject]@{
        Line = $lineNo
        Metric = $match.Groups[1].Value
        Expression = $match.Groups[2].Value
      }
    }
  }

  if ($aliases.Count -eq 0) {
    throw "No $Prefix optimizer aliases found in $Path"
  }

  $issues = New-Object System.Collections.Generic.List[string]

  $aliases | Group-Object Number | Where-Object { $_.Count -gt 1 } | ForEach-Object {
    $names = ($_.Group | ForEach-Object { "$($_.Name) line $($_.Line)" }) -join "; "
    [void]$issues.Add("$Path duplicate $Prefix alias number $($_.Name): $names")
  }

  $aliases | Group-Object Rhs | Where-Object { $_.Count -gt 1 } | ForEach-Object {
    $names = ($_.Group | ForEach-Object { "$($_.Name) line $($_.Line)" }) -join "; "
    [void]$issues.Add("$Path duplicate alias RHS '$($_.Name)': $names")
  }

  foreach ($alias in $aliases) {
    if (-not $definitions.ContainsKey($alias.Rhs)) {
      [void]$issues.Add("$Path line $($alias.Line): alias '$($alias.Name)' references undefined expression '$($alias.Rhs)'")
    }
  }

  $aiMetrics | Group-Object Metric | Where-Object { $_.Count -gt 1 } | ForEach-Object {
    $names = ($_.Group | ForEach-Object { "$($_.Metric) line $($_.Line)" }) -join "; "
    [void]$issues.Add("$Path duplicate aiMetric name '$($_.Name)': $names")
  }

  foreach ($metric in $aiMetrics) {
    if (-not $definitions.ContainsKey($metric.Expression)) {
      [void]$issues.Add("$Path line $($metric.Line): aiMetric '$($metric.Metric)' references undefined expression '$($metric.Expression)'")
    }
  }

  if ($issues.Count -gt 0) {
    foreach ($issue in $issues) {
      Write-Host "FAIL: $issue"
    }
    throw "Alias audit failed for $Path"
  }

  $numbers = @($aliases | ForEach-Object { $_.Number } | Sort-Object -Unique)
  $min = ($numbers | Measure-Object -Minimum).Minimum
  $max = ($numbers | Measure-Object -Maximum).Maximum
  $gaps = @()
  for ($n = $min; $n -le $max; $n++) {
    if ($numbers -notcontains $n) {
      $gaps += $n
    }
  }

  $gapText = if ($gaps.Count -gt 0) { " gaps: " + (($gaps | ForEach-Object { "{0:D2}" -f ([int]$_) }) -join ",") } else { "" }
  Write-Host ("{0}: {1} aliases, {2} aiMetric entries.{3}" -f (Split-Path -Leaf $Path), $aliases.Count, $aiMetrics.Count, $gapText)
}

$checkCse = Join-Path $repoRoot "tools\check-cse.ps1"
$cseFiles = @(
  (Join-Path $cseRoot "CW_8.cse"),
  (Join-Path $cseRoot "TW_7.cse"),
  $helperCse,
  (Join-Path $cseRoot "VistaTF_AutomotiveCW_OutputOverlay_1.cse")
)

if (-not (Test-Path -LiteralPath $checkCse)) {
  throw "Missing CSE checker: $checkCse"
}

Invoke-CheckedBlock -Label "CSE static syntax" -Block {
  & $checkCse -Files $cseFiles
}

Invoke-CheckedBlock -Label "Optimizer alias audit" -Block {
  Test-CseAliasHandoff -Path (Join-Path $cseRoot "CW_8.cse") -Prefix "A"
  Test-CseAliasHandoff -Path (Join-Path $cseRoot "TW_7.cse") -Prefix "B"
}

if (-not $SkipVistaTf) {
  $vistaTest = Join-Path $repoRoot "tools\test-vista-tf-cse.ps1"
  if (-not (Test-Path -LiteralPath $vistaTest)) {
    throw "Missing Vista TF test script: $vistaTest"
  }
  Invoke-CheckedBlock -Label "Vista TF macro regression" -Block {
    & $vistaTest -FailOnError
  }
}

if ($WorkspaceHealth) {
  $healthTest = Join-Path $repoRoot "tools\test-ansys-cse-workspace-health.ps1"
  if (-not (Test-Path -LiteralPath $healthTest)) {
    throw "Missing workspace health script: $healthTest"
  }
  Invoke-CheckedBlock -Label "Workspace health" -Block {
    & $healthTest -FailOnError
  }
}

if ($BaselineRun) {
  $runId = "cse_project_validate_{0}" -f (Get-Date -Format "yyyyMMdd_HHmmss")
  $baselineRunner = Join-Path $repoRoot "tools\run-cfdpost-case.ps1"
  if (-not (Test-Path -LiteralPath $baselineRunner)) {
    throw "Missing CFX-Post baseline runner: $baselineRunner"
  }
  Invoke-CheckedBlock -Label "CFX-Post baseline cases" -Block {
    & $baselineRunner -CaseKey $CaseKey -RunId $runId
  }
  $summaryPath = Join-Path (Join-Path $repoRoot "remote_runs") (Join-Path $runId "summary.json")
  if (-not (Test-Path -LiteralPath $summaryPath)) {
    throw "Baseline runner did not produce summary: $summaryPath"
  }
  $summary = Get-Content -LiteralPath $summaryPath -Raw | ConvertFrom-Json
  $failedCases = @($summary | Where-Object { [int]$_.ExitCode -ne 0 })
  if ($failedCases.Count -gt 0) {
    $failedText = ($failedCases | ForEach-Object { "$($_.Case) exit $($_.ExitCode)" }) -join ", "
    throw "CFX-Post baseline case failure(s): $failedText"
  }
}

Write-Host ""
Write-Host "CSE project validation passed."
Write-Host "AUTOMOTIVE_HELPERS_CSE=$env:AUTOMOTIVE_HELPERS_CSE"
