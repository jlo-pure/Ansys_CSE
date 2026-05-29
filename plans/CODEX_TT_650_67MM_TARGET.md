# CODEX_TT_650_67MM Target Definition

This target converts the manual twin-turbo case into a compressor meanline design track.

## Manual Case

| Item | Target |
|---|---:|
| Layout | Twin turbo |
| Total wheel power | ~650 whp Dynojet |
| Manifold boost | ~35 psi gauge |
| Compressor exducer maximum | 67 mm |

## Derived Compressor Targets

| Target | Value | Reason |
|---|---:|---|
| Manifold absolute pressure ratio | 3.38 | `(35 psi + 14.6959 psi) / 14.6959 psi` |
| Compressor pressure ratio search band | 3.45 to 3.75 | Allows intercooler, piping, and throttle pressure loss above manifold PR |
| Per-turbo flow practical band | 0.265 to 0.310 kg/s | 650 whp total, twin turbo, broad drivetrain and air/hp assumptions |
| Per-turbo flow stretch band | 0.310 to 0.340 kg/s | Useful if the engine airflow estimate lands high |
| Exducer gate | `D5 <= 67.0 mm` | Vista CCD station 5 diameter is the compressor exit/exducer check for this track |
| Meanline Mach initial gate | `MachU5 <= 1.35` | High-PR feasibility pass; tighten after diameter/flow feasibility is known |
| LE relative Mach initial gate | `MrelLEshr <= 1.15` | High-PR feasibility pass; tighten after the first viable points exist |

## Current Scratch Candidate Status

The previous `CODEX_VISTA_CCD_1` promoted candidate is not a match for this target.

| Candidate | PR | Flow kg/s | D5 mm | MachU5 | Status |
|---|---:|---:|---:|---:|---|
| DP 52 | 2.85 | 0.230 | 67.877 | 1.1906 | Too low PR/flow and above 67 mm |
| DP 54 | 2.90 | 0.230 | 68.402 | 1.1998 | Too low PR/flow and above 67 mm |

## Design Strategy

The new track must run higher pressure ratio and higher flow than the generic starter wheel, while using speed and geometry to keep `D5` at or below 67 mm. This is a tighter and more realistic problem than the earlier generic sweep.

Stage 1 is a feasibility probe:

- Search `PR = 3.45 to 3.75`.
- Search `MassFlow = 0.265 to 0.320 kg/s`.
- Bias speed upward to control diameter.
- Keep `D5 <= 67 mm` as the hard exducer gate.
- Score viable designs by flow, PR proximity, efficiency, and Mach reserve.

## Open Inputs That Would Tighten This

- Engine displacement and redline.
- Fuel and expected lambda.
- Compressor inlet restriction.
- Intercooler pressure drop at 650 whp.
- Target charge temperature after intercooler.
- Whether the 67 mm limit is definitely compressor station-5 exducer OD or a catalog naming convention.

Until those are specified, this file uses conservative default assumptions and treats the 67 mm limit as `D5 <= 67.0 mm`.
