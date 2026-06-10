# CAESES44 User Tip015 Wall Grouping Patch - 2026-05-30

## Scope

This checkpoint covers the PyFluent MRF wall-zone robustness patch for the CAESES 4.4 user-cleaned `TIP_PARAMETER=0.15` marine-prop geometry. It is not a new accepted CFD result. It is a setup audit to prevent Fluent-created wall fragments from corrupting blade/hub force grouping or stalling case/data restarts.

## Problem Found

The negative-axis audit case created one dominant rotating prop wall plus four tiny suffix/shadow wall fragments:

- `rotating_fluid-solid:4331`
- `rotating_fluid-solid:4331:13600-p-13627`
- `rotating_fluid-solid:4331:13636`
- `rotating_fluid-solid:4331:13600-p-13627-shadow`
- `rotating_fluid-solid:4331:13636-shadow`

The old base/suffix grouping logic could treat suffix zones as hub candidates. Also, when `-SplitPropWallHubRegister` was requested on an existing case/data restart, Fluent warned that existing grid interfaces could be affected by face-zone separation and waited for an interactive prompt. That is unsafe for automation and blocked the zero-iteration restart.

## Patch Applied

Updated `tools/run-openprop-pyfluent-mrf-smoke.py`:

- Classifies a dominant prop wall with tiny suffix/shadow fragments as one blade-wall group.
- Keeps all tiny Fluent-created suffix fragments in `propBladeWalls`, not `propHubWalls`.
- Allows metric-based blade/hub classification only when there are meaningful near-axis wall surfaces.
- Limits hub-axis face splitting to fresh mesh setup before interface creation.
- Skips hub-axis face splitting on case/data restarts and records the reason as `case_data_restart_has_existing_interfaces`.

Updated `tools/test-openprop-regression.py`:

- Added a regression fixture from the real fragmented wall-zone map above.
- Expected classification mode: `dominant_wall_with_tiny_suffix_fragments`.
- Expected blade wall count: 5.
- Expected hub wall count: 0.

## Verification

Local checks:

- Python compile: pass.
- Focused boundary-selection regression: pass.
- Full OpenProp regression harness: pass, 76 checks, 0 failures.

Live PyFluent restart audit:

- Run: `caeses44_user_tip015_negztox_wallgroup_patch_it0_20260530_002`
- Source: case/data restart from `caeses44_user_tip015_negztox_hubsplit_wallfn_reke_fo_it50_20260530_001`
- Iterations: 0
- Exit code: 0
- Timed out: false
- Duration: 94.04 s
- Classification mode: `dominant_wall_with_tiny_suffix_fragments`
- Hub split skipped: true
- Hub split reason: `case_data_restart_has_existing_interfaces`
- Prop wall count: 5
- Blade wall count: 5
- Hub wall count: 0
- Mass imbalance: 0.001697% of inlet

The force/moment values match the already rejected negative-axis state, so this audit does not change the sign-convention conclusion:

- Fx: 30280.18 N
- Mx: -2022.23 N-m
- raw KT: 2.24314
- raw KQ: -0.39319
- raw eta0: -1.21955

## Process Hygiene

After the live restart, there were no Fluent or MPI solver processes left from the run. One remaining `python.exe` process was identified as ANSYS Workbench `SolverExecutionController` under `AnsysFWW.exe`, so it was left alone.

## Industry-Standard Check

Do not split or re-partition face zones after a Fluent case already contains grid interfaces. For parametric CFD automation, wall partitioning should happen upstream in geometry/meshing or during fresh mesh setup before interface creation. That keeps solver restarts deterministic and avoids invalidating rotor/stator interfaces.

## Next Step

Use the patched grouping path on a fresh positive-axis CAESES `TIP_PARAMETER=0.15` setup. The next useful gate is a zero-iteration fresh-mesh setup audit that confirms hub/wall grouping before interfaces are saved, followed by a converged positive-axis MRF continuation rather than another 25-iteration smoke result.
