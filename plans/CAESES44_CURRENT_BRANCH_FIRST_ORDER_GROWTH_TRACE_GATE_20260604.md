# CAESES44 Current Branch First-Order Growth Trace Gate - 2026-06-04

Status: `CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_BLOCKED_BLOWUP_BY_ITER1`

## Decision

The zero-iteration initialized field is clean, but the first monitored first-order iteration is already physically impossible. This is not a convergence-length problem; it is a solver setup, interface/frame, outlet/backflow, pressure-reference, or stabilization blocker.

## Evidence

- Growth summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_growth_trace_from_zero_iter005_20260604_001\openprop_pyfluent_mrf_summary.json`
- Growth pressure probe: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_pressure_reference_probe_growth_iter005_20260604_001\caeses44_pressure_reference_probe_summary.json`
- Iteration 1: KT `5.71768205985`, KQ `0.0564874263163`, eta `21.6379152285`, mass imbalance `30.0665435944%`
- Final sample: iteration `5`, KT `15.8210186872`, KQ `0.0841688052266`, eta `40.1819012327`, mass imbalance `53.6927118377%`
- Max physical boundary pressure by 5 iterations: `15443254.7605 Pa`
- Installed load topology clear: `True`

## Next Gate

`solver_stabilization_setup_audit`

Do not run another convergence case with the current controls. Patch or use a bounded stabilization/setup audit first: verify MRF interface/frame/wall-motion settings, pressure reference and outlet/backflow handling, then expose conservative solver controls (pseudo-transient/CFL or reduced URFs) before rerunning only a 1-iteration trace from the clean zero-iteration checkpoint.

## Rows

| Row | Name | Status | Value |
|---|---|---|---|
| `input` | `zero_initialized_gate` | `pass` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_AUDIT_GATE_20260604.json` |
| `trace` | `first_monitor_sample` | `blocked` | `iter=1, KT=5.71768205985, KQ=0.0564874263163, eta=21.6379152285, massImbalance=30.0665435944` |
| `trace` | `final_monitor_sample` | `blocked` | `iter=5, KT=15.8210186872, KQ=0.0841688052266, eta=40.1819012327, massImbalance=53.6927118377` |
| `pressure` | `five_iteration_boundary_pressure` | `blocked` | `maxPhysical=15443254.7605 Pa, maxAny=20748505.8877 Pa` |
| `reporting` | `installed_load_topology` | `pass` | `pass=True, gearcaseIncludedInShaftTorque=False` |
| `next_gate` | `solver_stabilization_setup_audit` | `current` | `Do not run another convergence case with the current controls. Patch or use a bounded stabilization/setup audit first: verify MRF interface/frame/wall-motion settings, pressure reference and outlet/backflow handling, then expose conservative solver controls (pseudo-transient/CFL or reduced URFs) before rerunning only a 1-iteration trace from the clean zero-iteration checkpoint.` |
