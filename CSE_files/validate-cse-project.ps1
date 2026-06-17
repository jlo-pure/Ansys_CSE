param(
  [switch]$SkipVistaTf,
  [switch]$SkipAliasFixtureTests,
  [switch]$SkipCheckCseFixtureTests,
  [switch]$WorkspaceHealth,
  [switch]$BaselineRun,
  # Forwarded to tools\check-cse.ps1: hard-fail if Perl is unavailable so
  # embedded-Perl syntax cannot be checked. Off by default (not every box has Perl).
  [switch]$RequirePerl,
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

# Single source of truth for the AI-handoff schema version. Bump this ONE literal in
# the same change as the J-group schema bump; the cross-file contract audit and the
# -BaselineRun JSON assertion both read it (T1: previously two independent literals here).
$script:ExpectedSchema = "1.5"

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
    [Parameter(Mandatory = $true)][string]$Prefix,
    [switch]$Quiet,
    [switch]$PassThru
  )

  if (-not (Test-Path -LiteralPath $Path)) {
    throw "Missing CSE file for alias audit: $Path"
  }

  $lines = @(Get-Content -LiteralPath $Path)
  $definitions = @{}
  $aliases = @()
  $aiMetrics = @()
  $responseFields = New-Object System.Collections.Generic.List[object]
  $issues = New-Object System.Collections.Generic.List[string]
  $numWidth = 2   # alias numbers are 2 digits (Axx/Bxx); see out-of-range scan below

  # Track CCL block nesting (T5) so an indented `name = value` is only treated as
  # an expression DEFINITION when it sits inside an EXPRESSIONS block - not when
  # it is a report attribute such as "Report Format = HTML" / "CFX Post Version = 22.0".
  $stack = New-Object System.Collections.Generic.List[string]
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = [string]$lines[$i]
    $lineNo = $i + 1

    if ($line -match '^\s*END\s*$') {
      if ($stack.Count -gt 0) { $stack.RemoveAt($stack.Count - 1) }
      continue
    }
    $openToken = $null
    if ($line -match '^\s*([A-Z][A-Z ]+):\s*$') { $openToken = $Matches[1] }
    elseif ($line -match '^\s*((?:COMMENT|TABLE|CHART|CONTOUR|POLYLINE|VIEW|LINE|RESPONSE FIELD):.+?)\s*$') { $openToken = ($Matches[1] -split ':')[0] }
    if ($openToken) {
      # Record each Workbench RESPONSE FIELD opener (the name after the colon) so the
      # parity check below can confirm it tracks the optimizer alias set 1:1.
      if ($openToken -eq "RESPONSE FIELD" -and $line -match '^\s*RESPONSE FIELD:\s*(.+?)\s*$') {
        [void]$responseFields.Add([pscustomobject]@{ Line = $lineNo; Name = $Matches[1].Trim(); ExprName = $null })
      }
      [void]$stack.Add($openToken); continue
    }

    $inExpressions = $stack.Count -gt 0 -and $stack[$stack.Count - 1] -eq "EXPRESSIONS"

    # Inside a RESPONSE FIELD block, capture its `Expression Name = <alias>` so parity
    # can assert the field keys on its own name (how CFD-Post names the output param).
    if ($responseFields.Count -gt 0 -and $stack.Count -gt 0 -and $stack[$stack.Count - 1] -eq "RESPONSE FIELD" `
        -and $line -match '^\s*Expression Name\s*=\s*(.+?)\s*$') {
      $responseFields[$responseFields.Count - 1].ExprName = $Matches[1].Trim()
      continue
    }

    if ($inExpressions -and $line -match '^\s{2,}([^=!#>][^=]*?)\s*=\s*(.+?)\s*$') {
      $name = $Matches[1].Trim()
      if ($name -notmatch '^[A-Z]+\d+$') {
        $definitions[$name] = $lineNo
      }
    }

    # Alias prefix length is derived from $Prefix (T9), not hardcoded to 1 char.
    if ($line -match ("^\s+(" + [regex]::Escape($Prefix) + "\d{$numWidth}\s+[^=]+?)\s*=\s*(.+?)\s*$")) {
      $aliasName = $Matches[1].Trim()
      $rhs = $Matches[2].Trim()
      $num = [int]$aliasName.Substring($Prefix.Length, $numWidth)
      $aliases += [pscustomobject]@{
        Line = $lineNo
        Number = $num
        Name = $aliasName
        Rhs = $rhs
      }
    }
    elseif ($line -match ("^\s+" + [regex]::Escape($Prefix) + "\d{" + ($numWidth + 1) + ",}\s+[^=]+?\s*=")) {
      [void]$issues.Add("$Path line ${lineNo}: $Prefix alias number out of audited ${numWidth}-digit range: $($line.Trim())")
    }
    # Sibling under-width guard (D9): a single-digit alias (e.g. A5 instead of the
    # zero-padded A05) matches neither the 2-digit capture above nor the 3+digit
    # over-width scan, so it would otherwise be invisible to every downstream check.
    # Mirror the 2-digit capture's structure (number + whitespace + descriptive text
    # + '=') so a TABLE-CELLS coordinate like `A1 = "Metric"` - which has no text
    # between the coordinate and '=' - is NOT mistaken for a malformed alias.
    elseif ($line -match ("^\s+" + [regex]::Escape($Prefix) + "\d(?!\d)\s+[^=]+?\s*=")) {
      [void]$issues.Add("$Path line ${lineNo}: $Prefix alias number out of audited ${numWidth}-digit range: $($line.Trim())")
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

  # Workbench response-field parity (WB-RF). Only enforced when the file actually ships a
  # PARAMETERIZATION/RESPONSE FIELD block, so fixtures and the helper (no block) are exempt.
  # Guards static-block drift: every OBJ/CON/GATE optimizer alias must be exposed as a
  # Workbench response field, no INFO/DoNotOptimize alias may be, and each response field
  # must name a real alias via a matching `Expression Name`. The role token is the 3rd
  # whitespace field of the alias name (e.g. "A07 CW CON ..." -> CON). The objective+
  # constraint aliases are the optimization-relevant set DesignXplorer/optiSLang read back;
  # INFO trackers are deliberately not exposed. Handoff: CSE_WB_RESPONSE_FIELDS_20260616.
  if ($responseFields.Count -gt 0) {
    $exposed = @{}
    foreach ($rf in $responseFields) {
      if ($exposed.ContainsKey($rf.Name)) {
        [void]$issues.Add("$Path line $($rf.Line): duplicate RESPONSE FIELD '$($rf.Name)'")
      }
      else {
        $exposed[$rf.Name] = $rf.Line
      }
    }
    $aliasByName = @{}
    foreach ($a in $aliases) { $aliasByName[$a.Name] = $a }

    foreach ($rf in $responseFields) {
      if (-not $aliasByName.ContainsKey($rf.Name)) {
        [void]$issues.Add("$Path line $($rf.Line): RESPONSE FIELD '$($rf.Name)' does not match any $Prefix optimizer alias")
      }
      if ($null -eq $rf.ExprName) {
        [void]$issues.Add("$Path line $($rf.Line): RESPONSE FIELD '$($rf.Name)' is missing its 'Expression Name' line")
      }
      elseif ($rf.ExprName -ne $rf.Name) {
        [void]$issues.Add("$Path line $($rf.Line): RESPONSE FIELD '$($rf.Name)' Expression Name '$($rf.ExprName)' does not match the field name")
      }
    }

    foreach ($a in $aliases) {
      $tokens = $a.Name -split '\s+'
      if ($tokens.Count -lt 3) { continue }
      $role = $tokens[2]
      $isExposed = $exposed.ContainsKey($a.Name)
      if ($role -eq "OBJ" -or $role -eq "CON" -or $role -eq "GATE") {
        if (-not $isExposed) {
          [void]$issues.Add("$Path line $($a.Line): $role alias '$($a.Name)' is not exposed as a Workbench response field")
        }
      }
      elseif ($role -eq "INFO") {
        if ($isExposed) {
          [void]$issues.Add("$Path line $($a.Line): INFO alias '$($a.Name)' must not be exposed as a Workbench response field")
        }
      }
    }
  }

  if ($issues.Count -gt 0) {
    if (-not $Quiet) {
      foreach ($issue in $issues) {
        Write-Host "FAIL: $issue"
      }
    }
    $issueText = ($issues | ForEach-Object { [string]$_ }) -join "`n"
    throw "Alias audit failed for ${Path}`n$issueText"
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

  # Compress consecutive gap numbers into ranges, e.g. 22-29,43-89.
  $gapText = ""
  if ($gaps.Count -gt 0) {
    $sorted = @($gaps | ForEach-Object { [int]$_ } | Sort-Object)
    $ranges = @()
    $runStart = $sorted[0]
    $runEnd = $sorted[0]
    for ($i = 1; $i -lt $sorted.Count; $i++) {
      if ($sorted[$i] -eq $runEnd + 1) {
        $runEnd = $sorted[$i]
      } else {
        $ranges += if ($runStart -eq $runEnd) { "$runStart" } else { "$runStart-$runEnd" }
        $runStart = $sorted[$i]
        $runEnd = $sorted[$i]
      }
    }
    $ranges += if ($runStart -eq $runEnd) { "$runStart" } else { "$runStart-$runEnd" }
    $gapText = " gaps: " + ($ranges -join ",")
  }
  if (-not $Quiet) {
    Write-Host ("{0}: {1} aliases, {2} aiMetric entries.{3}" -f (Split-Path -Leaf $Path), $aliases.Count, $aiMetrics.Count, $gapText)
  }

  if ($PassThru) {
    return [pscustomobject]@{
      Path = $Path
      Prefix = $Prefix
      AliasCount = $aliases.Count
      AiMetricCount = $aiMetrics.Count
      AiMetricNames = @($aiMetrics | ForEach-Object { $_.Metric })
    }
  }
}

function Invoke-CseAliasAuditExpectedFailure {
  param(
    [Parameter(Mandatory = $true)][string]$Path,
    [Parameter(Mandatory = $true)][string]$Prefix,
    [Parameter(Mandatory = $true)][string[]]$ExpectedPatterns
  )

  $failed = $false
  $message = ""
  try {
    Test-CseAliasHandoff -Path $Path -Prefix $Prefix -Quiet
  }
  catch {
    $failed = $true
    $message = $_.Exception.Message
  }

  if (-not $failed) {
    throw "Alias audit regression fixture unexpectedly passed: $Path"
  }

  foreach ($pattern in $ExpectedPatterns) {
    if ($message -notlike "*$pattern*") {
      throw "Alias audit regression fixture $Path failed, but did not report expected pattern '$pattern'. Message: $message"
    }
  }

  Write-Host ("{0}: failed as expected" -f (Split-Path -Leaf $Path))
}

function Invoke-CseAliasAuditExpectedPass {
  # E13 regression: a VALID fixture that must PASS the alias audit. Guards a
  # false-positive: a bare 3-digit TABLE-CELLS coordinate (e.g. `A100 = "..."`, which
  # appears once a table runs past 99 rows) must NOT be mistaken for an over-width
  # malformed alias. Pre-E13 the over-width scan matched `A\d{3,}\s` and false-failed it.
  param(
    [Parameter(Mandatory = $true)][string]$Path,
    [Parameter(Mandatory = $true)][string]$Prefix
  )
  if (-not (Test-Path -LiteralPath $Path)) {
    throw "Alias audit OK fixture not found: $Path"
  }
  try {
    Test-CseAliasHandoff -Path $Path -Prefix $Prefix -Quiet | Out-Null
  }
  catch {
    throw "Alias audit OK fixture unexpectedly failed: $Path. Message: $($_.Exception.Message)"
  }
  Write-Host ("{0}: passed as expected" -f (Split-Path -Leaf $Path))
}

function Invoke-CheckCseFixture {
  # D10: regression-test a check-cse.ps1 STATIC detector against a fixture crafted to
  # trip exactly that detector. Run check-cse in a CHILD powershell so its `exit` does
  # not terminate this script (and so the real CLI path is exercised). One fixture per
  # call (a single -Files value binds fine; the multi-value -File quirk does not apply).
  param(
    [Parameter(Mandatory = $true)][string]$Path,
    [string[]]$ExpectedPatterns = @(),
    [int]$ExpectedExitCode = 1
  )
  # Native-exe invocation: localize EAP so a child stderr write cannot raise here.
  $ErrorActionPreference = "Continue"
  if (-not (Test-Path -LiteralPath $Path)) {
    throw "check-cse fixture not found: $Path"
  }
  $psExe = Join-Path $PSHOME "powershell.exe"
  $output = & $psExe -NoProfile -File $checkCse -Files $Path
  $code = $LASTEXITCODE
  $text = ($output | ForEach-Object { [string]$_ }) -join "`n"
  if ($code -ne $ExpectedExitCode) {
    throw "check-cse fixture $Path exited $code (expected $ExpectedExitCode). Output:`n$text"
  }
  foreach ($pattern in $ExpectedPatterns) {
    if ($text -notlike "*$pattern*") {
      throw "check-cse fixture $Path exited as expected but did not report '$pattern'. Output:`n$text"
    }
  }
  $verb = if ($ExpectedExitCode -eq 0) { "passed as expected" } else { "failed as expected" }
  Write-Host ("{0}: {1}" -f (Split-Path -Leaf $Path), $verb)
  $global:LASTEXITCODE = 0   # so the Invoke-CheckedBlock wrapper does not see the child's exit 1
}

function Get-ExportGuardBlock {
  param([Parameter(Mandatory = $true)][string]$Path)
  # Return the 4-line AI-handoff export-guard anchor (the `if (!defined(&aiJson)...`
  # line plus the 3 lines that set status/error and warn) as a single string, so
  # the cross-file contract audit can assert it is byte-identical across files.
  $lines = @(Get-Content -LiteralPath $Path)
  for ($i = 0; $i -lt $lines.Count; $i++) {
    if ($lines[$i] -match 'if \(!defined\(&aiJson\)') {
      if ($i + 3 -ge $lines.Count) { return $null }
      return ($lines[$i..($i + 3)] -join "`n")
    }
  }
  return $null
}

$checkCse = Join-Path $repoRoot "tools\check-cse.ps1"
$cseFiles = @(
  (Join-Path $cseRoot "CW_8.cse"),
  (Join-Path $cseRoot "TW_7.cse"),
  $helperCse,
  (Join-Path $cseRoot "save\VistaTF_AutomotiveCW_OutputOverlay_1.cse")
)

if (-not (Test-Path -LiteralPath $checkCse)) {
  throw "Missing CSE checker: $checkCse"
}

Invoke-CheckedBlock -Label "CSE static syntax" -Block {
  & $checkCse -Files $cseFiles -RequirePerl:$RequirePerl
}

Invoke-CheckedBlock -Label "Optimizer alias audit" -Block {
  Test-CseAliasHandoff -Path (Join-Path $cseRoot "CW_8.cse") -Prefix "A"
  Test-CseAliasHandoff -Path (Join-Path $cseRoot "TW_7.cse") -Prefix "B"
}

# Cross-file contract audit: keeps CW_8/TW_7 in lock-step on the machine-readable
# handoff contract so U5-style drift cannot reappear. Pinned to the current
# schema; bump $expectedSchema here in the same change as the J-group schema bump.
Invoke-CheckedBlock -Label "Cross-file contract audit (schema $script:ExpectedSchema)" -Block {
  $expectedSchema = $script:ExpectedSchema
  $cwPath = Join-Path $cseRoot "CW_8.cse"
  $twPath = Join-Path $cseRoot "TW_7.cse"
  $issues = New-Object System.Collections.Generic.List[string]

  # (a) schema_version literal: exactly one per file, equal across files, == expected.
  $schemaOf = @{}
  foreach ($p in @($cwPath, $twPath)) {
    $leaf = Split-Path -Leaf $p
    $found = @(Select-String -LiteralPath $p -Pattern 'schema_version\s*=>\s*"([^"]+)"' -AllMatches |
      ForEach-Object { $_.Matches } | ForEach-Object { $_.Groups[1].Value })
    if ($found.Count -ne 1) {
      [void]$issues.Add("${leaf}: expected exactly one schema_version literal, found $($found.Count)")
    }
    else {
      $schemaOf[$leaf] = $found[0]
      if ($found[0] -ne $expectedSchema) {
        [void]$issues.Add("${leaf}: schema_version '$($found[0])' != expected '$expectedSchema'")
      }
    }
  }
  if ($schemaOf.Count -eq 2 -and $schemaOf["CW_8.cse"] -ne $schemaOf["TW_7.cse"]) {
    [void]$issues.Add("schema_version mismatch: CW='$($schemaOf['CW_8.cse'])' TW='$($schemaOf['TW_7.cse'])'")
  }

  # (b) shared-core aiMetric names present in BOTH files (machine-independent core).
  $sharedCore = @(
    "mass_flow", "mass_flow_imbalance", "cp_jkgk", "cv_jkgk", "gamma", "theta",
    "delta", "power_error", "rothalpy_error", "efficiency_cross_check",
    "yplus_max", "bpf_hz",
    # Unified names (J6) that README documents the audit as enforcing; both
    # producers already emit all three, so a single-file rename re-introducing
    # 1.3-era drift now fails the audit instead of passing silently.
    "corrected_mass_flow", "tt_isentropic_efficiency_pct", "specific_work_jkg"
  )
  $cwInfo = Test-CseAliasHandoff -Path $cwPath -Prefix "A" -Quiet -PassThru
  $twInfo = Test-CseAliasHandoff -Path $twPath -Prefix "B" -Quiet -PassThru
  foreach ($entry in @(
      [pscustomobject]@{ Leaf = "CW_8.cse"; Names = @($cwInfo.AiMetricNames) },
      [pscustomobject]@{ Leaf = "TW_7.cse"; Names = @($twInfo.AiMetricNames) })) {
    $missing = @($sharedCore | Where-Object { $entry.Names -notcontains $_ })
    if ($missing.Count -gt 0) {
      [void]$issues.Add("$($entry.Leaf): missing shared-core aiMetric(s): $($missing -join ', ')")
    }
  }

  # (c) export-guard block byte-identical across files.
  $cwGuard = Get-ExportGuardBlock $cwPath
  $twGuard = Get-ExportGuardBlock $twPath
  if (-not $cwGuard) { [void]$issues.Add("CW_8.cse: export-guard anchor not found") }
  if (-not $twGuard) { [void]$issues.Add("TW_7.cse: export-guard anchor not found") }
  if ($cwGuard -and $twGuard -and $cwGuard -ne $twGuard) {
    [void]$issues.Add("export-guard block differs between CW_8.cse and TW_7.cse")
  }

  if ($issues.Count -gt 0) {
    foreach ($i in $issues) { Write-Host "FAIL: $i" }
    throw "Cross-file contract audit failure(s):`n$($issues -join "`n")"
  }
  Write-Host ("Cross-file contract audit OK: schema {0}, {1} shared-core metrics present in both, export-guard identical." -f $expectedSchema, $sharedCore.Count)
}

if (-not $SkipAliasFixtureTests) {
  $fixtureRoot = Join-Path $cseRoot "test_fixtures"
  Invoke-CheckedBlock -Label "Alias audit regression fixtures" -Block {
    Invoke-CseAliasAuditExpectedFailure `
      -Path (Join-Path $fixtureRoot "alias_audit_bad_duplicate_number.fixture") `
      -Prefix "A" `
      -ExpectedPatterns @("duplicate A alias number 0")
    Invoke-CseAliasAuditExpectedFailure `
      -Path (Join-Path $fixtureRoot "alias_audit_bad_duplicate_rhs_and_missing_alias.fixture") `
      -Prefix "A" `
      -ExpectedPatterns @("duplicate alias RHS 'Fixture Target One'", "references undefined expression 'Fixture Missing Target'")
    Invoke-CseAliasAuditExpectedFailure `
      -Path (Join-Path $fixtureRoot "alias_audit_bad_ai_metrics.fixture") `
      -Prefix "B" `
      -ExpectedPatterns @("duplicate aiMetric name 'Fixture AI Metric'", "references undefined expression 'Fixture Missing AI Target'")
    Invoke-CseAliasAuditExpectedFailure `
      -Path (Join-Path $fixtureRoot "alias_audit_bad_no_aliases.fixture") `
      -Prefix "A" `
      -ExpectedPatterns @("No A optimizer aliases found")
    Invoke-CseAliasAuditExpectedFailure `
      -Path (Join-Path $fixtureRoot "alias_audit_bad_report_attribute_target.fixture") `
      -Prefix "A" `
      -ExpectedPatterns @("references undefined expression 'Report Format'")
    Invoke-CseAliasAuditExpectedFailure `
      -Path (Join-Path $fixtureRoot "alias_audit_bad_single_digit.fixture") `
      -Prefix "A" `
      -ExpectedPatterns @("alias number out of audited 2-digit range")
    # WB-RF parity: a missing OBJ/CON/GATE exposure, an exposed INFO, and a response
    # field with no backing alias must each be reported (guards static-block drift).
    Invoke-CseAliasAuditExpectedFailure `
      -Path (Join-Path $fixtureRoot "alias_audit_bad_response_field_parity.fixture") `
      -Prefix "A" `
      -ExpectedPatterns @(
        "CON alias 'A01 CW CON Second' is not exposed as a Workbench response field",
        "INFO alias 'A02 CW INFO Third' must not be exposed as a Workbench response field",
        "RESPONSE FIELD 'A09 CW CON Phantom' does not match any A optimizer alias")
    Invoke-CseAliasAuditExpectedPass `
      -Path (Join-Path $fixtureRoot "alias_audit_ok_3digit_cell.fixture") `
      -Prefix "A"
  }
}

if (-not $SkipCheckCseFixtureTests) {
  $checkCseFixtureRoot = Join-Path $cseRoot "test_fixtures"
  Invoke-CheckedBlock -Label "check-cse detector regression fixtures" -Block {
    Invoke-CheckCseFixture -Path (Join-Path $checkCseFixtureRoot "checkcse_bad_duplicate_cell.fixture") `
      -ExpectedPatterns @("duplicate cell coordinate")
    Invoke-CheckCseFixture -Path (Join-Path $checkCseFixtureRoot "checkcse_bad_unclosed_block.fixture") `
      -ExpectedPatterns @("unclosed CCL blocks")
    Invoke-CheckCseFixture -Path (Join-Path $checkCseFixtureRoot "checkcse_bad_comment_continuation.fixture") `
      -ExpectedPatterns @("comment continuation missing trailing backslash")
    Invoke-CheckCseFixture -Path (Join-Path $checkCseFixtureRoot "checkcse_bad_nonascii.fixture") `
      -ExpectedPatterns @("non-ASCII character")
    # R12 object-reissue exemption pin: a 3rd COMMENT:Run Verdict must FAIL...
    Invoke-CheckCseFixture -Path (Join-Path $checkCseFixtureRoot "checkcse_bad_object_dup_3x.fixture") `
      -ExpectedPatterns @("duplicate object 'COMMENT:Run Verdict'")
    # ...but exactly one sanctioned re-issue (2 definitions) must PASS.
    Invoke-CheckCseFixture -Path (Join-Path $checkCseFixtureRoot "checkcse_ok_object_reissue_2x.fixture") `
      -ExpectedExitCode 0
    # E2 regression: `-Files a b` via `powershell -File` must check EVERY path. Pre-E2,
    # only the first value bound to $Files and the rest fell into $args, so a bad SECOND
    # file slipped through (exit 0). Pass good-then-bad; require the bad one to be caught.
    $e2ok  = Join-Path $checkCseFixtureRoot "checkcse_ok_object_reissue_2x.fixture"
    $e2bad = Join-Path $checkCseFixtureRoot "checkcse_bad_unclosed_block.fixture"
    $e2out = & (Join-Path $PSHOME "powershell.exe") -NoProfile -File $checkCse -Files $e2ok $e2bad
    $e2code = $LASTEXITCODE
    $global:LASTEXITCODE = 0
    if ($e2code -ne 1) {
      $e2text = ($e2out | ForEach-Object { [string]$_ }) -join "`n"
      throw "check-cse multi-file -Files regression (E2): expected exit 1 (second/bad file checked), got $e2code. Output:`n$e2text"
    }
    Write-Host "checkcse multi-file -Files (E2): second file checked as expected"
  }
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
  # Capture the run start (UTC) so we can reject a STALE handoff: run-cfdpost-case
  # fetches handoffJson from a persistent workDir with -Optional, so a leftover
  # JSON from a previous run would otherwise pass ExitCode==0 unnoticed.
  $baselineStartUtc = (Get-Date).ToUniversalTime()
  $clockSkewToleranceSec = 600

  Invoke-CheckedBlock -Label "CFX-Post baseline cases" -Block {
    & $baselineRunner -CaseKey $CaseKey -RunId $runId
  }
  $localRunDir = Join-Path (Join-Path $repoRoot "remote_runs") $runId
  $summaryPath = Join-Path $localRunDir "summary.json"
  if (-not (Test-Path -LiteralPath $summaryPath)) {
    throw "Baseline runner did not produce summary: $summaryPath"
  }
  $summary = Get-Content -LiteralPath $summaryPath -Raw | ConvertFrom-Json
  $failedCases = @($summary | Where-Object { [int]$_.ExitCode -ne 0 })
  if ($failedCases.Count -gt 0) {
    $failedText = ($failedCases | ForEach-Object { "$($_.Case) exit $($_.ExitCode)" }) -join ", "
    throw "CFX-Post baseline case failure(s): $failedText"
  }

  # ----------------------------------------------------------------------
  # Assert on the GENERATED handoff JSON for each case. ExitCode==0 alone
  # does not prove the export macro ran (it is wrapped in eval; failures
  # only surface in HTML). Verify the JSON exists, parses, matches schema,
  # is fresh, has the expected shape, and carries exactly the aiMetric set
  # declared in the matching .cse.
  Invoke-CheckedBlock -Label "Baseline handoff JSON assertions" -Block {
    $configPath = Join-Path $repoRoot "config\cfd-pipeline.json"
    if (-not (Test-Path -LiteralPath $configPath)) {
      throw "Missing pipeline config for baseline assertions: $configPath"
    }
    $pipeline = Get-Content -Raw -LiteralPath $configPath | ConvertFrom-Json

    # aiMetric name set per CSE file (canonical contract for the metrics array).
    $aiMetricByCse = @{}
    $cwInfo = Test-CseAliasHandoff -Path (Join-Path $cseRoot "CW_8.cse") -Prefix "A" -Quiet -PassThru
    $twInfo = Test-CseAliasHandoff -Path (Join-Path $cseRoot "TW_7.cse") -Prefix "B" -Quiet -PassThru
    $aiMetricByCse["CW_8.cse"] = @($cwInfo.AiMetricNames)
    $aiMetricByCse["TW_7.cse"] = @($twInfo.AiMetricNames)

    $wanted = @{}
    foreach ($key in $CaseKey) { $wanted[$key] = $true }
    $selected = @($pipeline.cfdpostCases | Where-Object { $wanted.ContainsKey($_.key) })

    $assertIssues = New-Object System.Collections.Generic.List[string]
    foreach ($case in $selected) {
      $cseLeaf = Split-Path -Leaf ([string]$case.cse)
      $handoffLeaf = "$($case.key)_$($case.handoffJson)"
      $handoffPath = Join-Path $localRunDir $handoffLeaf

      if (-not (Test-Path -LiteralPath $handoffPath)) {
        [void]$assertIssues.Add("$($case.key): handoff JSON not fetched: $handoffPath")
        continue
      }

      try {
        $h = Get-Content -Raw -LiteralPath $handoffPath | ConvertFrom-Json
      }
      catch {
        [void]$assertIssues.Add("$($case.key): handoff JSON does not parse ($handoffPath): $($_.Exception.Message)")
        continue
      }

      $sv = [string]$h.schema_version
      if ($sv -ne $script:ExpectedSchema) {
        [void]$assertIssues.Add("$($case.key): schema_version '$sv' (expected $script:ExpectedSchema)")
      }

      foreach ($topKey in @("mesh", "trust", "doe_fit", "metrics")) {
        if ($null -eq $h.$topKey) {
          [void]$assertIssues.Add("$($case.key): missing top-level key '$topKey'")
        }
      }

      # Freshness: created_utc must be at/after the run start (minus skew).
      $created = $null
      if ($h.created_utc) {
        try { $created = ([datetime]::Parse([string]$h.created_utc, $null, [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal)) }
        catch { $created = $null }
      }
      if ($null -eq $created) {
        [void]$assertIssues.Add("$($case.key): created_utc missing or unparseable ('$($h.created_utc)')")
      }
      elseif ($created -lt $baselineStartUtc.AddSeconds(-$clockSkewToleranceSec)) {
        [void]$assertIssues.Add("$($case.key): STALE handoff - created_utc $($created.ToString('o')) predates run start $($baselineStartUtc.ToString('o')) beyond ${clockSkewToleranceSec}s skew")
      }

      # Batch runs cannot populate mesh counts (runCCL is GUI-only): expect null.
      if ($null -ne $h.mesh) {
        if ($null -ne $h.mesh.nodes -or $null -ne $h.mesh.elements) {
          [void]$assertIssues.Add("$($case.key): mesh.nodes/elements expected null in batch but got nodes=$($h.mesh.nodes) elements=$($h.mesh.elements)")
        }
      }

      # Metric-name set must equal the aiMetric names in the matching .cse.
      $expectedNames = $aiMetricByCse[$cseLeaf]
      if ($null -eq $expectedNames) {
        [void]$assertIssues.Add("$($case.key): no aiMetric reference set for cse '$cseLeaf'")
      }
      else {
        $actualNames = @($h.metrics | ForEach-Object { [string]$_.name })
        $missingNames = @($expectedNames | Where-Object { $actualNames -notcontains $_ })
        $extraNames = @($actualNames | Where-Object { $expectedNames -notcontains $_ })
        if ($missingNames.Count -gt 0) {
          [void]$assertIssues.Add("$($case.key): metrics missing aiMetric name(s): $($missingNames -join ', ')")
        }
        if ($extraNames.Count -gt 0) {
          [void]$assertIssues.Add("$($case.key): metrics has unexpected name(s) not in .cse: $($extraNames -join ', ')")
        }
      }

      Write-Host ("{0}: handoff JSON OK ({1} metrics, schema {2})" -f $case.key, @($h.metrics | ForEach-Object { $_ }).Count, $sv)
    }

    if ($assertIssues.Count -gt 0) {
      foreach ($issue in $assertIssues) { Write-Host "FAIL: $issue" }
      throw "Baseline handoff JSON assertion failure(s):`n$($assertIssues -join "`n")"
    }
  }
}

Write-Host ""
Write-Host "CSE project validation passed."
Write-Host "AUTOMOTIVE_HELPERS_CSE=$env:AUTOMOTIVE_HELPERS_CSE"
