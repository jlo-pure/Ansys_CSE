# CAESES 15x23p DOE Micro-Pitch Gate - 2026-05-27

## Purpose

Test smaller one-factor lower-pitch bounds around the accepted CAESES 15x23p BL2/0.15 baseline before spending more time on a full DOE.

Baseline:

- `CAMBER_VALUE=0.030`
- `CHORD_AT_HUB=0.320`
- `PITCH_DELTA=0.225918`
- `SKEW_TIP=0.200`
- locked target anchors: `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.3`

The screening recipe matches the accepted BL2/0.15 baseline: CAESES STEP export, FreeCAD open-water two-fluid domain, Fluent Meshing BL2/0.15, SST/PRESTO/second-order MRF, relative-zero prop wall mode, and 6 Fluent cores.

## Result

Both lower-pitch micro gates are rejected.

| Candidate | Pitch delta | Geometry/domain | Mesh | MRF | Decision |
|---|---:|---|---|---|---|
| `MICRO_PITCH_LOW_005` | `0.220918` | PASS | FAIL | not run | Reject: not mesh-robust |
| `MICRO_PITCH_LOW_0025` | `0.223418` | PASS | PASS | FAIL | Reject: nonphysical MRF response |

## `MICRO_PITCH_LOW_005`

This is a `-0.005` pitch-only move from baseline.

- STEP export: `caeses_runs\caeses44_15x23p_micro_pitch_low005_step_20260527_1637`, `4000226` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_micro_pitch_low005_openwater_20260527_1638`, `3759136` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_micro_pitch_low005_bl2fh015_mesh_gate_20260527_1639`
- Fluent imported the STEP but failed surface meshing before boundary-layer or volume mesh generation.
- Transcript signature: free faces remained on `rotating_fluid-solid`; Fluent recommended CAD diagnostics for problematic faces.

Decision: reject as not mesh-robust under the fixed DOE screening mesh recipe.

## `MICRO_PITCH_LOW_0025`

This is a `-0.0025` pitch-only move from baseline.

Geometry and mesh:

- STEP export: `caeses_runs\caeses44_15x23p_micro_pitch_low0025_step_20260527_1640`, `3996882` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_micro_pitch_low0025_openwater_20260527_1640`, `3756020` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_micro_pitch_low0025_bl2fh015_mesh_gate_20260527_1641`
- Cells: `633923`
- Minimum orthogonal quality: `0.14`
- Invalid-dihedral faces: `32`
- Boundary-layer stair-step locations: `4`

MRF:

- Initial 25-iteration run: `pyfluent_mrf_runs\caeses44_15x23p_micro_pitch_low0025_bl2fh015_mrf_it25_fastscreen_20260527_1643`
- Continuation to cumulative 300 iterations: `pyfluent_mrf_runs\caeses44_15x23p_micro_pitch_low0025_bl2fh015_mrf_it300_fastscreen_20260527_1655`

Final cumulative 300-iteration metrics:

- `Fx=96.922816 N`
- `Mx=-10.339029 N m`
- `KT=1.045150`
- `KQ=-0.292622`
- `eta0=-0.710561`
- mass imbalance `0.000327%`
- final residual row: continuity `5.0022e-02`, x/y/z velocity about `3.8999e-05/3.5273e-05/3.6877e-05`, k `6.5031e-03`, omega `6.0174e-04`

Monitor samples:

| Cumulative iteration | Fx N | Mx N m | KT | KQ | Mass imbalance % |
|---:|---:|---:|---:|---:|---:|
| 25 | 472.877 | 1.08765 | 5.09919 | 0.030783 | 0.017706 |
| 50 | 357.944 | -0.777734 | 3.85983 | -0.022012 | 0.010009 |
| 75 | 413.065 | -3.17369 | 4.45421 | -0.089824 | 0.007285 |
| 100 | 426.827 | -6.03841 | 4.60261 | -0.170903 | 0.000778 |
| 125 | 363.607 | -7.91774 | 3.92089 | -0.224093 | 0.000445 |
| 150 | 286.410 | -8.66513 | 3.08845 | -0.245247 | 0.000814 |
| 175 | 231.635 | -10.07475 | 2.49779 | -0.285142 | 0.001016 |
| 200 | 195.500 | -11.00118 | 2.10814 | -0.311363 | 0.000750 |
| 225 | 155.924 | -11.43397 | 1.68138 | -0.323612 | 0.000753 |
| 250 | 124.117 | -11.52957 | 1.33839 | -0.326318 | 0.000041 |
| 275 | 111.086 | -10.66829 | 1.19788 | -0.301941 | 0.000096 |
| 300 | 96.923 | -10.33903 | 1.04515 | -0.292622 | 0.000327 |

## Industry-Standard Decision

Reject the lower-pitch micro bounds for DOE/RSO. The `-0.005` move is not mesh-robust, and the `-0.0025` move is not a plausible local CFD response:

- Baseline at 300 iterations: `KT=0.182015`, `KQ=0.205983`
- `MICRO_PITCH_LOW_0025` at 300 iterations: `KT=1.045150`, `KQ=-0.292622`
- `KT` is about `5.7x` baseline and torque sign reverses.

Mass conservation is excellent, so this is not a simple continuity failure. The safer next executable step is to test a different single-factor parameter, or an even smaller pitch move, before building any reduced DOE or RSO surface.
