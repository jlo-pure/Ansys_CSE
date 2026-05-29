# CODEX_VISTA_CCD_1 CFD Promotion Package

Generated from the Codex-owned Vista CCD scratch project.

## Files To Open

Primary review file:

```text
C:\AI_projects\Ansys_CSE\plans\CODEX_VISTA_CCD_1_CFD_PROMOTION_PACKAGE.md
```

Workbench project to inspect:

```text
C:\ansys_projects\codex_vista_ccd\CODEX_VISTA_CCD_1.wbpj
```

Open the Workbench project on `cfd_desktop` and inspect these design points:

- Primary CFD promotion candidate: `DP 54`
- Safer backup candidate: `DP 52`
- Context baseline: `DP 0`
- Low-Mach anchor before power recovery: `DP 42`

## Recommendation

Promote `DP 54` first if the goal is maximum recovered power while staying under the meanline Mach gate. Promote `DP 52` if you want extra Mach margin before committing CFD time.

## Primary Candidate: DP 54

Label: `S4_12_PR290_F230_N114_R034`

Input settings:

| Parameter | Value |
|---|---:|
| PressureRatio | 2.90 |
| MassFlow | 0.230 kg/s |
| Omega | 114000 rev/min |
| RelVelRatio | 0.34 |
| D3Hub | 11.5 mm |
| BetaBlade3ShrUser | 60 deg |
| BetaBlade5 | 46 deg |
| RakeAngle | 28 deg |
| NMain | 9 |

Key meanline outputs:

| Metric | Value |
|---|---:|
| MachU5 | 1.199817 |
| MrelLEshr | 0.945160 |
| EtaIsen | 0.804172 |
| EtaPoly | 0.830889 |
| Power | 29.438887 kW |
| IncLEhub | 12.321180 deg |
| IncLEshr | 1.500000 deg |

Why it is promoted:

- Highest power among candidates that passed both gates: `MachU5 < 1.20` and `MrelLEshr < 1.0`.
- Recovers `+1.324660 kW` versus `DP 42`.
- Keeps `MrelLEshr` comfortably below 1.0.

Risk:

- Very thin Mach margin: `MachU5 = 1.199817`, only `0.000183` below the gate. CFD may move this over the line.

## Backup Candidate: DP 52

Label: `S4_10_PR285_F230_N114_R034`

Input settings:

| Parameter | Value |
|---|---:|
| PressureRatio | 2.85 |
| MassFlow | 0.230 kg/s |
| Omega | 114000 rev/min |
| RelVelRatio | 0.34 |
| D3Hub | 11.5 mm |
| BetaBlade3ShrUser | 60 deg |
| BetaBlade5 | 46 deg |
| RakeAngle | 28 deg |
| NMain | 9 |

Key meanline outputs:

| Metric | Value |
|---|---:|
| MachU5 | 1.190618 |
| MrelLEshr | 0.945160 |
| EtaIsen | 0.803482 |
| EtaPoly | 0.829899 |
| Power | 28.907357 kW |
| IncLEhub | 12.321180 deg |
| IncLEshr | 1.500000 deg |

Why it is kept:

- More usable Mach margin than `DP 54`.
- Still recovers `+0.793131 kW` versus `DP 42`.
- Same LE relative Mach level as `DP 54`.

## Comparison

| Design Point | Role | MachU5 | MrelLEshr | EtaIsen | Power kW | Note |
|---|---|---:|---:|---:|---:|---|
| DP 0 | Original baseline | 1.328643 | 1.092018 | 0.786383 | 34.421328 | Too high Mach and relative Mach |
| DP 42 | Stage 3 low-Mach anchor | 1.188287 | 0.936482 | 0.804597 | 28.114227 | Good Mach, lower power |
| DP 54 | Primary promotion | 1.199817 | 0.945160 | 0.804172 | 29.438887 | Best passing power |
| DP 52 | Backup promotion | 1.190618 | 0.945160 | 0.803482 | 28.907357 | Better Mach margin |

## CFD Promotion Notes

Use `DP 54` as the first CFD candidate if you are comfortable validating a point that sits exactly at the meanline Mach edge. Use `DP 52` if you want lower risk from meanline-to-CFD drift.

Suggested validation checks after CFD:

- Confirm peak/local Mach does not exceed the acceptable limit near impeller exit.
- Confirm LE shroud relative Mach remains below the intended limit.
- Check incidence distribution at hub and shroud.
- Check total pressure recovery and compressor efficiency against the meanline trend.
- Run the existing `CW_8.cse` post-processing after a CFD result exists and compare against the CSE gates.

## Source Artifacts

Stage 4 result files:

```text
C:\AI_projects\Ansys_CSE\plans\CODEX_VISTA_CCD_1_stage4_power_recovery_results.json
C:\AI_projects\Ansys_CSE\plans\CODEX_VISTA_CCD_1_stage4_power_recovery_results.csv
```

Stage 4 journal:

```text
C:\AI_projects\Ansys_CSE\journals\codex_vista_ccd_stage4_power_recovery.wbjn
```
