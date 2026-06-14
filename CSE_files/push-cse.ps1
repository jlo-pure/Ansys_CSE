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

.PARAMETER AllowNonDefaultFiles
  Permit -Files entries outside the default deploy set (e.g. a one-off file).
  Does NOT affect the remote-drift interlock.

.PARAMETER OverrideDrift
  Proceed even when a remote file drifted from the last-push manifest, or when
  no manifest exists and a target already exists remotely. A backup is still
  taken first. Does NOT permit non-default files.

.PARAMETER Force
  Back-compat alias that implies BOTH -AllowNonDefaultFiles and -OverrideDrift.
  Prefer the specific switch so one override does not silently disable the other
  interlock.

.EXAMPLE
  powershell -NoProfile -File .\push-cse.ps1 -DryRun
.EXAMPLE
  powershell -NoProfile -File .\push-cse.ps1
.EXAMPLE
  powershell -NoProfile -File .\push-cse.ps1 -Files CW_8.cse,TW_7.cse
.EXAMPLE
  powershell -NoProfile -File .\push-cse.ps1 -OverrideDrift   # accept a known CFD-PC-side change
#>
param(
  [string]$RemoteHost = "cfd",
  [string]$RemoteDir = "C:/ansys_projects/CSE/CSE_files",
  [string]$RemoteBackupRoot = "C:/ansys_projects/CSE/security_backups",
  [string[]]$Files = @(
    "CW_8.cse",
    "TW_7.cse",
    "automotive_helpers.cse",
    "README.md"
  ),
  [int]$KeepBackups = 25,
  [switch]$DryRun,
  [switch]$NoBackup,
  [switch]$SkipValidate,
  [switch]$NoRequirePerl,
  [switch]$AllowNonDefaultFiles,
  [switch]$OverrideDrift,
  [switch]$Force
)

$ErrorActionPreference = "Stop"

# T2: -Force is a documented back-compat alias that implies BOTH specific
# overrides, so the rest of the script reads the narrow intents and one switch
# no longer silently disables an unrelated interlock.
if ($Force) { $AllowNonDefaultFiles = $true; $OverrideDrift = $true }
$cseRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

function Write-Step { param([string]$Msg) Write-Host ""; Write-Host "== $Msg ==" }
function Write-Info { param([string]$Msg) Write-Host "   $Msg" }

# Run a command on the remote inside a clean PowerShell. Returns trimmed stdout.
# Throws on non-zero exit so callers can rely on $ErrorActionPreference = Stop.
function Invoke-Remote {
  param([Parameter(Mandatory = $true)][string]$Command)
  # Suppress the remoting progress stream so it does not pollute stdout/CLIXML.
  # D2: run the remote command under EAP=Stop so a non-terminating remote failure
  # (e.g. a backup Copy-Item that cannot write) exits non-zero and throws here,
  # rather than being swallowed and letting the push proceed to clobber the file.
  # Remote scripts that tolerate errors use explicit -ErrorAction SilentlyContinue.
  $Command = "`$ProgressPreference='SilentlyContinue';`n`$ErrorActionPreference='Stop';`n" + $Command
  $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($Command))
  $out = & ssh $RemoteHost "powershell -NoProfile -NonInteractive -EncodedCommand $encoded"
  if ($LASTEXITCODE -ne 0) {
    throw "Remote command failed (exit $LASTEXITCODE): $Command"
  }
  return ($out | Out-String).Trim()
}

# Default deploy set. -Files entries outside this set need -Force (O9); e.g. an
# archived save\ Vista TF file must never be deployed. NOTE: validate-cse-project.ps1
# is intentionally NOT pushed - it depends on tools\ and test_fixtures\ that do not
# exist on the CFD PC, so validation is dev-side only (O5).
$DefaultFileSet = @("CW_8.cse", "TW_7.cse", "automotive_helpers.cse", "README.md")
$PushLogDir = Join-Path $cseRoot "push_logs"
$ManifestPath = Join-Path $PushLogDir "latest.json"

# Fetch current remote SHA-256 for each named file (used for drift check + verify).
function Get-RemoteFileHashes {
  param([Parameter(Mandatory = $true)][string[]]$Names)
  $list = ($Names | ForEach-Object { "'" + $_ + "'" }) -join ","
  $script = @"
foreach (`$n in @($list)) {
  `$p = Join-Path '$RemoteDir' `$n
  if (Test-Path -LiteralPath `$p) {
    Write-Output ("{0}={1}" -f `$n, (Get-FileHash -LiteralPath `$p -Algorithm SHA256).Hash)
  } else {
    Write-Output ("{0}=MISSING" -f `$n)
  }
}
"@
  $out = Invoke-Remote -Command $script
  $map = @{}
  foreach ($line in ($out -split "`r?`n")) {
    if ($line -match '^(.+)=([0-9A-Fa-f]+|MISSING)$') { $map[$Matches[1]] = $Matches[2] }
  }
  return $map
}

# Prune remote backups beyond -KeepBackups (O3). -WhatIf only lists.
function Invoke-RemoteBackupPrune {
  param([switch]$WhatIf)
  if ($NoBackup -or $KeepBackups -le 0) { return }
  $listScript = @"
`$all = @(Get-ChildItem -LiteralPath '$RemoteBackupRoot' -Directory -Filter 'push_*' -ErrorAction SilentlyContinue | Sort-Object CreationTimeUtc)
if (`$all.Count -gt $KeepBackups) { `$all[0..(`$all.Count - $KeepBackups - 1)] | ForEach-Object { Write-Output `$_.Name } }
"@
  $old = @((Invoke-Remote -Command $listScript) -split "`r?`n" | Where-Object { $_ })
  if ($old.Count -eq 0) { Write-Info "No old backups to prune (keep newest $KeepBackups)."; return }
  if ($WhatIf) {
    Write-Info "[dry-run] would prune $($old.Count) backup folder(s): $($old -join ', ')."
    return
  }
  $del = ($old | ForEach-Object { "'" + $_ + "'" }) -join ","
  $delScript = @"
foreach (`$n in @($del)) { Remove-Item -LiteralPath (Join-Path '$RemoteBackupRoot' `$n) -Recurse -Force -ErrorAction SilentlyContinue }
"@
  Invoke-Remote -Command $delScript | Out-Null
  Write-Info "Pruned $($old.Count) old backup folder(s) beyond the newest $KeepBackups."
}

# ---------------------------------------------------------------------------
# Resolve and sanity-check the local files first.
# ---------------------------------------------------------------------------
Write-Step "Local files"
# O9: reject path-qualified names (a 'save\X' would embed a backslash in the scp
# target) and warn+require -Force for any file outside the default deploy set.
$badNames = @($Files | Where-Object { $_ -match '[\\/]' })
if ($badNames.Count -gt 0) {
  throw "Refusing path-qualified -Files name(s) (no '\' or '/' allowed): $($badNames -join ', ')."
}
$outsideDefault = @($Files | Where-Object { $DefaultFileSet -notcontains $_ })
if ($outsideDefault.Count -gt 0) {
  if (-not $AllowNonDefaultFiles) {
    throw "These -Files entries are outside the default deploy set: $($outsideDefault -join ', '). Re-run with -AllowNonDefaultFiles (or -Force) only if you really mean to deploy them (never push archived save\ Vista TF files)."
  }
  Write-Warning "Pushing file(s) outside the default deploy set (-AllowNonDefaultFiles): $($outsideDefault -join ', ')."
}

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
    # O4: enforce the embedded-Perl syntax check before a production push by
    # default (this box has Git-for-Windows perl). -NoRequirePerl opts out.
    $requirePerl = -not $NoRequirePerl
    try {
      & $validator -SkipVistaTf -RequirePerl:$requirePerl *> $validateLog.FullName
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
# O7: do not redirect native stderr into the success variable under EAP=Stop -
# a benign stderr line would wrap as a NativeCommandError. Test $LASTEXITCODE only.
$remoteHostName = & ssh -o BatchMode=yes -o ConnectTimeout=8 $RemoteHost "hostname"
if ($LASTEXITCODE -ne 0) {
  throw "Cannot reach '$RemoteHost' over SSH with key auth. Check ~/.ssh/config, the key, and that the CFD PC is on the LAN."
}
Write-Info "Connected to $($remoteHostName.Trim())."

# ---------------------------------------------------------------------------
# Remote-drift detection (O2): compare current remote hashes against the
# manifest from our last push. A CFD-PC-side hotfix would otherwise be silently
# clobbered. Degrades gracefully when no manifest exists yet.
# ---------------------------------------------------------------------------
Write-Step "Remote-drift check"
if (Test-Path -LiteralPath $ManifestPath) {
  $manifest = Get-Content -Raw -LiteralPath $ManifestPath | ConvertFrom-Json
  $recorded = @{}
  foreach ($e in @($manifest.files)) { $recorded[[string]$e.name] = [string]$e.sha256 }
  $currentRemote = Get-RemoteFileHashes -Names @($localFiles | ForEach-Object { $_.Name })
  $drifted = @()
  $unbaselined = @()
  foreach ($f in $localFiles) {
    $rh = $currentRemote[$f.Name]
    $known = $recorded[$f.Name]
    if ($known -and $rh -and $rh -ne "MISSING" -and $rh -ne $known) {
      $drifted += $f.Name
      Write-Warning ("Remote drift: {0} on {1} differs from last-pushed hash (remote {2} != manifest {3})." -f $f.Name, $RemoteHost, $rh.Substring(0, 12), $known.Substring(0, 12))
    }
    # D3: a file present remotely but absent from the manifest baseline has no
    # known hash to compare, so the drift `if` above never fires for it - it would
    # otherwise be overwritten with zero drift protection. Bucket it separately.
    elseif (-not $known -and $rh -and $rh -ne "MISSING") {
      $unbaselined += $f.Name
      Write-Warning ("Remote file {0} on {1} exists but is absent from the push manifest baseline (no known hash to compare)." -f $f.Name, $RemoteHost)
    }
  }
  if ($drifted.Count -gt 0 -and -not $OverrideDrift) {
    throw "Remote file(s) changed since the last push: $($drifted -join ', '). A CFD-PC-side edit would be overwritten. Re-run with -OverrideDrift (or -Force) to proceed (a backup is still taken first)."
  }
  if ($unbaselined.Count -gt 0 -and -not $OverrideDrift) {
    throw "Present on $RemoteHost but absent from the push manifest baseline (would be overwritten without a known baseline): $($unbaselined -join ', '). Re-run with -OverrideDrift (or -Force) to proceed (a backup is still taken first)."
  }
  # D4: overriding drift/unbaselined while -NoBackup voids the "a backup is still
  # taken first" guarantee - refuse rather than overwrite a changed remote file
  # with no recoverable copy.
  if ($drifted.Count -gt 0) {
    if ($NoBackup) { throw "Refusing -NoBackup while overriding remote drift ($($drifted -join ', ')): a recoverable backup is required to overwrite a changed remote file. Drop -NoBackup for this push." }
    Write-Info "Proceeding despite drift (-OverrideDrift)."
  }
  elseif ($unbaselined.Count -gt 0) {
    if ($NoBackup) { throw "Refusing -NoBackup while overwriting unbaselined remote file(s) ($($unbaselined -join ', ')): a recoverable backup is required. Drop -NoBackup for this push." }
    Write-Info "Proceeding despite unbaselined remote file(s) (-OverrideDrift)."
  }
  else { Write-Info "No remote drift vs last push manifest." }
} else {
  # T2: fail-loud instead of skip-silent. With no manifest baseline we cannot
  # prove a remote file is safe to overwrite, so refuse if any target already
  # exists remotely (a true first deploy - all MISSING - still proceeds).
  Write-Info "No push manifest yet ($ManifestPath); checking remote for existing target files."
  $currentRemote = Get-RemoteFileHashes -Names @($localFiles | ForEach-Object { $_.Name })
  $existing = @($localFiles | Where-Object { $currentRemote[$_.Name] -and $currentRemote[$_.Name] -ne "MISSING" } | ForEach-Object { $_.Name })
  if ($existing.Count -gt 0 -and -not $OverrideDrift) {
    throw "No drift manifest, but these target file(s) already exist on $RemoteHost and would be overwritten without a known baseline: $($existing -join ', '). Re-run with -OverrideDrift (or -Force) to proceed (a backup is still taken first)."
  }
  if ($existing.Count -gt 0) {
    # D4: same recoverable-backup requirement as the drift branch above.
    if ($NoBackup) { throw "Refusing -NoBackup while overwriting pre-existing remote file(s) with no baseline ($($existing -join ', ')): a recoverable backup is required. Drop -NoBackup for this push." }
    Write-Info "Overwriting $($existing.Count) pre-existing remote file(s) with no baseline (-OverrideDrift)."
  }
  else { Write-Info "No pre-existing remote target files; safe first deploy." }
}

# ---------------------------------------------------------------------------
# Back up current remote copies into a timestamped folder, then push.
# The timestamp is generated locally and passed in (remote clock may differ).
# ---------------------------------------------------------------------------
$stamp = Get-Date -Format "yyyyMMdd_HHmmss_fff"
$backupDir = "$RemoteBackupRoot/push_$stamp"

if (-not $NoBackup) {
  Write-Step "Remote backup -> $backupDir"
  if ($DryRun) {
    Write-Info "[dry-run] would create $backupDir and copy existing remote files into it."
  } else {
    $names = ($localFiles | ForEach-Object { "'" + $_.Name + "'" }) -join ","
    # D2: count the targets that exist remotely (expected) and the copies that
    # actually landed in the backup dir (copied), and fail loud below if they
    # disagree - so a partial/failed backup can never precede an overwrite.
    $backupScript = @"
New-Item -ItemType Directory -Force -Path '$backupDir' | Out-Null
`$expected = 0; `$copied = 0
foreach (`$n in @($names)) {
  `$src = Join-Path '$RemoteDir' `$n
  if (Test-Path -LiteralPath `$src) {
    `$expected++
    Copy-Item -LiteralPath `$src -Destination '$backupDir' -Force
    if (Test-Path -LiteralPath (Join-Path '$backupDir' `$n)) { `$copied++ }
  }
}
Write-Output ("expected={0} copied={1}" -f `$expected, `$copied)
"@
    $backupResult = Invoke-Remote -Command $backupScript
    if ($backupResult -match 'expected=(\d+)\s+copied=(\d+)') {
      $bExpected = [int]$Matches[1]
      $bCopied = [int]$Matches[2]
      if ($bCopied -lt $bExpected) {
        throw "Remote backup incomplete: backed up $bCopied of $bExpected existing remote file(s) into $backupDir. Aborting before any overwrite."
      }
      Write-Info "Backed up $bCopied of $bExpected existing remote file(s)."
    } else {
      throw "Remote backup step returned unexpected output (cannot confirm a recoverable backup): $backupResult"
    }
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
  Write-Step "Prune preview"
  Invoke-RemoteBackupPrune -WhatIf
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

# ---------------------------------------------------------------------------
# Write the push manifest (O2): the drift baseline for the next run. Committed
# to the repo so the baseline survives a dev-box reimage.
# ---------------------------------------------------------------------------
New-Item -ItemType Directory -Force -Path $PushLogDir | Out-Null
$manifestObj = [ordered]@{
  stamp     = $stamp
  host      = $remoteHostName.Trim()
  dir       = $RemoteDir
  backupDir = if (-not $NoBackup) { $backupDir } else { $null }
  files     = @($localFiles | ForEach-Object { [ordered]@{ name = $_.Name; bytes = $_.Length; sha256 = $_.Hash } })
}
$manifestJson = $manifestObj | ConvertTo-Json -Depth 5
$stampManifest = Join-Path $PushLogDir ("push_{0}.json" -f $stamp)
$manifestJson | Set-Content -LiteralPath $stampManifest -Encoding ASCII
$manifestJson | Set-Content -LiteralPath $ManifestPath -Encoding ASCII
Write-Info "Wrote push manifest: $(Split-Path -Leaf $stampManifest) + latest.json (commit latest.json to keep the drift baseline)."

# Prune old remote backups beyond -KeepBackups, gated on verify success (O3).
Write-Step "Prune remote backups (keep newest $KeepBackups)"
Invoke-RemoteBackupPrune

Write-Host "Push complete: $($localFiles.Count) file(s) verified on $($remoteHostName.Trim())."
if (-not $NoBackup) { Write-Host "Remote backup: $backupDir" }
Write-Host "Target: $($RemoteHost):$RemoteDir"
