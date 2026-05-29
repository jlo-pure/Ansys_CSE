# OpenProp OP0057 Full-360 Mesh Gate Audit

## Decision

The full-360 fused-cut STEP route is now the active CFD geometry route. It passes Fluent Meshing with the void-aware Watertight Geometry branch and writes a two-zone volume mesh. It is not yet DOE/RSO-ready because no full-360 solver smoke has checked force scaling, mass balance, or wall-lobe behavior.

## Key Evidence

- Geometry run: `openwater_domain_runs/op_0057_full360_tegap100_rootoverlap200_fusedcut_fluidsonly_20260526_1736`
- Passing mesh run: `pyfluent_step_runs/openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1740`
- Rejected no-void branch: `pyfluent_step_runs/openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_allfluid_g30_v150_20260526_1738`
- Cells: `620757`
- Cell zones: `2`
- Minimum orthogonal quality: `0.07`
- Maximum surface skewness: `0.77`
- Processor count: `6`

## Checks

### full360_step_geometry - pass

The full 360-degree fused-cut STEP exported as two valid fluid bodies with preserved fluid names.

Next action: Use this STEP as the full-360 Fluent Meshing candidate; keep the older sector mesh only as diagnostic evidence.

### fused_cut_audit_contract - pass

The side-named domain audit now reads fused-cut sequencing as well as sequential-cut sequencing.

Next action: Keep this regression-protected because full-360 uses the fused cut path.

### void_branch_required - pass

Fluent detects two voids in the full-360 STEP; the all-fluid/no-void Describe Geometry branch fails, while the void-aware branch passes.

Next action: For this full-360 STEP family, run Fluent Meshing with the void-aware setup type.

### full360_volume_mesh_gate - pass

The full-360 nonconformal Fluent Meshing gate completed and wrote a 620757-cell two-zone volume mesh.

Next action: Promote this mesh to a solver smoke only after preserving the mesh-gate evidence.

### mesh_quality_caution - review

The volume mesh passes the coarse gate, but tessellation still reports three unclosed fronts near the hub/root region.

Next action: Use it for a short MRF solver smoke, but do not begin DOE/RSO until torque, mass balance, and wall-lobe behavior are checked.

### industry_standard_gate - pass

The next industry-standard step is a steady MRF/RANS solver smoke on the full-360 mesh before any transient sliding-mesh or optimization work.

Next action: Run a limited 6-core MRF smoke from op_0057_volume_mesh.msh.h5 and audit the same force and wall-pressure metrics.
