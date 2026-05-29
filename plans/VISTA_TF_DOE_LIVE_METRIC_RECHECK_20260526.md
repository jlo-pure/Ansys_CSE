# Vista TF DOE Live Metric Recheck - 2026-05-26

## Result

Did not launch a second Workbench DOE update because the project is locked/open and active Workbench processes are present. Existing DOE CSV predates macro build 2236 and still has frozen row-derived metrics.

## Existing DOE Variation

- `VTF 08 CON De Haller Ave GE 0p72` (`P97`): unique `1`, range `0.0`
- `VTF 09 CON Tip Suction Mach Max LE 1p10` (`P98`): unique `1`, range `0.0`
- `VTF 10 CON Choke Margin Min GE 0` (`P99`): unique `1`, range `0.0`
- `VTF 06 CON TE Rake Fwd 20to30deg` (`P96`): unique `1`, range `0.0`

Reference outputs that prove the DOE itself had moving inputs/results:
- `VTF 00 OBJ Etap tt pct MAX` (`P90`): unique `11`, range `0.8299999999999983`
- `VTF 01 CON PRtt 2p00 to 4p00` (`P91`): unique `12`, range `0.8887`
- `VTF 02 CON Tip Mach LE 1p25` (`P92`): unique `12`, range `0.19130000000000003`
- `VTF 03 CON Flow Coeff 0p04 to 0p16` (`P93`): unique `12`, range `0.016100000000000003`
- `VTF 04 CON Discharge Temp C LE 210` (`P94`): unique `12`, range `43.244`
- `VTF 05 CON Cordier Dev pct ABS LE 15` (`P95`): unique `12`, range `7.9720999999999975`
- `VTF 20 INFO Corrected Mass Flow lbm min` (`P100`): unique `12`, range `2.9132999999999996`
- `VTF 21 INFO Corrected Speed krpm` (`P101`): unique `12`, range `18.64699999999999`
- `VTF 22 INFO Shaft Power hp` (`P102`): unique `12`, range `8.883600000000001`

## Current DP74 Row Source Metrics

- `deHallerAve`: `0.6762031611111111`
- `deHallerMin`: `0.47722587`
- `chokeMarginMin`: `43.805851`
- `tipSuctionMachMax`: `0.88813621`

## Source State

- `C:\ansys_projects\codex_cse_macros\doe.csv`: exists `True`, mtime `2026-05-25T21:27:36`
- `C:\ansys_projects\codex_cse_macros\VistaTFCentrifugalCompressorReport.cse`: exists `True`, mtime `2026-05-26T09:27:00`
- `C:\ansys_projects\IE_CW_VTF_files\.lock`: exists `True`, mtime `2026-05-25T20:59:22`
- `C:\ansys_projects\IE_CW_VTF_files\dp74\designPoint.wbdp`: exists `True`, mtime `2026-05-25T21:22:38`
- `C:\ansys_projects\IE_CW_VTF_files\dp74\VTF\VTF\row_01_loading_VTF.csv`: exists `True`, mtime `2026-05-25T20:41:10`
- `C:\ansys_projects\IE_CW_VTF_files\dp74\VTF\VTF\row_01_tip_VTF.csv`: exists `True`, mtime `2026-05-25T20:41:10`
- `C:\ansys_projects\IE_CW_VTF_files\dp74\VTF\VTF\global_VTF.csv`: exists `True`, mtime `2026-05-25T20:41:10`

## DP Data Availability

- `dp0`: VTF `False`, loading `False`, tip `False`
- `dp1`: VTF `False`, loading `False`, tip `False`
- `dp70`: VTF `False`, loading `False`, tip `False`
- `dp72`: VTF `False`, loading `False`, tip `False`
- `dp73`: VTF `False`, loading `False`, tip `False`
- `dp74`: VTF `True`, loading `True`, tip `True`

## Next

To prove columns 08-10 move across DOE rows, the open Workbench/Vista TF project must regenerate VTF row objects/files for multiple design points after the build 2236 macro is loaded. Then rerun this recheck against the new `doe.csv`.
