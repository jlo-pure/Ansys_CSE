# CSE Carryover / Follow-up Handoff — 2026-06-13 (b)

> **Provenance.** Successor to `CSE_KE_DEFAULT_YPLUS_PARITY_HANDOFF_20260613.md`,
> which is now **COMPLETE** (Y1–Y6, T1–T3 all done; schema bumped 1.4→1.5;
> deployed to the CFD PC). This work order carries forward the three items that
> were *not* closable autonomously because each needs something only the owner /
> an interactive session / an external system can provide. Nothing here is
> blocked on analysis — each task below has a concrete path and is blocked on a
> single external dependency, called out explicitly.

## Production / baseline state (2026-06-13, verified green)

- **`main` tip = `58f863d`** (production). The CFD PC holds the **schema-1.5**
  CSE files (pushed at `e5aad77`, SHA-verified); no CSE content changed after
  that push (the only later commit, T2 `58f863d`, touched dev-side
  `push-cse.ps1`, which is not in its own deploy set). **Production is in sync.**
- `validate-cse-project.ps1 -RequirePerl` and `-BaselineRun` both **exit 0**.
  CW_8 **37 aliases / 76 aiMetric** (gaps 22-29,43-89); TW_7 **52 aliases /
  70 aiMetric** (gaps 50-89); cross-file contract audit OK (**schema 1.5**, 12
  shared-core metrics, export-guard identical); 5 alias fixtures fail as
  expected; Vista TF regression issueCount 0.
- Both baselines are KE (default). CW_BASELINE mesh is over-refined for KE
  (y+ avg ≈ 3.1 < 30) — a **real finding**, not a tooling bug; CW correctly
  BLOCKS_DOE on it. TW_BASELINE y+ avg ≈ 50 (healthy KE band).

## Ground rules (carried forward — non-negotiable)

1. **Never change documented physics thresholds** (y+ KE avg 30–150 / max 300,
   SST max 2; mass-imbalance 0.010/0.030/0.050; power 0.025/0.050; rothalpy
   0.020/0.050; eff cross-check 0.030).
2. **CW_8 and TW_7 are siblings.** Shared-pattern fixes land in both; byte-
   identical blocks stay byte-identical.
3. **Any AI-handoff JSON key/shape change is a coordinated schema bump** with
   owner sign-off. Current schema = **1.5**. Schema-coupling tally (touch all in
   one change): producers `CW_8.cse` / `TW_7.cse` `schema_version`; validator
   `validate-cse-project.ps1` `$script:ExpectedSchema` (single source, used by
   both the contract audit and the `-BaselineRun` assert); consumers
   `tools\analyze-cse-handoff.ps1` (hard-fail) and
   `tools\get-r4bgd11-next-action.ps1` (warn-only); README ×3.
4. **Never renumber/repurpose Axx/Bxx aliases** (gaps intentional: A22-29,
   A43-89, B50-89). A90/A91/B90/B91 diagnostic-only; TW rothalpy rotor-only.
5. **PowerShell 5.1 only** (no `&&`/`||`/ternary; beware native-stderr under
   EAP=Stop). Do **not** use `-ExecutionPolicy Bypass`; invoke via
   `powershell -NoProfile -File`.
6. **Push to the CFD PC only when the owner asks; always `-DryRun` first.**
   `push-cse.ps1` now has split overrides — `-AllowNonDefaultFiles`,
   `-OverrideDrift`, and `-Force` (alias for both); the no-manifest path now
   fails loud (refuses to overwrite a pre-existing remote file without
   `-OverrideDrift`).
7. **Re-locate every edit by its quoted anchor/banner text before changing it**
   — line numbers below are 2026-06-13 post-session and will drift.

## Verification commands

```powershell
# From CSE_files. Must stay exit 0.
powershell -NoProfile -File .\validate-cse-project.ps1 -RequirePerl   # any embedded-Perl (CSE) edit
powershell -NoProfile -File .\validate-cse-project.ps1 -BaselineRun   # REQUIRED before declaring R12 done (real CFX-Post smoke; runs the remote CFD PC, copies handoffs to remote_runs\)
powershell -NoProfile -File .\push-cse.ps1 -DryRun                    # after any push-cse.ps1 edit
# Tooling-only edits — parse-check (non-executing):
#   $e=$null; [System.Management.Automation.Language.Parser]::ParseFile($path,[ref]$null,[ref]$e); $e
```

---

# Tasks (all carried forward; each blocked on ONE external dependency)

### C1. [P2] R12 — Verdict banner: true relocation ahead of the Quick-Reference table  *(needs an interactive GUI load to verify)*
- **Why still open:** the engine runs headlessly, but R12's *only* acceptance is
  visual position in the rendered report — and CFX-Post report layout is keyed to
  an object's **first definition**. `-BaselineRun` proves execution but cannot
  confirm the banner moved up the page. There is no CFX-Post on the dev box, and
  batch mode can't show the report; an **interactive/GUI load** is required.
- **Current state:** the VERDICT banner is built last and lives in Auto-Diagnosis,
  deep in the report. Anchors (re-locate by banner text — these drift):
  `CW_8.cse:~2263` / `TW_7.cse:~2390` (`# U2: VERDICT banner - first thing the
  reader sees…`), assembled at the `$verdict_html .= "…VERDICT: $verdict…"`
  lines (`CW ~2269` / `TW ~2395`). The Quick-Reference summary TABLE is built far
  earlier (`! my $r = 2;` region, ~CW 766 / TW 966).
- **Concrete path (option ii, minimal-motion):** define a placeholder
  `COMMENT: Run Verdict` object *before* the Quick-Ref table with "verdict
  pending" text, then **re-issue the same-named COMMENT after the engine** to
  overwrite its text in place — report position stays early, content arrives late.
  Option (i) (hoist the whole engine above Section 1) is heavier and unnecessary
  now that the y+/turbModel hoist (Y6) already moved part of the prologue up.
- **Plan:** prototype option (ii) in **TW first**; `-BaselineRun` (execution) +
  **one interactive GUI load** (visual position); if good, mirror byte-identically
  to CW. **If CFX-Post does not honor late text-overwrite on a re-issued COMMENT
  object, document the negative result here and close as won't-fix.**
- **Owner/interactive dependency:** the GUI load. Everything up to it can be done
  autonomously and left staged on a branch for the owner to eyeball.

### C2. [P2] O6 + DEC-2 — relocate handoff output to per-case run dirs  *(needs owner to confirm the Workbench-side reader location on the CFD PC)*
- **Why still open:** the fix itself is small, but it could break the production
  DOE loop if the Workbench-side reader on the CFD PC expects the current
  location. That reader's path is **unknown to this repo** — only the owner can
  confirm it. This is **DEC-2**, and **O6 is blocked on it.**
- **Problem:** the macros honor `CSE_AI_HANDOFF_DIR`, but no runner sets it.
  `tools\run-cfdpost-case.ps1` sets only `AUTOMOTIVE_HELPERS_CSE` (`:54`) and
  writes/fetches handoffs from the shared ANSYS `$case.workDir` (`:78, :86,
  :118-120, :134-135`). Multiple cases sharing a workDir → cross-run handoff
  overwrites + the stale-file aliasing that T3(a)'s Stopwatch reset only
  partially mitigates.
- **Concrete path (after DEC-2 answered):** set `CSE_AI_HANDOFF_DIR` to the
  per-case run dir in the remote script; move the summary/fetch paths
  accordingly; keep a transition-period fallback fetch from `workDir` so an
  unmigrated reader still finds the file. No schema change (this is *where* the
  file lands, not its shape).
- **Owner dependency (DEC-2):** "Does the Workbench-side reader on the CFD PC look
  in `workDir`, or can it be pointed at a per-case dir?" Answer determines whether
  O6 ships, and whether the fallback fetch can later be removed.

### C3. [P3] Off-machine repo backup push  *(owner-only — permission classifier blocks it)*
- **Why still open:** a `backup` git remote → `cfd:C:/ansys_projects/CSE_repo_backup.git`
  (bare repo on the CFD PC) is configured, but **the agent cannot run
  `git push backup --all`** — the permission classifier hard-blocks bulk-repo
  push as exfiltration. **The owner must run it** (or add a `Bash(git push backup *)`
  allow rule). Restore path: `git clone cfd:C:/ansys_projects/CSE_repo_backup.git`.
- **Action for owner:** run `git push backup --all` (and `--tags`) to capture the
  current `main` tip `58f863d`, then note it done here.

---

## Decision table

| ID | Decision / dependency needed | Default if no decision | Owner action |
|---|---|---|---|
| C1 | R12 go/no-go after the TW prototype GUI load | Stage the TW prototype on a branch; await GUI verdict | Eyeball the report position once |
| C2 / DEC-2 | Where does the CFD-PC Workbench reader read handoffs? | Leave O6 unshipped (status quo: shared workDir) | Confirm the reader path |
| C3 | — | Backup not taken | Run `git push backup --all` |

## Results table (fixing agent appends)

| Task | Status | Files / commit | Notes |
|---|---|---|---|
| C1 (R12) | **DONE — GUI-verified, merged to `main`** (deploy pending push go) | merged at `743e68b` (R12 commits d91b0bc/cd8fd55) — TW_7.cse + CW_8.cse (early `COMMENT:Run Verdict` placeholder + late re-issue, Auto-Diagnosis prepends dropped) + tools/check-cse.ps1 (one-reissue-per-file exemption) | option-ii **CONFIRMED** in an interactive CFX-Post load 2026-06-13: report TOC shows Run Verdict immediately ahead of Optimization Quick-Reference Summary, real verdict (not "pending"). `-RequirePerl` + `-BaselineRun` exit 0 (TW 70 / CW 76 metrics, schema 1.5); `push-cse -DryRun` clean (no remote drift). **KEY for any future GUI check:** decline CFX-Post's "Report Template Auto-Load" prompt (click **No**), else the built-in turbo report buries our sections. |
| C2 (O6/DEC-2) | DRAFTED + `-BaselineRun`-verified — awaiting DEC-2 | branch `c2-percase-handoff-dir` @ a0070ac — tools/run-cfdpost-case.ps1 | `CSE_AI_HANDOFF_DIR` → per-case ephemeral dir + remote copy-back to workDir (DEC-2-agnostic reader bridge). Smoke exit 0: handoff landed in the per-case dir, copy-back to workDir confirmed (mtime = run time). No schema change. CAVEAT: `CSE_AI_HANDOFF_DIR` also governs recommendation-INPUT lookup. Merge after DEC-2 confirms the Workbench reader path. |
| C3 (backup) | OPEN — owner-only | | `git push backup --all` (+ `--tags`); permission classifier blocks the agent. |

## Pointers for the next agent
- Read this file first, then `CSE_KE_DEFAULT_YPLUS_PARITY_HANDOFF_20260613.md`
  (the completed predecessor) for the full ground-rule list and the schema-1.5
  rationale, and `CSE_T2_PUSH_CSE_FORCE_SPLIT_DESIGN_20260613.md` for the current
  `push-cse.ps1` override semantics.
- The chain ledger lives in agent memory (`cse-handoff-workflow`); update it when
  this order's items close.
