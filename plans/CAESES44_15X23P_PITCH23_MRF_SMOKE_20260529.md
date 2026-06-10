# CAESES 4.4 15x23P Refined MRF Gate

- Status: **PASS_SETUP_ONLY**
- Decision: Run only targeted short diagnostics next: the MRF setup executes, but the coefficient magnitude, eta, residual, and/or y+ are not DOE-ready.
- Mesh run: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001`
- MRF run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_pitch23_ztox_mrf_it25_20260529_001`
- Solver setup: SST, PRESTO pressure, second-order momentum, absolute velocity formulation, relative-zero prop wall mode.

## Mesh Gate

- Cells: `358871`
- Minimum orthogonal quality: `0.04`
- Boundary layer scope: `rotating_fluid-solid:16`
- Boundary-layer warning: `44` stair-step locations; tiny-face warning `False`.

## MRF Smoke

- Prop wall report zone: `rotating_fluid-solid:16`
- Rotor/stator interface: `rotating_fluid-solid:1` to `stationary_fluid-solid:15`
- Force X: `21823.28618 N`
- Moment X: `-1548.25889 N m`
- Mass imbalance: `0.0%` of inlet.
- yPlus: mean `266.326`, p95 `608.897`, max `1759.854`.
- Final continuity residual after 25 iterations: `0.4385`.
- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_pitch23_ztox_mrf_it25_20260529_001\op_0057_mrf_smoke.cas.h5`

## Industry-Standard Sanity Check

- This clears geometry import, mesh generation, MRF setup execution, rotor/stator interface pairing, force/moment report mapping, yPlus extraction, and mass-balance plumbing.
- It does not clear open-water performance prediction: 25 iterations is unconverged, `abs_eta0` is nonphysical when above 1, and y+ is not acceptable for final wall-function screening when p95 exceeds about 80.
- The next proper step is a targeted setup diagnostic, not DOE/RSO or long optimization. Check pitch/handedness/omega/flow conventions and wall-treatment mesh scale before investing in convergence.
