# CODEX_TT_650_67MM Rev 2 Review

## File To Open

Workbench project:

```text
C:\ansys_projects\codex_tt_650_67mm_rev2\CODEX_TT_650_67MM_2.wbpj
```

Primary review design point:

```text
DP 2
```

## What This Wheel Is

This is a Codex-owned Vista CCD compressor meanline project aimed at the manual case:

- Twin turbo.
- About 650 whp total on a Dynojet.
- About 35 psi manifold boost.
- 67 mm maximum wheel/shroud diameter, parameterized as `D3ShrUser = 67 mm`.

This is not a clone of your manual file and does not modify `IE_CW_2`.

## Target Translation

| Target | Value |
|---|---:|
| Manifold absolute PR from 35 psi boost | 3.382 |
| Compressor PR search band | 3.45 to 3.75 |
| Practical per-turbo flow band | 0.265 to 0.310 kg/s |
| Stretch per-turbo flow band | 0.310 to 0.340 kg/s |
| Wheel/shroud diameter gate | `D3ShrUser <= 67.0 mm` |

## Stage 1 Result

Stage 1 found feasible 67 mm meanline points in the target pressure-ratio and flow region. It did not yet find a CFD-promotion point because exit Mach and leading-edge relative Mach are high.

| DP | PR | Flow kg/s | Speed rpm | D3Shr mm | EtaIsen | Power kW | MachU5 | MrelLEshr | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| DP 2 | 3.45 | 0.280 | 150000 | 67.0 | 0.7503 | 45.86 | 1.3837 | 1.2452 | Best current seed |
| DP 3 | 3.50 | 0.280 | 155000 | 67.0 | 0.7427 | 46.97 | 1.4029 | 1.2774 | More PR, more Mach |
| DP 4 | 3.55 | 0.285 | 160000 | 67.0 | 0.7323 | 49.14 | 1.4258 | 1.3184 | Nominal target, too hot aerodynamically |
| DP 7 | 3.45 | 0.300 | 165000 | 67.0 | 0.7043 | 52.34 | 1.4304 | 1.3776 | Higher flow, worse Mach |
| DP 10 | 3.65 | 0.320 | 185000 | 67.0 | 0.6549 | 63.32 | 1.5340 | 1.5513 | Stretch point, too aggressive |

## Recommendation

Use `DP 2` as the Stage 2 seed, not as a CFD promotion candidate.

The next optimization should reduce `MachU5` and `MrelLEshr` while staying near:

- `PR = 3.45 to 3.55`
- `MassFlow = 0.280 to 0.300 kg/s`
- `D3ShrUser = 67 mm`

Stage 2 should vary:

- `RelVelRatio`: 0.34 to 0.42
- `D3Hub`: 9.0 to 11.0 mm
- `BetaBlade3ShrUser`: 58 to 66 deg
- `BetaBlade5`: 40 to 48 deg
- `RakeAngle`: 24 to 34 deg
- `NMain`: 9 to 11

The immediate goal is not maximum power. It is to make one 67 mm, high-PR, target-flow point aerodynamically plausible enough for CFD.

## Source Files

```text
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_TARGET.md
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV2_stage1_exducer_probe_results.csv
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV2_stage1_exducer_probe_results.json
C:\AI_projects\Ansys_CSE\journals\create_codex_tt_650_67mm_rev2.wbjn
C:\AI_projects\Ansys_CSE\journals\codex_tt_650_67mm_rev2_stage1_exducer_probe.wbjn
```
