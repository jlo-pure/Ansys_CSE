# CAESES Current Branch Field Audit Timeout

Status: `FIELD_AUDIT_RESTART_TIMEOUT_NEEDS_COMPACT_PROBE`

The current branch has a valid zero-iteration setup audit, but the detailed case-data field-audit path is not yet usable on the current split-wall case. Do not repeat the broad field-audit command or run more CFD iterations until the field probe is narrowed.

## Attempts

| Run | Input | Options | Result |
|---|---|---|---|
| `caeses44_current_branch_roundtip_zero_case_field_audit_20260603_001` | current zero-case restart | all detailed reports | timed out at `3600.66 s`, no Python summary |
| `caeses44_current_branch_roundtip_passage_only_field_audit_20260603_001` | current zero-case restart | passage only, with wall re-split | timed out at `900.32 s`, no Python summary |
| `caeses44_current_branch_roundtip_passage_only_case_read_20260603_001` | current zero-case restart | passage only, no re-split | timed out at `1200.32 s`, no Python summary |
| `caeses44_current_branch_roundtip_passage_only_case_read_skipzones_20260603_001` | current zero-case restart | passage only, no re-split, per-zone wall reports skipped | timed out at `1200.22 s`, no Python summary |

The CFD host process check after the timeout attempts found no remaining `fluent`, `fl_mpi`, or `python` processes. No reboot was performed.

## Code Change

The MRF wrapper and runner now support granular detailed-report skips:

- `-SkipNativeForceMomentQueries`
- `-SkipVelocityTriangleAudit`
- `-SkipPassageFieldSampleAudit`
- `-SkipWallFieldDiagnostics`
- `-SkipPropWallZoneReports`

Verification:

- `python -m py_compile C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py`
- PowerShell parse check on `C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1`

## Decision

The current setup gate remains useful, but the field-audit runner still enters a heavy case/surface enumeration path before it can write a summary. The next implementation step is a compact current-case probe that avoids broad all-surface PyFluent field enumeration and samples only a small fixed set of explicitly named passage planes or preselected reporting surfaces.

Do not use the older generated outlet-domain next command that points at the June 1 stationary-wall checkpoint as current-branch release evidence. Current branch evidence must remain fresh to:

`C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`

## Next Action

Patch or add a compact field probe with a bounded surface list, then run it from the current June 3 zero-case restart with:

- zero iterations
- no case/data write
- no prop-wall re-split
- no per-zone wall reports
- timeout under 20 minutes

Only after that compact probe writes a summary should the MRF physics gate be rebuilt.
