# CODEX_TT_650_67MM_3 Rev3 Results

Fresh Vista CCD project:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_d5cap\CODEX_TT_650_67MM_3.wbpj
```

Rev3 treats `D5` as the hard 67 mm exducer/exit gate from the start. The target gates used for scoring were:

- `D5 <= 67 mm`
- `MachU5 <= 1.25`
- `MrelLEshr <= 1.10`
- Flow target near or above `35 lb/min` per turbo for the approximate twin-turbo 650 whp range
- Pressure ratio target as high as possible toward the 35 psi manifold requirement

## Main Findings

The strict `D5 <= 67 mm` interpretation is feasible, but it forces an extremely narrow Mach margin at the requested power/boost class.

Best strict target-flow candidates found:

| Tier | DP | PR | Flow lb/min/turbo | Speed krpm | NMain | D5 mm | MachU5 | MrelLEshr | EtaIsen | Note |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Conservative frontier | 145 | 3.18 | 35.05 | 123.0 | 16 | 65.98 | 1.2487 | 1.0468 | 0.7853 | Best target-flow point before blade count gets very aggressive. |
| Aggressive frontier | 167 | 3.20 | 35.05 | 123.0 | 18 | 66.03 | 1.2497 | 1.0468 | 0.7847 | Passes, but only 0.0003 Mach margin. |
| Meanline feasibility | 203 | 3.22 | 35.05 | 122.5 | 22 | 66.23 | 1.2483 | 1.0435 | 0.7844 | Useful as a bound; blade count needs CAD/stress review. |
| Meanline feasibility | 228 | 3.24 | 35.03 | 122.0 | 24 | 66.53 | 1.2489 | 1.0400 | 0.7853 | Highest PR found while staying just above 35 lb/min. |
| Max PR below flow target | 230 | 3.25 | 34.92 | 122.5 | 26 | 66.31 | 1.2498 | 1.0421 | 0.7853 | Passes Mach/D5, but misses flow and uses very high blade count. |

## Recommendation

Use `DP 145` or `DP 167` as the realistic next CAD/CFD seed, not the higher blade-count meanline-only points.

- `DP 145` is the cleaner engineering seed: PR 3.18, 35.05 lb/min/turbo, `NMain=16`, `D5=65.98 mm`, `MachU5=1.2487`.
- `DP 167` is the higher pressure seed: PR 3.20, 35.05 lb/min/turbo, `NMain=18`, `D5=66.03 mm`, `MachU5=1.2497`.
- `DP 228` shows that PR 3.24 can be made to pass the meanline gates, but `NMain=24` is a red flag for a 67 mm automotive compressor until solidity, throat, manufacturing, stress, and CFD diffusion checks are done.

## Engineering Interpretation

The limiting trade is not D5 alone. The tight corner is:

```text
high PR + 35 lb/min/turbo + D5 <= 67 mm + MachU5 <= 1.25
```

As PR rises, the design has to spend almost all of the tip-speed Mach allowance. Raising blade count in Vista CCD helps the meanline solution keep the gates satisfied, but this may be hiding a real 3D blade loading, blockage, stress, and manufacturability problem.

The most defensible next workflow is:

1. Promote `DP 145` and `DP 167` to blade geometry/CAD inspection.
2. Check blade solidity, throat area, minimum blade spacing, leading-edge thickness, and backsweep.
3. Run Vista TF/CFX on the promoted candidates.
4. Use CSE post-processing to compare `MrelLEshr`, tip Mach, efficiency, pressure ratio, flow, diffusion, outlet temperature, and map stability.
5. Treat `DP 228` as a high-PR bound, not a recommended wheel yet.

## Evidence Files

- `plans/CODEX_TT_650_67MM_REV3_recommended_frontier.csv`
- `plans/CODEX_TT_650_67MM_REV3_best_strict_candidates.csv`
- `plans/CODEX_TT_650_67MM_REV3_stage1_automotive_metrics.csv` through `plans/CODEX_TT_650_67MM_REV3_stage10_automotive_metrics.csv`
- `journals/codex_tt_650_67mm_rev3_stage1_d5_mach_crossover.wbjn` through `journals/codex_tt_650_67mm_rev3_stage10_pr324_cleanup.wbjn`
