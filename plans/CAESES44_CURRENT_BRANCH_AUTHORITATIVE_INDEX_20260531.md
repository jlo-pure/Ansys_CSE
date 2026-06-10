# CAESES44 Current Branch Authoritative Index - 2026-05-31

Status: `CURRENT_BRANCH_AUTHORITATIVE_INDEX_READY_WAITING_FOR_MANUAL_SAVE`

## Active Source

- Open/save only: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Historical only, do not open for this branch: `C:\caeses\propeller.fdb`
- Current branch status: `CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY`
- Current source evidence fresh: `True`
- Next gate: `manual_caeses_hub_bore_repair`

## Recommended Commands

Use the wait helper while the manual CAESES edit/save is in progress:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

Use the direct post-save wrapper only when the `.fdb` has already been saved newer than the blocked probe and CAESES is closed:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

The wait helper preserves the post-save wrapper's next gate plus shape/profile-envelope and separated `gearcase_wall` evidence in its own JSON/CSV summary.

## Geometry Target

- Smooth stationary outboard nose/gearcase object: `|02_solid|gearcase_final`
- Stationary wall identity: `gearcase_wall`
- Rotating propeller object remains `|02_solid|final`.
- The smooth nose cone covers the flat hub face and center bore, but stays separate from prop-only thrust and torque reports.

## Authoritative Current-Branch Artifacts

| Key | Status | Path | Purpose |
|---|---|---|---|
| `current_branch_status` | `CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_STATUS_LATEST.json` | Current source timestamp/process gate and next-action router. |
| `manual_operator_card` | `CURRENT_BRANCH_MANUAL_OPERATOR_CARD_READY_WAITING_FOR_CAESES_SAVE` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json` | Manual CAESES card for the smooth stationary gearcase/nose-cone object. |
| `nosecone_gui_runbook` | `CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_READY_WAITING_FOR_MANUAL_SAVE` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_20260531.json` | GUI runbook for opening only the active branch and preserving the current 15x23p prop setup. |
| `gearcase_exposure_checklist` | `CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_READY_WAITING_FOR_MANUAL_SAVE` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_20260531.json` | Checklist for exposing \|02_solid\|gearcase_final and gearcase_wall separately from the rotating prop. |
| `nosecone_geometry_spec` | `CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json` | Shape contract for smooth nose radius, hub-face coverage, and center-bore closure. |
| `postgearcase_pipeline` | `CURRENT_BRANCH_POSTGEARCASE_PIPELINE_READY_WAITING_FOR_MANUAL_SAVE` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json` | Guarded post-save pipeline that must run before ACT, meshing, or solver release. |
| `act_refresh_gate` | `CURRENT_BRANCH_ACT_REFRESH_GATE_READY_WAITING_FOR_GEARCASE_FINAL` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.json` | Installed ACT extension refresh gate after current-source geometry proof. |
| `act_fallback_decision_gate` | `CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_READY_HOLD_INSTALLED_ACT_FIRST` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_20260531.json` | Decision gate for installed ACT primary path versus custom ACT fallback. |
| `postgearcase_act_continuation` | `CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_READY_NO_SOLVE` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json` | No-solve Workbench continuation once geometry and source freshness gates pass. |
| `postgearcase_act_nosolve_dp_table` | `CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_FOR_WORKBENCH_RUN` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json` | Design-point parameter-table readback plan before any solver run. |
| `act_nosolve_operator_card` | `CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_READY_FOR_NO_SOLVE_ACT` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.json` | Operator card for refreshing Workbench parameters without solving. |
| `mesh_fluent_preflight_gate` | `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json` | Mesh/Fluent preflight gate, including core-count policy and load accounting checks. |
| `first_cfd_operator_card` | `CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json` | First CFD run card, blocked until current geometry, ACT, mesh, and MRF gates pass. |

## Superseded Historical Artifacts

These files are evidence only for this branch; do not use them as operator instructions when they point at the stale base project.

| Key | Status | Path | Note |
|---|---|---|---|
| `old_smooth_nosecone_gui_runbook` | `historical_only` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_SMOOTH_NOSECONE_GUI_RUNBOOK_20260530.md` | Historical sample-path runbook; do not use to open or edit this current branch. |
| `old_gearcase_final_exposure_checklist` | `historical_only` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_20260530.md` | Historical checklist that can point operators back to the stale base file. |
| `old_gearcase_operator_steps` | `historical_only` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.md` | Historical operator sequence superseded by the current-branch operator card. |
| `old_native_gearcase_feature_scaffold` | `historical_only` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_NATIVE_GEARCASE_FEATURE_SCAFFOLD_20260530.md` | Historical scaffold notes; use only as evidence for feature intent. |
| `old_gearcase_postsave_autogate` | `historical_only` | `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_GEARCASE_POSTSAVE_AUTOGATE_20260531.md` | Historical post-save gate superseded by current-branch status and pipeline gates. |

## Current Policy

- `open_current_branch_only`: `required` - Open and save only this active CAESES .fdb for the current branch; never use C:\caeses\propeller.fdb for this handoff.
- `smooth_stationary_outboard_nose`: `required` - Create/expose a smooth stationary outboard gearcase/nose-cone body as |02_solid|gearcase_final with wall identity gearcase_wall.
- `separate_load_accounting`: `required` - Exclude gearcase_wall from prop-only KT/KQ/eta and shaft torque; report installed gearcase loads separately.
- `installed_act_primary`: `required` - Use the installed ACT extension first; custom ACT remains fallback only after current-source post-save gates fail the primary path.
- `solver_release_block`: `blocked` - No mesh, Fluent, DOE, RSO, or solver release until current-source geometry, domain, ACT, mesh, MRF, and reporting gates pass.
- `recommended_wait_for_save`: `ready_after_caeses_edit_starts` - Polls for the current .fdb to be saved/closed, then runs the post-save wrapper and records shape/load-accounting evidence in its own summary.
- `direct_postsave_probe`: `ready_after_caeses_save_close` - Use when the current .fdb is already saved newer than the blocked probe and CAESES is closed.
- `no_gui_or_solver_launched`: `observed` - This index is a local documentation/gate artifact only; it does not launch CAESES, Workbench, Fluent, or the CFD PC.

## Next Command

```powershell
C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md
```

## Industry-Standard Sanity Check

The current branch should emulate the outboard gearcase with a smooth stationary nose-cone/bullet body, not by changing the rotating prop hub into a load-reporting surface. Industry-standard CFD load accounting keeps prop-only KT/KQ/eta and shaft torque on rotating prop walls, while gearcase_wall is a separate installed-body report.

## 2026-05-31 - Current Branch Authoritative Index

This index is the current routing source for the CAESES 4.4 outboard-style propeller branch until the manual save refreshes source evidence.
