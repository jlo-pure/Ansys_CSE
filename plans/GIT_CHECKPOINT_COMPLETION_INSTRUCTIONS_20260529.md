# Instructions: Finish the Git Checkpoint — for the next agent

**Date:** 2026-05-29
**Context:** Hygiene commit `b365ad5` landed. The `.gitignore` is correct (42 lines, no malformed entries). Compressor `CW_8.cse`/`TW_7.cse` were moved out of repo root into `CSE_files/`. Remaining: a stale lock to clear, then the propeller and compressor checkpoint commits.

**Environment note:** You must run git on the **Windows host** (PowerShell). A Linux sandbox mount of this repo serves stale file copies and cannot remove git locks — do not trust a sandbox view of `.gitignore` or attempt git writes from it.

---

## Step 0 — Clear the stale lock (blocks all git writes)

A leftover `.git/index.lock` (0 bytes, from the prior commit process) is causing `git add` to fail with *"Unable to create '.git/index.lock': File exists."* Confirm no git GUI/editor is actually running, then:

```powershell
Remove-Item "C:\AI_projects\Ansys_CSE\.git\index.lock" -ErrorAction SilentlyContinue
git -C C:\AI_projects\Ansys_CSE status -s | Measure-Object   # sanity: ~807 entries, no lock warning
```

## Step 1 — Verify .gitignore (no change expected)

```powershell
Get-Content C:\AI_projects\Ansys_CSE\.gitignore   # line 20 = .codex_deps/ ; ends after ~$* with trailing newline
```
If — and only if — a true malformed bare `.` line exists, remove it and re-commit as a hygiene follow-up. Otherwise leave it.

## Step 2 — Commit 2: propeller workflow source + evidence

Follow `plans/GIT_PROPELLER_CHECKPOINT_STAGING_LIST_20260529.md` exactly. Stage Group A, then Group B (either two commits or one larger propeller commit).

Pre-commit verification (must return **no rows**):
```powershell
git -C C:\AI_projects\Ansys_CSE diff --cached --name-only |
  Select-String -Pattern '(^|/)(pyfluent|caeses_runs|workbench_runs|cfx|resources|visuals|CSE_files|CODEX_TT|VISTA|CW_|TW_|codex_tt)'
git -C C:\AI_projects\Ansys_CSE diff --cached --check
```
Then commit:
```powershell
git -C C:\AI_projects\Ansys_CSE commit -m "Add propeller workflow automation checkpoint"     # Group A
git -C C:\AI_projects\Ansys_CSE commit -m "Add propeller CFD gate evidence checkpoint"        # Group B
```

## Step 3 — Commit 3: compressor / Vista TF (separate)

Keep this fully separate from the propeller checkpoint. Stage the compressor scope: the root `CW_8.cse`/`TW_7.cse` **deletions** plus the new `CSE_files/` (`CW_8.cse`, `TW_7.cse`, `README.md`), the Vista TF CSE files, `config/cfd-pipeline.json`, `README.md`, and the `codex_tt_*` / `VISTA_*` / `CW_*` journals, plans, and tools listed under "Explicitly Excluded" in the staging list. Verify the cached set contains **no** propeller/CAESES/OpenProp paths, then:
```powershell
git -C C:\AI_projects\Ansys_CSE commit -m "Move compressor CSE files and checkpoint Vista TF work"
```

## Step 4 — Do NOT commit

- `resources/` (2.4 GB local Ansys/CAESES reference library — not source control content unless explicitly accepted)
- `visuals/` (image artifacts) and any ignored run roots (`pyfluent_*_runs/`, `caeses_runs/`, `workbench_runs/`, `cfx_*`, `scratch/`, `review_projects/`)

## Step 5 — Tag and confirm

```powershell
git -C C:\AI_projects\Ansys_CSE tag propeller-baseline-audit-20260529
git -C C:\AI_projects\Ansys_CSE log --oneline -6
git -C C:\AI_projects\Ansys_CSE status -s | Measure-Object
```

---

## Unchanged technical gate (do not skip)

This is repository hygiene only. The physics blocker stands: **do not start DOE/RSO** until the propeller baseline reproduces the accepted real-op coefficient band with valid geometry. Per `CAESES44_15X23P_GEOMETRY_KINEMATICS_AUDIT_20260529.md`, operating point / RPM / omega / speed / diameter / 23P-anchor are cleared, but the blade is not constant 23P and sign sweeps don't recover plausible KT. **Next physics step = a source-section audit**: extract actual CAESES pitch, chord, skew, rake, camber, and thickness at standard radial stations and compare to the intended outboard-prop geometry before any further MRF branch.
