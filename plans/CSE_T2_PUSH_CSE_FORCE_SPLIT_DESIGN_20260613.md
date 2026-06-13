# T2 Design Proposal — split `push-cse.ps1 -Force`, fail-loud on missing drift manifest (2026-06-13)

> **Status:** IMPLEMENTED 2026-06-13 (same session, after owner approval). The
> design below is what was built in `push-cse.ps1`; all 5 acceptance scenarios
> were verified via `-DryRun` (see the parent work order's T2 Results row).
> Parent work order: `CSE_KE_DEFAULT_YPLUS_PARITY_HANDOFF_20260613.md` (T2 row).

## Problem (verified against current `push-cse.ps1`)

`push-cse.ps1` is the **only** one-way deploy path to the air-gapped CFD PC. It
has three independent safety interlocks, but a single `-Force` switch and one
graceful-degradation branch undercut two of them:

1. **`-Force` is overloaded** — one switch defeats *two* unrelated protections:
   - **`push-cse.ps1:151-157`** — files outside `$DefaultFileSet` are refused
     unless `-Force` (stops an archived `save\` Vista TF file from deploying).
   - **`push-cse.ps1:253-256`** — a remote file that drifted from the last-push
     manifest (a CFD-PC-side hotfix) is refused unless `-Force`.

   So "I also want to push fileX" (`-Force` for reason 1) **silently also
   disables the CFD-PC hotfix drift guard** (reason 2) for the whole run. A
   backup is still taken, but the *refuse-on-drift* interlock — the one that
   prevents clobbering a remote hotfix — is bypassed as a side effect.

2. **Drift check is skipped silently when no manifest exists** —
   **`push-cse.ps1:258-260`**: if `push_logs\latest.json` is absent
   (`Test-Path` false), the drift check is skipped with **no `-Force` and no
   prompt**. This is exactly the fresh-clone / reimaged-dev-box / uncommitted-
   manifest scenario the interlock exists for. The remote files may already
   exist and differ; we'd back them up then overwrite without ever checking.
   For a one-way air-gapped deploy, **fail-loud beats skip-silent.**

## Proposed design

Split the overloaded switch and harden the no-manifest path. Keep `-Force` as a
documented back-compat alias that implies both new switches.

### New parameters (replace the single `[switch]$Force` at :66)

```powershell
  [switch]$AllowNonDefaultFiles,   # gates the outside-default-set push (was -Force at :153)
  [switch]$OverrideDrift,          # gates the remote-drift refusal (was -Force at :253)
  [switch]$Force                   # documented alias: implies BOTH of the above
```

Right after `param(...)` (near :69), normalize the alias so the rest of the
script reads the specific intents:

```powershell
if ($Force) { $AllowNonDefaultFiles = $true; $OverrideDrift = $true }
```

### Edit 1 — outside-default-set gate (:153)

```powershell
  if (-not $AllowNonDefaultFiles) {
    throw "These -Files entries are outside the default deploy set: $($outsideDefault -join ', '). Re-run with -AllowNonDefaultFiles (or -Force) only if you really mean to deploy them (never push archived save\ Vista TF files)."
  }
```
(The `Write-Warning` on the next line is unchanged.)

### Edit 2 — remote-drift refusal (:253-256)

```powershell
  if ($drifted.Count -gt 0 -and -not $OverrideDrift) {
    throw "Remote file(s) changed since the last push: $($drifted -join ', '). A CFD-PC-side edit would be overwritten. Re-run with -OverrideDrift (or -Force) to proceed (a backup is still taken first)."
  }
  if ($drifted.Count -gt 0) { Write-Info "Proceeding despite drift (-OverrideDrift)." }
```

### Edit 3 — fail-loud no-manifest branch (:258-260)

Replace the silent skip with an active remote check. When no manifest exists,
fetch current remote hashes; if **any target file already exists remotely**
(hash != `MISSING`), refuse unless `-OverrideDrift`/`-Force`. A genuine first
deploy (all targets `MISSING`) proceeds normally — nothing to clobber.

```powershell
} else {
  Write-Info "No push manifest yet ($ManifestPath); checking remote for existing target files."
  $currentRemote = Get-RemoteFileHashes -Names @($localFiles | ForEach-Object { $_.Name })
  $existing = @($localFiles | Where-Object { $currentRemote[$_.Name] -and $currentRemote[$_.Name] -ne "MISSING" } | ForEach-Object { $_.Name })
  if ($existing.Count -gt 0 -and -not $OverrideDrift) {
    throw "No drift manifest, but these target file(s) already exist on $RemoteHost and would be overwritten without a known baseline: $($existing -join ', '). Re-run with -OverrideDrift (or -Force) to proceed (a backup is still taken first)."
  }
  if ($existing.Count -gt 0) { Write-Info "Overwriting $($existing.Count) pre-existing remote file(s) with no baseline (-OverrideDrift)." }
  else { Write-Info "No pre-existing remote target files; safe first deploy." }
}
```

> Note: `Get-RemoteFileHashes` (:98) is already defined and already used in the
> manifest branch, so the no-manifest branch can reuse it with no new remote
> round-trip logic. One extra SSH call on the (rare) no-manifest path.

### Docs

- Update the `.PARAMETER` block (:38-42 region) to document
  `-AllowNonDefaultFiles`, `-OverrideDrift`, and `-Force` (alias = both).
- Add an `.EXAMPLE` showing a drift override:
  `powershell -NoProfile -File .\push-cse.ps1 -OverrideDrift`.

## Acceptance criteria

1. `-DryRun` (happy path: manifest present, default set, no drift) — **unchanged**
   output and behavior.
2. Outside-default-set file **without** `-AllowNonDefaultFiles`/`-Force` → throws
   (Edit 1). With `-AllowNonDefaultFiles` → warns + proceeds; drift guard for
   in-set files **still active** (the key fix — no longer disabled as a side
   effect).
3. Simulated drift (manifest hash != remote) **without** `-OverrideDrift`/`-Force`
   → throws; **with** → proceeds after backup (Edit 2).
4. No manifest + a target already present remotely, **without**
   `-OverrideDrift`/`-Force` → throws (Edit 3, the fail-loud fix); all targets
   `MISSING` → proceeds (first deploy).
5. `-Force` alone still satisfies both gates (back-compat).

## Test plan (no real push needed)

- All scenarios above are observable under **`-DryRun`** except where the throw
  happens *before* the transfer step — those throw under `-DryRun` too, since
  the file-set gate (:151), drift check (:238), and no-manifest branch all run
  ahead of the transfer.
- To exercise the no-manifest branch safely: temporarily rename
  `push_logs\latest.json`, run `-DryRun`, confirm the new throw/Info, then
  restore. (Do **not** delete the committed manifest.)
- PS parse-check: `[System.Management.Automation.Language.Parser]::ParseFile(...)`.
- No `validate-cse-project.ps1` schema impact — T2 touches only the deploy CLI.

## Ground-rule reminders for the implementer

- PowerShell 5.1 only (no `&&`/`||`/ternary; beware native-stderr under EAP=Stop).
- After the edit, **always `-DryRun` first**; real push only when the owner asks.
- Do not use `-ExecutionPolicy Bypass`; invoke via `powershell -NoProfile -File`.
- This is a CLI/UX change only — no CSE physics, no schema, no Axx/Bxx aliases.
