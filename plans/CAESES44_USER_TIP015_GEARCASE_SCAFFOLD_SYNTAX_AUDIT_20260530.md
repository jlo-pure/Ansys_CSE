# CAESES44 User TIP0.15 Gearcase Scaffold Syntax Audit - 2026-05-30

Status: `SCAFFOLD_PATCH_SOURCE_PATTERN_READY_NOT_APPLIED`

## Decision

The `GearcaseNoseConeBrep` create-function scaffold now uses separate colored BRep patch sources for the root cap, hub-radius shoulder, smooth nose, and finite tip cap before calling `fbrepsolidfromintersections`.

This is closer to installed CAESES 4.4 feature-definition practice than the earlier one-shell `revSurface` source. The one-shell route remains diagnostic only because it is more likely to export as a surface/shell instead of a real solid body.

## Local Evidence

Read-only SSH inspection of the left CFD PC found the installed CAESES 4.4 examples under:

`C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\features`

Relevant decoded create-function patterns:

| File | Evidence | How it changed the scaffold |
|---|---|---|
| `Breps\DomainBoxBrep.fdf` | Creates multiple colored `brep` surface patches, then uses `fbrepsolidfromintersections` and `domain.setOperations([sfi])`. | Use multiple patch BReps instead of one closed `revSurface` shell. |
| `Breps\CylinderDomain.fdf` | Builds a BRep from operations and assigns them to an output `brep`. | Keep `gearcase_final.setOperations([gearcase_sfi])`. |
| `Solid Modeling\RotationalSolid.fdf` | Uses `revSurface` from a closed profile as an intermediate rotational surface/solid route. | Keep `revSurface` as source geometry, not direct production export. |
| `Hull Design\Components\POD.fdf` | Uses `fsplinecurve`, `polycurve`, and `revSurface` for smooth marine pod/gondola geometry. | Keep the smooth spline/revolution shape family for the outboard fairing. |

## Current Scaffold Pattern

The paste-ready source is:

`C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`

Production patch sources:

| Patch | Purpose |
|---|---|
| `root_cap_brep` | Covers the flat hub face and center bore at the fairing root. |
| `root_cyl_brep` | Short hub-radius shoulder before the nose spline. |
| `nose_brep` | Smooth revolved outer nose surface. |
| `tip_cap_brep` | Finite upstream tip cap, avoiding a singular point. |

The final BRep uses:

```text
fbrepsolidfromintersections gearcase_sfi()
gearcase_final.setOperations([gearcase_sfi])
```

## Industry-Standard Sanity Check

The outboard-condition branch needs a smooth stationary lower-unit/gearcase fairing that covers the flat hub face and center bore, while keeping propeller shaft torque scoped to rotating propeller walls. A surface-only nose or skinny center bullet does not represent the installed outboard geometry and must stay blocked before ANSYS domain meshing, DOE, or RSO.

## Next Step

Apply the scaffold manually in CAESES as `GearcaseNoseConeBrep`, save `C:\caeses\propeller.fdb`, close CAESES, then run the guarded object-path and shape gates.
