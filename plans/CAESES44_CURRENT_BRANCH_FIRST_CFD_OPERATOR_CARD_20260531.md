# CAESES44 Current Branch First CFD Operator Card - 2026-05-31

Status: `CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS`

## Scope

This is the first installed CFD validation path after the CAESES gearcase and Workbench ACT no-solve gates pass. It is not a solver DOE/RSO release.

- Source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Current status: `CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS`
- Current source evidence fresh: `True`
- Shape evidence pass: `True`
- Smooth nose radius profile: `True`
- Intended profile envelope match: `True`
- Gearcase separated for load accounting: `True`
- MRF prop wall labels named: `True`
- MRF prop wall reporting clean: `True`
- MRF initializer physics status: `CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET`
- MRF initializer KT/absKQ/absEta0: `1.77710981217` / `0.388946989058` / `0.976722183689`
- MRF initializer max outlet reverse-flow area: `63.8 %`
- Required object: `|02_solid|gearcase_final`
- Required wall: `gearcase_wall`
- Model fidelity: `axisymmetric_outboard_nose_cap`
- Max radius-profile reverse growth: `6.858 mm`
- Max adjacent radius-profile drop: `40.005 mm`
- Max intended-envelope error: `None mm`

## Operating Point

- Name: `outboard_15x23_29mph_1520rpm`
- Diameter: `0.381 m`
- Pitch: `23 in`
- Prop rpm: `1520`
- Advance speed: `29 mph` / `12.96376 m/s`
- Volume mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_mesh_bl_20260601_001\op_0057_volume_mesh.msh.h5`
- Mesh elements: `7041627`

## CPU Rule

`min(12, max(1, floor(element_count / 60000)))`

Example: `633923` elements -> `10` cores.

## Command Templates

The STEP mesh command uses the Boolean-prepared open-water fluid-domain STEP. The combined installed SAT/STEP remains the Workbench ACT handoff proof, not the volume-mesh input. The first MRF initializer command uses the accepted boundary-layer mesh and repeats the hub-axis wall split before writing the production case/data checkpoint.

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-step-smoke.ps1 -CandidateRemoteDir 'C:\Users\ohara\codex_cse_runs\caeses_installed_domain_inputs\current_branch_large_domain_ab_20260601_001' -StepFileName 'caeses44_15x23p_openwater_domain.step' -AttemptVolumeMesh -AddBoundaryLayers -BoundaryLayerZoneMode rotating-noninterface -ElementCount 7041627 -MaxProcessorCount 12 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_large_domain_mesh_bl_20260601_001 -PassThru

C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_mesh_bl_20260601_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 100 -MomentumScheme first-order-upwind -PressureScheme presto -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 7041627 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -TimeoutSec 7200 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_init_caeses44_current_branch_large_domain_mesh_bl_20260601_001 -PassThru

C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_mesh_bl_20260601_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection plus-x-to-minus-x -Iterations 50 -MomentumScheme first-order-upwind -PressureScheme presto -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 7041627 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -TimeoutSec 5400 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_revflow_diagnostic_caeses44_current_branch_large_domain_mesh_bl_20260601_001 -PassThru

C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -CaseDataRemotePath '<mrf_init_case_data.cas.h5>' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 300 -ChunkIterations 50 -MomentumScheme second-order-upwind -PressureScheme presto -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 7041627 -MaxProcessorCount 12 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_continue_caeses44_current_branch_large_domain_mesh_bl_20260601_001 -PassThru

C:\AI_projects\Ansys_CSE\tools\build-caeses44-installed-gearcase-mrf-reporting-gate.py --mrf-summary <converged_mrf_summary.json>
```

## Gate Rows

| Row | Name | Status |
|---|---|---|
| `source_gate` | `current_branch_gearcase_save` | `CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS` |
| `geometry_gate` | `nosecone_shape_domain` | `pass` |
| `geometry_gate` | `smooth_nose_radius_profile` | `pass` |
| `geometry_gate` | `intended_profile_envelope` | `pass` |
| `domain_gate` | `separated_gearcase_load_accounting` | `pass` |
| `act_gate` | `p1_p13_no_solve_act` | `pass` |
| `mesh_preflight` | `current_branch_mesh_fluent_preflight` | `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS` |
| `mesh_run` | `installed_openwater_domain_volume_mesh` | `ready_next` |
| `mrf_run` | `first_order_mrf_initializer` | `blocked_physics_gate` |
| `mrf_diagnostic` | `flow_direction_boundary_check` | `current` |
| `mrf_run` | `second_order_mrf_convergence` | `blocked_until_initializer_physics_gate` |
| `reporting_gate` | `installed_load_accounting` | `INSTALLED_MRF_REPORTING_GATE_PASS` |
| `optimization_gate` | `solver_doe_rso_release` | `blocked` |

## Acceptance Rules

- Do not launch PyFluent unless the current-branch mesh/Fluent preflight passes the requested stage.
- Do not run MRF convergence while propeller load surfaces are rotating-domain fallback fragments; require clean blade/hub wall reporting.
- Do not continue from a first-order initializer with physically impossible KT/KQ/eta or strong pressure-outlet reverse flow.
- Require the post-save shape gate to prove `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, center-bore closure, root coverage, and a solid BRep body.
- Use the CPU rule from this card; cap shared-host Fluent at 12 cores.
- Treat the first 100-iteration MRF run as initialization only.
- Continue to second-order/PRESTO convergence before reading KT/KQ/eta.
- Keep `gearcase_wall` out of prop-only coefficient and shaft-torque surfaces.
- Keep solver DOE/RSO blocked until installed-load reporting and reference validation pass.

## Industry Decision

Run the first installed CFD branch as a gated validation sequence, not as DOE. Use CAESES as geometry master, Workbench ACT for no-solve P1-P13 parameter proof, then PyFluent mesh/MRF only after the current-branch preflight passes. Read prop-only KT/KQ/eta from clean propeller blade/hub wall reports and report stationary gearcase_wall loads separately before optimization. Source-named prop_solid walls remain preferred; a controlled Fluent hub-axis split is acceptable as a reporting repair gate for this branch. A first-order initializer is acceptable as a checkpoint only if the gross open-water coefficients are physically possible and pressure-outlet reverse flow is small; otherwise stop for flow-direction/boundary diagnostics before second-order continuation.
