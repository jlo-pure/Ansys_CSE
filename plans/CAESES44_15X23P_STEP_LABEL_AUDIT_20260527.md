# CAESES 4.4 15x23p STEP Label Audit

CAESES STEP is the active geometry handoff candidate because it imports cleanly and preserves physical wall zones after surface meshing. It is not CFD/DOE-ready yet because direct Fluent local sizing cannot scope those zones before surface meshing and no open-water fluid-domain mesh has passed.

## Gate Results

| Gate | Status | Evidence | Decision |
|---|---:|---|---|
| caeses_step_export | PASS | exportStep command produced a 15x23p STEP from the CAESES 4.4 file. | STEP is the cleaner geometry handoff than SAT for this target. |
| fluent_step_import_surface_mesh | PASS | import=True; surfaceMesh=True; originalZones=['s02_solid_final', 's02_solid_final.1'] | Direct Fluent Meshing can import and surface-mesh the CAESES STEP. |
| post_mesh_wall_identity | PASS | origin-final_exportstep-02_solid_final=hub_like, rMax=0.067828 m, faces=1312; origin-final_exportstep-02_solid_final.1=blade_or_mixed_prop_like, rMax=0.183951 m, faces=16752 | The resulting Fluent surface mesh has a hub-like wall and a blade/mixed-prop wall. |
| pre_surface_scoped_sizing | FAIL | Original zone names, full HDF5 zone names, and injected STEP color names all failed Fluent local-sizing scope before surface mesh. | Use global surface sizing for this direct STEP path, or create true Ansys named selections/groups before Fluent Meshing if scoped local sizing is mandatory. |
| cfd_ready_geometry | FAIL | This is still a prop-solid geometry gate only; no enclosure, rotating fluid region, interfaces, or volume mesh has passed yet. | Do not start DOE/RSO or solver optimization from this artifact until the open-water fluid-domain gate passes. |

## Zone Metrics

| Zone | Class | Faces | Area m2 | rMax m | r95 m | rAreaWeighted m |
|---|---|---:|---:|---:|---:|---:|
| origin-final_exportstep-02_solid_final | hub_like | 1312 | 0.000579749 | 0.067828 | 0.067107 | 0.059037 |
| origin-final_exportstep-02_solid_final.1 | blade_or_mixed_prop_like | 16752 | 0.158036333 | 0.183951 | 0.169563 | 0.066532 |

## Industry-Standard Check

For propeller CFD, the geometry handoff must retain boundary identity for blade/hub walls and support boundary-layer mesh controls before solver validation. This audit accepts the post-mesh wall identity but keeps the workflow gated until fluid domain, MRF/sliding setup, y-plus, force/torque, and mass-balance checks pass.

## Recommended Next Step

Build the open-water fluid domain around the CAESES STEP while preserving the two post-mesh wall zones; use global surface sizing first, then only re-introduce scoped local sizing if a Workbench/SpaceClaim/Geometry named-selection bridge can expose true pre-surface labels.
