# CAESES44 User TIP0.15 ACT No-Solve Design-Point Table - 2026-05-30

Status: `ACT_NOSOLVE_DP_TABLE_READY_READBACK_REQUIRED`

## Decision

Use a center-plus-one-factor no-solve Workbench table first. This proves ACT parameter regeneration and restore behavior without mixing geometry automation risk with CFD convergence or response-surface ranking.

This table is for Workbench/CAESES ACT regeneration only. It must not update Fluent, mesh, DesignXplorer, optiSLang, or RSO.

## Execution Guard

- Copy the Workbench project before running the table.
- Confirm CAESES is not editing the source `.fdb`.
- Confirm Workbench parameter readback matches this manifest before updating design points.
- Abort and refresh the ACT bridge if `P4 TIP_PARAMETER` reads `0.05`; the current installed manifest expects `0.15`.

## Workbench Parameter Map

| Workbench | CAESES parameter | Baseline |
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

## Design-Point Rows

Rows: `13`

| Design Point | Action | Parameter | Perturbation | Solver |
|---|---|---|---|---|
| `DP000_baseline` | `readback_and_regenerate` | `` | `baseline` | `none` |
| `DP001_pitch_delta_low` | `single_factor_geometry_regen` | `PITCH_DELTA` | `low` | `none` |
| `DP002_pitch_delta_high` | `single_factor_geometry_regen` | `PITCH_DELTA` | `high` | `none` |
| `DP003_chord_at_hub_low` | `single_factor_geometry_regen` | `CHORD_AT_HUB` | `low` | `none` |
| `DP004_chord_at_hub_high` | `single_factor_geometry_regen` | `CHORD_AT_HUB` | `high` | `none` |
| `DP005_camber_value_low` | `single_factor_geometry_regen` | `CAMBER_VALUE` | `low` | `none` |
| `DP006_camber_value_high` | `single_factor_geometry_regen` | `CAMBER_VALUE` | `high` | `none` |
| `DP007_skew_tip_low` | `single_factor_geometry_regen` | `SKEW_TIP` | `low` | `none` |
| `DP008_skew_tip_high` | `single_factor_geometry_regen` | `SKEW_TIP` | `high` | `none` |
| `DP009_rake_tip_low` | `single_factor_geometry_regen` | `RAKE_TIP` | `low` | `none` |
| `DP010_rake_tip_high` | `single_factor_geometry_regen` | `RAKE_TIP` | `high` | `none` |
| `DP011_tip_smoothing_low` | `single_factor_geometry_regen` | `TIP_SMOOTHING` | `low` | `none` |
| `DP012_final_restore` | `restore_baseline` | `` | `baseline_restore` | `none` |

Blocked from this table until the dedicated stationary gearcase object exists: `GEARCASE_NOSE_LENGTH`, `GEARCASE_TIP_RADIUS`, and `GEARCASE_BLEND_LENGTH`.
