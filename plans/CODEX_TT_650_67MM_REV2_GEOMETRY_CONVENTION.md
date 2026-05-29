# CODEX_TT_650_67MM Rev 2 Geometry Convention Check

## Conclusion

`D5` is the defensible 67 mm exducer / impeller-exit diameter gate for CFD promotion.

The earlier Stage 11 winner `DP 185` is still useful as a meanline boundary point, but it is not valid for a strict 67 mm exducer cap because `D5 = 92.21 mm`.

No tested Rev2 point through Stage 12 both:

- passes `MachU5 <= 1.25` and `MrelLEshr <= 1.10`
- satisfies `D5 <= 67 mm`

## Evidence From Workbench Design-Point Storage

The Workbench `designPoint.wbdp` storage for `DP 185` contains:

| Field | Value |
|---|---:|
| `D3ShrUser` | `67 mm` |
| `DLEhub` | `10.00 mm` |
| `DLEshr` | `53.62 mm` |
| `D5` | `92.21 mm` |
| `U5` | `424.88 m/s` |
| `MachU5` | `1.248571` |
| `MrelLEshr` | `0.822172` |

The same storage block passes downstream `TransferData` with `D5`, `DLEhub`, and `DLEshr`. It does not pass `D3ShrUser` downstream as the exit diameter. That makes `D5` the relevant generated impeller-exit diameter for geometry export and packaging.

Evidence files:

```text
C:\AI_projects\Ansys_CSE\harvest\geometry_convention\dp185_designPoint.wbdp
C:\AI_projects\Ansys_CSE\harvest\geometry_convention\dp171_designPoint.wbdp
C:\AI_projects\Ansys_CSE\harvest\geometry_convention\dp220_designPoint.wbdp
C:\AI_projects\Ansys_CSE\harvest\geometry_convention\geometry_convention_evidence.csv
```

## Best Candidate Under Each Interpretation

If `D3ShrUser = 67 mm` is accepted as the limit:

| DP | PR | Flow lb/min/turbo | Speed krpm | D5 mm | MachU5 | MrelLEshr | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| DP 185 | 3.33 | 35.05 | 88 | 92.21 | 1.2486 | 0.8222 | Best pressure-ratio point |
| DP 171 | 3.32 | 35.71 | 88 | 92.11 | 1.2473 | 0.8275 | Best flow point |

If `D5 <= 67 mm` is required:

| DP | PR | Flow lb/min/turbo | Speed krpm | D5 mm | MachU5 | MrelLEshr | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| DP 220 | 3.30 | 34.39 | 124 | 66.91 | 1.2767 | 1.0489 | Fails MachU5 |
| DP 199 | 3.30 | 34.39 | 126 | 66.99 | 1.2987 | 1.0685 | Fails MachU5 |

Closest Mach-passing Stage 12 point:

| DP | PR | Flow lb/min/turbo | Speed krpm | D5 mm | MachU5 | MrelLEshr | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| DP 208 | 3.10 | 31.75 | 116 | 69.50 | 1.2405 | 0.9705 | Passes Mach, fails D5 |

## Technical Implication

The Rev2 late-stage solution lowered speed to satisfy `MachU5`, but Vista CCD then enlarged `D5` to recover work and flow. Enforcing `D5 <= 67 mm` pushes speed back up and drives `MachU5` over the user limit.

The current evidence says this single-stage 67 mm-exducer Vista CCD compressor family cannot meet the original high-pressure/high-flow target while also satisfying the strict `MachU5 <= 1.25` gate.

## Recommended Next Move

Stop optimizing this Rev2 family as if it can satisfy all constraints.

Start a new track with `D5 <= 67 mm` as the hard geometry gate from the beginning. The target should either:

- relax the pressure/flow expectation for this wheel size
- accept a higher `MachU5` limit with explicit risk
- use a larger exducer
- switch architecture, for example different inducer/exducer family, splitter strategy, or multi-stage/compound assumptions

Source summary:

```text
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV2_geometry_convention_check.json
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV2_d5_limited_all_candidates.csv
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV2_best_d5_valid_candidates.csv
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV2_stage12_automotive_metrics.csv
```
