# CAESES 15x23P TIP_PARAMETER 0.15 Source-Section Comparison - 2026-05-29

## Purpose

Compare the current saved `TIP_PARAMETER=0.15` CAESES project against the prior direct-source baseline and the user-clean `TIP_PARAMETER=0.17` state before spending more CFD time.

## Inputs

- baseline_tip005_smooth015: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_native_current_curve_confirm_20260529_002`
  Parameters: `TIP_PARAMETER=0.05`, `TIP_SMOOTHING=0.15`, `PITCH_DELTA=0.47855287`, `RAKE_TIP=0.15`, `SKEW_TIP=0.3`
- user_clean_tip017_smooth020: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_user_current_source_curve_20260529_001`
  Parameters: `TIP_PARAMETER=0.17`, `TIP_SMOOTHING=0.2`, `PITCH_DELTA=0.47855287`, `RAKE_TIP=0.15`, `SKEW_TIP=0.3`
- current_tip015_smooth020: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_user_tip015_source_curve_20260529_001`
  Parameters: `TIP_PARAMETER=0.15`, `TIP_SMOOTHING=0.2`, `PITCH_DELTA=0.47855287`, `RAKE_TIP=0.15`, `SKEW_TIP=0.3`

## Station Deltas

| r/R | pitch in | d pitch vs 0.17 | d pitch vs 0.05 | chord mm | d chord vs 0.17 | d chord vs 0.05 | rake mm | skew |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.30 | 18.262 | 0.000000 | 0.000000 | 94.96 | 0.000000 | 34.004250 | 0.00 | -0.0852 |
| 0.40 | 20.175 | 0.000000 | 0.000160 | 113.91 | 0.000000 | 26.067503 | 4.08 | -0.2057 |
| 0.50 | 21.638 | 0.000000 | 0.000177 | 123.81 | 0.000000 | 15.373270 | 8.16 | -0.2556 |
| 0.60 | 22.600 | 0.000000 | 0.000160 | 130.43 | 0.000000 | 7.726793 | 12.25 | -0.2601 |
| 0.70 | 23.000 | 0.000000 | 0.000226 | 134.16 | 0.000000 | 3.327361 | 16.33 | -0.2227 |
| 0.80 | 22.765 | 0.000000 | 0.000177 | 132.85 | 0.000000 | 1.135290 | 20.41 | -0.1377 |
| 0.90 | 21.801 | 0.000000 | 0.000060 | 118.72 | 0.000000 | 0.219489 | 24.49 | 0.0147 |
| 0.95 | 21.012 | 0.000000 | 0.000231 | 98.00 | 0.000000 | 0.029182 | 26.53 | 0.1319 |
| 1.00 | 19.994 | 0.000000 | 0.000000 | 3.08 | 0.000000 | 0.000000 | 28.57 | 0.3000 |

## Key Metrics

- currentVsTip017MaxAbsPitchIn: `0.000000000`
- currentVsTip017MaxAbsChordMm: `0.000000000`
- currentVsTip017MaxAbsRakeMm: `0.000000000`
- currentVsTip017MaxAbsSkew: `0.000000000`
- currentVsTip005MaxAbsPitchIn: `0.000230872`
- currentVsTip005MaxAbsChordMm: `34.004250000`
- currentVsTip005MaxAbsRakeMm: `0.000000000`
- currentVsTip005MaxAbsSkew: `0.000033673`
- currentPitchAt070RIn: `23.000226355`
- currentChordAt070RMm: `134.156418589`
- currentPitchMinusAdvanceAt070Deg: `3.470990434`

## Decision

- Current TIP_PARAMETER=0.15 and the prior user-clean TIP_PARAMETER=0.17 state have identical source pitch/chord/rake/skew/camber/thickness curves at audited stations; TIP_PARAMETER is acting downstream in the PropellerTip/final BRep, not changing the source blade distributions.
- Compared with the earlier TIP_PARAMETER=0.05 / TIP_SMOOTHING=0.15 direct-source baseline, the current geometry has the same 23P pitch anchor but a different chord distribution, with the largest audited change inboard at 0.30R (+34.00 mm). Treat that as a user geometry/control change, not a TIP_PARAMETER-only effect.
- The high MRF load from TIP_PARAMETER=0.15 should not be interpreted as a source pitch/chord error. The next industry-standard gate is solver/near-wall/domain validation on a geometry that is meshable, with source geometry frozen.

