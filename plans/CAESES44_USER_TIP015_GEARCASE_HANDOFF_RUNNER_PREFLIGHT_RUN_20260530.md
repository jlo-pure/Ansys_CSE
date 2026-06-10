# CAESES44 User TIP0.15 Gearcase Handoff Runner Preflight Run - 2026-05-30

Status: `PREFLIGHT_READY_WAITING_FOR_RUNPROBE`

## Purpose

This records the first live run of the guarded gearcase handoff runner in its default mode. The runner should prove that it performs the license-safe preflight and stops before launching CAESES batch unless `-RunProbe` is explicitly supplied.

## Command Class

The executed runner command was:

```powershell
.\tools\invoke-caeses44-gearcase-handoff-runner.ps1 `
  -RunId caeses44_user_tip015_gearcase_handoff_preflight_20260530_001 `
  -PassThru
```

No `-RunProbe` and no `-RunDomainGate` were used.

## Evidence

Run directory:

`C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_user_tip015_gearcase_handoff_preflight_20260530_001`

Generated outputs:

- `gearcase_handoff_summary.json`
- `gearcase_handoff_summary.csv`

Nested preflight directory:

`C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_user_tip015_gearcase_handoff_preflight_20260530_001_preflight`

Observed state:

| Check | Result |
|---|---|
| Runner status | `PREFLIGHT_READY_WAITING_FOR_RUNPROBE` |
| `runProbe` | `false` |
| `runDomainGate` | `false` |
| Nested preflight status | `PREFLIGHT_READY_NO_PROBE` |
| FDB path | `C:\caeses\propeller.fdb` |
| FDB exists | `true` |
| FDB last write UTC | `2026-05-27T04:39:12` |
| PID exists | `false` |
| CAESES process count | `0` |
| CAESES batch launched | `false` |
| Domain gate launched | `false` |

## Interpretation

The guarded runner works as intended in its default mode. It verifies the saved `.fdb` can be probed later, but it does not inspect the CAESES object tree and does not prove `|02_solid|gearcase_final` exists.

The file timestamp is still older than the gearcase-final checklist. The next geometry-dependent action remains a manual CAESES edit/save/close followed by the same runner with `-RunProbe` and, if the dedicated export exists, `-RunDomainGate`.

## Industry Decision

This keeps the workflow aligned with a CAESES-master optimization process: do not consume CAESES batch/license or feed ANSYS until the geometry source file is closed and stable, then use a dedicated stationary gearcase export rather than a rotating hub or full-prop diagnostic object.
