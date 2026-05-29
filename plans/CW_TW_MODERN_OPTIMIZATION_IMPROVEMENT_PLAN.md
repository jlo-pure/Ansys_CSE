# Modern CW / TW Optimization — Improvement Plan

**Scope:** Automotive turbocharger compressor-wheel (CW) and turbine-wheel (TW) aero optimization built on the CFX-Post CSE handoff (`CSE_files\CW_8.cse` A00-A42, `CSE_files\TW_7.cse` B00-B46) feeding a Workbench DOE/RSO loop.

**Verdict:** The handoff plumbing is strong. The optimization *content* is thin — it sweeps operating conditions, not wheel geometry, at a single point, through a surrogate method that won't scale to a real shape search. This plan keeps the good plumbing and replaces the thin parts, in priority order.

---

## What to keep (do not regress)

- Priority-prefixed OBJ / CON / INFO alias ordering — clean, stable optimizer contract.
- Live-row-object scalarization to numeric-literal CEL (avoids `ERROR in cell expression!`).
- Staleness guards: `Row Source Fresh EQ 1`, mtime-vs-`designPoint.wbdp`, fail-sentinels instead of frozen values.
- Validity gates separated from design constraints (power/mass/rothalpy error, eff cross-check).
- Aero conventions: TT efficiency objective for CW, TS for TW; corrected-vs-raw incidence (`B19/B20`).
- Provenance aliases (build date, source DP) for old-copy detection.

---

## Priority 1 — Parametrize the wheel, not the operating point

**Problem:** Current DVs are `pressureinJ`, `inletangle`, `ThroatArea1` — a boundary/operating sweep. No blade shape is being optimized.

**Action:** Introduce geometry DVs through BladeEditor or the existing CAESES ACT bridge:

- β(m) blade-angle distribution control points (hub + shroud), LE and TE.
- Lean / rake distribution.
- Thickness law (LE/TE radius, max-thickness location).
- Splitter blade presence, length fraction, circumferential position (CW).
- Hub and shroud meridional contour spline control points.
- Blade count and backsweep (CW) / exducer angle (TW) as discrete/continuous DVs.

**Done when:** A Workbench DOE row regenerates BladeEditor/CAESES geometry → TurboGrid mesh → solve → CSE extract with no manual steps, and at least 8–12 geometry DVs are live in the DOE table.

---

## Priority 2 — Optimize across the map, not one point

**Problem:** Single-point optimization wins peak efficiency and loses range. Automotive turbos are judged on map width.

**Action:**

- **CW:** evaluate surge / peak / choke (≥3 points); objective = weighted peak-island efficiency with a surge-margin and choke-margin constraint so range can't collapse.
- **TW:** evaluate a U/C₀ span (≥3 points) covering low/peak/high expansion ratio.
- Implement as a multi-point weighted objective, or peak efficiency objective + explicit map-width constraint.

**Done when:** Each candidate produces a multi-point result vector and the objective/constraints are computed across points, not from a single DP.

---

## Priority 3 — Replace RSO with adaptive / Bayesian optimization

**Problem:** Workbench DOE→RSO (response surface) degrades past ~5–6 DVs with 20+ constraints — exactly the regime Priority 1 creates.

**Action:**

- Move to adaptive sampling: Kriging + Expected Improvement / constrained Bayesian optimization, or MOGA-II / optiSLang (Dakota via CAESES is also available).
- Train a single multi-output surrogate over efficiency **and** every constraint.
- Warm-start from harvested historical DP data (currently accumulated but discarded between DOEs).

**Done when:** New campaigns reuse prior DP rows, and infill points are chosen by an acquisition function rather than a fixed space-filling DOE.

---

## Priority 4 — Demote mesh-quality metrics from design constraints to validity gates

**Problem:** y+ as a continuous design constraint (`A17–A20`, `B23–B26`) lets the optimizer chase mesh artifacts instead of aero.

**Action:**

- Enforce target y+ at mesh time (PyTurboGrid first-layer rule per geometry), not in the design loop.
- Treat residual mesh-quality failures as pre-surrogate row rejection (like rothalpy/mass-imbalance gates) — reject the row, don't feed it to the surrogate.
- Commit to wall-resolved SST (y+ < 1); retire the k-ε wall-function path. Wall functions under-predict tip-leakage and separation losses that differentiate candidates.

**Done when:** y+ no longer appears as a fitted constraint in the surrogate; mesh consistency is guaranteed upstream.

---

## Priority 5 — Add the multiphysics that "modern" implies

**Problem:** Loop is aero-only; aero-optimal wheels can be unmanufacturable or fail mechanically.

**Action (as constraints, cheapest first):**

- Blade HCF screen: modal + Campbell-diagram resonance margin.
- TW conjugate heat transfer: TiAl/Inconel metal-temperature limits.
- Disk LCF / burst-margin check at max corrected speed.
- One-way structural (centrifugal + pressure) blade stress as a hard constraint.

**Done when:** At least the structural blade-stress and TW metal-temperature constraints gate the optimizer.

---

## Priority 6 — Migrate the closed loop to pyAnsys

**Problem:** CSE + embedded Perl + PowerShell-remote is brittle; the README documents a long trail of CEL workarounds.

**Action:**

- Use PyFluent / PyTurboGrid / PyWorkbench (already present in the tree) for the evaluate → extract → feed chain.
- Keep CSE files for human-readable report generation only.
- Add a regression test: optimized objective vs experimental gas-stand map.

**Done when:** A campaign runs end-to-end from a Python driver under version control with unit/regression tests, and CEL is no longer on the data-extraction critical path.

---

## Suggested sequencing

```
P1 geometry DVs ─┐
                 ├─> P2 multi-point ─> P3 Bayesian/adaptive surrogate
P4 mesh gates ───┘                              │
P6 pyAnsys loop (enables P1/P4 cleanly) ────────┤
P5 multiphysics constraints ────────────────────┘  (layer in once aero loop is trustworthy)
```

P6 is the enabler; doing P1 and P4 properly is far easier on a pyAnsys loop than on CSE/PowerShell. If resourcing is tight, the highest single-change ROI is **P1 then P2** — geometry DVs across the map — because without them the loop is tuning the test condition, not the wheel.
