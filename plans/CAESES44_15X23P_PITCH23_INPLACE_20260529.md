# CAESES 15x23p Pitch-Anchor In-Place Repair - 2026-05-29

## Status

Status: `PITCH23_SOURCE_ANCHOR_REPAIRED`

The active CAESES 4.4 propeller file was updated in place after confirming CAESES was not running on the CFD PC.

## Edited File

`C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`

## Backup

`C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.before_pitch_delta_20260529_015051.fdb`

## Change

| Control | Before | After |
|---|---:|---:|
| `|00_parameters|PITCH_DELTA` | `0.225918` | `0.47855286751601` |

The value was selected from a copy-only direct-curve probe. It shifts the CAESES pitch curve so the evaluated source curve, not just the Bezier/control handle, matches a 23 in nominal pitch at `0.70R` for the 15 in diameter target.

## Exported STEP

`C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller_15x23p_pitch23_direct_curve.step`

STEP bytes: `3805262`

## Direct Source-Curve Proof

Evidence files:

- `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_SOURCE_CURVE_PARAMETERS_PITCH23_20260529.csv`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_SOURCE_CURVE_SAMPLES_PITCH23_20260529.csv`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_SOURCE_SECTION_AUDIT_PITCH23_20260529.md`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_SOURCE_SECTION_AUDIT_PITCH23_20260529.csv`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_SOURCE_SECTION_AUDIT_PITCH23_20260529.json`

Fresh headless CAESES reopen/readback shows:

| Parameter | Value |
|---|---:|
| `RADIUS` | `190.5` |
| `PITCH_DELTA` | `0.47855287` |
| `SKEW_TIP` | `0.3` |
| `RAKE_TIP` | `0.15` |
| `TIP_SMOOTHING` | `0.15` |

Direct curve audit:

| r/R | Pitch in | Pitch/D |
|---:|---:|---:|
| `0.60` | `22.600` | `1.506652` |
| `0.70` | `23.000` | `1.533333` |
| `0.80` | `22.765` | `1.517637` |
| `1.00` | `19.994` | `1.332917` |

## Industry-Standard Decision

Accept this as a source-geometry pitch-anchor repair only. The proper next gate is not DOE/RSO; it is Ansys geometry/topology import and Fluent mesh checking on the repaired STEP, followed by a short real-operating-point MRF smoke if the mesh gate passes.
