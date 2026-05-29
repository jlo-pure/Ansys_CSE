# Rev4 BGD Meridional Audit

## Purpose

This audit adds a fast, non-GUI geometry sanity gate for Rev4 BladeGen candidates that only emit `Blade.bgd`.

The hidden Workbench/DesignModeler screenshot route is not reliable enough for unattended use right now. Multiple `Geometry.RunScript` / `SendCommand` attempts either failed on API signature or timed out before status update, even against a visual-copy project. Do not use that route as the next promotion gate without a short isolated retry and process cleanup.

## Tooling

Local plotter:

```text
C:\AI_projects\Ansys_CSE\tools\plot-bladegen-bgd-meridional.py
```

Inputs copied from the CFD host:

```text
C:\AI_projects\Ansys_CSE\visuals\bladegen_bgd\R4BC_006_PR324_F255_RV280_N1220_6P6.bgd
C:\AI_projects\Ansys_CSE\visuals\bladegen_bgd\R4BC_008_PR323_F260_RV280_N1220_6P6.bgd
C:\AI_projects\Ansys_CSE\visuals\bladegen_bgd\R4R2_011_PR325_F255_RV280_7P7.bgd
```

Generated visual audit plots:

```text
C:\AI_projects\Ansys_CSE\visuals\bladegen_bgd\R4BC_006_PR324_F255_RV280_N1220_6P6_meridional_audit.png
C:\AI_projects\Ansys_CSE\visuals\bladegen_bgd\R4BC_008_PR323_F260_RV280_N1220_6P6_meridional_audit.png
C:\AI_projects\Ansys_CSE\visuals\bladegen_bgd\R4R2_011_PR325_F255_RV280_7P7_meridional_audit.png
```

Summary table:

```text
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_REV4_bgd_meridional_summary.csv
```

Command:

```powershell
python .\tools\plot-bladegen-bgd-meridional.py `
  .\visuals\bladegen_bgd\R4BC_006_PR324_F255_RV280_N1220_6P6.bgd `
  .\visuals\bladegen_bgd\R4BC_008_PR323_F260_RV280_N1220_6P6.bgd `
  .\visuals\bladegen_bgd\R4R2_011_PR325_F255_RV280_7P7.bgd `
  --out-dir .\visuals\bladegen_bgd `
  --summary .\plans\CODEX_TT_650_67MM_REV4_bgd_meridional_summary.csv
```

## Findings

The plotter reads the plain-text BGD curve sets, plots the hub/shroud flowpath and the first two cross-passage curves, and reports the cross-passage axial span at the exducer/tip section. Treat this as a BGD-level geometry gate, not as final CAD proof.

Measured values:

```text
R4BC_006 6+6:
  TE/exducer radius: 33.2698 mm
  TE/exducer axial span: 20.0688 mm
  Max flowpath radius: 53.3387 mm

R4BC_008 6+6:
  TE/exducer radius: 33.2823 mm
  TE/exducer axial span: 20.1268 mm
  Max flowpath radius: 53.4091 mm

R4R2_011 7+7:
  TE/exducer radius: 33.1351 mm
  TE/exducer axial span: 16.9260 mm
  Max flowpath radius: 50.0612 mm
```

The user's visual concern is confirmed at BGD level. The current 6+6 candidates have a far-too-tall exducer/tip-height presentation for a compact 67 mm automotive compressor. The 7+7 reference is less severe but still not acceptable as a final geometry candidate without DesignModeler confirmation.

## Decision

Block these candidates from TurboGrid, Vista TF, CFX, and CSE ranking until a new RSO/BladeEditor candidate passes the meridional geometry gate:

```text
Blocked: R4BC_006_PR324_F255_RV280_N1220_6P6
Blocked: R4BC_008_PR323_F260_RV280_N1220_6P6
Reference only: R4R2_011_PR325_F255_RV280_7P7
```

Do not continue by manually guessing shroud edits. The next design pass should be RSO/CCD parameter controlled and should include a hard BGD geometry gate.

## Next RSO Gate

For every new candidate, record and rank:

```text
D5 <= 67 mm
MachU5 <= 1.25
MrelLEshr <= 1.10 target/max
TE/exducer axial span from Blade.bgd
max flowpath radius from Blade.bgd
blade count / splitter count
PR, mass flow, speed, EtaPoly
```

Use a provisional TE/exducer axial-span gate of `<= 8-10 mm` until a DesignModeler-confirmed automotive reference geometry provides a better target. The old DP145 controlled shroud audit showed plausible exit-width values around `6-7 mm`; use that as directional evidence, not a final law.

Recommended next candidate screen:

```text
Blade families: 6+6 and 7+7 first; 10 or 11 full only as controls.
RSO parameters to vary: D3ShrUser, D3Hub, RelVelRatio, BetaBlade3ShrUser, BetaBlade5, RakeAngle, speed.
Reject before CFD if BGD meridional geometry is implausible, even if meanline Mach/diameter metrics pass.
```
