# CAESES44 Current Branch DOE/RSO Manifest - 2026-05-31

Status: `CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_MRF_INITIALIZER_PHYSICS`

## Source

- Source project: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Current branch status: `CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS`
- Expected Workbench parameters: `13`
- Gearcase parameters: `GEARCASE_BLEND_LENGTH, GEARCASE_NOSE_LENGTH, GEARCASE_TIP_RADIUS`

## Parameter Roles

| Name | WB | Role | Baseline | Lower | Upper | Status |
|---|---|---|---:|---:|---:|---|
| `RADIUS` | `P1` | `fixed_first_branch` | `190.5` | `190.5` | `190.5` | `fixed` |
| `NOB` | `P2` | `fixed_first_branch` | `3` | `3` | `3` | `fixed` |
| `RADIUS_HUB_NORMALIZED` | `P3` | `fixed_first_branch` | `0.3` | `0.3` | `0.3` | `fixed` |
| `TIP_PARAMETER` | `P10` | `geometry_cleanup_no_solve_only` | `0.15` | `0.1` | `0.17` | `hold_for_first_cfd` |
| `CAMBER_VALUE` | `P4` | `first_cfd_screening` | `0.03` | `0.02` | `0.04` | `candidate_input` |
| `CHORD_AT_HUB` | `P5` | `first_cfd_screening` | `0.32` | `0.28` | `0.38` | `candidate_input` |
| `PITCH_DELTA` | `P6` | `first_cfd_screening` | `0.47855286751601` | `0.45855` | `0.49855` | `candidate_input` |
| `SKEW_TIP` | `P7` | `first_cfd_screening` | `0.3` | `0.2` | `0.4` | `candidate_input` |
| `RAKE_TIP` | `P8` | `first_cfd_screening` | `0.15` | `0.1` | `0.22` | `candidate_input` |
| `TIP_SMOOTHING` | `P9` | `geometry_cleanup_no_solve_only` | `0.15` | `0.08` | `0.15` | `hold_for_first_cfd` |
| `GEARCASE_NOSE_LENGTH` | `P11` | `installed_geometry_screening_after_baseline` | `142.875` | `114.3` | `171.45` | `no_solve_then_second_stage` |
| `GEARCASE_TIP_RADIUS` | `P12` | `installed_geometry_screening_after_baseline` | `5.0` | `3.0` | `8.0` | `no_solve_then_second_stage` |
| `GEARCASE_BLEND_LENGTH` | `P13` | `installed_geometry_screening_after_baseline` | `7.5` | `5.0` | `12.0` | `no_solve_then_second_stage` |

## DOE / RSO Sequence

1. `S0_no_solve_geometry_envelope` - `pass_no_solve_dp_replay` - Use the 19-row P1-P13 Workbench table to prove parameter transfer and geometry regeneration only.
2. `S1_single_converged_baseline` - `blocked_mrf_initializer_physics` - One accepted mesh and converged MRF baseline at 1520 rpm / 29 mph before reading performance.
3. `S2_small_screening_doe` - `blocked_until_converged_baseline_pass` - Screen P5-P9 only at first; keep diameter, blade count, hub ratio, tip cleanup, and gearcase variables fixed.
4. `S3_installed_geometry_sensitivity` - `blocked_until_s2_pass` - Add P11-P13 gearcase variables after prop baseline and load accounting are stable.
5. `S4_response_surface_optimization` - `blocked_until_doe_quality_pass` - Use DesignXplorer/RSO or optiSLang only after DOE quality, feasibility, and convergence filters are proven.

## Release Gates

- `manual_caeses_save`: `pass` - Current .fdb must be saved newer than the blocked probe after gearcase_final is created.
- `geometry_shape_gate`: `pass` - Require exportable gearcase_final, smoothNoseRadiusProfile, radiusProfileMatchesIntendedEnvelope, hub-face coverage, and center-bore closure.
- `domain_load_accounting_gate`: `pass` - Require gearcase_wall as stationary installed-load surface excluded from prop-only KT/KQ/eta and shaft torque.
- `installed_act_no_solve_gate`: `pass` - Installed CAESES ACT bridge must read back P1-P13 and regenerate geometry without solving.
- `mesh_fluent_preflight_gate`: `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS` - Fluent Meshing is allowed when this gate is READY_FOR_MESH; MRF stays blocked until mesh quality and wall-label checks pass.
- `first_cfd_gate`: `CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS` - First CFD must converge loads before any DOE/RSO release.
- `mrf_initializer_physics_gate`: `CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET` - First-order initializer must have physically possible KT/KQ/eta and small outlet reverse flow before second-order continuation.

## Output Responses

- `prop_only_thrust_N`
- `prop_only_torque_Nm`
- `KT`
- `KQ`
- `eta0`
- `gearcase_wall_axial_force_N`
- `installed_total_axial_force_N`
- `mass_imbalance_percent`
- `load_monitor_flatness_percent`
- `mesh_cell_count`
- `wall_yplus_summary`
- `min_pressure_or_cavitation_margin`

## Solver Release Policy

Do not run Fluent MRF continuation, DesignXplorer, optiSLang, or RSO until mesh quality, wall labels, first-order initializer physics, convergence, separated reporting, and validation gates pass.

Core policy: `floor(elements / 60000), max 12 cores`.

## Industry-Standard Sanity Check

Use the installed CAESES ACT bridge to prove P1-P13 geometry regeneration before any solver update. Run DOE in stages: no-solve geometry envelope, one converged baseline, small blade-variable screening DOE, then installed gearcase sensitivity, and only then DesignXplorer/RSO or optiSLang response-surface optimization. MRF convergence is not released until propeller load reports use clean blade/hub wall accounting rather than rotating-domain fallback fragments and the first-order initializer has physically possible coefficients with small pressure-outlet reverse flow; source-named prop_solid walls remain preferred, with Fluent hub-axis split accepted only as a controlled reporting repair.

## References

- `ANSYS Design Exploration`: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/wb2_help/wb2h_desexplore.html - Design exploration uses parameters with DOE and optimization methods; licensing/install must be available.
- `ANSYS optiSLang`: https://www.ansys.com/products/connect/ansys-optislang - optiSLang supports process integration, DOE, sensitivity, optimization, and robustness workflows.
- `CAESES Propeller Design`: https://www.caeses.com/applications/turbomachinery/propeller-design/ - CAESES supports parametric propeller geometry and interfacing to CFD or structural analysis.
