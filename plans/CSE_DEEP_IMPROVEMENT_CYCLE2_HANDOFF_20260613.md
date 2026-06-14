# CSE Deep Improvement Cycle 2 Handoff — 2026-06-13

> ⚠️ **OWNER TODO — STATUS 2026-06-14: cycle 2 (E1-E16 + O1) is MERGED to `main`,
> baseline-smoked, and DEPLOYED to the CFD PC. 2026-06-14 owner decisions: O2 RESOLVED
> (variant (a) applied + DEPLOYED 2026-06-14 push `20260614_103348_942`); D21 owner-confirmed KEEP 0.08
> (no change); O3 owner-confirmed LEAVE STAGED; D18 approved + colour-smoke VERIFIED + DEPLOYED
> (push `20260614_134609_382`). DEC-2 CLOSED as WON'T-DO (no CFD-PC Workbench reader exists, so
> per-case dirs have no benefit; stale branch deleted, preserved on backup). D19/D20 resolved
> (both KEEP). **NO OPEN ITEMS — work order COMPLETE.**
> 1. ✅ **DONE — merged + deployed.** E1-E16 + O1 merged to `main` (tip `1d820b9`) and
>    deployed via `push-cse.ps1` (production push `20260614_092806_404`, SHA-256 verified
>    4/4, remote backup taken first; drift baseline `latest.json` committed). Production CFD
>    PC moved off the prior `20260613_211758`. Schema unchanged at **1.5** — no schema bump.
> 2. ✅ **DONE — O1 (was N3) smoked + merged + deployed.** `-BaselineRun` on the CFD PC was
>    GREEN (CW_BASELINE + TW_BASELINE: CFX-Post exit 0; handoff JSON OK, schema 1.5, 76/70
>    metrics) — confirming O1 does not regress a healthy run. Merged to `main` and deployed
>    in the push above. Scoped to the four conservation/cross-check gates (power, mass,
>    rothalpy, efficiency); y+ deliberately excluded (its `$yplus_avg > 0` guard already
>    treats not-extracted as not-graded).
> 3. ✅ **O2 (was #14) RESOLVED 2026-06-14 — owner chose variant (a).** The TW `inletangle`
>    convention comment was self-contradictory ("measured FROM the meridional direction" vs
>    "a purely axial blade would be 90 deg"). Rewritten self-consistently: 0 deg =
>    meridional/radial, 90 deg = tangential; dropped the misleading "(axial)" gloss and added
>    a note that at a radial-inflow LE the meridional direction is predominantly radial.
>    Comment-only, TW-only; `validate-cse-project.ps1 -RequirePerl` exit 0; TW alias counts
>    unchanged (52/70); schema 1.5. Merged to `main` (no-ff) and **DEPLOYED to the CFD PC
>    2026-06-14 (push `20260614_103348_942`, SHA-256 verified 4/4).**
> 4. **O3 (was #7) — push-cse empty backup folders consume `-KeepBackups` slots. Owner
>    decision 2026-06-14: LEAVE STAGED (not applied)** until a CFD-PC push window so the
>    recovery-critical prune path can be smoked, not landed blind. Narrow trigger (all
>    targets absent remotely). Recommended fix below.
> 5. **Carried from cycle 1:** ✅ off-machine backup DONE (`git push backup --all/--tags`
>    to the `cfd` backup repo) — **re-run 2026-06-14 through `f60c383`** (captures the O2
>    deploy + the `cse-d18-yplus-max-model-aware` prototype branch; `main df5ea75..f60c383`).
>    Still open (owner DECISIONS): DEC-2
>    (Workbench reader handoff-dir); decisions **D18–D21**: D18 GUI colour; **D20 RESOLVED
>    by DEC-4 external check (2026-06-14) → KEEP, do NOT delete** (it is registered Workbench
>    output param P151/A17 in the TW DesignPointLog); **D19 also KEEP-leaning** — a deeper binary
>    scan found it in saved CFX-Post `.cst` Post states + `.wbjn` journals (owner GUI confirm
>    before any delete); **D21** TW Pt-TE 0.08→0.05 threshold.
> See the cycle-1 handoff's DEC-4 note for the full external-check evidence.

## OWNER RUNBOOK (copy-paste — run from the box that can SSH the CFD PC)

Recommended order: smoke O1 on the branch, merge it, deploy `main` once, back up.

```powershell
# A) Smoke O1 on the branch (needs the CFD PC). Confirms the undef-gate change behaves
#    on a real CFX-Post run before it reaches production. Dev-side already green.
git checkout cse-deep-improvement-20260613b
powershell -NoProfile -File CSE_files\validate-cse-project.ps1 -RequirePerl -BaselineRun

# B) If A passed, merge O1 into main (E1-E16 are already on main).
git checkout main
git merge --no-ff cse-deep-improvement-20260613b

# C) Deploy main (E1-E16 + O1) to the CFD PC. Dry-run first, then for real.
powershell -NoProfile -File CSE_files\push-cse.ps1 -DryRun
powershell -NoProfile -File CSE_files\push-cse.ps1

# D) Off-machine backup (the agent is classifier-blocked from these).
git push backup --all
git push backup --tags
```

Want E1-E16 out *now* without waiting on the O1 smoke? Run step C from `main` first
(it already holds E1-E16), then do A/B/C again once O1 is smoked. CW_8/TW_7 just get
pushed twice (idempotent, SHA-verified). Still owner-gated, unchanged: O2 (TW inletangle
convention comment), O3 (push-cse empty-backup-folder prune — declined this round), DEC-2.

## Provenance
- Produced by a fresh fan-out audit of the automotive CSE workspace (12 lens-specific
  auditors → adversarial per-finding verification → synthesis), the same methodology as
  cycle 1. 21 raw findings → **20 adversarially confirmed & ground-rule-safe**. Each
  confirmed finding was independently re-read at its anchor and an attempt made to refute
  it before it survived.
- Successor to `CSE_DEEP_IMPROVEMENT_CYCLE_HANDOFF_20260613.md` (D1–D17 + D22, all DONE +
  deployed). None of the items below re-report a DONE-floor item from D1–D22 or the
  earlier 20260612 / 20260613 / 20260613b cycles, and none re-open a previously-dismissed
  candidate.
- 16 of the 20 were applied this cycle; 3 were reclassified owner-gated (O1–O3, above);
  1 docs/verdict-state finding was applied as a doc clarification (E15).

## Production / baseline state (2026-06-13, verified green)
- Working from branch `cse-deep-improvement-20260613b` off `main` tip `72a22ff`.
- `validate-cse-project.ps1 -RequirePerl` exits **0** before and after: CW_8 37 aliases /
  76 aiMetric (gaps 22-29,43-89), TW_7 52 / 70 (gaps 50-89), cross-file contract OK
  (schema 1.5, 15 shared-core metrics, export-guard byte-identical), 6 alias fixtures +
  6 check-cse fixtures behave as expected, Vista TF issueCount 0.
- All four edited `.ps1` files (`push-cse`, `validate-cse-project`, `check-cse`,
  `get-r4bgd11-next-action`) pass `[Parser]::ParseFile` clean.

## Carried ground rules (by reference — a fix that breaks one is INVALID)
See `CSE_DEEP_IMPROVEMENT_CYCLE_HANDOFF_20260613.md` §"Carried ground rules" (1–7):
no documented-threshold changes; no alias renumber/repurpose; CW/TW sibling parity +
byte-identical blocks; JSON schema changes are owner-gated; PowerShell 5.1 only; TW
rothalpy rotor-only; relocate every edit by a unique quoted anchor. **All 16 applied
fixes respect these:** no threshold value changed, no alias touched (counts unchanged),
no emitted JSON key added/removed/renamed (schema stays 1.5).

## Verification commands
```powershell
# From repo root.
powershell -NoProfile -File tools\check-cse.ps1 -Files CSE_files\CW_8.cse,CSE_files\TW_7.cse -RequirePerl
powershell -NoProfile -File CSE_files\validate-cse-project.ps1 -RequirePerl   # full dev-side
powershell -NoProfile -File CSE_files\push-cse.ps1 -DryRun                    # after push-cse edits
# -BaselineRun (CFX-Post smoke) and GUI colour checks remain CFD-PC / owner-gated.
```

---

# APPLIED THIS CYCLE (16 — validator-green, branch `cse-deep-improvement-20260613b`)

| ID | P | Title | File(s) | Anchor | Verified |
|----|---|-------|---------|--------|----------|
| E1 | P1 | PR_RAMP promotion checked y+ avg `>=30` only, never the `<=150` KE upper band → a wall-treatment DOE-blocker (y+ avg >150) read as "no longer hard-blocked" | tools/get-r4bgd11-next-action.ps1 | `$latestYPlusAvg -ge 30 -and` | parse-clean + band matches CW_8:1715 / README 30-150 |
| E2 | P2 | `check-cse.ps1 -Files a b c` (via `powershell -File`) bound only the FIRST path; the rest fell into `$args` → silent "All checks passed" on unchecked files | tools/check-cse.ps1 | `$resolvedFiles = @(Resolve-CseFiles $Files)` | parse-clean; folds `$args` → `$Files`, each still hits the D5 not-found guard; no-op for array-splat caller |
| E3 | P2 | Backup prune sorted by lexical folder `Name` (local-clock stamp) → a backward clock change could delete the NEWEST backup | CSE_files/push-cse.ps1 | `-Filter 'push_*' ... | Sort-Object Name)` | parse-clean; now `Sort-Object CreationTimeUtc` (remote FS clock) |
| E4 | P2 | TE entropy non-uniformity note said `< 1.0 / > 2.0` but the cell colours at the `1.50` boundary | CW_8.cse + TW_7.cse | `< 1.0 distributed  > 2.0 ...` | check-cse -RequirePerl; note now `< 1.50 / > 1.50`; numeric arg (1.50) untouched. NOT a byte-identical block (CW/TW tails differ) |
| E5 | P2 | README listed `yplus_ke_avg`/`yplus_ke_max` as TW machine-specific, but BOTH machines emit them | CSE_files/README.md | `TW `yplus_ke_avg`/`yplus_ke_max`` | doc-only; now names true TW-only metrics + notes both emit k-e y+ |
| E6 | P2 | README "Validation flags" table + prose omitted the real `-SkipCheckCseFixtureTests` flag (the D10 detector suite) | CSE_files/README.md | `-SkipAliasFixtureTests` row / prose | doc-only |
| E7 | P3 | CW Design-Health legend understated penalties (`-30 power / -20 rothalpy`; actual two-tier) | CW_8.cse | `Gate penalties: -30 power ...` | matches CW_8 ramps 1372/1374; now `-8..-30 power / -8..-30 mass / -6..-20 rothalpy`. CW-only (TW legend is single-tier and already correct) |
| E8 | P3 | CW Loading grade-card note omitted `Rel Diffusion Ratio` (a category-L deductible, CW_8:1276) | CW_8.cse (×2: gradeRow + tableGradeRow) | `WIC, Reaction, De Haller, Cp Diffuser, Slip` | check-cse; CW-only (TW note already complete) |
| E9 | P3 | Dead CW Perl locals `$mrel_te_h`, `$mte_s`, `$load_bias` (assigned never read; same class as D17 `$mfr`) | CW_8.cse | `my $mte_s     = safeEval(...)` | check-cse -RequirePerl; CEL exprs + aiMetric exports unaffected (reference the expr string directly) |
| E10 | P3 | TW "Rotor LE incidence angle" row graded the **6° average** metric against a **10°** ceiling (false PASS at 6–10°) | TW_7.cse | `"CON Incidence Angle Abs LE INFO", "%8.3f", 0, 10` | TW_7:609 maps the row expr to `CON Incidence Abs Avg LE 6deg`; ceiling now `6`. optRow is display-only (does not feed verdict/trust) |
| E11 | P3 | `aiJsonEscape` escaped only `\ " \r \n \t`, leaving other C0 control chars (0x00-0x1F) raw → could emit invalid JSON that hard-fails the schema consumer | automotive_helpers.cse (shared) | `$s =~ s/\t/\\t/g;` | -RequirePerl + standalone Perl test (`\x00→`, `\x07→`, `\x08→\b`, `\x0c→\f`). One edit serves both machines |
| E12 | P3 | Same-second double-push reused the backup dir + manifest stamp, clobbering the earlier recovery point | CSE_files/push-cse.ps1 | `$stamp = Get-Date -Format "yyyyMMdd_HHmmss"` | parse-clean; now `_fff` sub-second. No tool parses the stamp (grep: all `Get-Date -Format`, no `ParseExact`); lexical order preserved |
| E13 | P3 | validate-cse over-width alias guard lacked the D9 cell-exclusion → would FALSE-fail on a 3-digit `A100 = ...` TABLE-CELLS coordinate | CSE_files/validate-cse-project.ps1 | `... + ",}\s")) {` | live files still pass; mirrors the line-112 single-digit guard structure |
| E14 | P3 | validate-cse definition first-char class `[^=!#]` diverged from check-cse's `[^#!>]` (missing `>`) | CSE_files/validate-cse-project.ps1 | `'^\s{2,}([^=!#][^=]*?)...` | parity with check-cse:116; currently inert (no `^>` expr lines) |
| E15 | P3 | Schema advertises `verdict.state` but the in-repo consumers ignore it and derive their own gate — undocumented | CSE_files/README.md | `Consumers must tolerate null mesh.` | doc-only clarification; explicitly flags that rewiring a consumer onto `verdict.state` is owner-gated |
| E16 | P3 | CW glossary mislabeled `SIM Inlet Flow Coeff` as "axial-velocity / tip-speed ratio (phi)" — the expr is `abs(Q0)/(U_te·D_te²)` | CW_8.cse | `Inducer axial-velocity / tip-speed ratio (phi)` | check-cse; glossary text now matches CW_8:438 |

---

# OWNER-GATED (O1 ✅ DONE/deployed 2026-06-14; O2 + O3 remain owner decisions)

### O1 (was N3). [engine-correctness, P2] Unevaluable reliability gates coerce `undef → 0` and read as PASS  **(CW + TW, PARITY) — ✅ DONE: smoked + merged + deployed 2026-06-14**
> **STATUS: ✅ DONE — smoked, merged, deployed (2026-06-14).** Implemented for the four
> scalar conservation/cross-check gates (power/mass/rothalpy/efficiency) in BOTH files as a
> parallel-pattern change (CW two-tier, TW single-tier + 0.010 mass — NOT byte-identical).
> Each undef gate now forces `gate_fail`→`blocks_doe`=1 + reliability-gate status `FAIL`,
> docks `health_score` and `trust_score` as a hard failure, and pushes a `self_heal` note.
> y+ excluded (see banner item 2). Verified: `-RequirePerl` exit 0 + a standalone unit test
> of the decision logic; then **`-BaselineRun` on the CFD PC GREEN** (CW_BASELINE +
> TW_BASELINE: CFX-Post exit 0; handoff JSON OK, schema 1.5, 76/70 metrics — confirms no
> regression on a healthy run). Merged to `main` (`d8fe06c`) and deployed (push
> `20260614_092806_404`). Schema unchanged (reuses `reliability_gates[]` status/blocks_doe —
> no JSON key added). The defect/anchors/patch detail below is retained as the change record.
- **Anchors:** CW_8 `my $eff_gate = safeEval("GATE Eff Cross Check LE 0p030") // 0;` (and
  `$gate_v_power`/`$gate_v_mass`/`$gate_v_roth` at ~1369-1371, `$yplus_max`/`$yplus_avg` at
  ~1680-1681); TW_7 the same companions at ~1565-1567 / ~1857-1859.
- **Defect:** `safeEval(...) // 0` makes an unevaluable core gate (CEL could not compute)
  default to 0, which is below every `LE` threshold → it scores as PASS in `$health_score`
  (1372-1374), `gate_fail_*` (1704-1707), `addReliabilityGate(...)` status + `blocks_doe`
  (1726-1729), and `$trust_score` (1741). An unverifiable gate silently reads healthy.
- **Why owner/baseline-gated (not applied):** the fix changes the **verdict / DOE-blocker /
  trust** path on live runs. The dev-side validator only checks static parse / contract /
  fixtures; correct runtime behavior needs a `-BaselineRun` CFX-Post smoke (CFD-PC,
  owner-gated). Per the project rule that baseline-gated work needs `-BaselineRun` before
  "done," this should be applied + smoked, not landed blind.
- **Ready patch (apply symmetrically in BOTH files, keep byte-identical blocks identical):**
  capture the raw value, keep a display fallback, and treat undef as unverifiable:
  ```perl
  my $eff_gate_raw = safeEval("GATE Eff Cross Check LE 0p030");
  my $eff_gate     = defined($eff_gate_raw) ? $eff_gate_raw : 0;   # display only
  # in the reliability-gate decision: if !defined($eff_gate_raw) -> status NOT "PASS"
  # (use a non-PASS state) + blocks_doe = 1, and push a self_heal note
  # "Efficiency cross-check gate unavailable - could not verify this run".
  ```
  Repeat for `$gate_v_power`/`$gate_v_mass`/`$gate_v_roth`/`$yplus_*`. Reuses existing
  `reliability_gates[]` fields (`status`/`blocks_doe`) → **no emitted JSON key added**, so
  no schema bump. (Alternative if "undef = hard FAIL" is too aggressive: route undef into
  the existing `not_available` status bucket + a trust de-rate, still never PASS.)
- **Recommended:** yes, apply the conservative variant (undef = non-PASS, blocks_doe) then
  `-BaselineRun` before deploy — a core gate that cannot be evaluated should never read
  ACCEPT.

### O2 (was #14). [physics-doc, P3] TW `inletangle` convention comment is self-contradictory  **— ✅ RESOLVED + DEPLOYED 2026-06-14 (variant (a))**
> **STATUS: ✅ RESOLVED — owner chose variant (a) 2026-06-14.** Comment now reads:
> "measured from the meridional direction ... A purely meridional/radial blade is 0 deg and a
> purely tangential blade 90 deg; typical automotive radial-inflow rotors are 60-80 deg. (At a
> radial-inflow LE the meridional direction is predominantly radial, not axial.)" The "(axial)"
> gloss and the contradictory "axial blade would be 90 deg" clause are gone. Comment-only,
> TW-only; `-RequirePerl` exit 0; counts unchanged (TW 52/70); schema 1.5. Merged to `main`
> (no-ff) and DEPLOYED to the CFD PC 2026-06-14 (push `20260614_103348_942`, SHA-256 verified 4/4). Defect record retained below.
- **Anchor:** TW_7 `#### axial blade would be 90 deg; typical automotive radial-inflow rotors`
  (~339), with the `#### Convention: measured from the meridional (axial) direction` lead-in (~337).
- **Defect:** "measured FROM the meridional direction" implies a meridional/axial blade = 0°,
  but the next clause says "a purely axial blade would be 90 deg" — directly contradictory.
- **Why owner-gated:** which half is right depends on the CFX-Post VFA convention
  (`TW Beta Corrected Local deg INFO = 180 − VFA`), and the 71.98° default reads oddly against
  either interpretation. Comment-only; I declined to swap one wrong comment for another.
- **Resolution options (comment-only, pick one after confirming the convention in CFX-Post):**
  (a) if 0° = meridional/radial, 90° = tangential: rewrite to "a purely meridional/radial blade
  is 0°, a purely tangential blade 90°; typical automotive radial-inflow rotors 60–80°," and
  drop the misleading "(axial)" gloss (at a radial-inflow LE the meridional direction is
  predominantly radial). (b) if the endpoints are as written, fix the "measured from" lead-in
  instead. Do NOT change `inletangle`, the `inletradial`/`inlettheta` exprs, B16-B20, or any value.

### O3 (was #7). [ops/recoverability, P3] push-cse empty backup folders consume `-KeepBackups` slots  **— owner decision 2026-06-14: LEAVE STAGED (smoke on a real push first)**
> **STATUS: owner decision 2026-06-14 — LEAVE STAGED, not applied.** The fix touches the
> recovery-critical prune selection, only truly exercisable on a live CFD-PC push, so it is to
> be applied + smoked in a push window rather than landed blind. Recommended fix unchanged below.
- **Anchor:** push-cse `New-Item -ItemType Directory -Force -Path '$backupDir'` (~341), then the
  prune list in `Invoke-RemoteBackupPrune` (~150-152).
- **Defect:** the backup dir is created unconditionally; when no target file exists remotely
  (expected=0), an empty `push_*` folder is left behind and still counts toward `-KeepBackups`,
  so enough empty folders could evict a real recoverable backup.
- **Why not applied:** narrow trigger (all targets absent remotely) and it touches the
  recovery-critical prune selection, which is only exercisable on a real push (CFD-PC, owner-gated).
- **Recommended fix:** in the prune `$listScript`, count/select only folders containing ≥1 file
  (e.g. filter `Where-Object { @(Get-ChildItem -LiteralPath $_.FullName -File).Count -gt 0 }`
  before the keep-window slice), OR create `$backupDir` only when expected>0.

---

## Dismissed at synthesis (recorded — do NOT re-open)
- The synthesis compressed the 20 confirmed findings to 10 named tasks; the 6 it dropped
  (validator over-width guard E13, first-char class E14, both physics-doc comments,
  the three README doc fixes, the two push-cse recoverability nits) were re-promoted here
  after re-reading each at its anchor — they are all real and were either applied
  (E13/E14/E5/E6/E15/E16/E12) or deferred with cause (O2/O3).

## Results (final — 2026-06-14, all shipped)
- **E1–E16** applied + verified (`validate-cse-project.ps1 -RequirePerl` exit 0; 4 edited
  `.ps1` parse clean; E11 confirmed by a standalone Perl escape test), merged to `main`.
  Schema unchanged 1.5; alias counts unchanged (CW 37/76, TW 52/70).
- **Regression-fixture follow-up** (merged to `main`): locked **E13** — new expected-pass
  fixture `test_fixtures/alias_audit_ok_3digit_cell.fixture` + `Invoke-CseAliasAuditExpectedPass`
  runner (a bare 3-digit `A100 = ...` TABLE-CELLS coordinate must NOT be flagged as an
  over-width alias; verified to discriminate vs the pre-E13 guard) — and **E2** — a multi-file
  `check-cse -Files <ok> <bad>` assertion proving the 2nd file is checked. The validator now
  runs 7 alias fixtures (incl. 1 expected-pass) + 6 check-cse fixtures + the E2 check, all
  green. Dev-side only (NOT deployed to the CFD PC).
- **O1** baseline-smoked GREEN on the CFD PC, then merged to `main`.
- **DEPLOYED to the CFD PC 2026-06-14** — `push-cse.ps1` pushed CW_8 / TW_7 /
  automotive_helpers / README (push `20260614_092806_404`, SHA-256 verified 4/4, remote backup
  `push_20260614_092806_404` taken first). Production moved off the prior `20260613_211758`;
  drift baseline `latest.json` committed.
- **Off-machine backup DONE** — `git push backup --all` + `--tags` to
  `cfd:C:/ansys_projects/CSE_repo_backup.git`; `backup/main` tracks `main`.
  **Re-run 2026-06-14 (`main df5ea75..f60c383`)** after the O2 deploy: backup `main` now at
  `f60c383`, and the `cse-d18-yplus-max-model-aware` prototype branch is mirrored too.
- **DEC-4 external check DONE** (read-only CFD-PC scan, 7068 files / 69 `*_files` dirs; no
  `.wbpz` archives exist): **D20** is a registered Workbench output param P151/A17 → KEEP;
  **D19** is embedded in saved CFX-Post `.cst` Post states + `.wbjn` journals → KEEP (owner
  GUI-confirm before any delete). Full evidence in the cycle-1 handoff DEC-4 notes.
- **2026-06-14 owner decisions:** **O2 RESOLVED** — variant (a) applied to TW_7.cse
  (comment-only, `-RequirePerl` exit 0, merged to `main` no-ff, **DEPLOYED to the CFD PC
  2026-06-14, push `20260614_103348_942`, SHA-256 verified 4/4**); **D21 KEEP 0.08** — no change (the CW 0.05 / TW 0.08 split is the
  intentional turbine exhaust-feed relaxation; D12 already fixed the note contradiction);
  **O3 LEAVE STAGED** — smoke the empty-backup-folder prune fix on a real CFD-PC push, do not
  land it blind.
- **Nothing open — work order COMPLETE.** **DEC-2 CLOSED as WON'T-DO 2026-06-14** (owner decision,
  see below): the read-only scan found no Workbench reader of the handoff, so per-case handoff dirs
  satisfy no external consumer and the dev-side fetch already reads from `workDir` — re-deriving the
  stale branch is churn on the recovery-critical run path for no functional gain. **D18 DONE +
  DEPLOYED** (below). **D19/D20 resolved (both KEEP).**
- **D18 — ✅ DONE: MERGED + colour-smoke VERIFIED + DEPLOYED 2026-06-14.** Owner approved applying
  it (the amber Max cell contradicted the engine — which already passes KE max y+ <= 300 in the
  DOE registry + reliability gate — and the already-green avg row). Repoints the display
  "Yplus Max" row at the model-aware `$yplusGateExpr`/`$yplusMaxLimit`; SST unchanged
  (gate_warn 2/300), KE becomes a simple gate (green <= 300). Merged to `main` (`74bc566`),
  `-RequirePerl` exit 0; CW 37/76, TW 52/70; schema 1.5; byte-parallel.
  **KE colour-smoke VERIFIED via `run-cfdpost-case.ps1 -CaseKey TW_BASELINE,CW_BASELINE` (both
  `turbulence_model=ke`, CFX-Post exit 0):** the `Yplus Max` constraint now carries
  `GATE Yplus Max kE LE 300` (max 300) and reports **GATE_OK** at y+max **221.87 (TW)** and
  **8.54 (CW)** — both <= 300 → green via the same `evalStatus` the cell uses (pre-D18 both were
  amber CAUTION on the SST 2/300 band). DOE/engine logic untouched (CW still blocks on avg y+ 3.1
  < 30; that avg row stays red — correct). **DEPLOYED via `push-cse` (push `20260614_134609_382`,
  SHA-256 verified 4/4, remote backup taken first).**
- **DEC-2 — ✅ EXTERNAL blocker RESOLVED 2026-06-14 (read-only CFD-PC scan).** A fast `findstr /s`
  scan of the CFD PC for any script that consumes the handoff or pins `CSE_AI_HANDOFF_DIR` found
  **ZERO hits in the Workbench tree (`C:\Users\ohara\OneDrive\Desktop\Ansys`) and `C:\ansys_projects`,
  and no launcher sets the env var.** The only 4 hits are copies of the agent's own dev-side tools
  under the ephemeral `C:\Users\ohara\codex_cse_runs\` (e.g. `analyze-cse-handoff.ps1`). **So there
  is no Workbench-side reader to pin `workDir`** — the handoff is written by the CSE and consumed
  only by dev-side tooling after fetch. The one real coupling is CSE-internal: TW_7/CW_8 also READ
  an optional recommendation file from `$ai_handoff_dir` (TW_7 ~2363-2384, the "recommendation
  import"), so a per-case dir must also receive the recommendation input — the c2 branch's
  copy-back bridge + per-case fetch already handle this.
- **DEC-2 — ✅ CLOSED as WON'T-DO 2026-06-14 (owner decision).** With no Workbench reader to
  satisfy, the per-case-handoff-dir change has no functional benefit (the dev-side fetch already
  reads from `workDir`), and re-deriving the **30-commit-stale** `c2-percase-handoff-dir` branch
  (commit `a0070ac`, merge-base `773a805`) would be churn touching the recovery-critical run path.
  The local branch was **deleted**; the prototype is **preserved on the backup remote**
  (`backup/c2-percase-handoff-dir` @ `a0070ac`) if ever revived. No code change made.
- All code is on `main` and mirrored to the backup repo. Production (CFD PC) holds O2 **and D18**
  (push `20260614_134609_382`). **No open items remain.**
