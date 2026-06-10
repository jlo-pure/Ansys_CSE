# CAESES44 User TIP0.15 ACT Bridge Readiness Gate - 2026-05-30

Status: `ACT_BRIDGE_READY_GEARCASE_BLOCKED`

## Purpose

This gate checks the installed ANSYS/CAESES bridge without opening CAESES, Workbench, ANSYS Geometry, Meshing, or Fluent. It exists so the project can keep the installed CAESES Workbench ACT app as the primary path while reserving a thin custom ACT fallback only if the installed app fails to expose parameters or regenerate geometry.

Implementation:

`C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-act-bridge-readiness-gate.ps1`

Live run:

`C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_act_bridge_readiness_20260530_001`

## Live Evidence

| Item | Status | Evidence |
|---|---|---|
| CAESES Workbench ACT app | present | `C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\ansys\CAESES_WB_App.wbex`, `530152` bytes |
| CAESES TurboGrid app | present | `C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\ansys\CAESES_TurboGrid_Engine.wbex`, `530152` bytes |
| ANSYS 2025 R2 ACT transfer XML | present | `C:\Program Files\ANSYS Inc\v252\Addins\ACT\bin\Win64\TransferTypeDirectPropertyAccessList.xml`, `278` bytes |
| Transfer type `FEMSetup` | present | Required by the CAESES Workbench app path |
| Transfer type `TurboGeometry` | present | Available for later turbomachinery-style transfer checks |
| Current native Workbench bridge | present | `C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj`, `59343` bytes |
| Current CAESES source file | present | `C:\caeses\propeller.fdb`, `870400` bytes, last write `2026-05-27T04:39:12Z` |
| CAESES processes | none | `0` |
| Workbench processes | open | `4`; recorded only, not closed or modified |

## Decision

Use the installed CAESES Workbench ACT app as the primary ANSYS integration path. The app is installed, the transfer type file is patched for the required direct transfer, and the current native Workbench bridge project exists.

Do not build a custom ACT extension yet. If a fallback becomes necessary, keep it thin: launch CAESES batch, run a generated `.fsc`, export SAT/STEP, update the Workbench Geometry cell, and map parameters/results. Do not reimplement CAESES geometry logic in ACT.

## Industry-Standard Check

The CAESES help says the Workbench ACT app uses CAESES design variables, SAT export scopes, and color/name identifiers for downstream named selections. That matches the current workflow:

- Workbench/DesignXplorer is the parameter and design-point host.
- CAESES remains the geometry master.
- SAT is the Workbench ACT handoff geometry.
- STEP remains the direct PyFluent/open-water diagnostic geometry.
- DOE/RSO remains blocked until the stationary gearcase object, domain, wall-label, mesh/y+, signed-MRF, separated reporting, and validation gates pass.

## Current Blocker

The bridge is ready, but the outboard gearcase branch is still blocked because `|02_solid|gearcase_final` has not been proven by object-path export. The source `C:\caeses\propeller.fdb` timestamp is older than the gearcase checklist, so this run is not evidence that a new smooth nose-cone object exists.

## Next Gate

After the CAESES file is saved and closed with a dedicated stationary `|02_solid|gearcase_final`, run the guarded handoff:

```powershell
.\tools\invoke-caeses44-gearcase-handoff-runner.ps1 `
  -RunId caeses44_user_tip015_gearcase_handoff_probe_001 `
  -RunProbe `
  -RunDomainGate `
  -PassThru
```

If that passes, refresh the native Workbench bridge using the installed CAESES ACT app and require SAT named selection survival before DOE/RSO.
