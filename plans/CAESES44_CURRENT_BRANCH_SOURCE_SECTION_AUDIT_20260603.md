# CAESES 15x23p Source Section Audit

## Purpose

This gate compares the actual CAESES source distributions available in the saved model evidence against the intended 15 in diameter, 23 in nominal pitch, 3-blade, 4.5 in hub outboard propeller target before any more MRF tuning or DOE/RSO work.

## Inputs

- controlMapCsv: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_GEOMETRY_CONTROL_MAP_20260528.csv`
- nativeTipJson: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_NATIVE_TIP_MATRIX_TOPOLOGY_20260529.json`
- rakeReadbackJson: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_RAKE_TIP_INPLACE_20260528.json`
- directSamplesCsv: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_current_branch_source_curve_probe_20260603_001\source_curve_samples.csv`
- diameterIn: `15.0`
- nominalPitchIn: `23.0`
- advanceRatioJ: `1.343157894736842`

## Extraction Status

Direct CAESES curve evaluation is available for this report. The probe sampled each source curve with `getPos(t)`, used the returned vector `x` coordinate as `r/R`, and interpolated the returned `y` value to the standard radial stations. Scalar parameter values that are not station curves should be checked against the paired source-curve parameter CSV for the same probe run.

## Station Table

| r/R | pitch in | pitch angle deg | advance angle deg | pitch-advance deg | chord mm | rake mm | skew value | camber/chord | thickness |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0.300 | 18.262 | 52.255 | 54.943 | -2.688 | 94.96 | 0.00 | -0.0852 | 0.0299 | direct_caeses_curve |
| 0.400 | 20.175 | 46.945 | 46.906 | 0.039 | 113.91 | 4.08 | -0.2057 | 0.0297 | direct_caeses_curve |
| 0.500 | 21.638 | 42.563 | 40.533 | 2.029 | 123.80 | 8.16 | -0.2556 | 0.0293 | direct_caeses_curve |
| 0.600 | 22.600 | 38.635 | 35.472 | 3.163 | 130.43 | 12.25 | -0.2601 | 0.0284 | direct_caeses_curve |
| 0.700 | 23.000 | 34.886 | 31.415 | 3.471 | 134.16 | 16.33 | -0.2227 | 0.0265 | direct_caeses_curve |
| 0.800 | 22.765 | 31.126 | 28.121 | 3.004 | 132.85 | 20.41 | -0.1377 | 0.0213 | direct_caeses_curve |
| 0.900 | 21.801 | 27.205 | 25.410 | 1.795 | 118.72 | 24.49 | 0.0148 | 0.0072 | direct_caeses_curve |
| 0.950 | 21.011 | 25.143 | 24.230 | 0.913 | 98.01 | 26.53 | 0.1319 | 0.0015 | direct_caeses_curve |
| 1.000 | 19.994 | 22.991 | 23.149 | -0.158 | 3.08 | 28.57 | 0.3000 | 0.0000 | direct_caeses_curve |

## Findings

- Nominal 0.70R pitch anchor is 23.000 in, error +0.000 in versus the 23P target.
- Pitch distribution is highly non-constant: 18.262 to 23.000 in over the audited stations.
- Chord distribution is broad: 3.08 to 134.16 mm in the direct CAESES curve.
- Rake now ramps from 0.00 to 28.57 mm after applying the latest RAKE_TIP=0.15 readback.
- Skew changes sign toward the tip, which matches the desired swept-back visual direction but remains blocked from CFD ranking until baseline physics is solved.
- Thickness is now direct-sampled from CAESES and ranges from 0.0200 to 0.2500 thickness/chord over the audited stations.

## Decision

- Accept the CAESES source pitch-anchor repair: direct source-curve pitch now matches the intended 23P reference at 0.70R within 0.05 in.
- This is a source-geometry gate pass only; do not start DOE or RSO until STEP export, topology, mesh, and short real-operating-point MRF gates pass on this saved file.
- The next executable gate is to use the repaired STEP from the saved CAESES project for Ansys geometry/topology and Fluent mesh checks before any longer CFD run.
