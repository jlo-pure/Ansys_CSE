# CAESES 15x23p Outboard 29 mph MRF Continuation From 125

Date: 2026-05-28

## Run

- Run id: `caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from125_20260527_1839`
- Local run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from125_20260527_1839`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from125_20260527_1839`
- Source restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from75_20260527_1729\op_0057_mrf_smoke.cas.h5`
- Output restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from125_20260527_1839\op_0057_mrf_smoke.cas.h5`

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
- Duration: `115.72 s`
- Case/data written: yes

## Result

| Fluent Iteration | New-OP Iteration | Run Iteration | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Continuity |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 435 | 135 | 10 | -2321.628 | -1065.251 | 0.171985 | 0.207121 | 0.177506 | 0.001740 | 0.8727 |
| 445 | 145 | 20 | -2304.114 | -1065.335 | 0.170688 | 0.207138 | 0.176153 | 0.001044 | 0.7688 |
| 455 | 155 | 30 | -2286.574 | -1065.234 | 0.169388 | 0.207118 | 0.174829 | 0.000594 | 0.6818 |
| 465 | 165 | 40 | -2291.438 | -1065.396 | 0.169749 | 0.207150 | 0.175174 | 0.000414 | 0.6159 |
| 475 | 175 | 50 | -2301.612 | -1065.675 | 0.170502 | 0.207204 | 0.175906 | 0.000258 | 0.5583 |

Final residual row at Fluent iteration 475: continuity `0.5583`, x/y/z velocity `0.0000076 / 0.0000073 / 0.0000077`, k `0.0041969`, omega `0.0004458`.

## Delta From Previous Continuation

- Continuity residual reduction: `43.59%`
- Mass imbalance reduction: `90.38%`
- KT change: `-0.890%`
- KQ change: `0.062%`
- eta0 change: `-0.951%`

Last 10-iteration movement: `Fx` changed `-0.444%`, `Mx` changed `-0.026%`, `KT` changed `0.444%`, and `KQ` changed `0.026%`.

## Decision

This continuation is healthy but not quite frozen: the case/data were written, mass conservation improved to about `0.00026%`, and continuity dropped to `0.5583`. Torque is essentially flat, but thrust/KT still moved enough that freezing the baseline now would be premature.

Industry-standard decision: keep geometry fixed and run one more short monitored restart chunk, or stop here only if the next task is qualitative setup review. For a DOE/RSO baseline, wait for KT and KQ to settle together, then run mesh/fine-grid validation before ranking geometry variants.
