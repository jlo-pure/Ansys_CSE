# CAESES44 Current Branch ACT Refresh Gate - 2026-05-31

Status: `CURRENT_BRANCH_ACT_REFRESH_GATE_READY_WAITING_FOR_GEARCASE_FINAL`

## Source

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

## Purpose

Use the installed CAESES-to-ANSYS ACT extension first because it already proved no-solve parameter readback and geometry regeneration on copied Workbench projects. After the outboard gearcase exists, refresh and re-read that bridge before meshing. Build a custom ACT extension only if the installed extension cannot keep the current CAESES parameters, exported geometry, and gearcase_wall identity stable.

## Required Sequence

1. Save/close CAESES after creating `|02_solid|gearcase_final` with `gearcase_wall`.
2. Run the current-branch object-path and shape probe.
2a. Confirm the shape probe reports `radiusProfileMatchesIntendedEnvelope` for the intended outboard gearcase nose cone.
3. Run the stationary-domain gate only after shape acceptance passes.
4. Confirm the geometry/domain summary source path matches this current `.fdb` and its save timestamp is newer than the blocked-probe guard.
5. Refresh the copied Workbench ACT bridge from the accepted current branch.
6. Run no-solve parameter readback and SAT/STEP regeneration.
7. Replay the no-solve DP table only after readback passes.
8. Keep mesh, Fluent, DesignXplorer, optiSLang, and RSO blocked until the installed geometry gates pass.

## Gate Table

| Gate | Status | Evidence | Next Action |
|---|---|---|---|
| `current_branch_fdb` | `waiting_for_manual_gearcase_save` | `C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb` | Open/save/close the same CAESES file after creating \|02_solid\|gearcase_final. |
| `object_path_probe` | `blocked_until_source_fdb_changes` | `GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE` | C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_20260531_001 -RunProbe -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru |
| `stationary_domain` | `blocked_until_shape_gate_passes` | `No current gearcase_final shape pass exists.` | C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_domain_20260531_001 -RunProbe -RunDomainGate -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru |
| `intended_profile_envelope` | `required_before_workbench_refresh` | `radiusProfileMatchesIntendedEnvelope from the current saved gearcase STEP` | Reject Workbench refresh unless the smooth nose cone matches the intended smooth nose-cone envelope for the outboard gearcase. |
| `source_project_match` | `required_before_workbench_refresh` | `C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb` | Accept only post-gearcase summaries from the same current branch .fdb. |
| `source_timestamp_newer_than_blocked_probe` | `required_before_workbench_refresh` | `2026-05-30T06:52:00.1368947Z` | Require the post-gearcase summary to show an .fdb timestamp newer than this guard. |
| `installed_extension_preferred` | `preferred_path` | `ACT_NOSOLVE_READBACK_PASS_REFRESHED_BRIDGE` | Refresh the copied Workbench ACT bridge from the accepted gearcase source after shape/domain gates pass. |
| `custom_act_trigger` | `hold` | `ACT_SCOPE_EXPORT_CONTRACT_READY_GEARCASE_BLOCKED` | Develop a custom ACT/App Builder bridge only if the installed extension cannot preserve gearcase_wall or current parameter readback after refresh. |
| `post_gearcase_no_solve_readback` | `required_after_bridge_refresh` | `C:\\ansys_projects\\caeses44_act_nosolve_readback_tip015_20260530_002\\CAESES44_PROPELLER_ACT_NOSOLVE_READBACK.wbpj` | Run no-solve Workbench readback on a copied project; abort if parameters or SAT/STEP regeneration do not match. |
| `no_solve_dp_table` | `allowed_only_after_readback_pass` | `C:\\ansys_projects\\caeses44_act_nosolve_dp_table_tip015_20260530_003\\CAESES44_PROPELLER_ACT_NOSOLVE_DP_TABLE.wbpj` | Repeat the no-solve DP table only after the refreshed bridge passes readback with gearcase_final present. |
| `mesh_fluent_rso` | `blocked` | `regression=fail` | Proceed only after object-path, shape, domain, wall-label, mesh/y+, signed-MRF, convergence, separated-reporting, and validation gates pass. |

## Current Commands

After manual CAESES save/close:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_20260531_001 -RunProbe -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru
```

Only after shape pass:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_domain_20260531_001 -RunProbe -RunDomainGate -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru
```
