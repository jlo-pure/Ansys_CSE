# CAESES44 Current Branch Nosecone Native Feature Card - 2026-05-31

Status: `CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_READY_WAITING_FOR_MANUAL_SAVE`

## Active Source

- Open/save only: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open: `C:\caeses\propeller.fdb`

## Native CAESES Feature

- Feature definition: `GearcaseNoseConeBrep`
- Create function scaffold: `C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`
- Production object: `|02_solid|gearcase_final`
- Wall identity: `gearcase_wall`
- Scaffold audit: `pass`

## Argument Map

| Argument | Status | Value | Note |
|---|---|---|---|
| `hubRadius` | `set_from_current_prop` | `57.15` | Use RADIUS * RADIUS_HUB_NORMALIZED, currently the 4.5 inch hub radius. |
| `noseLength` | `set_baseline` | `142.875` | Baseline upstream bullet length for the first installed branch. |
| `tipRadius` | `set_baseline` | `5.0` | Finite radius avoids a singular sharp point. |
| `blendLength` | `set_baseline` | `7.5` | Short cylindrical/smooth shoulder to suppress a hub knuckle. |
| `rootZ` | `set_from_current_hub` | `-63.5` | Current negative-Z hub front reference used by existing current-branch gates. |
| `hubBoreRadius` | `set_bore_plug` | `25.7175` | Bind to GEARCASE_BORE_PLUG_RADIUS; closes the central bore wall that produced Fluent surface _169. |
| `boreAftZ` | `set_bore_plug` | `50.8` | Bind to GEARCASE_BORE_AFT_Z or the native aft hub-face expression so the plug extends through the hub bore. |
| `wallColor` | `set_required` | `gearcase_wall` | Custom CAESES color/name must transfer as the stationary wall selection. |

## FSC Scaffold Audit

| Check | Status | Token | Purpose |
|---|---|---|---|
| `wall_color_argument` | `pass` | `wallColor` | Color/custom-name argument needed for gearcase_wall transfer. |
| `root_close_disk` | `pass` | `root_close` | Root cap covers the flat hub face and center bore. |
| `root_cyl_shoulder` | `pass` | `root_cyl` | Short hub-radius shoulder avoids an abrupt knuckle at the hub. |
| `bore_plug_outer_surface` | `pass` | `bore_outer_surface` | Stationary plug side wall closes the central hub bore. |
| `bore_plug_aft_cap` | `pass` | `bore_aft_cap_surface` | Aft cap prevents an internal bore through-flow path. |
| `bore_plug_colored_brep` | `pass` | `bore_cyl_brep([bore_outer_surface]).setColor(wallColor)` | Bore plug side wall keeps gearcase_wall identity. |
| `smooth_outer_spline` | `pass` | `nose_outer` | Smooth outer profile from hub shoulder to finite nose tip. |
| `tip_cap` | `pass` | `tip_cap` | Finite nose cap closes the upstream end. |
| `solid_from_intersections` | `pass` | `fbrepsolidfromintersections` | Native CAESES solid body route. |
| `gearcase_final_brep` | `pass` | `brep gearcase_final` | Exportable production BRep object. |
| `source_marker` | `pass` | `CODEX_GEARCASE_FEATURE|created|gearcase_final` | Console marker for manual readback. |

## Manual Implementation Steps

1. Open only the active current branch: C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb.
2. Do not open or save C:\caeses\propeller.fdb for this branch.
3. Create/confirm the CAESES Feature Definition named GearcaseNoseConeBrep.
4. Paste the create function from C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc.
5. Add arguments hubRadius, noseLength, tipRadius, blendLength, rootZ, hubBoreRadius, boreAftZ, and wallColor using the values in the argument map.
6. Create a persistent feature instance under 02_solid and expose it as |02_solid|gearcase_final.
7. Assign the custom wall/color identity gearcase_wall; keep the body stationary and separate from |02_solid|final.
8. Verify the root disk covers the hub face and the bore plug closes the center hole through the hub.
9. Save the same .fdb, close CAESES, then run the guarded post-save pipeline.

## Reject

- Do not union the nose cone into |02_solid|final.
- Do not use |02_solid|hub or |02_solid|final as the stationary gearcase body.
- Do not leave the center bore open in the water-only baseline branch.
- Do not model the full lower unit/skeg/exhaust path until the axisymmetric installed branch is validated.
- Do not run ACT, mesh, Fluent, DOE, or RSO from this card alone; use it only to create the CAESES body.

## Acceptance Gates

- |02_solid|gearcase_final exists as an exportable BRep body.
- gearcase_wall exists as a stationary wall identity on the nose-cone body.
- Shape gate reports smoothNoseRadiusProfile=True and radiusProfileMatchesIntendedEnvelope=True from the current saved .fdb.
- Shape gate reports centerBoreClosedAtRoot=True and rootEndCoversHubFace=True.
- Load-accounting gate proves gearcase_wall is excluded from prop-only KT/KQ/eta and shaft torque.
- Zero-iteration or short MRF topology gate reports no large unclassified rotating wall like surface _169.

## Nose Profile Preview

Preview status: `preview_pass_not_fdb_proof`. This is a numeric intent check; the post-save CAESES shape gate is still authoritative.

| Station | z mm | Radius mm | Role |
|---|---:|---:|---|
| `root_face` | `-63.5` | `57.15` | closed disk over flat hub face and center bore |
| `shoulder_end` | `-71` | `57.15` | short hub-radius shoulder before the smooth nose starts |
| `nose_0.125` | `-87.9219` | `54.9092` | smooth monotone radius envelope preview |
| `nose_0.25` | `-104.844` | `49.0016` | smooth monotone radius envelope preview |
| `nose_0.5` | `-138.688` | `31.075` | smooth monotone radius envelope preview |
| `nose_0.75` | `-172.531` | `13.1484` | smooth monotone radius envelope preview |
| `nose_0.875` | `-189.453` | `7.24082` | smooth monotone radius envelope preview |
| `nose_1` | `-206.375` | `5` | smooth monotone radius envelope preview |

- Preview reverse growth: `0 mm`
- Preview max adjacent radius drop: `17.9266 mm`
- Authoritative release gate remains the exported current `.fdb` shape gate with `smoothNoseRadiusProfile=True` and `radiusProfileMatchesIntendedEnvelope=True`.

## Standards / Research Check

- `caeses_generic_blade`: https://docs.caeses.com/tutorials/propeller/generic-blade/ - CAESES generic propeller modeling uses radial functions for rake, skew, pitch, chord, thickness, and camber.
- `caeses_propeller_design`: https://www.caeses.com/applications/turbomachinery/propeller-design/ - CAESES documents parametric propeller workflows with tip/hub geometry and external CFD interfacing.
- `ittc_podded_propulsion_2021`: https://www.ittc.info/media/11794/75-02-03-013.pdf - ITTC podded-propulsor guidance distinguishes fairing/hub effects and supports smooth fairing geometry to avoid knuckles/separation.
- `kongsberg_open_water_test`: https://www.kongsbergmaritime.com/services/hydrodynamic-research-centre/cavitation-tunnel-testing/propeller-open-water-test/ - Open-water testing practice uses a smooth non-rotating transition between the upstream shaft and propeller hub.
- `ittc_open_water_test`: https://ittc.info/media/11808/75-02-03-021.pdf - ITTC open-water procedure context supports recording hub/fairing geometry and keeping propeller performance coefficients comparable.

## Post-Save Command

```powershell
C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json
```

## Industry Decision

Use a native CAESES 4.4 parametric smooth stationary nose-cone feature as the first installed outboard approximation. This follows propeller/fairing practice better than leaving a blunt flat hub face or open bore, while keeping gearcase_wall load accounting separate from prop-only KT/KQ/eta and shaft torque.
