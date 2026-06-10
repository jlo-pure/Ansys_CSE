# CAESES44 Current Branch Fluid-Only MRF Initializer Blocker - 2026-06-03

Status: `CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET`

## Accepted Preconditions

- Current source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Fluid-only domain: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_current_branch_large_domain_roundtip_fluidonly_20260603_001\caeses44_15x23p_openwater_domain.step`
- Accepted mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5`
- Mesh gate: `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS`
- Mesh topology: two fluid cell zones, no meshed `gearcase_solid` zone
- Zero-iteration MRF audit: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_fluidonly_mrf_zero_20260603_001\openprop_pyfluent_mrf_summary.json`
- Installed-load topology gate: pass

## First-Order Initializer Evidence

Run:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_installed_mrf_init_fluidonly_20260603_001\openprop_pyfluent_mrf_summary.json`

Key values:

- iterations: `100`
- operating point: `1520 rpm`, `29 mph`, `J=1.34315789473684`
- prop-only surfaces: `rotating_fluid-solid:1-stationary_fluid-solid_337`, `rotating_fluid-solid:1-stationary_fluid-solid_337:005`
- stationary gearcase surface: `rotating_fluid-solid:1-stationary_fluid-solid_336`
- prop-only `Fx=-49383.19967180242 N`
- prop-only `Mx=667.9782150183673 N m`
- prop-only `KT=3.658281175289964`
- prop-only `KQ=0.12987787667542608`
- prop-only `eta0=6.021283881933656`
- mass imbalance: `1.012923856329756 %`
- outlet reverse flow: max `63.8 %`, last `60.4 %`
- installed-load accounting: clean; stationary gearcase excluded from prop-only KT/KQ/eta and shaft torque

Blade/hub split:

- blade `Fx=-38343.1628850775 N`, `Mx=662.2050766584184 N m`
- hub `Fx=-11040.03678672491 N`, `Mx=5.773138359948956 N m`
- stationary gearcase `Fx=33886.2555369968 N`, `Mx=0.0006702406009873033 N m`

## Geometry Checks

Fresh ACT STEP kinematics audit:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.json`

- nominal 23P anchor passes at about `0.70R`
- operating point passes
- sign matrix does not explain the unphysical initializer
- actual source-section/area remains the next geometry-side diagnostic

Provisional source-section audit:

`C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_SOURCE_SECTION_AUDIT_20260603.json`

- direct curve 23P anchor passes at `0.70R`
- pitch is non-constant, about `18.262-23.000 in` over audited stations
- chord is broad, about `3.08-134.16 mm`
- explicit source-curve rerun against the current `.fdb` was attempted but CAESES reported the two-instance license limit

## Failed Postprocess Attempt

Broad zero-iteration case-data postprocess runs timed out before writing a summary:

- `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_casepost_diag_from_init100_20260603_001`
- `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_casepost_field_diag_from_init100_20260603_001`
- `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_casepost_field_diag_skipmeshcheck_20260603_001`

The bounded retry still stalled around Fluent's `Reading boundary layer flags ...` path. Do not keep retrying broad case-data postprocess on this 6.9M-cell case without a narrower custom extractor.

## Decision

Do not run second-order continuation, DOE, RSO, or optimization. The fluid-only mesh fixed the installed-load topology issue, but the first-order initializer is still physically impossible. The next action must be diagnostic-driven: free a CAESES license for a fresh explicit source-curve readback, then use a narrower blade-section/pressure-field diagnostic before any new MRF solve.
