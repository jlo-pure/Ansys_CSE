# CAESES44 15x23P Workbench DOE Template

## Status

Pass. A copy-first Workbench DOE screening template was created on the CFD host without reopening or modifying the source bridge project.

## Project

- Workbench project: `C:\ansys_projects\caeses44_propeller_15x23p_doe_screening_20260527_1255\CAESES44_PROPELLER_15X23P_DOE_SCREENING.wbpj`
- Local evidence: `C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_doe_template_copy_20260527_1255`
- Remote evidence: `C:\Users\ohara\codex_cse_runs\caeses_workbench_doe_template\caeses44_15x23p_doe_template_copy_20260527_1255`
- Candidate CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_WORKBENCH_DOE_TEMPLATE_20260527.csv`

## Parameter Mapping

| Workbench parameter | CAESES parameter | Baseline |
|---|---|---:|
| P1 | `CAMBER_VALUE` | 0.03 |
| P2 | `RADIUS` | 190.5 |
| P3 | `NOB` | 3 |
| P4 | `RADIUS_HUB_NORMALIZED` | 0.3 |
| P5 | `CHORD_AT_HUB` | 0.32 |
| P6 | `PITCH_DELTA` | 0.225918 |
| P7 | `SKEW_TIP` | 0.2 |

## DOE Rows Created

The journal created 11 retained Workbench design points: baseline, low/high camber, low/high root chord, low/high pitch delta, low/high tip skew, and two combined corner checks.

Locked target values for all rows:

- Diameter: 15 in via `RADIUS=190.5 mm`
- Blade count: 3 via `NOB=3`
- Hub diameter: 4.5 in via `RADIUS_HUB_NORMALIZED=0.3`

## Decision

This is an input-side DOE screening template. Workbench design points drive CAESES 4.4 geometry parameters, CAESES regenerates CAD, and downstream ANSYS cells can be updated from there.

Industry-standard use:

- Use the validated BL2/0.15 baseline MRF setup for screening only.
- Gate every design point on case/data write, prop-wall reporting, mass imbalance below 0.01%, y+ p95 below 80, and force/torque monitor stability.
- Rank by `KT`, `KQ`, and `eta0`, not raw thrust alone.
- Re-run optimized candidates on the fine grid before treating the result as a design recommendation.

## Notes

The first direct template attempt left the source bridge locked. The successful template uses a copy-first path that excludes `.lock` from the copied `_files` folder, then opens only the copied DOE project. After verifying no active Workbench process referenced the source bridge, the stale source `.lock` from the failed Codex batch run was removed. No user-open GUI session or non-Codex process was closed.
