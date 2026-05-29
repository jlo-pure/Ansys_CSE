# DP145 Full-Process Branch Status

Branch:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process
```

Project:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN.wbpj
```

## Completed

- Created a separate Codex-owned full-process copy from the validated DP145 BladeEditor/TFF project.
- Confirmed the branch contains BladeGen exports, TFF Turbo Mesh output, CFX setup assets, and prior SST results copied from the clean reference.
- Added explicit CFX physics variants:
  - `cfx\dp145_compressor_physics_sst.ccl`
  - `cfx\dp145_compressor_physics_ke.ccl`
- Built SST CFX input on the full-process branch:
  - `CODEX_DP145_full_sst_physics.cfx`
  - `CODEX_DP145_full_sst_physics.def`
- Built k-epsilon CFX input on the full-process branch:
  - `CODEX_DP145_full_ke_physics.cfx`
  - `CODEX_DP145_full_ke_physics.def`
- Ran a new SST solve:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\dp145_full_sst_solve_20260519_1.res
```

- Ran `CW_8.cse` on the new SST result. Status: `CFDPOST_OK`, trust `HIGH`, blockers `0`.
- Ran the y+ probe on the new SST result.

## k-epsilon Decision

k-epsilon solve was correctly blocked by the guard:

```text
Yplus Min All Walls = 3.4000
Yplus Ave All Walls = 23.1687
Yplus Max All Walls = 228.7480
```

Required before high-Re k-epsilon:

```text
min >= 30
average 30-150, preferred 50-100
max <= 300
```

The current mesh is valid for SST/automatic wall treatment but not for a defensible high-Re k-epsilon comparison.

## Workbench/Vista TF Attempt

`journals\codex_tt_650_67mm_rev3_dp145_full_process_update.wbjn` was dispatched through RunWB2 against the full-process branch. It timed out before writing its project status file, so no reliable Workbench BladeGen/Vista TF update result was produced in that attempt. Existing user/manual Workbench processes were left untouched.

## Next

The next practical step is still the mesh branch:

1. Open the full-process or k-epsilon branch in Workbench/Turbo Mesh.
2. Regenerate TFF mesh with y+ target around 75.
3. Re-run:

```powershell
.\tools\build-dp145-cfx-variant.ps1 -Variant ke
.\tools\run-dp145-cfx-variant-solve.ps1 -Variant ke
```

Then compare the new k-epsilon result against:

```text
CODEX_DP145_FULL_SST_20260519
```
