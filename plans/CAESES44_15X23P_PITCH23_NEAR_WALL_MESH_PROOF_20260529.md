# CAESES 15x23P Pitch23 Near-Wall Mesh Proof - 2026-05-29

## Status

`PITCH23_NEAR_WALL_CONTROL_NOT_PROVEN`

The repaired source-pitch geometry is still not ready for DOE/RSO or a long MRF convergence branch. The tested Fluent Meshing scoped-prism variants prove that smaller requested `FirstHeight` values can produce mesh files, but they do not produce a monotonic or sufficient y+ reduction on the prop wall.

## Inputs

- Source CAESES file: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Repaired pitch STEP source: `C:\Users\ohara\codex_cse_runs\caeses_propeller_candidates\caeses44_pitch23_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain.step`
- Operating point: `outboard_15x23_29mph_1520rpm`
- Solver core rule: `floor(element_count / 60000)`, capped at `12`; the 358k-cell diagnostics used `5` solver cores.
- Common mesh controls for accepted variants: `SurfaceMaxSize=60 mm`, `SurfaceMinSize=1 mm`, `VolumeMaxCellLength=128 mm`, uniform scoped prisms on `rotating_fluid-solid:16`, `2` layers, `Rate=1.2`, fix first height, growth options, `skewness`, `ImproveVolumeMesh`.

## Mesh And Wall Diagnostic Results

| Variant | Mesh run | Cells | Mesh-check note | Short MRF run | y+ p95 | y+ area mean | absKT at 5/25 iter | Mass imbalance |
|---|---:|---:|---|---|---:|---:|---:|---:|
| Baseline `FirstHeight=0.10 mm` | `pyfluent_step_runs\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001` | `358871` | solver-read mesh gate clean | `pyfluent_mrf_runs\caeses44_pitch23_ztox_mrf_it25_20260529_001` | `608.897` | `476.118` | `1.616657` at iter 25 | `0.000000088%` |
| Fine surface `FirstHeight=0.05 mm`, `3` layers, g30/v90 | `pyfluent_step_runs\caeses44_pitch23_ztox_uniform_fh0050_fine_g30v90_mesh_20260529_001` | none | volume mesh failed: rotating region was not meshed; `39` non-manifold point contacts | none | n/a | n/a | n/a | n/a |
| Controlled `FirstHeight=0.05 mm` | `pyfluent_step_runs\caeses44_pitch23_ztox_uniform_fh0050_g60v128_mesh_20260529_001` | `358652` | volume mesh passed; solver-read mesh check warns about tiny face area | `pyfluent_mrf_runs\caeses44_pitch23_ztox_fh0050_wall_diag_from_it5_20260529_001` | `432.635` | `365.581` | `0.767063` at iter 5 | `0.018209%` |
| Controlled `FirstHeight=0.03 mm` | `pyfluent_step_runs\caeses44_pitch23_ztox_uniform_fh0030_g60v128_mesh_20260529_001` | `358716` | volume mesh passed; no solver tiny-face warning; `7` stationary cells remain below OQ `0.04` after improve | `pyfluent_mrf_runs\caeses44_pitch23_ztox_fh0030_mrf_it5_wall_diag_20260529_001` | `445.239` | `376.766` | `0.767988` at iter 5 | `0.018191%` |

## Key Findings

1. The fine surface-size attempt is not usable. It failed volume meshing after Fluent reported non-manifold point contacts and left the rotating region unmeshed.
2. The controlled `0.05 mm` and `0.03 mm` first-height variants both run, but y+ does not follow the requested first height. `0.03 mm` is not better than `0.05 mm` by the wall diagnostic.
3. `cell-wall-distance` also does not scale with the requested `FirstHeight`. For `0.03 mm`, p95 cell-wall-distance is about `0.000926 m`, essentially the same as the `0.10 mm` baseline. That means the scoped-prism request is not enough proof of actual near-wall resolution on this geometry.
4. The short `5`-iteration MRF diagnostics remain high-load and physically invalid. They are setup probes only, not performance data.
5. The `0.03 mm` mesh is cleaner than `0.05 mm` in one respect: solver-read mesh check no longer reports a tiny-face warning. That makes it a better diagnostic mesh, but not a validated CFD mesh.

## Industry-Standard Decision

Do not proceed to DOE/RSO, long MRF continuation, or ranking from these repaired pitch23 meshes. For a defensible propeller RANS/MRF study, the mesh must use a wall treatment intentionally: either a wall-function screening mesh with y+ in a controlled high-y+ band and grid-sensitivity proof, or a wall-resolved SST validation mesh with y+ near 1 over most prop-wall area. The current Fluent scoped-prism path has not proven either condition.

## Recommended Next Gate

Run a mesh-realization diagnostic before another performance solve:

1. Inspect actual prism layer realization on `rotating_fluid-solid:16`, not just requested `FirstHeight`.
2. Try a Fluent Meshing task/path that reports layer count/thickness after stair-stepping, or export a boundary-layer quality/layer report if available.
3. If Fluent cannot realize controlled layers on this CAESES STEP, switch the screening branch to an explicitly wall-function-compatible turbulence setup and document that choice, then reserve a separate Ansys/SpaceClaim/Discovery or CAESES finite-tip repair for wall-resolved validation.
4. Keep MRF runs short until mass balance, y+, wall treatment, and load trend gates are all green.
