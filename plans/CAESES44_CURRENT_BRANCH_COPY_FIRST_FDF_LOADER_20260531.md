# CAESES44 Current Branch Copy-First FDF Loader - 2026-05-31

Status: `CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_CONTRACT_READY_STATIC_ONLY`

## Purpose

Create a static, auditable CAESES `.fdf` feature-definition artifact for `GearcaseNoseConeBrep` without touching the active `.fdb`. This moves the smooth outboard gearcase/nose-cone route toward a native persistent CAESES feature while keeping the production source locked behind a copy-only proof gate.

## Artifacts

- Feature definition: `C:\AI_projects\Ansys_CSE\tools\GearcaseNoseConeBrep.fdf`
- Create-function source: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`
- Copy-first probe contract: `C:\AI_projects\Ansys_CSE\tools\caeses44-current-branch-copy-first-fdf-loader-probe.fsc`
- Active source, not mutated: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

## Guards

- Copy-first only: `True`
- Production source mutated: `False`
- Source apply allowed: `False`
- CAESES load command confirmed: `False`
- Ready for source apply: `False`

## Static FDF Checks

| Check | Status | Evidence |
| --- | --- | --- |
| `feature_definition` | `pass` | `featureDefinition GearcaseNoseConeBrep()` |
| `creator_history_b64` | `pass` | `.setCreatorByHistory("[B64]` |
| `attribute_hub_radius` | `pass` | `[FDouble, "hubRadius"` |
| `attribute_nose_length` | `pass` | `[FDouble, "noseLength"` |
| `attribute_hub_bore_radius` | `pass` | `[FDouble, "hubBoreRadius"` |
| `attribute_bore_aft_z` | `pass` | `[FDouble, "boreAftZ"` |
| `attribute_wall_color` | `pass` | `[FColor, "wallColor"` |
| `type_provider` | `pass` | `[FBrep, "|gearcase_final", "", false, true, true, ""]` |
| `member_bore_cyl_brep` | `pass` | `[FBrep, "|bore_cyl_brep"` |
| `member_bore_aft_cap_brep` | `pass` | `[FBrep, "|bore_aft_cap_brep"` |
| `solid_intersections_member` | `pass` | `FBrepSolidFromIntersections` |
| `register_feature` | `pass` | `.registerFeature();` |

## Decision

Continue with a native CAESES 4.4 persistent feature definition for the smooth stationary gearcase nose cone. Do not hide the fairing in downstream ANSYS repair; use ANSYS/ACT only after CAESES can regenerate and export the named BRep object and wall identity.

## Next Gate

Run a CAESES_crt copy-only load/instantiate probe on a duplicate `.fdb`. Passing that gate means the copied project exposes `|02_solid|gearcase_final`, applies `gearcase_wall`, and exports a real STEP/SAT body. Only after that should we ask before applying anything to the active source.
