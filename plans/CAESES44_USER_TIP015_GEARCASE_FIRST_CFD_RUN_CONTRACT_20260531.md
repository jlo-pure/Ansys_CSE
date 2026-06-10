# CAESES44 TIP0.15 Gearcase First CFD Run Contract - 2026-05-31

Status: `GEARCASE_FIRST_CFD_RUN_CONTRACT_READY_WAITING_FOR_ACCEPTED_GEOMETRY`

## Decision

A smooth outboard-style nose cone is the right geometry direction, but it must be modeled as a separate stationary gearcase_wall body. For the first water-only CFD branch this is an axisymmetric gearcase-emulating nose cap, not a full lower-unit/skeg, and the center bore must be covered/closed so it cannot create an artificial water bypass. Prop-only KT/KQ/eta and shaft torque remain scoped to the rotating propeller walls; the gearcase is reported separately as an installed-system contribution.

The hub can keep its flat-face/outboard-style geometry for the propeller body, but the upstream fairing/nose cone must be a dedicated stationary BRep/solid exported as `gearcase_wall`. This prevents the fairing from contaminating propeller shaft torque while still letting the installed-system force be reported.

## Model Fidelity

Fidelity class: `axisymmetric_outboard_nose_cap`.

This first CFD branch is a smooth axisymmetric outboard gearcase-emulating nose cap at the propeller hub. It is not yet a complete lower-unit/skeg, anti-ventilation-plate, exhaust-flow, or shaft-leakage model.

## CPU Rule

`cores = min(12, max(1, floor(element_count / 60000)))`

Example: `633923 / 60000 = 10.565`, so use `10` cores.

## Required Geometry

- CAESES source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open for this branch: `C:\caeses\propeller.fdb`
- Current-source evidence fresh: `False`
- Shape evidence pass: `False`
- Smooth nose radius profile: `False`
- Intended profile envelope match: `False`
- Gearcase separated for load accounting: `False`
- Latest post-save source matches current branch: `True`
- Latest post-save timestamp newer than blocked probe: `False`
- Post-save probe actually ran: `False`
- Gearcase object path: `|02_solid|gearcase_final`
- Required wall identity: `gearcase_wall`
- Model fidelity: `axisymmetric_outboard_nose_cap`; not a complete lower-unit/skeg model.
- First-CFD bore policy: close or cover the hub-center bore; no open water bypass unless exhaust/shaft leakage is explicitly modeled.
- Gearcase body scale: radial envelope at least `0.90 * hubRadius` for the baseline installed branch.
- Prop-only load policy: KT/KQ/eta and shaft torque exclude `gearcase_wall`.

## Execution Sequence

| Gate | Status | Next Action |
|---|---|---|
| `axisymmetric_outboard_nose_cap` | `required_for_first_cfd` | Model a smooth axisymmetric nose cap/bullet first; do not claim a full lower-unit/skeg simulation yet. |
| `manual_caeses_save` | `blocked_waiting_for_user_save` | Save and close CAESES only after a dedicated \|02_solid\|gearcase_final solid exists with gearcase_wall identity. |
| `stale_base_fdb` | `do_not_open_for_current_branch` | Do not open C:\caeses\propeller.fdb for this branch. |
| `postsave_autogate` | `CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE` | C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru |
| `current_source_evidence` | `blocked_until_current_postsave_probe` | Accept downstream geometry only when the latest post-save artifact matches the active .fdb, is newer than the blocked probe, and proves the probe actually ran. |
| `accepted_gearcase_domain` | `blocked_until_postsave_autogate_passes` | Promote only a domain summary with propeller walls and stationary gearcase_wall labels recovered. |
| `smooth_nose_radius_profile` | `blocked_until_shape_gate_pass` | Require smoothNoseRadiusProfile from the accepted current-branch shape gate before meshing. |
| `intended_profile_envelope` | `blocked_until_shape_gate_pass` | Require radiusProfileMatchesIntendedEnvelope from the accepted current-branch shape gate before meshing. |
| `bore_no_bypass_gate` | `blocked_until_shape_and_domain_pass` | Reject the installed geometry if the hub-center bore is an open water bypass in the first water-only CFD branch. |
| `separated_gearcase_load_accounting` | `blocked_until_domain_gate_pass` | Require gearcase_wall to be separated from prop coefficient and shaft-torque reports before optimization. |
| `mesh_wall_label_gate` | `blocked_until_accepted_domain` | Run the current-branch mesh/Fluent preflight gate, then generate the installed mesh from the accepted domain and reject missing or merged prop/gearcase wall labels. |
| `mesh_quality_yplus_gate` | `blocked_until_mesh_exists` | Require no negative volumes, valid boundary-layer/wall-treatment evidence, and y+ reporting before reading loads. |
| `first_signed_mrf_smoke` | `blocked_until_mesh_quality_yplus_passes` | Run a guarded installed MRF smoke with gearcase wall tokens enabled, signed coefficients, and load monitors recorded. |
| `convergence_gate` | `blocked_until_first_smoke_runs` | Continue the same case until thrust, torque, residuals, and mass imbalance are flat enough to read KT/KQ/eta. |
| `installed_reporting_gate` | `INSTALLED_MRF_REPORTING_BLOCKED_MISSING_SUMMARY` | C:\AI_projects\Ansys_CSE\tools\build-caeses44-installed-gearcase-mrf-reporting-gate.py --mrf-summary <summary.json> |
| `reference_validation_gate` | `blocked_until_converged_mrf_and_reporting_pass` | Compare the converged 15x23P installed/open-water branch against a plausible reference band before DOE/RSO. |
| `doe_rso_release` | `blocked` | Release only tight first-proof CAESES parameters after geometry, domain, mesh, y+, signed MRF, reporting, and validation gates pass. |

## Rejection Rules

- Reject an unchanged `.fdb` before launching CAESES.
- Reject stale geometry evidence unless the post-save artifact matches the active `.fdb`, is newer than the blocked probe, and proves the probe actually ran.
- Reject surface-only or diagnostic exports; `gearcase_final` must import as a real solid/body.
- Reject an open through-hub water bypass for the first water-only installed branch.
- Reject a saved gearcase nose that lacks `smoothNoseRadiusProfile` proof.
- Reject a saved gearcase nose that lacks `radiusProfileMatchesIntendedEnvelope` proof.
- Reject optimization release unless `gearcase_wall` is separated from prop-only KT/KQ/eta and shaft torque.
- Reject PyFluent launch unless the current-branch mesh/Fluent preflight gate passes the requested stage.
- Reject any mesh where `gearcase_wall` is merged into rotating propeller wall sets.
- Reject 25-iteration startup loads as physics evidence; read KT/KQ/eta only after load monitors flatten.
- Keep solver DOE/RSO blocked until geometry, domain, wall-label, mesh/y+, signed-MRF, separated-reporting, and validation gates pass.

## Command Anchor

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```
