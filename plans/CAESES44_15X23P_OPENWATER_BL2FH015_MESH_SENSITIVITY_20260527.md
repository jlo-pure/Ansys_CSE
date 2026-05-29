# CAESES 4.4 15x23P BL2/0.15 Mesh Sensitivity Audit

- Status: **MESH_SENSITIVITY_PASS_BASELINE_CANDIDATE**
- Decision: Use the BL2/0.15 baseline as the working CAESES MRF baseline candidate; run a third grid/GCI check before DOE/RSO.
- Baseline mesh: `594043` cells, min orthogonal quality `0.13`.
- Fine mesh: `839202` cells, min orthogonal quality `0.18`.
- Cell-count delta: `41.27%`; fine grid raised min orthogonal quality by `38.462%`.

## Final 300-Iteration Comparison

| Case | Fx N | Mx N m | KT | KQ | Mass imbalance % | y+ p95 | Continuity |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline_bl2fh015_g45v160 | -16.8793 | -7.27785 | 0.18202 | 0.205983 | 0.000202 | 51.808 | 0.086072 |
| fine_bl2fh015_g35v120 | -16.7514 | -7.22128 | 0.18064 | 0.204382 | 1.6e-05 | 45.739 | 0.085438 |

## Fine Delta Versus Baseline

- Force delta: `0.758%`.
- Moment delta: `0.777%`.
- KT delta: `-0.758%`.
- KQ delta: `-0.777%`.
- y+ p95 delta: `-11.715%`.
- Continuity residual delta: `-0.737%`.

## Industry-Standard Decision

- The fine mesh changes thrust and torque coefficients by less than 1%, so the BL2/0.15 setup passes the first mesh-sensitivity check.
- This is still not a full production grid-convergence/GCI package because only two comparable BL2 grids have been run.
- The next gate should add a third comparable grid or GCI-style check before launching CAESES DOE/RSO.
