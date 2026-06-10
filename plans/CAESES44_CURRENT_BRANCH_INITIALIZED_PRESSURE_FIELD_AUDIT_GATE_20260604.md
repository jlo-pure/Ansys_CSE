# CAESES44 Current Branch Initialized Pressure Field Audit Gate - 2026-06-04

Status: `CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_PASS_INIT_CLEAN_ITERATION_BLOWUP`

## Decision

Initialization is clean: zero-iteration boundary pressures and prop/gearcase pressure forces are near zero. The multi-MPa pressure field is created during first-order iterations, so the next issue is iteration growth, outlet behavior, domain/numerics, or solver stabilization rather than geometry, BC type, or initialization.

## Evidence

- Zero initialized summary: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_pressure_reference_probe_zero_initialized_20260604_001\caeses44_pressure_reference_probe_summary.json`
- Zero max boundary pressure magnitude: `4.65661287308e-10 Pa`
- Zero prop pressure Fx: `-4.78635360353e-12 N`
- 100-iteration summary: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_pressure_reference_probe_full_20260604_002\caeses44_pressure_reference_probe_summary.json`
- 100-iteration max boundary pressure magnitude: `14059985.8517 Pa`
- 100-iteration prop pressure Fx: `-49356.1092472 N`

## Next Gate

`bounded_first_order_growth_trace_or_stabilization_audit`

Do not jump to 100 iterations or second order. Run a bounded first-order growth trace from the accepted mesh, writing/probing checkpoints at short iteration counts, or first add explicit conservative solver controls if needed. The goal is to identify when pressure and outlet reverse flow become nonphysical.
