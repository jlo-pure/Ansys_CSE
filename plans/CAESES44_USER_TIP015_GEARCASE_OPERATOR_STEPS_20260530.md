# CAESES44 User TIP0.15 Gearcase Operator Steps - 2026-05-30

Status: `OPERATOR_STEPS_READY_WAITING_FOR_MANUAL_CAESES_EDIT`

## Purpose

This is the short manual sequence for the current blocker: add a native CAESES 4.4 stationary outboard gearcase/nose-cone body and expose it as `|02_solid|gearcase_final`.

Use this file while CAESES is open. Use the longer GUI runbook only if one of these steps does not map cleanly in the UI.

## Preconditions

1. Open `C:\caeses\propeller.fdb` in CAESES 4.4.
2. Keep the current prop branch: `RADIUS = 190.5`, `RADIUS_HUB_NORMALIZED = 0.3`, `NOB = 3`, `TIP_PARAMETER = 0.15`.
3. Do not union the gearcase into `|02_solid|final`.
4. Do not use `|02_solid|hub` as the stationary fairing.

## Operator Sequence

1. Go to `Features > new definition`.
2. Name the definition `GearcaseNoseConeBrep`.
3. Add or confirm these global parameters in `00_parameters` before creating the feature instance:

| Parameter | Value | Purpose |
|---|---:|---|
| `GEARCASE_NOSE_LENGTH` | `142.875` | Future installed-branch DOE control for nose length. |
| `GEARCASE_TIP_RADIUS` | `5` | Finite upstream nose radius. |
| `GEARCASE_BLEND_LENGTH` | `7.5` | Hub/fairing transition length. |

4. Add these feature arguments:

| Argument | Type | Default | Required setting |
|---|---|---:|---|
| `hubRadius` | `FDouble` | `57.15` | Allow expression; instance expression should be `RADIUS * RADIUS_HUB_NORMALIZED`. |
| `noseLength` | `FDouble` | `142.875` | Allow expression; instance expression should be `GEARCASE_NOSE_LENGTH`. |
| `tipRadius` | `FDouble` | `5` | Allow expression; instance expression should be `GEARCASE_TIP_RADIUS`. |
| `blendLength` | `FDouble` | `7.5` | Allow expression; instance expression should be `GEARCASE_BLEND_LENGTH`. |
| `rootZ` | `FDouble` | `-63.5` | Allow expression if tying to the hub station. |
| `wallColor` | `FColor` | `gearcase_wall` | Required custom color/name for downstream named selection recovery. |

5. Open the Feature Definition `Create Function` tab.
6. Paste the full content from:

`C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`

7. Click `Evaluate`.
8. If Evaluate errors, stop and fix the feature definition before saving. Do not continue to ANSYS with a partial `nose_surface`.
9. Click `Apply` to store the feature definition.
10. Create a persistent feature instance from `GearcaseNoseConeBrep`.
11. Put the instance under `02_solid`.
12. Name or expose the final object as exactly:

`|02_solid|gearcase_final`

13. Set instance arguments:

| Argument | Value |
|---|---|
| `hubRadius` | `RADIUS * RADIUS_HUB_NORMALIZED` |
| `noseLength` | `GEARCASE_NOSE_LENGTH` |
| `tipRadius` | `GEARCASE_TIP_RADIUS` |
| `blendLength` | `GEARCASE_BLEND_LENGTH` |
| `rootZ` | `-63.5` |
| `wallColor` | custom named color `gearcase_wall` |

14. Update the model.
15. Confirm the fairing points upstream in CAESES `-Z`.
16. Confirm the fairing covers the hub-radius connection; it should not look like a skinny shaft bullet.
17. Confirm the root face covers the flat hub face and center bore as one smooth external fairing branch.
18. Confirm `gearcase_final` is selectable separately from `|02_solid|final`.
19. Save the same file: `C:\caeses\propeller.fdb`.
20. Close CAESES before asking Codex to probe.

## Acceptance Before Probe

| Check | Required result |
|---|---|
| Dedicated object path | `|02_solid|gearcase_final` exists or a nested fallback path exists. |
| Geometry type | BRep/solid body, not a surface-only `nose_surface`. |
| Wall identity | `gearcase_wall` color/name is assigned. |
| Stationary branch | Separate from rotating `|02_solid|final`. |
| Hub coverage | Radius reaches at least `51.435 mm` by shape gate target. |
| Root face / bore coverage | The large root end reaches at least `51.435 mm`; no skinny centerline bullet or open bore path. |
| File state | `C:\caeses\propeller.fdb` timestamp is newer than `2026-05-27T04:39:12Z`. |

## Codex Probe After Save

After CAESES is saved and closed, the guarded command is:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 `
  -RunId caeses44_user_tip015_gearcase_after_manual_save_001 `
  -RunProbe `
  -PassThru
```

Only run `-RunDomainGate` after the shape gate reports `SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE`.

## Industry-Standard Sanity Check

For the installed outboard branch, this body is a stationary lower-unit/gearcase fairing. It should be reported as `gearcase_wall` and excluded from rotating shaft torque. Propeller coefficients remain based on rotating propeller walls; gearcase force is a separate system-load report.
