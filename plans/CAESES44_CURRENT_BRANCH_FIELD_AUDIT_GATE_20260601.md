# CAESES44 Current Branch Field Audit Gate - 2026-06-01

Status: `CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_SIGN_MATRIX_EXHAUSTED_READY_FOR_GEOMETRY_HANDEDNESS_AUDIT`

## Decision

The final no-iteration field audit from the least-bad sign case is complete, and the sign matrix is exhausted. The final case still has KT/KQ/eta outside the gross open-water sanity gate, pressure-dominated loading, and passage-plane axial velocity `-18.4771094507` m/s for requested `minus-x-to-plus-x`. Do not run more CFD. The next action is a current-source geometry audit: verify blade handedness, pressure-side orientation, spanwise pitch/incidence, pressure reference, wall-motion assignment, and domain setup against the saved CAESES/STEP before any further MRF solve.

## Key Evidence

- Field audit: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_minus_flow_negative_omega_field_audit_from_init100_fastreports_20260602_001\openprop_pyfluent_mrf_summary.json`
- Coefficients: KT `1.30072795609`, KQ `0.284859137249`, eta0 `0.976120695329`
- Clean prop coefficient surfaces: `2`; gearcase included in shaft torque: `False`
- Prop force split: pressure `-17484.3367976` N, viscous `-74.2119569311` N
- Prop torque split: pressure `1473.45854537` N-m, viscous `-8.39226232093` N-m
- y+: p50 `50.0815238953`, p95 `314.133155823`, max `909.108215332`
- Outlet reverse flow: max `0%`
- Velocity surface groups: `['passage_yz_planes', 'prop_walls_no_slip_reference', 'rotating_interface', 'stationary_interface']`; passage surface groups: `['passage_yz_planes', 'prop_walls_no_slip_reference', 'rotating_interface', 'stationary_interface']`
- Velocity band groups: `['passage_yz_planes', 'prop_walls_no_slip_reference']`; passage band groups: `['passage_yz_planes', 'prop_walls_no_slip_reference']`
- Passage 50-90R: Va `-18.4771094507` m/s, beta `55.1982468946` deg, pressure mean `-3813123.00375` Pa
- Axial sign check: requested `minus-x-to-plus-x`, expected sign `1`, mismatch `True`
- Flipped-direction setup audit: pass `True`, summary `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_flipped_direction_setup_audit_fast_20260602_001\openprop_pyfluent_mrf_summary.json`
- Negative-omega setup audit: pass `True`, summary `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_negative_omega_setup_audit_fast_20260602_001\openprop_pyfluent_mrf_summary.json`
- Negative-omega initializer: exists `True`, reasonable `False`, KT `-5.75992932616`, KQ `1.33393319625`, eta0 `0.923060729663`
- Minus-flow negative-omega setup audit: pass `True`, summary `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_minus_flow_negative_omega_setup_audit_fast_20260602_001\openprop_pyfluent_mrf_summary.json`
- Minus-flow negative-omega initializer: exists `True`, reasonable `False`, KT `1.30072795609`, KQ `0.284859137249`, eta0 `0.976120695329`

## Next Command

```powershell
C:\Users\ohara\AppData\Local\Programs\Python\Python313\python.exe C:\AI_projects\Ansys_CSE\tools\build-caeses44-geometry-kinematics-audit.py --control-map-csv C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_GEOMETRY_CONTROL_MAP_20260528.csv --baseline-sign-csv C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_BASELINE_EXPLICIT_AXIS_FLOW_REPRODUCTION_20260528.csv --step C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller_final.step --prop-axis Z --output-json C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.json --output-csv C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.csv
```

## Rows

| Row | Name | Status | Value |
|---|---|---|---|
| `run` | `field_audit_summary` | `pass` | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_minus_flow_negative_omega_field_audit_from_init100_fastreports_20260602_001\openprop_pyfluent_mrf_summary.json` |
| `reporting` | `clean_prop_coefficient_surfaces` | `pass` | `count=2, gearcaseIncludedInShaftTorque=False` |
| `load` | `open_water_coefficients` | `blocked` | `KT=1.30072795609, KQ=0.284859137249, eta0=0.976120695329` |
| `load` | `pressure_dominance` | `blocked_pressure_load` | `Fx pressure=-17484.3367976 N, viscous=-74.2119569311 N, fraction=0.99577345725; Mx pressure=1473.45854537 N-m, viscous=-8.39226232093 N-m, fraction=1.00572824753` |
| `field` | `wall_pressure_stats` | `review` | `min= Pa, max= Pa, mean= Pa, range= Pa` |
| `mesh` | `wall_y_plus` | `accuracy_blocker_not_primary_cause` | `p50=50.0815238953, p95=314.133155823, max=909.108215332, areaWeightedMean=164.754320246` |
| `boundary` | `outlet_reverse_flow` | `pass` | `maxPercent=0, count=0, last=None` |
| `tooling` | `surface_moment_decomposition_surface_set` | `needs_rerun` | `surfaceSet=None, surfaceCount=None` |
| `tooling` | `native_vs_reconstructed_pressure_load` | `pass` | `nativePressureFx=-17484.3367976 N, reconstructedPressureFx= N; nativePressureMx=1473.45854537 N-m, reconstructedPressureMx= N-m` |
| `tooling` | `velocity_passage_sampling` | `pass` | `velocityBands=6, passageBands=6, velocitySurfaceGroups=['passage_yz_planes', 'prop_walls_no_slip_reference', 'rotating_interface', 'stationary_interface'], passageSurfaceGroups=['passage_yz_planes', 'prop_walls_no_slip_reference', 'rotating_interface', 'stationary_interface'], velocityBandGroups=['passage_yz_planes', 'prop_walls_no_slip_reference'], passageBandGroups=['passage_yz_planes', 'prop_walls_no_slip_reference']` |
| `field` | `passage_yz_planes_50_90r` | `blocked_axial_sign` | `Va=-18.4771094507 m/s, Vtheta=-8.98979658535 m/s, beta=55.1982468946 deg, pressureMean=-3813123.00375 Pa, faces=6850` |
| `field` | `axial_velocity_sign` | `blocked` | `axialFlowDirection=minus-x-to-plus-x, expectedSign=1, passageVa=-18.4771094507 m/s` |
| `setup` | `flipped_direction_zero_iteration_setup` | `pass` | `summary=C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_flipped_direction_setup_audit_fast_20260602_001\openprop_pyfluent_mrf_summary.json; success=True; iterations=0; axialFlowDirection=plus-x-to-minus-x` |
| `setup` | `negative_omega_zero_iteration_setup` | `pass` | `summary=C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_negative_omega_setup_audit_fast_20260602_001\openprop_pyfluent_mrf_summary.json; success=True; iterations=0; axialFlowDirection=plus-x-to-minus-x; omegaRadS=-159.174027782` |
| `diagnostic` | `negative_omega_first_order_initializer` | `blocked` | `summary=C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_negative_omega_mrf_init100_fastreports_20260602_001\openprop_pyfluent_mrf_summary.json; KT=-5.75992932616, KQ=1.33393319625, eta0=0.923060729663` |
| `setup` | `minus_flow_negative_omega_zero_iteration_setup` | `pass` | `summary=C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_minus_flow_negative_omega_setup_audit_fast_20260602_001\openprop_pyfluent_mrf_summary.json; success=True; iterations=0; axialFlowDirection=minus-x-to-plus-x; omegaRadS=-159.174027782` |
| `diagnostic` | `minus_flow_negative_omega_first_order_initializer` | `blocked` | `summary=C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_minus_flow_negative_omega_mrf_init100_fastreports_20260602_001\openprop_pyfluent_mrf_summary.json; KT=1.30072795609, KQ=0.284859137249, eta0=0.976120695329` |
| `next_gate` | `geometry_pitch_handedness_incidence_audit` | `current` | `C:\Users\ohara\AppData\Local\Programs\Python\Python313\python.exe C:\AI_projects\Ansys_CSE\tools\build-caeses44-geometry-kinematics-audit.py --control-map-csv C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_GEOMETRY_CONTROL_MAP_20260528.csv --baseline-sign-csv C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_BASELINE_EXPLICIT_AXIS_FLOW_REPRODUCTION_20260528.csv --step C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller_final.step --prop-axis Z --output-json C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.json --output-csv C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.csv` |
