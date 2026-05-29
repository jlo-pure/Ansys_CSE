# CAESES 4.4 15x23P MRF Convergence Audit

- Status: **BASELINE_CANDIDATE_NOT_DOE_READY**
- Decision: Use the cumulative 300-iteration case as a monitored baseline candidate, then run mesh sensitivity before DOE/RSO.
- Final restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl2fh015_fine_g35v120_mrf_cont75_from225_chunk25_20260527_1148\op_0057_mrf_smoke.cas.h5`
- Cumulative iterations: `300`
- Final force/moment: `Fx=-16.7514 N`, `Mx=-7.22128 N m`.
- Final coefficients: `KT=0.18064`, `KQ=0.204382`, `eta0=0.176`.
- Final continuity residual: `0.085438`; initial smoke residual was `0.55628`.
- Final mass imbalance: `1.6e-05%`; final y+ p95 `45.739`.

## Final Trend

- Last 25-iteration sample change: Fx `-1.173%`, Mx `0.172%`, KQ `-0.172%`.
- Last 50-iteration change: Fx `-0.165%`, Mx `0.076%`, KQ `-0.076%`.

## Monitor Samples

| Cumulative iter | Fx N | Mx N m | KT | KQ | Mass imbalance % | Continuity | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 31.6511 | -0.2553 | 0.3413 | 0.007226 | 0.007533 | 0.55628 | 42.644 |
| 50 | 9.3403 | -4.38553 | 0.10072 | 0.124122 | 0.003128 | 0.48968 | 53.09 |
| 75 | -5.4035 | -6.66201 | 0.05827 | 0.188553 | 0.001138 | 0.45386 | 50.266 |
| 100 | -12.3767 | -7.02584 | 0.13346 | 0.19885 | 0.000583 | 0.39784 | 47.728 |
| 125 | -15.7089 | -7.09987 | 0.16939 | 0.200945 | 0.000857 | 0.31635 | 45.683 |
| 150 | -16.838 | -7.20032 | 0.18157 | 0.203788 | 0.00059 | 0.25798 | 44.982 |
| 175 | -16.9851 | -7.22723 | 0.18316 | 0.20455 | 0.000264 | 0.17878 | 45.101 |
| 200 | -16.9183 | -7.23219 | 0.18244 | 0.20469 | 0.000585 | 0.12997 | 45.219 |
| 225 | -17.0242 | -7.24212 | 0.18358 | 0.204971 | 0.000501 | 0.11345 | 45.553 |
| 250 | -16.7237 | -7.22677 | 0.18034 | 0.204537 | 0.000367 | 0.10338 | 46.025 |
| 275 | -16.5572 | -7.2337 | 0.17854 | 0.204733 | 0.000194 | 0.089607 | 45.681 |
| 300 | -16.7514 | -7.22128 | 0.18064 | 0.204382 | 1.6e-05 | 0.085438 | 45.739 |

## Industry-Standard Decision

- The final force, torque, mass balance, and y+ are stable enough to treat this as the first CAESES MRF baseline candidate.
- This is still not DOE/RSO-ready because a single mesh and a still-high continuity residual do not satisfy a production propeller open-water validation gate.
- The next gate should be mesh sensitivity around the same CAESES STEP domain and MRF setup, not geometry optimization.
