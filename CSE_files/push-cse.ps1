#requires -Version 5.1
<#
.SYNOPSIS
  Push the active automotive CSE files from this working folder to the
  No-Internet CFD PC over SSH, with a remote backup and hash verification.

.DESCRIPTION
  One-way, on-demand sync: local CSE_files  -->  <RemoteHost>:<RemoteDir>.

  Workflow per run:
    1. (Optional) validate the local project with validate-cse-project.ps1.
    2. Confirm SSH reachability of the remote host (key auth, BatchMode).
    3. Back up the current remote copies into a timestamped folder on the
       remote (under security_backups) so a bad push is always recoverable.
    4. scp each file into place.
    5. Verify every transferred file by comparing local vs remote SHA-256.

  Nothing is deleted on the remote. Files not in -Files are left untouched.

.PARAMETER RemoteHost
  SSH host alias or user@host. Defaults to "cfd" (see ~/.ssh/config ->
  10.55.0.2). Must accept key-based, non-interactive auth.

.PARAMETER RemoteDir
  Destination folder on the CFD PC. Use forward slashes.
  Default: C:/ansys_projects/CSE/CSE_files

.PARAMETER RemoteBackupRoot
  Folder on the CFD PC under which timestamped backups are written.
  Default: C:/ansys_projects/CSE/security_backups

.PARAMETER Files
  File names (relative to this folder) to push. Defaults to the active set.

.PARAMETER DryRun
  Show every action without changing anything on the remote.

.PARAMETER NoBackup
  Skip the remote backup step (not recommended).

.PARAMETER SkipValidate
  Skip the local validate-cse-project.ps1 pre-flight check.

.EXAMPLE
  powershell -NoProfile -File .\push-cse.ps1 -DryRun
.EXAMPLE
  powershell -NoProfile -File .\push-cse.ps1
.EXAMPLE
  powershell -NoProfile -File .\push-cse.ps1 -Files CW_8.cse,TW_7.cse
#>
param(
  [string]$RemoteHost = "cfd",
  [string]$RemoteDir = "C:/ansys_projects/CSE/CSE_files",
  [string]$RemoteBackupRoot = "C:/ansys_projects/CSE/security_backups",
  [string[]]$Files = @(
    "CW_8.cse",
    "TW_7.cse",
    "automotive_helpers.cse",
    "README.md",
    "validate-cse-project.ps1"
  ),
  [switch]$DryRun,
  [switch]$NoBackup,
  [switch]$SkipValidate
)

$ErrorActionPreference = "Stop"
$cseRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

function Write-Step { param([string]$Msg) Write-Host ""; Write-Host "== $Msg ==" }
function Write-Info { param([string]$Msg) Write-Host "   $Msg" }

# Run a command on the remote inside a clean PowerShell. Returns trimmed stdout.
# Throws on non-zero exit so callers can rely on $ErrorActionPreference = Stop.
function Invoke-Remote {
  param([Parameter(Mandatory = $true)][string]$Command)
  # Suppress the remoting progress stream so it does not pollute stdout/CLIXML.
  $Command = "`$ProgressPreference='SilentlyContinue';`n" + $Command
  $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($Command))
  $out = & ssh $RemoteHost "powershell -NoProfile -NonInteractive -EncodedCommand $encoded"
  if ($LASTEXITCODE -ne 0) {
    throw "Remote command failed (exit $LASTEXITCODE): $Command"
  }
  return ($out | Out-String).Trim()
}

# ---------------------------------------------------------------------------
# Resolve and sanity-check the local files first.
# ---------------------------------------------------------------------------
Write-Step "Local files"
$localFiles = @()
foreach ($name in $Files) {
  $path = Join-Path $cseRoot $name
  if (-not (Test-Path -LiteralPath $path)) {
    throw "Local file not found: $path"
  }
  $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
  $localFiles += [pscustomobject]@{
    Name      = $name
    LocalPath = $path
    Hash      = $hash
    Length    = (Get-Item -LiteralPath $path).Length
  }
  Write-Info ("{0,-28} {1,9:N0} bytes  {2}" -f $name, (Get-Item -LiteralPath $path).Length, $hash.Substring(0, 12))
}

# ---------------------------------------------------------------------------
# Local validation pre-flight (catches broken CSE before it reaches the CFD PC).
# ---------------------------------------------------------------------------
if (-not $SkipValidate) {
  $validator = Join-Path $cseRoot "validate-cse-project.ps1"
  if (Test-Path -LiteralPath $validator) {
    Write-Step "Local validation pre-flight"
    # The validator fails by 'throw' (its own $ErrorActionPreference='Stop'),
    # which would otherwise terminate this script before the curated output
    # block runs. Capture ALL streams (*>) to a temp file so the FAIL lines and
    # the "PERL SYNTAX NOT CHECKED" notice (both Write-Host / Information stream,
    # which 2>&1 cannot see) survive even when the validator throws.
    $validateLog = New-TemporaryFile
    $validateOut = @()
    try {
      & $validator -SkipVistaTf *> $validateLog.FullName
      $validateCode = $LASTEXITCODE
      $validateOut = @(Get-Content -LiteralPath $validateLog.FullName -ErrorAction SilentlyContinue)
      if ($validateCode -ne 0) {
        throw "validate-cse-project.ps1 exited $validateCode"
      }
    }
    catch {
      $validateOut = @(Get-Content -LiteralPath $validateLog.FullName -ErrorAction SilentlyContinue)
      Write-Host ""
      Write-Host "--- validate-cse-project.ps1 output ---"
      $validateOut | ForEach-Object { Write-Host $_ }
      Write-Host "---------------------------------------"
      throw "Local validation failed; aborting push. Re-run with -SkipValidate to override. ($($_.Exception.Message))"
    }
    finally {
      Remove-Item -LiteralPath $validateLog.FullName -Force -ErrorAction SilentlyContinue
    }
    Write-Info "validate-cse-project.ps1 passed."
    $perlNotice = $validateOut | Where-Object { $_ -match "PERL SYNTAX NOT CHECKED" }
    if ($perlNotice) { Write-Info ($perlNotice | Select-Object -First 1) }
  } else {
    Write-Info "validate-cse-project.ps1 not found; skipping pre-flight."
  }
} else {
  Write-Info "Local validation skipped (-SkipValidate)."
}

# ---------------------------------------------------------------------------
# Confirm the remote is reachable over SSH with non-interactive key auth.
# ---------------------------------------------------------------------------
Write-Step "Remote connectivity ($RemoteHost)"
$remoteHostName = & ssh -o BatchMode=yes -o ConnectTimeout=8 $RemoteHost "hostname" 2>&1
if ($LASTEXITCODE -ne 0) {
  throw "Cannot reach '$RemoteHost' over SSH with key auth. Check ~/.ssh/config, the key, and that the CFD PC is on the LAN. ssh said: $($remoteHostName | Out-String)"
}
Write-Info "Connected to $($remoteHostName.Trim())."

# ---------------------------------------------------------------------------
# Back up current remote copies into a timestamped folder, then push.
# The timestamp is generated locally and passed in (remote clock may differ).
# ---------------------------------------------------------------------------
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backupDir = "$RemoteBackupRoot/push_$stamp"

if (-not $NoBackup) {
  Write-Step "Remote backup -> $backupDir"
  if ($DryRun) {
    Write-Info "[dry-run] would create $backupDir and copy existing remote files into it."
  } else {
    $names = ($localFiles | ForEach-Object { "'" + $_.Name + "'" }) -join ","
    $backupScript = @"
New-Item -ItemType Directory -Force -Path '$backupDir' | Out-Null
foreach (`$n in @($names)) {
  `$src = Join-Path '$RemoteDir' `$n
  if (Test-Path -LiteralPath `$src) { Copy-Item -LiteralPath `$src -Destination '$backupDir' -Force }
}
(Get-ChildItem -LiteralPath '$backupDir' -File | Measure-Object).Count
"@
    $copied = Invoke-Remote -Command $backupScript
    Write-Info "Backed up $copied existing remote file(s)."
  }
} else {
  Write-Info "Remote backup skipped (-NoBackup)."
}

# Ensure the destination directory exists.
if (-not $DryRun) {
  Invoke-Remote -Command "New-Item -ItemType Directory -Force -Path '$RemoteDir' | Out-Null; 'ok'" | Out-Null
}

# ---------------------------------------------------------------------------
# Transfer.
# ---------------------------------------------------------------------------
Write-Step "Transfer"
foreach ($f in $localFiles) {
  $dest = "$($RemoteHost):$RemoteDir/$($f.Name)"
  if ($DryRun) {
    Write-Info "[dry-run] scp $($f.Name) -> $dest"
    continue
  }
  & scp -q -- $f.LocalPath $dest
  if ($LASTEXITCODE -ne 0) {
    $restoreNote = if (-not $NoBackup) { " Remote backup is at $backupDir." } else { "" }
    throw "scp failed for $($f.Name).$restoreNote"
  }
  Write-Info "sent $($f.Name)"
}

if ($DryRun) {
  Write-Step "Dry run complete"
  Write-Info "No remote changes were made."
  return
}

# ---------------------------------------------------------------------------
# Verify: local SHA-256 must equal remote SHA-256 for every file.
# ---------------------------------------------------------------------------
Write-Step "Verification (SHA-256)"
$names = ($localFiles | ForEach-Object { "'" + $_.Name + "'" }) -join ","
$verifyScript = @"
foreach (`$n in @($names)) {
  `$p = Join-Path '$RemoteDir' `$n
  if (Test-Path -LiteralPath `$p) {
    `$h = (Get-FileHash -LiteralPath `$p -Algorithm SHA256).Hash
    Write-Output "`$n=`$h"
  } else {
    Write-Output "`$n=MISSING"
  }
}
"@
$remoteOut = Invoke-Remote -Command $verifyScript
$remoteHashes = @{}
foreach ($line in ($remoteOut -split "`r?`n")) {
  if ($line -match '^(.+)=([0-9A-Fa-f]+|MISSING)$') {
    $remoteHashes[$Matches[1]] = $Matches[2]
  }
}

$failures = @()
foreach ($f in $localFiles) {
  $remoteHash = $remoteHashes[$f.Name]
  if ($remoteHash -eq $f.Hash) {
    Write-Info ("OK    {0}" -f $f.Name)
  } else {
    Write-Info ("FAIL  {0}  (local {1} != remote {2})" -f $f.Name, $f.Hash.Substring(0, 12), ($(if ($remoteHash) { $remoteHash.Substring(0, [Math]::Min(12, $remoteHash.Length)) } else { "none" })))
    $failures += $f.Name
  }
}

Write-Host ""
if ($failures.Count -gt 0) {
  $restoreNote = if (-not $NoBackup) { " Restore from $backupDir if needed." } else { "" }
  throw "Verification failed for: $($failures -join ', ').$restoreNote"
}

Write-Host "Push complete: $($localFiles.Count) file(s) verified on $($remoteHostName.Trim())."
if (-not $NoBackup) { Write-Host "Remote backup: $backupDir" }
Write-Host "Target: $($RemoteHost):$RemoteDir"
