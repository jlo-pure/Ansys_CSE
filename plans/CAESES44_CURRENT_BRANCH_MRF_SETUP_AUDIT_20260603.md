# CAESES Current Branch MRF Setup Audit

Status: `MRF_SETUP_ZERO_ITER_PASS_NO_CONVERGENCE_RELEASE`

Evidence:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\openprop_pyfluent_mrf_summary.json`

This is a zero-iteration setup audit from the current large-domain rounded-tip mesh. It proves setup mechanics only. It does not release the first-order initializer, second-order continuation, DOE, RSO, or optimization.

## Setup Evidence

| Check | Result |
|---|---|
| source mode | `mesh_setup` |
| mesh path | `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5` |
| mesh bytes | `757214249` |
| domain topology request | `full` |
| processor count | `12` |
| operating point | `outboard_15x23_29mph_1520rpm` |
| diameter | `0.381 m` |
| inlet velocity | `12.96416 m/s` |
| omega | `159.174027781883 rad/s` |
| axial flow direction | `minus-x-to-plus-x` |
| velocity formulation | `absolute` |
| pressure scheme request | `presto` |
| momentum scheme request | `first-order-upwind` |
| prop wall mode | `relative-zero` |
| fluid material gate | `water-liquid`, pass |
| setup iterations | `0` |
| setup errors | none |

## Load Accounting

| Check | Result |
|---|---|
| prop coefficient mode | `blade_hub_groups` |
| prop coefficient surfaces | `2` |
| blade group surfaces | `1` |
| hub group surfaces | `1` |
| gearcase wall surfaces | `4` |
| full-system wall surfaces | `6` |
| gearcase included in shaft torque | `false` |
| zero-iteration inlet mass flow | `147532.9555787464 kg/s` |
| zero-iteration outlet mass flow | `-147515.3306616389 kg/s` |
| zero-iteration mass imbalance | `0.011946427181878931%` |

Decision: the current Fluent setup path can assign material, MRF, inlet/outlet, prop-wall motion, stationary installed-wall behavior, and separated prop-only versus installed-load reporting at zero iterations. The stationary nosecone/gearcase is excluded from prop-only coefficients and shaft torque.

## Remaining Blocker

The accepted setup audit does not fix the current physics blocker. The first-order initializer gate still reports persistent pressure-outlet reverse flow up to `62.9%` outlet area and no accepted KT/KQ/eta evidence:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json`

Next action: keep DOE/RSO and more CFD iterations blocked. Use the current source-section audit, STEP-axis audit, and this zero-iteration setup audit to inspect handedness, pressure-side orientation, pressure reference, wall motion, and outlet/domain behavior before another solve.
