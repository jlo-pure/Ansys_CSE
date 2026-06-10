# CAESES 15x23P Native Zero-Omega Control

**Date:** 2026-05-29  
**Status:** PASS as a kinematic control; FAIL as CFD validation evidence.

## Purpose

Run the accepted native full-360 mesh at the same axial inlet speed but with `OmegaRadS=0`. This separates a pure axial-flow fixed-blade pressure/drag load from the rotating MRF propeller load.

This follows the industry-standard troubleshooting sequence: when a rotating-machinery baseline gives nonphysical thrust/efficiency, hold geometry and mesh fixed, remove rotation, and verify whether the pressure force collapses before changing design variables.

## Source

- Mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- Zero-omega run: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_zeroomega_fo_it50_20260529_001`
- Zero-omega axial-force audit: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_zeroomega_fo_it50_axial_pressure_force_20260529_001`
- Processor count: `5`
- Iterations: `50`
- Axial inlet velocity: `12.96416 m/s`
- Omega: `0 rad/s`
- Model controls: realizable k-epsilon, first-order momentum, second-order pressure, implicit body force enabled, relative-zero prop wall.

## Total Load Comparison

| Case | Omega rad/s | Iterations | Force X | Pressure Force X | Moment X | Pressure AW | y+ AW | Mass imbalance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 400-iteration rotating branch | `159.1740` | `400 cumulative` | `18301.66 N` | `18266.80 N` | `-1497.80 N m` | `-139492 Pa` | `558.87` | `0.000009%` |
| zero-omega control | `0` | `50` | `5022.00 N` | `5009.41 N` | `-331.09 N m` | `-38311 Pa` | `295.28` | `0.000047%` |

Relative to the rotating branch:

- pressure force X dropped by `72.58%`
- total force X dropped by `72.56%`
- absolute moment X dropped by `77.89%`

The control confirms rotation strongly amplifies the bad pressure load, but it does **not** make the fixed-blade axial pressure load disappear.

## Face-Normal Audit Check

The no-iteration axial pressure-force audit on the zero-omega case/data reproduced Fluent's native pressure-force report:

| Metric | Value |
|---|---:|
| Fluent native pressure force X | `5009.41 N` |
| Fluent native total force X | `5022.00 N` |
| Manual area-scaled pressure force X | `4917.44 N` |
| Manual / native pressure force X | `98.16%` |
| Area scale | `2.997779` |
| Manual area-scaled pressure moment X | `-318.98 N m` |

The force-report path remains consistent. The high load is a real pressure-wall integration, not a report-definition artifact.

## Zero-Omega Radial Distribution

| Band | Scaled pressure force X | Share of native pressure force X | Pressure AW | y+ AW | Min OQ |
|---|---:|---:|---:|---:|---:|
| all wall | `4917.44 N` | `98.16%` | `-38311 Pa` | `295.28` | `0.2001` |
| 0.50-0.80R | `2017.59 N` | `40.28%` | `-20489 Pa` | `267.93` | `0.2061` |
| hub to 0.30R | `1200.00 N` | `23.95%` | `-54773 Pa` | `377.90` | `0.3705` |
| 0.30-0.50R | `709.01 N` | `14.15%` | `-39255 Pa` | `208.33` | `0.2362` |
| 0.80-0.90R | `630.69 N` | `12.59%` | `-19077 Pa` | `215.93` | `0.2942` |
| 0.90-1.02R | `360.15 N` | `7.19%` | `-21759 Pa` | `139.00` | `0.2001` |

The main-span `0.50-0.80R` band is still the largest contributor, but the hub/root share grows substantially without rotation.

## Decision

Keep DOE/RSO blocked.

This control rejects a pure "Fluent force report is wrong" explanation and rejects a pure "rotation alone creates the entire anomaly" explanation. The rotating case is still pressure-dominated and nonphysical, while the zero-omega case still has a large fixed-blade axial pressure/drag load at `29 mph`.

The next useful CFD gate is a low-cost incidence/kinematic sweep on the same accepted mesh, not another CAESES visual geometry tweak:

1. Run one near-zero or low-omega case, such as `10%` of operating omega, with the same inlet speed.
2. Compare pressure force X vs omega to see whether load scales smoothly or jumps nonlinearly.
3. If the load is already high at low omega, attack pitch/incidence/camber/chord or flow-direction convention.
4. If the load jumps only near full omega, focus on rotating-frame/interface/MRF setup.

Only after that should native CAESES parameters be adjusted for CFD performance.
