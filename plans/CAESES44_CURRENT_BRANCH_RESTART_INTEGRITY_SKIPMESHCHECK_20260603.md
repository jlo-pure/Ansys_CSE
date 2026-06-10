# CAESES44 Current Branch Restart Integrity Skip-Mesh-Check Gate - 2026-06-03

Status: `MRF_RESTART_INTEGRITY_PASS_WITH_AFTER_READ_MESH_CHECK_SKIPPED`

## Decision

The current zero-iteration case/data restart path can read the case/data, reapply the operating point, apply prop and stationary installed wall motion, run the later setup mesh check, query explicit prop and gearcase reporting surfaces, and write a Python summary when the immediate `mesh_check_after_read_case_data` call is skipped.

This does not release mesh quality, convergence, KT/KQ/eta, DOE, RSO, or optimization. It only identifies the prior Fluent internal crash trigger closely enough to allow one bounded initializer diagnostic.

## Tooling Change

Updated:

`C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py`

`C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1`

Changes:

- Added `--skip-mesh-check-after-read-case-data` / `-SkipMeshCheckAfterReadCaseData`.
- The skip records `meshCheckAfterReadCaseData.skipped=true` and a warning in the summary.
- Fresh-mesh setup still performs normal mesh checks.
- Restart setup still runs `mesh_check_after_setup`.
- Stationary installed wall motion now includes `gearcaseWalls`, not only `stationaryInstalledRotatingDomainWalls`, and reports requested/applied/missing wall counts.

Verification:

- Python compile passed for `run-openprop-pyfluent-mrf-smoke.py`.
- PowerShell parse passed for `invoke-openprop-pyfluent-mrf-smoke.ps1`.

## Passing Probe

Local run:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_restart_integrity_skipmeshcheck_wallmotion_noiter_20260603_001`

Remote run:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_restart_integrity_skipmeshcheck_wallmotion_noiter_20260603_001`

Input case/data:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\op_0057_mrf_smoke.cas.h5`

Run summary:

- exit code: `0`
- timed out: `false`
- duration: `476.76 s`
- input mode: `case-data`
- processor count: `12`
- iterations: `0`
- Python summary exists: `true`
- case/data write: skipped

MRF summary:

- success: `true`
- errors: `0`
- warnings: `3`
- `meshCheckAfterReadCaseData.skipped`: `true`
- `fluidZoneMaterialGate.pass`: `true`
- `mesh_check_after_setup`: passed
- monitor samples: `1`

Surface contract:

- prop blade wall: `rotating_fluid-solid:1-stationary_fluid-solid_293`
- prop hub wall: `rotating_fluid-solid:1-stationary_fluid-solid_293:007`
- gearcase walls:
  - `gearcase_solid-solid-stationary_fluid-solid`
  - `gearcase_solid-solid-stationary_fluid-solid-shadow`
  - `gearcase_solid-solid:1`

Wall motion:

- prop walls: `relative-zero`
- stationary installed walls: `absolute-zero`
- requested stationary installed walls: `3`
- applied stationary installed walls: `3`
- missing stationary installed walls: `0`

Zero-iteration report access:

- prop coefficient force X: `7.136248187536556e-14 N`
- gearcase force X: `4.752624687751463e-12 N`
- full installed system force X: `4.823987169626828e-12 N`

These loads are near-zero initialized-field values and must not be interpreted as open-water performance.

## Prior Failure Reclassified

The earlier 6-core init15 restart and 12-core no-iteration restart failed immediately after the runner called `session.settings.mesh.check()` right after `read_case_data`. The 12-core failure removed the partition-combine warning but kept the same Fluent internal error, so partition count alone was not the cause.

With the after-read mesh check skipped, the restart reaches reports and the later setup mesh check passes. Treat the immediate after-read mesh check as a Fluent/PyFluent restart crash trigger for this case/data branch.

## Next Action

Run one bounded first-order initializer restart using the same skip and explicit surface contract:

- `15` iterations
- `5`-iteration chunks
- `12` cores
- same operating point: `1520 rpm`, `29 mph`
- broad diagnostics skipped
- case/data write optional; keep local case/data copy skipped

Pass condition:

- run completes without Fluent internal error
- Python summary exists
- prop-only and installed load reports exist
- load samples are finite and trend can be assessed

Fail condition:

- Fluent restart crashes again
- no Python summary is written
- prop/gearcase reporting surfaces disappear
- wall-motion assignment loses separated prop and stationary installed groups

If it fails, abandon this case/data restart path and rebuild a fresh setup from the mesh. If it passes but shows strong reverse flow or unphysical forces, stop and diagnose outlet/domain/flow setup before any longer run.
