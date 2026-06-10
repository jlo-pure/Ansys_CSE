# CAESES 15x23P Native CFD-Ready Geometry Gate - 2026-05-29

## Decision

Use the current native CAESES file as the CFD geometry source. Do not promote the larger native `TIP_PARAMETER` candidates, even though they look cleaner in CAD, because Fluent's solver-read mesh check rejects them with too-small interior faces.

Active CAESES file:

`C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`

Accepted source parameters:

| Parameter | Value | Role |
|---|---:|---|
| `RADIUS` | `190.5 mm` | 15 in diameter anchor |
| `NOB` | `3` | blade count |
| `RADIUS_HUB_NORMALIZED` | `0.30` | 4.5 in hub ratio anchor |
| `PITCH_DELTA` | `0.47855286751601` | repaired direct source curve for 23P |
| `SKEW_TIP` | `0.30` | swept-back blade planform |
| `RAKE_TIP` | `0.15` | promoted native rake-tip control |
| `TIP_SMOOTHING` | `0.15` | native feature-definition smoothing knob |
| `TIP_PARAMETER` | `0.05` | hidden CAESES tip trim; keep at current value |

## Evidence

Headless CAESES command probe:

`caeses_runs\caeses44_native_command_probe_20260529_001`

Tip matrix exports:

`plans\CAESES44_15X23P_NATIVE_TIP_MATRIX_EXPORT_20260529.csv`

CAD topology audit:

`plans\CAESES44_15X23P_NATIVE_TIP_MATRIX_TOPOLOGY_20260529.csv`

Fluent solver-read geometry gate:

`plans\CAESES44_15X23P_NATIVE_CFD_READY_GEOMETRY_GATE_20260529.csv`

## Native Tip Candidate Results

| Case | CAD result | Fluent solver-read mesh check | Decision |
|---|---|---|---|
| `TIP_PARAMETER=0.05`, `TIP_SMOOTHING=0.15` | valid single solid; `27` faces, `61` edges, `3` sub-0.1 mm tip edges, min tip face `66.98 mm^2` | passes; `358871` cells, min face area `1.537639e-13 m^2`, no tiny-face warning, no mesh-check failure | Accept as current CFD-ready native geometry |
| `TIP_PARAMETER=0.075`, `TIP_SMOOTHING=0.15` | valid single solid; min tip face improves to `176.61 mm^2` | rejects; `358296` cells, min face area `1.146341e-14 m^2`, tiny-face warning, mesh check failed | Reject |
| `TIP_PARAMETER=0.10`, `TIP_SMOOTHING=0.15` | valid single solid; min tip face improves to `348.88 mm^2` | rejects; `355782` cells, min face area `2.048809e-14 m^2`, tiny-face warning, mesh check failed | Reject |

The larger `TIP_PARAMETER` values improve the visible/local CAD tip face area, but they create tiny interior faces in Fluent after the open-water domain and volume mesh are built. That is a CFD gate failure, not a visual preference.

## Industry-Standard Sanity Check

For this workflow, the geometry acceptance gate is:

1. Source parameters are native and readable in CAESES.
2. STEP export is a valid single solid.
3. Open-water domain generation succeeds.
4. Fluent Meshing writes the volume mesh.
5. Fluent solver can read and check the mesh without tiny-face or failed mesh-check warnings.

This is the right ordering for a propeller CFD/DOE pipeline because the optimizer must not rank designs that only look clean in CAD but fail the actual solver mesh. The current `TIP_PARAMETER=0.05`, `TIP_SMOOTHING=0.15` native geometry is the only tested native-tip candidate that passes all five gates.

## Current CFD Path

Use the already accepted mesh branch for the next setup-stabilization work:

`pyfluent_step_runs\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001`

Remote volume mesh:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5`

Solver-read diagnostic:

`pyfluent_mesh_check_runs\caeses44_pitch23_meshcheck_diag_20260529_001`

Core rule for this mesh: `floor(358871 / 60000) = 5`, so use `5` Fluent cores unless a later mesh has a different element count.

## Next Step

Proceed with CFD setup stabilization from the accepted native geometry. Do not start DOE/RSO and do not spend more time on `TIP_PARAMETER=0.075/0.10` unless a later CAESES-native feature edit removes the Fluent tiny-face failure.

The immediate CFD branch should use conservative wall-function-appropriate setup and monitored short continuation chunks from the accepted mesh until thrust, torque, mass balance, and residuals settle.
