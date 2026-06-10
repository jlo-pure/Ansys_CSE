# CAESES44 TIP0.15 Negative-Z Axis Gate

Date: 2026-05-30

## Purpose

Test whether the nonphysical signed-load behavior in the current CAESES 4.4 TIP0.15 15x23P branch is caused by mapping the wrong source propeller axis into Fluent. The control branch used `source +Z -> Fluent +X`; this gate changes only the source-axis mapping to `source -Z -> Fluent +X` while keeping the same CAESES STEP, open-water domain dimensions, Fluent meshing recipe, operating point, and MRF setup knobs.

## Inputs

- Source CAESES STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_user_clean_tip015_step_20260529_001\propeller_tip015.step`
- Negative-axis open-water STEP: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_openwater_negztox_20260530_001\caeses44_15x23p_openwater_domain.step`
- Mesh run: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_user_tip015_negztox_no_bl_volume_mesh_20260530_001`
- MRF run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_negztox_hubsplit_wallfn_reke_fo_it50_20260530_001`
- Operating point: `outboard_15x23_29mph_1520rpm` (`V_A=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`)
- Core rule applied: `5` Fluent ranks for the ~350k-cell class mesh.

## Domain Gate

Status: PASS

- `sourcePropAxis`: `negativez`
- `solverPropAxis`: `x`
- `axisAlignment`: `rotate_negative_z_to_x_about_global_y_minus_90_deg`
- Source solid: valid, `27` faces, `61` edges, no faces below `1 mm2`.
- Rotating fluid: valid, `30` faces, `64` edges.
- Domain dimensions unchanged from control: `3D` upstream, `4D` downstream, `4D` outer radius, rotating subdomain radius `0.65D`, half-length `0.60D`.

## Fluent Mesh Gate

Status: PASS

- Fluent version: Ansys Fluent 2025 R2.
- STEP import: pass.
- Surface mesh: pass.
- Volume mesh: pass.
- Mesh check: pass.
- Mesh controls: nonconformal, `SurfaceMaxSize=60 mm`, `SurfaceMinSize=1 mm`, poly-hexcore volume fill, Fluent-selected `HexMaxSize=128 mm`, Improve Volume Mesh with Orthogonal quality target `0.04`, `10` iterations, feature-ignore enabled.
- Volume mesh path: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_user_tip015_negztox_no_bl_volume_mesh_20260530_001\op_0057_volume_mesh.msh.h5`

## 50-Iteration Signed MRF Smoke

Status: REJECTED AS CONVENTION FIX

| Branch | Flow | Omega rad/s | Fx N | Mx N-m | Expected-direction KT | Raw KQ | Raw eta | Mass imbalance % |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Control `source +Z -> +X` | `minus-x-to-plus-x` | `159.174` | `30341.60` | `-2316.04` | `-2.2477` | `-0.4503` | `-1.0670` | `0.001251` |
| Test `source -Z -> +X` | `minus-x-to-plus-x` | `159.174` | `30280.18` | `-2022.23` | `-2.2431` | `-0.3932` | `-1.2196` | `0.001697` |

Additional negative-axis diagnostics:

- Pressure force dominates axial load: `pressure Fx=30242.77 N`, viscous `Fx=37.41 N`.
- Wall y+ remains high: combined `p95=766.34`, area-weighted mean `641.83`.
- Prop wall zones are now fragmented by Fluent into five wall zones: `rotating_fluid-solid:4331`, `rotating_fluid-solid:4331:13600-p-13627`, `rotating_fluid-solid:4331:13636`, and two shadow zones. The existing hub-split register skipped because it expected one combined prop wall.
- Rotor/stator interface creation passed as one nonconformal pair: stationary `stationary_fluid-solid:4330`, rotating `rotating_fluid-solid:1`.

## Interpretation

Changing the source-axis mapping from `+Z -> +X` to `-Z -> +X` did not flip the signed loading into the expected propulsive convention. The 50-iteration loads remain pressure-dominated and have the same direction/magnitude class as the rejected control branch. This makes the negative-axis mapping a useful ruled-out branch, not a path to converge.

Industry-standard decision: do not spend a 300-500 iteration convergence run on this branch. A propeller open-water CFD baseline should first have signed thrust/torque consistent with the chosen inflow/rotation convention, then be converged and grid checked. This branch fails that signed-convention gate before convergence.

## Next Gate

The next useful step is a targeted setup audit, not DOE/RSO and not a long solve:

1. Treat `PropAxis NegativeZ` as rejected for this geometry/setup combination.
2. Fix reporting/setup robustness for fragmented prop wall zones so force, torque, y+, and blade/hub partitions remain correct when Fluent splits wall patches.
3. Run a minimal signed convention matrix on the same negative-axis mesh only after wall-zone grouping is robust, or pivot to a native Fluent/Workbench setup check that explicitly validates whether reported wall force is fluid-on-wall or wall-on-fluid for the propeller thrust sign.
4. Continue to reject optimization until signed loads, y+, mass balance, convergence history, and at least a coarse grid-sensitivity check pass.
