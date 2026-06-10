# CAESES 15x23P User Tip 0.15 MRF Baseline - 2026-05-29

## Source Update

- Active CAESES project: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- In-place edit: `|02_solid|tip|TIP_PARAMETER = 0.15`
- Backup made before edit: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.before_tip_parameter_015_20260529_202016.fdb`
- Independent CAESES readback run: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_verify_saved_tip015_20260529_001`
- Readback values: `TIP_PARAMETER=0.15`, `PITCH_DELTA=0.47855287`, `RAKE_TIP=0.15`, `SKEW_TIP=0.3`

## Mesh Gate Used

- Mesh run: `C:\AI_projects\Ansys_CSE\pyfluent_step_runs\caeses44_user_tip015_ztox_fixfh_improve_mesh_20260529_001`
- Remote mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_user_tip015_ztox_fixfh_improve_mesh_20260529_001\op_0057_volume_mesh.msh.h5`
- Cells: `357843`
- Shared-host core rule: `floor(357843 / 60000) = 5`, capped below `12`

## MRF Screen

- Run: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_wallfn_reke_fo_it50_20260529_001`
- Setup: full 360-degree domain, `29 mph`, `1520 rpm`, `Omega=159.174027781883 rad/s`, `V_in=12.96416 m/s`
- Solver: realizable k-epsilon, standard wall functions, first-order momentum, second-order pressure, implicit body force enabled, relative-zero prop wall
- Cores: `5`

| Iteration | Fx N | Mx N m | abs(KT) | abs(KQ) | abs(eta0) | mass imbalance % |
|---:|---:|---:|---:|---:|---:|---:|
| 10 | 13013.688 | -923.191 | 0.964047 | 0.179500 | 1.148103 | 0.006608 |
| 20 | 19083.243 | -1311.566 | 1.413676 | 0.255013 | 1.185043 | 0.002311 |
| 30 | 24896.505 | -1778.564 | 1.844320 | 0.345814 | 1.140095 | 0.000063 |
| 40 | 28774.498 | -2137.708 | 2.131599 | 0.415644 | 1.096305 | 0.000598 |
| 50 | 30346.895 | -2317.638 | 2.248082 | 0.450628 | 1.066451 | 0.000767 |

## Decision

The `TIP_PARAMETER=0.15` geometry is meshable, but it is not an accepted CFD baseline. The 50-iteration MRF screen is pressure-force dominated: `Fx_pressure=30295.709 N` versus `Fx_viscous=51.186 N`, with y+ still high (`p95=596.414`, area-weighted `528.039`) and open-water efficiency still physically invalid (`abs(eta0)=1.066451`).

Industry-standard gate: do not continue to DOE/RSO from this state. The next low-cost diagnostic is a CAESES source-section comparison for `TIP_PARAMETER=0.15` versus the earlier source geometry, focused on whether the native tip adjustment changed effective blade area, chord, pitch, or pressure-side loading enough to explain the higher MRF load.
