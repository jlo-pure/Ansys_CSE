# CAESES44 TIP0.15 Gearcase Pre-Edit Package - 2026-05-30

Status: `GEARCASE_PREEDIT_PACKAGE_READY_WAITING_FOR_MANUAL_SAVE`

## Purpose

This package turns the manual CAESES nose-cone edit into optimization-ready native parameter requirements.
The feature can still be created manually, but these global parameters should exist before saving so the installed branch can later be driven from Workbench/DesignXplorer/optiSLang.

## Source Authority

- Active source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open for this branch: `C:\caeses\propeller.fdb`
- Guard timestamp: `2026-05-30T06:52:00.1368947Z`
- Current branch operator: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json`

## Required Global Parameters

| Name | CAESES Path | Baseline |
|---|---|---:|
| `GEARCASE_NOSE_LENGTH` | `|00_parameters|GEARCASE_NOSE_LENGTH` | `142.875` |
| `GEARCASE_TIP_RADIUS` | `|00_parameters|GEARCASE_TIP_RADIUS` | `5.0` |
| `GEARCASE_BLEND_LENGTH` | `|00_parameters|GEARCASE_BLEND_LENGTH` | `7.5` |

## Feature Argument Bindings

| Argument | Expression | Gate |
|---|---|---|
| `hubRadius` | `RADIUS * RADIUS_HUB_NORMALIZED` | `shape_acceptance` |
| `noseLength` | `GEARCASE_NOSE_LENGTH` | `future_installed_doe` |
| `tipRadius` | `GEARCASE_TIP_RADIUS` | `future_installed_doe` |
| `blendLength` | `GEARCASE_BLEND_LENGTH` | `future_installed_doe` |
| `rootZ` | `-63.5` | `shape_acceptance` |
| `wallColor` | `gearcase_wall` | `wall_label_gate` |

## Shape Requirements

| Requirement | Baseline | Gate |
|---|---|---|
| `outboard_gearcase_emulation` | `stationary smooth upstream fairing` | `installed_outboard_geometry` |
| `flat_hub_face_and_bore_coverage` | `>= 51.435 mm radial envelope` | `shape_acceptance` |
| `first_cfd_bore_flow_path_policy` | `closed/covered upstream bore` | `water_only_cfd_assumption` |
| `minimum_lower_unit_body_radius` | `>= 0.90 * hubRadius` | `shape_acceptance` |
| `smooth_finite_nose` | `GEARCASE_TIP_RADIUS = 5.0` | `mesh_readiness` |
| `smooth_gap_free_hub_blend` | `GEARCASE_BLEND_LENGTH = 7.5` | `shape_acceptance` |
| `separate_stationary_appendage` | `gearcase_wall` | `load_accounting` |

## Bore Policy For First CFD

The center hub hole should be closed or covered by the stationary fairing for the first water-only installed branch. Leave a through-hub bore open only when exhaust flow or shaft leakage is explicitly modeled as a separate installed-system feature.


## Object Policy

- Preferred production object: `|02_solid|gearcase_final`.
- Rejected production fairing objects: `|02_solid|hub`, `|02_solid|final`.
- Required wall identity: `gearcase_wall`.
- The source `.fdb` must be newer than `2026-05-30T06:52:00.1368947Z` before running the probe.

## Standard Basis

- ITTC open-water practice supports a streamlined upstream cap/fairing, smooth hub connection, recorded cap geometry, and separate appendage force accounting.
- Kongsberg open-water practice describes a non-rotating smooth transition between the upstream shaft and propeller hub, matching the stationary `gearcase_wall` split.
- Fluent MRF setup keeps rotating propeller walls and stationary installed appendage walls separated before torque/thrust reporting.

## Post-Save Probe

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

## Industry Decision

Create the smooth outboard nose cone as a native CAESES stationary BRep/solid with global gearcase parameters. Keep gearcase_wall separate from rotating propeller walls, shaft torque, and prop-only KT/KQ/eta.
