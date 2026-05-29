# CAESES 15x23p DOE Micro-Chord Gate - 2026-05-27

## Purpose

Test small one-factor chord-at-hub reductions around the accepted CAESES 15x23p BL2/0.15 baseline before spending time on reduced DOE or RSO.

Baseline:

- `CAMBER_VALUE=0.030`
- `CHORD_AT_HUB=0.320`
- `PITCH_DELTA=0.225918`
- `SKEW_TIP=0.200`
- locked target anchors: `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.3`

The screening recipe matches the accepted BL2/0.15 baseline: CAESES STEP export, FreeCAD open-water two-fluid domain, Fluent Meshing BL2/0.15, SST/PRESTO/second-order MRF, relative-zero prop wall mode, fast-screening reports, and 6 Fluent cores.

## Result

Both lower-chord micro gates are rejected.

| Candidate | Chord at hub | Geometry/domain | Mesh | MRF | Decision |
|---|---:|---|---|---|---|
| `MICRO_CHORD_HUB_LOW_010` | `0.310` | PASS | PASS, marginal | FAIL at 25 iters | Reject: marginal mesh plus gross startup response |
| `MICRO_CHORD_HUB_LOW_005` | `0.315` | PASS | PASS | FAIL at 25 iters | Reject: nonphysical local response |

## `MICRO_CHORD_HUB_LOW_010`

This is a `-0.010` chord-at-hub-only move from baseline.

Geometry and mesh:

- STEP export: `caeses_runs\caeses44_15x23p_micro_chord_hub_low010_step_20260527_1112`, `4010844` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_micro_chord_hub_low010_openwater_20260527_1113`, `3768447` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_micro_chord_hub_low010_bl2fh015_mesh_gate_20260527_1114`
- Cells: `813402`
- Minimum orthogonal quality: `0.08`
- Invalid-dihedral faces: `38`
- Boundary-layer stair-step locations: `21`
- Volume mesh: `108789113` bytes

MRF:

- 25-iteration run: `pyfluent_mrf_runs\caeses44_15x23p_micro_chord_hub_low010_bl2fh015_mrf_it25_fastscreen_20260527_1447`
- Runtime: `2460 s`
- `Fx=-1438.449428 N`
- `Mx=-3.614073 N m`
- `KT=-15.511261`
- `KQ=-0.102288`
- `eta0=30.168436`
- mass imbalance `0.003051%`
- final residual row: continuity `9.7116e-01`, x/y/z velocity about `9.7013e-04/1.0218e-03/1.0995e-03`, k `2.4017e-01`, omega `1.0021e-01`

Decision: reject without 300-iteration continuation. The mesh is too marginal for reliable DOE screening and the short-run loading response is not a plausible local perturbation of the baseline.

## `MICRO_CHORD_HUB_LOW_005`

This is a `-0.005` chord-at-hub-only move from baseline.

Geometry and mesh:

- STEP export: `caeses_runs\caeses44_15x23p_micro_chord_hub_low005_step_20260527_1530`, `3883514` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_micro_chord_hub_low005_openwater_20260527_1531`, `3648405` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_micro_chord_hub_low005_bl2fh015_mesh_gate_20260527_1531`
- Cells: `634779`
- Minimum orthogonal quality: `0.12`
- Invalid-dihedral faces: `36`
- Boundary-layer stair-step locations: `4`
- Volume mesh: `88728708` bytes

MRF:

- 25-iteration run: `pyfluent_mrf_runs\caeses44_15x23p_micro_chord_hub_low005_bl2fh015_mrf_it25_fastscreen_20260527_1534`
- Runtime: `675.85 s`
- `Fx=246.435535 N`
- `Mx=-0.738137 N m`
- `KT=2.657393`
- `KQ=-0.020891`
- `eta0=-25.305891`
- mass imbalance `0.000326%`
- final residual row: continuity `1.1133e-01`, x/y/z velocity about `8.5181e-04/1.1293e-03/1.1304e-03`, k `5.5054e-02`, omega `1.2364e-02`
- pressure outlet reverse flow climbed to about `59.8%` of outlet area by iteration 25

Decision: reject without 300-iteration continuation. The mesh is usable for a screening smoke, but the force sign/magnitude and torque coefficient are not a plausible nearby response to the accepted baseline.

## Industry-Standard Decision

Do not open chord-at-hub lower bounds for DOE/RSO yet.

Baseline at 300 iterations:

- `KT=0.182015`
- `KQ=0.205983`
- `Fx=-16.879 N`
- `Mx=-7.27785 N m`

The smaller chord move, `MICRO_CHORD_HUB_LOW_005`, already produces `KT=2.657393` and `KQ=-0.020891` at 25 iterations, with outlet reversed flow near `60%`. The larger chord move has poorer mesh quality and a still more severe startup response. The industry-standard CFD optimization gate is therefore to reject these chord reductions before response-surface construction, because a DOE should not be fit to rows that fail mesh robustness or local-response sanity.

The next executable gate should either test a very small chord increase, test skew as a one-factor move, or repair the CAESES geometry/domain generation so small geometry edits do not trigger large topology and outlet-flow changes.
