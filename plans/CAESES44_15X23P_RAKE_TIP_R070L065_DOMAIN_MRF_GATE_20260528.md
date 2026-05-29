# CAESES 15x23p RAKE_TIP R070/L065 Domain Mesh/MRF Gate - 2026-05-28

## Decision

The conservative larger MRF-interface domain improves the Fluent Meshing volume-quality metric, but it does not clear the solver-read tiny-face failure or the near-wall/loading sanity gate. Do not promote the `R070/L065` domain to baseline and do not run DOE/RSO from it.

The next useful step is to locate the tiny face at solver-read verbosity or add an explicit mesh-repair/location diagnostic, then decide whether the repair belongs in the domain construction, interface mesh controls, or Fluent repair step.

## Geometry/Domain Variant

- Prop geometry unchanged: `C:/AI_projects/Ansys_CSE/caeses_runs/caeses44_apply_rake_tip_inplace_20260528_0001/swept_skew030_with_rake_tip_param_final.step`.
- Base domain: rotor radius `0.65D`, rotor half length `0.60D`.
- Variant domain: rotor radius `0.70D`, rotor half length `0.65D`.
- Local STEP: `openwater_domain_runs/caeses44_rake_domain_r070_l065_20260528_001/caeses44_15x23p_openwater_domain.step`.
- Remote STEP: `C:/Users/ohara/codex_cse_runs/caeses_propeller_candidates/caeses44_rake_domain_r070_l065_20260528_001/caeses44_15x23p_openwater_domain.step`.
- FreeCAD domain stats: stationary fluid min face area `223457.9983 mm2`, stationary tiny faces under `1.0 mm2` = `0`; rotating fluid min face area `69.9038 mm2`, rotating tiny faces under `1.0 mm2` = `0`.

## Mesh Gate

- Mesh run: `pyfluent_step_runs/caeses44_rake_r070l065_fixfh_improve_mesh_20260528_001`.
- Settings: nonconformal, global `g60/v220`, uniform BL2/FH0.10, scoped to `rotating_fluid-solid:16`, fix-first-height growth options, `ImproveVolumeMesh` target OQ `0.04`, feature-ignore enabled.
- Cells: `356553`.
- Pre-improve: `1529` cells below threshold, min OQ `0.0091288666`, `45` boundary-layer stair-step locations.
- Post-improve: `0` cells below `0.04`, final min OQ `0.040000189`.
- Meshing transcript did not print the prior tiny-face warning during its own `mesh_check` step.

## MRF Smoke

- MRF run: `pyfluent_mrf_runs/caeses44_rake_r070l065_fixfh_improve_mrf_it25_20260528_001`.
- Cores used: `6`. Strict shared-host rule correction: `floor(356553 / 60000) = 5`, so future reruns of this mesh should use `5` cores unless explicitly overridden.
- Operating point: `outboard_15x23_29mph_1520rpm`, `VA=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`.
- Solver-read mesh check: failed with `Face with non-positive or too small area exists`; minimum face area `8.067545e-15 m2`.
- Fluent repair/improve step found `381` cells below orthogonal quality `0.043457`.
- Interface area pairing remained usable: `100.02% / 99.91%`.
- 25-iteration result: `Fx=5215.732579 N`, `Mx=28.834974 N m`, `KT=0.3863786963`, `KQ=0.0056065080`, `eta0=14.732210997`.
- Mass imbalance: `0.0052907768%`.
- y+: min `7.2605`, mean `232.3242`, p95 `623.4275`, max `1611.8793`, area-weighted mean `476.9920`.

## Industry-Standard Check

- An MRF domain envelope change must not be accepted only because the meshing task reaches an OQ threshold; the solver-read mesh check and wall-treatment evidence are part of the CFD gate.
- The larger `0.70D/0.65D` rotor interface changes the domain enough to require later interface-domain sensitivity even if it eventually meshes cleanly.
- Since the solver still sees a non-positive/tiny face and y+ worsens, this branch is diagnostic-only.

## Next Step

Run a targeted Fluent mesh-check verbosity or repair-location diagnostic on `caeses44_rake_r070l065_fixfh_improve_mesh_20260528_001` and the previous `0.65D/0.60D` mesh. The goal is to identify whether the tiny face belongs to a stationary outer split, a rotor/stator interface edge, or a prop-wall prism artifact before changing the geometry again.
