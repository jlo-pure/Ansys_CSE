# CAESES44 TIP0.15 Gearcase Post-Save Autogate - 2026-05-31

Status: `POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE`

## Purpose

This wrapper is the one-command handoff to run after the user saves and closes CAESES with a dedicated stationary gearcase/nose-cone object.
It calls the guarded handoff runner with object-path probing and domain gating enabled, but unchanged `.fdb` files skip before `CAESES_crt.exe` is launched.

## Command

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-postsave-autogate.ps1 -RunId caeses44_user_tip015_gearcase_postsave_autogate_001 -PassThru
```

## Latest Dry Run

- Autogate summary: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_goal_postsave_autogate_20260531_001\postsave_autogate_summary.json`
- Handoff summary: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_goal_postsave_autogate_20260531_001\gearcase_handoff_summary.json`
- Source timestamp UTC: `2026-05-27T04:39:12`
- Source changed since blocked probe: `False`
- CAESES process count: `0`
- PID exists: `False`

## Shape Acceptance Evidence

- Shape evidence available: `False`
- Shape gate status: `not_run`
- Center bore closed at root: `None`
- Root centerline solid: `None`
- Radial envelope covers hub: `None`
- Root end covers hub face: `None`
- Radius profile mostly tapered: `None`
- Radius profile no abrupt kink: `None`
- Smooth nose radius profile: `None`
- Intended profile envelope match: `None`
- Max intended-envelope error: `None` / `None` mm
- Max radius-profile reverse growth: `None`
- Max adjacent radius-profile drop: `None`
- Model fidelity class: ``
- Not full lower-unit/skeg: `None`
- Evidence unavailable reason: `fdb_unchanged_since_blocked_probe`

## Gate Summary

| Row | Name | Status |
|---|---|---|
| `wrapper` | `invoke-caeses44-gearcase-postsave-autogate.ps1` | `ready` |
| `run` | `latest_autogate_dry_run` | `POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE` |
| `source` | `C:\caeses\propeller.fdb` | `unchanged_since_blocked_probe` |
| `safety` | `caeses_launch_guard` | `SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE` |
| `gate` | `ready_for_workbench_act_continuation` | `not_ready` |
| `gate` | `ready_for_fluent_mesh` | `not_ready` |
| `shape_evidence` | `center_bore_closed_at_root` | `not_available` |
| `shape_evidence` | `root_centerline_solid` | `not_available` |
| `shape_evidence` | `radial_envelope_covers_hub` | `not_available` |
| `shape_evidence` | `root_end_covers_hub_face` | `not_available` |
| `shape_evidence` | `radius_profile_mostly_tapered` | `not_available` |
| `shape_evidence` | `radius_profile_no_abrupt_kink` | `not_available` |
| `shape_evidence` | `smooth_nose_radius_profile` | `not_available` |
| `shape_evidence` | `intended_profile_envelope` | `not_available` |
| `shape_evidence` | `model_fidelity_class` | `not_available` |
| `shape_evidence` | `not_full_lower_unit` | `not_available` |
| `gate` | `solver_doe_rso` | `blocked` |

## Industry Decision

This wrapper is safe to run after a manual CAESES save: unchanged .fdb files skip before CAESES_crt, changed files run object-path and shape gates, and domain gating is attempted only through the handoff runner's shape-gate guard. The stationary gearcase_wall object remains excluded from prop-only shaft torque and KT/KQ/eta.

Solver DOE/RSO remains blocked until the stationary `gearcase_wall` object, shape, domain, wall-label, mesh/y+, signed-MRF convergence, separated reporting, and validation gates all pass.
