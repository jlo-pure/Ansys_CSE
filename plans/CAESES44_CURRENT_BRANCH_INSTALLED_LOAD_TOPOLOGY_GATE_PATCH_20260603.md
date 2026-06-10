# CAESES44 Current Branch Installed Load Topology Gate Patch - 2026-06-03

Status: `CODE_GATE_REPLAY_FLAGS_PAIR_CANCELLATION`

## Scope

This patch adds an installed-load topology gate to prevent large opposing pressure-loaded installed-wall pairs from being treated as a valid installed gearcase load.

Updated code:

- `C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py`
- `C:\AI_projects\Ansys_CSE\tools\postprocess-openprop-gearcase-loads.py`

## Change

The MRF runner now computes per-surface gearcase reports whenever installed gearcase walls are present. It then runs `installed_surface_force_pair_gate`, which checks for opposing axial force pairs where:

- the two surface forces oppose each other
- the pair nearly cancels
- each force is large compared with the combined installed force
- the load is pressure dominated

If this condition appears, the report is marked as a failed installed-load topology gate. The solver run can still complete, but the installed load is blocked from being interpreted as physical drag.

The post-process helper has the same gate and can replay the check against saved case/data field audits.

## Replay Verification

Input audit:

`C:\AI_projects\Ansys_CSE\pyfluent_postprocess_runs\caeses44_current_branch_gearcase_load_audit_20260603_003\gearcase_load_audit_summary.json`

Replayed gate result:

- pass: false
- surface A: `gearcase_solid-solid-stationary_fluid-solid`
- surface B: `rotating_fluid-solid:1-stationary_fluid-solid_292`
- force A: `-107087.3484257846 N`
- force B: `104594.2445904506 N`
- pair sum: `-2493.1038353339973 N`
- cancellation fraction: `0.023281030597762986`
- pair-to-combined absolute Fx ratio: `42.953424926819736`
- pressure dominated: true

## Verification Commands

Passed:

```powershell
python -m py_compile C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py C:\AI_projects\Ansys_CSE\tools\postprocess-openprop-gearcase-loads.py
powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\AI_projects\openprop\tools\test-local-guardrails.ps1
```

Pure replay assertions passed against the existing `gearcase_load_audit_summary.json`.

## Decision

No more CFD iterations should be run until the topology source of the cancelling pair is corrected or the installed-load reporting explicitly excludes the nonphysical surface pair.
