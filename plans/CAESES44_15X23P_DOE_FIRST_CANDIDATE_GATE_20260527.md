# CAESES 15x23p DOE First Candidate Gate - 2026-05-27

## Purpose

Gate the first CAESES/Workbench DOE design-point regenerations before launching the full 11-row screen. The accepted baseline for screening remains the BL2/0.15 CAESES STEP open-water setup: 2 smooth-transition boundary-layer layers, 0.15 mm first height, SST, PRESTO, second-order momentum, absolute velocity formulation, relative-zero prop walls, 6 Fluent cores.

## Industry-Standard Decision

Do not run a blind DOE/RSO from regenerated geometry alone. Each design point must pass:

- CAESES/Workbench parameter regeneration evidence.
- STEP/open-water-domain generation.
- Fluent Meshing volume mesh gate.
- MRF monitor gate with thrust/torque convergence trend, residual trend, mass balance, and final fine-grid validation for promoted candidates.

This is consistent with propeller open-water CFD practice: MRF is acceptable for screening, but unphysical loading drift or mesh topology failure rejects a row before optimizer ranking.

## Results

| Candidate | Geometry update | Mesh gate | MRF gate | Decision |
|---|---:|---:|---:|---|
| DP_PITCH_HIGH | PASS | FAIL | Not run | Reject before solver |
| DP_CAMBER_HIGH | PASS | PASS | FAIL | Reject for DOE ranking |

## DP_PITCH_HIGH

- Workbench update run: `workbench_runs\caeses44_15x23p_dp_pitch_high_wb_update_20260527_1301`
- Copied project: `C:\ansys_projects\caeses44_propeller_15x23p_dp_pitch_high_gate_20260527_1301\CAESES44_PROPELLER_15X23P_DP_GATE.wbpj`
- Selected retained design point: `DP_PITCH_HIGH`
- Regenerated SAT: `2775470` bytes, SHA256 `3d03416e19957880408371cecca0a5f39252f829289fae5ea335db5098f793da`
- Direct STEP export: `caeses_runs\caeses44_15x23p_dp_pitch_high_step_20260527_1302\dp_pitch_high_final.step`, `3857359` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_dp_pitch_high_openwater_20260527_1302\caeses44_15x23p_openwater_domain.step`, `3624421` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_dp_pitch_high_bl2fh015_mesh_gate_20260527_1302`
- Mesh failure: Fluent could not close the front and then reported overlapping faces sharing an edge near `(-49.393647, -173.955476, 35.363046)`.
- Nonconformal fallback run: `pyfluent_step_runs\caeses44_15x23p_dp_pitch_high_bl2fh015_nonconf_mesh_gate_20260527_1306`
- Nonconformal fallback failure: Fluent rejected the surface mesh as quality `1` and recommended CAD cleanup of sharp trailing edges or small chamfers.

Decision: reject `DP_PITCH_HIGH` before solver work. This is a geometry/mesh topology reject, not a CFD performance result.

## DP_CAMBER_HIGH

- Workbench update run: `workbench_runs\caeses44_15x23p_dp_camber_high_wb_update_20260527_1308`
- Copied project: `C:\ansys_projects\caeses44_propeller_15x23p_dp_camber_high_gate_20260527_1308\CAESES44_PROPELLER_15X23P_DP_GATE.wbpj`
- Selected retained design point: `DP_CAMBER_HIGH`
- Regenerated SAT: `2882364` bytes, SHA256 `0e7bc4aeefae64427b1c4abdddd3f9772c8fd21b95a96e0bd54e541b619a4380`
- Direct STEP export: `caeses_runs\caeses44_15x23p_dp_camber_high_step_20260527_1309\dp_camber_high_final.step`, `3998433` bytes
- Open-water domain: `openwater_domain_runs\caeses44_15x23p_dp_camber_high_openwater_20260527_1309\caeses44_15x23p_openwater_domain.step`, `3756355` bytes
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_dp_camber_high_bl2fh015_mesh_gate_20260527_1309`
- Mesh result: PASS, `633427` cells, min orthogonal quality `0.11`, `28` invalid-dihedral faces, `3` boundary-layer stair-step locations, volume mesh `87636189` bytes.

MRF runs:

- Initial fast-screen setup: `pyfluent_mrf_runs\caeses44_15x23p_dp_camber_high_bl2fh015_mrf_it25_fastscreen_20260527_1424`
- Continuation to cumulative 300 iterations: `pyfluent_mrf_runs\caeses44_15x23p_dp_camber_high_bl2fh015_mrf_it300_fastscreen_20260527_1436`

Final cumulative 300-iteration metrics:

- `Fx=0.573390 N`
- `Mx=0.0188957 N m`
- `KT=0.006183`
- `KQ=0.0005348`
- `eta0=2.30007`
- mass imbalance `0.037584%`
- final residual row: continuity `4.8315e-03`, x/y/z velocity about `1.5450e-04/2.0665e-04/2.0705e-04`, k `1.8619e-03`, omega `1.8895e-02`

The mass balance and residual trend are acceptable for a screening continuation, but the load trend is not credible. The monitor samples moved from very large startup loading to near-zero and then sign-changing thrust/torque:

| Cumulative iteration | Fx N | Mx N m | KT | KQ | Mass imbalance % |
|---:|---:|---:|---:|---:|---:|
| 25 | -625.626 | -0.523522 | 6.7463 | 0.014817 | 0.070261 |
| 150 | -23.014 | -0.127484 | 0.2482 | 0.003608 | 0.090481 |
| 200 | -16.518 | -0.170831 | 0.1781 | 0.004835 | 0.050498 |
| 250 | -4.761 | -0.048246 | 0.0513 | 0.001366 | 0.040397 |
| 300 | 0.573 | 0.018896 | 0.0062 | 0.000535 | 0.037584 |

Decision: reject `DP_CAMBER_HIGH` for DOE ranking. It proves the full update/mesh/solve chain can execute, but it does not produce a stable physical screening result under the current parameter range.

## Tooling Updates

- `tools\invoke-caeses44-workbench-doe-candidate-update.ps1` added a copy-first retained-design-point updater.
- `tools\invoke-caeses44-propeller-batch-export.ps1` now supports direct STEP export with `-ExportFormat step`.
- `tools\invoke-openprop-pyfluent-mrf-smoke.ps1` and `tools\run-openprop-pyfluent-mrf-smoke.py` now support `-FastScreeningReports` / `--fast-screening-reports`, which keeps total force/moment/mass/residual reporting but skips expensive per-zone and field-audit diagnostics.
- Per-zone moment fallback now runs only when the total moment report is unavailable.

## Next Step

Run a milder non-baseline row, preferably `DP_BALANCED_LIGHT` or a reduced-bound camber/chord row, through the same gate. Do not launch all 11 DOE rows until at least one nearby perturbation passes mesh and 300-iteration MRF monitor sanity.
