# CAESES 15x23p DOE Balanced-Light Gate - 2026-05-27

## Purpose

Test a milder combined DOE candidate after the first two non-baseline rows were rejected. The candidate was `DP_BALANCED_LIGHT`, with:

- `CAMBER_VALUE=0.027`
- `CHORD_AT_HUB=0.300`
- `PITCH_DELTA=0.215918`
- `SKEW_TIP=0.175`
- locked target anchors: `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.3`

The CFD gate used the same BL2/0.15 CAESES STEP open-water screening setup as the accepted baseline: SST, PRESTO, second-order momentum, absolute velocity formulation, relative-zero prop walls, and 6 Fluent cores.

## Result

`DP_BALANCED_LIGHT` is rejected for DOE ranking.

The full chain executes:

1. Workbench retained-design-point update: PASS
2. CAESES direct STEP export: PASS
3. Open-water domain rebuild: PASS
4. Fluent BL2/0.15 volume mesh: PASS
5. MRF setup/restart/case-data write: PASS
6. MRF monitor physics: FAIL

## Geometry Evidence

- Workbench update run: `workbench_runs\caeses44_15x23p_dp_balanced_light_wb_update_20260527_1527`
- Copied project: `C:\ansys_projects\caeses44_propeller_15x23p_dp_balanced_light_gate_20260527_1527\CAESES44_PROPELLER_15X23P_DP_GATE.wbpj`
- Selected retained design point: `DP_BALANCED_LIGHT`, index `9`
- Regenerated SAT: `2767171` bytes, SHA256 `39039661619fe5e4b666b2d8081948ac051209a0cb38b37d4e7e752882a8fc13`
- Direct STEP export: `caeses_runs\caeses44_15x23p_dp_balanced_light_step_20260527_1528\dp_balanced_light_final.step`, `3846762` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_dp_balanced_light_openwater_20260527_1529\caeses44_15x23p_openwater_domain.step`, `3612444` bytes

## Mesh Evidence

- Mesh run: `pyfluent_step_runs\caeses44_15x23p_dp_balanced_light_bl2fh015_mesh_gate_20260527_1530`
- Remote volume mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_15x23p_dp_balanced_light_bl2fh015_mesh_gate_20260527_1530\op_0057_volume_mesh.msh.h5`
- Cells: `631531`
- Minimum orthogonal quality: `0.19`
- Invalid-dihedral faces: `22`
- Boundary-layer stair-step locations: `3`
- Volume mesh bytes: `87655410`

Mesh quality is better than the BL2/0.15 baseline in minimum orthogonal quality and invalid-dihedral count, so this row is not rejected on meshing.

## MRF Evidence

- Initial 25-iteration setup run: `pyfluent_mrf_runs\caeses44_15x23p_dp_balanced_light_bl2fh015_mrf_it25_fastscreen_20260527_1532`
- Continuation to cumulative 300 iterations: `pyfluent_mrf_runs\caeses44_15x23p_dp_balanced_light_bl2fh015_mrf_it300_fastscreen_20260527_1541`

Final cumulative 300-iteration metrics:

- `Fx=145.573 N`
- `Mx=0.523593 N m`
- `KT=1.56976`
- `KQ=0.0148191`
- `eta0=21.0738`
- mass imbalance `0.034306%`
- final residual row: continuity `5.0974e-03`, x/y/z velocity about `1.5833e-04/2.0877e-04/2.0897e-04`, k `1.8718e-03`, omega `1.7224e-02`

Monitor samples:

| Cumulative iteration | Fx N | Mx N m | KT | KQ | Mass imbalance % |
|---:|---:|---:|---:|---:|---:|
| 25 | -470.644 | -0.572614 | 5.0751 | 0.016207 | 0.090787 |
| 50 | -2611.778 | 0.833529 | 28.1636 | 0.023591 | 0.378827 |
| 75 | -1083.224 | 3.629957 | 11.6807 | 0.102737 | 0.374216 |
| 100 | -244.457 | 7.019370 | 2.6361 | 0.198667 | 0.262786 |
| 125 | 83.426 | 5.132170 | 0.8996 | 0.145254 | 0.111591 |
| 150 | 263.211 | 2.084288 | 2.8383 | 0.058991 | 0.077220 |
| 175 | 278.936 | 0.738812 | 3.0079 | 0.020910 | 0.039528 |
| 200 | 252.426 | 0.175445 | 2.7220 | 0.004966 | 0.046132 |
| 225 | 218.981 | 0.063051 | 2.3613 | 0.001785 | 0.048989 |
| 250 | 177.913 | 0.325906 | 1.9185 | 0.009224 | 0.035633 |
| 300 | 145.573 | 0.523593 | 1.5698 | 0.014819 | 0.034306 |

## Industry-Standard Decision

Reject this design point for DOE ranking. Although mass balance and residuals are acceptable for a screening continuation, the loading trend is not a plausible nearby perturbation of the accepted BL2/0.15 baseline:

- Baseline at 300 iterations: `KT=0.182015`, `KQ=0.205983`
- `DP_BALANCED_LIGHT` at 300 iterations: `KT=1.56976`, `KQ=0.0148191`
- The candidate thrust changed sign during the run and ended about `8.6x` the baseline `KT`, while torque coefficient was about `7%` of the baseline `KQ`.

This is not suitable for DOE/RSO response-surface fitting. The next screening step should use much smaller parameter moves, preferably one-factor micro-perturbations or a reduced DOE bound around the validated baseline.
