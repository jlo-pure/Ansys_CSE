# Vista TF Available Variables

Date captured: 2026-05-25

Purpose: permanent reference for variables available from Vista TF compressor-wheel exports and the corresponding CFD-Post locations used by `VistaTFCentrifugalCompressorReport.cse`.

Sources checked on CFD host `cfd`:

- `C:\ansys_projects\IE_CW_VTF_files\dp74\VTF\VTF`
- `C:\ansys_projects\IE_CW_2_files\dp213\VTF\VTF`

Both exports had matching row/global headers. If a future Vista TF version or project adds variables, update this file and the CSE macro together.

## Naming Notes

- CFX-Post variable names usually omit CSV units. Example: CSV `M_s[]` is used as `M_s` on the matching CFX-Post location.
- Global scalar values from `global_VTF.csv` are created as CEL expressions by the report macro with the `VTF` prefix. Example: `ref mach` becomes `VTF ref mach`.
- Row variables are exposed on the row-specific locations, for example `M_s on VTF Row 1 Tip`.
- Surface variables are exposed on `VTF Surface`, for example `M_abs on VTF Surface`.
- The main surface export can appear as `VTF.csv` or `test_VTF.csv`; use the data header fields listed under `VTF Surface`.
- Compact row-derived optimizer outputs prefer live CFX-Post variables on the original Vista TF row objects (`VTF Row 1 Loading` / `VTF Row 1 Tip`). Imported Post plot objects still use normalized DP-scoped names such as `VTF DP73 Row 1 Tip` for charts, but those DP-scoped clones are not used for compact live reductions. If the original row objects are unavailable, the macro scalarizes from guarded current row CSV files; it must not use broad filesystem search, stale row-object `Input File` reuse, or active locator deletion for these compact scalars.

## Global VTF Scalars

Source: `global_VTF.csv`

These are scalar expressions, not field variables:

- `f mass inbc`
- `pt inbc`
- `tt inbc`
- `alpha inbc`
- `gamma gas`
- `r gas`
- `cp gas`
- `ref pt`
- `ref tt`
- `ref rhot`
- `ref soundt`
- `ref mue`
- `ref d`
- `ref u`
- `ref omega`
- `ref rpm`
- `ref rps`
- `ref mach`
- `ref phi`
- `ref re`
- `ref mass in`
- `power`
- `etap tt`
- `etap ss`
- `etap ts`
- `etas tt`
- `etas ss`
- `etas ts`
- `pr tt`
- `pr ss`
- `pr ts`
- `er tt`
- `er ss`
- `er ts`
- `pt out`
- `ps out`

## VTF Surface Variables

Source: `VTF.csv` / `test_VTF.csv`

CFX-Post location: `VTF Surface`

- `X`
- `Y`
- `Z`
- `Cm`
- `Cu`
- `Cr`
- `Cz`
- `p`
- `t`
- `pt`
- `tt`
- `s`
- `h`
- `q_o`
- `error`
- `choke`
- `M_rel`
- `M_abs`
- `alpha_flow`
- `beta_flow`
- `rc`
- `Beta`

## Row Streamline Variables

Sources:

- `row_01_hub_VTF.csv`
- `row_01_mean_VTF.csv`
- `row_01_tip_VTF.csv`

CFX-Post locations:

- `VTF Row 1 Hub`
- `VTF Row 1 Mean`
- `VTF Row 1 Tip`

Same variable set exists on each row streamline location:

- `X`
- `Y`
- `Z`
- `f_bl`
- `M`
- `M_s`
- `M_p`
- `w`
- `w_s`
- `w_p`
- `p`
- `p_s`
- `p_p`
- `c_btob`
- `c_htos`
- `beta_bl`
- `beta_fl`
- `dep_angle`
- `gamma_in`
- `gamma_out`

## Row Loading Variables

Source: `row_01_loading_VTF.csv`

CFX-Post location: `VTF Row 1 Loading`

- `X`
- `Y`
- `Z`
- `f_qo`
- `de_haller`
- `cp_ideal`
- `incidence`
- `deviation`
- `Lambda`
- `Lambda_ref`
- `df_lieblein`
- `zweifel`
- `c_lift`
- `c_zw`
- `choke_margin`
- `alpha_flow_te`

## Surface Edge Variables

CFX-Post location: `VTF Surface Edge Polyline 1`

- `Curve Length`

## Current Compact Optimization Variables

The Vista TF CSE intentionally exports a short prioritized handoff instead of every available variable:

- `VTF 00 OBJ Etap tt pct MAX`
- `VTF 01 CON PRtt 2p00 to 4p00`
- `VTF 02 CON Tip Mach LE 1p25`
- `VTF 03 CON Flow Coeff 0p04 to 0p16`
- `VTF 04 CON Discharge Temp C LE 210`
- `VTF 05 CON Cordier Dev pct ABS LE 15`
- `VTF 06 CON TE Rake Fwd 20to30deg`
- `VTF 07 CON TE Reverse Rake Mag LE 0deg`
- `VTF 08 CON De Haller Ave GE 0p72`
- `VTF 09 CON Tip Suction Mach Max LE 1p10`
- `VTF 10 CON Choke Margin Min GE 0`
- `VTF 11 CON Row Source Fresh EQ 1`
- `VTF 12 CON LE Shroud Rel Mach LE 1p10`
- `VTF 13 INFO Hub Mach Min`
- `VTF 14 INFO Hub Load Abs Max`
- `VTF 15 INFO Hub Beta Blade Max deg`
- `VTF 20 INFO Corrected Mass Flow lbm min`
- `VTF 21 INFO Corrected Speed krpm`
- `VTF 22 INFO Shaft Power hp`
- `VTF 94 INFO Row Live Object Source`
- `VTF 95 INFO Row Source Age sec`
- `VTF 96 INFO DesignPoint Source DP`
- `VTF 97 INFO Geo Source DP`
- `VTF 98 INFO Row Source DP`
- `VTF 99 INFO Macro Build 20260531p1127`

De Haller policy for modern automotive compressor-wheel preliminary screening:

- Average or meanline De Haller: `>= 0.72` minimum, `>= 0.75` preferred.
- Local minimum De Haller: diagnostic only; values below about `0.60-0.65` are concerning but should not be the compact optimizer hard gate.
- No useful hard maximum for De Haller; high values usually indicate weak diffusion, unloading, or a definition/check issue.

Implementation note:

- `VTF 06 CON TE Rake Fwd 20to30deg` uses the live BladeEditor/Vista CCD `RakeAngle` from `designPoint.wbdp` when available; `VTF.geo` is only the fallback. `VTF 12 CON LE Shroud Rel Mach LE 1p10` uses live `MrelLEshr` from the same Workbench design source.
- `VTF 08 CON De Haller Ave GE 0p72`, `VTF 09 CON Tip Suction Mach Max LE 1p10`, `VTF 10 CON Choke Margin Min GE 0`, and hub-row INFO metrics `VTF 13...15` prefer live CFX-Post row variables on the original Vista TF row objects when available: export hidden chart data for `de_haller` / `choke_margin` on `VTF Row 1 Loading`, `M_s` on `VTF Row 1 Tip`, and `M` / `c_btob` / `beta_bl` on `VTF Row 1 Hub`, then emit numeric scalar CEL aliases for the optimizer table. `VTF 94 INFO Row Live Object Source = 1` means all compact row-derived handoff metrics are sourced from live row chart exports. DP-scoped imported row clones such as `VTF DP74 Row 1 Loading` are intentionally not used for live row reductions because CFX-Post can expose the variable name but still reject direct CEL reduction. CSV parsing remains only as a guarded fallback because some batch sessions may expose row CSV files without reliable aggregate row objects.
- If live row objects are unavailable and row CSVs are older than `designPoint.wbdp` by more than the macro tolerance, `VTF 11 CON Row Source Fresh EQ 1` is `0`, row-derived constraints use fail sentinels, and `VTF 95 INFO Row Source Age sec` reports the age gap. Check `VTF 96 INFO DesignPoint Source DP`, `VTF 97 INFO Geo Source DP`, and `VTF 98 INFO Row Source DP` to confirm source paths.
