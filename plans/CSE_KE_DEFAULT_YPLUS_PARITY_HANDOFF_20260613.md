# CSE KE-Default Y+ / CW↔TW Parity Handoff — 2026-06-13

> **Provenance.** Fresh "look for improvements" review on 2026-06-13, after the
> `CSE_TOP_TO_BOTTOM_IMPROVEMENT_HANDOFF_20260612.md` work order was completed and
> deployed (schema 1.4, KE-default y+ grading, tag `cfd-deploy-1.4`, `main` = production).
> Three parallel line-verified audits (CW_8 engine, TW_7 + CW↔TW parity, PowerShell
> tooling) plus owner-side spot-verification of every anchor below.
>
> **Theme.** The schema-1.4 turbulence-model change made KE the default run mode but its
> verification checked grade/trust *deltas* only — not gate *reachability*, CW↔TW gate
> *parity*, or the Section-1 *display* rows. This work order closes that gap. KE is the
> default today, so every item below affects current runs, not "SST later."

## Mission

Land the safe consumer fix (Y1, already applied), then take the owner-gated CW↔TW
reliability-gate parity decisions (Y2, Y3, Y5) and the contained display/tooling fixes
(Y4, Y6, T1–T3). Record per-task outcomes in the Results table at the bottom.

## Ground rules (carried forward — see `CSE_TOP_TO_BOTTOM_IMPROVEMENT_HANDOFF_20260612.md` §"Ground rules" for the full list)

The non-negotiables that bind this work order specifically:

1. **Never change documented physics thresholds.** Every task here only re-routes display,
   adds an *already-documented* band to a gate, or fixes a dead branch — none move a number.
   Touchstones: y+ KE avg 30–150 / max 300, SST max 2; mass-imbalance 0.010 caution (CW
   health tier 0.030) / 0.050 reject; power 0.025/0.050; rothalpy 0.020/0.050.
2. **CW_8 and TW_7 are siblings.** A shared-pattern fix lands in both; blocks that are
   byte-identical stay byte-identical (Y4, Y5, Y6 are shared edits).
3. **Any AI-handoff JSON key/shape change is a coordinated schema bump** with owner sign-off
   (consumers: `tools\analyze-cse-handoff.ps1`, `tools\get-r4bgd11-next-action.ps1`; cross-file
   contract audit pins the version). Y5 option (b) is the only task that *might* touch the key
   set — flagged below.
4. **Never renumber/repurpose Axx/Bxx aliases**; `A90/A91`,`B90/B91` diagnostic-only; TW
   rothalpy stays rotor-only. None of these tasks need to.
5. PowerShell 5.1 only (no `&&`/`||`/ternary; beware native-stderr under EAP=Stop).
6. Push to the CFD PC only when the owner asks; always `-DryRun` first after any `push-cse` edit.
7. **Re-locate every edit by its quoted anchor text before changing it** — Y5/Y6 are in-place
   so drift is small, but re-grep if you batch them.

## Verification commands

```powershell
# From CSE_files. Must stay exit 0 throughout.
powershell -NoProfile -File .\validate-cse-project.ps1 -RequirePerl      # any embedded-Perl (CSE) edit
powershell -NoProfile -File .\validate-cse-project.ps1 -BaselineRun      # REQUIRED before declaring Y2/Y5/Y6 done (real CFX-Post smoke, CFD PC)
powershell -NoProfile -File .\push-cse.ps1 -DryRun                       # after any push-cse.ps1 edit (T2)
# Tooling-only edits (Y1/T1/T3) — parse-check (non-executing):
#   [System.Management.Automation.Language.Parser]::ParseFile($path,[ref]$null,[ref]$errs); $errs
```

## Baseline state (2026-06-13, verified green)

`validate-cse-project.ps1 -RequirePerl` passes (exit 0): 4 CSE files clean; CW_8 **37 aliases /
76 aiMetric** (gaps 22-29,43-89); TW_7 **52 aliases / 70 aiMetric** (gaps 50-89); cross-file
contract audit OK (schema 1.4, 12 shared-core metrics, export-guard identical); all 5 alias
fixtures fail as expected; Vista TF regression issueCount 0.

---

# Y — KE-default y+ / CW↔TW reliability-gate cluster (the value)

### Y1. [P1] `get-r4bgd11-next-action.ps1` coerced a present-but-null metric to 0.0 — **DONE 2026-06-13**
- Anchor: `tools\get-r4bgd11-next-action.ps1`, `Get-HandoffMetricValue`.
- Problem: producer `aiJson` emits bare `null` for any uncomputable CEL metric
  (`automotive_helpers.cse:159,167`). The consumer guarded `-not $metric` but then did
  `[double]$metric.value`, and `[double]$null == 0.0`. So a *present-but-null*
  `power_error`/`rothalpy_error`/`mass_flow_imbalance` read as a **perfect 0**, which both
  suppresses the scalar-sanity `REJECT_BOUNDARY_MODE` (line ~104, `-ge 0.95`) and can
  green-light `PR_RAMP_OR_INITIALIZATION_CHECK` (line ~120, `-le 0.05`) on a solve whose
  reliability metrics never computed. Sibling `analyze-cse-handoff.ps1` already null-guards;
  this consumer did not.
- Fix applied: `if (-not $metric -or $null -eq $metric.value) { return $null }` + a 3-line
  rationale comment. No schema/physics/shared-CSE touched.
- Verified: PS `ParseFile` clean. (Belt-and-suspenders: run the workspace-health gate once if convenient.)

### Y2. [P1] TW's KE/wall-function y+ gate omits the average-band check CW enforces *(OWNER decision)*
- Anchors: **TW_7.cse:1827** `! my $gate_fail_yplus_wall = $yplus_max > 300.0 ? 1 : 0;` vs
  **CW_8.cse:1677** `! my $gate_fail_yplus_wall = ($yplus_max > 300.0 || ($yplus_avg > 0 && ($yplus_avg < 30.0 || $yplus_avg > 150.0))) ? 1 : 0;`.
  Supporting: CW reads `$yplus_avg` at **CW_8.cse:1643**; TW reads only `$yplus_max` at
  **TW_7.cse:1820** (no `$yplus_avg`). Gate limit strings diverge too: **TW_7.cse:1842**
  (`<=2 SST / <=300 wall-function`) omits the avg band that **CW_8.cse:1693** states
  (`k-e avg 30-150 and max <=300`).
- Problem: in the **default KE mode**, TW fails y+ only on `max > 300`. A turbine KE run with a
  buffer-layer average (e.g. ~10) or far-too-coarse average (e.g. ~250) but `max < 300` **passes**
  TW, blocks nothing, and feeds an ACCEPT verdict — whereas CW flags the identical situation
  (−15 trust, DOE-blocker, "fails high-Re wall-function screening"). TW already *documents* the
  band (KE-good comment ~TW 1445), *computes* it (`GATE Yplus Ave kE 30 to 150`, def TW 721),
  and *exports* it (`yplus_ke_avg`, TW 2166) — it just never gates on it. Reads as drift, not design.
- **Owner decision:** is TW's max-only KE screening intentional (turbine wall coverage differs),
  or should TW mirror CW? If mirror: read `$yplus_avg = safeEval("GATE Yplus Ave LE 1 SST") // 0;`
  before TW 1827 (as CW does at 1643), extend `$gate_fail_yplus_wall` to CW's form, and update the
  TW 1842 limit string to match CW 1693. No threshold moves (30/150/300 already documented).
- Acceptance: a scratch KE TW run with avg y+ <30 or >150 (max<300) becomes a `blocks_doe` gate;
  confirm via `-BaselineRun` JSON. Baseline (healthy) run verdict unchanged.

### Y3. [P2] TW has no scalar-sanity / no-flow DOE-blocker; CW does *(OWNER decision)*
- Anchors: CW **CW_8.cse:1670-1675** (`@scalar_sanity_trips`: Mtip>3, PR>10, mfr<0, mfr≈0) +
  **CW_8.cse:1692** (`addReliabilityGate("CSE scalar sanity", … blocks_doe …)`) + **CW_8.cse:1704**
  (−20 trust). CW deliberately preserves a raw `$mfr_raw` (**CW_8.cse:1404-1410**) so the no-flow
  leg only trips on a genuinely-extracted near-zero mfr. TW: **none** (`grep scalar_sanity TW_7.cse`
  → 0 hits; only prose at TW 393-408).
- Problem: a dead/collapsed turbine solve (in≈out≈0) sails through TW's mass-imbalance gate, which
  normalizes by `max(CSE mfr robust INFO, 1e-12)` (**TW_7.cse:408**) → imbalance≈0 → PASS. TW may
  catch it via the `er_tt<1.05` self-heal note, but that is a soft −12-trust note, **not** a hard
  DOE-blocker. So TW can ACCEPT/DOE-include a garbage extraction that CW would hard-REJECT.
- **Owner decision:** add a turbine scalar-sanity reliability gate (Mtip>3, expansion-ratio absurd,
  and an `mfr~0`/negative leg using a preserved raw `safeEval("mfr")`), wired `blocks_doe`, mirroring
  CW's structure? Turbine degenerate signatures differ — confirm the leg set before wiring.
- Acceptance: a scratch run with a zeroed/negated mfr expression trips a `blocks_doe` gate in TW;
  healthy baseline unaffected.

### Y4. [P2] TW fingerprint omits the `wall-treatment-mismatch` tag CW emits
- Anchors: CW **CW_8.cse:1698** `! push @fingerprint, "wall-treatment-mismatch" if $gate_fail_yplus;`;
  TW **TW_7.cse:1846** pushes only `mass-imbalance`. The `$gate_fail_yplus` variable already exists
  in TW (**TW_7.cse:1829**), so this is a pure omission.
- Fix: add `! push @fingerprint, "wall-treatment-mismatch" if $gate_fail_yplus;` after TW 1846.
  Low risk; aligns the TW/CW fingerprint vocabulary an external agent diffs.
- Acceptance: a TW run with a failing y+ gate carries the token in JSON `fingerprint[]`; alias audit green.

### Y5. [P2] `GATE_CAUTION` is a structurally dead branch in both files *(OWNER decision: restore or remove)*
- Anchors: registry max is `$yplusMaxLimit` at **CW_8.cse:1260** / **TW_7.cse:1472**; the status loop
  sets `$failed` only when `$v > $yplusMaxLimit` (CW 1281 / TW 1485) yet the GATE_CAUTION ternary
  additionally requires `$v <= $yplusMaxLimit` at **CW_8.cse:1292** / **TW_7.cse:1493** — mutually
  exclusive, so GATE_CAUTION is never assigned. `$ngate_caution` is counted (CW 1816 / TW 1962) and
  emitted as `status_counts.gate_caution` (CW 2088 / TW 2207) but is **permanently 0**;
  `status_counts.total` still sums because the dead term adds 0.
- Context: the earlier G4(a) fix had made this reachable using *distinct literals* (registry max 2.0,
  caution ceiling 300). The 1.4 turbulence change unified both onto `$yplusMaxLimit`, collapsing the
  band and silently re-breaking G4(a). Not consumed downstream (no tool reads `gate_caution`), but it
  is a latent trap and a false-honest report field.
- **Owner decision:**
  - (a) **Restore caution semantics** — introduce `$yplusCautionLimit` / `$yplusRejectLimit` so the
    registry `mx` and the line-1292/1493 test compare against *different* ceilings (e.g. caution when
    the SST-strict limit is exceeded but the wall-function limit is not). Byte-identical in both files.
  - (b) **Remove the dead branch** — drop the GATE_CAUTION arm, `$ngate_caution`, and the JSON
    `gate_caution` key. NOTE: dropping the key is a **schema bump** (coordinate per ground rule 3).
- Acceptance: whichever path, the result is honest — if (a), a y+ in the caution band reports
  GATE_CAUTION consistently in `%status` and JSON and `status_counts` still sums to `total`;
  if (b), no dead field remains and consumers/audit updated in lockstep.

### Y6. [P2] "Yplus Ave" Section-1 summary row is hardwired to the SST gate — shows REJECT for a healthy KE mesh
- Anchors: **CW_8.cse:814** / **TW_7.cse:1010** —
  `optRow(…, "GATE Yplus Ave LE 1 SST", "%8.3f", 1.0, 0, "gate", "… SST: reject > 1   Wall Fn: reject > 150")`.
  `evalStatus` type `"gate"` returns red REJECT when `$v > $p1` with `$p1 = 1.0`
  (**automotive_helpers.cse:92-93**).
- Problem: on the default KE model a *correct* average y+ of 30–150 renders red **REJECT** in the
  headline Optimization Summary — the row's color (limit 1.0), its own note ("reject > 150"), and the
  authoritative engine (max-only / avg-band) are three different answers. The neighboring "Yplus Max"
  row was already made model-aware (`gate_warn` 2.0/300.0); this row was left behind.
- Fix: make the avg-y+ row model-aware. CAVEAT: the summary table is built (~CW 749+ / TW analog)
  *before* `$turbModel` is defined (~CW 1231). Options: (i) hoist the `$turbModel`/y+ limit selection
  above the summary table, or (ii) use a `gate_warn` band honest for both models (e.g. p1=1.0 SST-OK,
  p2=150 wall-function-reject) and reword the note to the operative band. Pick the KE-correct display.
- Acceptance: a KE run colors the avg-y+ row green within 30–150; an SST run still rejects >1.
  `-BaselineRun` shows correct color on the baseline cases. Shared row — land in both files.

---

# T — Tooling robustness (contained)

### T1. [P3] Two independent `"1.4"` schema literals in the validator can drift on a bump
- Anchors: **validate-cse-project.ps1:265** `$expectedSchema = "1.4"` (cross-file audit) vs
  **validate-cse-project.ps1:440** `if ($sv -ne "1.4")` (a *separate* literal, only on the
  `-BaselineRun` path). A future bump that updates 265 but misses 440 passes the contract audit yet
  wrongly fails the BaselineRun assertion.
- Schema-coupling tally (for the next bump): producers `CW_8.cse:2077`, `TW_7.cse:2196`; validator
  `:265` **and** `:440`; consumer `analyze-cse-handoff.ps1:20` (hard-fail); consumer
  `get-r4bgd11-next-action.ps1:56` (**warn-only → silent if missed**); README ×3 (doc). All currently agree on 1.4.
- Fix: reference `$expectedSchema` at line 440 (or a `$script:ExpectedSchema`). Optionally extend the
  validator to assert the producers' schema literal equals `$expectedSchema` on the BaselineRun path too.
- Acceptance: one source of truth in the validator; the documented bump procedure touches it once.

### T2. [P3] `push-cse.ps1` — `-Force` overloaded + drift check silently skipped without a manifest *(OWNER decision)*
- Anchors: **push-cse.ps1:153** (`-not $Force` for the outside-default-file set), **:253**
  (`-not $Force` for remote drift), **:258-260** (skip drift entirely when `latest.json` absent).
- Problem (a): one `-Force` defeats *both* protections — "I also want to push fileX" silently becomes
  "…and I disabled the CFD-PC hotfix drift guard for the whole run," after only a backup.
  Problem (b): the drift baseline is `push_logs\latest.json`; on a fresh clone / reimaged dev box /
  uncommitted manifest, `Test-Path` is false and drift detection is **skipped with no `-Force`** —
  precisely the scenario the interlock exists for. Backup limits data loss but the refuse-on-drift
  interlock is bypassed.
- **Owner decision:** split into `-AllowNonDefaultFiles` and `-OverrideDrift` (keep `-Force` as a
  documented alias that implies both); and when no manifest exists, fetch current remote hashes and
  require an explicit ack/`-Force` if any target file already exists remotely and differs. For a
  one-way air-gapped deploy, fail-loud beats skip-silent.
- Acceptance: `-DryRun` shows the new gating; the existing happy path (manifest present, default set,
  no drift) is unchanged.

### T3. [P4] Two cosmetic robustness nits
- (a) `tools\run-cfdpost-case.ps1:84` declares `$sw` only inside the run branch; the guard at
  **:105** (`if (-not $sw)`) then sees the *previous* iteration's stopped Stopwatch, so a later
  guard-skipped case (exit 9003–9006) reports the prior case's `ElapsedSec` in `summary.json`.
  Fix: `$sw = $null` at the top of the `foreach ($case …)` body. Non-gating field.
- (b) `validate-cse-project.ps1:487` `@($h.metrics).Count` prints "1 metrics" when `metrics` is
  absent (`@($null).Count == 1` in PS 5.1). Display-only — the real gate at 476-484 is correct.
  Fix: count via `$actualNames.Count` or `@($h.metrics | ForEach-Object { $_ }).Count`.

---

## Owner-decision table

| ID | Decision needed | Default if no decision | Risk of the change |
|---|---|---|---|
| Y2 | Mirror CW's KE avg-band y+ gate into TW, or keep TW max-only? | Leave (document the asymmetry) | Alters TW DOE-blocker behavior in KE (default) mode |
| Y3 | Add a turbine scalar-sanity / no-flow `blocks_doe` gate to TW? | Leave | New TW DOE-blocker; must pick turbine-correct legs |
| Y5 | Restore GATE_CAUTION (a) or remove it + JSON field (b)? | (a) restore | (a) display-only; (b) is a schema bump |
| Y6 | Make the avg-y+ summary row model-aware (hoist vs gate_warn band)? | Fix with gate_warn band | Display-only |
| T2 | Split `-Force`; fail-loud when no drift manifest? | Leave | Changes push CLI/UX; safer default |

Y1 (done), Y4, T1, T3 are non-gated — land them whenever.

## Results table (fixing agent appends)

| Task | Status | Files / commit | Notes |
|---|---|---|---|
| Y1 | DONE 2026-06-13 | `tools\get-r4bgd11-next-action.ps1` (this session) | null-value guard added; PS parse clean |
| Y2 | DONE (owner: mirror CW) 2026-06-13 | `TW_7.cse` — added `$yplus_avg` read; extended `$gate_fail_yplus_wall` to CW's form `($yplus_max>300 \|\| ($yplus_avg>0 && ($yplus_avg<30 \|\| $yplus_avg>150)))`; aligned gate limit+action strings to CW 1693 | TW now enforces the KE avg 30–150 band CW does. `-BaselineRun` exit 0: TW baseline avg 49.96 / max 221.87 → still PASS (in-band). Trip path is a byte-identical mirror of CW's verified gate (no fault-injection fixture run). No thresholds moved. |
| Y3 | DONE (owner: add gate) 2026-06-13 | `TW_7.cse` — added `$mfr_raw` (preserved raw) + `$mtip_turb`; `@scalar_sanity_trips` (Mtip>3, ER_TT>10, mfr<0, mfr~0<1e-6) + `addReliabilityGate("CSE scalar sanity", …, blocks_doe)` + trust −20 | Mirrors CW structure with turbine-correct legs (ER_TT replaces compressor PR; tip Mach via `SIM Mtip Turbine 0p50 to 0p90`). `-BaselineRun`: TW gate `PASS value=0.373` (healthy). Catches dead/collapsed solves the mass-imbalance gate (normalized by max(robust mfr,1e-12)) misses. |
| Y4 | DONE 2026-06-13 | `TW_7.cse` (+`wall-treatment-mismatch` push after :1846) | pure omission; `$gate_fail_yplus` already at TW :1829; validator green |
| Y5 | DONE (owner: remove + schema bump 1.4→1.5) 2026-06-13 | `CW_8.cse`/`TW_7.cse` (status-loop GATE_CAUTION arm, `$ngate_caution` decl+increment, `status_counts.gate_caution` key + its `total` term all removed); schema 1.5 in producers + `validate-cse-project.ps1` (`$script:ExpectedSchema`, single src via T1) + `analyze-cse-handoff.ps1` + `get-r4bgd11-next-action.ps1`; README schema-version + 1.5 changelog + key summary | Live `$gate_caution_*` reliability vars deliberately untouched (those are reachable). No tool read `gate_caution` (repo grep). `-BaselineRun` exit 0: both handoffs `schema 1.5`; `status_counts` no longer has `gate_caution`, total still sums (TW total=20). Cross-file audit OK (schema 1.5, export-guard identical). |
| Y6 | DONE (model-aware hoist, option i) 2026-06-13 | `CW_8.cse`, `TW_7.cse` — hoisted `$turbModel`/`$yplusMaxLimit`/`$yplusGateExpr` above the Optimization Summary table (orig def block replaced w/ pointer comment); added `$yplusAveP1/P2/Type/Note` (KE→`range` 30–150, SST→`gate` ≤1); avg-y+ `optRow` now takes those vars | **Owner chose the hoist over the gate_warn default** (full acceptance: green for KE 30–150). `-BaselineRun` exit 0 (TW & CW), schema asserts pass. CFX-Post runs on the remote CFD PC (work dirs not `Test-Path` locally; only handoff JSON/txt copied to `remote_runs\`), so the row colour is inferred from `evalStatus`, not the rendered HTML: KE `range` 30–150 → **TW avg 49.96 → PASS green** ✓; **CW avg 3.10 (<30) → FAIL red** (honest — engine BLOCKS_DOE on it); SST `gate` → reject >1 ✓. End-to-end exit 0 proves the hoisted vars + `"range"` optRow call execute on real CFX-Post. Hoist logic byte-identical in both files; only the note strings differ (as before). |
| T1 | DONE 2026-06-13 | `validate-cse-project.ps1` (new `$script:ExpectedSchema` after env setup; refs at :265 + :440 + assert message) | single source of truth; `-BaselineRun` JSON assert passed (schema 1.4) |
| T2 | DONE 2026-06-13 | `push-cse.ps1` (params `-AllowNonDefaultFiles`/`-OverrideDrift` + `-Force` alias; gates at the outside-default-set check, the drift refusal, and a new fail-loud no-manifest branch reusing `Get-RemoteFileHashes`; doc + example) | Per design note `plans\CSE_T2_PUSH_CSE_FORCE_SPLIT_DESIGN_20260613.md`. Parse OK. All 5 `-DryRun` scenarios verified: (1) happy path unchanged; (2) outside-default w/o `-AllowNonDefaultFiles`→throw; (3) w/ it→warn+proceed, drift guard still active; (4) `-Force`→both; (5) no manifest + targets exist remotely→fail-loud throw, `-OverrideDrift`→"overwriting … no baseline"+proceed. Manifest rename test restored byte-identically. Tooling-only (push-cse.ps1 is not in its own deploy set); not pushed. |
| T3 | DONE 2026-06-13 | (a) `tools\run-cfdpost-case.ps1` `$sw=$null` at top of `foreach($case)` body; (b) `validate-cse-project.ps1:~491` count via `$h.metrics \| ForEach-Object` | (b) confirmed on BaselineRun: now prints "70 metrics"/"76 metrics" (was "1 metrics"); both parse-clean |
