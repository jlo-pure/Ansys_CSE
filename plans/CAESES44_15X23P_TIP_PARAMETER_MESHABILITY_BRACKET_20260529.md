# CAESES 4.4 15x23P Tip-Parameter Meshability Bracket - 2026-05-29

## Scope

Bracket the user-observed clean-looking `TIP_PARAMETER=0.08-0.12` range against the same STEP topology, open-water domain, and Fluent Meshing gates used by the current `TIP_PARAMETER=0.15` baseline.

This is a CFD-readiness check, not a visual CAESES check. The geometry can look acceptable in CAESES and still fail Fluent because the blade tip/trailing-edge topology creates surface skewness, duplicate fronts, or rotating-domain tet initialization failures.

## Fixed Geometry Controls

- Source baseline: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- `RADIUS=190.5`
- `NOB=3`
- `RADIUS_HUB_NORMALIZED=0.30`
- `CHORD_AT_HUB=0.4985`
- `PITCH_DELTA=0.47855287`
- `SKEW_TIP=0.30`
- `RAKE_TIP=0.15`
- `TIP_SMOOTHING=0.20`

## Branches Tested

| TIP_PARAMETER | STEP/topology gate | Domain gate | Fluent meshing gate | Diagnostic |
|---:|---|---|---|---|
| `0.10` | Valid STEP, 1 solid, 27 faces, 61 edges, no tiny faces | Pass | Fail at volume mesh | rotating region failed to get cells; tet initialization failed from duplicate/intersecting entities |
| `0.12` | Valid STEP, 1 solid, 27 faces, 61 edges, no tiny faces | Pass | Fail before volume mesh | Fluent reports max surface skewness `1.0` and recommends CAD chamfering for very sharp trailing edges |
| `0.14` | Valid STEP, 1 solid, 27 faces, 61 edges, no tiny faces | Pass | Fail at volume mesh | surface quality improves to max skewness `0.80`, but rotating region still fails tet initialization from duplicate/intersecting entities |
| `0.15` | Previously accepted active branch | Pass | Pass | `346328` cells, 2 cell zones, min orthogonal quality `0.048`, volume mesh file `47131780` bytes |

## Evidence

- `TIP_PARAMETER=0.10`:
  - CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_tip010_smooth020_20260529_001\propeller.fdb`
  - Source audit: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP010_SOURCE_SECTION_AUDIT_20260529.md`
  - Topology: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP010_TOPOLOGY_GATE_20260529.json`
  - Fluent gate: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_tip010_ztox_no_bl_volume_mesh_20260529_001\openprop_pyfluent_step_summary.json`
- `TIP_PARAMETER=0.12`:
  - CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_tip012_smooth020_20260529_001\propeller.fdb`
  - Topology: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP012_TOPOLOGY_GATE_20260529.json`
  - Fluent gate: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_tip012_ztox_no_bl_volume_mesh_20260529_001\openprop_pyfluent_step_summary.json`
- `TIP_PARAMETER=0.14`:
  - CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
  - Topology: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP014_TOPOLOGY_GATE_20260529.json`
  - Domain: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_15x23p_tip014_openwater_domain_20260529_001\caeses44_15x23p_openwater_domain_summary.json`
  - Fluent gate: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_tip014_ztox_no_bl_volume_mesh_20260529_001\openprop_pyfluent_step_summary.json`
- `TIP_PARAMETER=0.15`:
  - Active CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
  - Fluent gate: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_user_tip015_ztox_no_bl_volume_mesh_20260529_001\openprop_pyfluent_step_summary.json`

## Decision

`TIP_PARAMETER=0.08-0.12` may be visually cleaner, but it is not currently CFD-meshable through the automated Fluent Meshing route. `TIP_PARAMETER=0.14` is closer but still fails the rotating-fluid volume mesh. The practical lower bound for the current CAESES STEP -> FreeCAD domain -> Fluent Meshing path is therefore `TIP_PARAMETER=0.15`.

Industry-standard implication: do not include `TIP_PARAMETER < 0.15` in DOE/RSO until a CAD repair/chamfer gate proves the rotating fluid volume mesh. Visual CAESES inspection is not enough; every geometry variant must pass topology, watertight surface mesh, rotating/stationary volume mesh, and then CFD load/convergence gates before ranking.

## Next Gate

Use `TIP_PARAMETER=0.15` as the CFD baseline while treating lower-tip variants as manual CAD-repair candidates. The next productive CFD step is not another lower-tip MRF run; it is either:

1. Manually repair/chamfer the lower-tip CAESES geometry and rerun this bracket, or
2. Continue with `TIP_PARAMETER=0.15` and focus on the solver/load anomaly using converged MRF/grid-validation evidence.
