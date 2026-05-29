# CAESES 4.4 15x23p Source Tip Repair Audit - 2026-05-28

## Purpose

Test source-side CAESES controls that might remove the zero or near-zero blade-tip edges before returning to mesh, MRF, DOE, or RSO work.

## Inputs

- Source CAESES project: `C:\caeses\propeller.fdb`, copied for each run.
- Target anchors: `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.3`, `CHORD_AT_HUB=0.32`, `PITCH_DELTA=0.225918`, `SKEW_TIP=0.2`, `CAMBER_VALUE=0.03`.
- Baseline topology: OCCT-valid solid, `27` faces, `61` edges, `3` edges shorter than `0.1 mm`, and minimum edge length `0.0 mm`.

## Controls Tested

- Chord tip endpoint floor: `|01_blade|functions|chord|auxiliary|p05.setY(...)` at `0.030` and `0.050`.
- Generic blade radius command: `|01_blade|blade.setradius(...)` at `0.95`, `0.98`, `0.99`, `0.995`, `0.999`, `1.001`, `1.005`, and `1.010`.

## Results

| Case | Valid | Edges < 0.1 mm | Min edge mm | xMax mm | Area mm2 | Decision |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| baseline | yes | 3 | 0.0 | 190.281 | 158689.983 | reference |
| p05.Y=0.030 | yes | 3 | 0.0 | 190.384 | 158776.450 | reject |
| p05.Y=0.050 | yes | 3 | 0.0 | 190.530 | 158901.496 | reject |
| blade.setradius(0.95) | yes | 6 | 0.0 | 192.850 | 158919.097 | reject |
| blade.setradius(0.98) | yes | 3 | 0.0 | 192.259 | 158622.483 | reject |
| blade.setradius(0.99) | yes | 3 | 0.0 | 191.754 | 158653.094 | reject |
| blade.setradius(0.995) | yes | 3 | 0.0 | 191.350 | 158671.880 | reject |
| blade.setradius(0.999) | yes | 3 | 0.0 | 190.775 | 158688.940 | reject |
| blade.setradius(1.001) | yes | 3 | 0.0 | 190.334 | 158702.715 | reject |
| blade.setradius(1.005) | yes | 3 | 0.0 | 190.492 | 158737.317 | reject |
| blade.setradius(1.010) | yes | 3 | 0.0 | 190.558 | 158741.056 | reject |

## Evidence

- `plans\CAESES44_15X23P_CHORD_TIP_SOURCE_REPAIR_AUDIT_20260528.csv/.json`
- `plans\CAESES44_15X23P_BLADERADIUS_SOURCE_REPAIR_AUDIT_20260528.csv/.json`
- `plans\CAESES44_15X23P_BLADERADIUS_SWEEP_TOPOLOGY_AUDIT_20260528.csv/.json`
- `plans\CAESES44_15X23P_BLADERADIUS_ABOVE1_TOPOLOGY_AUDIT_20260528.csv/.json`
- `scratch\caeses44_propellertip.fdf` and the decoded creator probe show that the installed CAESES `propellertip` feature builds the tip from blade surface curves to a singularity point at normalized radius `1`.

## Decision

The tested source-side controls do not remove the singular blade-tip topology. The chord endpoint floor preserves the same zero-edge count while increasing envelope and area. The documented generic blade max-radius style command is not a repair here: `0.95` worsens the short-edge count, and the near-1.0 sweep keeps the zero edge while moving xMax.

Industry-standard decision: do not restart DOE/RSO or longer CFD from these source-side variations. Treat the CAESES 4.4 sample `propellertip` as an intrinsic singular tip cap until proven otherwise. The next proper gate is a controlled finite-tip STEP/SpaceClaim/Discovery repair candidate with topology-only audit first, then mesh and short MRF sanity only if it removes the zero-edge signature while preserving the accepted baseline envelope.
