# CAESES 15x23p Pitch23 Pressure-Side Handedness Audit - 2026-05-29

Status: `PRESSURE_SIDE_MATCHES_WALL_TREATMENT_REJECTED`

## Purpose

This is a fixed-geometry diagnostic for the repaired pitch23 full-360 branch. It checks whether the observed high-pressure side is on the expected tangential side for the requested rotation, using Fluent's side-resolved pressure diagnostic where source-side labels are not preserved.

## Inputs

- omega: `159.174028 rad/s`
- axial flow direction: `minus-x-to-plus-x`
- inlet velocity: `12.96416 m/s`
- expected high-pressure side: `negative_nTheta`
- normal theta threshold: `0.25`
- source section status: `SOURCE_SECTION_AUDIT_DIRECT_CURVE_23P_PASS`

## Source Pitch Screen

- main-span stations checked: `5`
- negative pitch-minus-advance stations: `0`
- chord-weighted pitch-minus-advance: `2.7291 deg`, `2.2484 in`

## Side Pressure Bands

| band | expected high side | observed high side | match | +nTheta mean Pa | -nTheta mean Pa | high-low Pa | pressure Mx N m | area fraction |
|---|---|---|---:|---:|---:|---:|---:|---:|
| blade_50_to_80R | negative_nTheta | negative_nTheta | True | -617323.1 | -35344.2 | 581978.9 | -287.6387 | 0.9856 |
| blade_80_to_90R | negative_nTheta | negative_nTheta | True | -401015.1 | -68734.1 | 332281.0 | -60.6029 | 0.9850 |

## Solver Checks

- `absKT`: `1.616657`
- `absKQ`: `0.301035`
- `absEta0`: `1.148018`
- pressure-force vector: `[21785.40996672765, -26.33828984086904, 30.2165123010127]`
- viscous-force vector: `[37.8762129157093, 0.05381406062135419, -0.1595276274432158]`
- pressure moment fraction of total: `0.3235`
- wall speed observed/omega-r mean: `0.9821`
- wall speed observed/omega-r min/max: `0.8083` / `1.0441`
- y+ p95 / area-weighted mean: `608.897` / `476.118`

## Decision

- Pressure-side handedness: No gross tangential pressure-side inversion detected.
- Wall motion: Wall speed is consistent with omega*r.
- Wall treatment: Reject near-wall treatment for this smoke because y+ p95 is above 300.
- Next gate: Repair/prove near-wall mesh scale or inspect axial pressure/field slices; do not continue DOE/RSO.
