# CAESES 15x23p Pitch23 Convergence Continuation - 2026-05-29

Status: `PITCH23_CONTINUATION_DIVERGED`

## Purpose

Test whether the repaired pitch23 25-iteration MRF smoke was only an unconverged startup transient. Both continuations restart from:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_pitch23_ztox_mrf_it25_20260529_001\op_0057_mrf_smoke.cas.h5`

Shared-host core rule: `floor(358871 / 60000) = 5`, capped at `12`.

## Continuation A - Second Order

Run:

`pyfluent_mrf_runs\caeses44_pitch23_ztox_mrf_cont50_from25_20260529_001`

Settings: `50` iterations, `10`-iteration chunks, `PRESTO`, `second-order-upwind`, implicit body force enabled, fast reports.

| Continuation iter | Fx N | Mx N m | absKT | absKQ | eta0 | mass imbalance % |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 27760.361 | -2059.202 | 2.056473 | 0.400380 | 1.097990 | 0.001533 |
| 20 | 31595.651 | -2436.769 | 2.340589 | 0.473792 | 1.056051 | 0.153549 |
| 30 | 32193.368 | -2551.976 | 2.384868 | 0.496192 | 1.027453 | 1.432555 |
| 40 | 49204.214 | -3447.605 | 3.645022 | 0.670333 | 1.162404 | 12.683618 |
| 50 | 814894.404 | -51361.503 | 60.366944 | 9.986438 | 1.292218 | 300.784841 |

## Continuation B - First Order

Run:

`pyfluent_mrf_runs\caeses44_pitch23_ztox_mrf_cont50_from25_firstorder_20260529_001`

Settings: `50` iterations, `10`-iteration chunks, `PRESTO`, `first-order-upwind`, implicit body force enabled, fast reports.

| Continuation iter | Fx N | Mx N m | absKT | absKQ | eta0 | mass imbalance % |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 29597.956 | -2162.259 | 2.192601 | 0.420417 | 1.114875 | 0.015357 |
| 20 | 32178.251 | -2447.050 | 2.383748 | 0.475790 | 1.071006 | 0.056950 |
| 30 | 32097.212 | -2499.830 | 2.377744 | 0.486053 | 1.045753 | 0.459238 |
| 40 | 30116.923 | -2401.164 | 2.231046 | 0.466869 | 1.021553 | 5.325120 |
| 50 | 592545.322 | -38637.712 | 43.895442 | 7.512497 | 1.249057 | 60.106098 |

## Comparison to Accepted Branch

The accepted real-op branch used the same prop-wall zone family (`rotating_fluid-solid:16`) and similar prop-wall area, but it was a restart chain from a previously settled case and froze only after about `225` cumulative new-op iterations:

- `KT=0.169453`
- `KQ=0.207126`
- last-10 KT movement under `0.1%`
- final mass imbalance `0.0000082%`

The repaired pitch23 branch does not approach that behavior when continued from its 25-iteration case/data. Both tested continuations initially remain in the high-load nonphysical band and then lose mass balance.

## Decision

This rejects "just keep iterating the current repaired pitch23 restart" as the next action. The 25-iteration smoke was not converged, but the continuation evidence points to solver/mesh/setup instability rather than a benign startup transient that will settle into the accepted KT/KQ band.

Industry-standard decision: do not continue either diverged branch and do not launch DOE/RSO. Return to setup stabilization with the repaired pitch23 geometry held fixed. The next useful gate is near-wall mesh/wall-treatment and solver-stability repair, with short chunked monitors and mass-balance stop criteria.
