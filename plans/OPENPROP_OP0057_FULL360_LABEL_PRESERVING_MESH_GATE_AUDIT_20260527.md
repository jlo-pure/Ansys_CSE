# OpenProp OP0057 Full-360 Label-Preserving Mesh Gate Audit

## Decision

The label-preserving prop-solid STEP approach is rejected for solver use. Both fused and sequential cut-order variants preserve the blade and hub prop-solid labels into Fluent Meshing's surface setup, but both fail the volume mesh with duplicate/intersection errors, no cells in the rotating fluid region, and SIGSEGV. The cut order is therefore not the root cause.

The accepted next geometry path is named wall partitions without overlapping solid-label bodies, or a native Ansys geometry/named-selection route through BladeEditor, SpaceClaim, or Discovery. This is the industry-standard gate: do not solve, compare KT/KQ, or start DOE/RSO from a failed volume mesh.

## Key Evidence

- Fluid-only reference mesh: `pyfluent_step_runs/openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1740`
- Fused label-props mesh: `pyfluent_step_runs/openprop_pyfluent_step_op0057_full360_labelprops_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1908`
- Sequential label-props mesh: `pyfluent_step_runs/openprop_pyfluent_step_op0057_full360_labelprops_rootoverlap200_seqcut_nonconf_voidbranch_g30_v150_20260526_1915`
- Prop labels preserved: `prop_solid_blade_01_side_split-solid, prop_solid_blade_02_side_split-solid, prop_solid_blade_03_side_split-solid, prop_solid_hub-solid`
- Shared failure: `tet intialization failed possibly due to duplicate nodes/faces or intersections`; `rotating_fluid-solid` failed to get cells; `SIGSEGV`.

## Checks

### fluid_only_reference_mesh - pass

The prior full-360 fluid-only STEP remains the accepted reference mesh, but it has only a collapsed rotating wall label.

Next action: Use this run as proof that the base fluid volume can mesh; do not treat it as label-complete for force attribution.

### fused_label_geometry_export - pass

The fused-cut label-preserving STEP exported cleanly with blade and hub prop-solid bodies present.

Next action: Use this only as diagnostic evidence unless volume meshing can be made valid without overlapping solid volumes.

### fused_label_surface_labels - pass

Fluent Meshing preserves the fused branch prop-solid blade and hub names through import, surface mesh, and geometry description.

Next action: Keep the naming mechanism, but change how the named wall partitions are represented.

### fused_label_volume_mesh - fail

The fused branch fails volume meshing with duplicate/intersection errors, no rotating-fluid cells, and SIGSEGV.

Next action: Do not run MRF, sliding mesh, DOE, or RSO from this geometry.

### sequential_label_geometry_export - pass

The sequential-cut label-preserving STEP exported cleanly with the same blade and hub prop-solid bodies present.

Next action: Use this as the cut-order control case for the fused branch.

### sequential_label_surface_labels - pass

Fluent Meshing preserves the sequential branch prop-solid blade and hub names through import, surface mesh, and geometry description.

Next action: Keep label preservation as a requirement, but do not keep overlapping solid-volume bodies.

### sequential_label_volume_mesh - fail

The sequential branch fails with the same duplicate/intersection, rotating-fluid no-cell, and SIGSEGV signature as the fused branch.

Next action: Stop testing cut-order variations for this overlapping-solid strategy.

### industry_standard_gate - fail

Industry-standard CFD practice rejects solving or optimizing from an invalid volume mesh; the next geometry must preserve wall names without meshing coincident prop solids.

Next action: Build named wall partitions without solid-volume overlap, or switch the geometry handoff to native Ansys named selections through BladeEditor/SpaceClaim/Discovery.
