# CAESES44 Current Branch Wall Native Load Inventory Gate - 2026-06-04

Status: `CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_REVIEW_PRESSURE_DOMAIN`

## Decision

The native wall inventory did not identify a large unclassified wall-load accounting error. The blocker remains the multi-MPa pressure field itself.

## Key Evidence

- Summary: `C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_wall_native_load_inventory_after_shadowpair_repair_20260604_001\caeses44_wall_native_load_inventory_summary.json`
- Selected wall count: `32`
- Prop / gearcase pressure Fx: `-100190.003326` / `98244.5761078 N`
- Top unclassified abs pressure Fx: `25.611566713 N`
- Top unclassified share of prop abs pressure Fx: `0.000255629961701`

## Top Walls

| Surface | Class | Pressure Fx N | Area m2 | Wall motion |
|---|---:|---:|---:|---|
| `rotating_fluid-solid:1-stationary_fluid-solid_336` | `gearcase` | `98244.5761078` | `0.0100643262824` | `Moving Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_337` | `prop_coefficient` | `-72402.6474052` | `0.10302698` | `Moving Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_337:005` | `prop_coefficient` | `-27787.3559204` | `0.0584316748496` | `Moving Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_334` | `numbered_wall` | `25.611566713` | `3.39787929093e-06` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_53` | `numbered_wall` | `22.8296510022` | `3.16800984352e-06` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_55` | `numbered_wall` | `21.7871846378` | `3.06265278478e-06` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_294` | `numbered_wall` | `19.9725317308` | `3.19947562084e-06` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_295` | `numbered_wall` | `15.7372163726` | `2.35621964113e-06` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_298` | `numbered_wall` | `14.9287764965` | `2.64688677665e-06` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_51` | `numbered_wall` | `6.11863912308` | `8.12323797543e-07` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_5` | `numbered_wall` | `5.727574615` | `7.39166383396e-07` | `Stationary Wall` |
| `rotating_fluid-solid:1-stationary_fluid-solid_54` | `numbered_wall` | `5.72203313652` | `5.96746482208e-07` | `Stationary Wall` |

## Next Gate

`pressure_domain_interface_coupling_or_numerics_audit`

The selected wall-load accounting is not dominated by unclassified wall surfaces. Audit interior/interface coupling, pressure outlet/farfield treatment, and conservative pressure-velocity controls before another solve.
