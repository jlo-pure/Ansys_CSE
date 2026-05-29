# CAESES 15x23p RAKE_TIP In-Place Edit

Applied `RAKE_TIP` directly to the selected CAESES `.fdb` after the user closed the CAESES window.

## Edited File

`C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_view_20260528_001\propeller.fdb`

## Backup

`C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_view_20260528_001\propeller.before_rake_tip_20260527_212413.fdb`

## Exported STEP

`C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_view_20260528_001\swept_skew030_with_rake_tip_param_final.step`

STEP bytes: `3928259`

## Added Control

| Item | Value |
|---|---|
| Top-level parameter | `|00_parameters|RAKE_TIP` |
| Final value | `0.15` |
| Bounds | `0.00..0.30` |
| Driven point | `|01_blade|functions|rake|auxiliary|p01` |
| Driven coordinate | `Y` |

Dependency proof: fresh reopen verified RAKE_TIP is FParameter value 0.15; p01 suppliers include |00_parameters|RAKE_TIP; p01.Y is 0.15; SKEW_TIP stayed 0.30; CHORD_AT_HUB stayed 0.32.

## Decision

Use this same `.fdb` for visual inspection and small rake adjustments. This is still source-geometry evidence only; topology and mesh gates must pass before any MRF solve or DOE use.
