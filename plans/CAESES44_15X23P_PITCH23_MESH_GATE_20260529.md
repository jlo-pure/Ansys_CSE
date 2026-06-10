# CAESES 15x23p Pitch23 Mesh Gate - 2026-05-29

## Status

Status: `PITCH23_STEP_DOMAIN_MESH_GATE_PASS`

This gate checks the repaired source-pitch CAESES branch before any MRF or DOE/RSO work.

## Inputs

- CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Repaired prop STEP: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller_15x23p_pitch23_direct_curve.step`
- Local repaired prop copy: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_pitch_delta_inplace_20260529_001\propeller_15x23p_pitch23_direct_curve.step`
- Source pitch proof: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_SOURCE_SECTION_AUDIT_PITCH23_20260529.md`

## FreeCAD STEP Topology

- Topology JSON: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_PITCH23_TOPOLOGY_GATE_20260529.json`
- Topology CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_PITCH23_TOPOLOGY_GATE_20260529.csv`

| Metric | Value |
|---|---:|
| Valid solid | `true` |
| Solids | `1` |
| Faces | `27` |
| Edges | `61` |
| Min face area | `66.97955483076211 mm2` |
| Edges below `0.1 mm` | `3` |

The repaired STEP remains a valid single solid, but it still carries the known singular CAESES tip edges. That is a mesh-gate caveat, not a DOE/RSO acceptance.

## Open-Water Domain

- Domain run: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_pitch23_openwater_ztox_20260529_001`
- Domain STEP: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_pitch23_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain.step`
- Domain summary: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_pitch23_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain_summary.json`

Settings:

- Source prop axis `Z -> +X`
- Diameter `381.0 mm`
- Upstream `3D`, downstream `4D`, outer radius `4D`
- Rotating region radius `0.65D`, half length `0.60D`
- Exported objects: `stationary_fluid`, `rotating_fluid`

## Fluent Mesh Gate

- Mesh run: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001`
- Remote mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- Mesh-check diagnostic: `C:\AI_projects\Ansys_CSE\pyfluent_mesh_check_runs\caeses44_pitch23_meshcheck_diag_20260529_001`

Settings:

- Fluent 2025 R2, 6 cores for meshing based on the prior `361k` mesh estimate
- Nonconformal workflow
- Surface mesh `g60`: max `60 mm`, min `1 mm`
- Volume max cell length request `220 mm` with Fluent hex max size `128 mm`
- Uniform boundary layer: `2` layers, first height `0.10 mm`, rate `1.2`
- Boundary layer scoped to `rotating_fluid-solid:16`
- Scoped prism growth options: fix first height, gap factor `0.5`, max aspect ratio `80`, skewness threshold `0.05`
- Improve Volume Mesh: Orthogonal quality limit `0.04`, `10` iterations, ignore feature `yes`

Results:

| Metric | Value |
|---|---:|
| Import success | `true` |
| Surface mesh success | `true` |
| Volume mesh success | `true` |
| Cell count | `358871` |
| Volume zones | `89435 + 269436 mixed cells` |
| Mesh-check tiny-face warning | `false` |
| Min face area | `1.537639e-13 m2` |
| Faces with too-small area | `0` |
| Faces adjacent to negative-volume cells | `0` |
| Faces adjacent to bad-quality cells | `0` |
| Left-handed mesh-interface faces | `0` |

The generated mesh passes the same Ansys import/volume-mesh/solver-read mesh-check gate that blocked earlier branches. Under the current core rule, future solver runs from this mesh should use `floor(358871 / 60000) = 5` cores, capped by `12`.

## Industry-Standard Decision

Accept this as a geometry/topology/mesh gate pass for a short real-operating-point MRF smoke only. Do not start DOE or RSO from it yet. The next gate is a short, monitored MRF run at `29 mph` and `1520 rpm`, using the existing corrected-axis/fluent setup conventions and `5` cores from the actual cell count.
