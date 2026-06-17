param(
  [string[]]$Files = @(),
  # Hard-fail (exit 1) if Perl is unavailable so embedded-Perl syntax cannot be
  # checked. Off by default: not every dev box has Perl, and the caller may
  # accept a static-only check. Turn on in CI / before a production push.
  [switch]$RequirePerl
)

$ErrorActionPreference = "Continue"
$script:Issues = New-Object System.Collections.Generic.List[string]
$script:Warnings = New-Object System.Collections.Generic.List[string]
$script:PerlSkipped = $false

function Add-Issue {
  param([string]$Message)
  [void]$script:Issues.Add($Message)
}

function Add-Warning {
  param([string]$Message)
  [void]$script:Warnings.Add($Message)
}

function Resolve-CseFiles {
  param([string[]]$InputFiles)
  if ($InputFiles -and $InputFiles.Count -gt 0) {
    # Test-Path-guard each requested path: Resolve-Path under EAP=Continue silently
    # drops a nonexistent entry, so an unchecked CSE could otherwise still exit 0.
    $resolved = New-Object System.Collections.Generic.List[string]
    foreach ($f in $InputFiles) {
      if (Test-Path -LiteralPath $f) {
        [void]$resolved.Add((Resolve-Path -LiteralPath $f).Path)
      }
      else {
        Add-Issue "Requested file not found: $f"
      }
    }
    return $resolved.ToArray()
  }
  $searchRoots = @()
  if (Test-Path -LiteralPath ".\CSE_files") {
    $searchRoots += ".\CSE_files"
  }
  $searchRoots += "."
  return $searchRoots |
    Select-Object -Unique |
    ForEach-Object { Get-ChildItem -Path $_ -Filter *.cse -File } |
    Where-Object { $_.Name -notmatch 'Report\.cse$' } |
    ForEach-Object { $_.FullName } |
    Select-Object -Unique
}

function Get-PerlPath {
  $candidates = @(
    "C:\Program Files\Git\usr\bin\perl.exe",
    "C:\Program Files (x86)\Git\usr\bin\perl.exe"
  )
  foreach ($candidate in $candidates) {
    if (Test-Path -LiteralPath $candidate) {
      return $candidate
    }
  }
  $cmd = Get-Command perl -ErrorAction SilentlyContinue
  if ($cmd) {
    return $cmd.Source
  }
  return $null
}

function Get-CclOpenToken {
  param([string]$Line)
  if ($Line -match '^\s*([A-Z][A-Z ]+):\s*$') {
    return $Matches[1]
  }
  if ($Line -match '^\s*((?:COMMENT|TABLE|CHART|CONTOUR|POLYLINE|VIEW|LINE|RESPONSE FIELD):.+?)\s*$') {
    return ($Matches[1] -split ':')[0]
  }
  return $null
}

function Get-ExpressionDefinitions {
  param(
    [string]$File,
    [string[]]$Lines
  )

  $defs = [System.Collections.Generic.Dictionary[string,int]]::new([System.StringComparer]::Ordinal)
  $seenIgnoreCase = [System.Collections.Generic.Dictionary[string,int]]::new([System.StringComparer]::OrdinalIgnoreCase)
  $stack = New-Object System.Collections.Generic.List[string]

  for ($i = 0; $i -lt $Lines.Count; $i++) {
    $line = $Lines[$i]
    if ($line -match '^\s*END\s*$') {
      if ($stack.Count -gt 0) {
        $stack.RemoveAt($stack.Count - 1)
      }
      continue
    }

    $openToken = Get-CclOpenToken $line
    if ($openToken) {
      [void]$stack.Add($openToken)
      continue
    }

    $inExpressions = $stack.Count -gt 0 -and $stack[$stack.Count - 1] -eq "EXPRESSIONS"
    if (-not $inExpressions) {
      continue
    }

    $trimmed = $line.Trim()
    if (-not $trimmed -or $trimmed.StartsWith("####")) {
      continue
    }

    if ($trimmed -match '^([^#!>][^=]*?)\s*=\s*(.+)$') {
      $name = $Matches[1].Trim()
      $lineNo = $i + 1
      # Compute both collision verdicts BEFORE mutating $defs: an ordinal dup
      # (exact same spelling) and a case-only dup (differs only by case from a
      # prior name). Reading $defs/$seenIgnoreCase after inserting $name made
      # the case-only check unreachable (the name was always present by then).
      $dupOrdinal = $defs.ContainsKey($name)
      $dupCaseOnly = (-not $dupOrdinal) -and $seenIgnoreCase.ContainsKey($name)
      if ($dupOrdinal) {
        Add-Issue "${File}:$lineNo duplicate CEL expression '$name' first seen at line $($defs[$name])"
      }
      else {
        $defs[$name] = $lineNo
      }

      if ($dupCaseOnly) {
        Add-Issue "${File}:$lineNo case-only CEL expression collision '$name' near line $($seenIgnoreCase[$name])"
      }
      elseif (-not $seenIgnoreCase.ContainsKey($name)) {
        $seenIgnoreCase[$name] = $lineNo
      }
    }
  }

  return $defs
}

function Test-CclBlockBalance {
  param(
    [string]$File,
    [string[]]$Lines
  )

  $stack = New-Object System.Collections.Generic.List[string]
  for ($i = 0; $i -lt $Lines.Count; $i++) {
    $line = $Lines[$i]
    $lineNo = $i + 1
    if ($line -match '^\s*END\s*$') {
      if ($stack.Count -eq 0) {
        Add-Issue "${File}:$lineNo stray END"
      }
      else {
        $stack.RemoveAt($stack.Count - 1)
      }
      continue
    }

    $openToken = Get-CclOpenToken $line
    if ($openToken) {
      [void]$stack.Add($openToken)
    }
  }

  if ($stack.Count -gt 0) {
    Add-Issue "${File}: unclosed CCL blocks: $($stack -join ', ')"
  }
}

function Test-CommentContinuations {
  param(
    [string]$File,
    [string[]]$Lines
  )

  for ($i = 0; $i -lt $Lines.Count; $i++) {
    if ($Lines[$i] -notmatch '^\s*Comment Text\s*=\s*\\\s*$') {
      continue
    }

    $j = $i + 1
    while ($j -lt $Lines.Count -and $Lines[$j] -notmatch '^\s*END\s*$') {
      $nextIsEnd = ($j -lt $Lines.Count - 1) -and ($Lines[$j + 1] -match '^\s*END\s*$')
      if (-not $nextIsEnd -and $Lines[$j] -notmatch '\\\s*$') {
        Add-Issue "${File}:$($j + 1) comment continuation missing trailing backslash"
      }
      $j++
    }
  }
}

function Test-ObjectNameDuplicates {
  param(
    [string]$File,
    [string[]]$Lines
  )

  # R12: COMMENT:Run Verdict is intentionally defined twice in CW_8.cse and TW_7.cse
  # - an early-positioned placeholder (ahead of the Quick-Reference table) whose text
  # is re-issued in place after the diagnosis engine computes the verdict. CFX-Post
  # keeps the first-definition report position and applies the late content (verified
  # in an interactive load 2026-06-13; last-writer-wins, cf. Test-DuplicateCells).
  # Exactly ONE re-issue is sanctioned per file; a further duplicate (3rd definition)
  # is still flagged. All other duplicate report objects remain errors.
  $reissueAllowed = @{ 'COMMENT:Run Verdict' = 1 }
  $reissueUsed = @{}

  $seen = @{}
  for ($i = 0; $i -lt $Lines.Count; $i++) {
    if ($Lines[$i] -match '^(COMMENT|TABLE|CHART|CONTOUR|POLYLINE|VIEW|LINE):(.+)$') {
      $key = "$($Matches[1]):$($Matches[2].Trim())"
      if ($seen.ContainsKey($key)) {
        $allowed = $reissueAllowed[$key]
        $used = $reissueUsed[$key]
        if (-not $used) { $used = 0 }
        if ($allowed -and $used -lt $allowed) {
          $reissueUsed[$key] = $used + 1
        }
        else {
          Add-Issue "${File}:$($i + 1) duplicate object '$key' first seen at line $($seen[$key])"
        }
      }
      else {
        $seen[$key] = $i + 1
      }
    }
  }
}

function Get-ExpressionReferences {
  param([string[]]$Lines)

  $refs = New-Object System.Collections.Generic.List[object]
  for ($i = 0; $i -lt $Lines.Count; $i++) {
    $line = $Lines[$i]
    $lineNo = $i + 1

    foreach ($match in [regex]::Matches($line, 'safeEval\("([^"]+)"\)|exprExists\("([^"]+)"\)')) {
      $expr = if ($match.Groups[1].Success) { $match.Groups[1].Value } else { $match.Groups[2].Value }
      [void]$refs.Add([pscustomobject]@{ Line = $lineNo; Kind = "perl"; Expr = $expr })
    }

    $optRow = [regex]::Match($line, 'optRow\([^,]+,\s*"[^"]+",\s*"([^"]*)"')
    if ($optRow.Success) {
      [void]$refs.Add([pscustomobject]@{ Line = $lineNo; Kind = "optRow"; Expr = $optRow.Groups[1].Value })
    }

    $constraint = [regex]::Match($line, '^!\s*\["[^"]+",\s*"([^"]+)"')
    if ($constraint.Success) {
      [void]$refs.Add([pscustomobject]@{ Line = $lineNo; Kind = "constraint"; Expr = $constraint.Groups[1].Value })
    }

    if ($line -match '^\s*([A-Z]+\d+)\s*=\s*"=([^"]+)".*?,\s*False,\s*[0-9a-f]{6},') {
      [void]$refs.Add([pscustomobject]@{ Line = $lineNo; Kind = "cell"; Expr = $Matches[2] })
    }
  }

  return $refs
}

function Test-References {
  param(
    [string]$File,
    [string[]]$Lines,
    [System.Collections.Generic.Dictionary[string,int]]$Definitions
  )

  $commonAllowed = @(
    "mfr", "Q0 in", "Shaft Power", "U te", "D te",
    "M rel in", "M rel le", "M rel te", "M rel out",
    "W le", "W te", "Pt in", "Pt out", "Tt in", "Tt out",
    "H in", "H out", "h in", "h te",
    "M abs in", "M abs le", "M abs te", "M abs out",
    "Eta Baines", "Eta Rodgers", "M rel te hub turb"
  )

  $refs = Get-ExpressionReferences $Lines
  foreach ($ref in $refs) {
    if ($ref.Expr -eq "") {
      Add-Issue "${File}:$($ref.Line) empty expression reference in $($ref.Kind)"
      continue
    }
    if (-not $Definitions.ContainsKey($ref.Expr) -and $commonAllowed -notcontains $ref.Expr) {
      Add-Issue "${File}:$($ref.Line) unresolved $($ref.Kind) expression reference '$($ref.Expr)'"
    }
  }
}

function Test-LineHygiene {
  param(
    [string]$File,
    [string[]]$Lines
  )

  for ($i = 0; $i -lt $Lines.Count; $i++) {
    $line = $Lines[$i]
    $lineNo = $i + 1
    if (([regex]::Matches($line, '"')).Count % 2 -ne 0) {
      Add-Issue "${File}:$lineNo odd number of double quotes"
    }
    if ($line -match '[^\x00-\x7F]') {
      Add-Issue "${File}:$lineNo non-ASCII character present"
    }
  }
}

function Test-StalePatterns {
  param(
    [string]$File,
    [string[]]$Lines
  )

  $patterns = @(
    "DOE CSV",
    "write DOE CSV",
    "fully non-dimensional",
    "non-dimensional alternative",
    "CW_DOE",
    "TW_DOE",
    "Params_",
    "appended",
    "OUTPUT PARAMETER",
    "style='background:#.*';padding",
    'Total Pressure Ratio",       False',
    'Polytropic Efficiency TT",    False'
  )

  for ($i = 0; $i -lt $Lines.Count; $i++) {
    foreach ($pattern in $patterns) {
      if ($Lines[$i] -match $pattern) {
        Add-Issue "${File}:$($i + 1) stale or risky pattern '$pattern'"
      }
    }
  }
}

function Test-PerlSyntax {
  param(
    [string]$File,
    [string]$PerlPath
  )

  if (-not $PerlPath) {
    $script:PerlSkipped = $true
    if ($RequirePerl) {
      Add-Issue "$File embedded Perl syntax NOT checked: Perl not found and -RequirePerl was set. Install Perl (e.g. Git for Windows ships one) or drop -RequirePerl."
    } else {
      Add-Warning "Perl not found; skipped embedded Perl syntax check"
    }
    return
  }

  $temp = New-TemporaryFile
  try {
    Get-Content -LiteralPath $File |
      Where-Object { $_ -match '^!' } |
      ForEach-Object { $_ -replace '^!\s?', '' } |
      Set-Content -LiteralPath $temp.FullName -Encoding ASCII

    $output = & $PerlPath -c $temp.FullName 2>&1
    if ($LASTEXITCODE -ne 0) {
      Add-Issue "$File embedded Perl syntax failed: $($output -join ' ')"
    }
  }
  finally {
    Remove-Item -LiteralPath $temp.FullName -Force -ErrorAction SilentlyContinue
  }
}

# T8a: duplicate cell coordinate within a single CELLS: block (silent
# last-writer-wins in CFX-Post).
function Test-DuplicateCells {
  param([string]$File, [string[]]$Lines)
  $inCells = $false
  $seen = $null
  for ($i = 0; $i -lt $Lines.Count; $i++) {
    $line = $Lines[$i]
    if ($line -match '^\s*(?:TABLE )?CELLS:\s*$') {
      $inCells = $true
      $seen = @{}
      continue
    }
    if ($inCells -and $line -match '^\s*END\s*$') {
      $inCells = $false
      $seen = $null
      continue
    }
    if ($inCells -and $line -match '^\s*([A-Z]+\d+)\s*=') {
      $coord = $Matches[1]
      if ($seen.ContainsKey($coord)) {
        Add-Issue "${File}:$($i + 1) duplicate cell coordinate '$coord' in CELLS block (first at line $($seen[$coord]); CFX-Post keeps the last)"
      }
      else {
        $seen[$coord] = $i + 1
      }
    }
  }
}

# T8b: warn when a checked file readsessions the automotive helper but no sibling
# automotive_helpers.cse exists next to it.
function Test-HelperSibling {
  param([string]$File, [string[]]$Lines)
  $usesHelper = $Lines | Where-Object { $_ -match 'readsession\s+filename=\$autoHelper' -or $_ -match 'AUTOMOTIVE_HELPERS_CSE' }
  if (-not $usesHelper) { return }
  $sibling = Join-Path (Split-Path -Parent $File) "automotive_helpers.cse"
  if (-not (Test-Path -LiteralPath $sibling)) {
    Add-Warning "${File}: readsessions the automotive helper but no sibling automotive_helpers.cse found at $sibling (set AUTOMOTIVE_HELPERS_CSE or copy the helper alongside)."
  }
}

# T8c: warn on header lines that look like a CCL object/block declaration but are
# not a recognized open token, so a new CCL object type surfaces instead of
# silently skewing the END-balance count.
function Test-UnknownObjectTypes {
  param([string]$File, [string[]]$Lines)
  for ($i = 0; $i -lt $Lines.Count; $i++) {
    $line = $Lines[$i]
    if ($line -match '^\s*[!#>]') { continue }
    if ($line -match '[<>]') { continue }   # skip embedded HTML in Comment Text
    # Case-SENSITIVE: a genuine CCL object header is ALL-CAPS word(s) + colon.
    if ($line -cmatch '^\s*[A-Z][A-Z ]+:\s*\S' -and -not (Get-CclOpenToken $line)) {
      Add-Warning "${File}:$($i + 1) unrecognized CCL object-type header '$($line.Trim())' (not in the known open-token set; may skew block balance)."
    }
  }
}

# When invoked as `powershell -File check-cse.ps1 -Files a b c`, only the first value
# binds to $Files; the rest land in $args. Fold them back so every requested path is
# checked (each still flows through the Resolve-CseFiles not-found guard below).
if ($args.Count -gt 0) { $Files = @($Files) + @($args | ForEach-Object { [string]$_ }) }
$resolvedFiles = @(Resolve-CseFiles $Files)
if ($resolvedFiles.Count -eq 0) {
  Write-Host "No .cse files found."
  exit 1
}

$perlPath = Get-PerlPath
foreach ($file in $resolvedFiles) {
  $lines = @(Get-Content -LiteralPath $file)
  Test-CclBlockBalance $file $lines
  Test-CommentContinuations $file $lines
  Test-ObjectNameDuplicates $file $lines
  $defs = Get-ExpressionDefinitions $file $lines
  Test-References $file $lines $defs
  Test-LineHygiene $file $lines
  Test-StalePatterns $file $lines
  Test-DuplicateCells $file $lines
  Test-HelperSibling $file $lines
  Test-UnknownObjectTypes $file $lines
  Test-PerlSyntax $file $perlPath
}

Write-Host "Checked $($resolvedFiles.Count) CSE file(s)."
if ($script:PerlSkipped -and -not $RequirePerl) {
  Write-Host "  >>> PERL SYNTAX NOT CHECKED - Perl not found on this machine. Embedded-Perl errors will NOT be caught. Install Perl (Git for Windows ships one) for full coverage."
}
if ($script:Warnings.Count -gt 0) {
  Write-Host "Warnings:"
  foreach ($warning in $script:Warnings) {
    Write-Host "  WARN: $warning"
  }
}

if ($script:Issues.Count -gt 0) {
  Write-Host "Issues:"
  foreach ($issue in $script:Issues) {
    Write-Host "  FAIL: $issue"
  }
  exit 1
}

Write-Host "All checks passed."
exit 0
