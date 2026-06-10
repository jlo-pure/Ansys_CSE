# CAESES 15x23p Pitch23 Convention Matrix - 2026-05-29

Status: `CONVENTION_MATRIX_NO_SIGN_FIX`

## Purpose

Fixed repaired pitch23 full-360 mesh; vary only axial flow direction and omega sign. This is a 25-iteration screening matrix, not a converged performance result.

## Matrix

| Label | Flow | Omega rad/s | VA m/s | Fx N | Mx N m | absKT | KT/target | absKQ | KQ/target | eta0 | mass % | continuity |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `default_flow_posomega` | `minus-x-to-plus-x` | `159.174028` | `12.96416` | `21823.28618` | `-1548.25889` | `1.616657` | `9.54` | `0.301035` | `1.453` | `1.148018` | `0.0` | `0.4385` |
| `default_flow_negomega` | `minus-x-to-plus-x` | `-159.174028` | `12.96416` | `10259.097029` | `-636.030285` | `0.759988` | `4.485` | `0.123666` | `0.597` | `1.313722` | `0.000378` | `0.38134` |
| `reverse_flow_posomega` | `plus-x-to-minus-x` | `159.174028` | `12.96416` | `-12031.69992` | `775.015699` | `0.891302` | `5.26` | `0.15069` | `0.728` | `1.264412` | `0.001736` | `0.41493` |
| `reverse_flow_negomega` | `plus-x-to-minus-x` | `-159.174028` | `12.96416` | `-23492.078136` | `1610.953543` | `1.740281` | `10.27` | `0.313225` | `1.512` | `1.187711` | `0.000995` | `0.46363` |

## Decision

- Best short-smoke KT magnitude was `default_flow_negomega` at `absKT=0.759988`, still `4.485x` the target KT.
- Every case stayed nonphysical for screening because KT remained too high and/or eta exceeded 1.
- This rejects a simple omega/flow sign flip as the remaining explanation. The next useful gate is blade handedness/pressure-side inspection or wall-treatment/mesh-scale correction with the repaired pitch geometry held fixed.
