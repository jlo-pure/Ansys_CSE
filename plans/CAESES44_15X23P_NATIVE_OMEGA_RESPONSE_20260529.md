# CAESES 15x23P Native Omega Response

**Date:** 2026-05-29  
**Status:** PASS as an omega-response diagnostic; FAIL as CFD validation evidence.

## Purpose

Extend the accepted native full-360 mesh controls from zero and `10%` omega to `50%` omega, then compare against the full-speed wall-function branch. Geometry, mesh, inlet speed, turbulence model, wall treatment, and solver numerics were held fixed for the fresh zero/10/50% mesh-start runs.

This is the appropriate industry-standard gate before CAESES DOE/RSO: establish whether the nonphysical pressure thrust is a report/setup discontinuity or a repeatable load response to rotational speed.

## Source

- Mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- Zero omega run: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_zeroomega_fo_it50_20260529_001`
- `10%` omega run: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_omega010_fo_it50_20260529_001`
- `50%` omega run: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_omega050_fo_it50_20260529_001`
- Full omega reference: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_monitored_20260529_001`
- `50%` omega axial-force audit: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_omega050_fo_it50_axial_pressure_force_20260529_001`
- Processor count: `5`
- Axial inlet velocity: `12.96416 m/s`

## Four-Point Comparison

| Case | Omega fraction | Omega rad/s | Pressure Force X | Manual Pressure Force X | Moment X | Pressure AW | y+ AW | Mass imbalance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| zero omega | `0.0` | `0` | `5009.41 N` | `4917.44 N` | `-331.09 N m` | `-38311 Pa` | `295.28` | `0.000047%` |
| 10% omega | `0.1` | `15.9174` | `5278.99 N` | `5179.65 N` | `-346.25 N m` | `-37705 Pa` | `276.63` | `0.000150%` |
| 50% omega | `0.5` | `79.5870` | `12462.05 N` | `12219.15 N` | `-889.03 N m` | `-116591 Pa` | `352.82` | `0.000361%` |
| full omega | `1.0` | `159.1740` | `18266.80 N` | `17897.30 N` | `-1497.80 N m` | `-139492 Pa` | `558.87` | `0.000009%` |

Derived pressure-force ratios:

- `10% / zero`: `1.0538x`
- `50% / zero`: `2.4877x`
- `full / zero`: `3.6465x`
- `50% / 10%`: `2.3607x`
- `full / 50%`: `1.4658x`

Pressure-force increments:

- `10% - zero`: `269.57 N`
- `50% - 10%`: `7183.07 N`
- `full - 50%`: `5804.75 N`

## Radial Pressure-Force Distribution

| Band | Zero omega | 10% omega | 50% omega | Full omega |
|---|---:|---:|---:|---:|
| hub to 0.30R | `1200.00 N` | `1341.34 N` | `2733.51 N` | `2153.28 N` |
| 0.30-0.50R | `709.01 N` | `713.23 N` | `1877.98 N` | `2879.72 N` |
| 0.50-0.80R | `2017.59 N` | `2086.96 N` | `5014.19 N` | `7887.61 N` |
| 0.80-0.90R | `630.69 N` | `654.23 N` | `1600.31 N` | `2907.14 N` |
| 0.90-1.02R | `360.15 N` | `383.90 N` | `993.15 N` | `2069.55 N` |

The main-span and outer-span bands increase strongly between `10%` and `50%` omega, then continue increasing to full speed. The hub load is already high at `50%`, but the full-speed excess is dominated by `0.30-1.02R`, especially `0.50-0.90R`.

## Interpretation

The result no longer looks like a late, full-speed-only setup discontinuity. The load begins ramping hard by `50%` omega and continues at full speed. That points toward high rotational incidence/loading, pitch/camber/chord incidence mismatch, or MRF/frame behavior that grows with rotational speed.

This does **not** clear the baseline for optimization. The face-normal integrations consistently match Fluent's native force reports, so the pressure thrust is real in the solver. The problem is that the solved pressure loading is not physically plausible for the intended outboard propeller operating point.

## Decision

Keep DOE/RSO blocked.

The native CAESES geometry-control and Workbench ACT bridge are usable, but design optimization should not begin until this omega-response family is reconciled with a credible baseline.

## Next Gate

Run a same-mesh incidence/pitch control rather than another omega point:

1. Use native CAESES/Workbench parameter control to make one small pitch-reduction or camber-reduction copy, not a broad DOE.
2. Mesh and run only a short same-setup MRF check.
3. Compare pressure-force response at full omega against the current baseline.
4. If pressure force drops strongly, move into a controlled pitch/camber calibration sweep.
5. If it does not, return to MRF/frame/interface setup diagnostics.

This keeps the workflow aligned with industry practice: validate physics response with single-factor controls before DOE/RSO.
