# CAESES44 Current Branch Installed SAT Scope Proof - 2026-05-31

Status: `CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY`

## Decision

The hub fairing concept is correct for the first installed outboard approximation: use one smooth stationary gearcase/nose body in the ANSYS geometry import, preserve a separate gearcase_wall identity, and compute prop-only KT/KQ/eta from rotating prop surfaces only. The installed ACT bridge, P1-P13 readback, and no-solve DP replay now pass. The combined installed STEP is the Fluent Meshing input. The remaining restriction is that P11-P13 are execution-exposed gearcase shims, so real gearcase DOE waits until those knobs are bound to the persistent native CAESES source feature.

## What Passed

- Geometry concept accepted: `True`
- Workbench ACT routed to requested geometry name: `True`
- Combined installed SAT exists: `True` (`2756965` bytes)
- Combined installed STEP exists: `True` (`3812860` bytes)
- Propeller sidecar exports exist: `True` SAT, `True` STEP
- Gearcase sidecar exports exist: `True` SAT, `True` STEP
- Copy-only CAESES installed-scope probe passed: `True`
- Workbench readback passed: `True`
- Workbench no-solve DP replay passed: `True` (`19` cases)
- Future bridge refresh fails closed on missing installed SAT: `True`

## Remaining Restriction

`installed_propeller_final.sat` now exists and Workbench can refresh against it.

The installed Workbench handoff uses temporary CAESES scope `|02_solid|ansys_installed_export`, containing `|02_solid|final` and `|02_solid|gearcase:gearcase_final`, with `installed_propeller_final.sat` kept as the first SAT export and `installed_propeller_final.step` exported for Fluent Meshing.

Do not promote P11-P13 into a real gearcase-shape DOE until those three gearcase parameters are bound to the persistent native CAESES source feature instead of being execution-copy exposure shims. A fixed-gearcase baseline mesh/Fluent preflight is now the next valid CFD gate.

## Gate Rows

| Row | Name | Status | Next Action |
|---|---|---|---|
| `geometry_decision` | `smooth_outboard_nose_cone` | `accepted` | Keep the smooth nose/torpedo as stationary installed gearcase geometry. |
| `load_accounting` | `stationary_gearcase_wall` | `accepted` | Keep gearcase_wall out of prop-only KT/KQ/eta and shaft torque. |
| `caeses_probe` | `copy_only_installed_scope_export` | `pass` | Keep using the temporary execution-copy export scope for the installed SAT handoff. |
| `workbench_act` | `installed_sat_filename_route` | `pass` | Continue using the FSC export-file comment to control ACT geometry filename. |
| `workbench_act` | `geometry_name_property` | `read_only_observed` | Do not rely on direct geometry_name mutation; verify output path instead. |
| `export` | `combined_installed_sat` | `pass` | Use this installed SAT as the no-solve Workbench geometry handoff. |
| `export` | `combined_installed_step` | `pass` | Use this combined installed STEP as the Fluent Meshing geometry input. |
| `export` | `propeller_sidecars` | `pass` | Keep these sidecars for object-path diagnostics. |
| `export` | `gearcase_sidecars` | `pass` | Keep these sidecars for gearcase_wall diagnostics. |
| `export_contract` | `postgearcase_fsc` | `pass` | Keep installed_propeller_final.sat as the first SAT export for the installed ACT app. |
| `runner_guard` | `missing_installed_sat` | `pass` | Future bridge refreshes should stop immediately if installed_propeller_final.sat is missing. |
| `workbench_readback` | `p1_p13_parameter_readback` | `pass` | Treat Workbench P1-P13 mechanics as proven for no-solve geometry refresh. |
| `workbench_dp_replay` | `p1_p13_no_solve_design_points` | `pass` | Use the DP replay result as the pre-mesh ANSYS parameter-mechanics gate. |
| `parameter_driver` | `gearcase_p11_p13_native_binding` | `future_native_cleanup_required` | Before a real gearcase DOE, bind P11-P13 to persistent native CAESES gearcase feature arguments in the source .fdb. |
| `solver_gate` | `mesh_fluent_doe_rso` | `blocked` | Next valid step is mesh/Fluent preflight for a fixed-gearcase baseline, not DOE/RSO. |

## Next Command Class

Run the current-branch mesh/Fluent preflight on the fixed installed-gearcase baseline, then only release DOE/RSO after mesh quality, wall identity, convergence, and separated-load reporting pass.
