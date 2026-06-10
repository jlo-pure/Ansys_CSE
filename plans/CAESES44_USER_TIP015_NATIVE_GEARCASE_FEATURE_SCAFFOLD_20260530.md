# CAESES44 User TIP0.15 Native Gearcase Feature Scaffold - 2026-05-30

Status: `FEATURE_CREATE_FUNCTION_SCAFFOLD_READY_NOT_APPLIED`

## Decision

Use a project-local CAESES Feature Definition scaffold for the stationary outboard nose-cone/gearcase fairing. This avoids blind downstream CAD repair and keeps the fairing parametric in CAESES 4.4.

## Scaffold

Create-function source:

`C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`

Intended feature type:

`GearcaseNoseConeBrep`

Intended instance/export path:

`|02_solid|gearcase_final`

Fallback/probe paths if CAESES exposes the BRep as child attributes:

- `|02_solid|gearcase|gearcase_final`
- `|02_solid|gearcase|gearcase_solid`
- `|02_solid|gearcase|nose_surface`

`nose_surface` is diagnostic only. If it exports but the BRep body does not, the shape gate must reject it as `SHAPE_GATE_REJECTED_SURFACE_ONLY_EXPORT`.

The create function now follows the installed `DomainBoxBrep.fdf` pattern more closely: it creates separate colored BRep patches for the root cap, hub-radius shoulder, smooth nose surface, and finite tip cap, then sends those patches to `fbrepsolidfromintersections`. This is more robust than relying on a single closed `revSurface` export. The short hub-radius shoulder and root cap cover the flat hub face and center bore so the fairing behaves like an outboard-style gearcase nose cone instead of a skinny center bullet.

## Arguments

| Argument | Type | Default | Notes |
|---|---|---:|---|
| `hubRadius` | `FDouble` | `57.15` | Use expression `RADIUS * RADIUS_HUB_NORMALIZED` in the project instance. |
| `noseLength` | `FDouble` | `142.875` | Use expression `GEARCASE_NOSE_LENGTH` so ANSYS can vary it later. |
| `tipRadius` | `FDouble` | `5` | Use expression `GEARCASE_TIP_RADIUS`; avoid a singular point. |
| `blendLength` | `FDouble` | `7.5` | Use expression `GEARCASE_BLEND_LENGTH`; keeps a smooth hub connection. |
| `rootZ` | `FDouble` | `-63.5` | Hub/fairing root station in CAESES source coordinates. |
| `wallColor` | `FColor` | `gearcase_wall` custom color/name | Required stable identifier for downstream `gearcase_wall` recovery and Workbench ACT named selections. |

## Application Sequence

1. Confirm CAESES is closed before Codex probes or copies files.
2. Open `C:\caeses\propeller.fdb` manually in CAESES 4.4.
3. Create a new Feature Definition named `GearcaseNoseConeBrep`.
4. Add the arguments above, allowing expressions for the double arguments.
5. Create or select a custom CAESES color/name for `gearcase_wall`, assign it to `wallColor`, paste the create-function scaffold, and use Evaluate.
6. Create a persistent feature instance under `02_solid`, preferably named `gearcase_final`.
7. Set the instance arguments from the project parameters.
8. Save the same `C:\caeses\propeller.fdb`.
9. Close CAESES.
10. Run the guarded post-save probe and require a dedicated non-empty solid export.

## Industry-Standard Sanity Check

The ITTC open-water procedure supports a streamlined upstream nose cap with a smooth, gap-free hub connection and recorded fairing shape. A skinny shaft bullet is not acceptable for this branch because it would leave the 4.5 inch hub face as a blunt obstruction. CAESES local help says BRep colors/custom names are transferred through STEP/SAT as downstream identifiers, and the ANSYS ACT app path requires `exportSat` scopes for named-selection transfer. In this project, that supports a separate stationary `gearcase_wall` body for an installed outboard branch. It does not support merging the fairing into rotating prop torque or treating a surface-only scaffold as production CFD geometry.

## Current Gate

The code and acceptance gates are ready, but the feature has not been applied to `C:\caeses\propeller.fdb`. DOE/RSO remains blocked until the object-path probe proves a real `gearcase_final` BRep export and the shape/domain/mesh/MRF gates pass.
