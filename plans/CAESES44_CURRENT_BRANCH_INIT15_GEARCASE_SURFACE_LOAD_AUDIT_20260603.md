# CAESES44 Current Branch Init15 Gearcase Surface Load Audit - 2026-06-03

Status: `INIT15_GEARCASE_SURFACE_PAIR_CANCELLATION_BLOCKS_CONVERGENCE`

## Scope

This note records the current 15-iteration first-order field-save diagnostic and the follow-on installed gearcase per-surface post-process audit. The audit is fresh to the current saved `.fdb`, current mesh, and current ACT-installed geometry handoff.

Active `.fdb`:

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Saved timestamp: `2026-06-03T06:13:26.9530494Z`

## Field-Save Initializer

Run:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_mrf_init15_savedfield_20260603_001\openprop_pyfluent_mrf_summary.json`

Remote run:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_mrf_init15_savedfield_20260603_001`

Input mesh:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5`

Result:

- exit code: `0`
- duration: `1749.12 s`
- source mode: `mesh_setup`
- processors: `12`
- iterations: `15`
- chunk iterations: `5`
- case/data written remotely
- local case/data copy skipped
- errors: none
- post-run process check: no matching `fluent`, `fl_mpi`, or `python`

Operating point:

- prop speed: `1520 rpm`
- omega: `159.174027781883 rad/s`
- advance speed: `29 mph = 12.96416 m/s`
- topology: full 360 degree
- axial flow direction: `minus-x-to-plus-x`

Final prop-only startup values:

| Iteration | Fx N | Mx N-m | expected KT | raw KQ | abs eta0 |
|---:|---:|---:|---:|---:|---:|
| `5` | `-2631.457512119578` | `-353.9912448256472` | `0.19493697338650104` | `-0.06882803990603463` | `0.6054468413239376` |
| `10` | `-3186.422523546196` | `-247.9550509239712` | `0.23604848636539416` | `-0.04821096676643417` | `1.0466526569409265` |
| `15` | `-1957.17693160808` | `-180.9185183739129` | `0.14498662648831734` | `-0.035176765483320084` | `0.8810879104198488` |

These are startup diagnostics only, not accepted performance values.

## Gearcase Per-Surface Audit

Post-process helper:

`C:\AI_projects\Ansys_CSE\tools\postprocess-openprop-gearcase-loads.py`

Completed audit:

`C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_gearcase_load_audit_20260603_003\gearcase_load_audit_summary.json`

CSV:

`C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_gearcase_load_audit_20260603_003\gearcase_load_audit.csv`

Result:

- success: true
- missing requested surfaces: none
- combined gearcase force: `[-2493.103835333983, 53.31481521248688, 53.39845780376159] N`

Per-surface axial force:

| Surface | Fx N | Pressure Fx N | Fraction of combined Fx |
|---|---:|---:|---:|
| `gearcase_solid-solid-stationary_fluid-solid` | `-107087.3484257846` | `-107088.7193508669` | `42.953424926819736` |
| `gearcase_solid-solid-stationary_fluid-solid-shadow` | `0.0` | `0.0` | `0.0` |
| `gearcase_solid-solid:1` | `0.0` | `0.0` | `0.0` |
| `rotating_fluid-solid:1-stationary_fluid-solid_292` | `104594.2445904506` | `104594.2445904506` | `-41.95342492681973` |

## Interpretation

The old `-110 kN` installed gearcase load is not a physical single installed-body drag value. The current field shows a large opposing pressure pair:

- one `gearcase_solid` wall reports about `-107 kN`
- the `_292` stationary-installed rotating-domain patch reports about `+105 kN`
- the combined gearcase report hides the issue by cancellation

This is a topology/accounting blocker. The installed gearcase load group currently includes at least one nonphysical internal, cap, or coupling surface, or a pressure-loaded surface pair that should not both be interpreted as wetted installed geometry.

## Decision

Do not run more iterations or convergence chunks from this setup. Do not release DOE/RSO.

The next action is a no-solve topology/wall-classification fix:

- identify whether `gearcase_solid-solid-stationary_fluid-solid` is an external wetted wall or an internal/coupling face
- identify whether `rotating_fluid-solid:1-stationary_fluid-solid_292` is a real stationary installed wetted patch or an interface/cap artifact
- update installed-load accounting to include only physical wetted stationary geometry
- rerun the zero-iteration MRF setup audit after the classification fix
- rerun a short first-order initializer only after the zero-iteration audit passes
