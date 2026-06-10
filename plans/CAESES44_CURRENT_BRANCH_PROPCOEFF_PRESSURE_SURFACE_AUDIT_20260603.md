# CAESES44 Current Branch Prop-Coefficient Pressure Surface Audit - 2026-06-03

Status: `CURRENT_BRANCH_PROPCOEFF_PRESSURE_SURFACE_AUDIT_PASS_ZERO_ITER_REPORTING_ONLY`

## Source

Run directory:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_propcoeff_pressure_audit_20260603_001`

Run summary:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_propcoeff_pressure_audit_20260603_001\openprop_axial_pressure_force_audit_run_summary.json`

Audit summary:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_propcoeff_pressure_audit_20260603_001\openprop_axial_pressure_force_audit_summary.json`

Input case:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\op_0057_mrf_smoke.cas.h5`

## Result

The no-iteration prop-coefficient pressure surface audit completed successfully from the current zero-iteration setup case.

| Item | Value |
|---|---:|
| Exit code | `0` |
| Timed out | `false` |
| Duration sec | `100.96` |
| Processor count | `6` |
| Requested prop surfaces missing | `0` |
| Field-data face count | `15490` |
| Native reduction area m2 | `0.1245808001928815` |
| Field-data normal area m2 | `0.041159527489338224` |
| Area scale | `3.026779163710087` |
| Errors | `0` |
| Warnings | `0` |

## Surfaces Used

| Surface | Faces | Normal area m2 |
|---|---:|---:|
| `rotating_fluid-solid:1-stationary_fluid-solid_293` | `12716` | `0.02847050463973353` |
| `rotating_fluid-solid:1-stationary_fluid-solid_293:007` | `2774` | `0.012689022849604693` |

These are the cleaned blade and hub prop-coefficient walls from the current zero-iteration MRF setup audit. Stationary `gearcase_wall` surfaces remain excluded from prop-only coefficient and shaft-torque reporting.

## Native Reductions

| Metric | Value |
|---|---:|
| Native pressure force X N | `7.13624818753656E-14` |
| Native pressure force Y N | `5.54207242069391E-15` |
| Native pressure force Z N | `3.33055948737165E-14` |
| Native viscous force X/Y/Z N | `0.0, 0.0, 0.0` |
| Native total force X N | `7.13624818753656E-14` |
| Native pressure moment is not accepted as a load validation | zero-iteration field |

Manual selected pressure-force totals are also near zero because the source field is initialized, not solved:

| Metric | Raw N | Area-scaled N |
|---|---:|---:|
| Pressure force X | `7.22336886896878E-14` | `2.18635423843868E-13` |
| Pressure force Y | `2.32419959924789E-14` | `7.03483891930685E-14` |
| Pressure force Z | `4.89081741563434E-14` | `1.48034242471524E-13` |

## Decision

This passes the current prop-coefficient reporting-surface gate. It proves the cleaned blade/hub coefficient walls can be queried directly without broad all-wall enumeration, and it confirms that no stale/default prop-wall surface list was used.

It does not validate pressure loading, KT/KQ/eta, wall `y+`, or convergence because the source case is zero-iteration initialized.

## Next Action

Keep using preselected surface lists for future pressure/load audits. The next CFD-related gate should use the same compact prop-only and installed-wall surface contract on a solved checkpoint whose load monitors, mass balance, and outlet behavior are acceptable.
