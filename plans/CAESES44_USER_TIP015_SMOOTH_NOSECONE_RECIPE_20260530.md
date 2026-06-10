# CAESES44 User TIP0.15 Smooth Nose-Cone Recipe - 2026-05-30

Status: `SMOOTH_NOSECONE_RECIPE_READY_NOT_APPLIED`

## Decision

Yes: the physical correction for the current outboard-like branch is a smooth nose cone/fairing in front of the hub, emulating the outboard lower-unit/gearcase bullet. It should be built natively in CAESES and exposed as a separate stationary body, not folded into the rotating propeller object.

The current `C:\caeses\propeller.fdb` object-path probe did not find a production `gearcase`, `nosecone`, or `nose_cone` object. It only exported diagnostic `|02_solid|hub` and `|02_solid|final`, so the next geometry step is to create or expose `|02_solid|gearcase_final`.

## Industry-Standard Sanity Check

For open-water propeller-only characterization, do not include a gearcase. For an outboard-behind-gearcase operating condition, include a stationary gearcase/nose-cone fairing and report it separately from rotating propeller load. The optimization metric must stay consistent: blade/hub shaft torque comes from rotating propeller walls only, while `gearcase_wall` contributes to system thrust/drag but not shaft torque.

This is aligned with CAESES guidance that BRep colors/custom names transfer through STEP/IGES as identifiers for automated meshing, and that BRep operation chains can remain parametric during design studies.

## Geometry Recipe

Use CAESES as the geometry master and add a native BRep fairing under the existing `02_solid` structure.

Preferred object path:

- `|02_solid|gearcase_final`

Acceptable intermediate paths:

- `|02_solid|gearcase|nose_profile`
- `|02_solid|gearcase|nose_surface`
- `|02_solid|gearcase|gearcase_solid`

Required final exports:

- `|02_solid|final.exportStep("propeller_final.step")`
- `|02_solid|gearcase_final.exportStep("gearcase_final.step")`

Axis convention:

- CAESES source `+Z` maps to Fluent `+X`.
- The upstream fairing/nose extension should point toward CAESES source `-Z`.

Suggested shape:

- Axisymmetric bullet/fairing from a smooth profile using Surface of Revolution or an equivalent BRep operation chain.
- Radius at the hub end approximately `RADIUS * RADIUS_HUB_NORMALIZED`, about `57.15 mm`.
- Nose length `2.0-3.0 * GEARCASE_BULLET_RADIUS` for the first practical fairing.
- Finite nose radius `3-8 mm`; avoid a mathematical point.
- Blend radius `5-10 mm` into the hub-region body.
- Suppress or smoothly cap the central bore for the first outboard-system CFD baseline unless exhaust-through-hub flow is explicitly modeled.

## Parameter Contract

| Parameter | Start | Role |
|---|---:|---|
| `GEARCASE_ENABLE` | `1` | Toggle the outboard fairing branch. |
| `GEARCASE_BULLET_RADIUS` | `RADIUS * RADIUS_HUB_NORMALIZED` | Match the hub/gearcase bullet radius. |
| `GEARCASE_NOSE_LENGTH` | `2.5 * GEARCASE_BULLET_RADIUS` | Upstream nose length. |
| `GEARCASE_TIP_RADIUS` | `5 mm` | Finite nose tip radius. |
| `GEARCASE_BLEND_RADIUS` | `7.5 mm` | Blend into hub/gearcase body. |
| `TIP_PARAMETER` | `0.15` | Keep current clean blade-tip fallback. |

## CFD Accounting Contract

| Group | Motion | Coefficient use |
|---|---|---|
| `prop_blade_wall` | rotating | Prop thrust and shaft torque. |
| `prop_hub_wall` | rotating | Prop hub contribution, separate from blades. |
| `gearcase_wall` | stationary | System drag/thrust only; not included in shaft torque. |
| `full_system_wall` | mixed | Full outboard-system axial force only. |

## Template

Use `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-nosecone-create-template.fsc` as the CAESES Script Editor/runbook template after creating the native object. It is intentionally not an unattended batch mutator because the exact CAESES primitive/object names must be confirmed in the GUI for CAESES 4.4 before editing the live `.fdb`.

## Acceptance Gate

1. CAESES readback confirms the parameter values above and the final object path `|02_solid|gearcase_final`.
2. The object-path probe finds and exports `gearcase_final.step`.
3. The gearcase domain gate passes with the fairing in the stationary domain.
4. Fluent wall recovery contains `prop_blade_wall`, `prop_hub_wall`, and `gearcase_wall`.
5. The short signed MRF screen reports rotating prop torque only from rotating walls and reports gearcase load separately.

## Next Action

Create the smooth native CAESES nose-cone/fairing object, keep it separate from `|02_solid|final`, then rerun `tools\invoke-caeses44-object-path-probe.ps1`. If it finds `|02_solid|gearcase_final`, run `tools\invoke-caeses44-gearcase-domain-gate.ps1` before any CFD continuation.
