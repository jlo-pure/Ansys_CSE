# CAESES 15x23P User TIP015 Hub-Split MRF Continuation - 2026-05-30

## Scope

Continue the current meshable user-edited CAESES branch after the `TIP_PARAMETER` meshability bracket. This is the branch that uses the latest native CAESES parameter set with `TIP_PARAMETER=0.15`; it is separate from the earlier `pitch23_native` 400-iteration chain. This note now covers the monitored continuation through `350` cumulative iterations.

The goal is to test whether the high thrust/efficiency result is only a short-run transient before any further native CAESES geometry sweep or DOE/RSO work.

## Source

- CAESES source project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_user_tip015_ztox_no_bl_volume_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- Initial 50-iteration restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_hubsplit_wallfn_reke_fo_it50_20260530_001\op_0057_mrf_smoke.cas.h5`
- Continuation 50 to 150: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from50_20260530_001`
- Continuation 150 to 250: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from150_20260530_001`
- Continuation 250 to 350: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from250_20260530_001`

## Setup

| Setting | Value |
|---|---|
| Operating point | `outboard_15x23_29mph_1520rpm` |
| Inlet speed | `12.96416 m/s` |
| Omega | `159.174027781883 rad/s` |
| Advance ratio | `1.34315789473684` |
| Domain topology | full 360 degree |
| Prop wall mode | `relative-zero` |
| Viscous model | realizable k-epsilon, standard wall functions |
| Pressure scheme | second-order |
| Momentum scheme | first-order upwind |
| Implicit body force | enabled |
| Processor count | `5`, from `floor(346328 / 60000)` |

Restart wall classification is deterministic:

- prop walls: `rotating_fluid-solid:16`, `rotating_fluid-solid:16:003`
- blade wall: `rotating_fluid-solid:16`
- hub/root wall: `rotating_fluid-solid:16:003`

## Monitor Trend

| Cumulative iter | Fx N | Pressure Fx N | Mx N m | absKT | absKQ | absEta0 | Mass imbalance % | Blade Fx N | Hub/root Fx N |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `10` | `12983.28` | `12958.20` | `-921.74` | `0.961795` | `0.179217` | `1.147229` | `0.001362` |  |  |
| `20` | `19070.31` | `19039.40` | `-1312.17` | `1.412718` | `0.255131` | `1.183695` | `0.000709` |  |  |
| `30` | `24909.28` | `24867.65` | `-1779.73` | `1.845266` | `0.346040` | `1.139936` | `0.000390` |  |  |
| `40` | `28779.77` | `28730.54` | `-2137.70` | `2.131990` | `0.415643` | `1.096508` | `0.000523` |  |  |
| `50` | `30341.60` | `30290.17` | `-2316.04` | `2.247690` | `0.450318` | `1.067000` | `0.001251` |  |  |
| `75` | `28154.81` | `28109.47` | `-2240.05` | `2.085693` | `0.435542` | `1.023688` | `0.001284` | `24070.59` | `4084.22` |
| `100` | `25085.18` | `25046.64` | `-2038.29` | `1.858297` | `0.396314` | `1.002358` | `0.000523` | `21773.84` | `3311.34` |
| `125` | `23236.23` | `23199.72` | `-1908.24` | `1.721327` | `0.371028` | `0.991754` | `0.000324` | `20383.43` | `2852.80` |
| `150` | `21785.31` | `21749.44` | `-1790.45` | `1.613844` | `0.348125` | `0.991000` | `0.000001` | `19131.55` | `2653.76` |
| `175` | `20688.44` | `20652.65` | `-1688.80` | `1.532589` | `0.328360` | `0.997752` | `0.000029` | `18053.84` | `2634.60` |
| `200` | `19968.72` | `19932.45` | `-1621.09` | `1.479272` | `0.315195` | `1.003265` | `0.000106` | `17333.51` | `2635.20` |
| `225` | `19497.14` | `19460.41` | `-1580.91` | `1.444338` | `0.307383` | `1.004470` | `0.000127` | `16897.19` | `2599.95` |
| `250` | `19159.90` | `19123.13` | `-1554.46` | `1.419355` | `0.302240` | `1.003890` | `0.000130` | `16605.72` | `2554.18` |
| `275` | `18896.49` | `18859.97` | `-1534.81` | `1.399842` | `0.298420` | `1.002764` | `0.000145` | `16387.87` | `2508.62` |
| `300` | `18685.72` | `18649.53` | `-1520.05` | `1.384228` | `0.295550` | `1.001206` | `0.000179` | `16223.94` | `2461.78` |
| `325` | `18512.39` | `18476.57` | `-1508.49` | `1.371388` | `0.293303` | `0.999519` | `0.000188` | `16096.18` | `2416.21` |
| `350` | `18364.45` | `18328.97` | `-1498.78` | `1.360429` | `0.291415` | `0.997956` | `0.000171` | `15990.02` | `2374.43` |

## Decision

The current `TIP_PARAMETER=0.15` branch is no longer just an impulsive-start or short-run convergence failure. It has nearly flattened, but it has flattened at a physically implausible open-water operating point.

Evidence:

- `absKT` dropped from `2.247690` at iteration `50` to `1.360429` at iteration `350`.
- The last 25-iteration `absKT` movement is `-0.80%`, so blind continuation is no longer the best next use of solver time.
- Mass imbalance is excellent by this point, around `0.00017%` of inlet.
- The load remains pressure dominated: at iteration `350`, pressure Fx is `18328.97 N` versus viscous Fx `35.48 N`.
- Hub/root force is not the main cause: at iteration `350`, blade Fx is `15990.02 N` and hub/root Fx is `2374.43 N`.
- The user clarified that the physical hub is a flat-face geometry with a center hole rather than a nose cone. That matters for hub/root drag and static pressure recovery, so keep the hub/root split in every report. However, the current split-load evidence still points to blade-dominant axial load, not a hub-only artifact.
- `absEta0` remains about `0.998`, which is still not acceptable as an open-water efficiency result because the thrust/torque ratio is too close to the physical limit after convergence.

Industry-standard decision: DOE/RSO remains blocked. Stop blind convergence continuation on this branch and run a controlled physics/setup diagnostic on the same current geometry. A broad native CAESES parameter sweep would be premature because the CFD baseline is nearly converged but still physically implausible.

## Next Gate

Use this restart only if another bounded continuation is needed:

```text
C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from250_20260530_001\op_0057_mrf_smoke.cas.h5
```

The same-geometry control has now been run and is recorded in:

```text
C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_OMEGA_CONVENTION_CONTROL_20260530.md
```

That control shows the current result is not a simple convergence-only issue or omega-sign-only issue. The source-section and exported-surface geometry audits are now complete and do not show a gross pitch-loss or mirrored-blade failure:

- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_CURRENT_SOURCE_SECTION_AUDIT_20260530.md`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_SURFACE_SECTION_ORIENTATION_AUDIT_20260530.md`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_PRESSURE_SIDE_HANDEDNESS_AUDIT_20260530.md`

Next gate: keep the flat-face/center-hole hub note visible in split-load reporting, but move the blocker to a CFD setup audit: force sign convention, pressure/reference frame, inlet/outlet/domain blockage, rotating-wall relative velocity, and mesh resolution.
