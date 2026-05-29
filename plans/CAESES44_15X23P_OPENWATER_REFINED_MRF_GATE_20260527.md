# CAESES 4.4 15x23P Refined MRF Gate

- Status: **PASS_SETUP_ONLY**
- Decision: Run a converged baseline continuation and mesh sensitivity before DOE/RSO.
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_openwater_bl3_mesh_gate_20260527_1030`
- MRF run: `pyfluent_mrf_runs\caeses44_15x23p_openwater_bl3_mrf_it25_20260527_1030`
- Solver setup: SST, PRESTO pressure, second-order momentum, absolute velocity formulation, relative-zero prop wall mode.

## Mesh Gate

- Cells: `636208`
- Minimum orthogonal quality: `0.11`
- Boundary layer scope: `rotating_fluid-solid:16`
- Boundary-layer warning: `3` stair-step locations; tiny-face warning `True`.

## MRF Smoke

- Prop wall report zone: `rotating_fluid-solid:16`
- Rotor/stator interface: `rotating_fluid-solid:1` to `stationary_fluid-solid:15`
- Force X: `32.182229 N`
- Moment X: `-0.253966 N m`
- Mass imbalance: `0.0084%` of inlet.
- yPlus: mean `11.952`, p95 `41.091`, max `120.342`.
- Final continuity residual after 25 iterations: `0.57159`.
- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_openwater_bl3_mrf_it25_20260527_1030\op_0057_mrf_smoke.cas.h5`

## Industry-Standard Sanity Check

- This clears geometry, mesh, MRF setup, rotor/stator interface pairing, force/moment report mapping, yPlus extraction, and mass-balance plumbing.
- It does not clear open-water performance prediction: 25 iterations is unconverged, and `abs_eta0` is nonphysical for this smoke result.
- The next proper step is a longer monitored baseline and a mesh/convergence sensitivity check before using CAESES parameters for DOE or RSO.
