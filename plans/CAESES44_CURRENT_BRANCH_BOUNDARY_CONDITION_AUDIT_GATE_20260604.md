# CAESES44 Current Branch Boundary Condition Audit Gate - 2026-06-04

Status: `CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_REVIEW_INITIALIZATION_PRESSURE_FIELD`

## Decision

Boundary types are sane enough for an open-water setup, but the saved 100-iteration checkpoint has a multi-MPa pressure field. Isolate initialization from iteration growth before another solve.

## Evidence

- Summary: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_boundary_condition_audit_lowomega_growth_20260604_001\caeses44_boundary_condition_audit_summary.json`
- Inlet: `velocity_inlet` / `{'name': 'stationary_fluid-solid:1:004', 'momentum': {'velocity_specification_method': 'Magnitude, Normal to Boundary', 'reference_frame': 'Absolute', 'velocity_magnitude': {'option': 'value', 'value': 12.96416}, 'initial_gauge_pressure': {'option': 'value', 'value': 0}}, 'turbulence': {'turbulence_specification': 'Intensity and Viscosity Ratio', 'turbulent_intensity': 0.05, 'turbulent_viscosity_ratio': 10}}`
- Outlet: `pressure_outlet` / `{'name': 'stationary_fluid-solid:1:003', 'momentum': {'backflow_reference_frame': 'Absolute', 'gauge_pressure': {'option': 'value', 'value': 0}, 'pressure_profile_multiplier': 1.0, 'backflow_dir_spec_method': 'Normal to Boundary', 'backflow_pressure_spec': 'Total Pressure', 'prevent_reverse_flow': False, 'radial_equ_pressure_distribution': False, 'avg_pressure_spec': False, 'target_mass_flow_rate': False}, 'turbulence': {'turbulence_specification': 'Intensity and Viscosity Ratio', 'backflow_turbulent_intensity': 0.05, 'backflow_turbulent_viscosity_ratio': 10}}`
- Farfield: `symmetry` / `{'name': 'stationary_fluid-solid:1'}`
- Initialization: `hybrid`, reference frame `relative`
- Pressure-field unphysical: `True`

## Next Gate

`fresh_zero_iteration_initialized_pressure_field_audit`

Run a fresh accepted-mesh MRF setup with zero solver iterations but with case/data written immediately after initialization, then run the pressure-reference probe on that zero-iteration checkpoint. If the boundary pressure is already multi-MPa, fix initialization/reference/frame settings; if it is sane, the blow-up develops during first-order iterations and the next diagnostic is outlet/domain/numerics.
