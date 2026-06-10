# CAESES44 Current Branch Solver Stabilization Setup Gate - 2026-06-04

Status: `CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_READY_FOR_CONSERVATIVE_ITER1_TRACE`

## Decision

The iter-1 blow-up requires a conservative stabilization trace, not another convergence run. The MRF runner now exposes pressure-velocity coupling, so run one iteration only with SIMPLE, first-order turbulence/momentum, implicit body-force treatment, neighboring-cell outlet backflow, and the current mesh-start wall-only installed reporting path.

## Stabilized One-Iteration Command

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 1 -ChunkIterations 1 -PressureVelocityCoupling simple -PressureScheme presto -MomentumScheme first-order-upwind -TurbulenceScheme first-order-upwind -ImplicitBodyforceTreatment enable -OutletBackflowDirectionMethod from-neighboring-cell -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 6944356 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -SkipPropWallZoneReports -SkipCaseDataWrite -SkipLocalCaseDataCopy -TimeoutSec 3600 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_stabilized_simple_ibf_iter001_wallonly_meshfresh_20260604_001 -PassThru
```

## Rows

| Row | Name | Status | Value |
|---|---|---|---|
| `input` | `growth_trace_gate` | `pass` | `CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_BLOCKED_BLOWUP_BY_ITER1` |
| `input` | `mesh_mrf_readiness` | `pass` | `readyForFluentMrf=True, meshStatus=CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS` |
| `runner` | `pressure_velocity_coupling_control` | `pass` | `python=True, powershell=True` |
| `next_gate` | `stabilized_one_iteration_trace` | `current` | `C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 1 -ChunkIterations 1 -PressureVelocityCoupling simple -PressureScheme presto -MomentumScheme first-order-upwind -TurbulenceScheme first-order-upwind -ImplicitBodyforceTreatment enable -OutletBackflowDirectionMethod from-neighboring-cell -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 6944356 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -SkipPropWallZoneReports -SkipCaseDataWrite -SkipLocalCaseDataCopy -TimeoutSec 3600 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_stabilized_simple_ibf_iter001_wallonly_meshfresh_20260604_001 -PassThru` |
