# CAESES44 Current Branch Low-Omega Isolation Gate - 2026-06-04

Status: `CURRENT_BRANCH_LOWOMEGA_ISOLATION_PASS_READY_FOR_OMEGA_RAMP`

## Decision

The 10% omega trace has acceptable one-iteration mass balance, so run a bounded 25% omega ramp step from the current mesh. Low-RPM KT/eta are not physical open-water acceptance metrics here because the advance ratio is very high.

## Evidence

- Full-omega trace: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_stabilized_simple_ibf_iter001_wallonly_meshfresh_20260604_001\openprop_pyfluent_mrf_summary.json`
- Low-omega trace: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_lowomega010_ibf_iter001_wallonly_meshfresh_20260604_001\openprop_pyfluent_mrf_summary.json`
- Full omega iteration 1: thrust `246038.910777 N`, KT `18.2264316947`, eta `44.8943684767`, mass imbalance `235.765011339%`
- 10% omega iteration 1: thrust `-2131.04529902 N`, KT `-15.7866702703`, eta `6.1263513745`, mass imbalance `1.18957712128%`
- Ratios: omega `0.1`, thrust `-0.00866141575856`, mass imbalance `0.00504560500526`
- Installed load topology: `Installed gearcase load is acceptable for continuation.`

## Next Gate

`bounded_omega_ramp_trace`

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -OmegaRadS 39.7935069455 -AdvanceRatio 5.37263157895 -InletVelocityMS '12.96416' -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 1 -ChunkIterations 1 -PressureVelocityCoupling coupled -PressureScheme presto -MomentumScheme first-order-upwind -TurbulenceScheme first-order-upwind -ImplicitBodyforceTreatment enable -OutletBackflowDirectionMethod normal-to-boundary -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 6944356 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -SkipPropWallZoneReports -SkipCaseDataWrite -SkipLocalCaseDataCopy -TimeoutSec 3600 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_omega025_ibf_iter001_wallonly_meshfresh_20260604_001 -PassThru
```
