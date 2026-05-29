# CAESES 15x23p Geometry/Kinematics Audit - 2026-05-29

## Purpose

This gate checks whether the corrected-axis high-load CFD result is caused by a basic target-spec or operating-point mistake: wrong diameter, wrong pitch anchor, wrong RPM/speed conversion, or a simple flow/omega sign convention.

Industry-standard check: before more MRF solver tuning or DOE/RSO, the propeller geometry and operating point must be traceable to the stated open-water target. For a commercial `15 x 23` propeller, the headline pitch is normally treated as a nominal/reference pitch, not proof that every radial station is exactly 23 in. Therefore this gate checks both the nominal `0.7R` anchor and the spanwise pitch distribution.

## Evidence

- Audit script: `C:\AI_projects\Ansys_CSE\tools\build-caeses44-geometry-kinematics-audit.py`
- Source control map: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_GEOMETRY_CONTROL_MAP_20260528.csv`
- Source STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_smoothing_default015_default_export_verify_20260528_001\caeses44_default_tip_smooth015.step`
- Prior sign matrix: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_BASELINE_EXPLICIT_AXIS_FLOW_REPRODUCTION_20260528.csv`
- Machine-readable results: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_GEOMETRY_KINEMATICS_AUDIT_20260529.csv` and `.json`

## Operating Point

| Quantity | Value |
|---|---:|
| Engine RPM | `3800` |
| Gear ratio | `2.5` |
| Prop RPM | `1520` |
| Omega | `159.174027781883 rad/s` |
| Actual speed | `29 mph` = `12.96416 m/s` |
| Diameter | `15 in` = `0.381 m` |
| Advance ratio `J = VA / nD` | `1.343157894736842` |
| Nominal pitch speed | `33.1061 mph` |
| Slip from nominal 23P | `12.4027%` |

This clears the operating-point arithmetic. The earlier user estimate was right: `3800 / 2.5 = 1520 rpm` at the prop.

## STEP Geometry Check

FreeCAD imported the CAESES STEP directly on the source `Z` shaft axis:

| Quantity | Value |
|---|---:|
| Object count | `1` |
| Radial max | `190.50000000000048 mm` |
| Diameter from vertices | `381.00000000000097 mm` |
| Axis span | `114.3 mm` |

This rules out a scale or headline diameter mistake in the current exported STEP.

## Pitch Distribution

The audit uses the CAESES radial pitch control points from the geometry-control map and a linearized control-point interpolation. It is not a substitute for a future direct CAESES curve-evaluation probe, but it is sufficient to check the nominal pitch anchor and gross incidence.

| r/R | P/D | Pitch in | Pitch angle deg | Advance angle deg | Pitch - advance deg |
|---:|---:|---:|---:|---:|---:|
| `0.300000` | `0.964823` | `14.4723` | `45.6712` | `54.9431` | `-9.2719` |
| `0.500000` | `1.247997` | `18.7200` | `38.4671` | `40.5331` | `-2.0660` |
| `0.600000` | `1.389584` | `20.8438` | `36.3975` | `35.4724` | `0.9251` |
| `0.701527` | `1.533334` | `23.0000` | `34.8276` | `31.3599` | `3.4677` |
| `0.800000` | `1.383862` | `20.7579` | `28.8381` | `28.1212` | `0.7169` |
| `0.900000` | `1.232072` | `18.4811` | `23.5455` | `25.4098` | `-1.8644` |
| `1.000000` | `1.080282` | `16.2042` | `18.9763` | `23.1487` | `-4.1724` |

The 23P nominal anchor passes: at `r/R=0.70152732`, `P/D=1.53333356`, giving `23.0000034 in`.

The spanwise distribution is not constant 23P. It is about `14.5 in` near the hub, exactly `23 in` near `0.70R`, and about `16.2 in` at the tip. That may be an intentional CAESES sample distribution, but it should not be treated as a constant-pitch production propeller unless the user explicitly accepts this distribution.

## Chord/Area Proxy

Using the available chord control points as `c/R`, the conservative trapezoid proxy gives:

- `integral(c/R d(r/R)) = 0.45228933686738804`
- `3-blade expanded-area-ratio proxy = 0.4319045020212013`

This is not obviously large enough to explain `KT > 1.8` by itself. A real section-geometry audit is still needed because this proxy does not validate actual leading/trailing edge, blade side, or thickness/camber convention.

## Sign/Convention Result

The prior explicit-axis sign matrix remains decisive. The closest rejected sign combination by `KT` is:

- Case: `explicit_axis_reverse_plusomega`
- Flow direction: `plus-x-to-minus-x`
- Omega: `159.174027781883 rad/s`
- `KT=0.948080`
- Ratio to accepted historical `KT`: `5.59494x`

So the high-load result is not fixed by simply flipping flow direction or omega sign.

## Decision

Cleared:

- Prop RPM and omega are correct for `3800 rpm / 2.5`.
- Speed conversion is correct for `29 mph`.
- STEP scale and 15 in diameter are correct.
- The CAESES pitch control map does hit `23 in` at the nominal `0.70R` reference.

Not cleared:

- The CAESES sample is not a constant 23P blade distribution.
- Existing flow/omega sign sweeps do not recover a plausible response.
- The actual blade section geometry has not yet been audited directly from CAESES curve evaluation or exported section cuts.

Industry-standard decision: stop solver tuning for now. The next gate should be a source-section audit: extract/evaluate actual CAESES pitch, chord, skew, rake, camber, and thickness at standard stations, then compare them to the intended common outboard-prop geometry before another MRF branch.
