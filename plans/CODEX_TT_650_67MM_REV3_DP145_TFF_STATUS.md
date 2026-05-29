# CODEX_TT_650_67MM_3 DP145 BladeEditor/TFF Status

Open this project on the CFD PC:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_bladeeditor_clean\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN.wbpj
```

This is the current Codex-owned DP145 CFD promotion path. It does not modify the manual `IE_CW_2` project.

## Current State

Completed:

- Created a clean DP145 Vista CCD project.
- Created a BladeEditor/BladeGen system from the CCD Blade Design.
- Created a `TFF` / `Turbomachinery Fluid Flow` system from BladeGen.
- Refreshed and updated `TFF > Turbo Mesh` successfully.
- Initialized the Workbench CFX Setup cell.
- Built a verified standalone CFX-Pre case from the generated `TFF.def`.
- Solved the corrected one-passage sector case to 75 iterations.
- Ran `CW_8.cse` on the resulting `.res` file and generated a clean AI handoff/recommendation.

## Key Files To Open

Workbench project:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_bladeeditor_clean\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN.wbpj
```

CFX-Pre case and solver input:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_bladeeditor_clean\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\CODEX_DP145_compressor_physics.cfx
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_bladeeditor_clean\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\CODEX_DP145_compressor_physics.def
```

Latest result:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_bladeeditor_clean\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\CODEX_DP145_run2.res
```

Latest CFD-Post handoff copied locally:

```text
C:\AI_projects\Ansys_CSE\remote_runs\dp145_run2_cw8_fixed\CW_8_ai_handoff.txt
C:\AI_projects\Ansys_CSE\remote_runs\dp145_run2_cw8_fixed\CW_8_ai_recommendation.txt
```

## Important Fix

The first physical run failed because the outlet mass flow used the full-wheel value in a one-passage sector:

```text
Wrong for one sector: 0.265 kg/s
Corrected sector flow: 0.265 / 16 = 0.0165625 kg/s
```

The corrected `CODEX_DP145_run2` solve completed and wrote a result file.

## Current Result Quality

`CODEX_DP145_run2.res` is a valid pipeline/test result, not a usable optimization point yet.

CFD-Post result summary:

- Trust: `38 REJECT`
- DOE fit: `NO - Exclude from RSM fit`
- Primary hard blocker: `GATE Power Error LE 0p025 = 0.0752`
- Rothalpy gate: pass
- Efficiency cross-check: pass
- Yplus max: caution, `90.44`
- Fingerprint: `choke/shock-limited`, `rotor-loss-dominated`, `over-loaded`, `setup-suspect`, `gate-suspect`

Recommendation generated from the handoff:

```text
Reject this CFD result for geometry optimization until reliability gates are cleared.
Keep geometry fixed and rerun/setup-fix the case to clear: Power balance.
```

## Local Source Files Added

```text
cfx/dp145_compressor_physics.ccl
cfx/dp145_build_compressor_case.pre
journals/codex_tt_650_67mm_rev3_dp145_cfx_setup_from_bladeeditor.wbjn
journals/codex_tt_650_67mm_rev3_dp145_solution_smoke.wbjn
```

`CW_8.cse` was also improved so compact standalone CFX sector cases do not fail when `turboReportCommon.cse` does not create core aliases such as `Tt in`, `H in`, `Q0 in`, or solver-native compressor efficiency variables.

## Next Technical Step

Do not change geometry yet. Keep DP145 fixed and repair the setup/run quality:

- Re-run from `CODEX_DP145_compressor_physics.def` with more conservative setup and/or more iterations.
- Track `GATE Power Error LE 0p025`, `GATE Rothalpy Error LE 0p020`, `GATE Eff Cross Check LE 0p030`, `GATE Yplus Max LE 2 SST`.
- Only resume aero DOE after the hard power-balance blocker clears and trust reaches medium/high.
