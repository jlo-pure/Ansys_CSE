# CAESES 15x23P Native Wall-Function 400-Iteration Convergence - 2026-05-29

## Decision

Reject the hypothesis that the high `KT` / `eta0 > 1` result is only a short-run convergence artifact.

The accepted native CAESES mesh was continued through a monitored realizable k-epsilon wall-function branch to 400 cumulative iterations. The run improves from the 25-iteration startup transient, but it settles into a still-nonphysical high-load family:

- Final `absKT = 1.355777`
- Final `absKQ = 0.291225`
- Final `absEta0 = 0.995193`
- Final mass imbalance `= 0.000009%`
- Final y+ p95 `= 670.24`
- Pressure force still dominates axial load: `18266.80 N` pressure vs `34.86 N` viscous

The original 25-iteration result was not converged, but convergence does not recover the expected open-water coefficient band. DOE/RSO remains blocked.

## Run Chain

Mesh:

```text
C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5
```

Run chunks:

```text
pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it100_monitored_20260529_001
pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it200_monitored_20260529_001
pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it300_monitored_20260529_001
pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_monitored_20260529_001
```

Setup:

| Setting | Value |
|---|---|
| Operating point | `outboard_15x23_29mph_1520rpm` |
| Inlet speed | `12.96416 m/s` |
| Omega | `159.174027781883 rad/s` |
| Axial direction | `minus-x-to-plus-x` |
| Domain topology | `full` |
| Viscous model | `realizable-ke` |
| Pressure scheme | `second-order` |
| Momentum scheme | `first-order-upwind` |
| Implicit body force | enabled |
| Prop wall mode | `relative-zero` |
| Cores | `5`, from `floor(358871 / 60000)` |

## Monitor Summary

| Cum iter | Fx N | Mx N m | abs(KT) | abs(KQ) | abs(eta0) | Mass imbalance % | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `25` | `22319.19` | `-1561.79` | `1.653394` | `0.303665` | `1.163934` | `0.001138` | `526.95` |
| `100` | `25368.40` | `-2059.61` | `1.879278` | `0.400459` | `1.003182` | `0.000263` | `574.93` |
| `200` | `20166.98` | `-1638.53` | `1.493959` | `0.318587` | `1.002438` | `0.000031` | `634.38` |
| `300` | `18871.92` | `-1536.00` | `1.398022` | `0.298652` | `1.000682` | `0.000130` | `665.39` |
| `400` | `18301.66` | `-1497.80` | `1.355777` | `0.291225` | `0.995193` | `0.000009` | `670.24` |

The load is flattening slowly by 400 iterations, but it is still roughly `8.0x` the current accepted `KT=0.16945` reference. The pressure force remains the source of the axial load.

## Industry-Standard Sanity Check

A 400-iteration steady MRF run with excellent mass balance is enough to reject the quick explanation that the result is only an impulsive-start transient. However, this is still not a validated marine propeller CFD baseline:

- A steady MRF model can be a screening tool, but open-water propeller validation normally still needs geometry fidelity, domain/blockage checks, near-wall treatment consistency, grid sensitivity, and a reference coefficient curve before DOE.
- `y+` in the hundreds is acceptable only for a wall-function screening branch; it is not a final viscous-torque-quality mesh.
- The coefficient result is pressure-dominated and still outside the expected physical band, so the next gate must target geometry/setup/load-source diagnostics, not optimization.

## Next Gate

Keep the native CAESES geometry fixed as the source, but do not treat it as CFD-valid yet.

Next useful CAESES-native geometry step: build a copy-only closed finite tip-cap feature that preserves the current accepted parameters (`RADIUS`, `NOB`, `PITCH_DELTA`, `SKEW_TIP`, `RAKE_TIP`, `TIP_PARAMETER`, `TIP_SMOOTHING`) and proves the final BRep remains full-prop, watertight, and solver-readable. The prior finite terminal-ring edit cleaned the blade sheet but left it open, so the final BRep dropped the blades.

Next useful CFD step after a solver-readable closed-cap export: repeat the short wall-function MRF gate, then continue only if `KT/KQ/eta0` move toward a physical band.
