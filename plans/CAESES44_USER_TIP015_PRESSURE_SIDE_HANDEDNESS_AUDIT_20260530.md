# CAESES TIP0.15 Pressure-Side Handedness Audit - 2026-05-30

Status: `PRESSURE_SIDE_MATCHES_WALL_TREATMENT_REJECTED`

## Purpose

This is a fixed-geometry diagnostic for the current user-edited `TIP_PARAMETER=0.15` full-360 branch. It checks whether the observed high-pressure side is on the expected tangential side for the requested rotation, using Fluent's side-resolved pressure diagnostic where source-side labels are not preserved.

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
- chord-weighted pitch-minus-advance: `2.7215 deg`, `2.2363 in`

## Side Pressure Bands

| band | expected high side | observed high side | match | +nTheta mean Pa | -nTheta mean Pa | high-low Pa | pressure Mx N m | area fraction |
|---|---|---|---:|---:|---:|---:|---:|---:|
| blade_50_to_80R | negative_nTheta | negative_nTheta | True | -325621.4 | 170288.6 | 495910.0 | -258.8150 | 0.9844 |
| blade_80_to_90R | negative_nTheta | negative_nTheta | True | -289678.8 | 208459.8 | 498138.6 | -96.5502 | 0.9843 |

## Solver Checks

- `absKT`: `1.360429`
- `absKQ`: `0.291415`
- `absEta0`: `0.997956`
- pressure-force vector: `[18328.97086155645, 6.781823356280029, -64.7200516318643]`
- viscous-force vector: `[35.4808007007924, -0.356221128738041, 0.6011691605488416]`
- pressure moment fraction of total: `0.3326`
- wall speed observed/omega-r mean: `0.9821`
- wall speed observed/omega-r min/max: `0.8098` / `1.0444`
- y+ p95 / area-weighted mean: `652.560` / `545.886`

## Decision

- Pressure-side handedness: No gross tangential pressure-side inversion detected.
- Wall motion: Wall speed is consistent with omega*r.
- Wall treatment: Reject near-wall treatment for this smoke because y+ p95 is above 300.
- Next gate: Repair/prove near-wall mesh scale or inspect axial pressure/field slices; do not continue DOE/RSO.
