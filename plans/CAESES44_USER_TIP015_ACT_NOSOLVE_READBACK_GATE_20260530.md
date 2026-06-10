# CAESES44 User TIP0.15 ACT No-Solve Readback Gate - 2026-05-30

Status: `ACT_NOSOLVE_READBACK_GATE_READY_NOT_RUN`

## Purpose

A no-solve readback gate is the correct next Workbench step because it proves the installed ACT parameter map, SAT regeneration, and baseline restore behavior before mixing geometry automation with CFD convergence or response-surface ranking.

This gate must not launch Fluent, update Meshing, run DesignXplorer, run optiSLang, or start RSO. It is Workbench/CAESES ACT geometry readback and SAT regeneration only.

## Guard

- Copy the Workbench project before running the gate.
- Do not modify `C:\caeses\propeller.fdb` from this gate.
- Leave existing user Workbench processes untouched.
- Abort if CAESES is editing the source `.fdb`.
- Abort if any expected Workbench CAESES parameter is missing.
- Abort if `P4 TIP_PARAMETER` reads `0.05`; the current installed manifest expects `0.15`.
- Abort if the baseline SAT does not regenerate or the downstream ANSYS Geometry cell does not refresh to that SAT.

## Expected Readback

| Workbench | CAESES parameter | Expected |
|---|---|---:|
| `P1` | `\|00_parameters\|RADIUS` / `RADIUS` | `190.5` |
| `P2` | `\|00_parameters\|NOB` / `NOB` | `3` |
| `P3` | `\|00_parameters\|RADIUS_HUB_NORMALIZED` / `RADIUS_HUB_NORMALIZED` | `0.3` |
| `P4` | `\|02_solid\|tip\|TIP_PARAMETER` / `TIP_PARAMETER` | `0.15` |
| `P5` | `\|00_parameters\|CAMBER_VALUE` / `CAMBER_VALUE` | `0.03` |
| `P6` | `\|00_parameters\|CHORD_AT_HUB` / `CHORD_AT_HUB` | `0.32` |
| `P7` | `\|00_parameters\|PITCH_DELTA` / `PITCH_DELTA` | `0.47855286751601` |
| `P8` | `\|00_parameters\|SKEW_TIP` / `SKEW_TIP` | `0.3` |
| `P9` | `\|00_parameters\|RAKE_TIP` / `RAKE_TIP` | `0.15` |
| `P10` | `\|00_parameters\|TIP_SMOOTHING` / `TIP_SMOOTHING` | `0.15` |

## Required Evidence

| Artifact | Purpose | Pass Criteria |
|---|---|---|
| `parameter_inventory_before.csv` | Raw Workbench parameter inventory before any update. | All expected CAESES parameters P1-P10 are present and mapped to the expected paths. |
| `baseline_propeller_final.sat` | Baseline CAESES ACT SAT regeneration proof. | File exists, non-empty, and downstream ANSYS Geometry cell points to this SAT. |
| `baseline_input.fsc` | CAESES command file emitted by the ACT app. | Contains current baseline values including TIP_PARAMETER=0.15 and TIP_SMOOTHING=0.15. |
| `final_parameter_inventory_after.csv` | Raw Workbench parameter inventory after restore/save. | Expressions still match the baseline manifest after the no-solve refresh. |
| `readback_summary.json` | Machine-readable gate result. | status is ACT_NOSOLVE_READBACK_PASS before the DP table can be run. |

## Installed Outboard Note

The smooth outboard nose cone should remain a separate stationary gearcase_wall export and is not part of prop shaft torque or prop-only KT/KQ.

## Next Outcomes

- Pass: `Run the 13-row no-solve design-point table on the copied Workbench project only.`
- Fail: `Refresh the installed CAESES ACT bridge from the current CAESES source before any parameter sweep.`
