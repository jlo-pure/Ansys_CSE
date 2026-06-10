# CAESES44 Current Branch ACT Continuation Freshness - 2026-06-03

Status: `ACT_CONTINUATION_FRESHNESS_PASS_WRAPPER_REPAIRED`

## Decision

The current post-gearcase Workbench ACT continuation gate is cleared for the saved CAESES branch. The latest accepted geometry/domain evidence is the June 3 post-repair autogate, and the no-solve ACT readback / DP replay artifacts were produced after that geometry gate.

This does not release DOE, RSO, or CFD convergence. It only clears the Workbench ACT no-solve continuation/readback requirement for the current saved `.fdb`.

## Evidence

Active CAESES source:

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Latest accepted saved-geometry autogate:

`C:\AI_projects\Ansys_CSE\caeses_runs\openprop_post_caeses_repair_domain_20260603_013906\postsave_autogate_summary.json`

Key geometry autogate evidence:

- status: `POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION`
- handoff status: `GEARCASE_HANDOFF_DOMAIN_GATE_PASS`
- object path: `|02_solid|gearcase:gearcase_final`
- fidelity class: `axisymmetric_outboard_nose_cap`
- shape evidence: center bore closed, hub face covered, smooth rounded nose profile, solid body
- load accounting: `gearcase_wall` separated from prop-only reporting

Workbench ACT artifacts:

- bridge refresh: `C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_current_branch_postgearcase_act_20260603_0148_bridge\summary.json`
- no-solve P1-P13 readback: `C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_current_branch_postgearcase_act_20260603_0148_readback\summary.json`
- no-solve 19-row DP replay: `C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_current_branch_postgearcase_act_20260603_0148_dp_table\summary.json`

Readback result:

- status: `ACT_NOSOLVE_READBACK_PASS`
- expected parameter count: `13`
- mesh execution: `none`
- solver execution: `none`
- RSO execution: `none`
- missing parameters: none
- mismatched parameters: none

DP replay result:

- status: `ACT_NOSOLVE_DP_TABLE_PASS`
- cases: `19`
- all case geometry files exist: true
- all sidecars exist: true

## Tooling Repair

`C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-act-continuation.ps1` was repaired so its default autogate discovery includes both:

- `*caeses44_current_branch_postgearcase*`
- `*openprop_post_caeses_repair_domain*`

After the repair, no-execution gate discovery selects:

`C:\AI_projects\Ansys_CSE\caeses_runs\openprop_post_caeses_repair_domain_20260603_013906\postsave_autogate_summary.json`

and reports:

- status: `POSTGEARCASE_ACT_CONTINUATION_READY_NO_SOLVE`
- geometry gate ready: true
- source path ready: true
- source timestamp ready: true
- shape evidence ready: true
- gearcase separated for load accounting: true

## Next Gate

The next gate is not another ACT readback unless the `.fdb` is saved again. The next current-branch gate is a diagnostic-driven Fluent/MRF initializer or setup audit that uses the explicit prop-only / gearcase / full-system surface contracts and has defined pass/fail criteria for load monitors, mass balance, outlet behavior, and wall `y+`.

DOE/RSO remains blocked.
