# Vista TF DOE Live Metric Recheck

- Generated: `2026-05-26T10:13:05`
- Status: `fail`
- DOE rows: `12`
- Remote macro build: `2236`
- DOE CSV mtime: `2026-05-25T21:27:36`
- Macro mtime: `2026-05-26T09:27:00`

## Hard Failures

- DOE CSV is older than deployed macro; rerun Workbench/Vista TF after loading the fixed macro.
- Frozen DOE metric: VTF 08 CON De Haller Ave GE 0p72 (P97) uniqueCount=1.
- Frozen DOE metric: VTF 09 CON Tip Suction Mach Max LE 1p10 (P98) uniqueCount=1.
- Frozen DOE metric: VTF 10 CON Choke Margin Min GE 0 (P99) uniqueCount=1.

## Warnings

- Only 1 DP folder(s) contain both VTF row loading and tip CSV exports. DOE columns can still prove movement, but row-file fallback coverage is limited.
- Project lock file exists; this tool did not start Workbench or modify the project.
- Active Workbench processes detected; this tool stayed read-only.

## Key Row-Derived Metrics

- `VTF 08 CON De Haller Ave GE 0p72` (`P97`): unique `1`, range `0`, min `0.676203`, max `0.676203`
- `VTF 09 CON Tip Suction Mach Max LE 1p10` (`P98`): unique `1`, range `0`, min `0.888136`, max `0.888136`
- `VTF 10 CON Choke Margin Min GE 0` (`P99`): unique `1`, range `0`, min `43.8059`, max `43.8059`

## Context Metrics

- `VTF 06 CON TE Rake Fwd 20to30deg` (`P96`): unique `1`, range `0`
- `VTF 11 CON Row Source Fresh EQ 1`: missing from DOE CSV
- `VTF 12 CON LE Shroud Rel Mach LE 1p10`: missing from DOE CSV
- `VTF 94 INFO Row Live Object Source`: missing from DOE CSV
- `VTF 95 INFO Row Source Age sec`: missing from DOE CSV
- `VTF 96 INFO DesignPoint Source DP`: missing from DOE CSV
- `VTF 97 INFO Geo Source DP`: missing from DOE CSV
- `VTF 98 INFO Row Source DP`: missing from DOE CSV
- `VTF 99 INFO Macro Build 20260526p2236`: missing from DOE CSV

## Moving Reference Outputs

- `VTF 00 OBJ Etap tt pct MAX` (`P90`): unique `11`, range `0.829999999999998`
- `VTF 01 CON PRtt 2p00 to 4p00` (`P91`): unique `12`, range `0.8887`
- `VTF 02 CON Tip Mach LE 1p25` (`P92`): unique `12`, range `0.1913`
- `VTF 03 CON Flow Coeff 0p04 to 0p16` (`P93`): unique `12`, range `0.0161`
- `VTF 04 CON Discharge Temp C LE 210` (`P94`): unique `12`, range `43.244`
- `VTF 05 CON Cordier Dev pct ABS LE 15` (`P95`): unique `12`, range `7.9721`
- `VTF 20 INFO Corrected Mass Flow lbm min` (`P100`): unique `12`, range `2.9133`
- `VTF 21 INFO Corrected Speed krpm` (`P101`): unique `12`, range `18.647`
- `VTF 22 INFO Shaft Power hp` (`P102`): unique `12`, range `8.8836`

## DP Row Export Coverage

- `dp0`: VTF `False`, loading `False`, tip `False`
- `dp1`: VTF `False`, loading `False`, tip `False`
- `dp70`: VTF `False`, loading `False`, tip `False`
- `dp72`: VTF `False`, loading `False`, tip `False`
- `dp73`: VTF `False`, loading `False`, tip `False`
- `dp74`: VTF `True`, loading `True`, tip `True`

## Interpretation

The current remote DOE export is not yet acceptable for row-derived optimization constraints. Regenerate the DOE/results in Workbench/Vista TF with the deployed macro loaded, then rerun this tool.
