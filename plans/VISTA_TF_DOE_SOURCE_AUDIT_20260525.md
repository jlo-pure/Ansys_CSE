# Vista TF DOE Source Audit - 2026-05-25

## Trigger

User reported that several Vista TF DOE outputs did not change across geometry iterations even though other metrics were moving correctly. Audited:

- Remote DOE export: `C:\ansys_projects\codex_cse_macros\doe.csv`
- Active project source: `C:\ansys_projects\IE_CW_VTF_files\dp74`
- Active macro: `C:\ansys_projects\codex_cse_macros\VistaTFCentrifugalCompressorReport.cse`

## Findings

The DOE inputs varied across all 12 exported rows. These outputs also varied normally:

- `VTF 00 OBJ Etap tt pct MAX`
- `VTF 01 CON PRtt 2p00 to 4p00`
- `VTF 02 CON Tip Mach LE 1p25`
- `VTF 03 CON Flow Coeff 0p04 to 0p16`
- `VTF 04 CON Discharge Temp C LE 210`
- `VTF 05 CON Cordier Dev pct ABS LE 15`
- `VTF 20 INFO Corrected Mass Flow lbm min`
- `VTF 21 INFO Corrected Speed krpm`
- `VTF 22 INFO Shaft Power hp`

These outputs were frozen in the DOE:

- `VTF 06 CON TE Rake Fwd 20to30deg = -0.95099`
- `VTF 08 CON De Haller Ave GE 0p72 = 0.676203`
- `VTF 09 CON Tip Suction Mach Max LE 1p10 = 0.888136`
- `VTF 10 CON Choke Margin Min GE 0 = 43.8059`

The frozen values exactly matched stale exported files under `dp74\VTF\VTF`:

- `row_01_loading_VTF.csv`: De Haller average `0.676203`, choke margin minimum `43.805851`
- `row_01_tip_VTF.csv`: suction-side tip Mach maximum `0.888136`
- `VTF.geo`: produced the old theta-based rake value

The row/geo export files were last modified around `2026-05-25 20:41`, while `designPoint.wbdp` was modified around `2026-05-25 21:22`. The row-source age was about `2488 s`, proving those row files were stale relative to the design point.

`designPoint.wbdp` contained fresher live Blade Design source data, including:

- `RakeAngle = 30 [deg]`
- `MrelLEshr = 0.82372576`
- `RelVelRatioMod = 0.7200034`

It did not contain the full row loading/tip distributions; Workbench stores those as external file references and CFX-Post row objects. Therefore row-derived De Haller/choke/tip-suction metrics should use the original live Vista TF row objects when available. CSV parsing remains a fallback only, and fallback CSVs must be fresh relative to `designPoint.wbdp`.

## Macro Change

`VistaTFCentrifugalCompressorReport.cse` build `20260526p2236` now:

- Reads `designPoint.wbdp` by walking upward from the active Vista TF data path.
- Uses live `RakeAngle` for `VTF 06 CON TE Rake Fwd 20to30deg` when available; `VTF.geo` is only a fallback.
- Adds live `VTF 12 CON LE Shroud Rel Mach LE 1p10` from `MrelLEshr`.
- Prefers live CFX-Post row variables on the original Vista TF row objects for compact row metrics when available, using hidden temporary chart exports to scalarize the values inside the macro before writing numeric CEL aliases:
  - `VTF 08 CON De Haller Ave GE 0p72 = lengthAve(de_haller)@VTF Row 1 Loading`
  - `VTF 09 CON Tip Suction Mach Max LE 1p10 = maxVal(M_s)@VTF Row 1 Tip`
  - `VTF 10 CON Choke Margin Min GE 0 = minVal(choke_margin)@VTF Row 1 Loading`
- Avoids live row reductions on DP-scoped clones such as `VTF DP74 Row 1 Loading`; build `20260525p2220` could still choose that clone and CFX-Post rejected `de_haller` there even though the base `VTF Row 1 Loading` object exposed the variable.
- Avoids leaving raw row-object reductions in the report table because build `20260526p2225` still displayed `ERROR in cell expression!` even when `VTF 94 INFO Row Live Object Source = 1`, and build `20260526p2235` proved direct `CUEPost::evaluate` reduction attempts can write `cfdpost_error.log` entries.
- Adds `VTF 94 INFO Row Live Object Source`.
- Adds `VTF 11 CON Row Source Fresh EQ 1`.
- Adds `VTF 95 INFO Row Source Age sec`, `VTF 96 INFO DesignPoint Source DP`, `VTF 97 INFO Geo Source DP`, and `VTF 98 INFO Row Source DP`.
- Uses row CSV parsing only as fallback if live row objects are unavailable.
- If row CSV files are stale relative to `designPoint.wbdp` and live row objects are unavailable, forces row-derived optimizer outputs to fail sentinels instead of passing frozen values:
  - De Haller average/min: `-999`
  - Choke margin minimum: `-999`
  - Tip suction Mach maximum: `999`

## Validation

- Local embedded Perl syntax compile passed with stubbed CFX-Post modules.
- Dedicated Vista TF static gate passed:
  `.\tools\test-vista-tf-cse.ps1 -FailOnError`
- `git diff --check` passed for edited files.
- Remote live-row smoke passed on `2026-05-26` with exit code `0`, no stdout/stderr error signatures, and build id `2236`. Evidence: `plans\VISTA_TF_MACRO_LIVE_SMOKE_20260526.json`.
- The live-row smoke returned numeric compact row metrics from original row objects:
  - De Haller average `0.676203012466431`
  - De Haller local minimum `0.477225989103317`
  - Tip suction Mach maximum `0.888136029243469`
  - Choke margin minimum `43.805850982666`
  - `VTF row metric live object source = 1`
- Full workspace health gate passed:
  `.\tools\test-ansys-cse-workspace-health.ps1 -FailOnError`
- Patched macro deployed to:
  `C:\ansys_projects\codex_cse_macros\VistaTFCentrifugalCompressorReport.cse`
- Prior remote macro backups are retained beside the deployed macro as timestamped `.bak_*` files.

## Remaining Limitation

If `VTF 94 INFO Row Live Object Source = 1`, the compact row metrics were scalarized from CFX-Post row-variable chart exports and do not depend on CSV freshness. If it is `0`, fix the upstream Vista TF/Workbench export workflow so `row_01_loading_VTF.csv` and `row_01_tip_VTF.csv` are regenerated for each DOE/design point before the macro is evaluated. In that fallback mode, use `VTF 11 CON Row Source Fresh EQ 1` as the hard source-validity gate.

## 2026-05-26 DOE Recheck

Follow-up evidence is saved in:

- `plans\VISTA_TF_DOE_LIVE_METRIC_RECHECK_20260526.json`
- `plans\VISTA_TF_DOE_LIVE_METRIC_RECHECK_20260526.md`

The existing remote `C:\ansys_projects\codex_cse_macros\doe.csv` was last modified at `2026-05-25T21:27:36`, before build `20260526p2236` was deployed. It still has frozen values for `P96`/`P97`/`P98`/`P99`, while the normal reference outputs such as efficiency, PR, Mach, flow coefficient, corrected flow, speed, and power vary across the 12 DOE rows.

The active `IE_CW_VTF` files currently contain VTF row/global CSV exports only under `dp74`; the other numeric DP folders do not contain `VTF\VTF\row_01_loading_VTF.csv` or `row_01_tip_VTF.csv`. A true DOE movement proof for columns `08`, `09`, and `10` therefore requires Workbench/Vista TF to regenerate row objects/files for multiple design points after the fixed macro is loaded. Because `.lock` and active Workbench processes were present, no second unattended Workbench update was launched against the open project.

The repeatable post-regeneration gate is now:

```powershell
.\tools\test-vista-tf-doe-live-metrics.ps1
```

It is read-only, verifies the remote deployed macro build, pulls/parses the current remote `doe.csv`, checks that the De Haller, tip suction Mach, and choke-margin DOE columns are not frozen, and writes `plans\VISTA_TF_DOE_LIVE_METRIC_RECHECK_latest.json/.md`.
