# CAESES44 User Tip015 Positive-Axis MRF Convergence - 2026-05-30

## Scope

This checkpoint follows the patched wall-grouping gate for the user-cleaned CAESES 4.4 `TIP_PARAMETER=0.15` propeller geometry. It validates that the positive-axis CAESES-to-Fluent automation can run a fresh setup and a converged-style MRF continuation, but it does not establish an accepted optimization baseline.

## Setup

- Geometry/mesh branch: positive-axis `ztox`
- Mesh source: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_user_tip015_ztox_no_bl_volume_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- Operating point: `outboard_15x23_29mph_1520rpm`
- Diameter: 0.381 m
- Inlet speed: 12.96416 m/s
- Prop speed: 1520 rpm, 159.174 rad/s
- Topology: full 360-degree domain
- Cores: 5
- Wall mode: `relative-zero`
- Turbulence: realizable k-epsilon with wall functions
- Initial scheme: first-order momentum, second-order pressure
- Production scheme: PRESTO pressure, second-order momentum

## Fresh Setup Gate

Run: `caeses44_user_tip015_wallgroup_fresh_it0_20260530_001`

- Source mode: mesh setup
- Iterations: 0
- Result: success
- Duration: 76.8 s
- Interface selection: `stationary_area_match`
- Wall classification: `base_wall_plus_split_suffix`
- Hub split mode: `marked_faces_moved_to_new_zone`
- Prop walls: `rotating_fluid-solid:16`, `rotating_fluid-solid:16:003`
- Blade wall: `rotating_fluid-solid:16`
- Hub wall: `rotating_fluid-solid:16:003`
- Mass imbalance at initialization: 0.014561% of inlet

This proves that wall partitioning is happening during fresh mesh setup, before grid interfaces are saved.

## Convergence Trend

First-order startup damping:

| Cumulative Iteration | Fx N | Mx N-m | KT | KQ | abs eta0 | Mass Imbalance % | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 22182.85 | -1551.07 | 1.64329 | -0.30158 | 1.16482 | 0.000810 | 511.6 |
| 50 | 30341.55 | -2316.04 | 2.24769 | -0.45032 | 1.06700 | 0.001126 | 581.4 |
| 100 | 25086.29 | -2038.34 | 1.85838 | -0.39632 | 1.00238 | 0.000445 | 554.5 |
| 250 | 19159.78 | -1554.45 | 1.41935 | -0.30224 | 1.00389 | 0.000144 | 644.8 |
| 400 | 18121.79 | -1482.80 | 1.34245 | -0.28831 | 0.99539 | 0.000106 | 654.0 |

Higher-order production continuation:

| Cumulative Iteration | Fx N | Mx N-m | KT | KQ | abs eta0 | Mass Imbalance % | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 425 | 16832.02 | -1381.12 | 1.24691 | -0.26854 | 0.99261 | 0.000112 | 693.5 |
| 450 | 16216.71 | -1312.78 | 1.20133 | -0.25525 | 1.00610 | 0.000057 | 746.3 |
| 475 | 16187.87 | -1302.05 | 1.19919 | -0.25316 | 1.01259 | 0.000010 | 756.3 |
| 500 | 16058.80 | -1296.89 | 1.18963 | -0.25216 | 1.00851 | 0.00000022 | 749.3 |

## Final Load Split

At cumulative 500 iterations:

| Group | Fx N | Mx N-m | KT | KQ | abs eta0 | Thrust Share % | Torque Share % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Total prop | 16058.80 | -1296.89 | 1.18963 | -0.25216 | 1.00851 | 100.00 | 100.00 |
| Blade wall | 13481.89 | -1286.19 | 0.99873 | -0.25008 | 0.85372 | 83.95 | 99.18 |
| Hub wall | 2576.90 | -10.70 | 0.19090 | -0.00208 | 19.62191 | 16.05 | 0.82 |

## Interpretation

The solver path is now deterministic and the mass balance is excellent, but the result is still not a valid optimization baseline:

- Total open-water efficiency remains above 1.0 after the higher-order continuation.
- The hub wall contributes 16.05% of the axial load but only 0.82% of the torque.
- Blade-only efficiency is physically plausible at 0.854, but blade-only KT is still very high for the intended outboard open-water point.
- y+ remains high, with p95 around 749, so the wall-function mesh is still coarse.
- The flat hub face with a center hole is likely adding non-propulsive axial pressure load. That should be separated from blade propulsive performance or replaced with a more realistic outboard hub/gearcase/nacelle treatment before DOE/RSO optimization.

## Industry-Standard Check

For a propeller open-water study, optimization should not start from a case where total eta0 is above 1.0 or where the hub/nacelle contributes large thrust with almost no torque. The standard path is:

1. Converge the flow before reading KT/KQ/eta.
2. Report blade and hub/nacelle loads separately.
3. Decide whether performance coefficients are blade-only, prop-only, or full appendage system coefficients.
4. Validate against a reference method or series data at the same J/Re.
5. Run mesh sensitivity after the force accounting and geometry convention are correct.

## Decision

Do not promote this case to DOE/RSO yet. The CAESES-to-Fluent pipeline is usable, but the CFD baseline needs a blade/hub force-accounting gate and probably a hub/gearcase geometry decision first.

## Next Step

Create a focused blade-only versus full-prop acceptance gate:

- keep the existing full geometry and split wall labels,
- calculate accepted performance from blade wall only and total prop wall separately,
- add a hub axial-force threshold,
- decide whether to remodel the hub as a realistic outboard hub/gearcase environment or exclude non-propulsive hub axial load from propeller performance coefficients.
