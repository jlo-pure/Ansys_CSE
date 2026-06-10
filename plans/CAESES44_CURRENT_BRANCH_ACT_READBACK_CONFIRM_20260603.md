# CAESES44 Current Branch ACT Readback Confirmation - 2026-06-03

Status: `ACT_NOSOLVE_READBACK_CONFIRM_PASS_CURRENT_FDB`

## Source

Active `.fdb`:

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

Saved timestamp: `2026-06-03T06:13:26.9530494Z`

## Confirmation Run

Run:

`C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_current_branch_act_readback_confirm_20260603_001\summary.json`

Source Workbench bridge:

`C:\ansys_projects\caeses44_current_branch_postgearcase_act_20260603_0148_bridge\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_POSTGEARCASE.wbpj`

Target copied project:

`C:\ansys_projects\caeses44_current_branch_act_readback_confirm_20260603_001\CAESES44_PROPELLER_ACT_NOSOLVE_READBACK_CONFIRM.wbpj`

Result:

- status: `ACT_NOSOLVE_READBACK_PASS`
- duration: `20.85 s`
- expected parameters: `P1-P13`
- missing parameters: none
- mismatches: none
- `legacyTipParameter005=false`
- `meshExecution=none`
- `solverExecution=none`
- `designXplorerExecution=none`
- `rsoExecution=none`

Readback values:

| Workbench | CAESES key | Value |
|---|---|---:|
| `P1` | `00_parameters|RADIUS` | `190.5` |
| `P2` | `00_parameters|NOB` | `3.0` |
| `P3` | `00_parameters|RADIUS_HUB_NORMALIZED` | `0.3` |
| `P4` | `00_parameters|CAMBER_VALUE` | `0.03` |
| `P5` | `00_parameters|CHORD_AT_HUB` | `0.32` |
| `P6` | `00_parameters|PITCH_DELTA` | `0.478552867516` |
| `P7` | `00_parameters|SKEW_TIP` | `0.3` |
| `P8` | `00_parameters|RAKE_TIP` | `0.15` |
| `P9` | `00_parameters|TIP_SMOOTHING` | `0.15` |
| `P10` | `02_solid|tip|TIP_PARAMETER` | `0.15` |
| `P11` | `00_parameters|GEARCASE_NOSE_LENGTH` | `142.875` |
| `P12` | `00_parameters|GEARCASE_TIP_RADIUS` | `5.0` |
| `P13` | `00_parameters|GEARCASE_BLEND_LENGTH` | `7.5` |

Baseline installed SAT:

- path: `C:\ansys_projects\caeses44_current_branch_postgearcase_act_20260603_0148_bridge\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_POSTGEARCASE_files\dp0\C_GEO\ACT\propeller\manual_results\baseline\input\installed_propeller_final.sat`
- bytes: `2756965`
- sha256: `3d4c32ab0c7093fee094d34803e0c400c8067fcab1d402718b232ce46daa16c4`

## Decision

The required Workbench ACT no-solve continuation/readback gate is satisfied for the current saved `.fdb`. This releases only a fresh mesh/domain preflight from the current ACT-exported installed geometry.

Older mesh, topology, and MRF summaries should be treated as historical unless they are explicitly re-linked to the current saved `.fdb` and current ACT output. DOE/RSO and Fluent convergence remain blocked.

## Next Gate

Run a fresh mesh/domain preflight from:

`C:\ansys_projects\caeses44_current_branch_postgearcase_act_20260603_0148_bridge\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_POSTGEARCASE_files\dp0\C_GEO\ACT\propeller\manual_results\baseline\input\installed_propeller_final.sat`

Then rerun a no-iteration MRF setup audit only after mesh labels, separated `gearcase_wall` handling, and boundary-layer controls pass.
