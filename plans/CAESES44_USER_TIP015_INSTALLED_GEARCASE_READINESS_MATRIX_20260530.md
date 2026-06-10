# CAESES44 User TIP0.15 Installed Gearcase Readiness Matrix - Current Branch

Status: `INSTALLED_GEARCASE_READINESS_BLOCKED_WAITING_FOR_DEDICATED_GEARCASE_FINAL`

## Current Blocker

No current evidence proves a dedicated stationary |02_solid|gearcase_final export.

## Source Authority

- Active source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open for this branch: `C:\caeses\propeller.fdb`
- Current status gate: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_STATUS_LATEST.json`
- Required wall identity: `gearcase_wall`
- Current-source evidence fresh: `False`
- Shape evidence pass: `False`
- Smooth nose radius profile: `False`
- Intended profile envelope match: `False`
- Gearcase separated for load accounting: `False`
- Latest post-save source matches current branch: `True`
- Latest post-save timestamp newer than blocked probe: `False`
- Post-save probe actually ran: `False`
- First-CFD bore policy: close/cover the center bore; no open water bypass unless modeled explicitly.

## Next Executable Action

After CAESES is saved and closed with a dedicated `|02_solid|gearcase_final`, run:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

## Readiness Gates

| Gate | Status | Evidence | Next Action |
|---|---|---|---|
| `manual_caeses_geometry` | `blocked_waiting_for_saved_fdb` | `CURRENT_BRANCH_GEARCASE_OPERATOR_READY_WAITING_FOR_MANUAL_CAESES_EDIT` | Create/save/close a dedicated \|02_solid\|gearcase_final body in C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb. |
| `stale_base_fdb` | `do_not_open_for_current_branch` | `C:\\caeses\\propeller.fdb` | Do not open C:\\caeses\\propeller.fdb for this branch. |
| `object_path_export` | `blocked_no_dedicated_gearcase_final` | `GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE` | C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru |
| `current_source_evidence` | `not_fresh_current_source` | `sourceMatchesCurrent=True; postsaveLastWriteUtc=2026-05-30T06:52:00.1368947Z; timestampNewer=False; probeActuallyRan=False` | Do not promote geometry/domain/ACT/mesh readiness from stale post-save artifacts. |
| `shape_acceptance` | `blocked_until_dedicated_step_exists` | `SHAPE_GATE_BLOCKED_NO_DEDICATED_GEARCASE_EXPORT` | Run shape gate only after object-path probe exports gearcase_final STEP/SAT. |
| `smooth_nose_radius_profile` | `blocked_until_shape_gate_pass` | `smoothNoseRadiusProfile=False; maxReverseGrowthMm=None; maxAdjacentDropMm=None` | Do not release ACT, mesh, Fluent, DOE, or RSO until the saved gearcase nose has a smooth radius profile. |
| `intended_profile_envelope` | `blocked_until_shape_gate_pass` | `radiusProfileMatchesIntendedEnvelope=False; maxAbsErrorMm=None; targetMaxErrorMm=None` | Do not release ACT, mesh, Fluent, DOE, or RSO until the saved gearcase nose matches the intended outboard nose-cone envelope. |
| `bore_no_bypass_policy` | `blocked_until_dedicated_gearcase_final` | `closed_or_covered_for_water_only_branch` | For the first water-only CFD branch, reject a hub-center bore that remains an open water bypass. |
| `hub_face_and_center_bore_coverage` | `blocked_until_shape_gate_pass` | `shapeEvidencePass=False; hubBoreProbeRadiusMm=25.7175` | Reject geometry that leaves the flat hub face or center bore exposed to bypass flow. |
| `stationary_domain` | `static_ready_not_run` | `GEARCASE_DOMAIN_PIPELINE_STATIC_READY` | C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru |
| `separated_gearcase_load_accounting` | `blocked_until_domain_gate_pass` | `gearcaseSeparatedForLoadAccounting=False` | Keep gearcase_wall out of prop-only KT/KQ/eta and shaft-torque reports before optimization release. |
| `ansys_act_bridge` | `installed_ready_gearcase_blocked` | `ACT_BRIDGE_READY_GEARCASE_BLOCKED` | Refresh ACT/SAT bridge only after gearcase_final exists and named identifiers are stable. |
| `fluent_wall_mesh_yplus` | `blocked_no_domain_mesh` | `No accepted installed gearcase domain/mesh exists.` | Recover separate prop wall and gearcase_wall zones, then prove mesh quality and y+. |
| `signed_mrf_convergence` | `blocked_no_installed_mesh` | `INSTALLED_MRF_REPORTING_BLOCKED_MISSING_SUMMARY` | Run short signed MRF screen, then convergence continuation only after wall/mesh gates pass. |
| `installed_load_accounting` | `implemented_waiting_for_installed_summary` | `INSTALLED_LOAD_ACCOUNTING_CONTRACT_IMPLEMENTED_WAITING_FOR_GEARCASE_MESH` | Use prop-only KT/KQ/eta0 and separately report gearcase_wall/full-system axial force. |
| `installed_mrf_reporting` | `blocked_missing_pyfluent_summary` | `INSTALLED_MRF_REPORTING_BLOCKED_MISSING_SUMMARY` | Run reporting gate on the first installed-gearcase PyFluent summary. |
| `reference_validation` | `blocked_no_valid_installed_solution` | `No validated installed outboard solution exists.` | Compare against OpenProp/Wageningen-style reference trends and real operating point checks after convergence. |
| `doe_rso` | `blocked` | `regression=pass` | Start DOE/RSO only after geometry, domain, wall, mesh, signed-MRF, reporting, and validation gates pass. |

## Industry-Standard Sanity Check

The outboard nose cone should be modeled as a smooth stationary gearcase_wall body, not a rotating hub cap. The first water-only installed branch should close or cover the hub-center bore so it cannot become an artificial bypass. Propeller KT, KQ, eta0, and shaft torque stay scoped to rotating propeller walls; gearcase_wall is an installed-system force contribution.

This means the smooth nose cone is valid for the installed-outboard branch only if it matches the intended profile envelope, remains a separate stationary body with stable `gearcase_wall` identity, and does not leave an unmodeled center-bore water bypass. It should not be merged into `|02_solid|final` or counted in shaft torque.
