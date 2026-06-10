# CAESES44 Current Branch Installed Load Surface Audit - 2026-06-03

Status: `CURRENT_BRANCH_INSTALLED_LOAD_SURFACE_AUDIT_PASS_ZERO_ITER_REPORTING_ONLY`

## Source

This gate verifies the explicit prop-only, gearcase-only, and full-system surface sets from the current zero-iteration MRF setup. It is a reporting-surface and load-accounting gate only; it is not a pressure-load or KT/KQ/eta validation because all inputs are zero-iteration initialized fields.

Input case for all three audits:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\op_0057_mrf_smoke.cas.h5`

## Audit Runs

| Surface set | Run directory | Duration sec | Surfaces | Faces | Missing surfaces | Errors | Warnings |
|---|---|---:|---:|---:|---:|---:|---:|
| Prop coefficient | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_propcoeff_pressure_audit_20260603_001` | `100.96` | `2` | `15490` | `0` | `0` | `0` |
| Gearcase installed | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_gearcase_pressure_audit_20260603_001` | `123.41` | `4` | `1870` | `0` | `0` | `0` |
| Full installed system | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_fullsystem_pressure_audit_20260603_001` | `147.02` | `6` | `17360` | `0` | `0` | `0` |

## Surface Contract

Prop-only coefficient and shaft-torque surfaces:

- `rotating_fluid-solid:1-stationary_fluid-solid_293`
- `rotating_fluid-solid:1-stationary_fluid-solid_293:007`

Stationary installed gearcase surfaces:

- `gearcase_solid-solid-stationary_fluid-solid`
- `gearcase_solid-solid-stationary_fluid-solid-shadow`
- `gearcase_solid-solid:1`
- `rotating_fluid-solid:1-stationary_fluid-solid_292`

Full installed system:

- the two prop-only coefficient surfaces plus the four gearcase installed surfaces.

## Native Reduction Check

| Surface set | Native pressure Fx N | Native pressure Fy N | Native pressure Fz N | Native reduction area m2 |
|---|---:|---:|---:|---:|
| Prop coefficient | `7.1362481875365562E-14` | `5.542072420693909E-15` | `3.3305594873716511E-14` | `0.1245808001928815` |
| Gearcase installed | `4.8288108844899011E-14` | `3.0686689213097359E-28` | `-3.0603858818049149E-27` | `0.112019626343695` |
| Full installed system | `1.1965059072026429E-13` | `5.5420724206942158E-15` | `3.3305594873713451E-14` | `0.2366004265365766` |

The full-system native pressure `Fx` equals the prop-only plus gearcase-only `Fx` to roundoff. This proves separated installed-load accounting can be reproduced with explicit surface lists and without broad all-wall enumeration.

## Decision

This passes the current installed-load reporting-surface gate:

- prop-only surfaces are explicit and separate from installed gearcase surfaces
- gearcase surfaces are queryable as a separate installed group
- full-system installed loads are queryable as the union of the two groups
- no stale default wall list was used
- no requested surfaces were missing

This does not validate pressure loading, wall `y+`, convergence, or KT/KQ/eta because the source field is zero-iteration initialized.

## Next Action

Use this explicit surface contract for the next solved checkpoint. Do not run DOE/RSO. The next CFD gate should be a diagnostic-driven short initializer or near-wall probe that proves load monitors, mass balance, outlet behavior, and wall `y+` before accepting any coefficient values.
