# CAESES 15x23P User TIP015 Omega and Convention Control - 2026-05-30

## Scope

Run same-geometry controls on the current meshable user-edited CAESES branch with `TIP_PARAMETER=0.15`.

This diagnostic follows the 350-iteration continuation in `plans\CAESES44_USER_TIP015_HUBSPLIT_MRF_CONTINUATION_20260530.md`. The goal is to separate static blockage/hub drag, rotation-driven blade loading, and simple sign-convention errors before any DOE/RSO work.

## Fixed Setup

| Setting | Value |
|---|---|
| Mesh | `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_user_tip015_ztox_no_bl_volume_mesh_20260529_001\op_0057_volume_mesh.msh.h5` |
| Diameter | `0.381 m` |
| Inlet speed | `12.96416 m/s` |
| Full omega | `159.174027781883 rad/s` |
| Domain topology | full 360 degree |
| Iterations | `50` from mesh setup for each screen |
| Processor count | `5`, from `floor(346328 / 60000)` |
| Viscous model | realizable k-epsilon, standard wall functions |
| Pressure / momentum | second-order pressure, first-order momentum |
| Prop wall mode | `relative-zero` |
| Wall split | Fluent hub-axis register split into blade wall and hub/root wall |

For `minus-x-to-plus-x` inflow, expected propulsive force on the propeller is `-X`.
For `plus-x-to-minus-x` inflow, expected propulsive force on the propeller is `+X`.

## Runs

| Run | Local summary |
|---|---|
| zero omega | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_zeroomega_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json` |
| 10 percent omega | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_omega010_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json` |
| 50 percent omega | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_omega050_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json` |
| 100 percent negative omega, default flow | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_negomega_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json` |
| 100 percent positive omega, reverse flow | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_revflow_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json` |
| 100 percent negative omega, reverse flow | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_revflow_negomega_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json` |
| 100 percent positive omega, default-flow 350-iter reference | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from250_20260530_001\openprop_pyfluent_mrf_summary.json` |
| zero omega, reverse flow | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_zeroomega_revflow_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json` |

## Omega Response

These rows use the default `minus-x-to-plus-x` inflow and fixed `12.96416 m/s` inlet speed.

| Case | Omega % | Fx N | Expected thrust N | Pressure Fx N | Mx N m | Blade Fx N | Hub/root Fx N | Mass imbalance % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| zero omega | `0` | `4959.43` | `-4959.43` | `4946.50` | `-326.34` | `3742.62` | `1216.80` | `0.000031` |
| low omega | `10` | `5234.46` | `-5234.46` | `5221.06` | `-341.51` | `3873.70` | `1360.76` | `0.000110` |
| mid omega | `50` | `12357.19` | `-12357.19` | `12333.47` | `-879.15` | `9565.83` | `2791.36` | `0.000465` |
| full omega, iteration 50 | `100` | `30341.60` | `-30341.60` | `30290.17` | `-2316.04` |  |  | `0.001251` |
| full omega, iteration 350 reference | `100` | `18364.45` | `-18364.45` | `18328.97` | `-1498.78` | `15990.02` | `2374.43` | `0.000171` |

Interpretation:

- The static/body-drag baseline is real: zero omega still produces about `4.96 kN` in the drag direction.
- The reverse-flow zero-omega control produces `Fx=-5179.23 N`, also in the drag direction for that flow. This clears the signed drag baseline for both inlet/outlet choices.
- The static load is not large enough to explain the converged full-speed value by itself. The full-speed reference remains about `13.41 kN` above the zero-omega control.
- The force remains pressure dominated in every case.
- The hub/root contribution matters, especially for the user's flat-face hub with a center hole, but the dominant full-speed load is still blade wall load.

## Convention Matrix

These rows use full magnitude omega and fixed `12.96416 m/s` inlet speed.

| Case | Flow direction | Omega sign | Fx N | Expected thrust sign | Expected thrust N | Propulsive by expected sign? | absKT | absKQ | absEta0 |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| default flow, +omega | `minus-x-to-plus-x` | `+` | `30341.60` | `-X` | `-30341.60` | no | `2.247690` | `0.450318` | `1.067000` |
| default flow, -omega | `minus-x-to-plus-x` | `-` | `10734.92` | `-X` | `-10734.92` | no | `0.795237` | `0.137846` | `1.233246` |
| reverse flow, +omega | `plus-x-to-minus-x` | `+` | `-9751.16` | `+X` | `-9751.16` | no | `0.722361` | `0.125048` | `1.234882` |
| reverse flow, -omega | `plus-x-to-minus-x` | `-` | `-30282.45` | `+X` | `-30282.45` | no | `2.243308` | `0.396032` | `1.210893` |

## Decision

This is not just a scalar sign or omega-sign bug. All four full-speed convention screens produce force opposite the expected propulsive direction for the chosen inlet direction. The absolute-value coefficients (`absKT`, `absKQ`, `absEta0`) are therefore misleading: they make a drag/brake result look like an impossible propulsive result.

The reverse-flow zero-omega control confirms the interpretation: zero omega always follows the flow drag direction (`+X` for `minus-x-to-plus-x`, `-X` for `plus-x-to-minus-x`), and each full-speed convention case stays on that same drag-side sign instead of crossing into expected propulsive thrust.

Industry-standard decision: do not start DOE/RSO, and do not spend more time blindly continuing the current MRF baseline. The follow-up CAESES source and exported-surface audits now pass pitch sign and approximate pitch magnitude, so the remaining blocker should be treated as CFD setup/reference-frame/boundary-condition or mesh quality rather than a simple CAESES pitch-loss issue.

The flat-face hub with a center hole should remain in the physical model and in split-load reporting, but it is not the primary blocker because the full-speed load is blade dominated.

## Next Gate

Completed follow-up audit artifacts:

- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_CURRENT_SOURCE_SECTION_AUDIT_20260530.md`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_SURFACE_SECTION_ORIENTATION_AUDIT_20260530.md`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_PRESSURE_SIDE_HANDEDNESS_AUDIT_20260530.md`

Next gate: inspect the MRF setup against industry-standard open-water practice: inlet/outlet placement, pressure reference, rotating-wall relative velocity, force-sign convention, farfield/domain blockage, and mesh resolution. Do not start a CAESES DOE/RSO until that setup audit produces one physically plausible baseline.
