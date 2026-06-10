# CAESES44 User TIP0.15 ACT No-Solve DP Table Run - 2026-05-30

Status: `ACT_NOSOLVE_DP_TABLE_PASS`

## Result

The refreshed TIP0.15 Workbench/CAESES ACT bridge ran the full 13-row no-solve design-point table. Every row regenerated a SAT and copied the corresponding ACT `input.fsc`; Fluent, Meshing, DesignXplorer, optiSLang, RSO, and the source `.fdb` stayed out of the run.

## Design Points

| Design Point | Parameter | Perturbation | SAT bytes |
|---|---|---|---:|
| `DP000_baseline` | `` | `baseline` | `2727498` |
| `DP001_pitch_delta_low` | `PITCH_DELTA` | `low` | `2742832` |
| `DP002_pitch_delta_high` | `PITCH_DELTA` | `high` | `2766219` |
| `DP003_chord_at_hub_low` | `CHORD_AT_HUB` | `low` | `2722529` |
| `DP004_chord_at_hub_high` | `CHORD_AT_HUB` | `high` | `2892785` |
| `DP005_camber_value_low` | `CAMBER_VALUE` | `low` | `2749046` |
| `DP006_camber_value_high` | `CAMBER_VALUE` | `high` | `2860910` |
| `DP007_skew_tip_low` | `SKEW_TIP` | `low` | `2723971` |
| `DP008_skew_tip_high` | `SKEW_TIP` | `high` | `2717707` |
| `DP009_rake_tip_low` | `RAKE_TIP` | `low` | `2718465` |
| `DP010_rake_tip_high` | `RAKE_TIP` | `high` | `2719278` |
| `DP011_tip_smoothing_low` | `TIP_SMOOTHING` | `low` | `2727558` |
| `DP012_final_restore` | `` | `baseline_restore` | `2727498` |

## Key Checks

- `P4 TIP_PARAMETER`: `0.15`
- `P10 TIP_SMOOTHING`: `0.15`
- `DP001 PITCH_DELTA`: `0.45855`
- `DP010 RAKE_TIP`: `0.22`
- `DP011 TIP_SMOOTHING`: `0.1`
- Final restore byte match: `True`

## Decision

The installed CAESES Workbench ACT bridge now passes a center-plus-one-factor no-solve geometry-regeneration table. This is an automation gate only; CFD DOE/RSO remains blocked until installed gearcase geometry, domain, mesh/y+, signed-MRF convergence, separated reporting, and validation gates pass.

The final restore SAT has the same byte size and baseline parameter values as DP000; SAT hashes are not used as a restore gate because the ACT/SAT writer can reorder equivalent output.
