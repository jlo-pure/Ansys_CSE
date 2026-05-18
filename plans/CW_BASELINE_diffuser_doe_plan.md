# CW Baseline Diffuser DOE Run Plan

Generated from `CW_BASELINE` handoff run `remote_runs/20260517_212821`.

## Decision

Run a small controlled diffuser-area proxy branch before changing blade loading.

The current CSE recommendation is:

```text
TYPE: aero_doe
NEXT CHANGE: Perturb diffuser width or area ratio by +/-5% while keeping wheel geometry fixed.
```

## Current Status

- Case status: `CFDPOST_OK`
- Trust: `MEDIUM 67`
- DOE include: `1`
- Strategy: `DIFFUSER DOE`
- Fingerprint: `choke/shock-limited | diffuser-loss-dominated | under-loaded`

Non-blocking cautions to keep on the dashboard:

- Power balance: `0.0308926403522491`; caution above `0.025`, hard reject above `0.050`
- Rothalpy conservation: `0.0273869186639786`; caution above `0.020`, hard reject above `0.050`
- Yplus max: `8.5420970916748`; strict SST caution above `2`, hard wall-function reject above `300`

## Workbench Project

Use `IE_CW_VTF` for the first response-surface/meanline branch:

```text
C:\ansys_projects\IE_CW_VTF.wbpj
```

Reason: it is the newest compact compressor meanline/response-surface project and has recent Workbench journal history showing how to duplicate design points.

## Design Variables

Latest observed editable Workbench input set in `journal26.wbjn`:

| Parameter | Meaning from project log / journal | Use in this branch |
|---|---|---|
| `P1` | PressureRatio | Hold fixed |
| `P2` | MassFlow | Hold fixed |
| `P3` | Omega | Hold fixed |
| `P5` | `D3Hub` / stage-3 hub diameter proxy | Primary +/-5% diffuser-area proxy |
| `P6` | `BetaBlade3ShrUser` | Hold fixed initially |
| `P9` | `BetaBlade5` | Hold fixed initially |

Important: `P5` is a proxy for diffuser/exit area influence, not a guaranteed direct diffuser-width parameter. If Workbench exposes a true diffuser width or diffuser area ratio parameter later, use that instead of `P5`.

## Branch A: Three-Point Diffuser Proxy Sweep

Start from the current accepted compressor baseline/candidate design point in the active VTF project.

Resolved current baseline:

| Field | Value |
|---|---:|
| Design point | `DP 71` |
| `P1` PressureRatio | `2.52281` |
| `P2` MassFlow | `0.17825580955546022 [kg s^-1]` |
| `P3` Omega | `105166.3476892646 [rev min^-1]` |
| `P5` D3Hub / diffuser-area proxy | `10.872789061319656 [mm]` |
| `P6` BetaBlade3ShrUser | `64.00354632608628 [deg]` |
| `P9` BetaBlade5 | `32.783485371206545 [deg]` |

Create three retained candidate design points:

| Candidate | `P5` multiplier | Purpose |
|---|---:|---|
| `CW_DIFF_A0_BASE` | `1.000` (`10.872789061319656 mm`) | Baseline recheck |
| `CW_DIFF_A1_OPEN` | `1.050` (`11.416428514385638 mm`) | Open diffuser/exit area proxy |
| `CW_DIFF_A2_CLOSE` | `0.950` (`10.329149608253673 mm`) | Close diffuser/exit area proxy |

Hold `P1`, `P2`, `P3`, `P6`, and `P9` fixed for all three candidates.

## Required Post-Run Validation

After each candidate produces a CFX result, run:

```powershell
.\tools\run-cfdpost-case.ps1 -CaseKey <new_case_key>
```

Track these metrics from the generated handoff:

- `Diffuser priority index`
- `CON Cp Diffuser 0p40 to 0p60`
- `LOSS Diffuser Loss Fraction INFO`
- `Pt TE Non Uniformity`
- `GATE Power Error LE 0p025`
- `GATE Rothalpy Error LE 0p020`
- `GATE Eff Cross Check LE 0p030`
- `GATE Yplus Max LE 2 SST`

## Ranking Rule

Prefer the candidate that:

1. Lowers diffuser priority index.
2. Lowers diffuser loss fraction.
3. Keeps `CON Cp Diffuser 0p40 to 0p60` in range.
4. Does not increase rotor loss fraction by a comparable amount.
5. Does not turn any reliability caution into a hard DOE blocker.

## Stop Conditions

Stop this branch if any candidate:

- Pushes power error above `0.050`.
- Pushes rothalpy error above `0.050`.
- Pushes efficiency cross-check above `0.030`.
- Pushes Yplus above `300`.
- Reduces diffuser priority but sharply increases rotor loss, TE Mach non-uniformity, or LE shroud Mach.

## If Branch A Fails

If neither `+5%` nor `-5%` improves diffuser priority without hurting rotor metrics, switch to Branch B:

```text
SPANWISE MATCH DOE
```

Use `P6` and `P9` as the first blade-angle redistribution knobs, because the CSE also flags high LE/TE span mismatch.

## Execution Order

1. Review `journals/cw_diffuser_proxy_doe_ready.wbjn`.
2. Run it with `tools/run-workbench-journal.ps1` in dry-run mode first.
3. Execute the Workbench journal only after dry-run confirms paths and project key.
4. Harvest the design-point log with `tools/export-designpoint-log.ps1`.
5. Add new CFD-Post result cases to `config/cfd-pipeline.json`.
6. Run `tools/run-cfdpost-case.ps1` on each new case.
7. Compare `case-status.json` and `*_ai_recommendation.json` across candidates.
