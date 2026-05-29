# CAESES 15x23p Rake Tip 0.15 Visual Branch

Created a copied CAESES 4.4 branch for visual inspection of increased tip rake while preserving the latest swept branch.

## Open In CAESES

`C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_rake_tip015_view_20260528_001\propeller.fdb`

## Exported STEP

`C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_rake_tip015_view_20260528_001\swept_skew030_rake_tip015_final.step`

STEP bytes: `3928263`

## Settings

| Control | Value |
|---|---:|
| `RADIUS` | `190.5 mm` |
| `NOB` | `3` |
| `RADIUS_HUB_NORMALIZED` | `0.30` |
| `CHORD_AT_HUB` | `0.32` |
| `PITCH_DELTA` | `0.225918` |
| `SKEW_TIP` | `0.30` |
| `|01_blade|functions|rake|auxiliary|p01.X` | `1.0` |
| `|01_blade|functions|rake|auxiliary|p01.Y` before | `0.10` |
| `|01_blade|functions|rake|auxiliary|p01.Y` after | `0.15` |

## Decision

This is visual/source-geometry evidence only. It has not passed topology, mesh, or MRF sanity gates. Industry-standard next gate is geometry/topology comparison first, then Fluent meshing, then only a short real operating-point MRF smoke if the mesh is clean.
