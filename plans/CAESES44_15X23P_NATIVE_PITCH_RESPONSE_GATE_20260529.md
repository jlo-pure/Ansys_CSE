# CAESES 15x23P Native Pitch-Response Gate - 2026-05-29

## Status

`PITCH_MINUS5_RESPONSE_REJECTS_SIMPLE_HIGH_PITCH_CAUSE`

This gate tested one native CAESES incidence control before any DOE/RSO work. The
question was whether the excessive full-speed pressure load was mainly caused by
too much geometric pitch. A reduced `PITCH_DELTA` copy was exported, meshed, run
through the same wall-function MRF setup, and audited with the face-normal axial
pressure-force tool.

Industry-standard decision: this is a single-factor sanity gate only. It does
not validate the baseline, and it does not unblock DOE/RSO.

## Source Geometry

Accepted native source:

`C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`

Reduced-pitch copy/export:

`caeses_runs\caeses44_pitch23_pitchminus5_step_20260529_001\propeller_15x23p_pitchminus5.step`

Native parameters used:

| Parameter | Baseline | Reduced-pitch copy |
|---|---:|---:|
| `RADIUS` | `190.5` | `190.5` |
| `NOB` | `3` | `3` |
| `RADIUS_HUB_NORMALIZED` | `0.30` | `0.30` |
| `CAMBER_VALUE` | `0.03` | `0.03` |
| `CHORD_AT_HUB` | `0.32` | `0.32` |
| `PITCH_DELTA` | `0.47855286751601` | `0.4546252241402095` |
| `SKEW_TIP` | `0.30` | `0.30` |
| `RAKE_TIP` | `0.15` | `0.15` |
| `TIP_PARAMETER` | `0.05` | `0.05` |
| `TIP_SMOOTHING` | `0.15` | `0.15` |

Direct CAESES source-curve readback:

| Station | Baseline pitch | Reduced pitch |
|---:|---:|---:|
| `0.30R` | `18.262 in` | `17.903 in` |
| `0.50R` | `21.638 in` | `21.279 in` |
| `0.70R` | `23.000 in` | `22.641 in` |
| `0.80R` | `22.765 in` | `22.406 in` |
| `0.90R` | `21.801 in` | `21.442 in` |
| `1.00R` | `19.994 in` | `19.635 in` |

The `PITCH_DELTA` parameter was reduced by 5%, but the direct pitch curve moved
by about `0.359 in` at each sampled station. At `0.70R`, that is only a
`1.56%` actual pitch reduction from the 23 inch anchor.

## CFD Artifacts

| Stage | Artifact |
|---|---|
| CAESES export | `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_pitch23_pitchminus5_step_20260529_001` |
| Open-water domain | `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_pitchminus5_openwater_ztox_20260529_001` |
| Fluent mesh | `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_pitchminus5_ztox_fixfh_improve_mesh_20260529_001` |
| MRF solve | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_pitchminus5_native_wallfn_fullomega_fo_it50_20260529_001` |
| Axial pressure audit | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_pitchminus5_native_wallfn_fullomega_fo_it50_axial_pressure_force_20260529_001` |
| Source curve probe | `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_source_curve_probe_pitchminus5_20260529_001` |

Mesh/setup notes:

- Mesh cell count read by Fluent: `358494`.
- Core rule: `floor(358494 / 60000) = 5`, capped below the shared-host max of `12`.
- Domain topology: full 360 degree, not sector periodic.
- Axial flow direction: `minus-x-to-plus-x`.
- MRF omega: `159.174027781883 rad/s` (`1520 rpm`).
- Inlet speed: `12.96416 m/s` (`29 mph`).
- Prop wall: `rotating_fluid-solid:16`.
- Prop wall area: `0.1585664462080651 m2`.
- Solver setup: realizable k-epsilon, first-order momentum, second-order pressure,
  implicit body force enabled, relative-zero prop wall.

## MRF Monitor Results

Reduced-pitch full-speed MRF response:

| Iteration | Fx N | Pressure Fx N | Mx N m | absKT | absKQ | absEta0 | Mass imbalance pct |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | `13220.466` | `13195.734` | `-925.079` | `0.979365` | `0.179867` | `1.163965` | `0.005818` |
| 20 | `19315.126` | `19284.704` | `-1308.985` | `1.430854` | `0.254512` | `1.201808` | `0.005860` |
| 30 | `25190.353` | `25149.309` | `-1774.508` | `1.866088` | `0.345025` | `1.156188` | `0.000162` |
| 40 | `29108.782` | `29060.106` | `-2132.194` | `2.156363` | `0.414572` | `1.111910` | `0.000874` |
| 50 | `30680.018` | `30629.082` | `-2309.795` | `2.272759` | `0.449103` | `1.081818` | `0.001912` |

Comparison at the same 50-iteration wall-function/full-speed checkpoint:

| Case | Pressure Fx N | absKT | absKQ | absEta0 |
|---|---:|---:|---:|---:|
| Baseline pitch23 | `18512.854` | `1.374042` | `0.294418` | `0.997660` |
| `PITCH_DELTA * 0.95` | `30629.082` | `2.272759` | `0.449103` | `1.081818` |
| Change | `+65.45%` | `+65.41%` | `+52.54%` | worse |

The reduced-pitch run is still not physically valid. The load is also still
moving upward through 50 iterations, so this is not an accepted converged
solution. However, for a low-cost single-factor screen it is enough to reject
the simple idea that a modest native pitch reduction immediately moves the case
toward the target open-water band.

## Axial Pressure-Force Audit

Native Fluent reductions from the saved case/data:

| Quantity | Value |
|---|---:|
| Native pressure force X | `30629.0817 N` |
| Native viscous force X | `50.9365 N` |
| Native total force X | `30680.0182 N` |
| Native pressure moment X | approximately `-2309.59 N m` |
| Field face count | `26965` |
| Area scale | `3.002059966` |
| Manual area-scaled pressure force X | `30158.7985 N` |
| Manual/native pressure force X | `98.4646%` |
| Manual area-scaled pressure moment X | `-2229.4720 N m` |

Radial pressure-force distribution:

| Band | Pressure Fx N | Share of native | Pressure Mx N m | y+ p95 | p area-weighted Pa |
|---|---:|---:|---:|---:|---:|
| all wall | `30158.80` | `98.46%` | `-2229.47` | `592.1` | `-308649` |
| hub `0-0.30R` | `4938.78` | `16.12%` | `-0.22` | `1052.0` | `-408063` |
| root `0.30-0.50R` | `5190.52` | `16.95%` | `-412.41` | `490.6` | `-373020` |
| blade `0.50-0.80R` | `13429.19` | `43.84%` | `-1227.85` | `475.1` | `-212208` |
| blade `0.80-0.90R` | `4093.08` | `13.36%` | `-375.37` | `549.3` | `-121099` |
| tip `0.90-1.02R` | `2507.23` | `8.19%` | `-213.63` | `411.3` | `-147988` |

The manual face-normal integration again reproduces Fluent's native
pressure-force path, so the high load is a real pressure field in this setup,
not a broken Fluent force-report surface.

## Decision

Do not promote `PITCH_DELTA * 0.95` as a CFD candidate. Do not start DOE/RSO.

This gate rejects the simple high-pitch explanation as the next broad direction:
the native pitch curve did move downward, but the full-speed pressure load got
substantially worse. Because the actual pitch reduction was small and the run is
still a short screen, the clean next single-factor check is a symmetric
`PITCH_DELTA * 1.05` copy with direct source-curve readback, the same open-water
domain/mesh/MRF settings, and the same pressure-force audit.

If the plus-pitch check is also non-monotonic or physically impossible, stop
geometry knob tests and return to MRF/setup diagnostics before any optimization.
