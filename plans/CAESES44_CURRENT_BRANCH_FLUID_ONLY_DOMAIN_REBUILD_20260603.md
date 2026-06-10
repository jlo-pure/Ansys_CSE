# CAESES44 Current Branch Fluid-Only Domain Rebuild - 2026-06-03

Status: `CURRENT_BRANCH_FLUID_ONLY_DOMAIN_READY_FOR_REMESH`

## Scope

The installed gearcase/nosecone load audit found large cancelling pressure-load pairs between a `gearcase_solid` wall and a rotating-domain stationary wall fragment. The domain-build summary showed the production STEP had been exported with `includeGearcaseSolid=true`, so Fluent meshed a third `gearcase_solid` cell zone. That is not the intended hydrodynamic load topology.

For CFD load accounting, the installed gearcase STEP should be used as a Boolean cutter for the fluid domains, not as a meshed solid body. The physical stationary installed surface should be recovered from the fluid cutout walls and classified in the MRF setup audit.

## Rebuilt Domain

New local fluid-only domain:

`C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_current_branch_large_domain_roundtip_fluidonly_20260603_001\caeses44_15x23p_openwater_domain.step`

Summary:

`C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_current_branch_large_domain_roundtip_fluidonly_20260603_001\caeses44_15x23p_openwater_domain_summary.json`

Key evidence:

- `includeGearcaseSolid=false`
- `includePropSolid=false`
- `gearcaseRegionMode=cut_both`
- exported objects: `stationary_fluid`, `rotating_fluid`
- gearcase/rotor overlap volume: `1048904.6272847354 mm^3`
- warning retained: `gearcase_cut_from_rotating_region_requires_stationary_wall_treatment`
- STEP SHA256: `07806268FF9947A82B10DD8890FC1E3EE9B9F1403C06C4FDB0DE5C04F815F187`

## Gate Update

The mesh/Fluent preflight gate now rejects production meshes that contain `gearcase_solid-solid` as a meshed cell-zone source. The old mesh is therefore blocked with:

`CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_INSTALLED_SOLID_ZONE`

This blocks MRF continuation and DOE/RSO, but still allows a fresh Fluent Meshing run from the corrected fluid-only STEP.

## Next Action

Copy or stage the fluid-only STEP for the CFD PC meshing input, run Fluent Meshing with boundary layers, rebuild the mesh preflight gate, and then rerun the zero-iteration MRF setup audit. Do not continue from the old 6.95M-cell mesh because it contains a meshed `gearcase_solid` zone and cannot prove installed-load topology.
