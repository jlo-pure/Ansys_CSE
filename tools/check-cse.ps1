param(
  [string[]]$Files = @()
)

$ErrorActionPreference = "Continue"
$script:Issues = New-Object System.Collections.Generic.List[string]
$script:Warnings = New-Object System.Collections.Generic.List[string]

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
    return $InputFiles | ForEach-Object { Resolve-Path -LiteralPath $_ } | ForEach-Object { $_.Path }
  }
  return Get-ChildItem -Path . -Filter *.cse -File | ForEach-Object { $_.FullName }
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
  if ($Line -match '^\s*((?:COMMENT|TABLE|CHART|CONTOUR|POLYLINE|VIEW|LINE):.+?)\s*$') {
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
      $hasExactName = $defs.ContainsKey($name)
      $hasCaseInsensitiveName = $seenIgnoreCase.ContainsKey($name)

      if ($hasExactName) {
        Add-Issue "${File}:$lineNo duplicate CEL expression '$name' first seen at line $($defs[$name])"
      }
      else {
        if ($hasCaseInsensitiveName) {
          Add-Issue "${File}:$lineNo case-only CEL expression collision '$name' near line $($seenIgnoreCase[$name])"
        }
        $defs[$name] = $lineNo
      }

      if (-not $hasCaseInsensitiveName) {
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

  $seen = @{}
  for ($i = 0; $i -lt $Lines.Count; $i++) {
    if ($Lines[$i] -match '^(COMMENT|TABLE|CHART|CONTOUR|POLYLINE|VIEW|LINE):(.+)$') {
      $key = "$($Matches[1]):$($Matches[2].Trim())"
      if ($seen.ContainsKey($key)) {
        Add-Issue "${File}:$($i + 1) duplicate object '$key' first seen at line $($seen[$key])"
      }
      else {
        $seen[$key] = $i + 1
      }
    }
  }
}

function Test-CfdPostBuiltinExpressionNames {
  param(
    [string]$File,
    [System.Collections.Generic.Dictionary[string,int]]$Definitions
  )

  $builtinNames = @(
    "Density",
    "Dynamic Viscosity",
    "Local Speed of Sound",
    "Mach Number",
    "Mach Number in Stn Frame",
    "Pressure",
    "Static Enthalpy",
    "Static Entropy",
    "Temperature",
    "Total Density in Stn Frame",
    "Total Enthalpy in Stn Frame",
    "Total Pressure in Rel Frame",
    "Total Pressure in Stn Frame",
    "Total Temperature in Stn Frame",
    "Velocity",
    "Velocity Circumferential",
    "Velocity Cubed",
    "Velocity in Stn Frame",
    "Velocity in Stn Frame Circumferential",
    "Velocity Meridional",
    "Velocity Squared"
  )

  foreach ($name in $builtinNames) {
    if ($Definitions.ContainsKey($name)) {
      Add-Issue "${File}:$($Definitions[$name]) CEL expression '$name' collides with a CFD-Post built-in result/object name"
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

function Test-PerlQuotedAtSigns {
  param(
    [string]$File,
    [string[]]$Lines
  )

  for ($i = 0; $i -lt $Lines.Count; $i++) {
    $line = $Lines[$i]
    if ($line -notmatch '^\s*!') {
      continue
    }

    foreach ($quoted in [regex]::Matches($line, '"(?:\\.|[^"\\])*"')) {
      $badAt = [regex]::Match($quoted.Value, '(?<!\\)@[A-Za-z_][A-Za-z0-9_]*')
      if ($badAt.Success) {
        Add-Issue "${File}:$($i + 1) unescaped Perl array interpolation '$($badAt.Value)' inside quoted string"
      }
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
    Add-Warning "Perl not found; skipped embedded Perl syntax check"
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
  Test-CfdPostBuiltinExpressionNames $file $defs
  Test-References $file $lines $defs
  Test-PerlQuotedAtSigns $file $lines
  Test-LineHygiene $file $lines
  Test-StalePatterns $file $lines
  Test-PerlSyntax $file $perlPath
}

Write-Host "Checked $($resolvedFiles.Count) CSE file(s)."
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
