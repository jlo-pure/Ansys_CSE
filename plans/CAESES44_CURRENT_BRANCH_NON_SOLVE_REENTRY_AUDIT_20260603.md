# CAESES44 Current Branch Non-Solve Re-Entry Audit - 2026-06-03

Status: `NON_SOLVE_REENTRY_READY_FOR_BOUNDED_INITIALIZER_DIAGNOSTIC`

## Decision

The current saved CAESES branch has no remaining non-solve geometry, ACT, scale, axis, or setup-mechanics blocker that explains the first-order MRF anomaly by itself. The next run may be a bounded diagnostic initializer, but not a convergence run, DOE, RSO, or optimization.

This audit releases only a short, explicitly gated initializer or near-wall/load diagnostic. If loads, pressure, thrust/torque sign, mass balance, or outlet behavior remain unphysical, stop and inspect setup again before additional iterations.

## Current Evidence

Active source:

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

ACT continuation freshness:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ACT_CONTINUATION_FRESHNESS_20260603.md`

Source-section audit:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_SOURCE_SECTION_AUDIT_20260603.json`

STEP scale/axis audit:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_CURRENT_STEP_AXISZ_20260603.json`

Zero-iteration setup audit:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MRF_SETUP_AUDIT_20260603.md`

## Pass/Fail Checks

| Check | Result | Evidence |
|---|---|---|
| ACT readback is fresh enough for current saved geometry | pass | June 3 autogate plus ACT bridge/readback/DP replay |
| CAESES source pitch anchor | pass | `23.000000 in` at `0.70R` |
| Main-span pitch-minus-advance | pass | `0` negative stations from `0.50R-0.95R` |
| Chord-weighted main-span incidence margin | pass | `+2.481328 deg`, `+2.032993 in` |
| STEP diameter | pass | `381.0 mm` |
| STEP native axis interpretation | pass | shaft axis along `Z` in exported geometry; Fluent setup maps MRF to X as intended |
| Operating point | pass | `1520 rpm`, `29 mph`, `J=1.343157894736842`, `omega=159.174027781883 rad/s` |
| Zero-iteration material/setup | pass | `water-liquid`, MRF axis origin `[0,0,0]`, prop wall relative-zero, stationary installed wall separated |
| Prop-only versus installed surfaces | pass | prop coefficient surfaces exclude `gearcase_wall`; full-system loads are separately available |
| Pressure-side handedness by solved pressure field | not released | prior solver-derived audit is useful context, but it is not a current non-solve release gate |

## Bounded Diagnostic Contract

The next permitted CFD action is a short first-order initializer from the current zero-iteration case/data, using:

- current zero-iteration case: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\op_0057_mrf_smoke.cas.h5`
- topology: full 360 degree
- operating point: `outboard_15x23_29mph_1520rpm`
- axial flow: `minus-x-to-plus-x`
- velocity formulation: absolute
- pressure scheme: PRESTO
- momentum scheme: first-order upwind
- prop wall mode: relative-zero
- processor count: use `6` for diagnostics unless the user asks to use the CPU-rule cap

Pass/fail criteria for the bounded run:

- write case/data and reports
- load monitors trend toward a plateau, not runaway startup overshoot
- mass imbalance remains acceptable
- outlet reverse-flow area is controlled or clearly bounded
- KT/KQ/eta are physically plausible before any continuation is accepted
- prop-only and installed loads remain separated
- wall `y+` or a dedicated near-wall probe is captured before accepting accuracy claims

## Next Action

Run a short diagnostic initializer, preferably `15` iterations in `5`-iteration chunks, with broad field diagnostics skipped and explicit surface contracts preserved. Do not run second-order continuation, DOE, RSO, or longer convergence until the bounded diagnostic writes usable reports and passes the above checks.
