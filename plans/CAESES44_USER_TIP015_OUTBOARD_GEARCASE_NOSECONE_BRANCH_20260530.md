# CAESES44 User TIP0.15 Outboard Gearcase Nose-Cone Branch - 2026-05-30

## Decision

`PHYSICAL_GEARCASE_NOSECONE_BRANCH_PREFERRED`.

The hub-face pressure audit shows the current isolated flat hub face is the main source of the nonphysical full-prop axial load. The reporting exclusion is useful QA, but the better CFD geometry branch is a smooth outboard-style hub/gearcase fairing so the solver sees a physically meaningful body instead of a blunt flat face with a bore.

## Industry-Standard Sanity Check

For an outboard propeller CFD baseline, the force boundary must match the physical metric being optimized.

- Propeller-only metric: integrate blades plus the rotating prop hub, but do not include artificial flat-face appendage pressure as propulsive thrust.
- Propeller-plus-gearcase metric: include a representative stationary gearcase/fairing/nacelle and report system thrust/drag separately from shaft torque.
- DOE/RSO metric: keep the same load accounting for every design point; do not switch between blade-only, flat-hub-excluded, and full-system metrics without an explicit branch label.

The current branch should therefore move toward a physical fairing before optimization. A pure postprocess subtraction remains a diagnostic fallback, not a final DOE objective.

## Recommended CAESES-Native Geometry Branch

Keep CAESES as the geometry master and add the fairing as native parametric geometry, preferably as a separate scope/body from the rotating propeller body so Ansys can classify surfaces cleanly.

Machine-readable gate artifacts:

- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_OUTBOARD_GEARCASE_NOSECONE_BRANCH_20260530.json`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_OUTBOARD_GEARCASE_NOSECONE_BRANCH_20260530.csv`

Suggested top-level parameters:

| Parameter | Starting value | Purpose |
|---|---:|---|
| `GEARCASE_ENABLE` | `1` | Toggle the simplified outboard fairing branch. |
| `GEARCASE_BULLET_RADIUS` | `RADIUS * RADIUS_HUB_NORMALIZED` | Match the 4.5 in hub radius, about `57.15 mm` for this target. |
| `GEARCASE_NOSE_LENGTH` | `1.0-1.5 * 2 * GEARCASE_BULLET_RADIUS` | Smooth upstream bullet length. |
| `GEARCASE_TIP_RADIUS` | `3-8 mm` | Avoid a mathematical point at the nose. |
| `GEARCASE_BLEND_RADIUS` | `5-10 mm` | Blend bullet/fairing into the hub-region body. |
| `HUB_AFT_ROUNDING` | `5-10 mm` | Avoid a hard aft hub shoulder if present. |
| `TIP_PARAMETER` | `0.08-0.12` first sweep, `0.15` fallback | User-observed clean range for blade-tip geometry. |

Axis convention for the current positive-axis pipeline: CAESES source `+Z` maps to Fluent `+X`, and the water moves from `-X` to `+X`. Therefore the upstream nose/fairing extension should point toward CAESES source `-Z` for this branch.

## CAESES Build Checklist

1. Start from the current user-cleaned `TIP_PARAMETER=0.15` CAESES file, with one timestamped backup before edits.
2. Add the nose/fairing in CAESES as an explicit parametric feature or feature-definition scope, not as an Ansys-only CAD repair.
3. Keep the fairing body/surfaces separately selectable from `02_solid|blade` and the rotating hub so the Ansys side can recover `gearcase_wall`.
4. Preserve a smooth finite nose radius and avoid any exposed planar axial face normal to the flow.
5. Keep the center bore/exhaust only if it is physically intended for the outboard model; otherwise suppress or cap it smoothly for the first CFD baseline.
6. Export both STEP and SAT from CAESES and keep the `.fdb`, `.fsc`, and export logs together in one branch folder.

## Rotating Versus Stationary Surfaces

If the shape is only a rounded prop-hub cap, it can remain part of the rotating propeller body. If it is intended to emulate the outboard gearcase/lower-unit bullet, it should be exported or partitioned as a stationary body/wall and not included in shaft torque.

For the gearcase-emulation branch, the rotating MRF region should enclose the propeller blades and rotating hub only. The stationary fairing/gearcase should live in the stationary fluid region, or the model must explicitly document any stationary-wall-in-rotating-zone treatment before solving.

Required CFD reporting groups:

| Group | Motion | Report use |
|---|---|---|
| `prop_blade_wall` | rotating/MRF relative wall | prop thrust and shaft torque |
| `prop_hub_wall` | rotating/MRF relative wall | prop hub contribution, reported separately |
| `gearcase_wall` | stationary wall | system drag/thrust only, not shaft torque |
| `full_system_wall` | mixed | total axial force for system-level comparison |

## Acceptance Gate Before CFD DOE

Do not start DOE/RSO until this branch passes these gates:

1. CAESES source readback confirms diameter `15 in`, nominal pitch `23 in` at the selected reference station, `NOB=3`, hub diameter `4.5 in`, and the chosen `TIP_PARAMETER`.
2. STEP/SAT topology has one valid prop body plus the intended fairing body or clean partitions, with no unexpected zero-length edges or non-manifold contacts.
3. Fluent import preserves or reconstructs wall groups for blades, rotating hub, and stationary gearcase/fairing.
4. MRF setup reports blade/hub/gearcase loads separately and keeps shaft torque integration on rotating surfaces only.
5. Short MRF gate passes mass balance and monitor trend checks before any long convergence.
6. Wall-function mesh quality is explicitly accepted or repaired; the current y+ p95 around `749` still blocks DOE.

## Next Action

Create a CAESES-native fairing branch from the current user-cleaned `TIP_PARAMETER=0.15` file, preferably with `TIP_PARAMETER=0.10` for the first fairing candidate if the geometry remains clean. Export both STEP and SAT, then rerun the topology, wall-label, mesh, and short MRF acceptance gates with separate prop and gearcase load reports.
