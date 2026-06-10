# CAESES44 Current Branch FDF Load Probe - 2026-05-31

Status: `CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY_PRODUCTION_SCOPE`

## Result

The copy-only CAESES 4.4 probe loaded `GearcaseNoseConeBrep.fdf` with `createFeature`, created a root `gearcase_wall` color, read back `f1:gearcase_final` as an `FBrep`, then renamed/moved the persistent feature to `|02_solid|gearcase` and exported `|02_solid|gearcase:gearcase_final` as both STEP and SAT from the copied project.

## Evidence

- Summary: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\fdf_load_probe_summary.json`
- Remote copied project: `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller.fdb`
- STEP: `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_child.step` (30099 bytes)
- SAT: `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_child.sat` (21170 bytes)
- Production-scope STEP: `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_production_child.step` (30350 bytes)
- Production-scope SAT: `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_production_child.sat` (21170 bytes)
- Active source, not mutated: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

## Key Commands

- `color gearcase_wall()`
- `createFeature("GearcaseNoseConeBrep.fdf",false)`
- `f1:gearcase_final.exportStep("gearcase_child.step")`
- `f1:gearcase_final.exportSat("gearcase_child.sat")`
- `f1.setName("gearcase")`
- `gearcase.setScope(|02_solid)`
- `|02_solid|gearcase:gearcase_final.exportStep("gearcase_production_child.step")`
- `|02_solid|gearcase:gearcase_final.exportSat("gearcase_production_child.sat")`

## Gate Table

| Row | Name | Status | Evidence |
| --- | --- | --- | --- |
| `probe` | `copy_only` | `pass` | `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\fdf_load_probe_summary.json` |
| `probe` | `caeses_create_feature` | `pass` | `createFeature("GearcaseNoseConeBrep.fdf",false)` |
| `probe` | `gearcase_wall_color` | `pass` | `color gearcase_wall(); wallColor default accepted` |
| `probe` | `feature_child_brep` | `pass` | `f1:gearcase_final.getTypeName() -> FBrep` |
| `probe` | `production_scope_path` | `pass` | `|02_solid|gearcase:gearcase_final.getTypeName() -> FBrep` |
| `export` | `step` | `pass` | `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_child.step (30099 bytes)` |
| `export` | `sat` | `pass` | `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_child.sat (21170 bytes)` |
| `export` | `production_scope_step` | `pass` | `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_production_child.step (30350 bytes)` |
| `export` | `production_scope_sat` | `pass` | `C:\Users\ohara\codex_cse_runs\caeses_propeller_fdf_probe\caeses44_current_branch_fdf_load_probe_production_scope_20260531_002\propeller\manual_results\baseline\input\gearcase_production_child.sat (21170 bytes)` |
| `guard` | `source_apply` | `blocked_until_user_approval` | `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb` |
| `industry_check` | `stationary_gearcase` | `aligned` | `separate gearcase_wall BRep, prop-only reports exclude installed-system wall loads` |

## Decision

The smooth gearcase/nose-cone should be a native CAESES object and the stationary wall identity must be preserved into ANSYS. The copy-only proof is now good enough to ask before applying the same persistent feature/color commands to the active source; meshing and CFD remain blocked until the active source passes the post-save gates.

## Next Gate

Ask before applying the proven `gearcase_wall` color plus `GearcaseNoseConeBrep` persistent feature creation to the active source `.fdb`. After that source save, rerun the post-gearcase/ACT no-solve gates before meshing.
