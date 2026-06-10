# CAESES44 User TIP0.15 Hub-Face Exclusion Gate - 2026-05-30

## Decision

`REPORTING_BRANCH_READY_WALL_YPLUS_BLOCKS_DOE`.

Flat hub axial-face load can be excluded as a reporting correction, but wall-function y+ still blocks DOE/RSO.

## Derived Load Accounting

| Metric | Fx N | Mx N-m | abs KT | raw KQ | abs eta0 | Note |
|---|---:|---:|---:|---:|---:|---|
| `native_total` | `16058.8` | `-1296.89` | `1.18963` | `-0.25216` | `1.00851` | full current prop-wall set |
| `native_blade` | `13481.9` | `-1286.19` | `0.998731` | `-0.25008` | `0.853723` | current blade wall only |
| `flat_hub_axial_faces` | `2631.82` | `0.0754914` | `0.194964` | `1.46781e-05` | `2839.43` | reporting exclusion term only |
| `prop_minus_flat_hub_axial_faces` | `13427` | `-1296.96` | `0.994663` | `-0.252174` | `0.843184` | diagnostic reporting metric |
| `hub_residual_after_flat_face_exclusion` | `-54.9147` | `-10.7717` | `0.00406805` | `-0.00209438` | `0.415219` | residual hub/bore/cylindrical/root load |

## Checks

| Check | Result |
|---|---:|
| `mrfSummarySuccess` | `PASS` |
| `hubFaceAuditSuccess` | `PASS` |
| `flatHubFacesDominateHubAxialLoad` | `PASS` |
| `boreAndCylindricalFacesSmall` | `PASS` |
| `rootBlendSmall` | `PASS` |
| `flatHubAxialFaceMomentSmall` | `PASS` |
| `adjustedEtaPhysical` | `PASS` |
| `hubResidualForceSmall` | `PASS` |
| `wallFunctionYplusOk` | `FAIL` |

## Interpretation

Subtracting the flat hub axial-face pressure load changes the current full-prop `absEta0` from above unity to a physical diagnostic value, while leaving the blade torque nearly unchanged because the excluded faces carry negligible shaft torque. This confirms the nonphysical full-prop efficiency is a force-accounting problem caused by the isolated flat hub faces.

This is not a final DOE metric. The y+ wall-function gate still fails, and the adjusted row is a reporting correction derived from postprocessing rather than a CFD model with a realistic outboard gearcase/hub environment.

## Industry-Standard Sanity Check

Use this row only as an interim propeller-only reporting metric. Before response-surface optimization, either make the hub/gearcase environment physical and include it consistently as a system metric, or keep non-propulsive hub axial faces excluded from propeller coefficients and validate the resulting blade/prop coefficients against reference open-water data.

## Next Step

Apply the same exclusion/reporting split inside the MRF summary builder so every future CAESES/ANSYS run emits `native_total`, `blade_only`, `hub_faces`, and `prop_minus_flat_hub_axial_faces` metrics automatically.
