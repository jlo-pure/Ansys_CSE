# CAESES 4.4 TIP0.15 ACT Scope Export Contract

Status: `ACT_SCOPE_EXPORT_CONTRACT_READY_FOR_COMBINED_INSTALLED_SCOPE`

Template:

`C:\AI_projects\Ansys_CSE\tools\caeses44-ansys-act-scope-export-contract.fsc`

## Decision

There are now two geometry handoff paths, and they should stay separate:

- Workbench ACT path: one CAESES export scope with `exportSat`.
- Direct Fluent/PyFluent diagnostic path: STEP remains the direct PyFluent/open-water diagnostic path, with sidecars retained for standalone geometry/domain checks.

The installed CAESES help is explicit that the ANSYS ACT app geometry export is configured through scopes, that all exported objects should be placed into a single scope, and that `exportSat` preserves colors/patch identifiers as named selections. For installed outboard CFD, the Workbench geometry cell should therefore import one combined installed SAT, not a prop-only SAT plus disconnected sidecars.

## Required Exports

| Export | CAESES object/scope | Motion | Status |
|---|---|---|---|
| `installed_propeller_final.sat` | `|02_solid|ansys_installed_export` containing `|02_solid|final` and `|02_solid|gearcase:gearcase_final` | mixed installed geometry | required next scope |
| `propeller_final.sat` | `|02_solid|final` | rotating | available sidecar |
| `gearcase_final.sat` | `|02_solid|gearcase:gearcase_final` | stationary | available sidecar |
| `propeller_final.step` | `|02_solid|final` | rotating | available diagnostic |
| `gearcase_final.step` | `|02_solid|gearcase:gearcase_final` | stationary | available diagnostic |

## Current Gap

The current post-gearcase ACT no-solve runs prove `P1-P13` readback and regenerate propeller/gearcase sidecars. The Workbench geometry cell still points at `propeller_final.sat`, so it is not yet the installed propeller-plus-gearcase geometry needed for meshing.

## Required Stable Identifiers

Use CAESES BRep colors/custom names so downstream ANSYS meshing can recover stable surface names:

- `prop_blade_wall`
- `prop_hub_wall`
- `gearcase_wall`
- `mrf_interface`
- `inlet`
- `outlet`
- `farfield`

## Next Gate

Create or verify a CAESES scope such as `|02_solid|ansys_installed_export` that contains `|02_solid|final` and `|02_solid|gearcase:gearcase_final`, configure that scope to export `installed_propeller_final.sat` with `exportSat`, then refresh the copied Workbench ACT bridge. Only after ANSYS sees the combined installed geometry with stable named selections should meshing start.

## Industry Check

For an outboard-system branch, the fairing/gearcase is stationary and separately reportable. It should not be merged into shaft torque. DOE/RSO remains blocked until combined ACT geometry, object-path, stationary-domain, wall-zone, mesh/y+, signed-MRF, separated-reporting, and reference-data validation gates pass.
