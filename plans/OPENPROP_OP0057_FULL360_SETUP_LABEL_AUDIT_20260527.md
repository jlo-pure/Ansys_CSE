# OpenProp OP0057 Full-360 Setup/Label Audit

## Decision

The full-360 MRF force-scale error is not explained by the requested operating point or by the KT/KQ denominator.
The full-domain interface overlap is clean enough for a smoke run, but the fluid-only fused-cut geometry preserves only one combined rotating wall zone.
That prevents blade, hub, root, and side-specific force attribution, so the next industry-standard gate is a label-preserving full-360 geometry and mesh branch before another MRF solve.

## Key Numbers

- OpenProp KT/KQ: `0.214757` / `0.058964`
- Restart KT/KQ: `2.704226` / `0.609308`
- Restart KT/KQ ratio: `12.592x` / `10.334x`
- Expected OpenProp thrust/torque at this operating point: `19.916 N` / `2.083 N m`
- Fluent restart force/torque: `250.779 N` / `21.528 N m`
- Interface max non-overlap area: `0.00690%` of average interface area
- Prop wall selection mode: `rotating_domain_fallback`
- Prop wall count: `1`
- Combined prop wall area: `0.192194 m^2`

## Audit Rows

- `pass` `operating_point`: The saved full-360 MRF run uses the same diameter, hub diameter, advance ratio, rpm, and inlet speed as OpenProp OP0057.
- `pass` `coefficient_formula`: The local KT/KQ calculation uses the standard propeller denominators, so the order-of-magnitude error is in forces, not postprocessing scale.
- `pass` `interface_overlap`: The full-360 rotor/stator interface has tiny non-overlap areas, so it does not show the sector-route full-area non-overlap failure.
- `pass` `geometry_domain_dimensions`: The full-360 domain dimensions are acceptable for a solver smoke, but still need formal independence before final ranking.
- `fail` `wall_label_attribution`: The full-360 fluid-only fused cut collapses all blade and hub cutout faces into one rotating wall zone, blocking blade/hub/side force attribution.
- `pass` `mrf_setup_state`: The saved setup uses a standard steady MRF/RANS smoke configuration: SST, PRESTO, second-order momentum, implicit body force, water, and relative-zero prop walls.
- `fail` `force_scale_gate`: The full-360 MRF restart force scale remains far above OpenProp, so it is not an industry-standard design baseline.
- `fail` `industry_standard_next_gate`: The current evidence rules out operating-point and coefficient-scale errors, but does not isolate blade loading because wall labels are collapsed.

## Recommended Next Step

Build a full-360 label-preserving geometry/mesh branch. The branch should prove named prop wall zones survive Fluent Meshing, ideally with blade and hub labels instead of the single `rotating_fluid-solid:20` wall. Only then rerun the same bounded MRF smoke.
