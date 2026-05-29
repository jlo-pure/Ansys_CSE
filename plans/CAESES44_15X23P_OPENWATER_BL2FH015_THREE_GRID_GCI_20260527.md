# CAESES 4.4 15x23P BL2/0.15 Three-Grid Audit

- Status: **THREE_GRID_SCREENING_PASS**
- Decision: Use the BL2/0.15 baseline grid as the CAESES/Workbench DOE screening mesh, with per-design monitor gates and final fine-grid validation on any optimized candidate.
- Industry-standard check: This is a GCI-style screening audit, not a formal GCI uncertainty claim, because the unstructured meshes are not a strictly systematic refinement family and the force/KT trends are oscillatory.
- Cell-based refinement ratios: baseline/fine `1.12206`, coarse/baseline `1.131269`.
- Max coefficient spread across all three grids: `1.388%` of the baseline value.
- Max baseline-to-fine coefficient delta: `0.777%`.

## Grid Results

| Case | Cells | Min OQ | Fx N | Mx N m | KT | KQ | Mass imbalance % | y+ p95 | Continuity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| coarse_bl2fh015_g60v220 | 410318 | 0.14 | -16.7241 | -7.32231 | 0.18034 | 0.207241 | 0.000527 | 56.583 | 0.079803 |
| baseline_bl2fh015_g45v160 | 594043 | 0.13 | -16.8793 | -7.27785 | 0.18202 | 0.205983 | 0.000202 | 51.808 | 0.086072 |
| fine_bl2fh015_g35v120 | 839202 | 0.18 | -16.7514 | -7.22128 | 0.18064 | 0.204382 | 1.6e-05 | 45.739 | 0.085438 |

## Grid Sensitivity

| Metric | Coarse vs baseline % | Fine vs baseline % | Three-grid spread % | Monotonic |
|---|---:|---:|---:|---|
| forceXN | 0.919 | 0.758 | 0.919 | False |
| momentXNm | -0.611 | 0.777 | 1.388 | True |
| absKT | -0.919 | -0.758 | 0.919 | False |
| absKQ | 0.611 | -0.777 | 1.388 | True |
| massImbalancePctOfInlet | 160.891 | -92.079 | 252.97 | True |
| yPlusP95 | 9.215 | -11.715 | 20.93 | True |
| continuityResidual | -7.283 | -0.737 | 7.283 | False |

## Industry-Standard Decision

- Three grids are present, but this remains a GCI-style screen because the cell refinements are nonuniform and the force/KT trends are not strictly monotonic.
- The baseline-to-fine coefficient changes are below 1%, and the full three-grid coefficient spread is below 2%, so the BL2/0.15 baseline grid is acceptable for a DOE screening workflow.
- Final optimized candidates still need a finer-grid confirmation, and preferably a transient/sliding-mesh check if the objective depends on unsteady blade loading.
