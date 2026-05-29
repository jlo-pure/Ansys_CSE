# CAESES 15x23p Tip Parameter Probe - 2026-05-27

## Purpose

Find and test the blade-tip adjustment suspected in the CAESES 4.4 sample propeller before spending more CFD time on skew DOE rows.

## Hidden CAESES Control Found

Headless CAESES dependency probes found a hidden direct tip feature parameter:

- Parameter: `|02_solid|tip|TIP_PARAMETER`
- Type: `FParameter`
- Current value in `C:\caeses\propeller.fdb`: `0.05`
- Owning feature: `|02_solid|tip|surface`
- Feature type: `FFeature::propellertip`
- Main exposed Workbench tip parameter remains `|00_parameters|SKEW_TIP`

`TIP_PARAMETER` is not one of the seven Workbench-exposed CAESES parameters, but it is a real source-side blade-tip geometry control. It is used by `|02_solid|tip|surface`, `|02_solid|tip|blade_with_TE`, `|02_solid|blade_all`, and `|02_solid|final`.

## Exporter Update

`tools\invoke-caeses44-propeller-batch-export.ps1` now accepts optional `-TipParameter`. Existing calls are unchanged unless the switch is supplied. When supplied, the generated FSC includes:

```text
|02_solid|tip|TIP_PARAMETER.setValue(<value>)
```

## Tip-Parameter Sweep

The hidden parameter exports valid STEP geometry across `0.025`, `0.05`, `0.075`, `0.10`, and `0.15`. FreeCAD/OCCT still sees zero or near-zero tip edges in every case, so this is not a complete topology repair. The useful result is that `0.075` changes the tip enough to test the failed low-skew mesh while keeping the geometry delta small.

| `TIP_PARAMETER` | STEP valid | Edges < 0.1 mm | Volume delta vs 0.05 | Area delta vs 0.05 | xMax delta vs 0.05 |
|---:|---|---:|---:|---:|---:|
| `0.025` | yes | 6 | `+0.0141%` | `+0.0014%` | `-0.3477 mm` |
| `0.050` | yes | 3 | baseline | baseline | baseline |
| `0.075` | yes | 3 | `-0.0275%` | `-0.0041%` | `+0.6228 mm` |
| `0.100` | yes | 3 | `-0.0576%` | `-0.0123%` | `+1.1822 mm` |
| `0.150` | yes | 3 | `-0.1529%` | `-0.0432%` | `+2.0285 mm` |

`0.025` worsens the short-edge count and is rejected as a repair direction.

## Low-Skew Mesh-Robustness Test

Candidate:

- `SKEW_TIP=0.195`
- `TIP_PARAMETER=0.075`
- Locked anchors: `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.3`, `PITCH_DELTA=0.225918`
- Mesh recipe: BL2/0.15, `SurfaceMaxSize=45`, `SurfaceMinSize=0.8`, `VolumeMaxCellLength=160`
- Core rule: `floor(633923 / 60000) = 10`, capped below `12`

Result:

| Gate | Result |
|---|---|
| CAESES STEP export | pass, `3996425` bytes |
| FreeCAD open-water domain | pass, `3755646` bytes |
| Fluent import/surface mesh/update boundaries/update regions | pass |
| Fluent volume mesh | pass, `634329` cells |
| Minimum orthogonal quality | `0.18` |
| Cells below OQ `0.05` | `0` |
| Invalid dihedral faces | `64` |
| BL stair-step locations | `3` |

The original `MICRO_SKEW_LOW_005` failed during Fluent `Update Boundaries`. Adding `TIP_PARAMETER=0.075` clears that specific blocker.

## 25-Iteration MRF Sanity Smoke

The same mesh completed a 25-iteration SST/PRESTO/second-order MRF smoke on `10` cores with relative-zero prop-wall mode, but the result fails response sanity:

| Metric | Tip-adjusted low-skew smoke | Accepted BL2/0.15 baseline |
|---|---:|---:|
| `Fx` | `250.008 N` | `-16.879 N` |
| `Mx` | `-0.74325 N m` | `-7.27785 N m` |
| `KT` | `2.69592` | `0.182015` |
| `KQ` | `0.021036` | `0.205983` |
| `eta0` | `25.496` | not used for acceptance |
| Mass imbalance | `0.01487%` | `0.000202%` |

This is not a plausible local perturbation of the accepted baseline.

## Industry-Standard Decision

`TIP_PARAMETER` is confirmed as the hidden CAESES blade-tip adjustment, and `0.075` is mesh-useful because it converts the failed low-skew `Update Boundaries` case into a complete volume mesh.

Do not promote `TIP_PARAMETER` or `SKEW_TIP` into DOE/RSO yet. Industry-standard propeller CFD screening should not fit a response surface from a geometry family that clears meshing but produces large nonlocal coefficient jumps at startup. Treat `TIP_PARAMETER` as a source-side tip repair knob first: use it to make the blade-tip topology robust, then rerun a baseline mesh/MRF gate before any optimization rows.

Recommended next branch:

1. Keep `TIP_PARAMETER=0.075` as the first source-side tip-repair candidate.
2. Rebuild the baseline `SKEW_TIP=0.200` geometry with `TIP_PARAMETER=0.075`.
3. Rerun the tip topology audit, BL2/0.15 mesh gate, and 25-iteration MRF smoke.
4. Only if the repaired baseline response returns near the accepted BL2/0.15 baseline should we consider tiny one-factor perturbations again.

## Artifacts

- Hidden dependency probe: `caeses_runs\caeses44_tip_control_probe_20260527_164951`
- Hidden parameter probe: `caeses_runs\caeses44_tip_parameter_probe_20260527_165057`
- Tip sweep: `caeses_runs\caeses44_tip_parameter_sweep_20260527_165150`
- Sweep audit: `plans\CAESES44_15X23P_TIP_PARAMETER_SWEEP_AUDIT_20260527.json/.csv`
- Tip-adjusted STEP: `caeses_runs\caeses44_15x23p_micro_skew_low005_tip075_step_20260527_1707`
- Tip-adjusted domain: `openwater_domain_runs\caeses44_15x23p_micro_skew_low005_tip075_openwater_20260527_1708`
- Tip-adjusted mesh: `pyfluent_step_runs\caeses44_15x23p_micro_skew_low005_tip075_bl2fh015_mesh_gate_20260527_1709`
- Tip-adjusted MRF smoke: `pyfluent_mrf_runs\caeses44_15x23p_micro_skew_low005_tip075_bl2fh015_mrf_it25_fastscreen_20260527_1712`
