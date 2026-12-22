# Agent Instructions

This repository controls Codex-owned ANSYS CFD-Post CSE files and DP145 compressor CFD automation. Read this file first, then the detailed workflow before changing geometry, mesh, or solver setup:

```text
plans/CODEX_TT_650_67MM_DP145_NEXT_EXECUTION_CHECKLIST.md
plans/CODEX_TT_650_67MM_DP145_AUTOMATED_CFD_WORKFLOW.md
plans/CODEX_TT_650_67MM_REV3_DP145_FULL_PROCESS_STATUS.md
plans/CODEX_TT_650_67MM_REV4_R4BGD11_CFX_DIAGNOSTIC_STATUS.md
plans/CODEX_TT_650_67MM_TURBOGRID_MESH_AUDIT_latest.md
plans/ANSYS_LOCAL_RESOURCE_INDEX.md
plans/VISTA_TF_AVAILABLE_VARIABLES.md
README.md
```

Ansys manuals: full 2023 R1 PDF set (245 manuals) at `C:\AI_projects\Ansys_CSE\resources` on the Right PC, mirrored on the CFD PC at `C:\ai_left_pc\ansys_help_pdfs` (air-gapped). See `plans/ANSYS_LOCAL_RESOURCE_INDEX.md` for the high-value map (CFD-Post CCL, Workbench parameters/journals, DesignXplorer/optiSLang, Vista TF, TurboGrid).

Workbench diagnostics (Administrator account): journals `C:\Users\Administrator\AppData\Local\Temp\2\WorkbenchJournals\`, logs `C:\Users\Administrator\AppData\Local\Temp\2\WorkbenchLogs\` (7-day retention). Session-specific only — copy retained evidence into run/handoff folders.

Dated gate evidence: `archive/AGENTS_HISTORY.md`.

## Current Scope

- Work only in the Codex-owned branch unless the user explicitly says otherwise. Treat user/manual projects (`IE_CW_2`, `IE_CW_VTF`, `TW`) as read-only references unless promoted.
- Primary local workspace: `C:\AI_projects\Ansys_CSE`. Primary CFD host alias: `cfd`.
- Propeller bridge: CAESES 4.4 on the CFD host; `C:\caeses\propeller.fdb` is read-only sample input. Source-of-truth 15x23P file: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`, anchors `RADIUS=190.5`, `NOB=3`, `RADIUS_HUB_NORMALIZED=0.3`, `PITCH_DELTA=0.47855286751601`, `SKEW_TIP=0.30`, `RAKE_TIP=0.15`, `TIP_SMOOTHING=0.15`, hidden `TIP_PARAMETER=0.05`. Validate headlessly with `tools\invoke-caeses44-propeller-batch-export.ps1` / `tools\invoke-caeses44-native-command-probe.ps1`; outputs under `caeses_runs` locally / `C:\Users\ohara\codex_cse_runs\caeses_propeller_batch` remotely. Do not run multiple headless CAESES jobs in parallel while the GUI is open (2-instance license; wrappers report `licenseBlocked`).
- Left CFD PC stays offline for installs and is shared with the user. Do not reboot it, close user-open CAESES/ANSYS GUI sessions, or kill non-Codex processes unless the user explicitly confirms.
- Current active remote project: `C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj`. Active gate: guarded R4BGD11 high-Re k-epsilon setup/domain stabilization.
- CSE output selection: `CSE_files\CW_8.cse` exposes compact aliases `A00...A42`; `CSE_files\TW_7.cse` exposes `B00...B49`.
- Keep `README.md` current whenever workflow, scripts, active projects, solver policy, validation status, cleanup policy, or next steps materially change.

## Required Workflow

1. Start with meanline / Vista / throughflow for sizing and trend checks.
2. High-Re k-epsilon only on a wall-function mesh: preferred `y+` average 50–100, acceptable screening 30–150, min above ~30.
3. SST for promoted CFD candidates. Automatic wall treatment OK for screening; final validation should target wall-resolved SST: area-average `y+ <= 1`, most wall area near 1–2.
4. Compare models only when each mesh is valid for that turbulence model. Do not compare k-epsilon on an SST mesh or call a high-y+ SST screening mesh final validation.
5. Before geometry changes, run/inspect CSE trust gates: power balance, rothalpy, efficiency cross-check, y+, missing-expression status.
6. For the current compressor, clear hard Mach limits before diffuser/volute tuning: tip Mach `<= 1.25`, LE shroud relative Mach target near `<= 1.10`.

## Solver Rules

- Local CFX parallel solve limits: minimum 1 core, maximum 12 cores. Default sizing ~60,000 elements/core, clamped 1–12. Propeller Fluent/PyFluent: same rule, capped at 12 (`tools\get-openprop-fluent-core-count.ps1 -ElementCount <cells>`).
- CAESES/OpenProp STEP meshing: prism growth-options and `ImproveVolumeMesh` only as gated diagnostics; known working scoped-prism quality token is `skewness`.
- Pass actual element count to `tools\run-dp145-cfx-def-solve.ps1` when available.
- After long remote runs, check stale Codex-owned CFX/TurboGrid/CFD-Post processes: `tools\test-cfd-process-hygiene.ps1 -FailOnUnexpected`.

## Workfolder Maintenance

- Use `tools\maintain-codex-workfolders.ps1` (no `-Apply` first to inspect; `-Apply` only for known generated folders).
- Preserve accepted visual proof: `scratch\remote_visual_captures\r4bgd11_visual_capture_20260521_201519`. Screenshots/helpers go under `scratch\remote_visual_captures` locally / `C:\Users\ohara\codex_cse_runs` remotely — never in Workbench `_files` trees.
- Do not recursively delete from repo root, `.git`, `plans`, `config`, `cfx`, `journals`, or user/manual ANSYS projects. Prefer move-to-archive over deletion (`backup\workfolder_organize_*`).

## Standard Checks

```powershell
.\tools\test-ansys-cse-workspace-health.ps1 -FailOnError
```

Before editing `CSE_files\`, read the live CSE work order: `plans\CSE_DEEP_IMPROVEMENT_CYCLE2_HANDOFF_20260613.md`.

```powershell
powershell -NoProfile -File .\CSE_files\validate-cse-project.ps1
.\tools\check-cse.ps1 -Files .\CSE_files\CW_8.cse, .\CSE_files\TW_7.cse
.\tools\check-cse.ps1 -Files .\CSE_files\automotive_helpers.cse
.\tools\check-cse.ps1 -Files .\CSE_files\save\VistaTF_AutomotiveCW_OutputOverlay_1.cse
.\tools\test-vista-tf-cse.ps1 -FailOnError
python -m py_compile .\tools\run-pyturbogrid-yplus-mesh.py
python -m py_compile .\tools\create-r4bgd11-outlet-extension-branch.py
git diff --check
```

For PowerShell scripts, parse before trusting (`[System.Management.Automation.Language.Parser]::ParseFile`).

## Vista TF CSE Notes

- Row-derived compact metrics: prefer live CFX-Post row variables on original Vista TF row objects (`VTF Row 1 Loading`, `VTF Row 1 Tip`); do not leave aggregate row-object reductions in table-facing CEL.
- `designPoint.wbdp` is the preferred live source for scalar BladeEditor/Vista CCD design values; TE rake uses live `RakeAngle` when present, `VTF.geo` only as fallback.
- `VTF 94 INFO Row Live Object Source` shows whether compact row-derived handoff metrics used live row objects; `VTF 11 CON Row Source Fresh EQ 1` is the first stale-row diagnostic. `VTF 96/97/98/95 INFO` identify fallback sources and row age.
- After Workbench/Vista TF regenerates DOE results: `.\tools\test-vista-tf-doe-live-metrics.ps1` (read-only, no Workbench start).

## Current Best Next Steps

- Active checklist: `plans/CODEX_TT_650_67MM_DP145_NEXT_EXECUTION_CHECKLIST.md`. Exact paths/gate state: `tools\get-r4bgd11-next-action.ps1`.
- Preserve the current visual pass; keep geometry fixed for `R4BGD11_000_D54_RV032_B28_PR314`.
- Propeller branch: CAESES-master + ANSYS Geometry `SetFile` import; Workbench parameters drive CAESES `.setValue(...)`; CAESES exports SAT/ACIS and STEP. Current source-geometry state: `archive/AGENTS_HISTORY.md` (2026-05-29).
