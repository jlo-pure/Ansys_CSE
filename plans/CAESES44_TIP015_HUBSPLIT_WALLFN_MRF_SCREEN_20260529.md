# CAESES 4.4 Tip 0.15 Hub-Split Wall-Function MRF Screen - 2026-05-29

## Scope

Run the current CAESES-native `TIP_PARAMETER=0.15` full-domain propeller mesh through a short wall-function MRF screen after Fluent-native hub/blade wall separation. This tests whether the new wall identity repair changes the known high-load response.

## Geometry

- CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Current controls:
  - `RADIUS=190.5`
  - `NOB=3`
  - `RADIUS_HUB_NORMALIZED=0.30`
  - `PITCH_DELTA=0.47855286751601`
  - `SKEW_TIP=0.30`
  - `RAKE_TIP=0.15`
  - `TIP_PARAMETER=0.15`
  - `TIP_SMOOTHING=0.20`
- User geometry note: `TIP_PARAMETER=0.08-0.12` is likely a safer early DOE band. Keep `0.15` as the current manually verified handoff baseline until a smaller-tip branch passes the same topology, mesh, and CFD gates.

## Run

- Mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_user_tip015_ztox_no_bl_volume_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- Local summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_it50_20260529_001\openprop_pyfluent_mrf_summary.json`
- Remote run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_user_tip015_hubsplit_wallfn_reke_fo_it50_20260529_001`
- Fluent: 2025 R2 / product version `25.2`
- Iterations: `50`, in `10` iteration chunks
- Processor count: `5`
- Core rule: `346328 / 60000 = 5.77`, rounded down to `5`, below the shared-host cap of `12`
- Operating point: `outboard_15x23_29mph_1520rpm`
  - `VA=12.96416 m/s`
  - `omega=159.174027781883 rad/s`
  - `J=1.34315789473684`
- Solver controls:
  - `realizable-ke`
  - `standard-wall-fn`
  - pressure: `second-order`
  - momentum: `first-order-upwind`
  - implicit body force: enabled
  - prop wall mode: `relative-zero`
  - axial flow direction: `minus-x-to-plus-x`

## Wall Identity Result

Fluent-native hub/blade separation succeeded:

```json
{
  "propWalls": [
    "rotating_fluid-solid:16",
    "rotating_fluid-solid:16:003"
  ],
  "propBladeWalls": [
    "rotating_fluid-solid:16"
  ],
  "propHubWalls": [
    "rotating_fluid-solid:16:003"
  ]
}
```

Wall areas after split:

- `rotating_fluid-solid:16` blade candidate: `0.08617001445278401 m^2`
- `rotating_fluid-solid:16:003` hub/root candidate: `0.07212038344248982 m^2`

Total force and moment reports used both `propWalls`, so total load definition is equivalent to the unsplit run while preserving deterministic wall attribution.

## CFD Result

Final iteration `50`:

- `Fx=30341.60049163495 N`
- `Mx=-2316.041168679188 N m`
- `absKT=2.2476896321907684`
- `absKQ=0.4503178434833449`
- `absEta0=1.0669999208291399`
- mass imbalance: `0.0012506510752599688%`

Monitor trend:

| Iteration | Fx N | Mx N m | absKT | absKQ | absEta0 | Mass imbalance % |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 12983.283 | -921.736 | 0.961795 | 0.179217 | 1.147229 | 0.001362 |
| 20 | 19070.310 | -1312.170 | 1.412718 | 0.255131 | 1.183695 | 0.000709 |
| 30 | 24909.280 | -1779.725 | 1.845266 | 0.346040 | 1.139936 | 0.000390 |
| 40 | 28779.766 | -2137.704 | 2.131990 | 0.415643 | 1.096508 | 0.000523 |
| 50 | 30341.600 | -2316.041 | 2.247690 | 0.450318 | 1.067000 | 0.001251 |

The run had no recorded errors or warnings.

## Decision

The hub/blade wall split is accepted as a setup improvement, but it does not resolve the high-load/nonphysical response. The split run is essentially the same coefficient family as the previous unsplit wall-function iteration-50 screen, so missing hub/blade attribution is not the root cause.

Industry-standard conclusion: do not start DOE/RSO from this CFD state. The current setup has good mass conservation and deterministic wall identities, but the open-water coefficients remain nonphysical and the monitor trend is not a trusted converged baseline.

Next useful gate: add per-zone force/moment reporting for `propBladeWalls` and `propHubWalls`, then run a no/short-iteration audit to quantify whether the hub/root region is carrying a disproportionate share of thrust or torque. If the hub contribution is small, pivot back to source geometry calibration: actual pitch/chord/camber/thickness and tip treatment before running another longer MRF solve.
