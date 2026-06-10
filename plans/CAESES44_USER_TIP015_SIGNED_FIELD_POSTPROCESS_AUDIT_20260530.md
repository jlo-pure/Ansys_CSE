# CAESES TIP0.15 Signed Field Postprocess Audit - 2026-05-30

Status: `SIGNED_FIELD_AUDIT_AXIS_MAPPING_GATE_REQUIRED`

## Purpose

This is a no-iteration Fluent postprocess of the existing current `TIP_PARAMETER=0.15` 350-iteration case/data. It follows the geometry gates that already passed source pitch, exported-surface pitch sign, and pressure-side handedness, and checks the actual signed pressure/velocity field before spending more solver time.

## Inputs

| Item | Value |
|---|---|
| Case/data | `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from250_20260530_001\op_0057_mrf_smoke.cas.h5` |
| Source summary | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from250_20260530_001\openprop_pyfluent_mrf_summary.json` |
| Pressure-frame audit | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_signed_pressure_frame_audit_20260530_001` |
| Internal-plane probe | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_internal_planes_x5_20260530_001` |
| Axial pressure-force audit | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_axial_pressure_force_audit_20260530_001` |
| Processor count | `5`, from `floor(346328 / 60000)` |

## Signed Load And Frame Check

| Quantity | Value |
|---|---:|
| `Fx` | `+18364.45 N` |
| `Mx` | `-1498.78 N m` |
| Expected thrust direction for current `minus-x-to-plus-x` convention | `-X` |
| Thrust along expected direction | `-18364.45 N` |
| Raw `KT` | `+1.36043` |
| Expected-direction `KT` | `-1.36043` |
| Raw `eta0` | `-0.99796` |
| Absolute `eta0` | `+0.99796` |
| MRF omega readback | matches request |
| Velocity formulation | `absolute` |
| Operating pressure | `101325 Pa` |

Interpretation: the result is not a valid propulsive open-water point under the current sign convention. Absolute coefficients hide that the signed thrust/power relation is a braking/towed-rotor result.

## Boundary Pressure/Velocity

| Role | x m | area m2 | pressure Pa | axial velocity m/s | mass flow kg/s |
|---|---:|---:|---:|---:|---:|
| inlet | `-1.1430` | `7.2899` | `+2764.5` | `+12.961` | `-33093.23` |
| outlet | `+1.5240` | `7.2900` | `0.0` | `+12.964` | `+33220.77` |
| farfield | `+0.1896` | `25.5300` | `+1039.2` | `+13.029` | `+48.24` |
| stationary interface | `+0.0007` | `1.0841` | `-4716.0` | `+10.739` | `+2.72` |
| rotating interface | `-0.0007` | `1.0858` | `-4626.0` | `+9.694` | `-51.69` |
| blade wall | `-0.0010` | `0.0862` | `-99992.6` | `+2.046` | `-1.77` |
| hub/root wall | `-0.0060` | `0.0721` | `-192572.2` | `+11.695` | `-9.97` |

The farfield and inlet/outlet pressure reference look coherent for a diagnostic run. The rotor disk region is the abnormal part: the pressure field drops strongly near the propeller while the signed force remains on the drag/brake side.

## Internal Axial Plane Trend

These are rotating-domain iso-surfaces at constant `x`, summarized over the main-span `0.50R-0.90R` band.

| x m | axial V m/s | tangential V m/s | relative tangential V m/s | beta deg | positive axial area | pressure Pa | min OQ |
|---:|---:|---:|---:|---:|---:|---:|---:|
| `-0.180` | `+11.231` | `-0.045` | `-23.110` | `26.135` | `1.000` | `+24468.1` | `0.865` |
| `-0.080` | `+9.781` | `-0.041` | `-21.667` | `24.741` | `1.000` | `+39351.4` | `0.806` |
| `+0.000` | `+5.494` | `+11.678` | `-10.170` | `39.593` | `0.709` | `-42427.4` | `0.578` |
| `+0.080` | `+2.044` | `+8.756` | `-12.774` | `23.886` | `0.548` | `-118454.0` | `0.816` |
| `+0.180` | `+2.635` | `+4.898` | `-17.601` | `8.770` | `1.000` | `-44111.0` | `0.833` |

Interpretation: the incoming side of the MRF zone is clean positive axial flow. Around and just behind the prop disk, area-weighted axial velocity collapses and the positive-axial area fraction drops to about `0.55-0.71`, while static pressure becomes strongly negative. This is consistent with the current branch behaving like a loaded braking/towed rotor or wrong axial convention, not a normal propulsive actuator disk.

## Wall Axial Pressure Force Distribution

The wall pressure-force audit reproduces Fluent's native pressure force closely: manual area-scaled pressure `Fx=+18049.84 N` versus native `+18328.97 N`.

| Region | pressure Fx N | share of native pressure Fx | pressure Pa mean | y+ p95 | min OQ |
|---|---:|---:|---:|---:|---:|
| all prop walls | `+18049.84` | `98.48%` | `-142905.8` | `652.6` | `0.048` |
| `0.50R-0.80R` blade | `+7886.19` | `43.03%` | `-84063.7` | `644.8` | `0.355` |
| `0.80R-0.90R` blade | `+3010.98` | `16.43%` | `-43930.1` | `814.6` | `0.436` |
| `0.30R-0.50R` root | `+2844.09` | `15.52%` | `-208505.8` | `418.3` | `0.291` |
| hub to `0.30R` | `+2370.64` | `12.93%` | `-189872.8` | `795.1` | `0.391` |
| `0.90R-1.02R` tip | `+1937.95` | `10.57%` | `-59825.1` | `564.7` | `0.048` |

The high positive axial pressure force is blade-dominant, especially the `0.50R-0.90R` band, but hub/root and tip still matter enough to keep split reporting.

## Industry-Standard Decision

The current evidence does not support starting DOE/RSO. Geometry pitch sign is now cleared, and the pressure-frame setup is internally coherent, but the signed field still behaves like a braking rotor under the current `source +Z -> Fluent +X` axial mapping.

The next low-risk branch should test the remaining geometry/frame ambiguity directly:

1. Rebuild the same CAESES STEP with `PropAxis negativez` so source `-Z -> Fluent +X`.
2. Use the same open-water domain dimensions and mesh gates.
3. Run only a short signed MRF smoke with the same `29 mph / 1520 rpm`, `5` cores, hub/blade split, and signed coefficient reporting.
4. Accept the branch only if signed thrust crosses into the intended propulsive direction and `eta0` becomes physically plausible after convergence screening.

