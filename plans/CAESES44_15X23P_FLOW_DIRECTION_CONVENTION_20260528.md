# CAESES 15x23p Flow Direction Convention Probe - 2026-05-28

## Result

The runner now has an explicit flow-direction control, but the corrected-axis swept/rake branch is still blocked for CFD ranking.

Industry-standard decision: do not run DOE, RSO, or long convergence from this swept/rake branch. A propeller open-water setup must prove the intended advance-flow direction and rotation convention before coefficient ranking. These short smokes are useful convention diagnostics, but they do not return to the accepted baseline order of magnitude.

## Code Change

- `tools\run-openprop-pyfluent-mrf-smoke.py` now supports `--axial-flow-direction minus-x-to-plus-x|plus-x-to-minus-x`.
- `tools\invoke-openprop-pyfluent-mrf-smoke.ps1` now supports `-AxialFlowDirection`.
- The default remains `minus-x-to-plus-x`, preserving the old minimum-X inlet and maximum-X outlet behavior.
- Reverse flow sets the maximum-X cap as inlet and minimum-X cap as outlet without rebuilding the mesh.
- Coefficient output now records `expectedThrustDirectionSign`, `thrustAlongExpectedDirectionN`, and `expectedDirectionKT` for convention debugging.

## Test Matrix

Mesh: `pyfluent_step_runs\caeses44_rake_zaxis_to_x_fluidonly_fixfh_improve_mesh_20260528_001`, `359847` cells, `5` solve cores by `floor(359847 / 60000)`.

| Flow direction | Run | Omega rad/s | Fx N | Mx N m | KT abs | KQ abs | eta0 abs | Continuity |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `-X -> +X` | `caeses44_rake_zaxis_to_x_fluidonly_mrf_it25_20260528_001` | `+159.174027781883` | `22761.6629` | `-1363.21055` | `1.68617` | `0.265055` | `1.35992` | `0.40319` |
| `-X -> +X` | `caeses44_rake_zaxis_to_x_fluidonly_mrf_it25_negomega_20260528_001` | `-159.174027781883` | `12050.4239` | `-668.782617` | `0.892689` | `0.130034` | `1.46754` | `0.35149` |
| `+X -> -X` | `caeses44_rake_zaxis_to_x_flow_reverse_mrf_it25_20260528_001` | `+159.174027781883` | `-14074.8794` | `779.610150` | `1.04266` | `0.151583` | `1.47041` | `0.40788` |
| `+X -> -X` | `caeses44_rake_zaxis_to_x_flow_reverse_mrf_it25_negomega_20260528_001` | `-159.174027781883` | `-25066.6061` | `1428.35350` | `1.85692` | `0.277721` | `1.42933` | `0.44857` |

The reverse-flow runs correctly swap inlet/outlet zones:

- Inlet: `stationary_fluid-solid:1:001`.
- Outlet: `stationary_fluid-solid:1:002`.

## Interpretation

The reverse-flow cases mirror the force and moment signs but do not restore an accepted coefficient magnitude. The lowest-loading short smoke remains far above the accepted non-rake real-operating-point baseline order of magnitude.

This means the immediate blocker is no longer "we cannot control the convention." We can. The blocker is that the swept/rake corrected-axis branch does not yet reproduce the validated baseline behavior.

## Decision

Stop this branch for DOE/RSO. The next gate should return to the accepted non-rake 15x23p baseline geometry, rebuild it with the explicit `Z -> +X` axis and explicit flow-direction runner, and prove it reproduces the previously accepted real-operating-point `KT/KQ` order of magnitude. After that, reapply swept/rake geometry changes one at a time.
