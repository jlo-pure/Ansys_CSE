# CAESES44 User Tip015 Blade/Full-Prop Acceptance Gate - 2026-05-30

## Decision

`DOE_BLOCKED_HUB_AXIAL_LOAD_CONTAMINATION`.

Hub axial force is too large relative to hub torque; do not use full-prop coefficients for optimization.

## Source

- Summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_wallgroup_reke_presto_so_iter500_20260530_001\openprop_pyfluent_mrf_summary.json`
- Run directory: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_wallgroup_reke_presto_so_iter500_20260530_001`
- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_wallgroup_reke_presto_so_iter500_20260530_001\op_0057_mrf_smoke.cas.h5`
- Operating point: `outboard_15x23_29mph_1520rpm`

## Load Accounting

| Group | Fx N | Mx N-m | abs KT | raw KQ | abs eta0 | Thrust Share % | Torque Share % | Surfaces |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `total_prop` | `16058.8` | `-1296.89` | `1.18963` | `-0.25216` | `1.00851` | `100` | `100` | `rotating_fluid-solid:16 rotating_fluid-solid:16:003` |
| `blade` | `13481.9` | `-1286.19` | `0.998731` | `-0.25008` | `0.853723` | `83.9533` | `99.1752` | `rotating_fluid-solid:16` |
| `hub` | `2576.9` | `-10.6962` | `0.190896` | `-0.00207971` | `19.6219` | `16.0467` | `0.824757` | `rotating_fluid-solid:16:003` |

## Checks

| Check | Result |
|---|---:|
| `summarySuccess` | `PASS` |
| `hasBladeHubGroups` | `PASS` |
| `massBalanceOk` | `PASS` |
| `totalEtaPhysical` | `FAIL` |
| `bladeEtaPhysical` | `PASS` |
| `hubAxialLoadSmall` | `FAIL` |
| `hubLowTorqueContamination` | `PASS` |
| `wallFunctionYplusOk` | `FAIL` |
| `loadTrendSettled` | `PASS` |

## Monitor Tail

| Cum Iter | Fx N | Mx N-m | abs KT | raw KQ | abs eta0 | Mass Imbalance % | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `425` | `16832` | `-1381.12` | `1.24691` | `-0.268537` | `0.992608` | `0.000111715` | `693.489` |
| `450` | `16216.7` | `-1312.78` | `1.20133` | `-0.25525` | `1.0061` | `5.66443e-05` | `746.346` |
| `475` | `16187.9` | `-1302.05` | `1.19919` | `-0.253162` | `1.01259` | `1.01544e-05` | `756.263` |
| `500` | `16058.8` | `-1296.89` | `1.18963` | `-0.25216` | `1.00851` | `2.2205e-07` | `749.285` |

## Interpretation

The separate wall groups are now usable for QA, but full-prop performance remains rejected when total `eta0 > 1` or when the hub produces meaningful axial force with negligible torque. In an open-water propeller coefficient set, that hub/nacelle axial load must be intentionally included as an appendage/system metric or excluded from propeller-only performance.

## Industry-Standard Sanity Check

Do not start DOE/RSO from a coefficient set whose full-prop efficiency is above unity or whose hub/nacelle contributes large non-propulsive axial load. Use blade-only and full-geometry coefficients side by side until the hub/gearcase modeling decision is explicit, then validate against reference open-water data before response-surface optimization.

## Next Step

For the current flat-face hub with center hole, build a comparison branch that either suppresses/excludes hub axial load from propeller coefficients or replaces the hub environment with a realistic outboard hub/gearcase/nacelle treatment, then rerun this gate before DOE.
