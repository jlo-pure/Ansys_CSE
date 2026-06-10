# CAESES44 Current Branch Case-Data Pressure/Source Audit Gate - 2026-06-04

Status: `CURRENT_BRANCH_CASE_DATA_PRESSURE_SOURCE_AUDIT_BLOCKED_ITERATION_PRESSURE_FIELD`

## Decision

The direct case-data audits do not show a static boundary, material, frame, source, interface, or force-surface setup mismatch between the clean and bad checkpoints. The remaining likely lever is pressure relief/domain boundary treatment during iteration, because the radial farfield is symmetry and the pressure field goes multi-MPa throughout the domain after iteration starts.

## Key Evidence

- Fresh zero direct audit: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_boundary_condition_audit_fresh_shadowpair_zero_20260604_001\caeses44_boundary_condition_audit_summary.json`
- Low-omega bad direct audit: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_boundary_condition_audit_lowomega_growth_20260604_001\caeses44_boundary_condition_audit_summary.json`
- Boundary types match for inlet/outlet/farfield/rotating-interface: `True`
- Operating/reference pressure match: `True`
- Rotating/stationary static setup pass: `True` / `True`
- Mesh interface state pass: `True`
- Force-surface accounting pass: `True`
- Bad checkpoint pressure: boundary max `19536500.0162 Pa`, internal mean `-9778951.83186 Pa`
- Bad checkpoint coefficients: `KT=742.076762755`, `eta0=359.387209723`

## Next Gate

`bounded_radial_farfield_pressure_relief_ab`

Run one bounded A/B from the current fresh zero checkpoint: keep geometry, mesh, MRF axis, omega, inlet, outlet, wall labels, force surfaces, and solver controls fixed, but change only the radial farfield from `symmetry` to a pressure/open boundary treatment. Use 10% omega and 1 iteration first, write case/data, then pressure-probe it. Pass only if the multi-MPa boundary/internal pressure and impossible KT/eta collapse.
