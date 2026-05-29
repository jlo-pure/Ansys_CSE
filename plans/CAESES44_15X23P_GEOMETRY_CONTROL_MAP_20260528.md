# CAESES 4.4 15x23p Geometry Control Map

This map separates visible CAESES objects into true source-shape controls, fixed target anchors, repair controls, and derived geometry. It is based on the saved swept-back visual branch, not the old default sample.

## Current Visual Branch

- CAESES project to open: `C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_view_20260528_001\propeller.fdb`
- STEP export in the same folder: `swept_skew030_final.step`
- Anchors: `RADIUS=190.5 mm`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.30`, `PITCH_DELTA=0.225918`, `SKEW_TIP=0.30`
- Status: visual/source-geometry branch only. It is not CFD accepted until topology, mesh, and real operating-point MRF gates pass.

## Industry-Standard Decision

For this workflow, CAESES should remain the geometry master and Ansys should consume regenerated CAD for meshing/CFD. The clean design variables are non-dimensional radial distributions: pitch, chord, skew, rake, camber, and thickness when exposed. Diameter, blade count, and hub ratio are fixed for the stated 15 x 23 x 3 x 4.5 in target unless the product spec changes. Broad DOE/RSO is blocked until local topology and MRF response gates pass.

## Control Categories

- `derived_camber_curve`: 1
- `derived_chord_curve`: 1
- `derived_geometry_object`: 16
- `derived_pitch_curve`: 1
- `derived_rake_curve`: 1
- `derived_skew_curve`: 1
- `geometry_repair_control`: 1
- `geometry_repair_rejected_as_doe`: 1
- `locked_target_anchor`: 3
- `mechanical_hub_control`: 4
- `primary_shape_blocked_by_tip_topology`: 1
- `primary_shape_limited_candidate`: 2
- `radial_camber_curve_point`: 5
- `radial_chord_curve_point`: 6
- `radial_pitch_curve_point`: 3
- `radial_rake_curve_point`: 2
- `radial_skew_curve_point`: 4
- `secondary_shape_candidate`: 1
- `spec_anchor_controlled_candidate`: 1

## Fixed Target Anchors

| Path | Value | Use |
|---|---:|---|
| `|00_parameters|NOB` | `3` | Keep fixed at 3 for this target. |
| `|00_parameters|RADIUS` | `190.5` | Keep fixed for 15 in diameter target unless the product spec changes. |
| `|00_parameters|RADIUS_HUB_NORMALIZED` | `0.3` | Keep fixed at 0.30 for the 4.5 in hub on 15 in diameter target. |

## Main Shape Controls

| Path | Type | Value / point | Role | Use |
|---|---|---|---|---|
| `|00_parameters|CAMBER_VALUE` | `FParameter` | `0.03` | `primary_shape_limited_candidate` | Use narrow one-factor checks; high-camber DOE candidate collapsed loading. |
| `|00_parameters|CHORD_AT_HUB` | `FParameter` | `0.32` | `primary_shape_limited_candidate` | Use only bounded one-factor checks after topology repair; lower-chord micro gates failed. |
| `|00_parameters|PITCH_DELTA` | `FParameter` | `0.225918` | `spec_anchor_controlled_candidate` | Do not use broad DOE bounds; it anchors 23 in pitch at about 0.70R and failed lower-pitch micro gates. |
| `|00_parameters|SKEW_TIP` | `FParameter` | `0.30` | `primary_shape_blocked_by_tip_topology` | Useful swept-back geometry knob, but do not rank in CFD until the tip/topology gate passes. |
| `|01_blade|functions|camberpos` | `FParameter` | `0.4` | `secondary_shape_candidate` | Could be promoted later if camber-position sensitivity is needed. |
| `|01_blade|functions|camber|p1` | `F3DPoint` | `x=0, y=0.03` | `radial_camber_curve_point` | Use narrow local changes only after camber response is re-gated. |
| `|01_blade|functions|camber|p2` | `F3DPoint` | `x=0.47989068, y=0.03` | `radial_camber_curve_point` | Use narrow local changes only after camber response is re-gated. |
| `|01_blade|functions|camber|p3` | `F3DPoint` | `x=0.88264947, y=0.03` | `radial_camber_curve_point` | Use narrow local changes only after camber response is re-gated. |
| `|01_blade|functions|camber|p4` | `F3DPoint` | `x=0.89619835, y=0` | `radial_camber_curve_point` | Use narrow local changes only after camber response is re-gated. |
| `|01_blade|functions|camber|p5` | `F3DPoint` | `x=1, y=0` | `radial_camber_curve_point` | Use narrow local changes only after camber response is re-gated. |
| `|01_blade|functions|chord|auxiliary|p00` | `F3DPoint` | `x=0.3, y=0.32` | `radial_chord_curve_point` | Use cautiously after geometry gate, preferably upper/smooth changes before lower-chord reductions. |
| `|01_blade|functions|chord|auxiliary|p01` | `F3DPoint` | `x=0.3651939, y=0.42` | `radial_chord_curve_point` | Use cautiously after geometry gate, preferably upper/smooth changes before lower-chord reductions. |
| `|01_blade|functions|chord|auxiliary|p02` | `F3DPoint` | `x=0.5312675, y=0.66263532` | `radial_chord_curve_point` | Use cautiously after geometry gate, preferably upper/smooth changes before lower-chord reductions. |
| `|01_blade|functions|chord|auxiliary|p03` | `F3DPoint` | `x=0.80821807, y=0.80855778` | `radial_chord_curve_point` | Use cautiously after geometry gate, preferably upper/smooth changes before lower-chord reductions. |
| `|01_blade|functions|chord|auxiliary|p04` | `F3DPoint` | `x=1, y=0.59454769` | `radial_chord_curve_point` | Use cautiously after geometry gate, preferably upper/smooth changes before lower-chord reductions. |
| `|01_blade|functions|chord|auxiliary|p05` | `F3DPoint` | `x=1, y=0.016160621` | `radial_chord_curve_point` | Use cautiously after geometry gate, preferably upper/smooth changes before lower-chord reductions. |
| `|01_blade|functions|pitch|auxiliary|p00` | `F3DPoint` | `x=0.3, y=0.96482259` | `radial_pitch_curve_point` | Keep p01 anchored for 23P baseline; only use local pitch distribution changes after geometry gate. |
| `|01_blade|functions|pitch|auxiliary|p01` | `F3DPoint` | `x=0.70152732, y=1.53333356` | `radial_pitch_curve_point` | Keep p01 anchored for 23P baseline; only use local pitch distribution changes after geometry gate. |
| `|01_blade|functions|pitch|auxiliary|p02` | `F3DPoint` | `x=1, y=1.08028187` | `radial_pitch_curve_point` | Keep p01 anchored for 23P baseline; only use local pitch distribution changes after geometry gate. |
| `|01_blade|functions|rake|auxiliary|p00` | `F3DPoint` | `x=0.3, y=0` | `radial_rake_curve_point` | Secondary candidate after skew/tip topology is stable. |
| `|01_blade|functions|rake|auxiliary|p01` | `F3DPoint` | `x=1, y=0.1` | `radial_rake_curve_point` | Secondary candidate after skew/tip topology is stable. |
| `|01_blade|functions|skew|auxiliary|p00` | `F3DPoint` | `x=0.3, y=-0.08523054` | `radial_skew_curve_point` | Candidate source-shape control after tip/topology repair; p04 is tied to SKEW_TIP. |
| `|01_blade|functions|skew|auxiliary|p01` | `F3DPoint` | `x=0.45802448, y=-0.37383932` | `radial_skew_curve_point` | Candidate source-shape control after tip/topology repair; p04 is tied to SKEW_TIP. |
| `|01_blade|functions|skew|auxiliary|p03` | `F3DPoint` | `x=0.8426284, y=-0.35560802` | `radial_skew_curve_point` | Candidate source-shape control after tip/topology repair; p04 is tied to SKEW_TIP. |
| `|01_blade|functions|skew|auxiliary|p04` | `F3DPoint` | `x=1, y=0.3` | `radial_skew_curve_point` | Candidate source-shape control after tip/topology repair; p04 is tied to SKEW_TIP. |

## Repair Or Mechanical Controls

| Path | Value | Role | Use |
|---|---:|---|---|
| `|00_parameters|FILLETRADIUS` | `6.35` | `geometry_repair_control` | Use for hub/blade blend quality, not for aerodynamic DOE ranking. |
| `|02_solid|hub|Z_MINUS` | `63.5` | `mechanical_hub_control` | Keep fixed unless hub/shaft length is explicitly under study. |
| `|02_solid|hub|Z_PLUS` | `50.8` | `mechanical_hub_control` | Keep fixed unless hub/shaft length is explicitly under study. |
| `|02_solid|hub|shaft|Z_MINUS` | `95.25` | `mechanical_hub_control` | Keep fixed unless shaft clearance/interference is explicitly under study. |
| `|02_solid|hub|shaft|Z_PLUS` | `76.2` | `mechanical_hub_control` | Keep fixed unless shaft clearance/interference is explicitly under study. |
| `|02_solid|tip|TIP_PARAMETER` | `0.05` | `geometry_repair_rejected_as_doe` | Do not use as a DOE variable; tip repair probes failed response sanity. |

## Source Curve Points From Coordinate Pass

| Function | Point | r/R | Value |
|---|---|---:|---:|
| `camber` | `p1` | `0` | `0.03` |
| `camber` | `p2` | `0.47989068` | `0.03` |
| `camber` | `p3` | `0.88264947` | `0.03` |
| `camber` | `p4` | `0.89619835` | `0` |
| `camber` | `p5` | `1` | `0` |
| `chord` | `p00` | `0.3` | `0.32` |
| `chord` | `p01` | `0.3651939` | `0.42` |
| `chord` | `p02` | `0.5312675` | `0.66263532` |
| `chord` | `p03` | `0.80821807` | `0.80855778` |
| `chord` | `p04` | `1` | `0.59454769` |
| `chord` | `p05` | `1` | `0.016160621` |
| `pitch` | `p00` | `0.3` | `0.96482259` |
| `pitch` | `p01` | `0.70152732` | `1.53333356` |
| `pitch` | `p02` | `1` | `1.08028187` |
| `rake` | `p00` | `0.3` | `0` |
| `rake` | `p01` | `1` | `0.1` |
| `skew` | `p00` | `0.3` | `-0.08523054` |
| `skew` | `p01` | `0.45802448` | `-0.37383932` |
| `skew` | `p03` | `0.8426284` | `-0.35560802` |
| `skew` | `p04` | `1` | `0.3` |

## Next Gate

Use the CAESES GUI or a headless FSC probe to identify the actual tip/swept-back construction controls behind `|02_solid|tip|surface`, `|02_solid|blade|TE`, and the skew curve. Then build a finite-tip/swept-back geometry candidate and run only the topology and mesh gate first. Do not start a full MRF solve on the swept branch until those pass.
