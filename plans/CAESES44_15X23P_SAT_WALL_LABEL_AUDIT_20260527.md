# CAESES 4.4 15x23p SAT Wall-Label Audit

Generated UTC: 2026-05-27T09:21:27.733005+00:00

## Verdict

The target CAESES SAT is mesh-readable in Fluent Meshing, but the direct SAT route fails the wall-label gate. Fluent processes the CAESES RGB color collections during CAD conversion, removes them before meshing, and exposes only generic solid zones. The color names also fail as local-sizing face labels.

## Key Diagnostics

- caesesSatWallLabelAuditPass: `False`
- directSatImportPassed: `True`
- surfaceMeshSuccess: `True`
- colorCollectionsRemoved: `True`
- surfaceOriginalZones: `solid`
- colorLabelsInvalidForSizing: `True`
- readyForMrfSmoke: `False`
- recommendedNextStep: `create_custom_named_caeses_colors_or_separate_exported_wall_objects_then_repeat_fluent_surface_label_probe`

## SAT Color Attributes

| RGB name | Face attributes |
| --- | ---: |
| 160.220.50 | 12 |
| 169.169.169 | 3 |
| 192.192.192 | 13 |

## Gate Results

| Gate | Status | Evidence | Decision |
| --- | --- | --- | --- |
| caeses_sat_color_source | PASS | 160.220.50=12, 169.169.169=3, 192.192.192=13 | The source SAT has RGB color metadata, but it is generic color naming, not explicit blade/hub identifiers. |
| fluent_sat_surface_import | PASS | import=True, surfaceMesh=True | The SAT is mesh-readable as a prop-only surface import. |
| color_named_selection_preservation | FAIL | Color:160.220.50; Color:169.169.169; Color:192.192.192 | Fluent CAD conversion processed the color collections, then removed them before meshing. |
| mesh_zone_identity | FAIL | solid | The surface mesh exposes generic solid zones only, not blade/hub wall partitions. |
| color_label_sizing_scope | FAIL | RuntimeError('Exception encountered in S_ExecuteTask: Scoped sizing controls for (rotating_surface_refine), does not evaluate to valid zone(s).') | The RGB color collection names are not valid zones/labels for Fluent local sizing or boundary-layer scoping. |
| surface_mesh_quality | FAIL | ---- Warning--- During Surface mesh, 9 folded/self-intersecting faces were identified \| ---- Warning--- Smoothing resolved self-intersections. This might have locally deformed the geometry. \| ---------------- Surface Meshing of propeller_final complete in  0.20 minutes, with a maximum skewness of  1.00. \| Warning: non-positive areas exist. | The prop-only SAT surface import is not a final CFD geometry gate because meshing repaired folded/self-intersecting faces. |
| industry_standard_handoff | FAIL | The geometry can regenerate and import, but CFD boundary identity is not preserved. Do not run MRF, sliding mesh, DOE, or RSO until blade and hub wall labels survive into a mesh-readable path. | create_custom_named_caeses_colors_or_separate_exported_wall_objects_then_repeat_fluent_surface_label_probe |

## Industry-Standard Check

This is a hard pre-CFD gate. A propeller CFD setup needs stable blade and hub wall identity before force reports, boundary-layer controls, MRF/sliding-mesh setup, DOE, or RSO are meaningful. Generic RGB color collections and one broad solid wall are not enough.

The repair should happen at the geometry source or native geometry transfer step: create custom-named CAESES colors such as `prop_blade_01_wall`, `prop_blade_02_wall`, `prop_blade_03_wall`, and `prop_hub_wall`, or export separate blade/hub wall objects/scopes that Fluent/Workbench can preserve as mesh-readable zones.

## Source Artifacts

- SAT: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_propeller_15x23p_regen_base_20260527_015824\propeller_final.sat`
- Surface import summary: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_15x23p_sat_fluent_surface_label_probe_20260527_0215\openprop_pyfluent_step_summary.json`
- Color-label sizing summary: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_15x23p_sat_fluent_color_label_sizing_probe_20260527_0220\openprop_pyfluent_step_summary.json`
