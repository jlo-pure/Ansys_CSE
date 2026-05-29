# CAESES 15x23p Outboard 29 mph MRF Smoke

Date: 2026-05-28

## Run

- Run id: `caeses44_15x23p_outboard29mph1520rpm_mrf_it25_20260527_1759`
- Local run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_it25_20260527_1759`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_it25_20260527_1759`
- Source restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl2fh015_mrf_cont25_from275_20260527_1115\op_0057_mrf_smoke.cas.h5`
- Output restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_it25_20260527_1759\op_0057_mrf_smoke.cas.h5`

## Operating Point

- Name: `outboard_15x23_29mph_1520rpm`
- Diameter: `0.381 m`
- Advance ratio: `1.34315789473684`
- Inlet speed: `12.96416 m/s`
- Shaft speed: `1520 rpm`
- Angular speed: `159.174027781883 rad/s`

## Execution

- Status: `success`
- Cores: `9` from `floor(594043 / 60000)`
- Iterations: `25` in `5`-iteration chunks
- Duration: `136.73 s`
- Case/data written: yes

## Result

| Iteration | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % |
|---:|---:|---:|---:|---:|---:|---:|
| 305 | 3029.828 | -1458.420 | 0.224448 | 0.283567 | 0.169203 | 3.438397 |
| 310 | -1152.690 | -1136.436 | 0.085391 | 0.220962 | 0.082611 | 1.341381 |
| 315 | -1806.238 | -977.468 | 0.133805 | 0.190053 | 0.150503 | 0.777644 |
| 320 | -2165.241 | -990.729 | 0.160400 | 0.192632 | 0.178001 | 0.460791 |
| 325 | -2302.844 | -1015.356 | 0.170593 | 0.197420 | 0.184722 | 0.340371 |

Final residual row at iteration 325: continuity `4.7824e+01`, x/y/z velocity `1.6876e-03 / 5.4895e-05 / 5.3724e-05`, k `1.0860e-02`, omega `7.1812e-03`.

## Decision

The new operating point applied cleanly and the restart wrote case/data. This is a setup pass, not a converged CFD result. The large jump from the old `VA=1 m/s` restart to `VA=12.96416 m/s` caused the residuals and force history to reset hard; mass imbalance improved from `3.44%` to `0.34%` over 25 iterations, but the continuity residual is still high and the last samples are still moving.

Industry-standard decision: do not use this 25-iteration smoke for DOE/RSO ranking. Continue the same case in short chunks until force, torque, mass balance, and residuals settle at the new real operating point, then repeat the same mesh-sensitivity standard before treating the point as a baseline.
