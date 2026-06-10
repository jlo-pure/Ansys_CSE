# CAESES 15x23P Native Low-Omega Sweep

**Date:** 2026-05-29  
**Status:** PASS as a kinematic diagnostic; FAIL as CFD validation evidence.

## Purpose

Run the accepted native full-360 mesh at `10%` operating omega while holding geometry, mesh, inlet speed, turbulence model, wall treatment, and solver numerics fixed. Compare it against the zero-omega control and the full-omega 400-iteration branch.

This is an industry-standard validation gate for a nonphysical rotating-machinery baseline: before using CAESES parameters for DOE/RSO, verify whether the integrated prop-wall load changes smoothly with rotational speed or jumps because of MRF/interface/frame setup.

## Source

- Mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- 10% omega run: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_omega010_fo_it50_20260529_001`
- 10% omega axial-force audit: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_omega010_fo_it50_axial_pressure_force_20260529_001`
- Processor count: `5`
- Iterations: `50`
- Axial inlet velocity: `12.96416 m/s`
- Omega: `15.9174027781883 rad/s`
- Model controls: realizable k-epsilon, first-order momentum, second-order pressure, implicit body force enabled, relative-zero prop wall.

## Three-Point Comparison

| Case | Omega fraction | Omega rad/s | Pressure Force X | Manual pressure Force X | Moment X | Pressure AW | y+ AW | Mass imbalance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| zero omega | `0.0` | `0` | `5009.41 N` | `4917.44 N` | `-331.09 N m` | `-38311 Pa` | `295.28` | `0.000047%` |
| 10% omega | `0.1` | `15.9174` | `5278.99 N` | `5179.65 N` | `-346.25 N m` | `-37705 Pa` | `276.63` | `0.000150%` |
| full omega | `1.0` | `159.1740` | `18266.80 N` | `17897.30 N` | `-1497.80 N m` | `-139492 Pa` | `558.87` | `0.000009%` |

Derived ratios:

- `10% omega / zero omega` pressure force X: `1.0538x`
- `full omega / zero omega` pressure force X: `3.6465x`
- `full omega / 10% omega` pressure force X: `3.4603x`
- `10% omega - zero omega`: `269.57 N`
- `full omega - zero omega`: `13257.39 N`

The zero-to-10% step is smooth and small. The full-speed branch is a large nonlinear amplification.

## Radial Pressure-Force Distribution

| Band | Zero omega | 10% omega | Full omega |
|---|---:|---:|---:|
| hub to 0.30R | `1200.00 N` | `1341.34 N` | `2153.28 N` |
| 0.30-0.50R | `709.01 N` | `713.23 N` | `2879.72 N` |
| 0.50-0.80R | `2017.59 N` | `2086.96 N` | `7887.61 N` |
| 0.80-0.90R | `630.69 N` | `654.23 N` | `2907.14 N` |
| 0.90-1.02R | `360.15 N` | `383.90 N` | `2069.55 N` |

The low-speed increase is modest in every radial band. The full-speed increase is strongest over the main blade span and outer span, especially `0.50-0.90R`.

## Decision

Keep DOE/RSO blocked.

The current native CAESES geometry automation remains useful, but the CFD baseline is not validated. The low-omega sweep narrows the anomaly:

- It is not a simple force-report error because face-normal pressure integration continues to match Fluent's native force report.
- It is not only a static fixed-blade drag issue because full rotation adds about `13.26 kN` of pressure force beyond the zero-omega control.
- It does not jump at `10%` omega, so the failure is likely tied to high rotational incidence/loading, MRF frame/interface behavior at operating omega, or the effective blade incidence from pitch/camber/chord, not a low-speed setup discontinuity.

## Next Gate

Run an intermediate omega point, preferably `50%` operating omega, on the same mesh and same solver settings.

Expected interpretation:

1. If `50%` omega remains near the zero/10% family, the jump is concentrated near full-speed MRF/high-incidence behavior.
2. If `50%` omega is already much higher, fit a pressure-force-vs-omega trend and compare against expected dynamic-pressure scaling.
3. If the curve is smooth but too high, the next native CAESES knob should be a small pitch/camber incidence control, not broad DOE.
4. If the curve has a setup discontinuity, focus on MRF/interface/frame setup before further CAESES geometry changes.

Do not proceed to DesignXplorer/RSO until the full-speed baseline is physically plausible.
