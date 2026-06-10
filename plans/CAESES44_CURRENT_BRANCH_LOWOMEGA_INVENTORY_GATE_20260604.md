# CAESES44 Current Branch Low-Omega Inventory Gate - 2026-06-04

Status: `CURRENT_BRANCH_LOWOMEGA_INVENTORY_PASS_READY_FOR_PATCHED_LOWOMEGA_GROWTH_TRACE`

## Decision

The low-omega inventory found separated installed surfaces and no accounting collapse. The previous low-omega force numbers did not change after restoring stationary gearcase wall motion, so run only a bounded 5-iteration low-omega growth trace to see whether the low-source case settles or diverges.

## Evidence

- Inventory summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_lowomega010_case_data_inventory_restartfix_20260604_001\openprop_pyfluent_mrf_summary.json`
- `boundaryZoneMap.gearcaseWalls`: `rotating_fluid-solid:1-stationary_fluid-solid_336`
- Prop coefficient surfaces: `rotating_fluid-solid:1-stationary_fluid-solid_337,rotating_fluid-solid:1-stationary_fluid-solid_337:005`
- Full-system axial-force surfaces: `rotating_fluid-solid:1-stationary_fluid-solid_337,rotating_fluid-solid:1-stationary_fluid-solid_337:005,rotating_fluid-solid:1-stationary_fluid-solid_336`
- Stationary wall mode step: `{'mode': 'absolute-zero', 'requestedWallCount': 1, 'wallCount': 1, 'missingWalls': [], 'applied': {'rotating_fluid-solid:1-stationary_fluid-solid_336': {'applied': True}}}`
- Low-omega saved state: force X `-6910.42836055 N`, mass imbalance `11.3892067364%`

## Next Gate

`patched_lowomega_growth_trace`

C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -CaseDataRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_zero_initialized_case_data_20260604_001\op_0057_mrf_smoke.cas.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -OmegaRadS 15.9174027782 -AdvanceRatio 13.4315789474 -InletVelocityMS '12.96416' -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 5 -ChunkIterations 1 -PressureVelocityCoupling coupled -PressureScheme presto -MomentumScheme first-order-upwind -TurbulenceScheme first-order-upwind -ImplicitBodyforceTreatment enable -OutletBackflowDirectionMethod normal-to-boundary -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 6944356 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -SkipMeshCheckAfterReadCaseData -SkipLocalCaseDataCopy -TimeoutSec 3600 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_20260604_001 -PassThru
