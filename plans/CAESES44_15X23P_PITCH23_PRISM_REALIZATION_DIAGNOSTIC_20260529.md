# CAESES 15x23p Pitch23 Prism Realization Diagnostic - 2026-05-29

## Decision

Reject the current repaired pitch23 Fluent meshes for DOE/RSO and for long MRF convergence attempts. Fluent is creating scoped prism controls and writing boundary-layer flags, but the solver-side wall-distance and y+ evidence does not show first-height realization on the prop wall.

Industry-standard reason: a wall-resolved SST propeller study needs proof that the wall-adjacent mesh actually matches the requested near-wall treatment. The current data proves the opposite: reducing requested `FirstHeight` from `0.10 mm` to `0.05 mm` to `0.03 mm` does not monotonically reduce the solver wall-distance or y+.

## Evidence Table

| Variant | Mesh status | FH request (mm) | BL layers | Stair-step max | y+ p95 | y+ area mean | wall-distance p95 (mm) | p95/FH | absKT | eta0 | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Uniform FH 0.10 mm baseline | FAIL_REALIZATION | 0.1 | 2 | 51 | 608.9 | 476.1 | 0.9264 | 9.264 | 1.617 | 1.148 | Requested first height is not realized closely enough for wall-resolved SST. |
| Uniform FH 0.05 mm controlled | FAIL_REALIZATION | 0.05 | 2 | 49 | 432.6 | 365.6 | 0.8979 | 17.96 | 0.7671 | 1.119 | Requested first height is not realized closely enough for wall-resolved SST. |
| Uniform FH 0.03 mm controlled | FAIL_REALIZATION | 0.03 | 2 | 49 | 445.2 | 376.8 | 0.9264 | 30.88 | 0.768 | 1.12 | Requested first height is not realized closely enough for wall-resolved SST. |
| Uniform FH 0.05 mm fine surface mesh | REJECT_MESH | 0.05 | 3 | 102 |  |  |  |  |  |  | Volume mesh did not complete; do not solve. |

## What Fluent Proved

- The meshing workflow did create scoped prism controls on the prop-wall zone and accepted `mesh/scoped-prisms/growth-options` with `Fix First Height=yes`, gap factor `0.5`, max aspect ratio `80`, quality method `skewness`, and stair-step threshold `0.05` for the controlled 0.05/0.03 mm meshes.
- The mesh files include boundary-layer flags, and the solver reads those flags back. This means the failure is not simply that the BL task was skipped.
- Both controlled meshes report `Stair-stepping of all boundary layers occurred at 49 locations` in the volume-mesh task evidence. The detailed transcript also records prism stair-step passes before and during volume meshing.
- The failed fine attempt (`SurfaceMaxSize=30 mm`, `SurfaceMinSize=0.5 mm`, `3` layers at `0.05 mm`) is not a valid escape path: volume meshing stopped on `39` non-manifold point contacts.

## Why This Fails The Gate

The solver field `cell-wall-distance` on wall faces is a wall-adjacent distance proxy, not a CAD-measured prism thickness. Even with that caveat, it must move in the right direction when first height is changed. It does not. The 0.03 mm mesh has p95 wall distance `0.926 mm`, effectively the same as the 0.10 mm baseline and worse than the 0.05 mm mesh. That is about `31x` the requested first height, or about `62x` the expected half-height-to-cell-center scale.

The y+ trend agrees: p95 y+ remains in the `430-610` range across these variants. This is not acceptable for wall-resolved SST, and it is not a stable basis for DOE response surfaces.

## Primary-Source Cross-Check

- PyFluent documents boundary-layer controls as prism/inflation elements with `first_height`, `prism_layers`, and growth rate inputs: https://fluent.docs.pyansys.com/version/stable/api/meshing/datamodel/meshing_workflow/application/define_boundary_layer_controls/define_boundary_layer_controls_contents.html
- PyFluent/Fluent TUI documents `mesh/scoped-prisms/growth-options` as the control for Fix First Height, gap factor, max aspect ratio, prism quality method, and stair-step threshold: https://fluent.docs.pyansys.com/version/stable/api/meshing/tui/mesh/scoped_prisms/scoped_prisms_contents.html
- Fluent 2025 R2 Text Command List documents the same `mesh/scoped-prisms/list`, `growth-options`, and `set-advanced-controls` commands and notes automatic stair-stepping based on proximity/quality limits.

## Next Gate

Stop shrinking first height in the same branch. The next defensible branch is one of:

1. Rerun the mesh with explicit scoped-prism advanced controls that reduce/diagnose stair-stepping, then rerun the wall-distance/y+ diagnostic before any MRF convergence.
2. Switch intentionally to a wall-function mesh setup and document the turbulence model/near-wall treatment target, then validate coefficients by grid sensitivity instead of pretending this is wall-resolved.
3. Repair the CAESES/source STEP local tip/root topology so a finer surface mesh and stable prism layers can survive volume meshing.

## Artifact Paths

- CSV: `CAESES44_15X23P_PITCH23_PRISM_REALIZATION_DIAGNOSTIC_20260529.csv`
- JSON: `CAESES44_15X23P_PITCH23_PRISM_REALIZATION_DIAGNOSTIC_20260529.json`
