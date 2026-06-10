# CAESES44 User TIP0.15 Gearcase Handoff Runner - 2026-05-30

Status: `GEARCASE_HANDOFF_RUNNER_READY_NOT_RUN`

## Purpose

This adds a single guarded command for the post-CAESES-save sequence. It always runs the license-safe preflight first, and it does not launch CAESES batch unless `-RunProbe` is explicitly supplied.

Script:

`C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1`

## Safety Contract

- Default mode: preflight only.
- `-RunProbe` is required before `CAESES_crt.exe` can be launched.
- A `-RunProbe` request is skipped by default if the `.fdb` timestamp is not newer than the last blocked no-dedicated-gearcase probe (`2026-05-27T04:39:12Z`).
- `-ForceProbeUnchangedFdb` is required to deliberately repeat a probe against an unchanged `.fdb`.
- `-RunDomainGate` requires `-RunProbe`.
- It rejects preflight blockers before any object-path probe.
- It treats `|02_solid|hub` and `|02_solid|final` as invalid stationary gearcase production objects.
- It runs shape acceptance on the dedicated gearcase export and blocks the domain gate unless the shape gate passes.
- It propagates no-bypass shape evidence (`centerBoreClosedAtRoot`, `rootCenterlineSolid`, hub radial-envelope coverage, and root face coverage) into the handoff JSON/CSV.
- It keeps DOE/RSO blocked even after domain pass; Fluent mesh, y+, signed MRF, separated reporting, and validation gates still follow.

## Default Readiness Command

```powershell
.\tools\invoke-caeses44-gearcase-handoff-runner.ps1 `
  -RunId caeses44_user_tip015_gearcase_handoff_001 `
  -PassThru
```

Expected ready-but-not-probed status:

`PREFLIGHT_READY_WAITING_FOR_RUNPROBE`

## Probe Command After Manual Save

```powershell
.\tools\invoke-caeses44-gearcase-handoff-runner.ps1 `
  -RunId caeses44_user_tip015_gearcase_handoff_probe_001 `
  -RunProbe `
  -PassThru
```

This launches the object-path probe only after preflight is clean. Passing requires a non-empty dedicated export such as `|02_solid|gearcase_final`.

## Probe Plus Domain Gate

```powershell
.\tools\invoke-caeses44-gearcase-handoff-runner.ps1 `
  -RunId caeses44_user_tip015_gearcase_handoff_domain_001 `
  -RunProbe `
  -RunDomainGate `
  -PassThru
```

The domain gate only runs if both propeller and dedicated gearcase STEP files exist and the gearcase shape gate returns `SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE`.

## Status Meanings

| Status | Meaning |
|---|---|
| `BLOCKED_PREFLIGHT` | `.fdb`, PID, open CAESES, or recency preflight blocked the run. |
| `BLOCKED_PREFLIGHT_RECHECK` | Initial preflight passed, but the internal preflight before probe launch blocked. |
| `PREFLIGHT_READY_WAITING_FOR_RUNPROBE` | Safe to probe, but no CAESES batch was launched. |
| `GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE` | Probe was requested but skipped because the `.fdb` has not changed since the last blocked no-dedicated-gearcase probe. |
| `GEARCASE_HANDOFF_BLOCKED_NO_DEDICATED_GEARCASE` | Probe ran but only diagnostic/non-production objects exported. |
| `GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND` | A dedicated gearcase/nose-cone object exported; domain gate not run. |
| `GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_BLOCKED` | A dedicated object exported, but the shape acceptance gate did not pass. |
| `GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_READY` | A dedicated object exported and shape acceptance passed; domain gate not run. |
| `GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_DOMAIN_BLOCKED` | Gearcase exported but domain/label gate did not pass. |
| `GEARCASE_HANDOFF_DOMAIN_GATE_PASS` | Gearcase exported and static domain/label gate passed. |

## Industry Decision

This is the right handoff order for the CAESES-master outboard branch: preflight without license use, then prove the dedicated stationary fairing object by export, then verify the fairing shape, then build a stationary-domain gate before any Fluent mesh/solve. Do not use a rotating hub or full propeller object as the stationary lower-unit/gearcase body.
