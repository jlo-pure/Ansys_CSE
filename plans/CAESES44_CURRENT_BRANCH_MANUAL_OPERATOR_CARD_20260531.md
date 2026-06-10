# CAESES44 Current Branch Manual Operator Card - 2026-05-31

Status: `CURRENT_BRANCH_MANUAL_OPERATOR_CARD_READY_WAITING_FOR_CAESES_SAVE`

## Open

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Do not use `C:\caeses\propeller.fdb` for this branch.

## Required Result

- Object path: `|02_solid|gearcase_final`
- Wall identity: `gearcase_wall`
- Feature mode: persistent `GearcaseNoseConeBrep` instance
- Reporting: stationary installed gearcase load, separate from prop-only thrust/torque

## Hub Nose-Cone Decision

Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone as a separate stationary gearcase_final body that covers the flat hub face and center bore.

This means the existing prop hub stays part of the propeller branch. The missing outboard-context geometry is the smooth upstream nose/bullet that covers the flat hub face and center bore while remaining selectable as a stationary `gearcase_wall` body.

## Parameters

| Name | Value |
|---|---:|
| `GEARCASE_NOSE_LENGTH` | `142.875` |
| `GEARCASE_TIP_RADIUS` | `5.0` |
| `GEARCASE_BLEND_LENGTH` | `7.5` |
| `GEARCASE_BORE_PLUG_RADIUS` | `25.7175` |
| `GEARCASE_BORE_AFT_Z` | `50.8` |

Current topology blocker:

- Large unclassified rotating wall: `rotating_fluid-solid:1-stationary_fluid-solid_169`
- Wall area: `0.02473582168349564` m2
- Fraction of coefficient wall area: `0.18929697250403932`

Current prop baseline to preserve:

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

## Manual Checklist

1. Open the exact source project above in CAESES 4.4.
2. Create or reset GEARCASE_NOSE_LENGTH, GEARCASE_TIP_RADIUS, GEARCASE_BLEND_LENGTH, GEARCASE_BORE_PLUG_RADIUS, and GEARCASE_BORE_AFT_Z.
3. Create GearcaseNoseConeBrep as a persistent feature instance, not a transient Execute Definition result.
4. Expose the BRep as exactly |02_solid|gearcase_final.
5. Apply gearcase_wall to the stationary fairing body.
6. Visually confirm the root disk covers the flat hub face and the bore plug closes the central hole through the hub.
7. Save the same source project, close CAESES, then run the guarded post-save command.

## Acceptance Gates

| Gate | Requirement |
|---|---|
| Flat hub face / bore | Shape gate probes center-bore closure at `25.7175 mm` and root coverage at `51.435 mm`. |
| Object path | Post-save object-path probe must find the dedicated stationary `gearcase_final`, not `hub` or `final`. |
| Wall label | ANSYS/Fluent wall selection must preserve `gearcase_wall`. |
| Smooth nose profile | Shape gate must prove a finite-tip, non-lumpy, upstream fairing profile with no exposed flat hub face or bore bypass. |
| Downstream release | ACT, mesh, Fluent, DOE, and RSO stay blocked until fresh current-source geometry/domain evidence passes. |

## Visual Acceptance

- The root close disk covers the visible center bore.
- The short cylindrical shoulder stays near the 57.15 mm hub radius before the nose spline begins.
- The smooth nose points upstream and does not merge into |02_solid|final as a rotating prop wall.
- The final BRep is a persistent feature instance, not a transient Execute Definition result.
- gearcase_wall color/name is applied to the BRep patches/final body.

## Reference Files

- Create-function scaffold: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`
- Hub-bore GUI checklist: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md`
- Hub-bore repair operator: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json`
- Copy/paste aid: `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530.md`
- Inert commented FSC aid: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-preedit-application-aid.fsc`

## Optional Wait-Then-Run Command

This can be started while you are doing the CAESES edit. It waits for the source `.fdb` to become newer than the last blocked probe, waits for CAESES/PID to close, then runs the guarded post-save pipeline.

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

## Post-Save Command

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

## Industry Decision

The manual CAESES edit creates a separate stationary outboard nose-cone fairing. It is not a rotating hub cap and not a complete lower-unit/skeg model. Prop-only KT/KQ/eta and shaft torque stay scoped to rotating propeller walls; gearcase_wall loads are installed-system reports.
