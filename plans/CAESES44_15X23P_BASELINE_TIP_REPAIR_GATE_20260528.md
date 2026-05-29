# CAESES 15x23p Baseline Tip-Repair Gate

Date: 2026-05-28

## Status

- Status: **TIP_REPAIR_GATE_REJECTED**
- Operating point for solver sanity: `outboard_15x23_29mph_1520rpm`
- Baseline geometry: `SKEW_TIP=0.200`, 15 in diameter, 23 in pitch, 3 blades, 4.5 in hub class
- Solver point: `VA=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`

## Purpose

The previous micro-skew work showed the CAESES sample blade tip topology is the active DOE blocker. This gate tested whether the hidden CAESES source parameter `|02_solid|tip|TIP_PARAMETER` can repair the baseline tip enough to support later DOE/RSO work.

## Results

| Case | Source change | STEP/domain | Mesh gate | MRF sanity | Decision |
|---|---:|---|---|---|---|
| `baseline_tip075` | `TIP_PARAMETER=0.075` | Pass | Fail at Fluent `Describe Geometry` | Not run | Rejected |
| `baseline_tip100` | `TIP_PARAMETER=0.100` | Pass | Pass | Fail response sanity | Rejected |

## `TIP_PARAMETER=0.075`

- STEP export: `caeses_runs\caeses44_15x23p_baseline_tip075_step_20260527_1928\baseline_tip075_final.step`
- Domain STEP: `openwater_domain_runs\caeses44_15x23p_baseline_tip075_openwater_20260527_1928\caeses44_15x23p_openwater_domain.step`
- Topology audit: still `3` edges below `0.1 mm`; nearest probe face is only `0.0455 mm` from the known tip-overlap probe.
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_baseline_tip075_bl2fh015_mesh_gate_20260527_1930`
- Fluent failure signature:
  - Duplicate front edge at `(-68.089585 -175.527122 28.538631)`
  - Duplicate front edge at `(-55.324567 -179.854927 33.840595)`
  - Front closure failures at `e3891` and `e3690`
  - Overlapping faces sharing edge near `(186.462782 35.502772 31.284744)`
  - Fatal instruction: fix overlaps along multi-connections and retry

Decision: `TIP_PARAMETER=0.075` is not a baseline tip repair. It remains useful only as evidence that the source tip feature controls the failing topology.

## `TIP_PARAMETER=0.100`

- STEP export: `caeses_runs\caeses44_15x23p_baseline_tip100_step_20260527_1931\baseline_tip100_final.step`
- Domain STEP: `openwater_domain_runs\caeses44_15x23p_baseline_tip100_openwater_20260527_1932\caeses44_15x23p_openwater_domain.step`
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_baseline_tip100_bl2fh015_mesh_gate_20260527_1932`
- Mesh: `594717` cells, `386172` rotating-zone cells, `208545` stationary-zone cells
- Mesh quality: min orthogonal quality `0.10834562`, zero cells below `0.05`, `33` invalid-dihedral faces, `5` boundary-layer stair-step locations, max surface skewness `0.80`
- MRF smoke: `pyfluent_mrf_runs\caeses44_15x23p_baseline_tip100_outboard29_bl2fh015_mrf_it25_fastscreen_20260527_1935`
- CPU rule: `floor(594717 / 60000) = 9`, so the MRF smoke used `9` cores
- MRF final at iteration `25`: `Fx=4959.864 N`, `Mx=-16.4569 N m`, `KT=0.367424`, `KQ=0.00319978`, `eta0=24.5468`, mass imbalance `0.005006%`, continuity `0.54401`

The mesh gate passed, but the MRF response is not a local perturbation of the accepted baseline. Relative to the validated baseline-grid freeze candidate (`KT=0.169453`, `KQ=0.207126`, `eta0=0.174889`), `TIP_PARAMETER=0.100` gives:

- `KT` ratio: `2.168x`
- `KQ` ratio: `0.0154x`
- `eta0` ratio: `140.36x`

Decision: `TIP_PARAMETER=0.100` is meshable but physically rejected. Do not continue it to 300 iterations, do not fine-grid it, and do not promote `TIP_PARAMETER` to a DOE/RSO variable.

## Industry-Standard Decision

The standard turbomachinery/open-water screening practice is to reject geometry variants that either fail robust meshing or produce nonlocal thrust/torque changes during a short monitored setup smoke. A candidate that clears volume meshing but collapses shaft torque by about `98.5%` while more than doubling thrust is not a valid optimization branch; it indicates a geometry/topology or wall-loading setup pathology.

The next useful gate is a true source-side CAESES tip/topology repair or an explicit finite-tip STEP repair that preserves the accepted baseline loading. The repair must pass the same sequence before DOE/RSO work resumes: topology audit, BL2/0.15 mesh gate, short real-op MRF sanity, monitored continuation, and fine-grid comparison.
