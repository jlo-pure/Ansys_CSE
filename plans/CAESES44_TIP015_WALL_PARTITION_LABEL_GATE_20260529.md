# CAESES 4.4 Tip015 Wall-Partition Label Gate

Date: 2026-05-29

## Context

Current geometry baseline:

- CAESES file: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Open-water STEP: `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain.step`
- Current controls: `TIP_PARAMETER=0.15`, `TIP_SMOOTHING=0.20`, `PITCH_DELTA=0.47855286751601`, `RAKE_TIP=0.15`, `SKEW_TIP=0.30`

The prior MRF screen is not acceptable for DOE/RSO because Fluent sees one combined rotating wall (`rotating_fluid-solid:16`) and reports nonphysical pressure-dominated loading. Industry-standard propeller CFD needs stable blade/hub wall identity for mesh controls and force/torque reporting before ranking designs.

## New Tools

Added:

- `tools\build-caeses44-wall-partition-label-step-freecad.py`
- `tools\build-caeses44-wall-partition-label-step.ps1`

Purpose:

1. Start from the already-generated CAESES open-water fluid-domain STEP.
2. Classify the `rotating_fluid` BRep faces into:
   - `mrf_interface`
   - `prop_hub_wall`
   - `prop_blade_wall`
3. Optionally export detached diagnostic label surfaces to test Fluent label preservation without consuming a CAESES license.

Syntax checks:

- PowerShell parse: pass
- Python compile: pass

## FreeCAD Wall Classification

Run:

```powershell
.\tools\build-caeses44-wall-partition-label-step.ps1 `
  -DomainStep 'C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain.step' `
  -RunId 'caeses44_user_tip015_wall_partition_labels_20260529_001' `
  -ExportDetachedLabelSurfaces `
  -PassThru
```

Output:

- `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_wall_partition_labels_20260529_001\caeses44_15x23p_wall_partition_label_summary.json`
- `C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_wall_partition_labels_20260529_001\caeses44_15x23p_wall_partition_label_surfaces.step`

Result:

- Status: pass
- Rotating-fluid faces: `30`
- MRF interface faces: `3`
- Hub-wall faces: `8`
- Blade-wall faces: `19`
- Prop wall area: `159272.6369 mm2`
- Exported STEP objects:
  - `stationary_fluid`
  - `rotating_fluid`
  - `mrf_interface`
  - `prop_hub_wall`
  - `prop_blade_wall`
  - `prop_wall_all`

Interpretation: the existing CAESES fluid-domain BRep already contains enough face information to separate hub and blade wall patches geometrically. The blocker is preserving those partitions as solver-valid mesh zones without adding coincident or overlapping geometry.

## Fluent Surface-Only Label Check

Remote candidate:

- `C:\Users\ohara\codex_cse_runs\openprop_candidates\caeses44_user_tip015_wall_partition_labels_20260529_001\caeses44_15x23p_wall_partition_label_surfaces.step`

Run:

```powershell
.\tools\invoke-openprop-pyfluent-step-smoke.ps1 `
  -CandidateRemoteDir 'C:\Users\ohara\codex_cse_runs\openprop_candidates\caeses44_user_tip015_wall_partition_labels_20260529_001' `
  -StepFileName 'caeses44_15x23p_wall_partition_label_surfaces.step' `
  -RunId 'caeses44_user_tip015_wall_partition_labels_surface_g30_20260529_001' `
  -SurfaceMaxSize 30 `
  -SurfaceMinSize 2.0 `
  -ProcessorCount 5 `
  -TimeoutSec 900 `
  -PassThru
```

Output:

- `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_user_tip015_wall_partition_labels_surface_g30_20260529_001`

Result:

- Import: pass
- Surface mesh: pass
- Volume mesh: not requested
- Fluent `OriginalZones` included:
  - `stationary_fluid-solid`
  - `rotating_fluid-solid`
  - `mrf_interface-solid`
  - `prop_hub_wall-surface`
  - `prop_hub_wall-surface-2-`
  - `prop_hub_wall-surface-3-`
  - `prop_hub_wall-surface-4-`
  - `prop_blade_wall-surface`
  - `prop_blade_wall-surface-2-`
  - `prop_wall_all-solid`

Interpretation: Fluent can read the diagnostic wall-label surfaces and preserve useful names through import/surface mesh.

## Volume-Mesh Controls

### Nonconformal Volume Mesh

Run:

- `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_user_tip015_wall_partition_labels_vol_g30v250_20260529_001`

Result:

- Import: pass
- Surface mesh: pass
- Describe Geometry: fail
- Error: non-connected surface bodies are not supported in nonconformal setup.

Key error:

```text
Non-connected surface bodies; (prop_hub_wall-surface ... prop_blade_wall-surface-2-) are not supported in a Non-conformal setup.
Either try the Share Topology task or connect the surface body to adjacent bodies in CAD.
```

### Conformal / Share-Topology Control

Run:

- `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_user_tip015_wall_partition_labels_vol_conformal_g30v250_20260529_001`

Result:

- Import: pass
- Surface mesh: pass
- Describe Geometry: pass
- Update Boundaries: fail
- Volume mesh: fail

Key transcript evidence:

- `Gaps removed between prop_wall_all-solid and rotating_fluid-solid`
- `Warning: Dihedral limit violations or self-intersections found, undoing join.`
- `Error at Node 0: Mesh topology corrupted (v-m-v-w)`
- `Error at Node 0: SIGSEGV(segmentation violation)`

Interpretation: detached/coincident label sheets preserve names, but they are not solver-valid geometry for the volume mesh. This matches the earlier OpenProp side-label evidence and rejects detached wall-label sheets as a CFD branch.

## Industry-Standard Decision

Detached diagnostic label sheets are useful to prove face classification and Fluent label handling, but they are not an acceptable CFD geometry strategy. A production propeller CFD workflow should not rely on coincident surface sheets, overlapping prop solids, or volume meshes that require topology recovery around duplicate faces.

The next defensible path is one of:

1. Create true face-level named selections on the actual `rotating_fluid` BRep faces in an ANSYS-native geometry container that the Mesh/Fluent path can attach.
2. Create true imprinted/partitioned wall faces in the rotating-fluid body itself, not detached duplicate faces.
3. If solver wall zones cannot be preserved pre-mesh, keep the fluid-only mesh path and compute blade/hub force partitions by face-coordinate post-processing only as a diagnostic/reporting workaround, not as a DOE/RSO-ready mesh-control path.

This aligns with current CAESES guidance that the Workbench App should drive CAESES design variables and transfer boundary definitions/named selections into Workbench, and with PyAnsys Geometry support for explicit face-level named selections. The current missing piece is a mesh-readable native transfer that preserves those face selections without adding coincident geometry.

## References Checked

- CAESES Workbench App documentation: `https://docs.caeses.com/tutorials/integrations/ansys-workbench-app/`
- PyAnsys Geometry `Design.create_named_selection`: `https://geometry.docs.pyansys.com/version/stable/api/ansys/geometry/core/designer/design/Design.html`
- PyAnsys Geometry modeling example for named selections: `https://geometry.docs.pyansys.com/version/stable/examples/01_getting_started/04_modeling.html`

## Next Gate

Do not run MRF/DOE/RSO on the detached-label branch.

Next useful work:

1. Retry the current CAESES ACT prep once one CAESES slot is free.
2. In parallel, update the PyAnsys/Discovery named-selection probe to try a PMDB/native export route for the current CAESES open-water STEP, because prior DSCO-to-Mesh transfer failed but PMDB may be a more mesh-readable native handoff.
3. If PMDB fails, prototype a true imprinted wall-partition body, not detached label surfaces.

No Fluent, Cortex, or PyFluent processes were left running after this gate.
