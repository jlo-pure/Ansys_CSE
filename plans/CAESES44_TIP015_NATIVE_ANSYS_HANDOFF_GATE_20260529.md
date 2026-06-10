# CAESES 4.4 Tip015 Native ANSYS Handoff Gate

Date: 2026-05-29

## Current Geometry

Open this CAESES file to view the current propeller:

`C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`

Confirmed controls:

- `RADIUS=190.5`
- `NOB=3`
- `RADIUS_HUB_NORMALIZED=0.30`
- `PITCH_DELTA=0.47855286751601`
- `SKEW_TIP=0.30`
- `RAKE_TIP=0.15`
- `TIP_PARAMETER=0.15`
- `TIP_SMOOTHING=0.20`

Current ACT prep/export folder:

`C:\ansys_projects\caeses44_tip015_current_act_prep_20260529_002`

Exported files:

- `propeller\manual_results\baseline\input\propeller_final.sat`
- `propeller\manual_results\baseline\input\propeller_final.step`

## PyAnsys Named-Selection Probe

Run folder:

`C:\AI_projects\Ansys_CSE\workbench_runs\pyansys_geometry_probe\caeses44_user_tip015_pmdb_named_selection_interactive_20260529_002`

Source fluid-domain STEP:

`C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain.step`

Result:

- `namedSelectionProbePass=True`
- `inlet=1`
- `outlet=1`
- `farfield=4`
- `mrf_interface=3`
- `prop_wall_all=27`
- `prop_hub_wall=8`
- `prop_blade_01_wall=6`
- `prop_blade_02_wall=6`
- `prop_blade_03_wall=7`

Native exports:

- DSCO: `caeses44_user_tip015_pmdb_named_selection.dsco`, `1,592,812` bytes
- STEP: `caeses44_user_tip015_pmdb_named_selection.step`, `3,082,292` bytes
- PMDB: `caeses44_user_tip015_pmdb_named_selection_direct.pmdb\caeses44_15x23p_openwater_domain.pmdb`, `1,578,728` bytes

Reopen evidence:

- DSCO preserves all nine target named selections.
- STEP does not preserve the target named selections.
- PMDB exported, but PyAnsys 2025 R2 reopen reports: `PMDB import requires a minimum Ansys release version of 27.1 and is not implemented in this protofile version.`

## Workbench Transfer Probes

DSCO Workbench project:

`C:\ansys_projects\caeses44_user_tip015_dsco_wb_mesh_transfer_20260529_001\OPENPROP_WB_MESH_TRANSFER.wbpj`

DSCO result:

- Geometry import/update passes.
- Mesh attach/update fails: `Unable to attach geometry`.
- Exported mesh files contain no target named-selection tokens.
- Verdict: not a valid CFD handoff.

PMDB Workbench project:

`C:\ansys_projects\caeses44_user_tip015_pmdb_wb_mesh_transfer_20260529_001\OPENPROP_WB_MESH_TRANSFER.wbpj`

PMDB result:

- Geometry import/update passes.
- Mesh files export.
- Mesh update is not clean and exported mesh files contain no target named-selection tokens.
- Verdict: mesh-readable enough to export placeholder mesh files, but not valid for CFD setup because blade/hub/interface labels are not preserved.

## Decision

Industry-standard CFD setup still requires durable boundary-zone identity before DOE/RSO. The valid evidence is:

1. CAESES can generate the `TIP_PARAMETER=0.15` geometry and export SAT/STEP.
2. PyAnsys/Discovery can classify the current fluid-domain faces and create correct blade/hub/MRF named selections.
3. DSCO preserves those selections, but Fluent Mesh/Workbench cannot attach DSCO.
4. STEP and PMDB do not provide a usable named-selection transfer path in ANSYS 2025 R2.

Do not start optimization yet. The next viable route is to build a solver-readable fluid-domain STEP with true imprinted/partitioned wall faces whose body/face names survive Fluent import, instead of relying on DSCO/PMDB named selections or detached label sheets.

## Process Hygiene

No extra CAESES, Discovery, or Fluent processes were left running after the probes. The only ANSYS processes still visible were the two pre-existing Workbench groups that were already open before this run.
