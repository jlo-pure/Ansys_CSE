# CAESES44 Current Branch Omega Ramp Gate - 2026-06-04

Status: `CURRENT_BRANCH_OMEGA_RAMP_BRACKETED_021p54296875_PASS_021p5625_FAIL`

## Decision

The current mesh-start ramp is bounded at 21.542969% omega but becomes nonphysical at 21.5625% omega. Bracket the source-magnitude threshold with a single 21.552734% omega iteration before any longer solve or full-RPM continuation.

## Evidence

- 10% omega: J `13.4315789474`, KT `-15.7866702703`, KQ `5.50853149554`, eta `6.1263513745`, mass imbalance `1.18957712128%`, installed topology pass `True`
- 20% omega: J `6.71578947368`, KT `0.210686059859`, KQ `1.501298347`, eta `0.149998183568`, mass imbalance `3.75331266553%`, installed topology pass `True`
- 21.25% omega: J `6.32074303406`, KT `0.805150574768`, KQ `1.34096207271`, eta `0.604016606515`, mass imbalance `4.0604564346%`, installed topology pass `True`
- 21.40625% omega: J `6.27460622359`, KT `0.882574161683`, KQ `1.32348880568`, eta `0.665943745047`, mass imbalance `4.10373611753%`, installed topology pass `True`
- 21.484375% omega: J `6.25178947368`, KT `0.919521351343`, KQ `1.31491288452`, eta `0.69580783328`, mass imbalance `4.16885376917%`, installed topology pass `True`
- 21.523438% omega: J `6.2404432133`, KT `0.98464399931`, KQ `1.31051047265`, eta `0.746232758278`, mass imbalance `4.24368204769%`, installed topology pass `True`
- 21.542969% omega: J `6.23478551319`, KT `0.952872866534`, KQ `1.30831207189`, eta `0.722711991913`, mass imbalance `4.18588114412%`, installed topology pass `True`
- 21.5625% omega: J `6.22913806255`, KT `1.02146143677`, KQ `1.30630301623`, eta `0.775222080341`, mass imbalance `4.2822617515%`, installed topology pass `True`
- 21.875% omega: J `6.14015037594`, KT `1.12526918259`, KQ `1.27010227103`, eta `0.865798584824`, mass imbalance `4.31857615431%`, installed topology pass `True`
- 22.5% omega: J `5.96959064327`, KT `1.31427272939`, KQ `1.20710394998`, eta `1.03444048238`, mass imbalance `4.43476968526%`, installed topology pass `True`
- 25% omega: J `5.37263157895`, KT `2.24840954975`, KQ `0.993707948001`, eta `1.93474552054`, mass imbalance `5.35966650026%`, installed topology pass `True`

## Next Gate

`omega021p55273438_source_threshold_trace`

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -OmegaRadS 34.3063554018 -AdvanceRatio 6.23196050843 -InletVelocityMS '12.96416' -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 1 -ChunkIterations 1 -PressureVelocityCoupling coupled -PressureScheme presto -MomentumScheme first-order-upwind -TurbulenceScheme first-order-upwind -ImplicitBodyforceTreatment enable -OutletBackflowDirectionMethod normal-to-boundary -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 6944356 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -SkipPropWallZoneReports -SkipCaseDataWrite -SkipLocalCaseDataCopy -TimeoutSec 3600 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_omega021p55273438_ibf_iter001_wallonly_meshfresh_20260604_001 -PassThru
```
