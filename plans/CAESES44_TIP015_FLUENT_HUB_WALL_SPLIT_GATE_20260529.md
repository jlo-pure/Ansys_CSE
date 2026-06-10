# CAESES 4.4 Tip 0.15 Fluent Hub/Blade Wall Split Gate - 2026-05-29

## Scope

Validate a Fluent-native way to recover hub/blade wall identity from the current CAESES 4.4 `TIP_PARAMETER=0.15` full-domain propeller mesh after STEP/DSCO/PMDB named-selection transfer proved unsuitable for Workbench/Fluent CFD handoff.

## Current Geometry

- CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Current verified controls:
  - `RADIUS=190.5`
  - `NOB=3`
  - `RADIUS_HUB_NORMALIZED=0.30`
  - `PITCH_DELTA=0.47855286751601`
  - `SKEW_TIP=0.30`
  - `RAKE_TIP=0.15`
  - `TIP_PARAMETER=0.15`
  - `TIP_SMOOTHING=0.20`
- User note for future DOE: `TIP_PARAMETER=0.08-0.12` appears likely to be a safer geometry band. Keep `0.15` as a manually verified handoff geometry, not the initial broad DOE range.

## Documentation Check

Local Fluent documentation supports the approach:

- `Ansys_Fluent_Text_Command_List.pdf` lists `boundary/separate/sep-face-zone-by-mark`, described as separating a boundary face zone by moving marked faces to a new zone.
- `Ansys_Fluent_Users_Guide.pdf`, section 6.12.2.1, states face zones can be separated by cell registers. Section 36.2.1 states region cell registers can be cylinders defined by axis endpoints and radius.

This is acceptable as a solver-native deterministic boundary-zone repair after meshing. It is less ideal than source CAD face labels, but it is more robust than detached labeling surfaces and does not introduce overlapping solids.

## Probe Evidence

Probe script:

- `C:\AI_projects\Ansys_CSE\tools\probe-fluent-wall-zone-split.py`

No-solve introspection gate:

- Local: `C:\AI_projects\Ansys_CSE\pyfluent_wall_split_probe\caeses44_user_tip015_wall_split_introspect_20260529_004\fluent_wall_zone_split_probe_summary.json`
- Fluent 2025 R2 generated settings expose:
  - `settings.mesh.modify_zones.sep_face_zone_mark(face_zone_name, register_name, move_faces)`
  - `settings.mesh.modify_zones.sep_cell_zone_mark(cell_zone_name, register, move_faces)`
  - `settings.solution.cell_registers.create(name)`

Cylinder register schema:

```json
{
  "option": "cylinder",
  "cylinder": {
    "axis_begin": [-0.12, 0.0, 0.0],
    "axis_end": [0.12, 0.0, 0.0],
    "radius": 0.06,
    "inside": true
  }
}
```

No-solve split probes on the current volume mesh:

- `radius=0.075 m`: split areas `0.0788589 m^2` and `0.0794315 m^2`; too broad for hub-only.
- `radius=0.065 m`: split areas `0.0836854 m^2` and `0.0746050 m^2`.
- `radius=0.060 m`: split areas `0.0861700 m^2` and `0.0721204 m^2`.

Decision: use `0.060 m` as the initial deterministic hub/root split. It is close to the physical `4.5 in` hub radius (`0.05715 m`) with enough tolerance for adjacent fluid-cell centroids.

## Production Gate

Updated tools:

- `C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py`
- `C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1`

New optional runner controls:

- Python: `--split-prop-wall-hub-register`
- PowerShell: `-SplitPropWallHubRegister`
- Defaults:
  - register name: `prop_hub_axis_cells`
  - cylinder radius: `0.060 m`
  - axis: `[-0.12, 0, 0]` to `[0.12, 0, 0]`

Verification run:

- Local: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_mrf_setup_gate_20260529_001\openprop_pyfluent_mrf_summary.json`
- Remote: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_hubsplit_mrf_setup_gate_20260529_001`
- Iterations: `0` after hybrid initialization/report setup
- Processor count: `2`
- Result: `success=True`

Final Fluent wall map:

```json
{
  "propWalls": [
    "rotating_fluid-solid:16",
    "rotating_fluid-solid:16:003"
  ],
  "propHubWalls": [
    "rotating_fluid-solid:16:003"
  ],
  "propBladeWalls": [
    "rotating_fluid-solid:16"
  ]
}
```

Wall areas:

- Blade wall candidate: `rotating_fluid-solid:16`, `0.08617001445278408 m^2`
- Hub/root wall candidate: `rotating_fluid-solid:16:003`, `0.07212038344248961 m^2`

The force and moment reports still use the combined `propWalls` list, so total load definitions remain unchanged. The split adds deterministic hub/blade attribution and gives future setup/monitor checks better wall-zone structure.

## Industry-Standard Decision

This is a valid setup gate, not a CFD performance validation. It unblocks a robust Fluent-side wall identity path for the current full-360 workflow, but DOE/RSO remains blocked until:

1. A wall-function or wall-resolved mesh strategy is explicitly selected and y+/wall-distance behavior is proven.
2. A short MRF run with monitor convergence and mass-balance gates returns physically plausible open-water coefficients.
3. Mesh sensitivity is rerun on the accepted geometry/setup.

Next recommended gate: run a short wall-function MRF screen from the `TIP_PARAMETER=0.15` geometry with the hub/blade split enabled, using conservative first-order startup and mass-balance stop criteria.
