# CAESES44 Current Branch Mesh And MRF Zero Setup Confirmation - 2026-06-03

Status: `MESH_PREFLIGHT_AND_MRF_ZERO_SETUP_PASS_CURRENT_ACTCONFIRM`

## Scope

This note links the current saved CAESES source, the current Workbench ACT-installed geometry output, the prepared open-water domain STEP, the generated Fluent mesh, and the zero-iteration MRF setup audit.

Active `.fdb`:

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Saved timestamp: `2026-06-03T06:13:26.9530494Z`

## Geometry Handoff

ACT/SAT geometry proof:

`C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_current_branch_postgearcase_act_20260603_0148_bridge\baseline_installed_propeller_final.sat`

- bytes: `2756965`
- sha256: `3d4c32ab0c7093fee094d34803e0c400c8067fcab1d402718b232ce46daa16c4`

ACT/STEP geometry proof:

`C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_current_branch_postgearcase_act_20260603_0148_bridge\baseline_installed_propeller_final.step`

- bytes: `3812860`
- sha256: `6ea9d88338b06fd8445a6c6dd1ceafcfdfa12dc1ed9fbbf902cf33b46eee1467`

Production meshing input is the Boolean-prepared open-water fluid-domain STEP, not the raw prop-plus-gearcase solids:

`C:\Users\ohara\codex_cse_runs\caeses_installed_domain_inputs\current_branch_large_domain_roundtip_20260603_001\caeses44_15x23p_openwater_domain.step`

## Mesh Preflight

Mesh preflight gate:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json`

Mesh summary:

`C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_current_branch_large_domain_roundtip_mesh_bl_20260603_001\openprop_pyfluent_step_summary.json`

Volume mesh:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5`

- local copied mesh sha256: `a80fe045d087450837a8bfda3793e9d6a8dd97ba923ef57d0452c6f75c32e402`
- cells: `6,949,228`
- cell zones: `3`
- min orthogonal quality: `0.09`
- boundary layers: enabled on `rotating_fluid-solid`, 8 layers, first height `0.05 mm`, growth rate `1.2`
- stair-step warning: 5 boundary-layer locations; accepted for initializer but must remain visible in y+ and load convergence review
- processor rule: `floor(6949228 / 60000) = 115`, capped at `12`

## MRF Zero Setup Audit

MRF audit run:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_mrf_zero_actconfirm_20260603_001\openprop_pyfluent_mrf_summary.json`

Wrapper summary:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_mrf_zero_actconfirm_20260603_001\openprop_pyfluent_mrf_run_summary.json`

Result:

- exit code: `0`
- duration: `801.63 s`
- iterations: `0`
- source mode: `mesh_setup`
- case/data write: skipped
- errors: none
- warnings: only intentionally skipped fast-screening reports
- processors: `12`

Operating point:

- prop speed: `1520 rpm`
- omega: `159.174027781883 rad/s`
- advance speed: `29 mph = 12.96416 m/s`
- topology: full 360 degree
- axial flow direction: `minus-x-to-plus-x`

Setup checks:

- rotating fluid material: `water-liquid`
- stationary fluid material: `water-liquid`
- rotating MRF axis origin: `[0,0,0]`
- rotating MRF axis direction: `[1,0,0]`
- prop wall mode: `relative-zero`
- prop coefficient surfaces: blade/hub group only
- shaft torque surfaces: blade/hub group only
- gearcase surfaces: separated from prop coefficient and shaft torque surfaces
- gearcase load group remains available for installed prop-plus-gearcase accounting

The zero-iteration force/moment coefficients are numerical-zero setup values only. They are not accepted KT/KQ/eta evidence.

Post-run left CFD PC process check found no matching `fluent`, `fl_mpi`, or `python` processes.

## Decision

The current branch has passed the fresh mesh/domain preflight and fresh no-iteration MRF setup audit. Release only the next diagnostic first-order initializer from this exact mesh.

DOE/RSO, second-order continuation, and performance claims remain blocked until a converged baseline passes load convergence, mass balance, outlet behavior, y+, separated prop-only versus installed reporting, and external open-water sanity checks.

## Next Gate

Run one first-order initializer diagnostic. Before the run, define the pass/fail target explicitly:

- expected wall motion and omega sign remain stable
- inlet/outlet direction remains correct
- load signs are physically plausible
- mass balance starts trending acceptably
- outlet reverse flow and turbulence limiting are visible and bounded
- prop-only and installed load reports remain separated

If thrust, torque, pressure, or passage-flow behavior is unphysical, stop repeated solving and audit setup before another CFD case.
