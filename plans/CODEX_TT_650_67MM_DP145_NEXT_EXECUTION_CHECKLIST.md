# DP145 / R4BGD11 Next Execution Checklist

This checklist is the active execution path after the full DP145 workflow handoff. Use it when continuing the compressor automation from the current best evidence.

## Current Decision

For the active Rev4 R4BGD11 branch, keep geometry fixed. The immediate work is
setup and mesh stabilization, not geometry ranking.

Current R4BGD11 evidence:

```text
Visual gate: pass
Candidate: R4BGD11_000_D54_RV032_B28_PR314
Blade concept: 7 main + 7 splitter
Direct CFX-Pre builder: repaired
Best current CSE runtime diagnostic: MassFlowOutlet 0.126 kg/s 300-iteration
  PR2.85 neighborhood run
Latest setup-repair branch: controlled R50 outlet extension
Status: CFD-Post exits 0, but the result is REJECT trust and not DOE-valid
Best current wall-function mesh diagnostic: StaticPressure PR2.2 targeted
  TE/tip-GGI branch
Wall-function y+ result: max is now below 300, but average remains low at about
  19.6-25.4 depending on operating-point mode
Current blockers: average y+ is below the high-Re k-e floor; outlet walling and
  mass-flow imbalance remain unresolved. The non-extended 0.126 kg/s
  mass-flow-outlet run still has mass-flow imbalance about 9.2% and power error
  about 15.9%, although rothalpy passes. The controlled R50 outlet extension
  imports and solves, but its completed mass-flow-outlet result worsened mass
  imbalance to about 37.8%, with power error about 5.9%, rothalpy about 0.24%,
  and y+ avg/max about 23.1/132. A 0.139 kg/s ramp, inlet-mass-flow plus
  static-pressure outlet, and total-pressure-inlet plus pressure-opening outlet
  all worsened balance or scalar sanity on the non-extended mesh. The previous
  local max-y+ blocker is materially improved.
Detailed status: plans/CODEX_TT_650_67MM_REV4_R4BGD11_CFX_DIAGNOSTIC_STATUS.md
Mesh-control audit: plans/CODEX_TT_650_67MM_TURBOGRID_MESH_AUDIT_latest.md
```

R4BGD11 next order:

```text
1. Raise effective high-Re k-e wall-function average y+ above about 30 without
   reintroducing local max-y+ above about 300. Do not solve the
   `tecut22_wallup` mesh-only branch as-is; its saved TurboGrid state did not
   raise blade/shroud effective first-layer distances and its max skewness
   worsened to about 0.782. Also do not solve
   `r4bgd11_ke_y45_tecut16_tip35_v1_20260522_0530` as-is; the mesh built
   cleanly, but its saved state reverted to the same effective hub/shroud/blade
   near-wall values as the prior TE/tip-GGI branch.
2. Do not continue boundary-mode sweeps as DOE evidence. The non-extended
   `0.126 kg/s` mass-flow outlet branch is only a reference, and the R50
   mass-flow outlet solve is also rejected. The real downstream outlet extension
   exists, but the completed solve still wall-patched the outlet; keep working
   on outlet recirculation and boundary-condition repair before interpreting
   aero metrics.
3. For the R50 mesh, build with `-IncludeOutletBlock`. A build without that
   switch leaves the outlet block in `Default Domain` and must not be solved.
4. The valid R50 pressure-opening build
   `r4bgd11_outlet_ext_r50_popen222_it300_build_20260522_1050` has no completed
   result. Its solve was interrupted and then stopped; rerun it only if the
   current process hygiene gate is clean and record it as new evidence.
5. After outlet/domain setup is actually stable, use mass-flow / pressure-ramp
   restart initialization toward PR3.14 instead of jumping directly to the high
   pressure ratio.
6. Use CW_8 summary breakdowns plus `tools\probe-r4bgd11-yplus-regions.ps1`
   to verify whether a mesh change actually affects the limiting wall region.
7. Before any additional CFX solve, run
   `python .\tools\audit-pyturbogrid-mesh-runs.py` and confirm the target mesh
   has a state-backed effective-control change. Do not trust old summary JSON
   fields when they disagree with the saved `.tst`.
8. Only after setup gates pass, decide whether geometry needs inducer/LE relief,
   speed trim, or pressure-ratio target adjustment.
```

Latest fine y+ probe:

```text
Run: remote_runs\r4bgd11_tecuttipggi_pr220_yplus_region_probe_20260522_0506
Result: r4bgd11_short_ke_tecuttipggi_pr220_solve_20260522_0500.res
Max-y+ limiter order:
1. Splitter Blade 1 TE: max about 264.5
2. Main Blade TE: max about 166.8
3. SHROUD Passage: max about 140.5
4. Main/Splitter Blade shroud-tip GGI sides: max about 67

Run: remote_runs\r4bgd11_vertexmode_re2e6_mfr126_it300_yplus_region_probe_20260522_0805
Result: r4bgd11_vertexmode_re2e6_mfr126_it300_solve_20260522_0738.res
Max-y+ limiter order:
1. Main Blade TE: avg about 52.7, max about 214.1
2. Splitter Blade 1 TE: avg about 68.6, max about 137.8
3. SHROUD Passage: avg about 34.4, max about 84.3
4. Blade-tip GGI sides: max about 51-69

Run: remote_runs\r4bgd11_vertexmode_re2e6_mfrin126_pout222_it400_yplus_region_probe_20260522_0840
Result: r4bgd11_vertexmode_re2e6_mfrin126_pout222_it400_solve_20260522_0820.res
Max-y+ limiter order:
1. Splitter Blade 1 TE: avg about 90.9, max about 212.8
2. R1 Blade: avg about 10.2, max about 212.8
3. Main Blade TE: avg about 93.1, max about 168.7
4. SHROUD Passage: avg about 45.9, max about 81.8

Decision: the y+ local max remains acceptable for a setup diagnostic, but the
boundary mode is rejected because mass-flow imbalance worsened to about 48.7%.

Run: remote_runs\r4bgd11_outlet_ext_r50_mfr126_it400_yplus_region_probe_20260522_1041
Result: r4bgd11_outlet_ext_r50_mfr126_it400_solve_20260522_1015.res
Max-y+ limiter order:
1. Main Blade TE: avg about 45.0, max about 132.0
2. Splitter Blade 1 TE: avg about 59.7, max about 115.7
3. SHROUD Passage: avg about 38.3, max about 99.1
4. Blade-tip GGI sides: max about 51-57

Decision: local y+ max is acceptable for high-Re k-e setup screening, but global
CSE wall average is still low at about 23.1 and the result rejects for mass-flow
imbalance and outlet walling.

Previous reference:
- remote_runs\r4bgd11_yplus_region_probe_wrapper_20260522_0421
- Splitter Blade 1 TE max about 465.7
- SHROUD Passage max about 381.0
- Main Blade TE max about 340.2
- blade-tip GGI sides max about 317-326
```

Do not spend another solve on a global first-cell-height-only change for this
branch. The next mesh branch should explicitly change TE/cutoff, shroud-passage,
or tip-GGI local controls and then rerun the fine region probe. For average-y+
repair, first prove that the saved TurboGrid `.tst` changed the effective
hub/shroud/blade near-wall values; simple `Vertex YPlus` set_obj_param calls and
the obvious `Boundary Layer Specification Method = y+` CCL strings do not
survive mesh generation on this R4BGD11 branch.

Historical DP145 branch order:

Work in this order:

1. Repair the localized blade/tip `y+` spikes on the wall-resolved SST mesh.
2. Continue the Mach-limit geometry branch from the best Mach-compliant family.
3. Defer realistic blade-combo work until BladeGen splitter encoding is confirmed.

Do not modify user/manual projects such as `IE_CW_2`, `IE_CW_VTF`, or `TW` unless the user explicitly asks.

## Current Baselines

Codex-owned project:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN.wbpj
```

Best overall Mach-compliant branch from the current screening ladder:

```text
0.50% eye opening + small balanced LE/TE + -2% speed
```

Strict LE/tip Mach boundary branch:

```text
0.50% eye opening + extra LE relief + -2% speed
```

Wall-resolved SST y+ reference result:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\dp145_eye050_sst_yplus1true_speed_m2pct_sst_verify_20260519_1.res
```

Known wall-resolved y+ issue:

```text
Global area-average y+: about 0.460
Hub average/max: about 0.228 / 0.474
Shroud average/max: about 0.203 / 34.235
Blade average/max: about 1.265 / 141.714
```

Interpretation: the mesh is mostly wall-resolved for SST, but localized blade/tip spikes remain. Do not globally shrink first-cell height again unless the area-average y+ moves above target.

## Preflight

Run from the local repo:

```powershell
Set-Location C:\AI_projects\Ansys_CSE
git status --short
.\tools\test-cfd-config.ps1
.\tools\check-cse.ps1 -Files .\CSE_files\CW_8.cse, .\CSE_files\TW_7.cse
python -m py_compile .\tools\run-pyturbogrid-yplus-mesh.py .\tools\probe-pyturbogrid-object-paths.py
```

Confirm no stale solver processes from prior Codex runs. Do not kill user-open Workbench or GUI CFX sessions.

```powershell
ssh cfd "powershell -NoProfile -Command ""Get-Process cfx5solve,cfxtg -ErrorAction SilentlyContinue | Select-Object Id,ProcessName,CPU,StartTime"""
```

## Stage 1: Reconfirm Wall-Resolved Y+ Baseline

Probe the latest wall-resolved SST result before making mesh changes:

```powershell
.\tools\probe-dp145-yplus.ps1 `
  -ResultFile "C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\dp145_eye050_sst_yplus1true_speed_m2pct_sst_verify_20260519_1.res" `
  -RunId "dp145_yplus1true_baseline_reprobe"
```

Acceptance for proceeding:

```text
Probe runs cleanly.
Global/region y+ matches the known issue within normal solver/post variation.
CSE trust remains HIGH or at least not rejected by hard gates.
```

## Stage 2: Repair Local Blade/Tip Y+ Spikes

Target the local spike source, not the whole wall spacing.

First mesh-repair candidates:

```text
1. Increase boundary-layer element count or reduce local expansion rate near blade/tip.
2. Refine tip, LE, TE, and cutoff-edge controls before changing hub/shroud global y+.
3. Keep global TargetYPlus near 1 for SST validation.
4. Preserve or improve existing mesh quality: bad elements 0%, max skewness preferably below about 0.75, orthogonality no worse than the current accepted meshes.
```

Use the PyTurboGrid wrapper for any branch that can be expressed from a BladeGen export:

```powershell
$runId = "dp145_<branch>_sst_yplus1_pytg_<date>_1"
.\tools\invoke-dp145-pyturbogrid-mesh.ps1 `
  -RunId $runId `
  -BgDirOverride "<remote_or_local_BladeGen_export_dir>" `
  -TargetYPlus 1 `
  -TimeoutSec 1200
```

Then build and solve:

```powershell
.\tools\build-dp145-cfx-from-gtm.ps1 `
  -MeshGtm "C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\pyturbogrid_auto_mesh\$runId\pytg_yplus_mesh.gtm" `
  -PhysicsCcl .\cfx\<matching_sst_physics_file>.ccl `
  -OutputCaseBaseName "CODEX_DP145_<branch>_sst_yplus1" `
  -RunId "build_<branch>_sst_yplus1"

.\tools\run-dp145-cfx-def-solve.ps1 `
  -CaseDef "C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\CODEX_DP145_<branch>_sst_yplus1.def" `
  -RunId "<branch>_sst_yplus1_verify" `
  -ElementCount <mesh_element_count> `
  -MaxElapsedTime "45 [min]"
```

Use local CFX parallel solve limits from this point forward:

```text
Minimum cores: 1
Maximum cores: 12
Sizing heuristic: about 60000 elements/core, rounded down unless close to an integer.
```

After solve:

```powershell
.\tools\probe-dp145-yplus.ps1 -ResultFile "<new_result.res>" -RunId "<branch>_yplus_probe"
.\tools\run-cfdpost-case.ps1 -ConfigPath .\config\<tmp_case>.json -CaseKey <case_key> -RunId "<branch>_cse"
```

Accept the mesh repair only if:

```text
CSE does not reject the result.
Power balance and rothalpy gates pass or remain below hard reject.
Global area-average y+ remains wall-resolved.
Blade y+ max and shroud y+ max improve materially from 141.7 and 34.2.
Mesh quality remains clean enough for a production comparison.
```

If max y+ remains high but area-average is correct, document the region and decide whether the spike is a true physical wall-resolution problem or a corner/cutoff singularity. Do not claim final wall-resolved validation without that note.

## Stage 3: Mach-Limit Geometry Branch

Once the y+ branch is acceptable, continue geometry from the best Mach-compliant family:

```text
Start from:
0.50% eye opening + small balanced LE/TE + -2% speed

Use strict boundary as diagnostic reference:
0.50% eye opening + extra LE relief + -2% speed
```

Do not continue these rejected directions without a new reason:

```text
Pure eye closing
Large pure eye opening beyond the mesh-clean 0.50% result
Stronger global twist
The tested aft-recovery patch that lowered PR and efficiency
11 full blades as an aero-ranked design
```

Preferred next geometry moves:

```text
1. Smaller local shroud-throat / LE curvature change while preserving the 0.50% eye opening.
2. BladeGen-native LE metal-angle scheduling instead of direct curve shear, if accessible.
3. Modest pressure-ratio recovery through meridional/exducer/diffuser change after LE Mach is controlled.
4. Use -2% speed as the default Mach-compliant speed unless a branch proves it can satisfy tip Mach <= 1.25 at higher speed.
```

Geometry acceptance:

```text
Tip Mach <= 1.25 hard gate.
LE shroud relative Mach should move toward 1.10; near-term branches should at least stay below about 1.25 if possible.
TE shroud relative Mach should not climb above the current best branch without a clear PR/efficiency trade.
Pressure ratio and polytropic efficiency should not degrade unless the branch is explicitly a boundary-finding diagnostic.
CSE trust HIGH preferred, no hard blockers required.
```

## Stage 4: Blade Count / Splitter Work

The current export is:

```text
16 full main blades
No splitter set encoded
```

Known result:

```text
11 full blades meshed and solved but was rejected by CSE due to power balance and convergence issues.
```

Next blade-combo work should not fake splitters as full blades. First confirm BladeGen splitter encoding, then test realistic automotive compressor families:

```text
6 main + 6 splitter
7 main + 7 splitter
Possibly 6 main + 12 splitter only if geometry and stress assumptions justify it
```

Always keep CFX `Number of Passages in 360` consistent with the actual periodic passage model.

## Stage 5: Required Documentation After Each Material Run

Update all applicable files:

```text
plans/CODEX_TT_650_67MM_REV3_DP145_FULL_PROCESS_STATUS.md
plans/CODEX_TT_650_67MM_DP145_AUTOMATED_CFD_WORKFLOW.md
README.md
```

Each run entry should include:

```text
Branch name and source branch
Geometry deltas
Mesh path and quality
CFX physics file and result path
Parallel core count and element count
CSE trust/blocker status
Pressure ratio, mass flow, efficiency, power balance, rothalpy
Tip Mach, LE shroud Mrel, TE shroud Mrel
Y+ average/max by wall region for SST validation
Decision: promote, keep as diagnostic, reject, or rerun
```

Before ending a long run, check process hygiene:

```powershell
ssh cfd "powershell -NoProfile -Command ""Get-Process cfx5solve,cfxtg -ErrorAction SilentlyContinue | Select-Object Id,ProcessName,CPU,StartTime"""
```
