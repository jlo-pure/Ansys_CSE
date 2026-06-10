# CAESES44 Current Branch Nose-Cone GUI Runbook - 2026-05-31

Status: `CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_READY_WAITING_FOR_MANUAL_SAVE`

## Open

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Do not open `C:\caeses\propeller.fdb` for this branch.

## Decision

Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone as a separate stationary gearcase_final body that covers the flat hub face and center bore.

The existing hub remains propeller geometry. The manual CAESES edit adds the missing smooth upstream outboard-style nose/bullet as a separate stationary body.

## Required Identities

- Production object: `|02_solid|gearcase_final`
- Stationary wall identity: `gearcase_wall`
- Feature mode: persistent native CAESES BRep, not a transient diagnostic export

## Target Parameters

| Name | Value |
|---|---:|
| `GEARCASE_NOSE_LENGTH` | `142.875` |
| `GEARCASE_TIP_RADIUS` | `5.0` |
| `GEARCASE_BLEND_LENGTH` | `7.5` |

Preserve current propeller parameters:

| Name | Value |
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

## GUI Steps

1. Open the active current-branch sourceProject in CAESES 4.4.
2. Do not open C:\caeses\propeller.fdb; it is retained only as a stale sample-path warning.
3. Keep the existing propeller hub, blade, tip, pitch, rake, and skew geometry unchanged.
4. Create or reset GEARCASE_NOSE_LENGTH, GEARCASE_TIP_RADIUS, and GEARCASE_BLEND_LENGTH under 00_parameters.
5. Create a persistent GearcaseNoseConeBrep feature instance under 02_solid.
6. Expose the final BRep body as exactly |02_solid|gearcase_final.
7. Assign gearcase_wall identity/color/name to the stationary fairing body.
8. Verify the root disk covers the center bore and the shoulder covers the flat hub face.
9. Verify the upstream nose is finite-tip, smooth, and non-lumpy.
10. Save the same sourceProject, close CAESES, then run the guarded post-save pipeline.

## Visual Acceptance

- The root close disk covers the visible center bore.
- The short cylindrical shoulder stays near the 57.15 mm hub radius before the nose spline begins.
- The smooth nose points upstream and does not merge into |02_solid|final as a rotating prop wall.
- The final BRep is a persistent feature instance, not a transient Execute Definition result.
- gearcase_wall color/name is applied to the BRep patches/final body.

## Post-Save Gate

After saving and closing CAESES, run:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

Optional wait-then-run helper:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

## Industry Decision

Use CAESES 4.4 as geometry master and add the outboard-context fairing as a native, separately selectable, stationary gearcase_wall body. Keep prop-only KT/KQ/eta and shaft torque scoped to rotating propeller surfaces.
