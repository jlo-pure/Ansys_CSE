# R4BGD11_000 DesignModeler Capture Status

Date: 2026-05-21

Project:

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj
```

## Result

Unattended DesignModeler image capture is not trusted for this branch yet.

The bounded Workbench run completed without leaving new Workbench or solver processes, but `Geometry.RunScript(path)` returned success without executing the AGP/JScript capture script. No PNG, STL, or DesignModeler log was created.

The command-signature probe found:

```text
RunScript positional: returned OK, no marker file created.
RunScript FilePath: wrong keyword; Workbench reported missing ScriptFile.
RunScript ScriptFile: returned OK, no marker file created.
SendCommand inline: hung until the 180 s Workbench wrapper timeout.
```

## Decision

Do not use the unattended `Geometry.RunScript` / `SendCommand` route as visual proof.

The interactive scheduled-task screenshot helper is working, but it is only proof
when it sees an R4BGD11 target window. The 2026-05-21 capture succeeded
mechanically, then correctly rejected itself as `context_only_target_not_visible`;
the desktop showed Task Manager, hardware utilities, terminals, and an old DP145
`user_files` Explorer window, not the R4BGD11 DesignModeler/BladeEditor geometry.

Keep CFX blocked until one of these is true:

```text
1. Manual DesignModeler/BladeEditor inspection passes the checklist and updates the visual-confirmation JSON.
2. A different native export path produces real CAD/image evidence and is explicitly validated against the checklist.
```

## Evidence

Local Workbench run logs:

```text
C:\AI_projects\Ansys_CSE\workbench_runs\r4bgd11_dm_visual_capture_20260520_1231
C:\AI_projects\Ansys_CSE\workbench_runs\inspect_r4bgd11_dm_command_api_20260520_1231
C:\AI_projects\Ansys_CSE\scratch\remote_visual_captures\r4bgd11_visual_capture_20260521_172523
```

Remote probe folders:

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN_files\user_files\r4bgd11_000_dm_visual_capture
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN_files\user_files\r4bgd11_000_dm_command_probe
C:\Users\ohara\codex_cse_runs\r4bgd11_000_visual_inspection_package\r4bgd11_visual_captures
```

Note: the old in-project visual package/capture folders dirtied Workbench recovery. Visual capture tooling and screenshots now belong under `C:\Users\ohara\codex_cse_runs`, outside the Workbench project `_files` tree.
