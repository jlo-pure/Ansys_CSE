# CAESES 15x23p Native Parameter CFD Gate - 2026-05-29

## Decision

Use the saved CAESES project as the geometry master, but do not start DOE/RSO from it yet.

The native CAESES source parameters now define the intended 15x23P swept/raked outboard propeller at the source-curve level. The remaining geometry blocker is the CAESES 4.4 `propellertip` closure, which still exports one collapsed tip edge per blade.

## Active CAESES Project

`C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`

Fresh headless readback from a copied project:

| Parameter | Value |
|---|---:|
| `RADIUS` | `190.5 mm` |
| `NOB` | `3` |
| `RADIUS_HUB_NORMALIZED` | `0.30` |
| `PITCH_DELTA` | `0.47855286751601` |
| `SKEW_TIP` | `0.30` |
| `RAKE_TIP` | `0.15` |
| `TIP_SMOOTHING` | `0.15` |

## Source-Curve Gate

Evidence:

- `plans\CAESES44_15X23P_NATIVE_PARAMETER_SOURCE_GATE_20260529.md`
- `caeses_runs\caeses44_native_current_param_readback_20260529_001\source_curve_parameters.csv`
- `caeses_runs\caeses44_native_current_param_readback_20260529_001\source_curve_samples.csv`

Key stations:

| r/R | Pitch in | Pitch-advance deg | Chord mm | Rake mm | Skew |
|---:|---:|---:|---:|---:|---:|
| `0.60` | `22.598` | `+3.161` | `122.68` | `12.25` | `-0.2599` |
| `0.70` | `22.998` | `+3.469` | `130.80` | `16.33` | `-0.2225` |
| `0.80` | `22.763` | `+3.002` | `131.65` | `20.41` | `-0.1374` |
| `0.95` | `21.009` | `+0.911` | `97.68` | `26.53` | `0.1322` |

Source decision: accepted as the native CAESES geometry target. The direct 0.70R source curve is within `0.002 in` of 23P.

## STEP / Topology Gate

Fresh native-parameter STEP export:

`C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_native_parameter_baseline_step_20260529_001\caeses44_15x23p_native_parameter_baseline.step`

Export command:

`caeses_runs\caeses44_native_parameter_baseline_step_20260529_001\export_propeller_step.fsc`

Topology audit:

- `plans\CAESES44_15X23P_NATIVE_PARAMETER_TOPOLOGY_GATE_20260529.csv`
- `plans\CAESES44_15X23P_NATIVE_PARAMETER_TOPOLOGY_GATE_20260529.json`

| Metric | Value |
|---|---:|
| Solids | `1` |
| Faces | `27` |
| Edges | `61` |
| Shape check | `pass` |
| Min edge length | `0.0 mm` |
| Edges < 0.1 mm | `3` |
| Min face area | `66.98 mm^2` |

## Native Max-Radius Probe

Because the CAESES `propellertip` documentation says the input blade should use a decreased maximum radius, I re-tested the scriptable Generic Blade radius command on the current pitch-corrected native project.

Evidence:

- `plans\CAESES44_15X23P_NATIVE_MAX_RADIUS_TOPOLOGY_PROBE_20260529.csv`
- `plans\CAESES44_15X23P_NATIVE_MAX_RADIUS_TOPOLOGY_PROBE_20260529.json`

| Case | Faces | Edges | xMax mm | Edges < 0.1 mm | Min face area mm^2 | Decision |
|---|---:|---:|---:|---:|---:|---|
| Current native baseline | `27` | `61` | `189.024` | `3` | `66.98` | Best current source export |
| `blade.setradius(0.98)` | `27` | `61` | `192.099` | `3` | `75.14` | Does not remove singular edges; moves envelope outward |
| `blade.setradius(0.95)`, `TIP_PARAMETER=0.05` | `30` | `67` | `193.429` | `6` | `5.10` | Reject; worsens short edges and small faces |
| `blade.setradius(0.95)`, `TIP_PARAMETER=0.00` | `30` | `67` | `192.831` | `6` | `3.76` | Reject; worsens short edges and small faces |

Decision: the visible/documented max-radius-style control does not fix this CAESES 4.4 sample's exported tip topology. It is not the clean native parameter for CFD readiness.

## Industry-Standard Gate

CAESES should remain the source of truth for propeller geometry because the documented CAESES propeller workflow is built around Generic Blade radial distributions for pitch, rake, skew, chord, thickness, and camber, then a propeller-tip feature for closure. Ansys should consume the exported watertight geometry and run topology, mesh, wall-treatment, and short MRF gates before optimization.

Current status:

- Native source parameters are accepted.
- Native STEP export is valid as a single CAD body.
- The tip topology is not CFD-baseline clean yet because the stock CAESES 4.4 `propellertip` feature still collapses each blade tip to a singular edge.

## Next Native CAESES Step

Keep the repair inside CAESES first:

1. Open the active `.fdb` in CAESES.
2. Inspect `Feature Definitions > propellertip` and the `|02_solid|tip|surface` object editor.
3. Find or expose the documented Generic Blade `Max. Radius Normalized` / tip-length control if CAESES can apply it without collapsing the downstream BRep.
4. If no source-preserving GUI attribute exists, modify `propellertip` in the Feature Definition Editor so it creates a finite rounded/elliptical terminal cap while preserving `TIP_PARAMETER` and `TIP_SMOOTHING`.
5. Re-export STEP and rerun topology before any Fluent mesh or MRF run.

Do not use downstream Discovery/SpaceClaim repair as the primary path unless the CAESES-native feature route fails after GUI-level inspection/debugging.
