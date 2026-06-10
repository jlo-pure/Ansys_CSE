# CAESES 15x23P Native Wall-Function 400-Iteration Wall-Lobe Probe

**Date:** 2026-05-29  
**Status:** PASS as a no-iteration diagnostic; FAIL as CFD validation evidence.

## Purpose

Sample the saved 400-iteration native wall-function Fluent case/data without advancing the solution. The goal is to isolate whether the remaining nonphysical baseline is still a coherent wall pressure-loading problem before spending more compute or starting DOE/RSO.

This is the industry-standard next gate after geometry, mesh, setup, and monitored convergence checks: inspect force/pressure loading on the prop wall before optimizing design variables.

## Source

- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_pitch23_native_wallfn_reke_fo_it400_monitored_20260529_001\op_0057_mrf_smoke.cas.h5`
- Probe run: `C:\Users\ohara\codex_cse_runs\openprop_wall_lobe_probe\caeses44_pitch23_native_wallfn_reke_fo_it400_wall_lobe_20260529_001`
- Local mirror: `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_wall_lobe_20260529_001`
- Wall surface: `rotating_fluid-solid:16`
- Processor count: `5`
- Iterations advanced: `0`

## Outputs

- `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_wall_lobe_20260529_001\openprop_wall_lobe_probe_summary.json`
- `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_wall_lobe_20260529_001\openprop_wall_lobe_probe_band_rows.csv`
- `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_wall_lobe_20260529_001\openprop_wall_lobe_probe_angular_rows.csv`
- `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_wall_lobe_20260529_001\openprop_wall_lobe_probe_side_pair_rows.csv`
- `pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it400_wall_lobe_20260529_001\openprop_wall_lobe_probe_surface_rows.csv`

## Probe Result

The probe completed successfully in `18.1 s`, read the case/data cleanly, and produced no probe warnings or errors.

| Metric | Value |
|---|---:|
| Field-data face count on `rotating_fluid-solid:16` | `26791` |
| Preferred band | `50-90%R` |
| Preferred-band pressure moment X | `-338.052 N m` |
| Preferred-band pressure area-weighted mean | `-69359 Pa` |
| Preferred-band y+ area-weighted mean | `611.337` |
| Preferred-band y+ p95 | `731.611` |
| Preferred-band min orthogonal quality | `0.206144` |
| Strongest pressure split bin | `50-90%R`, angular bin `10` |
| Strongest high-pressure side | `negative_nTheta` |
| Strongest high-minus-low pressure | `675542 Pa` |
| Strongest-bin pressure moment X | `-46.0817 N m` |
| Highest-moment bin | `50-90%R`, angular bin `9` |
| Highest-bin pressure moment X | `-61.4824 N m` |

## Key Band Split

For the full `50-90%R` wall sample:

| Sample group | Area m2 | Pressure moment X N m | Pressure AW Pa | y+ AW | Min OQ |
|---|---:|---:|---:|---:|---:|
| all wall | `0.0184833` | `-338.052` | `-69359.1` | `611.337` | `0.206144` |
| negative nTheta | `0.00917555` | `-127.426` | `175414` | `548.742` | `0.206144` |
| positive nTheta | `0.00922499` | `-210.693` | `-310890` | `676.215` | `0.401320` |
| neutral nTheta | `8.27642e-05` | `0.0669` | `-284521` | `319.411` | `0.490797` |

The pressure side remains on `negative_nTheta`, consistent with earlier handedness checks, but the suction-side pressure remains extremely low and dominates the pressure moment.

## Relation to 400-Iteration Coefficients

The source 400-iteration run remains nonphysical:

| Metric | Source value |
|---|---:|
| Total force vector | `[18301.66, -17.66, -52.84] N` |
| Pressure force vector | `[18266.80, -17.11, -53.86] N` |
| Viscous force vector | `[34.86, -0.55, 1.02] N` |
| Shaft moment X | `-1497.80 N m` |
| `absKT` | `1.355777` |
| `absKQ` | `0.291225` |
| `absEta0` | `0.995193` |
| Mass imbalance | `0.000009%` |

The torque coefficient is in a plausible order of magnitude, but thrust remains far too high. The wall-lobe probe confirms the remaining blocker is pressure loading on the blade wall, not gross lateral force, mass conservation, or a missing wall surface.

## Process Hygiene

After the probe, `tools\get-cfd-ansys-process-report.ps1 -NoWrite -PassThru` reported:

- active solver processes: `0`
- Codex-owned ANSYS processes: `0`
- visible Workbench/licensing state: user/baseline GUI processes only

No Codex-opened Fluent process was left running.

## Decision

Keep DOE/RSO blocked.

Do not spend the next run on another geometry mini-sweep or a blind continuation. The next useful diagnostic is an axial pressure-force distribution audit on the same saved case/data:

1. Use the same wall surface `rotating_fluid-solid:16`.
2. Compute pressure force using face normals, not scalar pressure times area.
3. Bin by radius and theta.
4. Compare field-data pressure-force sums against Fluent report-definition pressure force.
5. Identify whether the excessive `Fx` is concentrated at root, mid-span, tip, hub/fillet, or a few angular lobes.

That directly targets the current anomaly: torque is near a plausible scale, but pressure thrust is still about an order of magnitude high.
