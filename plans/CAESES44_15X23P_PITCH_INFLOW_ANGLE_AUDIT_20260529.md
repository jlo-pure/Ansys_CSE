# CAESES 15x23p Pitch-Inflow Angle Audit - 2026-05-29

Status: `PITCH_INFLOW_ANGLE_AUDIT_COMPLETE`

## Operating Point

- Target speed: `29.0 mph`
- Propeller speed: `1520.0 rpm`
- Advance per revolution: `20.1474 in/rev`
- Advance ratio J: `1.343158`

## Case Summary

| Case | Main-span negative stations | Chord-weighted margin deg | Chord-weighted margin in | Zero-slip speed range mph | Decision |
|---|---:|---:|---:|---:|---|
| `pre_repair_pitch19p2_at_70R` | `6/6` | `-2.1567` | `-1.7321` | `20.831-27.651` | Reject: water advance exceeds local pitch over the main blade. |
| `repaired_pitch23_at_70R` | `0/6` | `2.4785` | `2.0574` | `26.286-33.106` | Accept source pitch: main-span pitch margin is positive, but CFD setup still fails. |

## Station Detail

| Case | r/R | pitch in | advance in | zero-slip mph | pitch-advance deg | classification |
|---|---:|---:|---:|---:|---:|---|
| `pre_repair_pitch19p2_at_70R` | `0.3` | `14.4723` | `20.1474` | `20.831` | `-9.2719` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `0.4` | `16.3854` | `20.1474` | `23.585` | `-5.9066` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `0.5` | `17.8484` | `20.1474` | `25.691` | `-3.3889` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `0.6` | `18.8103` | `20.1474` | `27.075` | `-1.8375` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `0.7` | `19.2105` | `20.1474` | `27.651` | `-1.2002` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `0.8` | `18.975` | `20.1474` | `27.313` | `-1.4038` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `0.9` | `18.0116` | `20.1474` | `25.926` | `-2.3995` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `0.95` | `17.2218` | `20.1474` | `24.789` | `-3.1884` | `towed_or_negative_incidence_risk` |
| `pre_repair_pitch19p2_at_70R` | `1.0` | `16.2042` | `20.1474` | `23.324` | `-4.1724` | `towed_or_negative_incidence_risk` |
| `repaired_pitch23_at_70R` | `0.3` | `18.2619` | `20.1474` | `26.286` | `-2.6879` | `towed_or_negative_incidence_risk` |
| `repaired_pitch23_at_70R` | `0.4` | `20.1749` | `20.1474` | `29.04` | `0.039` | `near_neutral` |
| `repaired_pitch23_at_70R` | `0.5` | `21.6379` | `20.1474` | `31.145` | `2.0294` | `positive_propulsive_margin` |
| `repaired_pitch23_at_70R` | `0.6` | `22.5998` | `20.1474` | `32.53` | `3.163` | `positive_propulsive_margin` |
| `repaired_pitch23_at_70R` | `0.7` | `23.0` | `20.1474` | `33.106` | `3.4707` | `positive_propulsive_margin` |
| `repaired_pitch23_at_70R` | `0.8` | `22.7646` | `20.1474` | `32.767` | `3.0044` | `positive_propulsive_margin` |
| `repaired_pitch23_at_70R` | `0.9` | `21.8012` | `20.1474` | `31.38` | `1.7951` | `positive_propulsive_margin` |
| `repaired_pitch23_at_70R` | `0.95` | `21.0113` | `20.1474` | `30.244` | `0.9128` | `positive_propulsive_margin` |
| `repaired_pitch23_at_70R` | `1.0` | `19.9938` | `20.1474` | `28.779` | `-0.1581` | `near_neutral` |

## Interpretation

- The pre-repair branch was effectively being advanced faster than its local geometric pitch over the useful blade span. That can make the prop behave like it is being driven/towed by the flow rather than cleanly loading as a 23P propeller.
- The repaired branch removes that specific low-pitch defect over the main span, but the repaired MRF smoke still has nonphysical load and y+, so the remaining blocker is probably setup/handedness/sign/wall-treatment rather than only pitch magnitude.
- This is an industry-standard pre-CFD sanity check: compare local geometric helix angle against the inflow helix angle before trusting force coefficients.
