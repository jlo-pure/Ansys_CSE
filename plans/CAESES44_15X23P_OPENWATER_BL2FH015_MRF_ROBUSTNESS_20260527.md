# CAESES 4.4 15x23P MRF Convergence Audit

- Status: **BASELINE_CANDIDATE_NOT_DOE_READY**
- Decision: Use the cumulative 300-iteration case as a monitored baseline candidate, then run mesh sensitivity before DOE/RSO.
- Final restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl2fh015_mrf_cont25_from275_20260527_1115\op_0057_mrf_smoke.cas.h5`
- Cumulative iterations: `300`
- Final force/moment: `Fx=-16.8793 N`, `Mx=-7.27785 N m`.
- Final coefficients: `KT=0.18202`, `KQ=0.205983`, `eta0=0.176`.
- Final continuity residual: `0.086072`; initial smoke residual was `0.56742`.
- Final mass imbalance: `0.000202%`; final y+ p95 `51.808`.

## Final Trend

- Last 25-iteration sample change: Fx `-1.154%`, Mx `0.282%`, KQ `-0.282%`.
- Last 50-iteration change: Fx `-0.138%`, Mx `0.004%`, KQ `-0.004%`.

## Monitor Samples

| Cumulative iter | Fx N | Mx N m | KT | KQ | Mass imbalance % | Continuity | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 31.8461 | -0.26847 | 0.34341 | 0.007598 | 0.007712 | 0.56742 | 48.452 |
| 50 | 9.3064 | -4.41065 | 0.10035 | 0.124833 | 0.002935 | 0.50303 | 60.407 |
| 75 | -5.6572 | -6.73281 | 0.061 | 0.190557 | 0.002868 | 0.45548 | 57.37 |
| 100 | -12.6924 | -7.11116 | 0.13687 | 0.201265 | 0.001152 | 0.40379 | 53.5 |
| 125 | -16.074 | -7.17049 | 0.17333 | 0.202944 | 0.000171 | 0.36027 | 51.686 |
| 150 | -16.9636 | -7.2768 | 0.18292 | 0.205953 | 0.000643 | 0.27087 | 50.935 |
| 175 | -17.0129 | -7.29393 | 0.18346 | 0.206438 | 0.000451 | 0.21592 | 51.334 |
| 200 | -17.0224 | -7.31417 | 0.18356 | 0.207011 | 0.000825 | 0.16055 | 51.596 |
| 225 | -17.1548 | -7.29842 | 0.18499 | 0.206565 | 0.000557 | 0.12458 | 51.908 |
| 250 | -16.8561 | -7.27814 | 0.18177 | 0.205991 | 7.2e-05 | 0.1032 | 52.247 |
| 275 | -16.6868 | -7.29839 | 0.17994 | 0.206564 | 0.000123 | 0.087933 | 51.621 |
| 300 | -16.8793 | -7.27785 | 0.18202 | 0.205983 | 0.000202 | 0.086072 | 51.808 |

## Industry-Standard Decision

- The final force, torque, mass balance, and y+ are stable enough to treat this as the first CAESES MRF baseline candidate.
- This is still not DOE/RSO-ready because a single mesh and a still-high continuity residual do not satisfy a production propeller open-water validation gate.
- The next gate should be mesh sensitivity around the same CAESES STEP domain and MRF setup, not geometry optimization.
