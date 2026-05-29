# R4BGD11 Visual Capture Helper

Purpose: capture DesignModeler/BladeEditor proof images from the CFD PC interactive desktop so Codex can inspect the geometry without relying on memory or a live GUI view.

## When To Use

Use this after opening:

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj
```

Open the R4BGD11 geometry in DesignModeler/BladeEditor first. Rotate/zoom to views that show:

```text
Shroud/exducer side profile
Tip/exducer height
Hub/shroud continuity
LE throat
Splitter placement
TE/cutoff shape
```

## Run Inside RDP Session

Manual route: run this from PowerShell on the CFD PC, inside the active RDP session, not through SSH:

```powershell
cd C:\Users\ohara\codex_cse_runs\r4bgd11_000_visual_inspection_package
.\capture-r4bgd11-visual-proof.ps1
```

Codex-triggered route: after the geometry is open in the active RDP session, run this locally from `C:\AI_projects\Ansys_CSE`:

```powershell
.\tools\invoke-r4bgd11-interactive-capture.ps1 -WaitSeconds 10
```

The local wrapper starts the helper through a one-shot interactive scheduled task for the logged-in CFD user, pulls the newest capture into `scratch\remote_visual_captures`, and removes the scheduled task afterward. It stores the visual package, capture folders, and temporary launcher files under `C:\Users\ohara\codex_cse_runs`, not in the Workbench project `_files` tree.

The script saves a timestamped folder under:

```text
C:\Users\ohara\codex_cse_runs\r4bgd11_000_visual_inspection_package\r4bgd11_visual_captures
```

It captures the full desktop plus matching ANSYS/DesignModeler/BladeEditor/Workbench windows and writes `capture_metadata.json`.

The helper now records whether a target R4BGD11 window was actually visible.
Codex validates pulled captures with:

```powershell
.\tools\test-r4bgd11-visual-capture.ps1
```

Only captures with `acceptedAsVisualProof = True` can be used to clear the
visual gate. Context-only captures are useful diagnostics, but do not unblock
CFX.

## Expected Limitation

Direct SSH screen capture is expected to fail because the SSH session cannot access the interactive desktop. If the error mentions `CopyFromScreen` or `handle is invalid`, use the manual RDP route or the local scheduled-task wrapper above.

Test captures proved the scheduled-task route can capture the active RDP desktop, but context-only captures are not accepted as R4BGD11 visual proof until the R4BGD11 DesignModeler/BladeEditor geometry is actually visible. Keep capture output outside the Workbench project; in-project screenshots were confirmed to trigger Workbench recovery prompts.

## Auto-Open Attempt

Codex attempted to open the R4BGD11 Workbench project through the same interactive scheduled-task mechanism. Workbench recovery failed while Codex screenshots and the visual package were stored under the project `_files\user_files` tree. The toolchain now stores the visual package under `C:\Users\ohara\codex_cse_runs` and the old in-project package must remain archived/removed before retrying.
