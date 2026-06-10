# CAESES44 Current Branch Prop Wall Selection Area Audit - 2026-05-31

Status: `CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_PASS_ZERO_ITER_PROOF_READY_FOR_MRF_RERUN`

## Decision

For open-water MRF propeller validation, force and moment coefficients must be integrated on physical blade and hub no-slip walls only. Internal rotor/stator coupling wall-shadow pairs are boundary-condition artifacts and should not contribute to propeller KT, KQ, or eta.

## Area Change

- Old selected prop area: `0.539980132273 m2` / `4.73628631507` disk areas / `259` walls
- Patched selected prop area: `0.155820644587 m2` / `1.36673766766` disk areas / `257` walls
- Removed area: `0.384159487686 m2` from `2` walls
- Zero-iteration proof: `True` / `0.155820644587 m2` / `257` walls

## Removed Walls

| Wall | Area m2 | Centroid X | Centroid radius |
|---|---:|---:|---:|
| `rotating_fluid-solid-stationary_fluid-solid_3` | `0.192079743843` | `0.228600006104` | `1.55453343743e-05` |
| `rotating_fluid-solid-stationary_fluid-solid_3-shadow` | `0.192079743843` | `0.228600006104` | `1.55453343743e-05` |

## Top Wall Audit

| Wall | Area m2 | Selected after patch |
|---|---:|---|
| `rotating_fluid-solid-stationary_fluid-solid_3` | `0.192079743843` | `False` |
| `rotating_fluid-solid-stationary_fluid-solid_3-shadow` | `0.192079743843` | `False` |
| `rotating_fluid-solid:1-stationary_fluid-solid_254` | `0.0936944068945` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_254:006` | `0.0369837610697` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_255` | `0.0247427147327` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_190` | `1.53558592763e-05` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_154` | `1.34349649244e-05` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_215` | `1.10218334789e-05` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_216` | `1.08459704163e-05` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_43` | `9.90169045381e-06` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_89` | `8.28596974073e-06` | `True` |
| `rotating_fluid-solid:1-stationary_fluid-solid_182` | `8.24480355179e-06` | `True` |

## Next Gate

Run the patched first-order MRF initializer before any second-order continuation or DOE/RSO.

```powershell
& 'C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1' -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_installed_domain_mesh_bl_20260531_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 100 -MomentumScheme first-order-upwind -PressureScheme presto -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 3421797 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -TimeoutSec 7200 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_init_selector_patch_20260531_001 -PassThru
```

## Rows

| Row | Name | Status | Value |
|---|---|---|---|
| `input` | `source_summary` | `found` | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_installed_mrf_init_20260531_001\openprop_pyfluent_mrf_summary.json` |
| `selection` | `old_prop_wall_area` | `blocked` | `0.539980132273 m2 / 4.73628631507 disk areas / 259 walls` |
| `selection` | `patched_prop_wall_area` | `pass` | `0.155820644587 m2 / 1.36673766766 disk areas / 257 walls` |
| `selection` | `removed_wall_area` | `pass` | `0.384159487686 m2 / 2 walls` |
| `selection` | `excluded_coupling_walls` | `pass` | `rotating_fluid-solid-stationary_fluid-solid_3,rotating_fluid-solid-stationary_fluid-solid_3-shadow` |
| `proof` | `zero_iteration_selector_patch_audit` | `pass` | `0.155820644587 m2 / 257 walls / C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_installed_mrf_selector_patch_audit_20260531_001\openprop_pyfluent_mrf_summary.json` |
| `next_gate` | `mrf_initializer_rerun_after_selector_patch` | `current` | `& 'C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1' -MeshRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_current_branch_installed_domain_mesh_bl_20260531_001\op_0057_volume_mesh.msh.h5' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 100 -MomentumScheme first-order-upwind -PressureScheme presto -SplitPropWallHubRegister -HubWallRegisterRadiusM 0.060 -HubWallRegisterAxisMinXM -0.12 -HubWallRegisterAxisMaxXM 0.12 -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 3421797 -MaxProcessorCount 12 -FastScreeningReports -SkipSurfaceMomentDecomposition -TimeoutSec 7200 -InstalledGearcasePreflightJson 'C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json' -RunId caeses44_current_branch_installed_mrf_init_selector_patch_20260531_001 -PassThru` |
