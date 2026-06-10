# CAESES44 User TIP0.15 Installed DOE Parameter Manifest - 2026-05-30

Status: `INSTALLED_DOE_PARAMETER_MANIFEST_READY_CFD_DOE_BLOCKED`

## Source Authority

- Active source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open for this branch: `C:\caeses\propeller.fdb`
- Current branch status gate: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_STATUS_LATEST.json`
- Current-source evidence fresh: `False`
- Shape evidence pass: `False`
- Smooth nose radius profile: `False`
- Intended profile envelope match: `False`
- Gearcase separated for load accounting: `False`
- Latest post-save source matches current branch: `True`
- Latest post-save timestamp newer than blocked probe: `False`
- Post-save probe actually ran: `False`

## Decision

CAESES remains the geometry master. Workbench/DesignXplorer/optiSLang may drive only promoted CAESES parameters with tight first-proof bounds. Topology-changing controls stay fixed until their own mesh gates pass, and stationary gearcase outputs stay separate from propeller coefficients.

Workbench parameter-regeneration proof can proceed when the CAESES file is closed and the ACT project is available. Solver DOE/RSO remains blocked until the CFD gates pass.

## Input Parameters

| Parameter | Role | Stage | Baseline | First Proof Range | Gate |
|---|---|---|---:|---:|---|
| `RADIUS` | `fixed_baseline` | `fixed_for_15in_baseline` | `190.5` | `fixed` | `do_not_vary_first_doe` |
| `NOB` | `fixed_baseline` | `fixed_for_3_blade_baseline` | `3` | `fixed` | `do_not_vary_first_doe` |
| `RADIUS_HUB_NORMALIZED` | `fixed_baseline` | `fixed_for_4p5in_hub_baseline` | `0.3` | `fixed` | `do_not_vary_first_doe` |
| `PITCH_DELTA` | `design_variable` | `act_regen_then_cfd_screen` | `0.47855286751601` | `0.45855 to 0.49855` | `source_pitch_anchor_and_mesh_gate` |
| `CHORD_AT_HUB` | `design_variable` | `act_regen_then_cfd_screen` | `0.32` | `0.28 to 0.38` | `hub_blade_intersection_and_mesh_gate` |
| `CAMBER_VALUE` | `design_variable` | `act_regen_then_cfd_screen` | `0.03` | `0.02 to 0.04` | `source_section_and_mesh_gate` |
| `SKEW_TIP` | `design_variable` | `act_regen_then_cfd_screen` | `0.3` | `0.2 to 0.4` | `planform_visual_and_mesh_gate` |
| `RAKE_TIP` | `design_variable` | `act_regen_then_cfd_screen` | `0.15` | `0.1 to 0.22` | `rake_regen_proof_and_mesh_gate` |
| `TIP_PARAMETER` | `fixed_topology_guard` | `fixed_until_tip_mesh_sweep_passes` | `0.15` | `fixed` | `tip_meshability_gate` |
| `TIP_SMOOTHING` | `guarded_design_variable` | `act_regen_only_until_tip_topology_gate` | `0.15` | `0.1 to 0.15` | `tip_topology_and_solver_read_gate` |
| `GEARCASE_NOSE_LENGTH` | `installed_branch_design_variable` | `blocked_until_gearcase_final_exists` | `142.875` | `114.3 to 171.45` | `gearcase_shape_gate` |
| `GEARCASE_TIP_RADIUS` | `installed_branch_design_variable` | `blocked_until_gearcase_final_exists` | `5.0` | `3.0 to 8.0` | `gearcase_shape_gate` |
| `GEARCASE_BLEND_LENGTH` | `installed_branch_design_variable` | `blocked_until_gearcase_final_exists` | `7.5` | `5.0 to 12.0` | `gearcase_shape_gate` |

## DOE/RSO Outputs

| Output | Role | Source | Gate |
|---|---|---|---|
| `KT_prop` | `objective_or_constraint` | PyFluent propCoefficientSurfaces | `installed_mrf_reporting_gate` |
| `KQ_prop` | `objective_or_constraint` | PyFluent shaftTorqueSurfaces | `installed_mrf_reporting_gate` |
| `eta0_prop` | `objective` | PyFluent propCoefficientSurfaces | `physics_gate` |
| `gearcase_axial_force` | `constraint_or_report` | PyFluent installedWallGroupReports.gearcase | `installed_mrf_reporting_gate` |
| `full_system_axial_force` | `report` | PyFluent installedWallGroupReports.full_system | `installed_mrf_reporting_gate` |
| `mass_imbalance_percent` | `hard_constraint` | PyFluent inlet/outlet reports | `solver_gate` |
| `yplus_p95` | `mesh_constraint` | PyFluent wall y+ report | `mesh_yplus_gate` |
| `mesh_cell_count` | `run_control` | Fluent mesh summary | `mesh_gate` |
| `domain_gate_status` | `hard_constraint` | gearcase domain summary | `stationary_domain_gate` |
| `reference_validation_status` | `hard_constraint` | OpenProp/Wageningen-style comparison | `validation_gate` |

## First Proof Policy

Use Workbench/CAESES ACT to regenerate geometry for a small no-solve design table first. Do not run solver DOE/RSO until the installed branch passes geometry, domain, wall, mesh, signed-MRF, reporting, and validation gates.

Post-gearcase Workbench parameter proof, solver DOE, and RSO stay blocked until current-source evidence is fresh, the smooth nose shape gate passes, the intended profile-envelope gate passes, and gearcase_wall load accounting is separated.

The installed gearcase variables are intentionally present in the manifest but blocked until `|02_solid|gearcase_final` exists and passes the shape/domain gates.
