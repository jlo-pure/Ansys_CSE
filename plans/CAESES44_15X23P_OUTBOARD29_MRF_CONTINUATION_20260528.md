# CAESES 15x23p Outboard 29 mph MRF Continuation

Date: 2026-05-28

## Run

- Run id: `caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from25_20260527_1817`
- Local run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from25_20260527_1817`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from25_20260527_1817`
- Source restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_it25_20260527_1759\op_0057_mrf_smoke.cas.h5`
- Output restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from25_20260527_1817\op_0057_mrf_smoke.cas.h5`

## Operating Point

- Name: `outboard_15x23_29mph_1520rpm`
- Diameter: `0.381 m`
- Advance ratio: `1.34315789473684`
- Inlet speed: `12.96416 m/s`
- Shaft speed: `1520.000000 rpm`
- Angular speed: `159.174027781883 rad/s`

## Execution

- Status: `success`
- Cores: `9` from `floor(594043 / 60000)`
- Iterations: `50` in `10`-iteration chunks
- Duration: `181.06 s`
- Case/data written: yes

## Result

| Fluent Iteration | Run Iteration | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Continuity |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 335 | 10 | -2335.320 | -1044.249 | 0.172999 | 0.203038 | 0.182144 | 0.129406 | 24.1950 |
| 345 | 20 | -2278.026 | -1051.123 | 0.168755 | 0.204374 | 0.176513 | 0.076653 | 13.7450 |
| 355 | 30 | -2286.562 | -1051.376 | 0.169387 | 0.204424 | 0.177132 | 0.048640 | 8.4958 |
| 365 | 40 | -2295.999 | -1052.437 | 0.170086 | 0.204630 | 0.177684 | 0.032173 | 5.5970 |
| 375 | 50 | -2311.271 | -1057.534 | 0.171218 | 0.205621 | 0.178004 | 0.019726 | 3.8116 |

Final residual row at Fluent iteration 375: continuity `3.8116`, x/y/z velocity `0.0001182 / 0.0000149 / 0.0000151`, k `0.0082438`, omega `0.0011972`.

## Delta From 25-Iteration Smoke

- Continuity residual reduction: `92.03%`
- Mass imbalance reduction: `94.20%`
- KT change: `0.366%`
- KQ change: `4.154%`
- eta0 change: `-3.637%`

Last 10-iteration movement: `Fx` changed `-0.665%`, `Mx` changed `-0.484%`, `KT` changed `0.665%`, and `KQ` changed `0.484%`.

## Decision

This continuation is a useful and clean restart pass: the case/data were written, mass conservation is now below `0.02%`, and the coefficient levels are close to the previous accepted low-speed coefficient scale after applying the real outboard operating point.

Industry-standard decision: do not use this state for DOE/RSO ranking yet. Open-water propeller CFD screening should not rank geometry changes until thrust, torque, residual trend, and mass balance have settled at the operating point. Continue from this restart in short monitored chunks; after the baseline is stable, repeat the same mesh-sensitivity/fine-grid validation before using the result as an optimization baseline.
