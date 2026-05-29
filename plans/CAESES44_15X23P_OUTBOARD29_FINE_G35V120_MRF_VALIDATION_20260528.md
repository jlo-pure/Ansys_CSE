# CAESES 15x23p Outboard 29 mph Fine-Grid MRF Validation

Date: 2026-05-28

## Status

- Status: **SCREENING_GRID_VALIDATION_PASS**
- Operating point: `outboard_15x23_29mph_1520rpm`
- Target: 15 in diameter, 23 in pitch, 3 blades, 4.5 in hub class
- Speed point: `29 mph`, `3800 engine rpm`, `2.5:1` gear ratio, `1520 prop rpm`
- Solver point: `VA=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`

## Run Basis

- Baseline-grid freeze candidate: `pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from175_20260527_1846`
- Fine-grid source mesh: `pyfluent_step_runs\caeses44_15x23p_openwater_bl2fh015_fine_g35v120_mesh_gate_20260527_1148`
- Fine mesh: `839202` cells, min orthogonal quality `0.18`, `6` invalid-dihedral faces
- CPU rule: `floor(839202 / 60000) = 13`, clamped to `12` cores
- Fine-grid restart chain:
  - `caeses44_15x23p_outboard29mph1520rpm_fine_g35v120_mrf_cont50_from_low300_20260527_1857`
  - `caeses44_15x23p_outboard29mph1520rpm_fine_g35v120_mrf_cont50_from50_20260527_1902`
  - `caeses44_15x23p_outboard29mph1520rpm_fine_g35v120_mrf_cont50_from100_20260527_1905`
  - `caeses44_15x23p_outboard29mph1520rpm_fine_g35v120_mrf_cont50_from150_20260527_1911`

## Fine-Grid Continuation

| Fine iteration | Run | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Continuity |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 350 | `from_low300` | -2225.675 | -1039.340 | 0.164877 | 0.202083 | 0.174412 | 0.067026822 |  |
| 400 | `from50` | -2322.068 | -1057.243 | 0.172018 | 0.205564 | 0.178884 | 0.006834744 |  |
| 450 | `from100` | -2252.108 | -1056.311 | 0.166835 | 0.205383 | 0.173648 | 0.000329111 | 0.54636 |
| 500 | `from150` | -2271.602 | -1056.313 | 0.168279 | 0.205383 | 0.175151 | 0.000001772 | 0.37520 |

Final residual row at fine iteration 500: continuity `0.37520`, x/y/z velocity `0.0000042003 / 0.0000041361 / 0.0000044640`, k `0.0032617`, omega `0.00036657`.

## Baseline Versus Fine

| Case | Cells | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Continuity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline BL2/0.15 g45/v160 freeze | 594043 | -2287.451 | -1065.276 | 0.169453 | 0.207126 | 0.174889 | 0.000008196 | 0.40680 |
| fine BL2/0.15 g35/v120 | 839202 | -2271.602 | -1056.313 | 0.168279 | 0.205383 | 0.175151 | 0.000001772 | 0.37520 |

Fine-grid deltas versus baseline-grid freeze candidate:

- KT: `-0.692865%`
- KQ: `-0.841355%`
- eta0: `+0.149749%`
- Force magnitude: `-0.692865%`
- Moment magnitude: `-0.841355%`

Fine-grid final monitor movement:

- Last 10 iterations: `KT -0.166879%`, `KQ -0.011974%`
- Last 50 iterations: `KT +0.865596%`, `KQ +0.000240%`

## Decision

This passes the real operating-point screening grid-validation gate. The fine-grid coefficient shift is under `1%` versus the baseline-grid freeze candidate, mass conservation is effectively closed, residuals are still improving, and torque/KQ is flat. The final KT movement is acceptable for screening because the last-20 and last-10 trends are small after the speed-transition overshoot.

Industry-standard decision: keep this as a steady MRF/RANS screening baseline, not a production validation result. Do not reopen the broad DOE bounds that already failed response sanity. The next useful propeller gate is controlled source-side CAESES tip/topology repair or a deliberately tiny one-factor perturbation from this validated baseline, with the same per-design mesh and MRF monitor checks before any DOE/RSO ranking.
