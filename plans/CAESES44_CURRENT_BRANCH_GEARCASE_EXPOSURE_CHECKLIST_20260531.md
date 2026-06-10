# CAESES44 Current Branch Gearcase Exposure Checklist - 2026-05-31

Status: `CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_READY_WAITING_FOR_MANUAL_SAVE`

## Source

- Open: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open for this branch: `C:\caeses\propeller.fdb`

## Purpose

This is the focused CAESES 4.4 checklist for exposing the finished smooth outboard nose/bullet as a separate object ANSYS can import and classify.

## Required Identities

- Production object: `|02_solid|gearcase_final`
- Propeller object remains: `|02_solid|final`
- Stationary wall identity: `gearcase_wall`

## Minimal Exposure Path

1. Open the active current-branch sourceProject in CAESES 4.4.
2. If the smooth fairing already exists, select that body instead of rebuilding it.
3. Confirm the selected body is not |02_solid|hub and not |02_solid|final.
4. Expose, reference, or copy the final fairing output so it resolves as |02_solid|gearcase_final.
5. Set the final fairing custom name/color/identity intended for gearcase_wall recovery.
6. Confirm |02_solid|final remains the rotating propeller only.
7. Save the same active sourceProject, close CAESES, then run the guarded post-save pipeline.

## Preserve

- `RADIUS` = `190.5`
- `RADIUS_HUB_NORMALIZED` = `0.3`
- `NOB` = `3`
- `TIP_PARAMETER` = `0.15`
- `TIP_SMOOTHING` = `0.15`
- `PITCH_DELTA` = `0.47855286751601`
- `SKEW_TIP` = `0.30`
- `RAKE_TIP` = `0.15`
- `CHORD_AT_HUB` = `0.32`
- `CAMBER_VALUE` = `0.03`

## Immediate Readback Commands

```text
|02_solid|gearcase_final.getTypeName()
|02_solid|gearcase_final.exportStep("gearcase_final.step")
|02_solid|gearcase_final.exportSat("gearcase_final.sat")
|02_solid|final.exportStep("propeller_final.step")
|02_solid|final.exportSat("propeller_final.sat")
```

## Reject

- Do not use |02_solid|hub as the stationary gearcase fairing.
- Do not use |02_solid|final as the stationary gearcase fairing.
- Do not union gearcase_final into |02_solid|final.
- Do not leave the flat hub face or center bore as an accidental open-water bypass.
- Do not refresh Workbench ACT, mesh, Fluent, DOE, or RSO until the current-source post-save gates pass.

## Acceptance Gates

- sourceProject is the active current-branch .fdb and is newer than the blocked probe timestamp
- object-path probe exports a non-empty dedicated gearcase_final STEP/SAT
- shape gate proves a solid smooth nose profile, hub-face coverage, and center-bore closure
- stationary-domain gate and Fluent wall recovery preserve gearcase_wall
- gearcase_wall is excluded from prop-only KT/KQ/eta and shaft torque

## Post-Save Command

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

## Industry Decision

For the installed outboard branch, expose the smooth nose cone as a separate stationary gearcase_wall body. Do not treat a rotating hub cap, the hub scope, or the full propeller final object as the stationary fairing.
