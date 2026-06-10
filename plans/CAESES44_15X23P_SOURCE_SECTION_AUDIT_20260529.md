# CAESES 15x23p Source Section Audit - 2026-05-29

## Purpose

This gate compares the actual CAESES source distributions available in the saved model evidence against the intended 15 in diameter, 23 in nominal pitch, 3-blade, 4.5 in hub outboard propeller target before any more MRF tuning or DOE/RSO work.

## Inputs

- controlMapCsv: `plans\CAESES44_15X23P_GEOMETRY_CONTROL_MAP_20260528.csv`
- nativeTipJson: `plans\CAESES44_15X23P_NATIVE_TIP_SMOOTHING_ANSYS_GATE_20260528.json`
- rakeReadbackJson: `plans\CAESES44_15X23P_RAKE_TIP_INPLACE_20260528.json`
- directSamplesCsv: `plans\CAESES44_15X23P_SOURCE_CURVE_SAMPLES_20260529.csv`
- diameterIn: `15.0`
- nominalPitchIn: `23.0`
- advanceRatioJ: `1.343157894736842`

## Extraction Status

Direct CAESES curve evaluation is available for this report. The probe sampled each source curve with `getPos(t)`, used the returned vector `x` coordinate as `r/R`, and interpolated the returned `y` value to the standard radial stations. `RAKE_TIP=0.15` and `TIP_SMOOTHING=0.15` are taken from the later readback evidence.

## Station Table

| r/R | pitch in | pitch angle deg | advance angle deg | pitch-advance deg | chord mm | rake mm | skew value | camber/chord | thickness |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0.300 | 14.472 | 45.671 | 54.943 | -9.272 | 60.96 | 0.00 | -0.0852 | 0.0299 | direct_caeses_curve |
| 0.400 | 16.385 | 41.000 | 46.906 | -5.907 | 87.84 | 4.08 | -0.2057 | 0.0297 | direct_caeses_curve |
| 0.500 | 17.848 | 37.144 | 40.533 | -3.389 | 108.43 | 8.16 | -0.2556 | 0.0293 | direct_caeses_curve |
| 0.600 | 18.810 | 33.635 | 35.472 | -1.838 | 122.71 | 12.25 | -0.2601 | 0.0284 | direct_caeses_curve |
| 0.700 | 19.210 | 30.215 | 31.415 | -1.200 | 130.83 | 16.33 | -0.2227 | 0.0265 | direct_caeses_curve |
| 0.800 | 18.975 | 26.717 | 28.121 | -1.404 | 131.71 | 20.41 | -0.1377 | 0.0213 | direct_caeses_curve |
| 0.900 | 18.012 | 23.010 | 25.410 | -2.400 | 118.50 | 24.49 | 0.0148 | 0.0072 | direct_caeses_curve |
| 0.950 | 17.222 | 21.041 | 24.230 | -3.188 | 97.97 | 26.53 | 0.1319 | 0.0015 | direct_caeses_curve |
| 1.000 | 16.204 | 18.976 | 23.149 | -4.172 | 3.08 | 28.57 | 0.3000 | 0.0000 | direct_caeses_curve |

## Findings

- Nominal 0.70R pitch anchor is 19.210 in, within 3.790 in of the 23P target.
- Pitch distribution is highly non-constant: 14.472 to 19.210 in over the audited stations.
- Chord distribution is broad: 3.08 to 131.71 mm in the direct CAESES curve.
- Rake now ramps from 0.00 to 28.57 mm after applying the latest RAKE_TIP=0.15 readback.
- Skew changes sign toward the tip, which matches the desired swept-back visual direction but remains blocked from CFD ranking until baseline physics is solved.
- Thickness is now direct-sampled from CAESES and ranges from 0.0200 to 0.2500 thickness/chord over the audited stations.

## Decision

- Reject the current swept/rake/tip-smoothed CAESES branch as the 15x23P CFD baseline: direct source-curve pitch is about 19.21 in at 0.70R, not 23 in.
- Do not continue MRF solver tuning, DOE, or RSO from this geometry as a performance baseline.
- The next executable gate is a CAESES source edit: rebuild or promote the pitch distribution so the direct curve, not just a control point, matches the intended outboard-prop pitch reference before re-exporting STEP and rerunning mesh/MRF gates.
