# CAESES44 Current Branch Outlet/Domain Diagnostic - 2026-05-31

Status: `CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_READY_FIELD_AUDIT_FROM_CHECKPOINT`

## Current Evidence

- MRF physics gate: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json`
- Domain summary: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_current_branch_large_domain_roundtip_20260603_001\caeses44_15x23p_openwater_domain_summary.json`
- Current domain: upstream `5D`, downstream `10D`, outer radius `5D`
- Baseline direction `minus-x-to-plus-x`: KT ``, KQ ``, eta0 ``, outlet reverse flow `62.9%`
- Reversed axial direction `plus-x-to-minus-x`: KT `-6.32313858683`, KQ `1.40671112971`, eta0 `0.960892885184`, outlet reverse flow `63.9%`
- 8D downstream initializer: KT `1.15233623932`, KQ `0.596911007727`, eta0 `0.412683241296`, outlet reverse flow `61.3%`
- Negative omega diagnostic: KT `-2.93550306297`, KQ `0.0484700005446`, eta0 `12.9466293283`, outlet reverse flow `61.4%`
- From Neighboring Cell backflow diagnostic: KT `-1.66980977431`, KQ `0.108031811342`, eta0 `3.30417120234`, outlet reverse flow `54.3%`
- Radial-equilibrium 50-iteration diagnostic: KT `0.599050943333`, KQ `0.09608025978`, eta0 `1.33283622695`, outlet reverse flow `77.7%`
- Radial-equilibrium 100-iteration initializer: KT `4.20261708597`, KQ `0.872051867981`, eta0 `1.0302074967`, outlet reverse flow `77.7%`, mass imbalance `1.25054509662%`
- Large-domain radial-equilibrium 50-iteration diagnostic: KT `15.2439459064`, KQ `3.93175298095`, eta0 `0.828816474474`, outlet reverse flow `72.8%`, mass imbalance `156.413608883%`

## Decision

The current 5D upstream, 10D downstream, and 5D radial domain is already in the common open-water envelope. The corrected stationary-wall initializer and the large-domain radial-equilibrium/backflow diagnostic are both rejected, while prop-wall/load accounting is clean. Do not build another domain or continue to second-order yet. The next diagnostic-driven step is a zero-iteration case-data field audit from the saved corrected checkpoint to inspect pressure loading, wall-field diagnostics, velocity triangles, and surface moment decomposition before spending another solve.

## Next Command

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -CaseDataRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_large_domain_mrf_stationarywall_init_20260601_001\op_0057_mrf_smoke.cas.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 0 -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 7041627 -MaxProcessorCount 12 -PressureScheme presto -MomentumScheme first-order-upwind -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_large_domain_stationarywall_field_audit_20260601_001 -SkipCaseDataWrite -SkipLocalCaseDataCopy -TimeoutSec 5400 -PassThru
```

Run only the listed bounded diagnostic next. Do not continue to second-order convergence or DOE/RSO until the pressure-outlet reverse-flow and coefficient sanity gates pass. Use `floor(elements / 60000)`, capped at 12 cores.

## References Checked

- [Marine Propulsors 2022 open-water CFD example](https://upcommons.upc.edu/bitstreams/46e6c772-1367-4f3c-9289-1f5dc81dd9fd/download): single-passage open-water domain with inlet 5D upstream, outlet 10D downstream, radial size 5D; velocity inlet/far boundary and pressure outlet
- [GridPro open-water propeller meshing guidance](https://blog.gridpro.com/meshing-aspects-for-open-water-marine-propeller-cfd/): typical cylindrical open-water domain: inlet about 3D-5D upstream, outlet about 7D-10D downstream
- [Ansys Fluent pressure outlet documentation](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_bcs_sec_bound_cond.html): pressure outlets need realistic backflow quantities; reverse flow at an outlet is a boundary/setup condition to diagnose, not a valid optimization seed

## Rows

| Row | Name | Status | Value |
|---|---|---|---|
| `mrf_evidence` | `baseline_minus_x_to_plus_x` | `blocked` | `KT=, KQ=, eta0=, outletReverse=62.9%` |
| `mrf_evidence` | `reversed_axial_direction` | `blocked` | `KT=-6.32313858683, KQ=1.40671112971, eta0=0.960892885184, outletReverse=63.9%` |
| `domain` | `current_domain_size` | `review` | `upstream=5D, downstream=10D, outerRadius=5D` |
| `domain` | `rotating_region` | `pass` | `rotorRadius=0.65D, rotorHalfLength=0.6D` |
| `boundary` | `pressure_outlet_backflow` | `blocked` | `both tested flow directions reported about 60% pressure-outlet reverse-flow area` |
| `ab_result` | `outlet8d_mrf_initializer` | `blocked_backflow` | `KT=1.15233623932, KQ=0.596911007727, eta0=0.412683241296, outletReverse=61.3%` |
| `ab_result` | `negative_omega_diagnostic` | `rejected` | `KT=-2.93550306297, KQ=0.0484700005446, eta0=12.9466293283, outletReverse=61.4%, massImbalance=1.258535079%` |
| `ab_result` | `neighbor_backflow_direction` | `rejected` | `KT=-1.66980977431, KQ=0.108031811342, eta0=3.30417120234, outletReverse=54.3%, massImbalance=0.912460083115%` |
| `ab_result` | `radial_equilibrium_50iter` | `review` | `KT=0.599050943333, KQ=0.09608025978, eta0=1.33283622695, outletReverse=77.7%, massImbalance=0.667992780119%` |
| `ab_result` | `radial_equilibrium_init100` | `rejected` | `KT=4.20261708597, KQ=0.872051867981, eta0=1.0302074967, outletReverse=77.7%, massImbalance=1.25054509662%` |
| `ab_result` | `large_domain_radial_equilibrium_50iter` | `rejected` | `KT=15.2439459064, KQ=3.93175298095, eta0=0.828816474474, outletReverse=72.8%, massImbalance=156.413608883%` |
| `next_gate` | `large_domain_stationarywall_case_data_field_audit` | `current` | `C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1 -CaseDataRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_large_domain_mrf_stationarywall_init_20260601_001\op_0057_mrf_smoke.cas.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 0 -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 7041627 -MaxProcessorCount 12 -PressureScheme presto -MomentumScheme first-order-upwind -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_large_domain_stationarywall_field_audit_20260601_001 -SkipCaseDataWrite -SkipLocalCaseDataCopy -TimeoutSec 5400 -PassThru` |
| `fallback_gate` | `larger_5d_10d_5d_domain` | `after_outlet8d_if_needed` | `upstream=5D, downstream=10D, outerRadius=5D` |
