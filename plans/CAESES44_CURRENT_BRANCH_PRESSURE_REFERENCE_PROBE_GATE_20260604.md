# CAESES44 Current Branch Pressure Reference Probe Gate - 2026-06-04

Status: `CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_BLOCKED_BOUNDARY_PRESSURE_FIELD`

## Decision

The surface-force split and boundary pressures show a nonphysical pressure field, not a simple installed-load accounting issue. Pressure reference is nominal, but inlet/farfield static pressures are multi-MPa while prop thrust is nearly all pressure force.

## Key Evidence

- Summary: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_pressure_reference_probe_after_shadowpair_repair_20260604_001\caeses44_pressure_reference_probe_summary.json`
- Boundary CSV: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_pressure_reference_probe_after_shadowpair_repair_20260604_001\caeses44_pressure_reference_boundary_pressure.csv`
- Operating pressure: `101325 Pa`
- Inlet / outlet / farfield area-weighted pressure: `4783833.27813` / `-1028878.71623` / `19536500.0162 Pa`
- Max physical boundary pressure magnitude: `19536500.0162 Pa`
- Prop pressure-force fraction: `1.00016905921`
- Prop / blade / hub / gearcase pressure Fx: `-100190.003326` / `-72402.6474052` / `-27787.3559204` / `98244.5761078 N`

## Next Gate

`bounded_fluent_boundary_condition_audit`

Build/run a no-iteration Fluent case-data audit that reads inlet/outlet/farfield boundary-condition types and values, pressure reference settings, initialization method, outlet/backflow settings, and wall-motion assignments. Do not run more solver iterations.
