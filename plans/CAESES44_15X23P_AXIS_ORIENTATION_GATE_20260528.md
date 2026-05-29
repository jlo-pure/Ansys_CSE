# CAESES 15x23p Axis Orientation Gate - 2026-05-28

## Result

The CAESES 4.4 marine propeller STEP is shafted along global `Z`, while the existing Fluent domain builder and MRF runner assume the propeller shaft, inlet/outlet ordering, radial bins, and moment axis are `+X`.

Industry-standard decision: do not continue ranking or DOE/RSO from CAESES meshes that leave the source prop shaft along `Z` inside a `+X` MRF setup. Open-water propeller CFD must keep geometry shaft axis, farfield cylinder, rotating zone axis, inlet/outlet direction, force vector, and moment axis consistent.

## Evidence

- Source prop STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_apply_rake_tip_inplace_20260528_0001\swept_skew030_with_rake_tip_param_final.step`.
- Source bbox before alignment: `x=-139.812..188.958 mm`, `y=-184.071..169.657 mm`, `z=-63.500..50.800 mm`. The thin axial dimension is `Z`; the blade disk is in `X/Y`.
- Updated builder: `tools\build-caeses44-openwater-domain-freecad.py` and `tools\build-caeses44-openwater-domain.ps1` now accept `-PropAxis Z`, rotating source `Z` to solver `+X` by `+90 deg` about global `Y`.
- Corrected fluid-only domain: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_rake_zaxis_to_x_fluidonly_domain_20260528_001\caeses44_15x23p_openwater_domain.step`.
- Corrected aligned prop bbox: `x=-63.500..50.800 mm`, `y=-184.071..169.657 mm`, `z=-188.958..139.812 mm`.
- Corrected rotating-fluid bbox: `x=-228.600..228.600 mm`, `y=-247.650..247.650 mm`, `z=-247.650..247.650 mm`.
- Exported CFD objects: `stationary_fluid`, `rotating_fluid`. An `IncludePropSolid` proof run showed why that option is not the proper open-water MRF domain: it creates a third solid cell zone, so only the fluid-only branch is retained as active evidence.

## Mesh Gate

- Mesh run: `pyfluent_step_runs\caeses44_rake_zaxis_to_x_fluidonly_fixfh_improve_mesh_20260528_001`.
- Remote mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_rake_zaxis_to_x_fluidonly_fixfh_improve_mesh_20260528_001\op_0057_volume_mesh.msh.h5`.
- Settings: nonconformal, `SurfaceMaxSize=60`, `SurfaceMinSize=1`, `VolumeMaxCellLength=220`, uniform BL2 with `FirstHeight=0.10 mm`, fix-first-height growth options, ImproveVolumeMesh target OQ `0.04` with feature-ignore.
- Cells: `359847`, with `2` fluid cell zones and prop wall `rotating_fluid-solid:16`.
- Core rule for solves: `floor(359847 / 60000) = 5`, capped at `12`.
- Solver mesh-check diagnostic: `pyfluent_mesh_check_runs\caeses44_rake_zaxis_to_x_fluidonly_meshcheck_diag_20260528_001`.
- Solver mesh-check result: no tiny-face warning, no faces with too-small area, no faces adjacent to negative volume cells, no faces adjacent to bad quality cells, and no left-handed interface faces.
- Minimum face area: `4.985149e-14 m2`.
- Remaining low-OQ diagnostic: `389 / 359847` cells below OQ `0.043457`.

## MRF Smoke

- MRF run: `pyfluent_mrf_runs\caeses44_rake_zaxis_to_x_fluidonly_mrf_it25_20260528_001`.
- Cores: `5`, following the shared-host element rule.
- Operating point: `outboard_15x23_29mph_1520rpm`, `V=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`.
- Setup: SST, PRESTO pressure, second-order momentum, absolute velocity formulation, relative-zero prop wall.
- Interface pairing: `99.96% / 99.98%`.
- Iteration 25 report: `Fx=22761.6629 N`, `Mx=-1363.21055 N m`, `KT=1.68617`, `KQ=0.265055`, `eta0=1.35992`, mass imbalance `0.000451%`.
- Residual at iteration 25: continuity `4.0319e-01`.

## Decision

The corrected-axis mesh passes the solver-read tiny-face gate that blocked the previous rake branch. The 25-iteration MRF smoke is only a setup smoke, not a performance result: continuity is not converged and the loading is much larger than the previous unrotated-axis branch.

The next proper gate is a controlled sign/direction sanity check before long convergence:

1. Continue from the corrected-axis case for a short monitored chunk only if the rotation sign and inlet/outlet convention are accepted.
2. Compare a `+omega` and `-omega` smoke or an equivalent blade-section/velocity-triangle check to confirm prop rotation sign and thrust direction.
3. Only after sign sanity passes, continue to convergence and repeat a mesh/fine-grid validation.

Do not use any unrotated CAESES STEP MRF branch for DOE/RSO ranking.
