# CAESES 15x23p Native Tip Smoothing Ansys Gate - 2026-05-28

## Status

- Status: `TIP_SMOOTHING_015_MESH_GATE_PASS_MRF_SETUP_ONLY`
- Source project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- New batch knob: `C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-propeller-batch-export.ps1 -TipSmoothing`
- Batch exporter default `SKEW_TIP` is now `0.3` to match the current swept-back source project.
- Operating point for MRF smoke: `outboard_15x23_29mph_1520rpm`

## Sweep Result

| TIP_SMOOTHING | STEP/domain | Fluent mesh gate | Decision |
|---:|---|---|---|
| `0.80` | Pass | Fail at `Describe Geometry`; front closure at `e4150`, max surface skewness `1.0` | Too aggressive for Ansys meshing |
| `0.25` | Pass | Gets past `Describe Geometry`, then volume mesh fails; rotating region did not get cells after edge/face intersection warning | Still too aggressive |
| `0.15` | Pass | Passes import, surface mesh, nonconformal region setup, BL2, volume mesh, and solver mesh-check | Current usable native smoothing value |

## Accepted Mesh Gate

- STEP export: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_smooth_param015_step_20260528_001\caeses44_tip_smooth_param015.step`
- Open-water domain: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_tip_smooth_param015_openwater_ztox_20260528_001\caeses44_15x23p_openwater_domain.step`
- Mesh run: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_tip_smooth_param015_ztox_fixfh_improve_mesh_20260528_001`
- Remote mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_tip_smooth_param015_ztox_fixfh_improve_mesh_20260528_001\op_0057_volume_mesh.msh.h5`
- Cells: `361299`, with `2` cell zones.
- Core rule: `floor(361299 / 60000) = 6`, capped below `12`.
- Mesh settings: source `Z -> +X`, nonconformal, `SurfaceMaxSize=60 mm`, `SurfaceMinSize=1 mm`, `VolumeMaxCellLength=220 mm`, BL2 on `rotating_fluid-solid:16`, first height `0.10 mm`, fixed first height, Improve Volume Mesh target OQ `0.04`.
- Volume-mesh diagnostics: initial post-improve minimum OQ `0.02927102`, `9 / 361299` cells below OQ `0.04`, `62` invalid-dihedral faces before volume mesh, and `50` BL stair-step locations.

## Solver Mesh Check

- Diagnostic run: `C:\AI_projects\Ansys_CSE\pyfluent_mesh_check_runs\caeses44_tip_smooth_param015_meshcheck_diag_20260528_001`
- Processor count: `6`.
- Tiny-face warning: `false`.
- Minimum face area: `7.775064e-14 m2`.
- Poor-element report after repair/improve:
  - `0` faces with too-small area.
  - `0` faces adjacent to negative volume cells.
  - `0` faces adjacent to bad quality cells.
  - `0` left-handed faces on mesh interfaces.
- Solver-side low-quality note: `381 / 361299` cells below OQ `0.042969` were identified by the repair/improve diagnostic, but no poor faces were reported.

## Source Default Update

- In-place update run: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_smoothing_default015_20260528_001`
- Reopened-file readback run: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_smoothing_default015_readback_20260528_001`
- Source project default is now `TIP_SMOOTHING=0.15`.
- Preserved values from readback: `SKEW_TIP=0.3`, `RAKE_TIP=0.15`, `PITCH_DELTA=0.225918`.
- Backup before update: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.before_tip_smoothing_20260528_230704.fdb`
- Verification STEP exported by CAESES: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller\manual_results\baseline\input\tip_smoothing_015_default_verify.step`
- Default-export verification run: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_smoothing_default015_default_export_verify_20260528_001`
- Default-export STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_smoothing_default015_default_export_verify_20260528_001\caeses44_default_tip_smooth015.step`

## MRF Smoke

- MRF run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_tip_smooth_param015_mrf_it25_20260528_001`
- Cores: `6`.
- Setup: SST, PRESTO, second-order momentum, absolute velocity formulation, relative-zero prop wall, `minus-x-to-plus-x` flow convention.
- Boundary map: inlet `stationary_fluid-solid:1:002`, outlet `stationary_fluid-solid:1:001`, stationary interface `stationary_fluid-solid:15`, rotating interface `rotating_fluid-solid:1`, prop wall `rotating_fluid-solid:16`.
- Iteration 25: `Fx=22755.208 N`, `Mx=-1360.7299 N m`, mass imbalance `0.000640%`.
- Coefficients: `absKT=1.68569`, `absKQ=0.264573`, `absEta0=1.36201`.

## Industry-Standard Decision

`TIP_SMOOTHING=0.15` is the first CAESES-native tip-smoothing value from this feature edit that clears Ansys import, volume meshing, and solver mesh-check. This is a geometry/mesh gate pass, not a DOE-ready CFD result.

Do not run DOE/RSO from this branch yet. The MRF smoke still belongs to the known corrected-axis high-load family, so the next industry-standard gate is to resolve the explicit flow/rotation/baseline-reproduction issue before ranking geometry variants.

Keep `TIP_SMOOTHING` as a controlled geometry robustness knob with an initial safe upper bound near `0.15`. Values `0.25` and `0.80` should be treated as rejected for the current Fluent mesh workflow.
