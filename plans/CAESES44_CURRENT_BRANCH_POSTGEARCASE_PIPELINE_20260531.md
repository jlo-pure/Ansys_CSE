# CAESES44 Current Branch Post-Gearcase Pipeline - 2026-05-31

Status: `CURRENT_BRANCH_POSTGEARCASE_PIPELINE_READY_WAITING_FOR_MANUAL_SAVE`

## Source

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

## Current Blocker

Manual CAESES save of |02_solid|gearcase_final with gearcase_wall is still required.

## Current Preflight Evidence

| Item | Value |
|---|---:|
| Source changed since blocked probe | `False` |
| CAESES closed for probe | `True` |
| Latest probe status | `SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE` |
| Post-save probe actually ran | `False` |
| Shape evidence pass | `False` |
| Smooth nose radius profile | `False` |
| Intended profile envelope match | `False` |
| Gearcase separated for load accounting | `False` |
| Max intended-envelope error | `None` |
| Intended-envelope error limit | `None` |
| Latest autogate summary | `C:\\AI_projects\\Ansys_CSE\\caeses_runs\\caeses44_current_branch_postgearcase_restored_path_guard_20260531_001\\postsave_autogate_summary.json` |
| Required model fidelity | `axisymmetric_outboard_nose_cap` |
| Full lower-unit/skeg modeled | `False` |

## Pipeline

| # | Phase | Gate | Status | Stop If |
|---:|---|---|---|---|
| 1 | `manual_caeses` | `save_current_branch_gearcase_final` | `waiting_for_manual_save` | CAESES is open, propeller.pid exists, or \|02_solid\|gearcase_final/gearcase_wall is not present. |
| 2 | `geometry_probe` | `object_path_and_shape_gate` | `ready_after_manual_save` | No dedicated gearcase_final export, shape gate blocked, model fidelity is not axisymmetric_outboard_nose_cap, or object path resolves only to \|02_solid\|hub or \|02_solid\|final. |
| 3 | `domain` | `stationary_domain_gate` | `blocked_until_shape_pass` | The installed domain cannot recover separate propeller walls and stationary gearcase_wall. |
| 4 | `workbench_act` | `refresh_installed_act_bridge` | `blocked_until_domain_gate_pass` | The installed extension loses gearcase_wall identity, current CAESES parameters, model-fidelity provenance, or geometry regeneration. |
| 5 | `workbench_act` | `no_solve_readback_and_dp_replay` | `blocked_until_act_refresh_pass` | Any parameter is missing/stale, SAT/STEP does not regenerate, or solver/mesh/RSO starts. |
| 6 | `mesh` | `mesh_wall_label_yplus_gate` | `blocked_until_workbench_readback_pass` | Prop walls and gearcase_wall merge, y+ evidence is missing, or boundary-layer/quality gates fail. |
| 7 | `fluent_mrf` | `first_signed_mrf_and_convergence` | `blocked_until_mesh_gate_pass` | 25-iteration startup loads are still changing, eta0 is impossible, mass imbalance drifts, or wall selection is wrong. |
| 8 | `validation` | `reference_and_doe_release` | `blocked_until_converged_reporting_pass` | Reference comparison contradicts the CFD trend or gearcase loads contaminate prop coefficients. |

## First Automated Commands

After CAESES is saved and closed:

Short wrapper:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

Wait-for-save helper:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru
```

This helper only polls the remote `.fdb` timestamp, CAESES process count, and `.pid` state. It runs the guarded post-save wrapper only after the current branch is newer than the blocked probe and CAESES is closed.
Its summary also preserves the post-save wrapper's next gate plus `shapeEvidencePass`, `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, intended-envelope error, and separated `gearcase_wall` load-accounting evidence.

Underlying handoff command:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_20260531_001 -RunProbe -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru
```

Only after the shape gate passes:

Short wrapper:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru
```

Underlying handoff command:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 -PropFdbRemotePath 'C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb' -RunId caeses44_current_branch_gearcase_after_manual_save_domain_20260531_001 -RunProbe -RunDomainGate -SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z' -PassThru
```

After the domain gate passes, run the no-solve ACT continuation before any mesh work:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-act-continuation.ps1 -RunId caeses44_current_branch_postgearcase_act_20260531_001 -PassThru
```

The continuation must prove installed ACT refresh, `P1-P13` readback, and no-solve DP replay.

Before PyFluent Meshing or MRF:

```powershell
python C:\AI_projects\Ansys_CSE\tools\build-caeses44-current-branch-mesh-fluent-preflight-gate.py
```

The PyFluent STEP and MRF wrappers read this gate by default. Use `-AllowUngatedLegacyPropRun` only for explicit old prop-only branches, never for this current gearcase branch.

Status refresh used by the short wrapper after each post-save/domain run:

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-status.ps1 -PassThru
```

The wrapper will not release ACT continuation unless the refreshed `CAESES44_CURRENT_BRANCH_STATUS_LATEST.json` proves current-source evidence is fresh.

## CPU Rule

`min(12, max(1, floor(element_count / 60000)))`; example `633923` elements -> `10` cores.

## Industry-Standard Sanity Check

The post-gearcase sequence must prove geometry, wall identity, ANSYS parameter readback, axisymmetric_outboard_nose_cap fidelity, mesh quality, signed MRF convergence, and separated installed-load reporting before any solver DOE/RSO. This follows the same CAESES geometry-master and ANSYS solver/optimization split already validated by the no-solve ACT gates.

The smooth gearcase is a stationary installed-load body. Prop-only KT/KQ/eta and shaft torque remain scoped to rotating prop walls; full-system axial force may include `gearcase_wall` separately.
