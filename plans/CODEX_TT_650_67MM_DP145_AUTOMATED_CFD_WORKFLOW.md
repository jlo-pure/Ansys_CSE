# DP145 Automated CFD Workflow

This is the operating workflow for the Codex-owned DP145 / twin-turbo 650 whp / 67 mm compressor automation track. It is written for future agents taking over the repository.

## Goal

Build a repeatable start-to-finish compressor workflow:

```text
Vista CCD / meanline -> BladeGen / TurboGrid -> Vista TF / throughflow -> CFX k-epsilon screening -> CFX SST validation -> CFD-Post CSE handoff -> next design change
```

The current target is a compact automotive compressor for twin turbo use, about 650 whp total, high pressure ratio, about 35 psi manifold boost, with a maximum exducer/tip diameter around 67 mm. Treat tip Mach `1.25` as the hard screening limit and LE shroud relative Mach around `1.10` as the first aerodynamic repair target.

## Project Boundaries

Historical DP145 reference branch:

```text
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process
```

Current Rev4 R4BGD11 diagnostic branch:

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen
```

Current short-path detached CFX diagnostic copy:

```text
C:\ansys_projects\codex_r4b_ke_0522_0029
```

Do not modify user/manual projects unless the user explicitly says to:

```text
C:\ansys_projects\IE_CW_2.wbpj
C:\ansys_projects\IE_CW_VTF.wbpj
C:\ansys_projects\TW*.wbpj
```

Use user/manual projects only as references for targets, naming, or observed setup behavior.

## Model Ladder

### 1. Meanline / Vista CCD

Use this for broad sizing and feasibility.

Outputs to care about:

- pressure ratio and corrected mass flow
- exducer diameter
- tip Mach
- LE shroud relative Mach
- blade count sanity
- specific speed / flow coefficient

Do not treat meanline as final proof. It is for direction and bounds.

### 2. BladeGen / TurboGrid

Use BladeGen/TurboGrid to create the actual passage geometry and mesh.

Current automated mesh wrapper:

```powershell
.\tools\invoke-dp145-pyturbogrid-mesh.ps1
```

Important PyTurboGrid findings:

- Setting only nominal y+ fields is not enough. PyTurboGrid can return success even when the
  state file or generated mesh does not actually change, so inspect the saved `.tst`,
  `PyClientConsole`, and `cfxtg_error.log` after new mesh-control changes.
- Historical DP145 wall-resolved SST work used `Target First Element Offset`,
  `Target First Element YPlus`, and `Target BL Element Count` on:

```text
/MESH DATA/EDGE SPLIT CONTROL:Blade 1 Boundary Layer Control
```

- R4BGD11 does not use that old `Blade 1` object name. Its generated TurboGrid objects
  include `Main Blade` and `Splitter Blade 1`, and boundary-layer controls must be
  verified from the actual generated `.inf`/`.tst` objects before assuming a path.
- In the current R4BGD11 high-Re k-epsilon branch, nominal hub/shroud/blade/tip y+ fields
  did not materially change the mesh. Absolute wall-distance control persisted only after
  setting `ATM Constant First Element Offset = false`, then writing the wall-distance values
  one parameter at a time.
- `Blade Tip First Element Size Factor = 0.45` persisted in the state file but did not
  reduce the limiting post-solve y+ spike, so it is not the current fix.
- For future mesh runs, `run-pyturbogrid-yplus-mesh.py` records effective settings from
  the saved `.tst` and emits `config_warnings` if TurboGrid did not honor requested
  absolute/y+ wall controls. Treat those warnings as blockers before spending solve time.
- The wrapper now exposes first-pass local controls for the current limiter family:
  edge BL element count, LE/TE cutoff edge split, shroud-tip element/end-ratio
  controls, blade end ratio, and O-grid expansion. Direct hub/shroud
  boundary-layer count/rate parameters were probed and rejected by TurboGrid CCL,
  so they are not trusted automation knobs yet.

Validated wall-resolved mesh run:

```text
turbogrid_mesh_runs\dp145_eye050_sst_yplus1_pytg_20260519_5
```

Mesh quality from that run:

```text
Elements: 784324
Max skewness: 0.708414
Min orthogonality: 0.458060 rad
Bad elements: 0%
Generated blade y+: about 1.006
Generated hub/shroud y+: about 0.318
```

Remaining mesh issue: localized blade/tip y+ spikes remain after solve. Do not keep reducing global first-cell height blindly; target the blade/tip and transition regions.

### 3. Vista TF / Throughflow

Use Vista TF / throughflow to check whether the 3D geometry still follows the intended compressor behavior before spending solve time. Treat it as a bridge between meanline and full CFX, not as final proof.

Watch:

- spanwise loading
- LE/TE flow angles
- diffusion behavior
- throat/choke indicators
- pressure recovery assumptions

### 4. CFX k-epsilon Screening

k-epsilon is for cheap preliminary CFD only when the mesh is deliberately built for high-Re wall functions.

Target wall-function mesh:

```text
Preferred y+ average: 50-100
Acceptable screening average: 30-150
Minimum should be above about 30
Max should stay comfortably below 300
```

Do not run high-Re k-epsilon on a wall-resolved SST mesh with `y+ ~1`; that is the wrong mesh/model pairing.

Use k-epsilon to compare broad geometry changes quickly:

- blade count / splitter concepts
- inducer eye or throat changes
- backsweep / camber changes
- diffuser area changes

Promote only stable, physically plausible candidates to SST.

Current R4BGD11 direct CFX-Pre builder:

```powershell
.\tools\build-r4bgd11-ke-cfx-case.ps1
```

Current lessons from the first PR3.14 R4BGD11 diagnostics:

```text
1. Direct CFX-Pre GTM load plus full CCL import is the active path.
2. Workbench Setup.SendCommand did not reliably apply CCL to the TFF setup.
3. R4BGD11 region names differ from the older DP145 assumptions:
   - outlet primitive is OUTFLOW Passage
   - no Outlet volume and no OUTBlock component exist
   - main/splitter blade and tip GGI regions must be named explicitly
4. Mass-flow outlet at PR3.14 overflowed and is rejected.
5. StaticPressureOutlet and OpeningPressure can produce .res files, but both
   are diagnostic only until imbalances, y+, and CSE trust improve.
```

Current R4BGD11 PR2.20 high-Re k-epsilon mesh-control result:

```text
Best current branch:
  r4bgd11_ke_absdist_tipfac045_20260522_050500

Mesh/control:
  ATM Constant First Element Offset = false
  Hub Vertex Distance = 0.0045 cm
  Shroud Vertex Distance = 0.0025 cm
  Blade Vertex Distance = 0.0008 cm
  Tip Vertex Distance = 0.0008 cm
  Blade Tip First Element Size Factor = 0.45 persisted but did not improve y+

Mesh quality:
  Elements: 1087170
  Max skewness: about 0.756
  Min orthogonality: about 0.458 rad

CFD/CSE:
  Solver completed, but CSE rejects the run for DOE.
  Global y+ average/max: about 31.62 / 465.74
  Hub y+ average/max: about 20.88 / 69.33
  Shroud y+ average/max: about 46.92 / 380.96
  Blade y+ average/max: about 13.40 / 465.74
```

Interpretation: the average y+ is now in the loose high-Re k-epsilon screening
range, but localized blade/blade-hub and shroud maxima are still too high for
DOE use. Do not start a PR ramp or geometry DOE from this branch until the local
y+ limiter is controlled or explicitly justified by wall-region inspection.

Fine CFD-Post region probe result for the same branch:

```text
tools\probe-r4bgd11-yplus-regions.ps1
remote_runs\r4bgd11_yplus_region_probe_wrapper_20260522_0421

Top y+ limiter:
- Splitter Blade 1 TE: max about 465.7
- SHROUD Passage: max about 381.0
- Main Blade TE: max about 340.2
- Main/Splitter Blade shroud-tip GGI side surfaces: max about 317-326
```

Interpretation: the local max-y+ limiter is trailing-edge/cutoff, shroud-passage,
and tip-GGI transition behavior. Do not keep sweeping global y+ or the blade-tip
first-element factor alone.

For R4BGD11 status and exact result paths, read:

```text
plans/CODEX_TT_650_67MM_REV4_R4BGD11_CFX_DIAGNOSTIC_STATUS.md
```

### 5. CFX SST Validation

SST is the main validation path for promoted candidates.

Two levels are acceptable, but label them correctly:

```text
SST automatic wall treatment screening:
  Useful for trends if conservation gates pass.
  Not final wall-resolved validation.

Wall-resolved SST validation:
  Target area-average y+ <= 1.
  Most wall area should be near y+ 1-2.
  Local max spikes must be diagnosed by wall region.
```

The current `CSE_files\CW_8.cse` exports:

- global area-average y+
- global max y+
- blade average/max y+
- hub average/max y+
- shroud average/max y+

Interpretation rule:

- If average y+ is high, fix global first-cell height.
- If average y+ is good but max is high, locate the spike. It is usually tip clearance, blade edge, shroud tip, trailing-edge cutoff, or block-transition geometry.
- A high isolated max does not automatically invalidate all SST results, but it must be repaired or documented before final claims.

### 6. CFX Solve Rules

Use:

```powershell
.\tools\run-dp145-cfx-def-solve.ps1
```

Parallel core policy:

```text
Minimum cores: 1
Maximum cores: 12
Default element/core target: 60000
```

Always pass element count when known:

```powershell
.\tools\run-dp145-cfx-def-solve.ps1 `
  -CaseDef "C:\...\case.def" `
  -RunId "<descriptive_run_id>" `
  -ElementCount <mesh_element_count> `
  -MaxElapsedTime "45 [min]"
```

The wrapper clamps computed or requested cores into `1..12`.

### 7. CFD-Post / CSE Handoff

Run `CSE_files\CW_8.cse` after each useful result:

```powershell
.\tools\run-cfdpost-case.ps1 -ConfigPath .\config\<tmp_case>.json -CaseKey <case_key> -RunId <run_id>
```

Required trust gates before using a result for DOE or geometry ranking:

- power balance
- rothalpy conservation
- efficiency cross-check
- y+ interpretation
- no missing core expressions
- no hard DOE blockers

Useful output files:

```text
*_CW_8_ai_handoff.json
*_CW_8_ai_recommendation.txt
case-status.json
```

Do not rank a design if CSE rejects it, even if the pressure ratio or efficiency looks attractive.

Current CSE improvement need:

```text
CW CSE now exports global, hub, shroud, and blade y+ breakdowns, reports
inlet/outlet mass flow separately, includes k-e wall-function y+ metrics, and
uses manual TT efficiency formulas when solver-side efficiency variables are
absent. The latest R4BGD11 CFD-Post rerun exits 0 and still rejects the result
for power, rothalpy, impossible efficiency, and y+ blockers.

Remaining CSE work is to hard-reject recirculating opening diagnostics before
geometry DOE and to keep improving locator-specific advice. Until the gates
pass, inspect the solver .out and the handoff JSON together.
```

## Current Best Known Compressor State

Best screening branch before true wall-resolved mesh:

```text
dp145_h7_o6_bal_le025_te035_eye_open0p50 at -2% speed
PR tt: about 2.2825
Poly efficiency: about 76.43%
Tip Mach: about 1.2349
LE shroud Mrel: about 1.263
TE shroud Mrel: about 1.254
```

Wall-resolved SST rerun:

```text
Result:
C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_full_process\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN_files\dp0\TFF\CFX\dp145_eye050_sst_yplus1true_speed_m2pct_sst_verify_20260519_1.res

CSE rerun:
remote_runs\dp145_eye050_sst_yplus1true_speed_m2pct_cse_rerun_20260519_1
```

Wall-resolved SST handoff:

```text
Trust: HIGH 85
DOE include: 1
Blockers: 0
PR tt: about 2.2612
Poly efficiency: about 76.51%
Isentropic efficiency: about 73.70%
Tip Mach: about 1.2346
LE shroud Mrel: about 1.3276
TE shroud Mrel: about 1.2714
Power error: about 0.0388 caution, below hard reject
Rothalpy error: about 0.0087 pass
Global y+ average: about 0.460
Blade y+ average/max: about 1.265 / 141.7
Hub y+ average/max: about 0.228 / 0.474
Shroud y+ average/max: about 0.203 / 34.2
```

Interpretation: the wall-resolved mesh is substantially correct, but blade/tip local y+ spikes need repair before final validation.

## Next Optimization Moves

Do these in order:

1. Repair localized blade/tip y+ spikes in the SST mesh. Do not globally shrink the wall spacing again unless the area-average y+ rises above target.
2. Run a hard Mach-limit repair branch:
   - reduce tip speed 2-4%, and/or
   - open inducer eye/throat 3-5%, and/or
   - redistribute LE blade angle spanwise.
3. Only after LE shroud Mach improves, revisit diffuser/volute tuning.
4. Explore realistic blade combinations:
   - avoid treating 16 full blades as a final answer for such a small compressor.
   - test realistic main/splitter concepts such as `6 main + 6 splitter` or `7 main + 7 splitter`.
   - first confirm BladeGen splitter encoding; do not fake splitters by only changing a full-blade count.

## Validation Commands

Static checks:

```powershell
.\tools\check-cse.ps1 -Files .\CSE_files\CW_8.cse, .\CSE_files\TW_7.cse
python -m py_compile .\tools\run-pyturbogrid-yplus-mesh.py .\tools\probe-pyturbogrid-object-paths.py
git diff --check
```

Remote process hygiene:

```powershell
Get-CimInstance Win32_Process -Filter "name='ssh.exe'" |
  Select-Object ProcessId,CreationDate,CommandLine
```

On the CFD host, check for stale solver processes after Codex-owned runs:

```powershell
Get-Process -Name cfx5solve,cfx5pre,cfxtg,perl,python -ErrorAction SilentlyContinue
```

Do not kill user-open Workbench, CFX, or licensing processes unless the user explicitly asks.

## Reporting Standard

Every useful run should record:

- geometry branch
- mesh path
- mesh element count and quality
- CFX case/result path
- solver cores and elapsed time
- CSE trust, DOE include, blockers
- PR, efficiency, mass flow, Mach limits
- y+ average and region max values
- next recommended change

Append major milestones to:

```text
plans/CODEX_TT_650_67MM_REV3_DP145_FULL_PROCESS_STATUS.md
plans/CODEX_TT_650_67MM_REV4_R4BGD11_CFX_DIAGNOSTIC_STATUS.md
```
