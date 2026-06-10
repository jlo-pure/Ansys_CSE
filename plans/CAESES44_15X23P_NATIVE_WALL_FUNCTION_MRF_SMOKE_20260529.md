# CAESES 15x23P Native Wall-Function MRF Smoke - 2026-05-29

## Decision

Reject the idea that the repaired-pitch anomaly is only caused by using SST with an unresolved near-wall mesh.

The accepted native CAESES mesh was rerun with a wall-function-appropriate setup:

- Mesh: `pyfluent_step_runs\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001`
- Remote mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- MRF run: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it25_20260529_001`
- Operating point: `outboard_15x23_29mph1520rpm`
- Cores: `5`, using `floor(358871 / 60000)`
- Viscous model: `realizable-ke`
- Pressure scheme: `second-order`
- Momentum scheme: `first-order-upwind`
- Implicit body force: `enable`
- Prop wall mode: `relative-zero`
- Axial flow direction: `minus-x-to-plus-x`

## Result

The run completed and wrote case/data, so this is a setup-valid diagnostic. Physics are still rejected.

| Iter | Fx N | Mx N m | abs(KT) | abs(KQ) | abs(eta0) | Mass imbalance % | y+ p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `5` | `10436.91` | `-777.15` | `0.77316` | `0.15110` | `1.09381` | `0.02051` | `417.38` |
| `10` | `13099.75` | `-931.51` | `0.97042` | `0.18112` | `1.14537` | `0.00359` | `410.83` |
| `15` | `15976.93` | `-1101.27` | `1.18356` | `0.21413` | `1.18160` | `0.00491` | `433.50` |
| `20` | `19203.93` | `-1321.73` | `1.42262` | `0.25699` | `1.18337` | `0.00285` | `476.89` |
| `25` | `22319.19` | `-1561.79` | `1.65339` | `0.30367` | `1.16393` | `0.00114` | `526.95` |

Final pressure force dominates axial load: `22283.03 N` pressure force versus `36.17 N` viscous force in X.

Mass balance is good by iteration 25, so this is not a simple boundary-flow leak. `abs(eta0)>1` and `abs(KT)` about `9.8x` the accepted `0.16945` baseline still reject the run as physical CFD.

## Industry-Standard Sanity Check

For an unresolved-wall mesh with y+ in the hundreds, switching from SST to a k-epsilon wall-function-style setup is a reasonable screening diagnostic. Because the high-thrust/eta>1 behavior remains, the next gate should not be another turbulence-model swap by itself.

## Next Gate

Keep the CAESES-native geometry fixed and run a targeted field/setup diagnostic:

1. Use the saved case/data from this run as a readable checkpoint only.
2. Generate axial pressure/velocity station slices upstream, through the rotor, and downstream.
3. Compare pressure-jump sign and magnitude against the expected actuator-disk/open-water order of magnitude.
4. Verify inlet/outlet pressure-reference handling and rotating/stationary frame setup before any longer continuation.

Do not start DOE/RSO and do not continue this branch as a physical baseline.
