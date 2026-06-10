# CAESES 15x23P Native Wall-Function 400-Iteration Axial Pressure-Force Audit

**Date:** 2026-05-29  
**Status:** PASS as a no-iteration diagnostic; FAIL as CFD validation evidence.

## Purpose

Sample the saved 400-iteration native wall-function Fluent case/data without advancing the solution, then compute axial pressure force directly from face pressures and face-normal vectors.

This is the industry-standard gate after geometry, mesh, setup, and convergence checks: verify that the reported thrust is a real integrated wall-pressure load, then localize where it is coming from before changing design variables or starting DOE/RSO.

## Source

- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_pitch23_native_wallfn_reke_fo_it400_monitored_20260529_001\op_0057_mrf_smoke.cas.h5`
- Probe run: `C:\Users\ohara\codex_cse_runs\openprop_axial_pressure_force_audit\caeses44_pitch23_native_wallfn_reke_fo_it400_axial_pressure_force_20260529_001`
- Local mirror: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_axial_pressure_force_20260529_001`
- Wall surface: `rotating_fluid-solid:16`
- Processor count: `5`
- Iterations advanced: `0`

## Outputs

- `tools\run-openprop-axial-pressure-force-audit.py`
- `tools\invoke-openprop-axial-pressure-force-audit.ps1`
- `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_axial_pressure_force_20260529_001\openprop_axial_pressure_force_audit_summary.json`
- `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_axial_pressure_force_20260529_001\openprop_axial_pressure_force_audit_rows.csv`

## Method

The audit reads Fluent field data for prop-wall face centroids, face normals, pressure, y+, wall distance, velocity magnitude, cell volume, and orthogonal quality. It then computes:

`pressure force = pressure * face_normal_vector`

The field-data normal area is one blade-equivalent, while Fluent's native force report is full 360-degree / 3-blade. The audit therefore compares raw and area-scaled pressure-force totals.

## Native-vs-Manual Force Check

| Metric | Value |
|---|---:|
| Field-data face count | `26791` |
| Fluent native pressure force X | `18266.80 N` |
| Fluent native viscous force X | `34.86 N` |
| Fluent native total force X | `18301.66 N` |
| Fluent native reduction area | `0.1585876 m2` |
| Field-data normal area | `0.0529017 m2` |
| Area scale | `2.997779` |
| Selected normal sign | `+1` |
| Manual area-scaled pressure force X | `17897.30 N` |
| Manual pressure force X / native pressure force X | `97.98%` |
| Plus-normal vector error to native pressure force | `409.84 N` |
| Manual area-scaled pressure moment X | `-1439.56 N m` |

The direct face-normal integration reproduces Fluent's native pressure-force report closely enough for diagnosis. This rules out a missing wall surface or simple force-report selection error as the dominant cause.

## Radial Distribution

| Band | Scaled pressure force X | Share of native pressure force X | Area-weighted radius | y+ AW | Min OQ |
|---|---:|---:|---:|---:|---:|
| all wall | `17897.30 N` | `97.98%` | `0.0895 m` | `558.87` | `0.2001` |
| 0.50-0.80R | `7887.61 N` | `43.18%` | `0.1248 m` | `596.31` | `0.2061` |
| 0.80-0.90R | `2907.14 N` | `15.91%` | `0.1618 m` | `655.61` | `0.2942` |
| 0.30-0.50R | `2879.72 N` | `15.76%` | `0.0752 m` | `351.18` | `0.2362` |
| hub to 0.30R | `2153.28 N` | `11.79%` | `0.0455 m` | `601.54` | `0.3705` |
| 0.90-1.02R | `2069.55 N` | `11.33%` | `0.1798 m` | `436.33` | `0.2001` |

The highest single contributor is the main blade span from `0.50R` to `0.80R`, not the CAESES singular tip or one small bad feature.

## Axial Distribution

| Axial bin | Definition | Scaled pressure force X | Share |
|---|---|---:|---:|
| x_bin_06 | `0.0096 <= x < 0.0242 m` | `3370.42 N` | `18.45%` |
| x_bin_08 | `0.0389 <= x <= 0.0535 m` | `3200.79 N` | `17.52%` |
| x_bin_05 | `-0.0050 <= x < 0.0096 m` | `2906.62 N` | `15.91%` |
| x_bin_07 | `0.0242 <= x < 0.0389 m` | `2857.32 N` | `15.64%` |
| x_bin_04 | `-0.0196 <= x < -0.0050 m` | `2425.47 N` | `13.28%` |
| x_bin_03 | `-0.0343 <= x < -0.0196 m` | `2003.98 N` | `10.97%` |
| x_bin_02 | `-0.0489 <= x < -0.0343 m` | `810.04 N` | `4.43%` |
| x_bin_01 | `-0.0635 <= x < -0.0489 m` | `322.65 N` | `1.77%` |

All axial slices contribute positive axial pressure force. The load is not isolated to the nose, tail, hub face, or one axial discontinuity.

## Angular Symmetry

The strongest blade-sector bins are repeated every 120 degrees:

| Blade theta bin | Scaled pressure force X | Share |
|---|---:|---:|
| 240-270 deg | `2928.81 N` | `16.03%` |
| 0-30 deg | `2917.87 N` | `15.97%` |
| 120-150 deg | `2856.39 N` | `15.64%` |
| 150-180 deg | `2272.13 N` | `12.44%` |
| 30-60 deg | `2230.06 N` | `12.21%` |
| 270-300 deg | `2189.89 N` | `11.99%` |

The three-blade repetition is clean. This argues against a single defective blade, one bad periodic-style lobe, or a one-off CAD import artifact.

## Decision

Keep DOE/RSO blocked.

The audit confirms the high thrust is a real Fluent pressure-wall load and not a reporting artifact. It is broad, symmetric, and strongest over the main blade span. The CAESES native parameter system is working, but this result does not support another blind native geometry sweep as the next step.

The next CFD gate should be a low-cost kinematic/control restart on the same accepted native mesh:

1. Run a no-rotation or near-zero-rotation axial-flow control using the same wall and domain.
2. Confirm the pressure force collapses or changes sign as expected.
3. If it does not, inspect wall/frame/boundary force convention and domain setup before changing CAESES geometry.
4. If it does, the remaining issue is actual blade incidence/loading and should be attacked through native CAESES pitch/camber/chord controls with a very small single-factor sweep, not DOE/RSO.

This preserves the industry-standard order: validate baseline physics before optimizing parametric geometry.
