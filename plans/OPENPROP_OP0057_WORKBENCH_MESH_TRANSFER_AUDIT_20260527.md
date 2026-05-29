# OpenProp OP0057 Workbench Mesh Transfer Audit

Generated UTC: 2026-05-27T03:45:55.047229+00:00

## Verdict

Workbench can import and update the native DSCO in a Geometry cell with named-selection import enabled, but the downstream Fluid Flow (Fluent) Mesh cell cannot attach that DSCO geometry. Repeating the transfer with `GeometryImportSavePartFile=True` still fails with the same attach error. The DSCO route is therefore useful as a native named-selection proof and geometry project artifact, but not as the meshing handoff.

## Key Diagnostics

- workbenchMeshTransferAuditPass: `True`
- workbenchGeometryDscoImportPassed: `True`
- geometryImportNamedSelectionsEnabled: `True`
- meshFluidFlowSystemCreated: `True`
- meshComponentPresent: `True`
- meshUpdatePassed: `False`
- meshAttachFailed: `True`
- savePartFileEnabled: `True`
- savePartRetryMeshUpdatePassed: `False`
- recommendedNextStep: `full360_named_wall_partition_geometry_or_non_dsco_native_export`

## Gate Results

| Gate | Status | Evidence | Decision |
| --- | --- | --- | --- |
| native_named_selection_source | PASS | PyAnsys/Discovery creates and DSCO-reopens all target face named selections. | Use this as source evidence only; downstream mesh transfer still needs a passing gate. |
| workbench_geometry_dsco_import | PASS | import=True, update=True, geometryGate=True | Workbench Geometry can import/update the DSCO. |
| workbench_geometry_named_selection_option | PASS | GeometryImportNamedSelections=True | Workbench import is configured to transfer named selections. |
| fluid_flow_mesh_transfer | FAIL | systemCreated=True, meshPresent=True, meshUpdate=False, attachFailed=True | Direct DSCO-to-Workbench Mesh is rejected because the Mesh cell cannot attach the geometry. |
| save_part_retry | FAIL | GeometryImportSavePartFile=True, meshUpdate=False, attachFailed=True | Forcing GeometryImportSavePartFile does not repair the Mesh attach failure. |
| industry_standard_next_step | PASS | CFD solve and DOE/RSO remain blocked until named wall identity survives a mesh-readable geometry handoff. | Proceed with explicit full-360 wall partitioning or a non-DSCO Ansys-native geometry export that Mesh can attach. |

## Industry-Standard Check

The boundary identity required for propeller CFD must survive into the mesh/solver setup before force reports, MRF/sliding-mesh checks, DOE, or RSO are meaningful. A Geometry-only DSCO import is not sufficient. The next defensible branch is either explicit wall partitioning in a mesh-readable full-360 geometry or a non-DSCO native Ansys export that the Mesh cell can attach while preserving named selections.

## Source Artifacts

- Geometry-only Workbench summary: `C:\AI_projects\Ansys_CSE\workbench_runs\openprop_wb_geometry_namedselection_dsco_20260526_1954\openprop_step_geometry_summary.json`
- Baseline mesh-transfer summary: `C:\AI_projects\Ansys_CSE\workbench_runs\openprop_wb_mesh_transfer_dsco_20260526_2010\openprop_wb_mesh_transfer_summary.json`
- Save-part mesh-transfer summary: `C:\AI_projects\Ansys_CSE\workbench_runs\openprop_wb_mesh_transfer_dsco_savepart_20260526_2032\openprop_wb_mesh_transfer_summary.json`
- Native named-selection audit: `C:\AI_projects\Ansys_CSE\plans\OPENPROP_OP0057_NATIVE_NAMED_SELECTION_AUDIT_20260527.json`
