# CAESES 4.4 15x23P MRF Convergence Audit

- Status: **BASELINE_CANDIDATE_NOT_DOE_READY**
- Decision: Use the cumulative 300-iteration case as a monitored baseline candidate, then run mesh sensitivity before DOE/RSO.
- Final restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl2fh015_coarse_g60v220_mrf_cont75_from225_chunk25_20260527_1213\op_0057_mrf_smoke.cas.h5`
- Cumulative iterations: `300`
- Final force/moment: `Fx=-16.7241 N`, `Mx=-7.32231 N m`.
- Final coefficients: `KT=0.18034`, `KQ=0.207241`, `eta0=0.173`.
- Final continuity residual: `0.079803`; initial smoke residual was `0.59658`.
- Final mass imbalance: `0.000527%`; final y+ p95 `56.583`.

## Final Trend

- Last 25-iteration sample change: Fx `-1.631%`, Mx `0.142%`, KQ `-0.142%`.
- Last 50-iteration change: Fx `-0.477%`, Mx `-0.026%`, KQ `0.026%`.

## Monitor Samples

| Cumulative iter | Fx N | Mx N m | KT | KQ | Mass imbalance % | Continuity | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 32.0027 | -0.25787 | 0.3451 | 0.007298 | 0.006318 | 0.59658 | 53.068 |
| 50 | 9.3558 | -4.42219 | 0.10089 | 0.12516 | 0.002996 | 0.49616 | 66.141 |
| 75 | -5.7559 | -6.78025 | 0.06207 | 0.191899 | 0.001715 | 0.46906 | 62.764 |
| 100 | -12.9257 | -7.13139 | 0.13938 | 0.201838 | 0.001397 | 0.40972 | 58.39 |
| 125 | -16.2085 | -7.20264 | 0.17478 | 0.203854 | 0.000692 | 0.38854 | 56.151 |
| 150 | -17.1222 | -7.32299 | 0.18463 | 0.20726 | 0.002004 | 0.30974 | 55.69 |
| 175 | -17.0771 | -7.34712 | 0.18415 | 0.207943 | 0.000686 | 0.22484 | 55.772 |
| 200 | -17.0279 | -7.35534 | 0.18362 | 0.208176 | 0.000543 | 0.1857 | 56.115 |
| 225 | -17.1135 | -7.3404 | 0.18454 | 0.207753 | 0.000717 | 0.1479 | 56.391 |
| 250 | -16.6448 | -7.32041 | 0.17949 | 0.207187 | 0.000602 | 0.10738 | 57.032 |
| 275 | -16.4558 | -7.33269 | 0.17745 | 0.207535 | 0.000475 | 0.092098 | 56.555 |
| 300 | -16.7241 | -7.32231 | 0.18034 | 0.207241 | 0.000527 | 0.079803 | 56.583 |

## Industry-Standard Decision

- The final force, torque, mass balance, and y+ are stable enough to treat this as the first CAESES MRF baseline candidate.
- This is still not DOE/RSO-ready because a single mesh and a still-high continuity residual do not satisfy a production propeller open-water validation gate.
- The next gate should be mesh sensitivity around the same CAESES STEP domain and MRF setup, not geometry optimization.
