# CAESES 15x23p Pitch23 Pressure-Side Handedness Audit - 2026-05-29

Status: `PRESSURE_SIDE_HANDEDNESS_NO_GROSS_INVERSION`

## Purpose

This is a fixed-geometry diagnostic for the repaired pitch23 full-360 branch. It checks whether the observed high-pressure side is on the expected tangential side for the requested rotation, using Fluent's side-resolved pressure diagnostic where source-side labels are not preserved.

## Inputs

- omega: `-159.174028 rad/s`
- axial flow direction: `minus-x-to-plus-x`
- inlet velocity: `12.96416 m/s`
- expected high-pressure side: `positive_nTheta`
- normal theta threshold: `0.25`
- source section status: `SOURCE_SECTION_AUDIT_DIRECT_CURVE_23P_PASS`

## Source Pitch Screen

- main-span stations checked: `5`
- negative pitch-minus-advance stations: `0`
- chord-weighted pitch-minus-advance: `2.7215 deg`, `2.2363 in`

## Side Pressure Bands

| band | expected high side | observed high side | match | +nTheta mean Pa | -nTheta mean Pa | high-low Pa | pressure Mx N m | area fraction |
|---|---|---|---:|---:|---:|---:|---:|---:|
| blade_50_to_80R | positive_nTheta | positive_nTheta | True | -3641117.7 | -4159684.8 | 518567.0 | 342.2056 | 0.9857 |
| blade_80_to_90R | positive_nTheta | positive_nTheta | True | -3611223.5 | -4093131.9 | 481908.4 | 31.4647 | 0.9811 |

## Solver Checks

- `absKT`: `1.300728`
- `absKQ`: `0.284859`
- `absEta0`: `0.976121`
- pressure-force vector: `[-17484.33679761909, -68.58346528470304, 190.5095684154972]`
- viscous-force vector: `[-74.21195693113934, 2.18228750254725, -0.2583160085642817]`
- pressure moment fraction of total: `0.3479`
- wall speed observed/omega-r mean: `n/a`
- wall speed observed/omega-r min/max: `n/a` / `n/a`
- y+ p95 / area-weighted mean: `n/a` / `n/a`

## Decision

- Pressure-side handedness: No gross tangential pressure-side inversion detected.
- Wall motion: Wall speed check is outside the 0.9-1.1 screening band.
- Wall treatment: Near-wall y+ is not rejected by the coarse p95>300 screen.
- Next gate: Repair/prove near-wall mesh scale or inspect axial pressure/field slices; do not continue DOE/RSO.
