# CAESES 15x23p Rake Parameter Branch

Created a copied CAESES 4.4 branch with a promoted top-level `RAKE_TIP` parameter under `00_parameters`.

## Open In CAESES

`C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_rake_param_view_20260528_001\propeller.fdb`

## Exported STEP

`C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_rake_param_view_20260528_001\swept_skew030_rake_param_final.step`

STEP bytes: `3928261`

## Added Control

| Item | Value |
|---|---|
| Top-level parameter | `|00_parameters|RAKE_TIP` |
| Initial value | `0.15` |
| Bounds | `0.0 .. 0.3` |
| Driven point | `|01_blade|functions|rake|auxiliary|p01` |
| Driven coordinate | `Y` |

Dependency proof: p01 suppliers include |00_parameters|RAKE_TIP; p01.Y followed RAKE_TIP during setValue dependency test and was restored to 0.15.

## Fixed Target Settings

| Control | Value |
|---|---:|
| `RADIUS` | `190.5 mm` |
| `NOB` | `3` |
| `RADIUS_HUB_NORMALIZED` | `0.30` |
| `CHORD_AT_HUB` | `0.32` |
| `PITCH_DELTA` | `0.225918` |
| `SKEW_TIP` | `0.30` |

## Decision

This branch is for quick CAESES visual adjustment. It is not CFD accepted. The next industry-standard gate is topology/mesh verification before any MRF run or DOE use.
