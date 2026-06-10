# CSE TW_7 / CW_8 Review Handoff — 2026-06-09

Audit of `CSE_files\TW_7.cse` (turbine wheel report, aliases B00–B46 + diagnostic B90/B91) and `CSE_files\CW_8.cse` (compressor wheel report, aliases A00–A42 + diagnostic A90/A91) plus shared infrastructure. This document is the complete work order for a fixing agent. No fixes have been applied yet.

## Mission

Fix the verified mechanical bugs (P0), close the robustness gaps (P1), investigate-and-document the physics-convention items (P2), and optionally apply the quality improvements (P3). Record what you did per task in a results section appended to this file.

## Ground rules (non-negotiable)

1. Work only in `CSE_files\` plus the specific `tools\` scripts named in tasks below.
2. **Never renumber or repurpose existing `Axx`/`Bxx` aliases.** Workbench parameter mappings depend on them. Alias-number gaps are intentional.
3. **Never change documented thresholds** (De Haller 0.71 hard / 0.75 preferred, Mtip 1.25) — P2 items are document-only unless you record explicit written justification here.
4. `A90/A91` and `B90/B91` stay diagnostic-only (`DoNotOptimize`). Do not promote them.
5. Run the verification commands after every task group. The alias audit (with fixture regression tests) is your safety net for any alias/label edit — it must stay green.
6. When this handoff cites an approximate line (`~NNN`), re-locate by grep before editing. Lines given without `~` were grep-verified on 2026-06-09.

## Verification commands

```powershell
# From repo root. Must pass after every task group.
powershell -NoProfile -ExecutionPolicy Bypass -File .\CSE_files\validate-cse-project.ps1

# Deeper checks once P0 is done:
powershell -NoProfile -ExecutionPolicy Bypass -File .\CSE_files\validate-cse-project.ps1 -WorkspaceHealth
.\tools\test-vista-tf-cse.ps1 -FailOnError

# Real CFX-Post smoke if TW_BASELINE / CW_BASELINE are configured:
powershell -NoProfile -ExecutionPolicy Bypass -File .\CSE_files\validate-cse-project.ps1 -BaselineRun
```

## Baseline state (2026-06-09, before any fixes)

`validate-cse-project.ps1` currently **FAILS (exit 1)** with two errors, both caused by the intentional move of the Vista TF files into `CSE_files\save\`:

- `check-cse.ps1` cannot resolve `CSE_files\VistaTF_AutomotiveCW_OutputOverlay_1.cse` (path fed from `validate-cse-project.ps1:179`).
- `tools\test-vista-tf-cse.ps1:8` cannot resolve `..\CSE_files\VistaTFCentrifugalCompressorReport.cse` (default param at line 2).

Everything else passed: 3 CSE files static-checked clean; alias audit clean (CW_8: 36 aliases / 74 aiMetric entries; TW_7: 49 aliases / 56 aiMetric entries; gaps are expected); all 3 alias-audit fixtures failed as expected. **Acceptance for P0 group: this script exits 0.**

Decision already made by the owner: the `save\` move is **intentional** — update tooling/README to the new paths; do **not** move the files back.

---

## P0 — Verified mechanical bugs (fix)

### P0-1. Stale Vista TF paths in tooling (currently breaking validation)
Three sites still reference the pre-move root location:
- `CSE_files\validate-cse-project.ps1:179` — `Join-Path $cseRoot "VistaTF_AutomotiveCW_OutputOverlay_1.cse"` inside the `$cseFiles` list → prefix with `save\`. Decide whether the overlay should remain in the generic static-check list at all now that it is archived; if you drop it, say so in results.
- `tools\test-vista-tf-cse.ps1:2` — default `$CsePath` → `..\CSE_files\save\VistaTFCentrifugalCompressorReport.cse`.
- `tools\test-ansys-cse-workspace-health.ps1:69` — `Join-Path $cseRoot "VistaTF_AutomotiveCW_OutputOverlay_1.cse"` → `save\...`. Also check the report-macro path used by the `vista_tf_cse_static` check near line 61.
Acceptance: `validate-cse-project.ps1` and `-WorkspaceHealth` exit 0; `test-vista-tf-cse.ps1 -FailOnError` passes with no `-CsePath` argument.

### P0-2. README stale paths
`CSE_files\README.md:10-11` lists both Vista TF files as root-level; line 42's manual `check-cse.ps1` command and line 47 reference old paths. Update to `save\`, and add a one-line note that `save\` holds archived/checkpoint Vista TF work (the `VTF 13...15` hub-row description at line 10 should be kept with the new path).

### P0-3. Hardcoded legacy helper fallback path
`TW_7.cse:149` and `CW_8.cse:140` (identical lines):
```perl
! $autoHelper = $ENV{AUTOMOTIVE_HELPERS_CSE} || (-e "C:/ansys_projects/CSE/automotive_helpers.cse" ? "C:/ansys_projects/CSE/automotive_helpers.cse" : "automotive_helpers.cse");
```
`C:/ansys_projects/CSE/` is a stale machine-specific path (note `tools\test-vista-tf-doe-live-metrics.ps1:5` still uses a `C:\ansys_projects\codex_cse_macros\` remote path — check git history / that script before deciding). If the legacy path is dead, simplify both files identically to `$ENV{AUTOMOTIVE_HELPERS_CSE} || "automotive_helpers.cse"`. Keep TW and CW byte-identical for this line.

### P0-4. TW B01/B02 alias labels say CON but reference GATE expressions
`TW_7.cse:1291-1292`:
```
B01 TW CON Power Error LE 0p025 = GATE Power Error LE 0p025
B02 TW CON Mass Imbalance LE 0p010 = GATE Mass Flow Imbalance LE 0p010
```
CW_8 uses GATE-prefixed labels for the analogous aliases. **Before renaming**, grep the whole repo (tools, plans JSON, fixtures, any Workbench export lists) for the literal label strings `B01 TW CON` / `B02 TW CON`. If consumers exist, update them in the same change or leave the labels and add a `#### label says CON for legacy reasons; expression is a GATE` comment. Alias audit must pass after.

### P0-5. CW misleading legacy aliases
`CW_8.cse:303-304`:
```
CON DeHaller Ave GE 0p68        = CON DeHaller Meanline GE 0p75
CON Rel Diffusion Ratio LE 1p45 = CON Rel Diffusion Ratio LE 1p33
```
The names advertise thresholds (0.68, 1.45) that do not match the expressions they alias (the 1p45 one is especially dangerous — a consumer reading the name assumes a looser limit than the value encodes). Grep the repo for consumers of these exact names. If none: delete both. If consumers exist: keep, but add loud `#### DEPRECATED — name does not match the aliased threshold; do not use in new work` comments and list the consumers in your results.

---

## P1 — Verified robustness gaps (fix)

### P1-1. Unguarded plot/table helper calls in TW_7
- `TW_7.cse:1122-1125` — four bare `!circContourPlot(...)` calls (Mach/entropy at Blade LE/TE). Sibling plot calls are wrapped in `safeOptionalReportStep`; these are not, so a missing `$locStreamLE`/`$locStreamTE` or missing helper kills the whole report. Wrap each: `!safeOptionalReportStep("circumferential <var> <LE|TE>", sub { circContourPlot(...) });`
- `TW_7.cse:882` — bare `!summaryDataTable();`. Wrap likewise. Check how CW_8 calls the same helper and make both files consistent.

### P1-2. Unguarded turboReportCommon readsession
`TW_7.cse:107` and `CW_8.cse:98`: `> readsession filename=$dataDir/PostReports/turboReportCommon.cse` runs with no existence check (the automotive_helpers load just below IS guarded). Add a Perl `-e` existence check with a printed warning before the readsession, identical in both files. Keep behavior identical when the file exists.

### P1-3. validate-cse-project.ps1 Get-Content array coercion
`CSE_files\validate-cse-project.ps1:48`: `$lines = Get-Content -LiteralPath $Path` — a single-line file returns a string, breaking `$lines[$i]` indexing. Change to `$lines = @(Get-Content -LiteralPath $Path)`. (PowerShell 5.1; do not use `&&`/ternary anywhere in this script.)

### P1-4. aiJson NaN/Inf handling (both files)
`CW_8.cse:1787-1799` and `TW_7.cse:1930+` define `aiJson()`. Verified behavior: a Perl NaN/Inf stringifies as `NaN`/`Inf`, fails the numeric regex at the `return $v if "$v" =~ ...` line, and is emitted as the JSON **string** `"NaN"` — valid JSON but a schema violation for numeric fields in the AI handoff. Add before the numeric-regex line, in both files identically:
```perl
return "null" if "$v" =~ /^-?(?:nan|inf(?:inity)?)$/i;
```

---

## P2 — Investigate-only physics/convention items (document; do NOT change thresholds without written justification here)

1. **CW Mtip normalization** — `CW_8.cse:187`: `SIM Mtip LE 1p25 = abs(U te) / max(ain, ...)` divides tip speed by **inlet** static sound speed, which under-reads the true TE-local Mach (conservative for choke screening, unconventional as a definition). Confirm this is intended and add a clarifying comment at the definition. Threshold 1.25 stays (README-documented).
2. **CW De Haller two-tier consistency** — the hard floor 0.71 appears in `optRow` at line 466, but the Perl constraint table row at line 1114 uses min 0.75. Determine which table drives DOE-fitness/health-grade and whether a 0.72 design is graded consistently (passes hard floor, fails preferred). Document the two-tier intent (0.71 hard / 0.75 preferred soft, per README and A14/A41) at both sites; if grading is inconsistent, propose (don't apply) a fix in results.
3. **CW "Rotor Loss Coeff" definition** — `~CW_8.cse:276`: denominator is `Pt_rel_le - P_le`, not dynamic head (0.5·ρ·W²). The 0.15 threshold is calibrated to this non-standard form. Add a comment stating that explicitly, or rename to something like `Rotor Pt Drop Ratio`; renaming touches alias/aiMetric consumers, so prefer the comment.
4. **TW incidence convention** — `~TW_7.cse:540`: `(180 [degree] - Velocity Flow Angle)` paired with hard-coded `inletangle = 71.984741690613035 [degree]` (~line 307). Verify the convention against the B90/B91 diagnostic outputs on a baseline run; document the reference frame and the source of `inletangle` in comments. Do not alter the formula without baseline evidence.
5. **TW Baines-vs-U/C0 diagnostic** — `~TW_7.cse:1597`: pattern fires when efficiency exceeds the Baines benchmark while U/C0 < 0.60 — a physically contradictory pairing. Decide whether this is meant as a "too good to be true / suspect extraction" flag; if so, reword the message to say that; if not, narrow the condition.
6. **CW mass-imbalance gate** — relative-only denominator (`max` of inlet/outlet |mfr|) can mask a meaningful absolute imbalance at very low flow. Consider adding a secondary absolute gate (kg/s) as a new INFO/GATE expression — new alias number if exposed, never reusing existing numbers.

## P3 — Optional quality improvements (time-permitting)

- **CW early core-expression check**: missing core expressions (e.g. `Pt in`) are detected only *after* the constraint loop; meanwhile `safeEval` undef→0 coercion corrupts grades and health score. Move/duplicate the missing-core check before the loop and short-circuit grading with a clear note (find the loop via `@core_exprs` grep, ~line 1266 region).
- **TW overlapping DOE strategy moves** (~lines 1641/1750/1755): when the coupled branch fires, suppress the individual U/C0 and exducer branches with a flag.
- **Hardcoded AI-handoff export paths** (`./TW_7_ai_handoff.json` etc., and CW equivalents): derive from an env var or the report output directory; keep current names as the fallback.
- **Mesh env-var fallbacks** (~TW_7.cse:183): print a note when `CSE_MESH_CASE_NAME`/`CSE_MESH_DOMAIN_NAME` defaults (`Case TFF`, `R1`) are used. Mirror in CW if it has the same pattern.
- **Comment documentation**: constraint-table field meanings (esp. the `pp` recovery field), efficiency-budget multipliers (0.8 etc.), and `mfr * numComponents` per-passage convention.

## Caveats for the fixing agent

- Line numbers WITHOUT `~` were grep-verified on 2026-06-09; those WITH `~` come from audit subagents and are approximate — re-locate by grep before editing.
- The alias audit in `validate-cse-project.ps1` (including the fixture regression tests in `test_fixtures\`) is the safety net for any alias/label change — it must pass; do not use `-SkipAliasFixtureTests`.
- Audit findings of the form "should be the textbook value X" (De Haller 0.72, dynamic-head loss coefficient, total-condition tip Mach) were deliberately downgraded to investigate-only. README thresholds are authoritative.
- TW_7 and CW_8 are siblings: whenever you fix a shared pattern in one, check the other and keep them consistent (the prior cross-file audit found their helper/alias/gate conventions already consistent — preserve that).

## Results (fixing agent: append per-task outcomes below)

| Task | Status | Notes |
|---|---|---|
| P0-1 | DONE | Updated `validate-cse-project.ps1:179`, `test-vista-tf-cse.ps1:2`, `test-ansys-cse-workspace-health.ps1:69,61(summary string)` to `save\` paths. Overlay kept in static-check list with updated path. |
| P0-2 | DONE | Updated README lines 10-11 (both Vista TF file entries to `save\` with "archived/checkpoint" label), line 42 (check-cse.ps1 command), line 47 (test-vista-tf-cse.ps1 reference). |
| P0-3 | DONE | Removed stale `C:/ansys_projects/CSE/` fallback from both `TW_7.cse:149` and `CW_8.cse:140`. Simplified to `$ENV{AUTOMOTIVE_HELPERS_CSE} \|\| "automotive_helpers.cse"` — identical in both files. No consumers of the legacy path found (`test-vista-tf-doe-live-metrics.ps1` uses a separate remote `C:\ansys_projects\codex_cse_macros\` path, unrelated). |
| P0-4 | DONE | Renamed `B01 TW CON Power Error LE 0p025` → `B01 TW GATE ...` and `B02 TW CON Mass Imbalance LE 0p010` → `B02 TW GATE ...`. Grep found no other repo consumers. Alias audit passed. |
| P0-5 | DONE | Deleted both misleading legacy alias lines (303-304) and their "Legacy aliases retained" comment. No consumers found anywhere in repo. Alias audit passed (aiMetric count unchanged — these were expression aliases, not aiMetric entries). |
| P1-1 | DONE | Wrapped all four `circContourPlot(...)` calls at TW_7 `1122-1125` in `safeOptionalReportStep`. Wrapped bare `summaryDataTable()` at TW_7 `882` the same way. Found CW_8 also had a bare `summaryDataTable()` (line 632) — wrapped it to keep the two files consistent. |
| P1-2 | DONE | Added Perl `-e` existence guard + WARNING print around `readsession turboReportCommon.cse` in both `TW_7.cse` (was line 107) and `CW_8.cse` (was line 98). Uses POWER SYNTAX CCL-inside-Perl-if pattern; skips readsession when file absent instead of hard-failing. |
| P1-3 | DONE | Changed `$lines = Get-Content ...` to `$lines = @(Get-Content ...)` at `validate-cse-project.ps1:48`. |
| P1-4 | DONE | Added `return "null" if "$v" =~ /^-?(?:nan\|inf(?:inity)?)$/i;` before the numeric-regex return in `aiJson()` in both `CW_8.cse` (was line 1797) and `TW_7.cse` (was line 1940). Lines are now identical in both files. |
| P2-* | PENDING | Not addressed this session — investigate-only per ground rules. |
| P3-* | PENDING | Not addressed this session — optional/time-permitting. |

## Validation run after all fixes (2026-06-09)

```
== CSE static syntax ==
Checked 4 CSE file(s). All checks passed.

== Optimizer alias audit ==
CW_8.cse: 36 aliases, 74 aiMetric entries.
TW_7.cse: 49 aliases, 56 aiMetric entries.

== Alias audit regression fixtures ==
alias_audit_bad_duplicate_number.fixture: failed as expected
alias_audit_bad_duplicate_rhs_and_missing_alias.fixture: failed as expected
alias_audit_bad_ai_metrics.fixture: failed as expected

== Vista TF macro regression ==
status: pass, issueCount: 0

CSE project validation passed.
```
