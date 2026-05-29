# CAESES 4.4 15x23P MRF Convergence Audit

- Status: **NOT_READY_RESTART_FAILED**
- Decision: Treat 275 iterations as the last valid state, but repair mesh/restart robustness before DOE/RSO.
- Final restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl3_mrf_cont100_from175_chunk25_20260527_1057\op_0057_mrf_smoke.cas.h5`
- Cumulative iterations: `275`
- Final force/moment: `Fx=-16.7532 N`, `Mx=-7.25734 N m`.
- Final coefficients: `KT=0.18066`, `KQ=0.205402`, `eta0=0.175`.
- Final continuity residual: `0.084393`; initial smoke residual was `0.57159`.
- Final mass imbalance: `0.000217%`; final y+ p95 `43.682`.
- Failed extension: `caeses44_15x23p_openwater_bl3_mrf_cont50_from275_chunk25_20260527_1104` stopped at `iterate_to_25` and wrote no case/data.

## Final Trend

- Last 25-iteration sample change: Fx `-0.249%`, Mx `0.05%`, KQ `-0.05%`.
- Last 50-iteration change: Fx `1.503%`, Mx `0.202%`, KQ `-0.202%`.

## Monitor Samples

| Cumulative iter | Fx N | Mx N m | KT | KQ | Mass imbalance % | Continuity | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 32.1822 | -0.25397 | 0.34703 | 0.007188 | 0.0084 | 0.57159 | 41.091 |
| 50 | 9.8816 | -4.40399 | 0.10656 | 0.124645 | 0.003344 | 0.49738 | 51.191 |
| 75 | -5.3857 | -6.68752 | 0.05808 | 0.189275 | 0.001919 | 0.45034 | 49.003 |
| 100 | -12.6184 | -7.08589 | 0.13607 | 0.20055 | 0.001591 | 0.4023 | 45.672 |
| 125 | -16.0322 | -7.15018 | 0.17288 | 0.202369 | 0.000749 | 0.35592 | 44.1 |
| 150 | -16.9187 | -7.25396 | 0.18244 | 0.205307 | 0.000293 | 0.27042 | 43.444 |
| 175 | -16.835 | -7.26306 | 0.18154 | 0.205564 | 0.001123 | 0.21325 | 43.619 |
| 200 | -16.9926 | -7.28546 | 0.18324 | 0.206198 | 2.4e-05 | 0.15934 | 43.7 |
| 225 | -17.0088 | -7.272 | 0.18341 | 0.205817 | 0.00011 | 0.1226 | 44.075 |
| 250 | -16.7117 | -7.26094 | 0.18021 | 0.205504 | 0.000139 | 0.10073 | 44.203 |
| 275 | -16.7532 | -7.25734 | 0.18066 | 0.205402 | 0.000217 | 0.084393 | 43.682 |

## Industry-Standard Decision

- The 275-iteration state is the last valid restart, but the branch is not robust enough for DOE/RSO.
- Force and torque are close to flat over the last 25 iterations, but force still misses the last-50 stability threshold and the next restart failed before advancing.
- The next gate should repair or relax the refined mesh/restart path before spending more time on optimization or design studies.
