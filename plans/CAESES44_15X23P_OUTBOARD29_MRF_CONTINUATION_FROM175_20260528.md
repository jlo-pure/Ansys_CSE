# CAESES 15x23p Outboard 29 mph MRF Continuation From 175

Date: 2026-05-28

## Run

- Run id: `caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from175_20260527_1846`
- Local run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from175_20260527_1846`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from175_20260527_1846`
- Source restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from125_20260527_1839\op_0057_mrf_smoke.cas.h5`
- Output restart: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from175_20260527_1846\op_0057_mrf_smoke.cas.h5`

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
- Duration: `112.78 s`
- Case/data written: yes

## Result

| Fluent Iteration | New-OP Iteration | Run Iteration | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Continuity |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 485 | 185 | 10 | -2299.525 | -1065.781 | 0.170348 | 0.207224 | 0.175729 | 0.00016227 | 0.5181 |
| 495 | 195 | 20 | -2293.825 | -1065.773 | 0.169925 | 0.207223 | 0.175294 | 0.00008876 | 0.4884 |
| 505 | 205 | 30 | -2290.960 | -1065.577 | 0.169713 | 0.207185 | 0.175108 | 0.00003038 | 0.4589 |
| 515 | 215 | 40 | -2289.708 | -1065.354 | 0.169620 | 0.207141 | 0.175049 | 0.00001576 | 0.4294 |
| 525 | 225 | 50 | -2287.451 | -1065.276 | 0.169453 | 0.207126 | 0.174889 | 0.00000820 | 0.4068 |

Final residual row at Fluent iteration 525: continuity `0.4068`, x/y/z velocity `0.0000064 / 0.0000063 / 0.0000066`, k `0.0033572`, omega `0.0003239`.

## Delta From Previous Continuation

- Continuity residual reduction: `27.14%`
- Mass imbalance reduction: `96.82%`
- KT change: `-0.615%`
- KQ change: `-0.037%`
- eta0 change: `-0.578%`

This 50-iteration chunk movement: `KT` changed `-0.525%` and `KQ` changed `-0.047%`.
Last 10-iteration movement: `Fx` changed `0.099%`, `Mx` changed `0.007%`, `KT` changed `-0.099%`, and `KQ` changed `-0.007%`.

## Decision

This is now a reasonable fixed-geometry MRF freeze candidate for the real outboard operating point. Mass balance is effectively closed, torque is flat, and the last-10 thrust movement is under `0.1%`. The full 50-iteration KT drift is still about `-0.526%`, so final confidence should come from mesh/fine-grid validation rather than more same-mesh iteration alone.

Industry-standard decision: freeze this as the screening baseline candidate and move to mesh/fine-grid validation before DOE/RSO. If the fine-grid result shifts the coefficients beyond the screening tolerance, revisit the mesh/domain rather than launching geometry optimization from this single-grid result.
