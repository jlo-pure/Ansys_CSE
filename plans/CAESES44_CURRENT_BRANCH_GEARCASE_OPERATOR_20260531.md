# CAESES44 Current Branch Gearcase Operator - 2026-05-31

Status: `CURRENT_BRANCH_GEARCASE_OPERATOR_READY_WAITING_FOR_MANUAL_CAESES_EDIT`

## Open This File

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Do not open `C:\caeses\propeller.fdb` for this branch. That older sample/base file is not the current tip014/smooth020 branch.

Use this current branch in place. Do not create another branch folder for this edit unless you intentionally make a manual backup first.

## Nose-Cone Decision

Yes: the hub can remain the propeller hub, and the missing installed geometry is a smooth outboard-style nose cone/gearcase fairing. Model it as a separate stationary `gearcase_final` body with `gearcase_wall`, not as part of the rotating propeller wall set.

Model fidelity: `axisymmetric_outboard_nose_cap`. This first branch is an axisymmetric nose cap/bullet at the hub; it is not yet a complete lower-unit/skeg, anti-ventilation-plate, exhaust-flow, or shaft-leakage model.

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

## Evidence

- Latest detached probe: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_user_tip014_smooth020_final_probe_detached_20260531_002\object_path_probe_summary.json`
- Probe completed: `True`
- Probe duration: `7.85 s`
- Dedicated gearcase object found: `False`
- Current autogate status: `POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE`
- Current handoff status: `GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE`
- Diagnostic `|02_solid|final` STEP bytes: `4268553`

The current file still has `RAKE_TIP`, `TIP_SMOOTHING`, blade, hub, tip, and full-prop objects, but no dedicated `gearcase_final` or `gearcase` object. `|02_solid|final` is diagnostic only.

## CAESES Edit Steps

1. Open the file above in CAESES 4.4.
2. Keep editing that same file.
3. Create or confirm these global parameters under `00_parameters`:

| Parameter | Value |
|---|---:|
| `GEARCASE_NOSE_LENGTH` | `142.875` |
| `GEARCASE_TIP_RADIUS` | `5.0` |
| `GEARCASE_BLEND_LENGTH` | `7.5` |
| `GEARCASE_BULLET_RADIUS` | `57.15` derived from `RADIUS * RADIUS_HUB_NORMALIZED` |

4. Create Feature Definition `GearcaseNoseConeBrep`.
5. Paste the create-function scaffold from `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`.
6. Instantiate it under `02_solid` and expose the final BRep as exactly `|02_solid|gearcase_final`.
7. Use **Create Feature** so the instance is persistent; do not use transient **Execute Definition** for the production object.
8. In the Feature Definition Attributes tab, keep `gearcase_final` accessible and set `gearcase_final` as the type provider when available.
9. Assign the custom wall color/name `gearcase_wall` to the BRep patches/final body.
10. Confirm the fairing points upstream, covers the flat hub face and center bore, and stays separate from `|02_solid|final`.
11. Save the same `.fdb`.
12. Close CAESES before asking Codex to probe.

## Feature Exposure Checklist

| Item | Required setting | Why it matters |
|---|---|---|
| Instance mode | `persistent feature instance` | Workbench/CAESES design points must regenerate the fairing. |
| Accessible attribute | `gearcase_final` | Object-path probes and export scopes must find the BRep. |
| Type provider | `gearcase_final` | The object tree should expose the BRep body, not just a wrapper feature. |
| Export path | `exportSat` scope for Workbench, STEP diagnostic for PyFluent | CAESES help says SAT preserves colors as named selections for ACT. |

## Feature Scaffold Geometry Audit

Scaffold source: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`

| Mechanism | Status | Why it matters |
|---|---|---|
| Root close disk | `PASS` | Revolves `root_close` into `root_cap_surface` so the center bore is covered. |
| Hub-radius shoulder | `PASS` | Revolves `root_cyl` into `root_cyl_surface` so the flat hub face is not left exposed. |
| Four-patch BRep solid | `PASS` | Builds `gearcase_final` from root cap, shoulder, nose, and tip cap patches. |
| `gearcase_wall` color | `PASS` | Preserves named wall identity for ANSYS/Fluent separated reporting. |

## Post-Save Probe

Preferred command after CAESES is saved and closed:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

Underlying handoff command, retained for audit/debug:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_20260531_001 -RunProbe -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru
```

Only after the shape gate passes:

Preferred command:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru
```

Underlying handoff command, retained for audit/debug:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_domain_20260531_001 -RunProbe -RunDomainGate -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru
```

## Industry-Standard Sanity Check

A smooth outboard-style nose cone is appropriate only as a separate stationary gearcase_wall body. Prop-only KT/KQ/eta and shaft torque must remain on rotating propeller walls; gearcase force is an installed-system load report. Do not promote solver DOE/RSO until the object-path, shape, stationary-domain, wall-label, mesh/y+, signed-MRF convergence, separated-reporting, and validation gates pass.

External check: Marine Propulsors 2019 MB1-2 documents the same general strategy we are following for the prop portion: CAESES parametric variables including rake/skew/camber, rotating/stationary CFD domains, rotating blade/hub walls, and KT/KQ/eta reporting from thrust and torque. Our outboard nose cone is therefore treated as an installed stationary fairing with separate `gearcase_wall` loads rather than part of prop-only shaft torque.

Reference: https://www.marinepropulsors.com/proceedings/2019/MB1-2.pdf
