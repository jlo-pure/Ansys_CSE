# CSE Deep Improvement Cycle Handoff — 2026-06-13

> ⚠️ **OWNER TODO (open items — none block the merged work, which is DONE on `main`):**
> 1. **Deploy to the CFD PC** when you want the engine fixes (D7 efficiency-budget,
>    D11 Rodgers flag) live: `powershell -NoProfile -File CSE_files\push-cse.ps1 -DryRun`
>    (clean as of 2026-06-13), then drop `-DryRun`. `main` is currently AHEAD of the
>    CFD PC (production still at `6162440` / push `20260613_132339`).
> 2. **Off-machine backup:** `git push backup --all && git push backup --tags`
>    (the agent is classifier-blocked from this).
> 3. **DEC-2** (carried from 20260613b): does the CFD-PC Workbench-side reader read
>    handoffs from `workDir` or can it use a per-case dir? Answer unblocks C2
>    (branch `c2-percase-handoff-dir`).
> 4. **Decisions D18–D21** (see the Decision Table below): D18 model-aware Yplus-Max
>    display row (needs a GUI colour check), D19/D20 dead-CEL prunes (need the DEC-4
>    external-reference check), D21 TW Pt-TE threshold 0.08→0.05 (D12 already fixed
>    the note contradiction autonomously).

## Provenance
- Produced by a deep, fan-out audit of the automotive CSE workspace (10 lens-specific
  auditors → adversarial per-finding verification → synthesis). 31 findings were
  adversarially confirmed and ground-rule-safe; 3 candidates were dismissed
  (already-fixed / intentional / false-positive — recorded at the bottom).
- Successor to `CSE_CARRYOVER_FOLLOWUP_HANDOFF_20260613b.md`. None of the tasks below
  re-report a DONE-floor item (20260612 top-to-bottom G/R/P/J/S/T/O/W; 20260613
  KE-default y+ parity Y1–Y6, schema 1.4→1.5; 20260613b carryover C1/R12 done,
  C2 drafted, C3 owner-only).
- 31 raw findings → 22 distinct tasks after dedup. Merged: y+ "Max row hard-coded SST"
  (cw8-engine + helpers) → D18; TW Pt-TE non-uniformity (tw7-engine + parity) → D12
  (note-only, autonomous) + D21 (threshold, owner-gated); TW "TT vs TS" comment
  (tw7-engine + physics) → D14.

## Production / baseline state (2026-06-13, verified green)
- `main` tip `6162440` = production; CFD PC holds schema-1.5 files (push
  `20260613_132339`, SHA-verified). Working from branch
  `cse-deep-improvement-20260613` off `main`.
- `validate-cse-project.ps1 -RequirePerl` exits 0: CW_8 37 aliases / 76 aiMetric,
  TW_7 52 / 70, cross-file contract audit OK (schema 1.5, 12 shared-core metrics),
  5 alias fixtures fail as expected, Vista TF issueCount 0.

## Carried ground rules (by reference — a fix that breaks one is INVALID)
1. Never change documented physics thresholds (y+ KE 30–150 / max 300, SST max 2;
   mass-imbalance 0.010/0.030/0.050; power 0.025/0.050; rothalpy 0.020/0.050;
   eff cross-check 0.030; De Haller 0.71 hard / 0.75 preferred; Mtip 1.25).
2. Never renumber/repurpose Axx/Bxx aliases; gaps (CW A22-A29, A43-A89; TW B50-B89)
   and diagnostics (A90/91, B90/91) are intentional.
3. CW_8 and TW_7 are siblings: shared-pattern logic lands in BOTH; byte-identical
   blocks stay byte-identical.
4. Any AI-handoff JSON key-set/shape change is a coordinated schema bump needing OWNER
   sign-off (consumers: analyze-cse-handoff.ps1 hard-fail, get-r4bgd11-next-action.ps1
   warn, README ×3).
5. PowerShell 5.1 only (no `&&`/`||`/ternary/null-conditional; beware native-command
   stderr under EAP=Stop). Invoke as `powershell -NoProfile -File ...`; never
   `-ExecutionPolicy Bypass`.
6. TW rothalpy stays rotor-only; CW inlet/outlet rothalpy companion intentionally NOT
   mirrored to TW.
7. Re-locate every edit by its quoted anchor before changing it — line numbers drift.

## Verification commands
```powershell
# From repo root.
powershell -NoProfile -File tools\check-cse.ps1 -Files CSE_files\CW_8.cse CSE_files\TW_7.cse -RequirePerl
powershell -NoProfile -File CSE_files\validate-cse-project.ps1 -RequirePerl   # full dev-side: alias audit + contract + fixtures
powershell -NoProfile -File CSE_files\push-cse.ps1 -DryRun                    # after any push-cse.ps1 edit
# -BaselineRun (CFX-Post smoke) and GUI colour checks remain CFD-PC / owner-gated.
```

---

# AUTONOMOUS TASKS (fixable now — no owner/GUI/CFD-PC/schema dependency)

## P1 — correctness / false-confidence / recoverability

### D1. [tooling] `tools/check-cse.ps1` — revive dead `Test-DuplicateCells`
- Anchor: `if ($line -match '^\s*CELLS:\s*$') {`
- Every production cell block opens with `TABLE CELLS:`, so the bare-`CELLS:` anchor
  never matches — the duplicate-coordinate scan is a no-op (a duplicated `A2 =` passes
  "All checks passed."). Close/coord regexes are already correct (they skip `!`-prefixed
  dynamic optRow rows).
- Fix: `if ($line -match '^\s*(?:TABLE )?CELLS:\s*$') {`. Add fixture
  `cell_audit_bad_duplicate_coord.fixture` once D10 wires a check-cse fixture runner.
- Accept: real files still pass; a TABLE CELLS block with a repeated coord reports
  `duplicate cell coordinate`.

### D2. [ops] `push-cse.ps1` — remote backup swallows failed Copy-Item then clobbers file
- Anchor: ``if (Test-Path -LiteralPath `$src) { Copy-Item -LiteralPath `$src -Destination '...' -Force }``
- `Invoke-Remote` injects only `ProgressPreference` (remote EAP=Continue), so a failed
  backup Copy-Item is non-terminating, the remote exits 0, the push proceeds to
  scp-overwrite → file clobbered with NO recoverable backup while the step reports
  success. Defeats the script's central guarantee.
- Fix: (1) inject `$ErrorActionPreference='Stop'` in `Invoke-Remote` (mirrors
  `cfd-common.ps1`); (2) have the backup script emit `expected=`/`copied=` and throw if
  `copied < expected`.

### D3. [ops] `push-cse.ps1` — drift check skips files present remotely but absent from manifest
- Anchor: ``if (`$known -and `$rh -and `$rh -ne "MISSING" -and `$rh -ne `$known) {``
- Leading `$known -and` means a remotely-present file missing from the manifest is never
  flagged and is overwritten with zero drift protection; the else-branch interlock only
  fires when the WHOLE manifest is missing.
- Fix: add an `$unbaselined` bucket in the manifest branch; throw unless `-OverrideDrift`
  when a remote-present file has no recorded hash.

### D4. [ops] `push-cse.ps1` — `-NoBackup` + override defeats "backup is still taken first"
- Anchor: `Re-run with -OverrideDrift (or -Force) to proceed (a backup is still taken first).`
- Nothing blocks `-NoBackup` with `-OverrideDrift`/`-Force` → a drifted production file is
  scp-overwritten with no backup while the warning promises one.
- Fix: branch-local guard after each override-proceed: if `$NoBackup` then throw a
  fail-loud refusal.

### D5. [tooling] `tools/check-cse.ps1` — silently drops an unresolved `-Files` entry
- Anchor: `return $InputFiles | ForEach-Object { Resolve-Path -LiteralPath $_ } | ForEach-Object { $_.Path }`
- Under EAP=Continue a nonexistent path is dropped by `Resolve-Path`; the only count check
  catches all-files-gone, not a dropped subset → an unchecked CSE can still exit 0.
- Fix: Test-Path-guard each input; `Add-Issue` + continue on a miss (exits 1 via existing
  machinery).

## P2 — meaningful gaps

### D6. [tooling] `validate-cse-project.ps1` — contract audit omits 3 unified shared-core names
- Anchor: `$sharedCore = @(` … `"mass_flow", "mass_flow_imbalance", "cp_jkgk", "cv_jkgk", "gamma", "theta",`
- README claims the audit enforces `corrected_mass_flow`, `tt_isentropic_efficiency_pct`,
  `specific_work_jkg`; the list omits all three (a single-file rename re-introducing
  1.3-era drift would still PASS). Append the three names (no schema key added; both
  producers already emit them). Count line auto-updates to 15.

### D7. [engine-correctness] CW_8 + TW_7 — efficiency-budget gap coerces N/A efficiency to 0  **(PARITY)**
- Anchor: `my $total_gap = ($eta_r > 0) ? $eta_r - $effp : 0;` (CW) / TW analogue with `$effts`
- `$effp // 0` (CW) / `$effts // 0` (TW): an N/A efficiency yields a spurious large
  "recoverable" budget. Capture `$effp_raw`/`$effts_raw`; gate `$total_gap` on
  `defined(...)`. Same defined-guard pattern in BOTH files.

### D8. [hygiene] CW_8 + TW_7 — readsession guard checks only 2 of 9 shared subs  **(PARITY, byte-identical)**
- Anchor: `unless (defined(&optRow) && defined(&safeEval)) {`
- A partial/stale helper defining only those two passes the guard then dies mid-report on
  `acousticRowBanded`/`gradeColor`/etc. Extend the predicate to all shared subs (optRow,
  safeEval, evalStatus, pmax, sectionRow, gradeColor, gradeRow, tableGradeRow,
  acousticRowBanded). Identical edit in both files; verify the two lines stay byte-identical.

### D9. [tooling] `validate-cse-project.ps1` — alias audit blind to single-digit aliases
- Anchor: `if ($line -match ("^\s+(" + [regex]::Escape($Prefix) + "\d{$numWidth}\s+[^=]+?)\s*=\s*(.+?)\s*$")) {`
- `A5`/`B5` match neither the 2-digit capture nor the 3+digit out-of-range scan → invisible
  to all downstream checks. Add a sibling OOR `elseif` on `\d(?!\d)\s`; add
  `alias_audit_bad_single_digit.fixture`. Does not renumber any alias.

### D10. [tooling] add a check-cse regression-fixture runner
- Anchor: `if (-not $SkipAliasFixtureTests) {`
- Only the alias audit has fixtures; every check-cse detector runs only against valid files
  (why D1's dead detector went unnoticed). Add a runner behind a NEW
  `-SkipCheckCseFixtureTests` switch; run each bad fixture in isolation and assert the
  expected `Add-Issue` substring + non-zero exit. Prioritize DuplicateCells (after D1),
  ObjectNameDuplicates (R12: sanctioned 2nd re-issue PASSES, a 3rd FAILS), CclBlockBalance,
  CommentContinuations, LineHygiene.

### D11. [parity] CW_8 — Rodgers benchmark lacks the extrapolation flag TW Baines has
- Anchor: `#### Valid range: Ns approx 0.3 to 1.5`
- TW has `$baines_extrapolated` + a run_recipe note; CW has no out-of-range guard → a high-Ns
  Rodgers gap drives an unflagged "points left on the table" verdict. Add `$ns_rodgers`/
  `$rodgers_extrapolated` (window 0.3–1.5, var `SIM Specific Speed Ns 0p55 to 0p95`) + a
  run_recipe note (additive; run_recipe is an existing array). Pattern-parity, NOT a byte
  copy of TW constants.

## P3 — polish

### D12. [report-ux] TW_7 — Pt-TE non-uniformity note contradicts its own 0.08 gate (NOTE-ONLY)
- Anchor: `optRow($rn, "Total Pressure Non-Uniformity at TE", "Turb Pt TE Non Uniformity", "%8.4f", 0, 0.08, "max", "Pressure spread / TE dynamic head; < 0.05 good  > 0.10 strong spanwise gradients")`
- Make the note track the 0.08 colouring boundary (e.g. "< 0.08 acceptable for exhaust
  feed  > 0.10 strong spanwise gradients"). Do NOT change the threshold (that is D21,
  owner-gated). TW-only (this row already legitimately differs from CW).

### D13. [report-ux] TW_7 — Convergence-grade note omits "Mass Flow"
- Anchor: `gradeRow("Convergence", $gate_score, $gate_grade, "Power Error, Rothalpy Error, Yplus")` (also the `tableGradeRow` analogue)
- TW grades mass-flow into `$gate_score` but omits it from the note; CW lists it. Insert
  "Mass Flow" in both TW notes to match CW and what `categoryGrade("G")` actually grades.

### D14. [physics-doc] TW_7 — manual TS cross-check comment mislabeled "TT isentropic efficiency"
- Anchor: `#### TT isentropic efficiency (manual cross-check)`
- The expression uses STATIC outlet P over inlet total (total-to-static) and the gate
  compares it against the TS objective — code is correct, comment is wrong. Relabel as TS
  (note: do NOT switch to `Pt turb out`). Comment-only, TW-only.

### D15. [physics-doc] CW_8 — TE Non-Uniformity header falsely claims "(max - min) / mean"
- Anchor: `#### Computed as (max - min) / mean across the TE cut plane.`
- No index uses a mean denominator. Replace with per-index wording (Pt by TE dynamic
  pressure, entropy by rotor entropy rise, M rel a raw spread). CW-only.

### D16. [physics-doc] TW_7 — LE incidence proxy comment mislabels Cu as Wu
- Anchor: `#### Wu_le = relative circumferential velocity at LE` / `#### For zero-incidence design Wu_le should equal U_le`
- `Velocity Circumferential` is absolute swirl Cu_le. Relabel the variable as Cu_le; state
  Cu_le ≈ U_le (Wu_le ≈ 0) at zero relative incidence. Code and alias token unchanged.
  Comment-only, TW-only.

### D17. [hygiene] CW_8 — dead variable `$mfr` (parity drift vs TW)
- Anchor: `! my $mfr = $mfr_raw // 0;`
- Orphaned (all consumers use `$mfr_raw`; TW keeps only `$mfr_raw`). Delete the line —
  restores parity, removes an unread lexical. Word-boundary grep for `$mfr` (not `$mfr_raw`)
  must then return zero matches.

### D22. [parity / doc] `AGENTS.md` — stale TW alias range `B00...B46` → `B00...B49`
- Anchor: `` `B00...B46` `` in the TW alias description (~L91)
- Code defines B47/B48/B49 (live INFO aliases); CSE_files/README.md already says B49.
  Doc-only correction; do NOT touch any TW_7.cse alias definition. (Synthesis flagged this
  as lightly owner-gated for awareness; treated as autonomous because it is a doc-only,
  ground-rule-clean fix that aligns AGENTS.md to the code and README.)

---

# OWNER-GATED TASKS

### D18. [report-ux, P3] Make displayed "Yplus Max" row model-aware (CW + TW, byte-parallel)
- Anchor: `optRow($r, "Yplus Max [-]", "GATE Yplus Max LE 2 SST", "%8.3f", 2.0, 300.0, "gate_warn", ...)`
- Blocker: alters the rendered colour of a long-stable summary cell (a healthy KE run would
  turn the Max row green instead of amber, suppressing the always-visible SST-caution signal
  the Y6 cycle deliberately kept). Needs an owner UX-intent decision AND CFD-PC GUI
  verification on a KE case. Reuses only documented thresholds 2.0/300.0 and the existing
  `GATE Yplus Max kE LE 300` expr. Must land byte-pattern-parallel in BOTH files.

### D19. [hygiene, P3] Prune dead CEL `OBJ Effp solver XCHECK` (TW, defined-never-consumed)
- Blocker: DEC-4 external-reference check — confirm no external Workbench/optimizer
  registration references it before deleting. Do NOT expose via aiMetric (schema bump).

### D20. [hygiene, P3] Prune dead CEL `CON Incidence Abs Max LE 10deg` (TW, defined-never-aliased)
- Blocker: same DEC-4 gate. Avoid the alias/aiMetric "expose" path (rules 2/4). Deletion is
  the ground-rule-safe action once unblocked.

> **DEC-4 check run 2026-06-13 (D19/D20):** repo-internal side is CLEAN — each CEL is
> defined exactly once (`OBJ Effp solver XCHECK` TW_7.cse:532, `CON Incidence Abs Max LE
> 10deg` TW_7.cse:607), with no alias, aiMetric export, table/grade use, or second
> reference anywhere in the tracked tree. No Workbench project (`.wbpj`/`.wbpz`/`.dpf`)
> exists in this repo, so the EXTERNAL side could not be cleared here. The `OBJ`/`CON`
> prefixes are themselves evidence these were authored as Workbench optimizer
> Objective/Constraint output parameters. **Remaining owner action:** open the CFD-PC
> Workbench project and confirm neither name is registered as an output parameter /
> objective / constraint. If unregistered, deletion is ground-rule-safe (do NOT take the
> alias/aiMetric expose path — rules 2/4).

> **DEC-4 EXTERNAL check run 2026-06-14 (D19/D20) — on the CFD PC over SSH:** scanned the
> active Workbench tree `C:\Users\ohara\OneDrive\Desktop\Ansys` (18 `.wbpj` projects;
> 3013 text-ish files incl. every `.wbpj` and all DesignPointLog CSVs).
> - **D20 `CON Incidence Abs Max LE 10deg` — BLOCKED, do NOT delete.** It is a registered
>   Workbench OUTPUT PARAMETER `P151` (alias `A17`), found in
>   `TW_files\user_files\DesignPointLog.csv`. Deleting the CEL would break that live
>   Workbench parameter. **Recommendation flips to KEEP.**
> - **D19 `OBJ Effp solver XCHECK` — ALSO externally referenced; do NOT delete without GUI
>   confirmation.** A deeper binary-tolerant scan (2026-06-14; 7068 files across 69 `*_files`
>   dirs; confirmed NO `.wbpz` archives exist anywhere under the profile) found it in saved
>   CFX-Post state files (`TW_test_files\dp432`, `TW_test2_files\dp463`/`dp464` →
>   `...\TFF\Post\Turbomachinery Fluid Flow.cst`) and Workbench session journals
>   (`TW*_files\session_files\journal2/4/9.wbjn`). It is NOT a registered design-point output
>   parameter (absent from every DesignPointLog), but it is embedded in saved DP Post states +
>   Workbench automation, so removing it from TW_7.cse would leave those references dangling on
>   a Post re-run. **Recommendation: KEEP** unless the owner confirms in the Workbench GUI that
>   no Post system still needs it. (The earlier same-day text-only pass missed these because
>   `.cst`/`.wbjn` were outside its extension filter — this deeper scan supersedes it.)

### D21. [report-ux, P3] Decide TW Pt-TE non-uniformity threshold 0.08 → 0.05 (align to CW)
- Blocker: threshold change needs owner sign-off; the 0.05/0.08 CW-vs-TW split may be an
  intentional turbine-vs-compressor relaxation (turbine TE feeds exhaust). D12 removes the
  note contradiction autonomously; this only decides the numeric boundary.

---

## Decision table (owner-gated)
| ID | Decision needed | Recommended | Reason |
|----|-----------------|-------------|--------|
| D18 | Rebind Yplus Max display row to model-aware (KE shows green)? | Defer unless amber is confirmed undesirable | Suppresses the intentionally-visible SST-caution band; needs GUI verification |
| D19 | Delete `OBJ Effp solver XCHECK`? | **NO / owner-GUI-confirm** | DEC-4 deep scan (2026-06-14): appears in saved CFX-Post `.cst` DP Post states + Workbench `.wbjn` journals (not a registered DP param, but embedded in Post states) — deleting risks dangling refs |
| D20 | Delete `CON Incidence Abs Max LE 10deg`? | **NO — KEEP** | DEC-4 (2026-06-14): it IS a registered Workbench output param P151/A17 (TW DesignPointLog) — deleting breaks a live parameter |
| D21 | Change TW Pt-TE limit 0.08 → 0.05? | Owner call; if no, D12 note-only stands | Threshold change; CW/TW split may be intentional |

## Dismissed candidates (recorded for transparency — do NOT re-open)
- TW sibling hard-coded SST Yplus Max row → intentional_design (Y6 deliberately scoped to
  the avg row; engine paths already model-aware). Folded into D18 if owner approves.
- evalStatus min/max warn-band inversion for a negative threshold → false_positive (no
  negative-threshold metric exists; the effect was mis-described).
- Cell-reference validation skips C-column `=expr` cells → false_positive (C-column is a
  redundant copy of the validated B-column; the proposed fix would add false-fails). WONTFIX.

## Results (fixing agent appends)

All 17 autonomous tasks (D1–D17) + D22 applied on branch `cse-deep-improvement-20260613`
and verified, then merged to `main`. Owner-gated D18–D21 left staged in the decision table
above. `validate-cse-project.ps1 -RequirePerl` exits 0 throughout.

**Deployed to CFD PC 2026-06-13 21:17** (owner-approved): `push-cse.ps1` pushed
CW_8.cse / TW_7.cse / automotive_helpers.cse / README.md — SHA-256 verified 4/4, remote
backup `push_20260613_211758` taken first. Drift baseline committed (`latest.json` →
`a254959`). Production now matches `main` (no longer at `6162440`). Schema unchanged at 1.5.

**Still open (owner-only):** off-machine backup (`git push backup --all && git push backup
--tags` — agent classifier-blocked); DEC-2; decisions D18–D21.

| ID | Status | Files | Verified by | Notes |
|----|--------|-------|-------------|-------|
| D1 | DONE | tools/check-cse.ps1 | validator + new fixture `checkcse_bad_duplicate_cell` | Open-detector now matches `TABLE CELLS:`; regression-guarded by D10. |
| D2 | DONE | push-cse.ps1 | parse-clean + `-DryRun` | Invoke-Remote now EAP=Stop; backup asserts `copied>=expected`. Backup path itself only runs on a real push. |
| D3 | DONE | push-cse.ps1 | `-DryRun` (drift branch ran: "No remote drift") | `$unbaselined` bucket throws unless `-OverrideDrift`. |
| D4 | DONE | push-cse.ps1 | parse-clean + logic review | `-NoBackup` + drift/unbaselined/pre-existing override now refused. |
| D5 | DONE | tools/check-cse.ps1 | in-process array run (missing file → exit 1 "Requested file not found") | Note: `-File a b` CLI doesn't bind multi-values; real callers splat an array. |
| D6 | DONE | validate-cse-project.ps1 | validator ("15 shared-core metrics") | Added corrected_mass_flow, tt_isentropic_efficiency_pct, specific_work_jkg. |
| D7 | DONE | CW_8.cse, TW_7.cse | check-cse -RequirePerl | `$effp_raw`/`$effts_raw` gate `$total_gap`; `$effp`/`$effts` unchanged for self-heal. PARITY (parallel pattern). |
| D8 | DONE | CW_8.cse, TW_7.cse | check-cse -RequirePerl + byte-identity diff | Guard predicate extended to all 9 shared subs; lines byte-identical. |
| D9 | DONE | validate-cse-project.ps1 + new fixture | validator (fixture "failed as expected") | Single-digit OOR guard mirrors the alias structure (no cell-coord false positives). |
| D10 | DONE | validate-cse-project.ps1 + 6 fixtures | validator (5 fail / 1 pass as expected) | New `-SkipCheckCseFixtureTests`; child-process runner; R12 reissue exemption pinned. |
| D11 | DONE | CW_8.cse | check-cse -RequirePerl | `$rodgers_extrapolated` + run_recipe note (window 0.3–1.5). |
| D12 | DONE | TW_7.cse | check-cse | Note now "< 0.08 acceptable for exhaust feed"; threshold untouched (D21). |
| D13 | DONE | TW_7.cse | check-cse | Both Convergence notes now list "Mass Flow". |
| D14 | DONE | TW_7.cse | check-cse | Manual cross-check comment relabeled TT→TS (code already TS via `P turb out`). |
| D15 | DONE | CW_8.cse | check-cse | Header now states per-index reference, not "/ mean". |
| D16 | DONE | TW_7.cse | check-cse | LE incidence comment now labels absolute Cu_le, Wu_le≈0 at zero incidence. |
| D17 | DONE | CW_8.cse | check-cse -RequirePerl | Dead `$mfr` deleted; consumers use `$mfr_raw`. |
| D22 | DONE | AGENTS.md | grep | `B00...B46` → `B00...B49`. |
| D18–D21 | DEFERRED (owner-gated) | — | — | See decision table; D18 needs GUI, D19/D20 need DEC-4, D21 is a threshold call. |
