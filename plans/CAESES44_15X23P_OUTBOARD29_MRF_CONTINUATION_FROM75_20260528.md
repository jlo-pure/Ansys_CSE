# CAESES 15x23p Outboard 29 mph MRF Continuation From 75

Date: 2026-05-28

## Run

- Run id: `caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from75_20260527_1729`
- Local run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from75_20260527_1729`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from75_20260527_1729`
- Source restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from25_20260527_1817\op_0057_mrf_smoke.cas.h5`
- Output restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from75_20260527_1729\op_0057_mrf_smoke.cas.h5`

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
- Duration: `151.88 s`
- Case/data written: yes

## Result

| Fluent Iteration | New-OP Iteration | Run Iteration | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Continuity |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 385 | 85 | 10 | -2334.520 | -1062.471 | 0.172940 | 0.206581 | 0.178959 | 0.016698 | 2.6985 |
| 395 | 95 | 20 | -2347.889 | -1065.097 | 0.173930 | 0.207091 | 0.179540 | 0.010799 | 1.9738 |
| 405 | 105 | 30 | -2330.252 | -1065.618 | 0.172624 | 0.207193 | 0.178104 | 0.006931 | 1.4901 |
| 415 | 115 | 40 | -2317.489 | -1065.265 | 0.171678 | 0.207124 | 0.177187 | 0.003588 | 1.1924 |
| 425 | 125 | 50 | -2322.268 | -1065.010 | 0.172032 | 0.207074 | 0.177595 | 0.002682 | 0.9898 |

Final residual row at Fluent iteration 425: continuity `0.9898`, x/y/z velocity `0.0000151 / 0.0000089 / 0.0000091`, k `0.0056318`, omega `0.0006646`.

## Delta From Previous Continuation

- Continuity residual reduction: `74.03%`
- Mass imbalance reduction: `86.40%`
- KT change: `0.476%`
- KQ change: `0.707%`
- eta0 change: `-0.229%`

Last 10-iteration movement: `Fx` changed `-0.206%`, `Mx` changed `0.024%`, `KT` changed `0.206%`, and `KQ` changed `-0.024%`.

## Decision

This continuation is healthy: the case/data were written, mass conservation improved to about `0.0027%`, continuity dropped below `1.0`, and thrust/torque are approaching a flat monitor trend at the real outboard operating point.

Industry-standard decision: keep this as monitored convergence evidence, not a DOE/RSO baseline yet. A steady open-water propeller screening baseline should show settled thrust/torque and a cleaner residual trend before ranking geometry variants. Continue one more short restart chunk from this case/data, then reassess whether the monitors are flat enough to freeze the baseline and move to mesh/fine-grid validation.
