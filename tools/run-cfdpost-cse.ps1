param(
  [string]$CsePath = "",
  [string]$ResultPath = "",
  [string]$CfdPostExe = "",
  [switch]$ListResults,
  [switch]$RunNewestResult,
  [string]$SearchRoot = "C:\ansys_jobs",
  [string]$LogPath = ""
)

$ErrorActionPreference = "Stop"

function Write-Log {
  param([string]$Message)
  $line = "[{0:yyyy-MM-dd HH:mm:ss}] {1}" -f (Get-Date), $Message
  Write-Host $line
  if ($script:LogPath) {
    Add-Content -LiteralPath $script:LogPath -Value $line -Encoding ASCII
  }
}

function Find-CfdPost {
  $names = @("cfx5post.exe", "cfdpost.exe", "cfx5post", "cfdpost")
  foreach ($name in $names) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd -and (Test-Path -LiteralPath $cmd.Source)) {
      return $cmd.Source
    }
  }

  $roots = @(
    "$env:ProgramFiles\ANSYS Inc",
    "${env:ProgramFiles(x86)}\ANSYS Inc",
    "C:\Program Files\ANSYS Inc",
    "D:\Program Files\ANSYS Inc",
    "D:\ANSYS Inc",
    "C:\ANSYS Inc"
  ) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique

  foreach ($root in $roots) {
    $hit = Get-ChildItem -LiteralPath $root -Recurse -File -Include cfx5post.exe,cfdpost.exe -ErrorAction SilentlyContinue |
      Sort-Object FullName -Descending |
      Select-Object -First 1
    if ($hit) {
      return $hit.FullName
    }
  }
  return ""
}

function Get-ResultCandidates {
  param([string]$Root)
  $roots = New-Object System.Collections.Generic.List[string]
  if ($Root -and (Test-Path -LiteralPath $Root)) {
    [void]$roots.Add($Root)
  }
  $scriptRoot = Split-Path -Parent $PSCommandPath
  if ($scriptRoot -and (Test-Path -LiteralPath $scriptRoot)) {
    [void]$roots.Add($scriptRoot)
  }

  $items = @()
  foreach ($r in ($roots | Select-Object -Unique)) {
    $items += Get-ChildItem -LiteralPath $r -Recurse -File -Filter *.res -ErrorAction SilentlyContinue
  }
  return $items | Sort-Object LastWriteTime -Descending
}

$scriptRoot = Split-Path -Parent $PSCommandPath
$repoRoot = Split-Path -Parent $scriptRoot
if (-not $LogPath) {
  $LogPath = Join-Path $scriptRoot "cfdpost_run_log.txt"
}
$script:LogPath = $LogPath
Set-Content -LiteralPath $script:LogPath -Value ("CFD-Post run log started {0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date)) -Encoding ASCII

Write-Log "Computer: $env:COMPUTERNAME"
Write-Log "User: $env:USERDOMAIN\$env:USERNAME"
Write-Log "Script root: $scriptRoot"

if ($ListResults) {
  $candidates = @(Get-ResultCandidates -Root $SearchRoot)
  if ($candidates.Count -eq 0) {
    Write-Log "No .res files found under '$SearchRoot' or '$scriptRoot'."
    exit 2
  }
  Write-Log "Found $($candidates.Count) .res file(s):"
  $i = 0
  foreach ($r in $candidates | Select-Object -First 50) {
    $i++
    Write-Host ("{0,2}. {1}  {2:n1} MB  {3:yyyy-MM-dd HH:mm:ss}" -f $i, $r.FullName, ($r.Length / 1MB), $r.LastWriteTime)
  }
  exit 0
}

if (-not $CfdPostExe) {
  $CfdPostExe = Find-CfdPost
}
if (-not $CfdPostExe -or -not (Test-Path -LiteralPath $CfdPostExe)) {
  Write-Log "CFD-Post executable not found. Run find-cfdpost.ps1 first or pass -CfdPostExe."
  exit 3
}
Write-Log "CFD-Post executable: $CfdPostExe"

if (-not $CsePath) {
  $default = Join-Path $repoRoot "CSE_files\CW_8.cse"
  if (Test-Path -LiteralPath $default) {
    $CsePath = $default
  }
}
if (-not $CsePath -or -not (Test-Path -LiteralPath $CsePath)) {
  Write-Log "CSE file not found. Pass -CsePath, for example: -CsePath '$repoRoot\CSE_files\CW_8.cse'"
  exit 4
}
Write-Log "CSE file: $CsePath"

$helperCse = Join-Path $repoRoot "CSE_files\automotive_helpers.cse"
if (Test-Path -LiteralPath $helperCse) {
  $env:AUTOMOTIVE_HELPERS_CSE = ((Resolve-Path -LiteralPath $helperCse).Path -replace "\\", "/")
  Write-Log "Automotive helper CSE: $env:AUTOMOTIVE_HELPERS_CSE"
}
else {
  Write-Log "Automotive helper CSE not found. CW_8/TW_7 includes will fail unless AUTOMOTIVE_HELPERS_CSE is already set."
}

if (-not $ResultPath -and $RunNewestResult) {
  $candidate = @(Get-ResultCandidates -Root $SearchRoot | Select-Object -First 1)
  if ($candidate.Count -gt 0) {
    $ResultPath = $candidate[0].FullName
  }
}
if (-not $ResultPath -or -not (Test-Path -LiteralPath $ResultPath)) {
  Write-Log "Result file not found. Pass -ResultPath or use -RunNewestResult after checking -ListResults."
  exit 5
}
Write-Log "Result file: $ResultPath"

$workingDir = Split-Path -Parent $ResultPath
Write-Log "Working directory: $workingDir"

# Official CFD-Post batch form is: cfdpost -batch session.cse result.res
$args = @("-batch", $CsePath, $ResultPath)
Write-Log ("Command: `"{0}`" {1}" -f $CfdPostExe, ($args -join " "))

$proc = Start-Process -FilePath $CfdPostExe -ArgumentList $args -WorkingDirectory $workingDir -NoNewWindow -Wait -PassThru
Write-Log "CFD-Post exit code: $($proc.ExitCode)"
exit $proc.ExitCode
