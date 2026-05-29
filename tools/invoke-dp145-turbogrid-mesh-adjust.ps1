param(
  [string]$RunId = "dp145_turbogrid_mesh_adjust_disabled",
  [double]$TargetYPlus = 75.0
)

$ErrorActionPreference = "Stop"

throw @"
tools\invoke-dp145-turbogrid-mesh-adjust.ps1 is intentionally disabled after repository recovery on 2026-05-21.

The recovered copy contained an invalid nested here-string. Use the newer guarded mesh paths instead:

  python .\tools\run-pyturbogrid-yplus-mesh.py
  .\tools\invoke-dp145-pyturbogrid-mesh.ps1

Do not use this disabled wrapper for active R4BGD11 work. The current active branch is the R4BGD11 TFF/CFX-Pre diagnostic path.
"@
