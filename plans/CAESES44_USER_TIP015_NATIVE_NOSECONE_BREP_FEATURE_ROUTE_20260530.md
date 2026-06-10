# CAESES44 User TIP0.15 Native Nose-Cone BRep Feature Route - 2026-05-30

Status: `NATIVE_BREP_FEATURE_ROUTE_READY_FOR_GUI_TEST`

## Decision

Use a CAESES-native Feature Definition/BRep operation for the outboard nose-cone fairing. Keep the temporary `fsplinecurve` + `revSurface` construction as the surface scaffold, but do not accept its direct STEP/SAT/IGES export as production geometry.

## Evidence

The installed CAESES 4.4 feature examples show the native BRep pattern we need:

- `DomainBoxBrep.fdf` creates separate surface patches, wraps them as colored `brep` sources, then creates a solid with `fbrepsolidfromintersections` and `brep.setOperations`.
- `CylinderDomain.fdf` creates a BRep by assigning BRep operations to the output object.
- `POD.fdf` uses `fsplinecurve`, `polycurve`, and `revSurface` for smooth marine pod/gondola-style bodies.

The temp probe confirmed that the CAESES surface scaffold is syntactically valid, but direct `revSurface` export is not enough for ANSYS. It can import as a face/shell or be ignored by `Import.insert`, so the shape gate now explicitly rejects surface-only exports.

## Native Feature Route

1. Keep CAESES as geometry master.
2. Add or expose the parameters `GEARCASE_BULLET_RADIUS`, `GEARCASE_NOSE_LENGTH`, `GEARCASE_TIP_RADIUS`, and `GEARCASE_BLEND_RADIUS`.
3. Build the smooth nose profile with `fsplinecurve`/`polycurve`, extending upstream in CAESES `-Z`.
4. Revolve the profile into `nose_surface` only as the source surface scaffold.
5. Create the final fairing body from separate colored BRep patches, preferably `root_cap_brep`, `root_cyl_brep`, `nose_brep`, and `tip_cap_brep` passed into `fbrepsolidfromintersections`, and expose it as `|02_solid|gearcase_final`.
6. Export `gearcase_final.step`/`gearcase_final.sat` separately from `|02_solid|final`.
7. Run the object-path probe, shape gate, stationary-domain gate, wall-label gate, mesh/y+ gate, and separated-reporting MRF gate before DOE/RSO.

## Industry-Standard Sanity Check

For an installed outboard-style branch, a smooth stationary upstream fairing is a better physical model than an isolated flat hub face. Shaft torque and propeller coefficients still belong to the rotating propeller walls only; `gearcase_wall` must be reported separately as stationary system load. This preserves the open-water coefficient definitions while allowing a representative installed-condition geometry branch.

## Current Blocker

`C:\caeses\propeller.fdb` still has no proven dedicated `|02_solid|gearcase_final` object. The next hands-on step is a CAESES GUI/Feature Definition test that creates the BRep body and saves the same file, followed by the guarded post-save probe.
