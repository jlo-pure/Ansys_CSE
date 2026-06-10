# CAESES 15x23p Pitch23 Prism Advanced-Control Probe - 2026-05-29

## Decision

Reject the current advanced scoped-prism branch for DOE/RSO and for long MRF runs. The corrected `mesh/scoped-prisms/set-advanced-controls` signature is usable, but the no-auto-stair-step mesh fails during prism generation before a valid volume mesh is written.

Industry-standard reason: prism/inflation controls are only acceptable when the generated volume mesh survives quality checks and then proves the intended wall treatment by solver-side wall-distance/y+ diagnostics. This branch does neither.

## Evidence Table

| Variant | Args | Advanced command | Volume mesh | Transcript flags | Decision |
| --- | --- | --- | --- | --- | --- |
| Advanced controls probe, 3 integer signature | `10,10,10,yes,yes,yes,no,no,no` | FAIL | FAIL | invalid-integer | The command was called with too few integer iteration controls; Fluent treated yes/no tokens as invalid integers. |
| Advanced controls probe, no auto stair-step | `10,10,10,10,10,yes,no,no,no` | PASS | FAIL | generated-prisms, 42-invalid-dihedral-faces, fatal-compute-process | Corrected signature was accepted, but disabling automatic stair-step/proximity/quality gates crashed prism generation. |

## What Changed

- The first probe used `10,10,10,yes,yes,yes,no,no,no`; Fluent rejected the `yes/no` tokens as invalid integers, proving the command needs more integer iteration inputs before the boolean prompts.
- The corrected probe used `10,10,10,10,10,yes,no,no,no`; Fluent accepted the advanced-control command.
- With the corrected signature and the last three automatic stair-step triggers disabled, volume meshing reached `Generating Prisms...` and then the Fluent compute process ended abnormally after reporting `42` invalid-dihedral faces.

## Next Gate

Stop trying to force wall-resolved SST by disabling Fluent's automatic stair-step/proximity/quality protections on this STEP topology. The next defensible branch is source/topology cleanup in CAESES or an intentionally documented wall-function mesh setup. Either path must produce a valid volume mesh and a solver-side y+/wall-distance proof before another long MRF run.

## Artifact Paths

- CSV: `CAESES44_15X23P_PITCH23_PRISM_ADVANCED_CONTROL_PROBE_20260529.csv`
- JSON: `CAESES44_15X23P_PITCH23_PRISM_ADVANCED_CONTROL_PROBE_20260529.json`
