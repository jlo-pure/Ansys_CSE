# CAESES 15x23p DOE Micro-Skew Gate - 2026-05-27

## Purpose

Test small one-factor skew-tip moves around the accepted CAESES 15x23p BL2/0.15 baseline before building any reduced DOE or RSO surface.

Baseline:

- `CAMBER_VALUE=0.030`
- `CHORD_AT_HUB=0.320`
- `PITCH_DELTA=0.225918`
- `SKEW_TIP=0.200`
- locked target anchors: `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.3`

The screening recipe matches the accepted BL2/0.15 baseline: CAESES STEP export, FreeCAD open-water two-fluid domain, Fluent Meshing BL2/0.15, SST/PRESTO/second-order MRF, relative-zero prop wall mode, fast-screening reports, and the shared-host Fluent core rule `floor(cells / 60000)`, capped at `12`.

## Result

Both tiny skew directions are rejected.

| Candidate | Skew tip | Geometry/domain | Mesh | MRF | Decision |
|---|---:|---|---|---|---|
| `MICRO_SKEW_LOW_005` | `0.195` | PASS | FAIL | not run | Reject: tip topology overlap/front-closure failure |
| `MICRO_SKEW_HIGH_005` | `0.205` | PASS | PASS | FAIL at 25 iters | Reject: nonphysical startup response |

## `MICRO_SKEW_LOW_005`

This is a `-0.005` skew-tip-only move from baseline.

- STEP export: `caeses_runs\caeses44_15x23p_micro_skew_low005_step_20260527_1559`, `3996435` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_micro_skew_low005_openwater_20260527_1559`, `3755657` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_micro_skew_low005_bl2fh015_mesh_gate_20260527_1600`
- Fluent core count: `10`, from the nearest prior `633923` cell estimate

Fluent imported and surface meshed the STEP, but failed during `Update Boundaries` before volume meshing. Transcript signature:

- front closure failed near `(188.260215, 20.996324, 25.829349)` and `(187.653082, 25.480248, 27.463777)`
- surface meshing completed but detected two objects/parts requiring share topology/nonconformal handling
- overlap found along a shared edge near `(188.525513, 26.455306, 28.158678)`
- final fatal message: fix overlaps along multi-connections and try again

Decision: reject lower skew as not mesh-robust under the fixed screening recipe.

## `MICRO_SKEW_HIGH_005`

This is a `+0.005` skew-tip-only move from baseline.

Geometry and mesh:

- STEP export: `caeses_runs\caeses44_15x23p_micro_skew_high005_step_20260527_1603`, `3996705` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_micro_skew_high005_openwater_20260527_1603`, `3755626` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_micro_skew_high005_bl2fh015_mesh_gate_20260527_1603`
- Fluent core count: `10`, from `floor(633923 / 60000)`
- Cells: `634178`
- Minimum orthogonal quality: `0.11`
- Invalid-dihedral faces: `35`
- Boundary-layer stair-step locations: `4`
- Volume mesh: `88464752` bytes

MRF:

- 25-iteration run: `pyfluent_mrf_runs\caeses44_15x23p_micro_skew_high005_bl2fh015_mrf_it25_fastscreen_20260527_1605`
- Fluent core count: `10`, from `floor(634178 / 60000)`
- Runtime: `710.68 s`
- `Fx=473.161630 N`
- `Mx=1.085241 N m`
- `KT=5.102253`
- `KQ=0.030715`
- `eta0=33.047477`
- mass imbalance `0.019032%`
- final residual row: continuity `1.4827e-01`, x/y/z velocity about `4.3130e-05/4.2146e-05/4.2279e-05`, k `4.5786e-02`, omega `3.5367e-02`

Decision: reject without 300-iteration continuation. The mesh is screening-grade, but the 25-iteration response is not a plausible local perturbation of the accepted baseline.

## Industry-Standard Decision

Do not open skew-tip bounds for DOE/RSO yet.

Baseline at 300 iterations:

- `KT=0.182015`
- `KQ=0.205983`
- `Fx=-16.879 N`
- `Mx=-7.27785 N m`

The low-skew side fails mesh topology at the blade tip. The high-skew side meshes, but by iteration 25 already produces `KT=5.102253`, about `28x` the baseline, while `KQ=0.030715` is not consistent with the baseline torque scale. A response surface should not include rows that fail mesh robustness or local-response sanity.

The remaining safe path is not to keep shrinking one-factor bounds blindly. The next useful gate is geometry/domain repair around the CAESES tip/root topology, or a very small positive chord diagnostic only if a quick setup sanity check is needed.
