# CAESES 15x23p Corrected-Axis Solver Stability Gate - 2026-05-28

## Purpose

This gate checks whether the corrected-axis CAESES 15x23p branch is failing primarily because of numerical instability, or because the geometry/operating-point setup is physically wrong.

Industry-standard check: a conservative first-order startup is useful as a stability gate before any second-order/PRESTO continuation or DOE/RSO work. It can prove mass-balance and axis consistency, but it does not validate the open-water response by itself. A usable propeller baseline still needs plausible `KT`, `KQ`, efficiency, convergence, y+, and grid-sensitivity behavior.

## Evidence

- Local run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_baseline_negzaxis_to_x_firstorder_presto_ibf_mrf_it100_20260528_001`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_baseline_negzaxis_to_x_firstorder_presto_ibf_mrf_it100_20260528_001`
- Source mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_baseline_negzaxis_to_x_fluidonly_fixfh_meshdiag_20260528_001\op_0057_volume_mesh.msh.h5`
- Machine-readable results: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_CORRECTED_AXIS_SOLVER_STABILITY_GATE_20260528.csv` and `.json`

## Setup

- Operating point: `outboard_15x23_29mph_1520rpm`
- `V=12.96416 m/s`, `omega=159.174027781883 rad/s`
- `D=0.381 m`, `rho=998.2 kg/m3`
- Source mode: mesh setup
- Iterations: `100` in `25`-iteration chunks
- Core rule: `floor(354354 / 60000) = 5`, capped below `12`
- Flow direction: `minus-x-to-plus-x`
- Velocity formulation: `absolute`
- Pressure scheme: `presto`
- Momentum scheme: `first-order-upwind`
- Implicit body force treatment: enabled
- Prop wall mode: moving wall, relative zero
- Turbulence model: SST

## Monitor

| Iteration | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Lateral force / abs(Fx) | Decision |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `25` | `24994.198` | `-1420.958` | `1.851557` | `0.276283` | `1.432617` | `0.003733` | `0.001566` | Stable, high-load |
| `50` | `31965.688` | `-1791.170` | `2.368001` | `0.348265` | `1.453515` | `0.001400` | `0.002741` | Stable, high-load |
| `75` | `28572.919` | `-1635.960` | `2.116667` | `0.318087` | `1.422506` | `0.003433` | `0.002829` | Stable, high-load |
| `100` | `25531.731` | `-1511.824` | `1.891377` | `0.293950` | `1.375471` | `0.000375` | `0.002686` | Stable, high-load |

## Decision

The conservative first-order gate passes numerical stability: mass imbalance stayed below `0.004%`, and lateral force stayed below `0.003` of `abs(Fx)` through `100` iterations. This rejects immediate numerical divergence as the only blocker.

The branch still fails physical validity. `KT` remains about `1.89-2.37`, `KQ` about `0.276-0.348`, and open-water efficiency remains greater than `1.0`. That is not a plausible open-water propeller baseline for the current target, so it is not DOE/RSO-ready.

Do not continue by simply adding more iterations or switching straight back to second-order. The next gate should audit the corrected-axis CAESES geometry and kinematics: actual pitch distribution, handedness, rotation sign, flow direction, and advance-ratio convention relative to the 15 x 23 in / 29 mph / 1520 rpm target.
