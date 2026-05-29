# CODEX_TT_650_67MM_3 Rev3 Promotion Package

Workbench project to open on the CFD host:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_d5cap\CODEX_TT_650_67MM_3.wbpj
```

Promoted design-point artifacts copied locally:

```text
C:\AI_projects\Ansys_CSE\harvest\rev3_promoted_dp145_dp167
```

Remote promoted design-point folders:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_d5cap\CODEX_TT_650_67MM_3_files\dp145
C:\ansys_projects\codex_tt_650_67mm_rev3_d5cap\CODEX_TT_650_67MM_3_files\dp167
```

## Promoted Candidates

| Candidate | Role | PR | Flow kg/s | Flow lb/min/turbo | Speed krpm | NMain | D5 mm | D5 margin mm | MachU5 | MrelLEshr | EtaIsen | Power kW/turbo | ThroatAreaLE mm2 | B5 mm |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DP145 | Cleaner seed | 3.18 | 0.265 | 35.05 | 123.0 | 16 | 65.98 | 1.02 | 1.2487 | 1.0468 | 0.7853 | 38.27 | 760.3 | 13.60 |
| DP167 | Higher-PR seed | 3.20 | 0.265 | 35.05 | 123.0 | 18 | 66.03 | 0.97 | 1.2497 | 1.0468 | 0.7851 | 38.52 | 718.5 | TBD |

## Gate Status

Both promoted points satisfy the current strict meanline gates:

- `D5 <= 67 mm`
- `MachU5 <= 1.25`
- `MrelLEshr <= 1.10`
- Flow at or above approximately `35 lb/min/turbo`

The margin is very tight. Treat both candidates as meanline seeds for blade/CAD/CFD inspection, not final wheel designs.

## CAD And Blade Inspection Checklist

- Confirm the project convention: actual automotive exducer/major diameter must correspond to `D5` and remain `<= 67 mm`.
- Inspect `NMain=16` and `NMain=18` for manufacturable blade spacing, solidity, throat, and minimum metal thickness.
- Compare DP167 against DP145 carefully: DP167 gains pressure ratio but has about 5.5% lower leading-edge throat area, so blockage and incidence risk are higher.
- Check leading-edge shroud/tip relative Mach with mesh and real inlet-temperature sensitivity. Current `MrelLEshr` is below 1.10, but `MachU5` is essentially on the 1.25 limit.
- Run stress and overspeed screening before treating either candidate as viable hardware. Both use about `123 krpm`, `D5 ~= 66 mm`, and `U5 ~= 425 m/s`.
- Check diffuser and volute matching. The current meanline point does not prove stable pressure recovery through the full compressor stage.
- Do not add splitters by default. `NSplit=0` is still a cleaner first CFD seed; splitters should be considered only after solidity, throat, and CAD inspection show a need.
- Require CSE post-processing on any promoted CFD result for pressure ratio, corrected flow, efficiency, `MrelLEshr`, tip Mach, incidence, diffusion, outlet temperature, entropy/nonuniformity, and map-stability flags.

## Promotion Evidence

The promotion journal marked both design points retained/exported and saved the project.

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_d5cap\CODEX_TT_650_67MM_3_promote_status.txt
```

Local supporting files:

```text
C:\AI_projects\Ansys_CSE\journals\codex_tt_650_67mm_rev3_promote_dp145_dp167.wbjn
C:\AI_projects\Ansys_CSE\harvest\rev3_promoted_dp145_dp167\promotion_manifest.csv
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV3_RESULTS.md
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV3_recommended_frontier.csv
```

## Recommended Next Step

Build and run the first blade/throughflow/CFX promotion path on `DP145`. Keep `DP167` as the higher-pressure comparison point after DP145 passes basic geometry, stress, and CFD sanity checks.
