# CAESES44 Current Branch Post-Gearcase ACT No-Solve DP Table - 2026-05-31

Status: `CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_FOR_WORKBENCH_RUN`

## Source

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

## Decision

After the dedicated stationary gearcase passes geometry/domain gates, use a no-solve Workbench table that includes P11-P13 before any mesh, Fluent, DesignXplorer, optiSLang, or RSO. This proves the installed ACT bridge can regenerate both propeller and gearcase geometry from native CAESES parameters.

This table is a Workbench/CAESES ACT geometry-regeneration gate only. It must not update Meshing, Fluent, DesignXplorer, optiSLang, or RSO.

## Execution Guard

- Current geometry/domain gate ready: `True`.
- Run only after the current-branch post-gearcase domain gate passes.
- Require fresh current-source evidence from the same saved `.fdb`.
- Require smooth nose radius profile plus flat hub face and center bore coverage.
- Require separated gearcase load accounting before prop-only KT/KQ/eta reporting.
- Confirm Workbench readback exposes all expected CAESES parameters `P1-P13`.
- Abort if `P10 TIP_PARAMETER` reads the stale `0.05` value.
- Abort if any gearcase parameters are missing.
- Restore the baseline at the final design point.

## Workbench Parameter Map

| Workbench | CAESES parameter | Baseline |
|---|---|---:|
| `P1` | `\|00_parameters\|RADIUS` / `RADIUS` | `190.5` |
| `P2` | `\|00_parameters\|NOB` / `NOB` | `3` |
| `P3` | `\|00_parameters\|RADIUS_HUB_NORMALIZED` / `RADIUS_HUB_NORMALIZED` | `0.3` |
| `P4` | `\|00_parameters\|CAMBER_VALUE` / `CAMBER_VALUE` | `0.03` |
| `P5` | `\|00_parameters\|CHORD_AT_HUB` / `CHORD_AT_HUB` | `0.32` |
| `P6` | `\|00_parameters\|PITCH_DELTA` / `PITCH_DELTA` | `0.47855286751601` |
| `P7` | `\|00_parameters\|SKEW_TIP` / `SKEW_TIP` | `0.3` |
| `P8` | `\|00_parameters\|RAKE_TIP` / `RAKE_TIP` | `0.15` |
| `P9` | `\|00_parameters\|TIP_SMOOTHING` / `TIP_SMOOTHING` | `0.15` |
| `P10` | `\|02_solid\|tip\|TIP_PARAMETER` / `TIP_PARAMETER` | `0.15` |
| `P11` | `\|00_parameters\|GEARCASE_NOSE_LENGTH` / `GEARCASE_NOSE_LENGTH` | `142.875` |
| `P12` | `\|00_parameters\|GEARCASE_TIP_RADIUS` / `GEARCASE_TIP_RADIUS` | `5` |
| `P13` | `\|00_parameters\|GEARCASE_BLEND_LENGTH` / `GEARCASE_BLEND_LENGTH` | `7.5` |

## Design-Point Rows

Rows: `19`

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
| `DP012_gearcase_nose_length_low` | `single_factor_geometry_regen` | `GEARCASE_NOSE_LENGTH` | `low` | `none` |
| `DP013_gearcase_nose_length_high` | `single_factor_geometry_regen` | `GEARCASE_NOSE_LENGTH` | `high` | `none` |
| `DP014_gearcase_tip_radius_low` | `single_factor_geometry_regen` | `GEARCASE_TIP_RADIUS` | `low` | `none` |
| `DP015_gearcase_tip_radius_high` | `single_factor_geometry_regen` | `GEARCASE_TIP_RADIUS` | `high` | `none` |
| `DP016_gearcase_blend_length_low` | `single_factor_geometry_regen` | `GEARCASE_BLEND_LENGTH` | `low` | `none` |
| `DP017_gearcase_blend_length_high` | `single_factor_geometry_regen` | `GEARCASE_BLEND_LENGTH` | `high` | `none` |
| `DP018_final_restore` | `restore_baseline` | `` | `baseline_restore` | `none` |

## New Gearcase Variables

`GEARCASE_NOSE_LENGTH`, `GEARCASE_TIP_RADIUS`, and `GEARCASE_BLEND_LENGTH` are included here only after the manual gearcase object exists and passes shape/domain gates.
