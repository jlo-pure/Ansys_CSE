# CAESES 15x23P Native Pressure/Frame Audit - 2026-05-29

## Decision

`PRESSURE_FRAME_AUDIT_READABLE_BASIC_STATES_PASS`.

This is a setup audit of the saved Fluent case/data, not a new CFD solve. It keeps the accepted CAESES-native geometry fixed and checks whether Fluent is reading the expected MRF frame, pressure reference, and boundary pressure/velocity state before spending compute on a longer continuation.

## Source

- Audit run: `C:\Users\ohara\codex_cse_runs\openprop_pressure_frame_audit\caeses44_pitch23_native_pressure_frame_audit_20260529_002`
- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_pitch23_native_wallfn_reke_fo_it25_20260529_001\op_0057_mrf_smoke.cas.h5`
- Dynamic pressure at inlet: `83883 Pa`
- Tip speed: `30.323 m/s`
- Tip dynamic pressure: `4.589e+05 Pa`
- Source abs(KT): `1.6534`
- Source abs(KQ): `0.30367`
- Source abs(eta0): `1.1639`

## Setup Checks

| Check | Value |
|---|---:|
| `caseDataReadPass` | `true` |
| `operatingPressureLooksDefaultPa` | `true` |
| `rotatingFrameMotionEnabled` | `true` |
| `rotatingFrameOmegaMatchesRequest` | `true` |
| `solverVelocityFormulation` | `absolute` |
| `absEta0PhysicallyImpossible` | `true` |
| `massFlowReductionInletKgS` | `94338` |
| `massFlowReductionOutletKgS` | `-94337` |

## Boundary Surface State

| Role | Surface | Reduction area m^2 | Field-data area m^2 | X m | p_aw Pa | p05 Pa | p95 Pa | Vx_aw m/s | m_dot approx kg/s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `inlet` | `stationary_fluid-solid:1:002` | `7.2899` | `2.5349` | `-1.143` | `3501` | `2759.8` | `3746.3` | `12.961` | `-32796` |
| `outlet` | `stationary_fluid-solid:1` | `7.29` | `2.581` | `1.524` | `0` | `0` | `0` | `12.962` | `33395` |
| `farfield` | `stationary_fluid-solid:1:001` | `25.53` | `8.6252` | `0.1905` | `2376.5` | `302.18` | `3810.1` | `12.964` | `33.866` |
| `stationaryInterface` | `stationary_fluid-solid:15` | `1.0856` | `0.37599` | `-1.5836e-05` | `-32179` | `-1.8692e+05` | `25629` | `12.165` | `15.523` |
| `rotatingInterface` | `rotating_fluid-solid:1` | `1.0857` | `0.3809` | `-8.1894e-05` | `-31526` | `-1.8923e+05` | `26209` | `12.627` | `42.142` |
| `propWall` | `rotating_fluid-solid:16` | `0.15859` | `0.052902` | `-0.0034845` | `-3.941e+05` | `-9.3861e+05` | `31808` | `8.4796` | `-6.7325` |

## Interpretation

The outlet-minus-inlet area-weighted static-pressure difference is `-3501 Pa`, compared with inlet dynamic pressure `83883 Pa`.

The case/data reads cleanly and the basic setup state says the rotating zone is in MRF with the requested omega about the +X axis, absolute velocity formulation, and default operating pressure. That does not make the solution physical: `eta0 > 1` remains rejected. The audit narrows the next target to whether the inlet/outlet convention, pressure jump sign, and wall-force sign are consistent with the intended open-water propeller orientation, then to a longer monitored continuation only after that convention package is confirmed.

## Industry-Standard Sanity Check

For propeller open-water CFD, this is the right gate before DOE: CAD/mesh validity first, then boundary/frame/force convention verification, then convergence and grid sensitivity. Optimizing before this check risks ranking designs by a setup artifact.

## Next Step

Run a low-cost convention control from the same case/mesh: swap axial inlet/outlet direction or omega sign in a short monitored branch, but do not accept any coefficient until load monitors flatten. If the pressure jump reverses or collapses, the issue is convention/setup. If it persists, continue the accepted direction to convergence and then address mesh density/y+.
