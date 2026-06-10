# CAESES TIP0.15 Exported Surface Section Orientation Audit - 2026-05-30

Status: `SURFACE_SECTION_POSITIVE_PITCH_PASS`

## Purpose

This checks the actual CAESES `|02_solid|blade|blade_scaled` surface with direct `getPos(u,v)` samples, independent of the radial source curves, to see whether the exported blade surface preserves the expected positive pitch orientation before more CFD tuning.

## Method

- CAESES object: `|02_solid|blade|blade_scaled` (`FImageSurface`)
- Axis assumption: CAESES shaft axis is source `+Z`; the current Ansys domain path is the `ztox` build that maps source `+Z` to Fluent `+X`.
- Section interpretation: `u=0` and `u=1` are the coincident/filleted trailing edge, averaged as TE; `u=0.5` is the opposite leading-edge side of the closed section.
- Pitch estimate: `pitch = 2*pi*r*(TE_z - LE_z)/(r*(TE_theta - LE_theta))`, with angle from the axial/tangential chord line.

## Station Table

| v | r/R | theta TE-LE deg | axial TE-LE mm | surface pitch deg | surface pitch in | chord mm | sense |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0.000 | 0.300 | 56.260 | 71.90 | 52.030 | 18.113 | 89.85 | positive_axial_per_positive_theta |
| 0.125 | 0.391 | 56.658 | 79.37 | 47.171 | 19.855 | 106.24 | positive_axial_per_positive_theta |
| 0.250 | 0.500 | 52.877 | 80.09 | 42.349 | 21.467 | 116.63 | positive_axial_per_positive_theta |
| 0.375 | 0.605 | 49.026 | 77.68 | 38.238 | 22.458 | 123.18 | positive_axial_per_positive_theta |
| 0.500 | 0.700 | 45.530 | 73.33 | 34.692 | 22.828 | 126.58 | positive_axial_per_positive_theta |
| 0.625 | 0.784 | 41.953 | 67.18 | 31.572 | 22.697 | 126.26 | positive_axial_per_positive_theta |
| 0.750 | 0.856 | 37.710 | 59.12 | 28.850 | 22.220 | 120.84 | positive_axial_per_positive_theta |
| 0.875 | 0.916 | 32.116 | 48.80 | 26.517 | 21.537 | 108.17 | positive_axial_per_positive_theta |
| 1.000 | 0.964 | 24.036 | 35.19 | 24.558 | 20.751 | 84.16 | positive_axial_per_positive_theta |

## Findings

- Main-span surface-derived pitch range over `0.5 <= r/R <= 0.9`: `22.220` to `22.828` in.
- Main-span surface-derived pitch-angle range: `28.850` to `38.238` deg.
- Every sampled station has positive axial rise per positive theta from LE to TE, so the exported surface does not show a gross negative-pitch or mirrored-section failure.
- The 0.70R neighborhood is consistent with the source pitch audit: roughly 23 in pitch and mid-30-degree pitch angle.

## Decision

- Accept this as a geometry-orientation gate pass for pitch sign and approximate pitch magnitude.
- Do not start DOE/RSO yet. The CFD anomaly should now be treated as a setup/reference-frame/boundary-condition or mesh-quality issue, not as a simple CAESES pitch-control loss.
