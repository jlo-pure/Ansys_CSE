# CAESES44 User TIP0.15 Smooth Nose-Cone GUI Runbook - 2026-05-30

Status: `SMOOTH_NOSECONE_GUI_RUNBOOK_READY_NOT_APPLIED`

## Purpose

This runbook converts the smooth outboard gearcase/nose-cone recipe into a CAESES 4.4 GUI sequence. It does not modify the live `.fdb`; it tells the user exactly what to create in CAESES so the existing object-path and ANSYS domain gates can verify the result.

The target is a separately exportable stationary fairing object:

- Preferred final object path: `|02_solid|gearcase_final`
- Required prop export object: `|02_solid|final`
- Required fairing STEP export: `gearcase_final.step`
- Required prop STEP export: `propeller_final.step`

## Industry-Standard Sanity Check

This is an outboard-system branch, not a prop-only open-water branch. A representative lower-unit/gearcase bullet belongs in the stationary domain and must not be included in shaft-torque integration. Propeller coefficients should still be based on rotating propeller walls only; `gearcase_wall` is a separate system drag/thrust report.

CAESES local help supports the implementation route:

- Parameters are created through `CAD > parameters > parameter` and can hold expressions.
- Scopes are folder-like project structure and can be created through `CAD > Scope`.
- Curves, surfaces, and BReps are native parametric CAD objects.
- BRep colors/custom names transfer through STEP/IGES as identifiers for automated meshing.

## Preconditions

1. Confirm CAESES is closed before any scripted edit of the same `.fdb`.
2. For this manual GUI pass, open `C:\caeses\propeller.fdb` directly in CAESES 4.4.
3. Keep the active prop settings:
   - `RADIUS = 190.5`
   - `NOB = 3`
   - `RADIUS_HUB_NORMALIZED = 0.3`
   - `TIP_PARAMETER = 0.15`
4. Pause model refresh while creating several objects if CAESES update time becomes slow, then re-enable it for visual verification.

## Step-By-Step GUI Build

1. In the CAD tree, select or expand `00_parameters`.
2. Create or confirm these parameters with `CAD > parameters > parameter`:

| Name | Value or expression |
|---|---|
| `GEARCASE_ENABLE` | `1` |
| `GEARCASE_BULLET_RADIUS` | `RADIUS * RADIUS_HUB_NORMALIZED` |
| `GEARCASE_NOSE_LENGTH` | `2.5 * GEARCASE_BULLET_RADIUS` |
| `GEARCASE_TIP_RADIUS` | `5` |
| `GEARCASE_BLEND_RADIUS` | `7.5` |

3. Create a new scope with `CAD > Scope`.
4. Rename the scope to `gearcase`.
5. Drag the new `gearcase` scope under `02_solid` so the expected path becomes `|02_solid|gearcase`.
6. Set `|02_solid|gearcase` as the active working scope if convenient.
7. Create a smooth 2D nose profile in the prop-axis plane using native CAESES curves.
8. Prefer an F-Spline or interpolation curve because the nose needs controlled smoothness, not a hard cone.
9. Name the profile `nose_profile`.
10. Build the profile so its hub-end radius is approximately `GEARCASE_BULLET_RADIUS`.
11. Build the upstream nose extension toward CAESES source `-Z`.
12. Give the nose a finite tip radius using `GEARCASE_TIP_RADIUS`; do not end in a mathematical point.
13. Create a surface from the profile with `CAD > surfaces > Surface of Revolution`.
14. Name the surface `nose_surface`.
15. Confirm the revolution axis is the prop axis used by the existing CAESES prop model.
16. Convert or add the revolved surface into a BRep operation chain.
17. Name the BRep or final fairing body `gearcase_solid`.
18. Add a smooth blend/fillet into the hub-region diameter using `GEARCASE_BLEND_RADIUS`.
19. Avoid an exposed flat upstream face normal to the flow.
20. Suppress or smoothly cap the central bore for this first outboard-system CFD branch unless through-hub exhaust flow is being explicitly modeled.
21. Assign a stable object color/custom name for the fairing so the exported STEP can recover `gearcase_wall`.
22. Create or expose the final fairing object as `gearcase_final`.
23. Confirm the object tree path is exactly one of these:
    - Preferred: `|02_solid|gearcase_final`
    - Acceptable if the probe is configured for it: `|02_solid|gearcase|gearcase_solid`
24. Keep `gearcase_final` separate from `|02_solid|final`; do not union it into the rotating propeller final object.
25. Re-enable model refresh and visually inspect the prop from upstream, downstream, and side views.

## Minimum Visual Acceptance

The CAESES model is ready for export probing only if all of these are true:

| Check | Pass condition |
|---|---|
| Nose direction | Fairing points toward CAESES `-Z`. |
| Nose smoothness | No mathematical point and no hard flat upstream disk. |
| Hub transition | Smooth transition into the hub-region body. |
| Object separation | `gearcase_final` is separately selectable from `|02_solid|final`. |
| Surface naming | Stationary fairing can be recovered as `gearcase_wall` downstream. |
| Prop integrity | Blades, tip, pitch, rake, and hub remain unchanged except for the new fairing branch. |

## Script Editor Readback

After the visual check passes, paste the readback/export block from:

`C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-nosecone-create-template.fsc`

The important final commands are:

```text
|02_solid|final.exportStep("propeller_final.step")
|02_solid|gearcase_final.exportStep("gearcase_final.step")
```

If `|02_solid|gearcase_final` does not resolve, stop and either rename/expose the object in CAESES or add its actual path to the object-path probe candidate list. Do not substitute `|02_solid|hub` or `|02_solid|final` as the stationary fairing.

## Verification After Manual Save

After the `.fdb` is saved and CAESES is closed, the automated verification sequence is:

1. Rerun `tools\invoke-caeses44-object-path-probe.ps1`.
2. Require `|02_solid|gearcase_final` or another dedicated fairing object to export as non-empty STEP.
3. Rerun `tools\invoke-caeses44-gearcase-domain-gate.ps1` with `StationaryOnly`.
4. Require the domain gate to keep the fairing in the stationary fluid region.
5. Require Fluent wall recovery to include `gearcase_wall`.
6. Run only a short signed MRF screen first; do not start DOE/RSO from this branch until separated prop and gearcase loads are proven.

## Stop Conditions

Stop and repair in CAESES before any ANSYS run if:

- `gearcase_final` cannot be selected or exported separately.
- The fairing intersects the rotating MRF cylinder in `StationaryOnly` mode.
- The object-path probe only exports `|02_solid|hub` or `|02_solid|final`.
- STEP import loses the `gearcase_wall` identity.
- The new fairing changes blade/hub pitch, rake, skew, or tip geometry unexpectedly.

## Next Gate

Once the manual CAESES edit is saved, the next Codex-owned action is a non-GUI object-path probe. If that passes, chain into the gearcase domain gate and wall-label recovery before any CFD solve.
