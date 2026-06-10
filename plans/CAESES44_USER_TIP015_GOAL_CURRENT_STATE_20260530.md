# CAESES44 TIP0.15 Goal Current State - Current Branch Refresh

Status: `GOAL_CURRENT_STATE_CURRENT_BRANCH_BLOCKED_HUB_BORE_TOPOLOGY`

## Current Source State

- Active source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open for this branch: `C:\caeses\propeller.fdb`
- Last blocked-probe UTC: `2026-05-30T06:52:00.1368947Z`
- Latest preflight UTC: `2026-05-30T06:51:57.5865562Z`
- Source changed since blocked probe: `False`
- Latest post-save source matches current branch: `True`
- Latest post-save timestamp newer than blocked probe: `True`
- Post-save probe actually ran: `True`
- Current-source evidence fresh: `True`
- Shape evidence pass: `True`
- Smooth nose radius profile: `True`
- Intended profile envelope match: `True`
- Gearcase separated for load accounting: `True`
- CAESES process count: `0`
- PID exists: `False`
- Geometry status: `POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION`
- Handoff status: `GEARCASE_HANDOFF_DOMAIN_GATE_PASS`

## Required Manual Edit

- Preferred object path: `|02_solid|gearcase_final`
- Accepted fallback object paths: `|02_solid|gearcase|gearcase_final, |02_solid|gearcase_solid, |02_solid|gearcase|gearcase_solid`
- Rejected production objects: `|02_solid|hub, |02_solid|final`
- Required wall identity: `gearcase_wall`
- Current branch operator sheet: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json`
- Create-function scaffold: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`
- Nose-cone decision: `Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone as a separate stationary gearcase_final body that covers the flat hub face and center bore.`

## Nose-Cone Geometry Spec

- Status: `CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE`
- Spec: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json`
- Model fidelity: `axisymmetric_outboard_nose_cap`
- Required object: `|02_solid|gearcase_final`
- Required wall: `gearcase_wall`
- Bore policy: `closed_or_covered_for_water_only_branch`
- Nose length target: `142.875` mm
- Nose tip radius target: `5.0` mm
- Max radius-profile reverse growth: `6.858` mm
- Max adjacent radius-profile drop: `40.004999999999995` mm

## First CFD Operator Card

- Status: `CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS`
- Card: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json`
- Operating point: `outboard_15x23_29mph_1520rpm`
- Prop rpm: `1520`
- Advance speed: `29` mph
- CPU rule: `min(12, max(1, floor(element_count / 60000)))`

Current branch prop parameters to preserve:

| Parameter | Value |
|---|---:|
| `RADIUS` | `190.5` |
| `RADIUS_HUB_NORMALIZED` | `0.3` |
| `NOB` | `3` |
| `TIP_PARAMETER` | `0.15` |
| `TIP_SMOOTHING` | `0.15` |
| `PITCH_DELTA` | `0.47855286751601` |
| `SKEW_TIP` | `0.30` |
| `RAKE_TIP` | `0.15` |
| `CHORD_AT_HUB` | `0.32` |
| `CAMBER_VALUE` | `0.03` |

## Next Commands

After CAESES is saved and closed with the hub-bore/internal wall repaired and `|02_solid|gearcase_final` preserved:

```powershell
C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md
```

Only after the shape gate passes:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru
```

## Gate Summary

| Row | Name | Status |
|---|---|---|
| `evidence` | `current_branch_status` | `CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY` |
| `source` | `current_branch_fdb` | `blocked_hub_bore_topology_repair` |
| `source_warning` | `C:\caeses\propeller.fdb` | `do_not_open_for_this_branch` |
| `manual_edit` | `|02_solid|gearcase_final` | `repair_required_hub_bore_topology` |
| `preflight` | `current_source_evidence` | `fresh_current_source` |
| `manual_edit` | `gearcase_wall` | `required_wall_identity` |
| `geometry_spec` | `smooth_outboard_nose_cone` | `CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE` |
| `shape_proof` | `smooth_nose_radius_profile` | `pass` |
| `shape_proof` | `intended_profile_envelope` | `pass` |
| `domain_proof` | `separated_gearcase_load_accounting` | `pass` |
| `gate` | `shape_acceptance` | `blocked_until_dedicated_export` |
| `gate` | `act_no_solve_dp_table` | `pass` |
| `gate` | `solver_doe_rso` | `blocked` |
| `first_cfd` | `first_installed_mrf_operator_card` | `CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS` |
| `validation` | `regression` | `fail_or_missing` |

## Industry Decision

Use CAESES 4.4 as geometry master. The smooth outboard nose cone must be a dedicated stationary gearcase_wall object, preferably |02_solid|gearcase_final, and must stay out of rotating shaft torque and propeller-only KT/KQ/eta reports. Treat the first installed branch as an axisymmetric outboard nose-cap approximation, not a full lower-unit/skeg/exhaust model. Refresh the installed ANSYS-to-CAESES ACT bridge only after that object and the separated wall/domain identity are proven.

Solver DOE/RSO remains blocked until geometry, object-path export, shape, stationary-domain, wall-label, mesh/y+, signed-MRF convergence, separated-reporting, and reference validation gates all pass.
