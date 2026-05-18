param(
  [string]$OutputPath = ""
)

$ErrorActionPreference = "Continue"

if (-not $OutputPath) {
  $OutputPath = Join-Path $PSScriptRoot "cfdpost_discovery.txt"
}

$hits = New-Object System.Collections.Generic.List[string]
$notes = New-Object System.Collections.Generic.List[string]

function Add-Hit {
  param([string]$Path)
  if ($Path -and (Test-Path -LiteralPath $Path) -and -not $hits.Contains($Path)) {
    [void]$hits.Add($Path)
  }
}

foreach ($cmdName in @("cfx5post.exe", "cfdpost.exe", "cfx5post", "cfdpost")) {
  $cmd = Get-Command $cmdName -ErrorAction SilentlyContinue
  if ($cmd) {
    Add-Hit $cmd.Source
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
  [void]$notes.Add("Searching $root")
  Get-ChildItem -LiteralPath $root -Recurse -File -Include cfx5post.exe,cfdpost.exe -ErrorAction SilentlyContinue |
    ForEach-Object { Add-Hit $_.FullName }
}

$uninstallRoots = @(
  "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
  "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
)
foreach ($regRoot in $uninstallRoots) {
  Get-ItemProperty $regRoot -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -match "ANSYS|CFX|CFD" } |
    ForEach-Object {
      [void]$notes.Add(("Registry: {0} | {1} | {2}" -f $_.DisplayName, $_.DisplayVersion, $_.InstallLocation))
      if ($_.InstallLocation) {
        $candidateRoot = $_.InstallLocation
        if (Test-Path -LiteralPath $candidateRoot) {
          Get-ChildItem -LiteralPath $candidateRoot -Recurse -File -Include cfx5post.exe,cfdpost.exe -ErrorAction SilentlyContinue |
            ForEach-Object { Add-Hit $_.FullName }
        }
      }
    }
}

$lines = New-Object System.Collections.Generic.List[string]
[void]$lines.Add("CFD-Post discovery")
[void]$lines.Add(("Computer: {0}" -f $env:COMPUTERNAME))
[void]$lines.Add(("User: {0}\{1}" -f $env:USERDOMAIN, $env:USERNAME))
[void]$lines.Add(("Timestamp: {0:yyyy-MM-dd HH:mm:ss}" -f (Get-Date)))
[void]$lines.Add("")
[void]$lines.Add("Executable hits:")
if ($hits.Count -eq 0) {
  [void]$lines.Add("  NONE FOUND")
}
else {
  foreach ($hit in $hits) {
    [void]$lines.Add(("  {0}" -f $hit))
  }
}
[void]$lines.Add("")
[void]$lines.Add("Notes:")
foreach ($note in $notes) {
  [void]$lines.Add(("  {0}" -f $note))
}

$lines | Set-Content -LiteralPath $OutputPath -Encoding ASCII
Write-Host "Wrote $OutputPath"
if ($hits.Count -gt 0) {
  Write-Host "Best candidate: $($hits[0])"
}
else {
  Write-Host "No CFD-Post executable found in common locations."
}
