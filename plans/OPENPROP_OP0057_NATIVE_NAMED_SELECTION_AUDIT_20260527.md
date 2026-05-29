# OpenProp OP0057 Native Named-Selection Audit

Generated UTC: 2026-05-27T02:44:56.077995+00:00

## Verdict

PyAnsys/Discovery can create stable face-level named selections for the full-360 OP0057 fluid-only geometry, and the native DSCO file preserves them on reopen. The exported STEP does not preserve those target face named selections in this route, and direct DSCO import into Fluent Meshing fails during CAD reader assembly attach. The next gate is therefore a Workbench/SpaceClaim named-selection transfer probe, not another CFD solve.

## Key Diagnostics

- nativeNamedSelectionAuditPass: `True`
- pyansysNamedSelectionsCreated: `True`
- dscoPreservesNamedSelections: `True`
- stepPreservesNamedSelections: `False`
- fluentDirectDscoImportPassed: `False`
- directDscoToFluentRejected: `True`
- recommendedNextStep: `workbench_spaceclaim_named_selection_transfer_probe`

## Target Named-Selection Counts

| Name | Created in PyAnsys | Reopened from DSCO | Reopened from STEP |
| --- | ---: | ---: | ---: |
| inlet | 1 | 1 | 0 |
| outlet | 1 | 1 | 0 |
| farfield | 4 | 4 | 0 |
| mrf_interface | 9 | 9 | 0 |
| prop_wall_all | 429 | 429 | 0 |
| prop_hub_wall | 80 | 80 | 0 |
| prop_blade_01_wall | 118 | 118 | 0 |
| prop_blade_02_wall | 115 | 115 | 0 |
| prop_blade_03_wall | 116 | 116 | 0 |

## Gate Results

| Gate | Status | Evidence | Decision |
| --- | --- | --- | --- |
| pyansys_face_classification | PASS | inlet=1, outlet=1, farfield=4, mrf_interface=9, prop_wall_all=429, prop_hub_wall=80, prop_blade_01_wall=118, prop_blade_02_wall=115, prop_blade_03_wall=116 | Face-level prop, hub, blade, inlet, outlet, farfield, and MRF interface groups are available in Discovery/PyAnsys. |
| native_dsco_reopen | PASS | inlet=1, outlet=1, farfield=4, mrf_interface=9, prop_wall_all=429, prop_hub_wall=80, prop_blade_01_wall=118, prop_blade_02_wall=115, prop_blade_03_wall=116 | Native DSCO preserves the working face named selections. |
| step_reopen | FAIL | inlet=0, outlet=0, farfield=0, mrf_interface=0, prop_wall_all=0, prop_hub_wall=0, prop_blade_01_wall=0, prop_blade_02_wall=0, prop_blade_03_wall=0 | STEP export is still useful as clean geometry, but this route does not preserve target face named selections. |
| fluent_direct_dsco_import | FAIL | import_geometry_execute | Direct DSCO-to-Fluent Meshing is rejected on this setup because the CAD reader attach failed before surface meshing. |
| industry_standard_handoff | PASS | Named selections belong in the native Ansys geometry-to-mesh transfer path; CFD solve remains gated until mesh import preserves zones. | Proceed with Workbench/SpaceClaim named-selection transfer probe before any MRF smoke or DOE/RSO work. |

## Industry-Standard Check

For this stage, the defensible workflow is to preserve boundary and wall identity through the Ansys native geometry-to-mesh transfer path, then verify surface/volume mesh quality and zone mapping before any MRF solve. Overlapping solid volumes are not a valid labeling workaround because they introduce duplicate/intersecting geometry, and STEP alone is not sufficient when the CFD setup depends on face-level named selections.

## Source Artifacts

- PyAnsys status: `C:\AI_projects\Ansys_CSE\workbench_runs\pyansys_geometry_probe\named_selection_full360_dsco_20260526_1940\named_selection_probe_status.json`
- Fluent DSCO smoke summary: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\openprop_pyfluent_step_op0057_full360_namedselection_dsco_surfaceonly_g30_20260526_1942\openprop_pyfluent_step_summary.json`
