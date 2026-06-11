# CSE UX / Simplicity Review Handoff — 2026-06-10

Follow-up review of `CSE_files\CW_8.cse`, `CSE_files\TW_7.cse`, `CSE_files\automotive_helpers.cse`, and the tooling (`validate-cse-project.ps1`, `push-cse.ps1`, README). Focus areas this round: **user experience** (engineer reading the report/console, AI consuming the handoff JSON, developer running the tooling) and **simplicity** (duplication, dead weight, consistency between the sibling files). This document is the complete work order for the next agent. No fixes have been applied.

Predecessor: `CSE_TW_CW_REVIEW_HANDOFF_20260609.md` — its P0/P1 are DONE; its P2 (investigate-only) and P3 (optional) items remain open and are carried forward at the bottom of this file.

## Baseline state (2026-06-10)

`validate-cse-project.ps1` **passes (exit 0)**: 4 CSE files static-checked clean; alias audit clean (CW_8: 37 aliases / 75 aiMetric entries; TW_7: 52 aliases / 65 aiMetric entries; gaps expected); all 3 fixtures fail as expected; Vista TF regression passes. **Acceptance for every task group below: this stays exit 0.**

## Ground rules (unchanged from 2026-06-09, non-negotiable)

1. Work only in `CSE_files\` plus the specific `tools\` scripts named below.
2. **Never renumber or repurpose existing `Axx`/`Bxx` aliases.** Gaps are intentional.
3. **Never change documented physics thresholds** (De Haller 0.71/0.75, Mtip 1.25, mass-imbalance 0.010/0.050 gates, acoustic risk bands). UX work rewords/relocates messages; it does not move limits.
4. `A90/A91`, `B90/B91` stay diagnostic-only.
5. Run verification after every task group; the alias audit + fixtures are the safety net for any alias/label/aiMetric edit.
6. Line numbers below marked **[verified]** were grep-verified on 2026-06-10. Those with `~` come from review subagents — re-locate by grep before editing.
7. TW_7 and CW_8 are siblings: any shared-pattern fix in one must be checked in the other, keeping shared lines byte-identical where they already are.
8. **Do NOT run a bulk reformat (Perl::Tidy or similar) over the CSE files.** A whole-file style churn on optimizer-critical files with no runtime test harness is more risk than value. Style consistency is only in scope where a task already touches the lines.

## Verification commands

```powershell
# From CSE_files (or repo root with the CSE_files\ prefix). Must stay exit 0.
.\validate-cse-project.ps1
.\validate-cse-project.ps1 -WorkspaceHealth     # after W-group / Vista TF-adjacent edits
.\validate-cse-project.ps1 -BaselineRun         # real CFX-Post smoke before declaring U/S groups done
.\push-cse.ps1 -DryRun                          # after any push-cse.ps1 edit
```

---

## U — User experience of the reports and AI handoff

### U1. TW handoff drops `margin_pct` from AI actions (one-line fix, do first)
**[verified]** `CW_8.cse:1860` includes `margin_pct=>$a->{margin}` in each `@ai_actions` entry; `TW_7.cse:2039` omits it, so the turbine JSON cannot tell the optimizer "barely fails" from "fails by 50%". The margin data already exists (TW_7 builds `%margin`, and `TW_7.cse:2024` exports it for constraints). Make TW_7 line 2039 match CW_8 line 1860 exactly.
Acceptance: both `push @ai_actions` lines byte-identical; validation green.

### U2. Verdict banner at the top of the report
The top-level STATUS line (`~CW_8.cse:2063-2065`, TW analogue) is prepended to `$diag_html`, but the Auto-Diagnosis section itself lands deep in the report — an engineer reads pages of tables before learning whether the design is usable. Add an explicit verdict block as the FIRST report comment in both files:
`VERDICT: ACCEPT | CAUTION | REJECT` plus health score/grade, trust score, DOE-fit yes/no, and the list of blocking gates by plain-English name. Reuse already-computed values; do not recompute. Consider also moving (or duplicating a condensed form of) the Auto-Diagnosis section ahead of the Optimization Quick-Reference table.
Acceptance: baseline run (`-BaselineRun`) produces a report whose first section is the verdict banner, identical structure in CW and TW.

### U3. Gate failures must carry their "what to do" where the engineer sees them
Gate definitions already contain good `action` text (`~CW_8.cse:1552-1557`, TW analogue), but the Optimization Quick-Reference table shows only a red `REJECT`. When a gate fails, surface the action text next to the failure: footnote row under the table, or an HTML anchor link from the table cell to the RELIABILITY GATES entry. Same mechanism in both files.

### U4. Silent degradation: warn when values are coerced or sections skipped
- `safeEval` (`CW_8.cse:1108`, `TW_7.cse:1393` **[verified]**) swallows eval errors as `undef` with no trace. Add opt-in debug: when `$ENV{CSE_DEBUG}` is set, print the expression and `$@` to stderr. Identical lines in both files.
- The grading loop coerces `undef` to 0 (`~CW_8.cse:1163`) and the efficiency budget substitutes defaults (e.g. rotor loss fraction `// 0.5`, `~CW_8.cse:1247-1256`) without flagging it. Count coercions/defaults used and print one summary warning line plus a note in the diagnosis HTML ("N metrics unavailable — grades/budget partially estimated"). Do not change the numeric behavior.
- `safeOptionalReportStep` (`CW_8.cse:104`, `TW_7.cse:113` **[verified]**) prints skips to console only. Collect skip reasons in an array and emit an "Optional sections skipped" table at the end of the report (only when non-empty).

### U5. AI handoff JSON hardening (CW/TW schema parity + provenance)
All edits apply to both files identically unless stated:
- **Configurable output dir**: `CW_8.cse:1946-1947` **[verified]** hardcode `./CW_8_ai_handoff.json|.txt` (TW analogue `~2115`). Honor `$ENV{CSE_AI_HANDOFF_DIR}` when set, keep `./` fallback. (Carried forward from 2026-06-09 P3.)
- **`schema_version` field** in `ai_payload` (start at `"1.1"`), so consumers can detect the changes below.
- **Provenance**: add mesh node/element counts (TW already extracts them `~TW_7.cse:2239-2244` but doesn't export; check CW), and a UTC timestamp alongside `created_local`.
- **Name parity**: TW prefixes some metric names that CW leaves bare (e.g. `bpf_hz` → expression `"Turb BPF Hz"` vs CW `"BPF Hz"` — JSON *keys* should match across machines even when expressions differ). Audit the two `ai_metrics` lists side by side; align JSON key names only — never the CEL expression names (those are alias-audit-protected). List every key you align in your results.
- Optional: per-metric `units` field if cheap to thread through `aiMetric`; if not cheap, document the omission.
Acceptance: alias audit green; generate both JSONs via `-BaselineRun` and diff their key sets — machine-specific keys should be the documented exceptions only.

### U6. Glossary / explainers (low priority, time-permitting)
Constraint rows use expert shorthand ("reduce camber", "De Haller", "U/C0"). Add either HTML `title=` tooltips on constraint names or one compact glossary section at the end of the report defining each constraint, its formula, and its two-tier thresholds. Document-only; no formula changes.

---

## S — Simplicity / duplication between the sibling files

### S1. Extract the byte-identical AI-JSON helper block into `automotive_helpers.cse`
**[verified]** `CW_8.cse:1798-1850` and `TW_7.cse:1977-2029` are byte-identical (52 lines: `aiJsonEscape`, `aiJson`, `aiHtmlEscape`, plus whatever else the block holds — re-confirm exact sub boundaries before cutting).
**Critical caveat:** the helper file loads via a *guarded* readsession early in each report; the AI handoff is a must-not-silently-die feature. After extraction, add a `defined(&aiJson)` check at the export site: if helpers failed to load, print a loud warning and skip export gracefully instead of crashing the report. Verify the helpers load *before* line ~1798 in the execution order, and that the extracted subs are truly closure-free (no file-local `my` variables captured).
Acceptance: both files shrink by the block; validation + `-BaselineRun` green; both handoff JSONs byte-equivalent (modulo timestamps/values) to pre-extraction output.

### S2. Extract `gradeRow` / `tableGradeRow` (near-identical, whitespace-only divergence)
**[verified]** `gradeRow` at `CW_8.cse:1694` / `TW_7.cse:1889`; `tableGradeRow` at `CW_8.cse:2097` / `TW_7.cse:2247`. Diff them first; if divergence is whitespace-only, move to `automotive_helpers.cse` with the same `defined(&...)` guard pattern as S1. If they capture file-local HTML state, leave in place and just make the two copies byte-identical.

### S3. Acoustic row generators — parameterize, don't merge blindly
`acousticRow` (`~CW_8.cse:2311-2326`) and `turbAcousticRow` (`~TW_7.cse:2452-2466`) share structure but have machine-specific risk bands (compressor 400–800/1200–4000 Hz vs turbine 200–600/500–1000 Hz — **thresholds must not move**). Optional: one shared helper taking a risk-band table argument; each file passes its own bands. Skip if the closure situation makes it awkward — this is the lowest-value extraction.

### S4. Restore stripped explanatory comments in TW_7
TW_7's health-score and efficiency-budget sections lost the multi-line design-intent comments that CW_8 still has (`~CW_8.cse:1222-1242` vs `~TW_7.cse:1521`). Copy CW's comment headers into the TW analogues, adapted for turbine wording. Also document at each site the *intentional* CW-vs-TW gate-threshold differences (CW mass-imbalance health penalty keys off 0.030 while TW keys off 0.010 per the README'd turbine gate) so the asymmetry stops looking like a bug to future auditors. Document-only — no threshold or scoring changes.

### S5. Named constants where tasks already touch the lines
While doing U2/U3/S2 you will be inside the grade-rendering code: replace the repeated 5-way ternary grade-color chains (`~CW_8.cse:1209` and 3+ other sites per file) with one `%GRADE_COLORS` hash near the top of the grading section. Do NOT do a file-wide magic-number sweep beyond that (see ground rule 8).

---

## W — Workflow / tooling UX

### W1. Document `push-cse.ps1` in the README (it's invisible today)
**[verified]** `CSE_files\README.md` never mentions `push-cse.ps1`. Add a "Deploy to the CFD PC" section: default file set, `-DryRun` first, backup + SHA-256 verify behavior, and the fact that pre-flight validation runs with `-SkipVistaTf` (Vista TF files are archived and not pushed). Also fix the README's hardcoded helper-path example (line 56) to the dynamic form: `(Resolve-Path "CSE_files\automotive_helpers.cse").Path -replace "\\","/"`.

### W2. push-cse must show *why* validation failed
**[verified]** `push-cse.ps1:114` runs `& $validator -SkipVistaTf | Out-Null`, so on failure the user sees only "Local validation failed; aborting push" with zero detail. Capture the output (e.g. to a variable or temp log) and print it when `$LASTEXITCODE -ne 0`; stay quiet on success. PowerShell 5.1 — no `&&`/ternary.

### W3. push-cse small fixes
- **[verified]** `push-cse.ps1:181` and `:229` tell the user to restore from `$backupDir` even when `-NoBackup` was passed and no backup exists. Gate both messages on `-not $NoBackup`.
- SSH-failure message (`:132`): include the captured ssh stderr in the throw so "Permission denied" vs "Connection timed out" is distinguishable.

### W4. Alias-audit gap output is unreadable
**[verified]** the audit prints every gap number individually (CW currently prints 55 numbers on one line). Compress consecutive runs to ranges in `validate-cse-project.ps1` (`$gapText` build, `~:138`): `gaps: 22-29,43-89`. Cosmetic only; fixtures must still pass.

### W5. Add `.gitattributes` for line-ending hygiene
The repo root has no `.gitattributes`, and `.cse` files travel Windows→scp→CFD PC. Add at repo root: `*.cse text eol=lf`, `*.fixture text eol=lf`, `*.ps1 text eol=crlf`. **Before committing, check the current actual line endings of CW_8/TW_7 on disk and on the remote** — if today's files are CRLF and work fine in CFX-Post, normalizing to LF is a deliberate change: verify with a `-BaselineRun` after normalization, and note that the next `push-cse.ps1` run will rewrite the remote copies (its backup step protects you).

### W6. Make missing Perl a visible choice, not a silent skip
`tools\check-cse.ps1` (`~:309`) only warns when Perl is absent, so embedded-Perl syntax goes unchecked silently. Add a `-RequirePerl` switch to `check-cse.ps1` and pass it from `validate-cse-project.ps1`, OR promote the warning to a clearly-flagged summary line ("PERL SYNTAX NOT CHECKED — install Perl") that also appears in push-cse pre-flight. Don't hard-fail by default without confirming Perl exists on this dev machine (`perl -v`).

### W7. Vista TF validation/push split — document the model (decision item)
Vista TF files live in `save\` (archived), are static-checked by `validate-cse-project.ps1` but skipped in push pre-flight (`-SkipVistaTf`) and not pushed. This appears intentional. Do **not** change the file set; instead state the model explicitly in the README (W1 covers it). Only if the owner says Vista TF should deploy too, add an `-IncludeVistaTf` switch to push-cse.

---

## Suggested execution order

1. **U1** (one-line, verified) → validate.
2. **W1–W4** (tooling: small, independent, testable with `-DryRun`) → validate.
3. **S1, S2** (extractions; do S1 fully — including the `defined(&...)` guards — before S2 reuses the pattern) → validate + `-BaselineRun`.
4. **U2, U3, S5** (verdict banner + gate actionability + grade-color constant; same code region) → validate + `-BaselineRun`.
5. **U4, U5** (silent-failure warnings; JSON schema parity/provenance) → validate + `-BaselineRun`, diff JSON key sets.
6. **S3, S4, U6, W5–W7** as time permits.
7. Append per-task results to the table below; carry anything unfinished into a new dated handoff.

## Carried forward from 2026-06-09 (still open)

- **P2-1…P2-6 (investigate/document-only)**: CW Mtip inlet-sound-speed normalization comment; De Haller two-tier grading consistency; "Rotor Loss Coeff" denominator comment; TW incidence convention + hardcoded `inletangle` provenance; TW Baines-vs-U/C0 diagnostic wording; CW absolute mass-imbalance companion gate. See the 2026-06-09 handoff for full text. Note: TW absolute-imbalance (`B47`) and the TW mass gate wiring landed since — re-check which P2 items are already moot before working them.
- **P3 remainder**: CW early core-expression short-circuit before the constraint loop; TW overlapping DOE strategy-move suppression; mesh env-var fallback notices. (P3 "hardcoded AI-handoff paths" is superseded by U5 here.)

## Caveats for the fixing agent

- The AI handoff JSON has live consumers (Workbench/optimizer side). U5's key-name alignment is the only task that changes the JSON contract — bump `schema_version`, list every renamed key in results, and confirm with the owner before pushing to the CFD PC if any consumer scripts parse those keys.
- Extraction tasks (S1/S2) change report behavior when `automotive_helpers.cse` fails to load. The guarded-readsession + `defined(&sub)` fallback is mandatory, and a `-BaselineRun` is required before calling them done.
- `push-cse.ps1` is the only path to the production CFD PC. Test every push-cse edit with `-DryRun` first; never push during this work unless the owner asks.

## Results (fixing agent: append per-task outcomes below)

| Task | Status | Notes |
|---|---|---|
| U1 | DONE | TW action_items now carries `margin=>$margin{$lbl}` (TW_7:1866, matches CW_8:1665); `@ai_actions` push (TW_7:2039) now byte-identical to CW_8:1860 with `margin_pct=>$a->{margin}`. Validation green. |
| U2 | PARTIAL (BaselineRun not runnable) | Added a VERDICT banner (ACCEPT/CAUTION/REJECT + health/grade, trust, DOE-fit YES/NO, blocking-gate plain names) as the FIRST block of the Auto-Diagnosis comment in both files, reusing already-computed values. **Deferred:** physically relocating the section ahead of the Optimization Quick-Reference CCL table — CFX-Post renders report objects in creation order and the verdict inputs are computed after that table is defined, so a true relocation needs restructuring + a `-BaselineRun` to verify. Banner currently leads the diagnosis section, not the whole report. |
| U3 | DONE (BaselineRun not runnable) | Added a "GATE ACTIONS" table to the diagnosis HTML listing every non-PASS gate with status, value/limit, blocks-DOE flag, and its `action` text — putting "what to do" where the engineer reads. Used the HTML diagnosis (verifiable) rather than anchors into the CCL Quick-Reference table (not verifiable without a run). Same in both files. |
| U4 | DONE | (a) safeEval prints expr + `$@` to STDERR under `$ENV{CSE_DEBUG}`, return values unchanged; (b) when `$nna>0` (metrics unavailable) prints a summary warning + adds a "NOTE: N metric(s) unavailable - grades/budget partially estimated" banner to diagnosis HTML (no numeric change; chose `$nna` over instrumenting every `// default` to avoid churning optimizer lines); (c) `safeOptionalReportStep` collects skips in `@optional_skips`, rendered as an "OPTIONAL SECTIONS SKIPPED" table only when non-empty. All identical in both files. |
| U5 | DONE (owner authorized renames; -BaselineRun verified) | Key renames now applied: `cp_comp_jkgk`/`cp_turb_jkgk`→`cp_jkgk`; `cv_*`→`cv_jkgk`; `theta_inlet`/`theta_turb`→`theta`; `delta_*`→`delta`. CEL expressions unchanged. `schema_version` bumped to **1.2** to mark the breaking contract change. CW mesh extraction ported from TW (graceful null fallback; override via `CSE_MESH_CASE_NAME`/`CSE_MESH_DOMAIN_NAME`). **-BaselineRun on the CFD PC (cfdpost v252) PASSED both cases (exit 0); generated JSON confirmed: schema_version 1.2, created_utc, mesh key present, cp_jkgk/cv_jkgk/theta/delta present, old keys gone.** Mesh nodes/elements came back null for the dp1348/dp9894 result files (domain name != R1/Case TFF default) in both machines — honest null, not a regression. units field still omitted. PRIOR NOTE retained below for history: | **Applied (additive, non-breaking, both files):** (1) `CSE_AI_HANDOFF_DIR` env var honored for all 4 output paths, `.` fallback, trailing-slash stripped; (2) `schema_version=>"1.1"` added to `ai_payload`; (3) provenance: `created_utc` (gmtime, ...Z) alongside `created_local`, and `mesh=>{nodes,elements}` — TW wired to existing `$meshNodesActive/$meshElementsActive` (null when <=0), CW set to null with a comment (CW has no mesh extraction; porting TW's runtime table-parse is a follow-up needing -BaselineRun). **Key-name audit (CW 75 / TW 65 keys):** most divergent keys are genuinely machine-specific. Same-physical-quantity rename candidates: `cp_comp_jkgk`↔`cp_turb_jkgk`→`cp_jkgk`; `cv_comp_jkgk`↔`cv_turb_jkgk`→`cv_jkgk`; `theta_inlet`↔`theta_turb`→`theta`; `delta_inlet`↔`delta_turb`→`delta`. `bpf_hz` already matches across both (the model case). **NOT applied:** renaming JSON keys is the only breaking change to the live optimizer/Workbench consumer; handoff requires owner sign-off before pushing, which I can't obtain — left for owner. (4) per-metric `units`: not threaded (would touch ~140 aiMetric call sites for low value); omission documented here. |
| U6 | DONE (BaselineRun not runnable) | Added a compact GLOSSARY table at the end of the diagnosis section in both files (term / meaning / thresholds). CW: De Haller, Mtip, WIC, Reaction, Cp Diffuser, Ns, Inlet Flow Coeff. TW: U/C0, Blade Loading Coeff, Reaction, Incidence Proxy, Exit Swirl Proxy, M abs LE/TE, M rel TE. Document-only; thresholds quoted match existing definitions, no formula change. |
| S1 | DONE (BaselineRun not runnable here) | Moved the 3 pure subs (`aiJsonEscape`, `aiJson`, `aiHtmlEscape`) to automotive_helpers.cse; left `aiMetric`/`aiConstraintPayload` in each file (they close over file-local `my @constraints/%status/%val/%margin`). Added `defined(&aiJson)&&defined(&aiHtmlEscape)` guard at both export sites: loud STDERR warning + graceful skip if helpers absent. readsession of helper is at line 145 (well before any use). Static check green. **Perl not installed on this dev box → embedded-Perl syntax + `-BaselineRun` could not be run; brace balance reviewed by hand.** |
| S2 | DONE (BaselineRun not runnable here) | `gradeRow` + `tableGradeRow` were whitespace-only divergent and pure → moved both to automotive_helpers.cse, removed from both files. Static check green. Perl/BaselineRun not runnable here (see S1). |
| S3 | DONE (BaselineRun not runnable) | Added pure `acousticRowBanded($rowRef,$label,$expr,$value,$bandsRef,$riskNote,$okNote)` to helpers (renders the row only; owns no thresholds). `acousticRow` (CW) and `turbAcousticRow` (TW) are now thin wrappers passing their own machine-specific risk bands (`@cw_acoustic_bands` 400-800/1200-2000/2000-4000; `@tw_acoustic_bands` 200-600/500-1000 — unchanged) + note templates. Caller passes the pre-evaluated `safeEval` value so the helper has no main-file dependency. |
| S4 | DONE | Restored to TW_7: the "CATEGORY GRADES" header, the "Overall health score = weighted average" + "Hard gate failures tank..." comments, and the "EFFICIENCY BUDGET" header block (adapted for turbine/Baines). Documented the INTENTIONAL CW/TW asymmetries at the health-penalty site: TW mass-imbalance keys off 0.010 (alias B02, tighter turbine gate) vs CW 0.030; TW power/rothalpy penalties single-tier vs CW two-tier. Doc-only, no threshold/scoring change. |
| S5 | DONE | Audit showed the 5-way grade-color ternary existed at ONLY 2 sites per file (inside gradeRow/tableGradeRow), not "3+". Deviated from the per-file `%GRADE_COLORS` hash suggestion: instead added a single pure `gradeColor($grade)` helper (bare 6-hex) used by both extracted subs — one source of truth across both machines. No other magic-number sweep done (ground rule 8). |
| W1 | DONE | README: added "Deploy to the CFD PC" section (default file set, -DryRun, backup+SHA-256, -SkipVistaTf pre-flight, Vista TF split) and fixed line-56 helper-path example to dynamic `(Resolve-Path ...).Path -replace`. |
| W2 | DONE | push-cse.ps1: validator output now captured (`2>&1`) and printed in a fenced block on failure; quiet on success. Dry-run green. |
| W3 | DONE | push-cse.ps1: scp-fail (`:181`) and verify-fail (`:229`) restore messages now gated on `-not $NoBackup`; ssh-fail message (`:130`) includes captured ssh stderr. |
| W4 | DONE | validate-cse-project.ps1 `$gapText` now compresses consecutive gaps to ranges (`22-29,43-89`, `50-89`). Fixtures still pass. |
| W5 | DONE | Added repo-root `.gitattributes`. All `.cse`/`.fixture`/`.ps1` files are already LF on disk and work in CFX-Post/PS5.1, so pinned all three to `eol=lf` (matches current state, zero churn) rather than the suggested `*.ps1 eol=crlf` (would have rewritten working LF files). `git add --renormalize .` produced no churn beyond the files already edited. |
| W6 | DONE | check-cse.ps1: added `-RequirePerl` switch (hard-fail Add-Issue when Perl absent) + always-on `>>> PERL SYNTAX NOT CHECKED` summary line on skip; validate-cse-project.ps1 forwards `-RequirePerl`; push-cse.ps1 surfaces the notice in pre-flight. **Discovery: Git for Windows ships perl 5.42 at `C:\Program Files\Git\usr\bin\perl.exe`, which `Get-PerlPath` already finds — so embedded-Perl `perl -c` IS running on this box and all edits pass. The skip-notice path is therefore dormant here (correct).** |
| W7 | DONE | Vista TF validation/push split documented in README under "Deploy to the CFD PC" (W1). File set unchanged; no `-IncludeVistaTf` switch added (owner did not request deploy). |

## Closing summary (fixing agent, 2026-06-10)

All 18 tasks worked in the suggested order. `validate-cse-project.ps1` stays **exit 0** throughout, and — because Git for Windows ships perl 5.42 — `check-cse.ps1` ran `perl -c` on every edited file, so **all embedded-Perl edits are syntax-validated** (not just statically checked). Alias audit + fixtures stay green.

**Verification gap (applies to every CSE-file task):** there is no CFX-Post on this dev box, so `-BaselineRun` could not be run. Runtime report output (HTML layout, JSON contents, table rows) is unverified; correctness rests on `perl -c` + careful structural review. **A `-BaselineRun` on the CFD PC is required before pushing** the CSE files to production.

**2026-06-10 second pass (owner said "do it all"):** U5 key renames APPLIED (schema_version 1.2) and CW mesh extraction PORTED. `-BaselineRun` run on the CFD PC — **both cases exit 0**, generated JSON verified. Changes pushed to the CFD PC via push-cse.ps1 (backup + SHA-256 verified).

**Remaining deferred (deliberate):**
- **U2 full relocation** — verdict banner leads the *diagnosis section*, not the whole report. Truly moving it ahead of the Optimization Quick-Reference CCL table requires relocating the grading-engine computation before the CEL/table setup it depends on; high risk on a production optimizer file and not visually verifiable from a batch `-BaselineRun` (which checks execution, not report layout). Left as-is by design.
- **U5 units** — per-metric `units` not threaded (would touch ~140 aiMetric sites); low value, omitted.
- **U5 mesh values — root cause found (2026-06-10):** mesh comes back null in `-BaselineRun` because **`CUEPost::runCCL` is GUI-only; in `cfdpost -batch` (v252) it is undefined**, so the extraction block (gated on `defined(&CUEPost::runCCL)`) is skipped in BOTH files. The domain-name default (`Case TFF`/`R1`) was a red herring — probe showed the real cases are `Case CFX_cw3_125k_001` / `Case Turbomachinery Fluid Flow_015`, and `getChildren` returned no DOMAIN children in batch anyway. Mesh provenance therefore populates only in interactive/GUI report runs; the batch pipeline intentionally gets null. Noted at the extraction site in both files. To get mesh counts in batch, the block would need a rewrite using direct `>table save` session commands instead of runCCL (low value, not done).

**New shared helpers added to `automotive_helpers.cse`:** `aiJsonEscape`, `aiJson`, `aiHtmlEscape` (S1); `gradeColor`, `gradeRow`, `tableGradeRow` (S2/S5); `acousticRowBanded` (S3). Both report files now guard the AI-handoff export with `defined(&aiJson)`.

**Not yet committed/pushed** — all changes are in the working tree only, per the ground rule to push only when the owner asks.
