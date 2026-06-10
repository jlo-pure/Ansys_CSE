# CAESES44 User TIP0.15 Gearcase Final GUI Exposure Checklist - 2026-05-30

Status: `GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_READY_NOT_APPLIED`

## Purpose

This is the focused CAESES 4.4 GUI checklist for the current blocker: create or expose one smooth outboard-style stationary nose-cone/gearcase body that ANSYS can import separately from the rotating propeller.

The target object path is:

`|02_solid|gearcase_final`

The propeller object remains:

`|02_solid|final`

## Industry-Standard Sanity Check

For an outboard-condition CFD branch, the smooth nose cone represents the lower-unit/gearcase bullet in front of the propeller hub. It is stationary relative to the water and should be reported as `gearcase_wall`, not included in shaft torque. The rotating propeller coefficients stay based on prop blades and rotating prop hub surfaces only.

This is different from a prop-only open-water branch. A prop-only branch may use a rounded rotating hub cap or exclude non-propulsive flat hub faces from the coefficient report, but a gearcase-emulation branch should use a separate stationary body.

## Geometry Intent

The current hub has a flat face and central bore. For the first outboard-system branch, do not leave that flat axial disk exposed to the incoming flow. Add a smooth finite-radius bullet/nose upstream of the hub-region diameter and keep it separate from the rotating propeller final object.

Minimum intended shape:

- Bullet/nose radius approximately equals the existing hub-region radius.
- Nose points upstream in CAESES `-Z`.
- Nose tip has a finite radius, not a mathematical point.
- Nose blends smoothly into the hub/gearcase region.
- Central bore is either smoothly capped/hidden from the external flow, or explicitly modeled later as a through-hub exhaust branch. Do not mix those branches.

## Parameter Targets

Use the existing propeller scale:

| Parameter | Expression or value | Purpose |
|---|---|---|
| `GEARCASE_ENABLE` | `1` | Toggle the outboard fairing branch. |
| `GEARCASE_BULLET_RADIUS` | `RADIUS * RADIUS_HUB_NORMALIZED` | Match the 4.5 inch hub diameter branch. |
| `GEARCASE_NOSE_LENGTH` | `2.5 * GEARCASE_BULLET_RADIUS` | Conservative smooth bullet length. |
| `GEARCASE_TIP_RADIUS` | `5` | Avoid a singular cone tip. |
| `GEARCASE_BLEND_RADIUS` | `7.5` | Smooth hub/gearcase transition. |

For the current `RADIUS = 190.5 mm` and `RADIUS_HUB_NORMALIZED = 0.3`, the bullet radius target is `57.15 mm`.

## CAESES Object Tree Target

Create or expose the branch so the tree has this minimum structure:

```text
|02_solid|gearcase
|02_solid|gearcase|nose_profile
|02_solid|gearcase|nose_surface
|02_solid|gearcase|gearcase_solid
|02_solid|gearcase_final
```

`|02_solid|gearcase_final` can be a reference, copy, or final BRep output from the `gearcase` scope, but it must be separately selectable and exportable. Do not make it a child-only object that the batch object-path probe cannot resolve.

## Shortest Path If The Fairing Already Exists

If you already made the smooth nose/gearcase body in CAESES, do not rebuild it. Just expose the final object:

1. Select the finished smooth fairing body in the object tree.
2. Confirm it is not `|02_solid|hub` and not `|02_solid|final`.
3. Move, reference, or copy the final output so it resolves as `|02_solid|gearcase_final`.
4. Give the body a stable custom name or color intended for `gearcase_wall`.
5. Confirm `|02_solid|final` is still the rotating propeller only.
6. Save `C:\caeses\propeller.fdb`.
7. Close CAESES before the Codex post-save probe.

## Compact Click Path

Use this when building the fairing in the GUI from the current flat hub branch:

1. Open `C:\caeses\propeller.fdb`.
2. In `00_parameters`, add/confirm `GEARCASE_ENABLE`, `GEARCASE_BULLET_RADIUS`, `GEARCASE_NOSE_LENGTH`, `GEARCASE_TIP_RADIUS`, and `GEARCASE_BLEND_RADIUS`.
3. In `02_solid`, create a scope named `gearcase`.
4. In `gearcase`, create `nose_profile` as a smooth F-Spline/interpolation curve in the prop-axis plane.
5. Revolve `nose_profile` around the prop axis to create `nose_surface`.
6. Convert/build the revolved surface into a BRep named `gearcase_solid`.
7. Smoothly blend/cap the body so the upstream face is not a flat disk and the center bore is not an accidental open flow path.
8. Expose the final fairing as `|02_solid|gearcase_final`.
9. Save, close CAESES, then let Codex run the object-path probe.

## GUI Checklist

1. Open `C:\caeses\propeller.fdb` in CAESES 4.4.
2. Confirm `TIP_PARAMETER <= 0.17`; keep the current `0.15` unless intentionally changing the prop branch.
3. Confirm the propeller blades, pitch, rake, skew, and hub dimensions are visually correct before adding the fairing.
4. In `00_parameters`, create or confirm the five `GEARCASE_*` parameters listed above.
5. Under `02_solid`, create a scope named `gearcase`.
6. Inside `gearcase`, create a smooth native curve named `nose_profile`.
7. Use an F-Spline or interpolation curve, not a hard polyline cone.
8. Set the profile root radius near `GEARCASE_BULLET_RADIUS`.
9. Set the upstream length to `GEARCASE_NOSE_LENGTH` in CAESES `-Z`.
10. Use `GEARCASE_TIP_RADIUS` at the upstream nose tip.
11. Create `nose_surface` as a surface of revolution around the prop axis.
12. Build `gearcase_solid` as a BRep from the revolved surface and any required cap/blend operations.
13. Apply `GEARCASE_BLEND_RADIUS` where the fairing transitions into the hub/gearcase region.
14. Assign a stable custom name or color intended to become `gearcase_wall`.
15. Expose the final fairing as `|02_solid|gearcase_final`.
16. Keep `|02_solid|gearcase_final` separate from `|02_solid|final`.
17. Save the `.fdb`.
18. Close CAESES before asking Codex to run the post-save probe.

## Do Not Do

- Do not union `gearcase_final` into `|02_solid|final`.
- Do not use `|02_solid|hub` as the stationary fairing.
- Do not leave the original flat axial hub face as the main upstream wetted face.
- Do not let the central bore become an accidental flow path unless through-hub exhaust is the explicit branch.
- Do not run DOE/RSO until the separated wall and load gates pass.

## Immediate Readback Commands

After the object is exposed, the CAESES Script Editor should be able to run:

```text
|02_solid|gearcase_final.getTypeName()
|02_solid|gearcase_final.exportStep("gearcase_final.step")
|02_solid|gearcase_final.exportSat("gearcase_final.sat")
|02_solid|final.exportStep("propeller_final.step")
|02_solid|final.exportSat("propeller_final.sat")
```

If `gearcase_final` fails but `gearcase|gearcase_solid` works, either expose/rename the final object to `|02_solid|gearcase_final` or add the actual object path to the object-path probe before ANSYS handoff.

## Post-Save Gate Sequence

After CAESES is saved and closed:

1. Run `tools\invoke-caeses44-smooth-nosecone-postsave-gate.ps1`.
2. Require a non-empty `gearcase_final.step` or `gearcase_final.sat` export from a dedicated object path.
3. Run `tools\invoke-caeses44-gearcase-domain-gate.ps1` in `StationaryOnly` mode.
4. Require `gearcase_wall` recovery downstream.
5. Run only a short signed MRF screen with prop and gearcase loads separated.

## Acceptance

This checklist is complete only when the object-path probe proves `|02_solid|gearcase_final` exists and exports. Until then, ANSYS ACT can use `|02_solid|final` for propeller geometry, but the outboard gearcase CFD branch remains blocked.
