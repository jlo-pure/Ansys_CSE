# CAESES 15x23p RAKE_TIP Fluent Mesh-Check Diagnostic - 2026-05-28

## Decision

The solver-read tiny-face failure is not coming from the FreeCAD stationary-domain CAD, nor from the visible named rotor/stator interface surfaces. High-verbosity Fluent solver mesh checks locate the bad faces on the rotating interior volume face zone for both the original `0.65D/0.60D` interface envelope and the rejected `0.70D/0.65D` larger-domain variant.

Do not keep guessing larger MRF domain radii. The next repair should target rotating-volume mesh generation around the prop/root/tip transition, or use Fluent's repair report as a diagnostic-only locator before any production-quality rerun.

## Diagnostic Runner

- Added: `tools/run-openprop-fluent-mesh-check-diagnostic.py`.
- Added: `tools/invoke-openprop-fluent-mesh-check-diagnostic.ps1`.
- Fluent solver command path confirmed: `session.tui.mesh.check_verbosity(2)` maps to `/mesh/check-verbosity`.
- Solver mesh check path confirmed: `session.settings.mesh.check()` and `session.tui.mesh.check()`.
- In-memory repair command confirmed: `session.settings.mesh.repair_improve.repair()` via TUI `/mesh/repair-improve/repair`.
- No repaired mesh/case is written by this diagnostic.

## 0.65D/0.60D Mesh

- Diagnostic run: `pyfluent_mesh_check_runs/caeses44_rake_fixfh_old_meshcheck_diag_20260528_002`.
- Source mesh: `C:/Users/ohara/codex_cse_runs/openprop_pyfluent_step_smoke/caeses44_15x23p_rake_tip_inplace_bl2fh0100_uniform_fixfh_growth_improveoq_ignorefeat_coarse_g60v220_nonconf_mesh_probe_20260528_0001/op_0057_volume_mesh.msh.h5`.
- Cells: `360016`.
- Cores: `6`, from `floor(360016 / 60000)`.
- High-verbosity tiny face: face `264767`, zone `9675`, ID `342491`, location approximately `(0.0733614, -0.0100768, 0.00212731) m`.
- Zone mapping at solver read: zone `9675` is a mixed interior face zone and maps to `interior--rotating_fluid-solid`.
- Minimum face area before repair: `2.162121e-14 m2`.
- In-memory repair deleted `1` void face with `0` area and raised the minimum face area to `5.021892e-14 m2`.
- Improve-quality report: `395` cells out of `360016` below orthogonal quality `0.043457`.

## 0.70D/0.65D Mesh

- Diagnostic run: `pyfluent_mesh_check_runs/caeses44_rake_r070l065_meshcheck_diag_20260528_001`.
- Source mesh: `C:/Users/ohara/codex_cse_runs/openprop_pyfluent_step_smoke/caeses44_rake_r070l065_fixfh_improve_mesh_20260528_001/op_0057_volume_mesh.msh.h5`.
- Cells: `356553`.
- Cores: `5`, from `floor(356553 / 60000)`.
- High-verbosity tiny faces all fall on zone `9696`, which is a mixed interior face zone and maps to `interior--rotating_fluid-solid`.
- Tiny face locations reported by Fluent:
  - face `61942`, zone `9696`, ID `728978`, location approximately `(0.155587, 0.0446309, 0.0420025) m`.
  - face `176798`, zone `9696`, ID `1251724`, location approximately `(-0.0479672, -0.124924, 0.0245340) m`.
  - face `259805`, zone `9696`, ID `359641`, location approximately `(-0.0931270, -0.0431893, -0.0444625) m`.
- Minimum face area before repair: `8.067545e-15 m2`.
- In-memory repair deleted `3` void faces with `0` area and raised the minimum face area to `5.268360e-14 m2`.
- Improve-quality report: `381` cells out of `356553` below orthogonal quality `0.043457`.

## Industry-Standard Check

- Solver-read mesh check is part of the CFD acceptance gate; meshing-task min OQ alone is not enough.
- Fluent repair/delete-zero-face behavior is useful evidence, but should not be treated as the primary production fix without a rerun and mesh-sensitivity check.
- Since both domain envelopes fail on rotating interior faces, the repair should move upstream to rotating-volume/prism controls or source geometry transitions before DOE/RSO ranking.

## Next Step

Run a targeted poor-element report or local mesh-control probe around the rotating interior problem locations, then choose one controlled branch: either upstream rotating-volume/prism repair, or an explicit repair-and-save mesh gate followed by a short MRF sanity run.
