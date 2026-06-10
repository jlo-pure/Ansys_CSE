# CAESES44 Current Branch Stabilized Iteration-1 Trace Gate - 2026-06-04

Status: `CURRENT_BRANCH_STABILIZED_ITER1_TRACE_REJECTED_FULL_OMEGA_STILL_BLOWS_UP`

## Decision

The conservative SIMPLE/implicit-body-force trace applied correctly but full omega is still nonphysical after one iteration. Next isolate MRF body-force magnitude with a 10% omega, one-iteration trace from the current mesh at the same 29 mph inlet; do not run convergence.

## Evidence

- Trace summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_stabilized_simple_ibf_iter001_wallonly_meshfresh_20260604_001\openprop_pyfluent_mrf_summary.json`
- Controls: pressure-velocity coupling `SIMPLE`, implicit body-force `True`
- Iteration 1: KT `18.2264316947`, KQ `0.0867874616443`, eta `44.8943684767`, mass imbalance `235.765011339%`

## Next Gate

`low_omega_bodyforce_isolation_trace`

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -OmegaRadS 15.9174027782 -AdvanceRatio 13.4315789474 -InletVelocityMS '12.96416' -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 1 -ChunkIterations 1 -PressureVelocityCoupling coupled -PressureScheme presto -MomentumScheme first-order-upwind -TurbulenceScheme first-order-upwind -ImplicitBodyforceTreatment enable -OutletBackflowDirectionMethod normal-to-boundary -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 6944356 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -SkipPropWallZoneReports -SkipCaseDataWrite -SkipLocalCaseDataCopy -TimeoutSec 3600 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_lowomega010_ibf_iter001_wallonly_meshfresh_20260604_001 -PassThru
```
