# CAESES44 User TIP0.15 Hub Face Pressure Audit - 2026-05-30

## Purpose

The previous blade/full-prop acceptance gate blocked DOE because the hub/root wall contributed `16.05%` of total axial load but only `0.82%` of torque. This audit identifies whether that axial load comes from the flat hub faces, bore/cylindrical hub surfaces, or root/blend faces.

Industry-standard context: propeller coefficients must be integrated over a physically meaningful propulsor boundary. For a standalone marine outboard prop with a flat hub and center bore but no gearcase/nacelle environment, hub axial pressure load can be a non-propulsive appendage/body-force artifact. It should not be hidden inside blade-performance optimization metrics without an explicit modeling decision.

## Source Case

- Case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_wallgroup_reke_presto_so_iter500_20260530_001\op_0057_mrf_smoke.cas.h5`
- Local audit artifacts: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hub_face_pressure_audit_20260530_004`
- Remote audit artifacts: `C:\Users\ohara\codex_cse_runs\openprop_hub_face_audit\caeses44_user_tip015_hub_face_pressure_audit_20260530_004`
- Audited wall: `rotating_fluid-solid:16:003`
- Fluent cores: `5`
- Normal-orientation threshold: `0.75`

## Native Hub Load

| Quantity | Value |
|---|---:|
| Hub pressure force X | `2547.60 N` |
| Hub viscous force X | `29.30 N` |
| Hub total force X | `2576.90 N` |
| Hub moment X | `-10.70 N m` |
| Hub share of total prop axial force | `16.05%` |
| Hub share of total prop torque | `0.82%` |

## Face-Class Breakdown

| Face class | Face count | X range (m) | Pressure force X (scaled) | Share of native hub pressure Fx |
|---|---:|---:|---:|---:|
| Axial faces combined, `abs(unit normal x) >= 0.75` | `2627` | `-0.0635` to `0.0508` | `2631.82 N` | `103.31%` |
| Positive-X hub face, `unit normal x <= -0.75` | `1299` | `0.0140` to `0.0508` | `2199.53 N` | `86.34%` |
| Negative-X hub face, `unit normal x >= 0.75` | `1328` | `-0.0635` to `-0.0432` | `432.29 N` | `16.97%` |
| Inner bore faces, `unit normal radial <= -0.75` | `2229` | `-0.0622` to `0.0489` | `97.76 N` | `3.84%` |
| Outer radial/cylindrical faces, `unit normal radial >= 0.75` | `2407` | `-0.0631` to `0.0505` | `-71.77 N` | `-2.82%` |
| Oblique/root-blend faces | `237` | `-0.0633` to `0.0506` | `37.32 N` | `1.46%` |

The axial-face sum slightly exceeds the native hub pressure force because smaller radial and oblique classes partly offset it.

## Decision

Status: `DOE_BLOCKED_FLAT_HUB_FACE_AXIAL_LOAD`.

The contaminating hub load is the flat axial hub-face pressure load, not the bore, cylindrical hub wall, or root blend. This supports a propeller-coefficient reporting split:

- blade-only coefficients remain useful as a diagnostic metric but are not yet a validated design objective;
- full-prop coefficients remain nonphysical for DOE while the flat isolated hub is included as a propulsive surface;
- the next CFD branch should either exclude non-propulsive hub axial faces from propeller coefficient reports or replace the isolated flat hub with a realistic outboard hub/gearcase/nacelle environment.

## Next Action

Implement a hub-treatment decision gate with two branches:

1. `blade_plus_hub_report_split`: report blade, hub axial-face, hub radial/bore, and full-prop loads separately; use blade-only only as interim diagnostic output.
2. `realistic_outboard_appendage`: add or import a representative gearcase/nacelle/hub environment, then rerun the same acceptance gate before DOE/RSO.

Do not start CAESES/Workbench DOE or RSO from the current full-prop coefficient set.
