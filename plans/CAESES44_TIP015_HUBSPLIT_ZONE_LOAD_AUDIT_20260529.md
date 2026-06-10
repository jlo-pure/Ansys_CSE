# CAESES 4.4 Tip 0.15 Hub-Split Zone Load Audit - 2026-05-29

## Scope

Quantify whether the bad load in the current `TIP_PARAMETER=0.15` wall-function MRF field is coming from the blade wall or the hub/root wall after Fluent-native wall separation.

This is a reporting audit only. It restarts the existing 50-iteration case/data and performs `0` new solver iterations.

## Tool Change

Updated:

- `C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py`

New monitor-sample fields:

- `propWallZoneReports`: per Fluent wall-zone force, pressure force, viscous force, moment, and local nondimensional coefficients.
- `propWallGroupReports`: grouped blade and hub/root reports using `propBladeWalls` and `propHubWalls`.
- `momentXByZoneNm`: compact per-zone shaft-moment values.

Case/data restarts now recover `propBladeWalls` and `propHubWalls` from Fluent's base-wall/split-suffix naming pattern, so a restarted split case does not need to re-run the face-zone split operation.

Parser gate:

- `py_compile` passed with `C:\Users\ohara\AppData\Local\Programs\Python\Python313\python.exe`.

## Restart Audit

- Source case/data: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_hubsplit_wallfn_reke_fo_it50_20260529_001\op_0057_mrf_smoke.cas.h5`
- Local summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_zone_load_audit_it0_20260529_001\openprop_pyfluent_mrf_summary.json`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_hubsplit_zone_load_audit_it0_20260529_001`
- Iterations: `0`
- Processor count: `5`
- Surface moment decomposition: skipped intentionally
- Result: `success=True`
- Errors: `0`
- Only warning: intentional `--skip-surface-moment-decomposition`

Wall classification:

```json
{
  "mode": "base_wall_plus_split_suffix",
  "baseBladeWall": "rotating_fluid-solid:16",
  "suffixHubWalls": [
    "rotating_fluid-solid:16:003"
  ]
}
```

## Load Split

Total:

- `Fx=30341.60049163499 N`
- `Mx=-2316.041168679187 N m`
- `absKT=2.247689632190771`
- `absKQ=0.45031784348334475`
- `absEta0=1.0669999208291416`
- mass imbalance: `0.0012506510748434892%`

Per zone:

| Wall group | Fluent wall | Fx N | Fx fraction | Mx N m | Mx fraction | absKT | absKQ |
|---|---|---:|---:|---:|---:|---:|---:|
| blade | `rotating_fluid-solid:16` | 25276.183429 | 0.833054 | -2299.285673 | 0.992765 | 1.872446 | 0.447060 |
| hub/root | `rotating_fluid-solid:16:003` | 5065.417062 | 0.166946 | -16.755496 | 0.007235 | 0.375243 | 0.003258 |

## Decision

The bad axial load is not mainly a hub/root reporting artifact. The hub/root wall contributes about `16.7%` of `Fx` but only about `0.7%` of `Mx`; the blade wall carries about `83.3%` of `Fx` and `99.3%` of shaft torque.

Industry-standard conclusion: keep the Fluent-native hub/blade split as a reporting and QA improvement, but do not spend the next branch on hub-wall exclusion or hub load correction. The dominant problem is blade loading. The next CFD-relevant gate should audit the blade source geometry and hydrodynamic setup that drive blade pressure loading: actual radial pitch, chord, camber, thickness, rake/skew, and tip shape.

Practical next branch: build a smaller-tip CAESES copy or in-place closed-file edit with `TIP_PARAMETER` in the user-observed safe band (`0.08-0.12`), then rerun the source-section/topology/mesh gates before another MRF screen. Do not start DOE/RSO until one geometry branch produces physically plausible `KT`, `KQ`, and `eta0`.
