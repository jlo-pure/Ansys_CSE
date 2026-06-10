# CAESES44 Current Branch Headless Nose-Cone Feasibility - 2026-05-31

Status: `CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_REJECT_DIRECT_BATCH_CREATE_FUNCTION`

## Result

A copy-only CAESES_crt probe launched successfully, but direct top-level batch execution of the `GearcaseNoseConeBrep` create-function body is rejected. The create-function syntax relies on Feature Definition context and arguments; it is not a safe production `.fdb` mutator by itself.

## Source

- Active source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Current status: `CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE`
- Required object: `|02_solid|gearcase_final`
- Required wall: `gearcase_wall`
- Copy-only probe: `True`
- Production source mutated: `False`

## Probe Evidence

- Probe summary: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_current_branch_gearcase_headless_syntax_20260531_001\native_command_probe_summary.json`
- CAESES launch passed: `True`
- CAESES license blocked: `False`
- Command error: `True`
- Direct create-function rejected: `True`
- Direct batch create-function route: `rejected`

## Decision

CAESES should remain the geometry master, but the production fairing must be a persistent parametric native object. ANSYS/Workbench should drive existing design variables and exports after that object exists; it should not be used to hide a transient or surface-only nose cone inside downstream geometry repair.

The correct native path remains a persistent CAESES Feature Definition instance. Batch mode and the installed Workbench ACT bridge become appropriate after the feature exists, because then they only change design variables and execute configured SAT/STEP exports.

## Future Headless Route

Allowed only as a future copy-first engineering route: build/load a real GearcaseNoseConeBrep.fdf feature definition, instantiate it on a copied .fdb, prove object path, wall identity, and export shape, then ask before source apply.

## Documentation Evidence

| Source | Finding |
| --- | --- |
| `resources\CAESES Help\Batch_Mode\Introduction.html` | Batch mode is appropriate for an existing parametric .fdb with design variables and export scopes. |
| `resources\CAESES Help\Features\Creating_a_Feature.html` | Persistent feature definitions are the reusable native path; execute-definition output is transient. |
| `resources\CAESES Help\Geometry_Modeling\BReps_and_Solids.html` | BRep solids, colors, and custom names are the right identity handles for downstream ANSYS walls. |
| `resources\CAESES Help\Integrations\ANSYS_ACT_App.html` | The installed ACT bridge should drive design variables and exportSat/export geometry after the CAESES model exists. |
| `C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\features\Breps\DomainBoxBrep.fdf` | Installed feature examples wrap FBrepSolidFromIntersections inside a feature definition/history context. |

## Gates

| Row | Name | Status | Decision |
| --- | --- | --- | --- |
| `status` | `current_branch` | `CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE` | Do not unlock mesh/ACT/Fluent until the saved current branch proves gearcase_final. |
| `copy_probe` | `caeses_crt_launch` | `pass` | CAESES_crt can be used for copy-only probes when no GUI source edit is active. |
| `copy_probe` | `production_source_mutation` | `not_mutated` | Keep production-source changes behind a manual save or a separately approved source-apply gate. |
| `copy_probe` | `direct_create_function_as_batch_commands` | `rejected` | Do not paste Feature Definition create-function syntax into a top-level batch mutator for the production .fdb. |
| `native_route` | `persistent_feature_definition` | `required` | Use a persistent GearcaseNoseConeBrep feature instance, not transient execute-definition output. |
| `native_route` | `brep_solid_and_color_identity` | `required` | Build a real BRep/solid with gearcase_wall color/name so ANSYS can preserve stationary wall identity. |
| `ansys_route` | `workbench_act_export_contract` | `blocked_until_feature_exists` | Use exportSat/named colors through the installed ACT extension after the native CAESES feature exists. |
| `batch_route` | `post_feature_design_points` | `allowed_after_persistent_feature` | Batch/Workbench updates should drive existing parameters and exports, not create the feature definition from scratch. |

## Next Command After Manual Save

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```
