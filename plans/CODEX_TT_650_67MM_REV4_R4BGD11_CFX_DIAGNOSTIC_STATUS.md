# R4BGD11 CFX Diagnostic Status

Date: 2026-05-22

Latest update: a controlled R50 outlet-extension branch was generated, audited,
meshed, built, solved, and postprocessed. The extension proves the outlet-block
import path can be made valid, but the completed mass-flow-outlet solve is still
not DOE-valid because outlet walling and mass-flow imbalance remain.

## Scope

This file records the first guarded high-Re k-epsilon CFX diagnostics for the
Codex-owned R4BGD11 candidate:

```text
R4BGD11_000_D54_RV032_B28_PR314
7 main + 7 splitter
D5 = 66.1759 mm
Meanline PR target = 3.14
MachU5 = 1.24733
Meanline MrelLEshr = 1.08631
```

The active original Rev4 project is:

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj
```

The older short-path detached test project is retained as historical setup
evidence:

```text
C:\ansys_projects\codex_r4b_ke_0522_0029\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj
```

It was created to avoid earlier long-path CFX-Pre/TFF issues. Treat this as a
Codex-owned diagnostic copy, not as a manual user project.

## Builder Repair Completed

`tools\build-r4bgd11-ke-cfx-case.ps1` now uses direct CFX-Pre load/import CCL
instead of Workbench `Setup.SendCommand`.

Important repairs:

```text
1. Uses direct GTM load when TFF.gtm exists, with DEF fallback.
2. Uses R4BGD11 actual region names:
   - Domain location: Inlet, Passage Main
   - Outlet primitive: OUTFLOW Passage
   - No nonexistent Outlet volume or OUTBlock component
   - Main and splitter blade wall locations are explicit
   - Main and splitter tip GGI interfaces are separate
   - Periodic regions use INBlock PER1/PER2 and Passage PER1/PER2
3. Adds morphology for Air Ideal Gas.
4. Launches the remote CFX-Pre runner detached and polls summary.json, avoiding
   SSH hangs after CFX-Pre exits.
5. Supports operating-point modes:
   - StaticPressureOutlet
   - MassFlowOutlet
   - MassFlowInletStaticPressureOutlet
   - TotalPressureInletOpeningOutlet
   - OpeningPressure
6. Writes k-epsilon with scalable wall functions and a conservative timescale.
7. Supports `-IncludeOutletBlock` for GTMs with a real `Outlet` topological
   domain:
   - Domain location: Inlet, Passage Main, Outlet
   - Outlet primitive: OUTFLOW OUTBlock
   - Hub/shroud include HUB OUTBlock and SHROUD OUTBlock
   - Adds R1 Periodic Outlet
```

The corrected CFX-Pre build writes full-size `.cfx` and `.def` files and
validates with no default domain or default boundary when the correct topology
mode is selected. Do not solve an R50 outlet-extension build unless validation
shows `DefaultDomain = 0`, `DefaultDomainDefaultBoundary = 0`,
`R1DefaultBoundary = 0`, and `PeriodicOutlet = 1`.

## Diagnostic Runs

### Rejected: Mass-Flow Outlet

Run:

```text
cfx_solve_runs\r4bgd11_short_ke_diag_solve_v4_20260522_015045
```

Result:

```text
No .res file. Solver stopped at iteration 93 with floating-point overflow.
Maximum Mach rose above 25.
Outlet backflow walling persisted.
```

Decision:

```text
Reject this operating-point setup for R4BGD11 PR3.14.
```

### Diagnostic: Static-Pressure Outlet at PR 3.14

Build:

```text
cfx_build_runs\r4bgd11_short_ke_cfx_build_v4_pr314_20260522_015633
```

Solve:

```text
cfx_solve_runs\r4bgd11_short_ke_diag_pr314_v4_20260522_015901
```

Remote result:

```text
C:\ansys_projects\codex_r4b_ke_0522_0029\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN_files\dp0\TFF\CFX\r4bgd11_short_ke_diag_pr314_v4_20260522_015901.res
```

Solver outcome:

```text
Exit code: 0
Result file: yes
Element count used for core sizing: 837086
Cores: 12
Wall time: about 206.5 s
Maximum Mach near final iterations: about 2.69
P-Mass normalized imbalance: -100%
H-Energy normalized imbalance: -43.24%
Inlet/outlet reverse-flow walling persisted
```

CSE handoff:

```text
remote_runs\r4bgd11_ke_pr314_cw8_20260522_0205
Trust: LOW 48
DOE include: 0
Primary blocker: y+ wall-treatment/SST gate
Yplus max: about 416
Many core power/rothalpy/efficiency expressions unavailable
```

Decision:

```text
Keep as setup evidence only. Do not use for geometry ranking.
```

### Diagnostic: Opening-Pressure PR 3.14

Build:

```text
cfx_build_runs\r4bgd11_short_ke_cfx_build_v4_opening3_pr314_20260522_021334
```

Solve:

```text
cfx_solve_runs\r4bgd11_short_ke_diag_opening3_pr314_v4_20260522_021624
```

Remote result:

```text
C:\ansys_projects\codex_r4b_ke_0522_0029\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN_files\dp0\TFF\CFX\r4bgd11_short_ke_diag_opening3_pr314_v4_20260522_021624.res
```

Solver outcome:

```text
Exit code: 0
Result file: yes
Element count used for core sizing: 837086
Cores: 12
Wall time: about 205.6 s
Maximum Mach near final stable region: about 2.29
P-Mass normalized imbalance: -3.55%
H-Energy normalized imbalance: 1.81%
Momentum imbalances remain high
```

CSE handoff:

```text
remote_runs\r4bgd11_ke_opening_pr314_cw8_scalar_gate_20260522_0232
Trust: REJECT 28
DOE include: 0
Yplus max: about 1634
Scalar sanity gate: FAIL, tip Mach expression was non-finite/unphysical
Mass-flow/tip-Mach extraction is not reliable for this opening-pressure
recirculating diagnostic, so the handoff now rejects it explicitly.
```

Decision:

```text
OpeningPressure is the more stable PR3.14 diagnostic setup so far, but it is
still not aero-valid for ranking or DOE.
```

## Current Interpretation

The CFX automation path is now usable, but the first PR3.14 CFD point is a
setup/mesh diagnostic, not a promoted aerodynamic result.

Key issues:

```text
1. High-Re k-e wall-function mesh is not yet in range.
   Static-pressure run max y+ was about 416; opening-pressure run max y+ was
   about 1634. The target remains average 50-100, acceptable 30-150, with max
   comfortably below about 300 for screening.
2. Static-pressure outlet gives poor mass/energy imbalance and boundary walling.
3. Opening-pressure improves mass and energy imbalance but exposes recirculating
   boundary behavior and unreliable CSE mass-flow/tip-Mach extraction.
4. Maximum local Mach remains well above design limits in CFX, even though
   meanline tip Mach and LE shroud Mach were inside the screen.
```

## PR2.2 Mesh-Control Diagnostics

The PyTurboGrid wrapper was extended and tested on the short-path R4BGD11 copy.
Important implementation findings:

```text
1. Passing y+ labels alone through set_obj_param did not alter the generated
   first-layer mesh. The saved .tst remained at the original normalized first
   element state.
2. TurboGrid set_obj_param can return success while TurboGrid writes validation
   errors to PyClientConsole/cfxtg_error.log. The wrapper now records state and
   console evidence; do not trust the Python return value alone.
3. First-element distance control only persisted after disabling:
   ATM Constant First Element Offset = false
4. The persisted high-Re branch reduced element count to about 1.087M and kept
   mesh quality acceptable, but it did not clear local max y+.
5. Enabling Blade Tip First Element Size Factor = 0.45 persisted in the .tst
   but did not move the CFD-Post y+ result, so the limiting cells are not fixed
   by that knob alone.
6. The saved tip-factor .tst still reported `Vertex Offset Specification Mode =
   Normalized`, and effective wall distances differed from the requested
   absolute-distance labels. The PyTurboGrid wrapper now records effective
   state settings and warning messages so future runs cannot silently trust an
   unstuck mesh request.
```

Measured PR2.2 static-pressure diagnostics:

```text
Baseline y+75 PyTurboGrid branch:
- Mesh: r4bgd11_ke_yplus75_bl5_edge9_20260522_024200
- Elements: 1,252,907
- Result: r4bgd11_short_ke_yplus75_pr220_solve_20260522_025200.res
- CSE y+ avg/max: 15.57 / 472.47
- Max region: blade/blade-hub
- Decision: reject; average too low and max too high.

ATM constant-first-offset disabled branch:
- Mesh: r4bgd11_ke_absdist_noconst_h0045_s0025_b0008_t0008_20260522_044000
- Elements: 1,087,170
- Result: r4bgd11_short_ke_absdist_pr220_solve_20260522_045000.res
- CSE y+ avg/max: 31.62 / 465.74
- Hub y+ avg/max: 20.88 / 69.33
- Shroud y+ avg/max: 46.92 / 380.96
- Blade y+ avg/max: 13.40 / 465.74
- Decision: average passes the loose k-e range, but max still rejects DOE.

Blade-tip factor 0.45 branch:
- Mesh: r4bgd11_ke_absdist_tipfac045_20260522_050500
- Result: r4bgd11_short_ke_tipfac045_pr220_solve_20260522_051400.res
- CSE y+ avg/max: unchanged at 31.62 / 465.74
- Decision: not an effective repair knob for the limiting max-y+ cells.
```

Latest CSE runtime repair on the same tip-factor result:

```text
CSE rerun: remote_runs\r4bgd11_tipfac045_pr220_cse_warnfix_20260522_0420
CFD-Post exit code: 0
Fixes verified:
- flowType is forced to Compressible after getDomainInfo(), restoring Tt/H/Q0
  commonCEL expressions for R4BGD11;
- optional solver-side compressor efficiency variables are no longer required;
- manual TT efficiency is bounded at 100% in the CSE constraints;
- impossible efficiency is now a self-heal/setup note instead of a silent pass.
Current decision remains reject:
- trust: REJECT 13
- DOE include: 0
- power error: about 0.864
- rothalpy error: about 0.519
- y+ avg/max: 31.62 / 465.74
- eta_p/eta_s: about 188.5% / 202.7%, physically impossible, so the run is a
  setup/reference/convergence diagnostic only.
```

Fine y+ region probe on the same tip-factor result:

```text
Probe CSE: cfx\r4bgd11_yplus_region_probe.cse
Wrapper: tools\probe-r4bgd11-yplus-regions.ps1
Verified local run:
  remote_runs\r4bgd11_yplus_region_probe_wrapper_20260522_0421
CFD-Post exit code: 0

Top limiting wall regions by max y+:
- Splitter Blade 1 TE: avg about 103.94, max about 465.74
- SHROUD Passage: avg about 62.83, max about 380.96
- Main Blade TE: avg about 87.35, max about 340.16
- Main Blade SHROUD TIP GGI SIDE 1/2: avg about 26, max about 318-326
- Splitter Blade 1 SHROUD TIP GGI SIDE 1/2: avg about 33, max about 317-321
- Splitter Blade 1 SHROUD TIP: avg about 126.81, max about 215.33
- Main Blade SHROUD TIP: avg about 99.06, max about 195.91

Interpretation: the limiter is local trailing-edge, shroud-passage, and tip-GGI
transition behavior. Global first-cell height changes and the single blade-tip
factor are not the next control path.
```

Latest targeted TE/tip-GGI branch:

```text
Mesh: r4bgd11_ke_tecut_tipggi_v1_20260522_0445
Elements: 1,147,451
Effective persisted controls:
- TE Cutoff Edge Split Factor = 1.6
- Number Of Leading Edge Shroud Tip Elements = 3
- Number Of Trailing Edge Shroud Tip Elements = 4
- OGrid Mesh Expansion Rate = 1.1
- Blade Tip First Element Size Factor = 0.45
Requested but not persisted:
- Shroud Tip End Ratio stayed about 1.29485
- Number Of Shroud Tip Elements stayed 5
- main/splitter edge Target BL Element Count stayed 17 / 10, not 21
- Vertex Offset Specification Mode stayed Normalized

Solve: r4bgd11_short_ke_tecuttipggi_pr220_solve_20260522_0500.res
CSE: remote_runs\r4bgd11_tecuttipggi_pr220_cse_20260522_0506
Fine probe: remote_runs\r4bgd11_tecuttipggi_pr220_yplus_region_probe_20260522_0506

Y+ result:
- CSE global average/max: about 24.95 / 264.55
- hub average/max: about 22.72 / 100.05
- shroud average/max: about 33.17 / 140.46
- blade average/max: about 9.99 / 264.55
- Splitter Blade 1 TE max: about 264.55
- Main Blade TE max: about 166.79
- blade-tip GGI sides max: about 67.25

Decision:
- Accept as proof that TE/cutoff plus shroud-tip local controls can clear the
  previous max-y+ limiter.
- Reject for DOE because high-Re k-e average y+ is below the 30-150 screening
  range and the setup gates still fail.
- Do not solve r4bgd11_ke_tecut22_wallup_v1_20260522_0509 as-is. Its saved
  state did not raise the effective blade/shroud first-layer distances and its
  max skewness worsened to about 0.782.
```

Tooling repair after this branch:

```text
tools\run-pyturbogrid-yplus-mesh.py now parses saved .tst MESH DATA, blade
mesh data, and edge split controls from the local repo without requiring the
PyTurboGrid package at import time. This is required because set_obj_param can
return success while the generated .tst proves that a requested control did not
persist.

The parser now retries after save_state so summaries do not silently report an
empty effective_settings block while TurboGrid is still flushing the state file.
The wrapper also warns on unstuck y+, TE cutoff, shroud-tip, OGrid, blade-end,
and edge-count requests.
```

Additional mesh-control probes on 2026-05-22:

```text
Probe: param_probe_r4bgd11_branchaware_short_20260522_0525
Result:
- Individual set_obj_param calls can temporarily set Hub/Shroud/Tip Vertex
  YPlus, Blade Vertex YPlus, TE cutoff, shroud-tip counts, and OGrid values.
- The first branch-aware probe timed out before final state save, so the probe
  was made incremental; no stale TurboGrid process remained after timeout.

Probe: boundary_method_probe_r4bgd11_20260522_0538
Result:
- Boundary Layer Specification Method accepts Proportional, not y+, YPlus,
  Target YPlus, Absolute Distance, or First Element Offset.
- Boundary Layer Specification Mode accepts Normalized/Absolute, not y+,
  YPlus, or Element Count and Size.
- Therefore the GUI "Near Wall Element Size Specification Method = y+" control
  is not exposed as those simple CCL enum strings through set_obj_param.

Mesh: r4bgd11_ke_y45_tecut16_tip35_v1_20260522_0530
Intent: test repaired y+ path with Hub/Shroud/Blade YPlus = 45, Tip YPlus = 35,
TE cutoff = 1.6, LE/TE shroud-tip elements = 3/4, OGrid expansion = 1.1.
Result:
- Mesh built cleanly in about 247 s.
- Elements: 1,147,451
- Skewness max: about 0.756
- Bad volume ratio: 0%
- Effective saved .tst reverted to the same hub/shroud/blade values as the
  previous TE/tip-GGI mesh: hub/shroud YPlus about 33.54, main blade about
  35.02, splitter about 26.47.
Decision:
- Do not spend a CFX solve on this mesh; it is effectively the same mesh for
  the high-Re wall-function average-y+ blocker.
- Next mesh-control work should discover the higher-level TurboGrid API or CCL
  object behind the GUI y+ near-wall method, or use a controlled absolute/
  normalized first-layer sweep that demonstrably changes the saved .tst before
  solving.
```

## Vertex-Mode / Longer-Run Diagnostics on Original Rev4 Project

Additional work on 2026-05-22 moved the active diagnostics back to the
original Codex-owned Rev4 project:

```text
C:\ansys_projects\codex_tt_650_67mm_rev4_r4bgd11_000_bladegen\CODEX_TT_650_67MM_4_R4BGD11_000_BLADEGEN.wbpj
```

Tooling changes:

```text
- tools\build-r4bgd11-ke-cfx-case.ps1 now accepts -MaxIterations and writes
  the requested iteration count into generated CFX solver control.
- tools\run-cfdpost-case.ps1 now runs the generated remote CFD-Post script
  through a remote .ps1 file instead of a long EncodedCommand. This avoids SSH /
  PowerShell command-line truncation on long result paths.
- CW_8.cse now has an explicit mass-flow balance gate:
  GATE Mass Flow Imbalance LE 0p030.
  It compares CSE inlet/outlet mass flow after passage-count scaling and blocks
  DOE above 0.050.
```

Mesh-control discovery:

```text
Rule probe confirmed that MESH DATA supports:
- Vertex Offset Specification Mode = y+
- Reynolds Number for computing y+
- Hub/Shroud/Tip Vertex YPlus

Mesh: r4bgd11_ke_vertexmode_yplus45_re2e6_tecut16_tipggi_v1_20260522_0636
Effective persisted .tst controls:
- Vertex Offset Specification Mode = y+
- Reynolds Number = 2000000
- Hub/Shroud/Shroud-tip y+ proxy about 63.84
- Main blade y+ proxy about 70.71
- Splitter y+ proxy about 62.87
- TE Cutoff Edge Split Factor = 1.6
- LE/TE shroud-tip elements = 3 / 4
- OGrid Mesh Expansion Rate = 1.1
Quality:
- Elements: 1,147,451
- Skewness max: about 0.756
- Bad volume: 0%
```

Static-pressure PR2.2, 100 iterations:

```text
Build: r4bgd11_vertexmode_re2e6_pr220_build_20260522_0642
Solve: r4bgd11_vertexmode_re2e6_pr220_solve_20260522_0645
CSE: remote_runs\r4bgd11_vertexmode_re2e6_pr220_cse_massgate_20260522_0710
Fine y+ probe:
  remote_runs\r4bgd11_vertexmode_re2e6_pr220_yplus_region_probe_20260522_0650

Result:
- Trust: REJECT 0 after the new mass-flow gate
- Inlet/outlet mass-flow imbalance: about 97.0%
- Power error: about 0.970
- Rothalpy error: about 0.0719
- Global y+ avg/max: about 24.95 / 264.55
Decision: reject. The run is not converged/balanced enough to interpret.
```

Static-pressure PR2.2, 300 iterations:

```text
Build: r4bgd11_vertexmode_re2e6_pr220_it300_build_20260522_0712
Solve: r4bgd11_vertexmode_re2e6_pr220_it300_solve_20260522_0715
CSE: remote_runs\r4bgd11_vertexmode_re2e6_pr220_it300_cse_20260522_0730
Fine y+ probe:
  remote_runs\r4bgd11_vertexmode_re2e6_pr220_it300_yplus_region_probe_20260522_0730

Result:
- Trust: REJECT 13
- Inlet/outlet mass-flow imbalance: about 62.0%
- Power error: about 0.524
- Rothalpy error: about 0.00058, now passing
- Global y+ avg/max: about 25.41 / 260.13
- Solver still reported inlet walling near the end of the run.
Decision: longer iteration count materially improves rothalpy and power, but
static-pressure outlet still sits in a recirculating/unbalanced operating point.
Do not continue static-pressure-only solves as the main path.
```

Mass-flow outlet, 0.126 kg/s total, 300 iterations:

```text
Build: r4bgd11_vertexmode_re2e6_mfr126_it300_build_20260522_0735
Solve: r4bgd11_vertexmode_re2e6_mfr126_it300_solve_20260522_0738
CSE: remote_runs\r4bgd11_vertexmode_re2e6_mfr126_it300_cse_20260522_0805
Fine y+ probe:
  remote_runs\r4bgd11_vertexmode_re2e6_mfr126_it300_yplus_region_probe_20260522_0805

Result:
- Trust: REJECT 13
- PR tt: about 2.85
- Mass flow: about 0.126 kg/s outlet, 0.139 kg/s inlet
- Inlet/outlet mass-flow imbalance: about 9.2%
- Power error: about 0.159
- Rothalpy error: about 0.0027, passing
- Global y+ avg/max: about 19.56 / 214.15
- LE shroud relative Mach: about 2.10
- Solver reported only trace inlet walling but persistent outlet walling
  around 26% of faces and 23% of area near the end.
Decision: this is the cleanest setup direction so far because mass balance,
power, and rothalpy all improve, but it remains DOE-rejected. Continue with a
mass-flow outlet / restart / pressure-ramp strategy before any geometry DOE.
```

Mass-flow outlet, 0.139 kg/s total, 400 iterations, initialized from the
0.126 kg/s result:

```text
Build: r4bgd11_vertexmode_re2e6_mfr139_it400_build_20260522_0745
Solve: r4bgd11_vertexmode_re2e6_mfr139_it400_solve_20260522_0748
CSE: remote_runs\r4bgd11_vertexmode_re2e6_mfr139_it400_cse_20260522_0810
Fine y+ probe:
  remote_runs\r4bgd11_vertexmode_re2e6_mfr139_it400_yplus_region_probe_20260522_0810

Result:
- Trust: REJECT 5
- PR tt: about 2.68
- Mass flow: about 0.139 kg/s outlet, 0.178 kg/s inlet
- Inlet/outlet mass-flow imbalance: about 22.0%
- Power error: about 0.304
- Rothalpy error: about 0.022
- Global y+ avg/max: about 21.14 / 134.27
- LE shroud relative Mach: about 1.57
- Solver still reported persistent outlet walling.
Decision: reject. The mass-flow ramp worsened conservation and power balance.
Do not continue the ramp from this point.
```

Inlet mass-flow plus static-pressure outlet, 0.126 kg/s total, 400 iterations:

```text
Build: r4bgd11_vertexmode_re2e6_mfrin126_pout222_it400_build_20260522_0815
Solve: r4bgd11_vertexmode_re2e6_mfrin126_pout222_it400_solve_20260522_0820
CSE: remote_runs\r4bgd11_vertexmode_re2e6_mfrin126_pout222_it400_cse_20260522_0840
Fine y+ probe:
  remote_runs\r4bgd11_vertexmode_re2e6_mfrin126_pout222_it400_yplus_region_probe_20260522_0840

Result:
- Trust: REJECT 0
- PR tt: about 2.53
- Mass flow: about 0.126 kg/s inlet, 0.0647 kg/s outlet
- Inlet/outlet mass-flow imbalance: about 48.7%
- Power error: about 0.330
- Rothalpy error: about 0.060
- Global y+ avg/max: about 25.05 / 212.77
- TE y+ averages are in range, but blade-body y+ remains low.
- Solver still reported persistent outlet walling.
Decision: reject. Moving mass-flow control to the inlet does not repair this
domain/setup and worsens mass conservation.
```

Total-pressure inlet plus pressure-opening outlet, 400 iterations:

```text
Build: r4bgd11_vertexmode_re2e6_tpin_popen222_it400_build_20260522_0845
Solve: r4bgd11_vertexmode_re2e6_tpin_popen222_it400_solve_20260522_0850
CSE: remote_runs\r4bgd11_vertexmode_re2e6_tpin_popen222_it400_cse_20260522_0910

Result:
- CFD-Post wrapper returned exit code 9999, but handoff files were copied.
- Trust: REJECT 0
- CSE inlet mass flow: 0
- CSE outlet mass flow: about 0.225 kg/s
- Mass-flow imbalance: 1.0
- Power error: 1.0
- Tip Mach expression was nonphysical, about 9.76e35.
- Solver reported inlet walling through the final iterations.
Decision: reject. The pressure-opening outlet moves the wall-patching problem
to the inlet and fails scalar sanity. Do not use this mode for DOE.
```

## R50 Outlet-Extension Diagnostic

Controlled outlet-extension package:

```text
harvest\r4bgd11_outlet_ext_r50_20260522_0935
```

Intent:

```text
Setup repair only, not aerodynamic optimization. The package preserves blade
LE/TE/profile data and moves only the post-TE outlet radius from about 42.6 mm
to 50.0 mm.
```

Local geometry audits:

```text
BGD audit: PASS
Curve audit: PASS
Max flowpath radius: 50.0 mm
Exit axial width: about 9.51 mm
Outlet axial width: about 7.49 mm
Max shroud turn: about 5.1 deg
Shroud tail reversals: 0
```

PyTurboGrid mesh:

```text
Run: turbogrid_mesh_runs\r4bgd11_outlet_ext_r50_yplus45_re2e6_20260522_0946
Elements: 1196001
Max skewness: about 0.708
Bad volume: 0%
Effective first-layer y+ proxies: mostly about 63-71 despite requested 45
Decision: acceptable for a high-Re k-e setup diagnostic.
```

CFX-Pre builder note:

```text
Use tools\build-r4bgd11-ke-cfx-case.ps1 -IncludeOutletBlock for this mesh.
A build without -IncludeOutletBlock leaves the outlet block in Default Domain
and must not be solved.
```

Valid mass-flow-outlet build:

```text
cfx_build_runs\r4bgd11_outlet_ext_r50_mfr126_it400_build2_20260522_1010
Validation:
- DefaultDomain: 0
- DefaultDomainDefaultBoundary: 0
- R1DefaultBoundary: 0
- DomainInterface: 5
- PeriodicOutlet: 1
```

Completed mass-flow-outlet solve:

```text
Solve: cfx_solve_runs\r4bgd11_outlet_ext_r50_mfr126_it400_solve_20260522_1015
CSE: remote_runs\r4bgd11_outlet_ext_r50_mfr126_it400_cse_20260522_1040
Y+ probe: remote_runs\r4bgd11_outlet_ext_r50_mfr126_it400_yplus_region_probe_20260522_1041

Result:
- Exit code: 0
- Cores: 12
- Wall time: about 19 min
- Solver hit 400 iterations.
- Solver still reported outlet wall-patching at R1 Outlet.
- CSE trust: REJECT 13
- PRtt: about 2.26
- Inlet/outlet mass flow: about 0.202 / 0.126 kg/s
- Mass-flow imbalance: about 37.8%
- Power error: about 0.0586
- Rothalpy error: about 0.0024
- CSE y+ avg/max: about 23.1 / 132
- Fine region max y+: Main Blade TE about 132, Splitter Blade 1 TE about 116,
  SHROUD Passage about 99.
Decision: reject for DOE. The R50 extension fixed CFX domain validity and
improved local y+ max, but did not clear outlet recirculation or conservation.
```

Pressure-opening build:

```text
Build: cfx_build_runs\r4bgd11_outlet_ext_r50_popen222_it300_build_20260522_1050
Validation: PASS
Solve attempted: r4bgd11_outlet_ext_r50_popen222_it300_solve_20260522_1055
State: interrupted and explicitly stopped; no completed result.
Decision: not evidence. Rerun only from a clean process-hygiene state.
```

## Next Steps

Do not change geometry from these CFD results yet.

Recommended next work:

```text
1. Keep geometry fixed and finish k-e wall-function mesh calibration:
   - latest targeted branch reduced max y+ to about 265;
   - shroud passage max is about 140 and tip-GGI max is about 67;
   - global average y+ remains too low, now about 19.6-25.4 depending on
     operating-point mode;
   - next mesh work should raise effective blade/global first-layer y+ into the
     30-150 screening band without losing the local TE/tip-GGI max-y+ repair;
   - do not solve y45/tecut16/tip35 as-is because the effective .tst did not
     change the blocker.
2. Stabilize the operating-point setup:
   - use the non-extended 0.126 kg/s mass-flow outlet case only as reference
     evidence; it has better mass balance than the R50 mass-flow case but still
     wall-patches and rejects for DOE;
   - use the R50 branch as outlet-domain setup evidence, not aero evidence;
   - do not solve an R50 `.def` unless it was built with `-IncludeOutletBlock`
     and validates with no Default Domain or R1 default boundary;
   - the R50 pressure-opening build is valid but has no completed result. If it
     is rerun, start from clean process hygiene and postprocess immediately;
   - if pressure-opening still fails, the next repair is deeper outlet
     recirculation control: longer/larger downstream outlet, lower loading test,
     or a more appropriate outlet boundary condition for a recirculating
     compressor discharge.
3. Repair conservation/setup gates before geometry DOE:
   - latest static-pressure 300-iteration run still has mass imbalance about
     62% and power error about 0.524;
   - best mass-flow-outlet run improves to mass imbalance about 9.2%, power
     error about 0.159, and rothalpy error about 0.0027;
   - R50 mass-flow-outlet run has mass imbalance about 37.8% and power error
     about 0.0586;
   - later boundary-mode tests got worse or remain incomplete and should not be
     used for aero trends;
   - blade aero metrics remain setup-suspect until mass-flow balance is below
     the hard gate and power error is near the caution/pass band.
4. Improve CW CSE self-diagnosis for k-e/opening diagnostics:
   - current CW_8 now distinguishes SST y+ gates from k-e wall-function gates;
   - current CW_8 reports inlet and outlet mass-flow separately;
   - current CW_8 uses a robust inlet/outlet mass-flow diagnostic in the AI
     handoff;
   - current CW_8 hard-rejects mass-flow imbalance above 0.050;
   - current CW_8 reports hub, shroud, blade, and blade+hub y+ average/max;
   - current CW_8 hard-rejects scalar sanity failures such as non-finite tip
     Mach before geometry DOE.
5. Only after setup/mesh gates pass, use CSE metrics to decide whether the
   geometry needs inducer/LE span-angle relief, lower speed, or pressure-ratio
   target reduction.
```

## TurboGrid Mesh Audit Tool

Added on 2026-05-22:

```text
Tool: tools\audit-pyturbogrid-mesh-runs.py
Report: plans\CODEX_TT_650_67MM_TURBOGRID_MESH_AUDIT_latest.md
JSON: plans\CODEX_TT_650_67MM_TURBOGRID_MESH_AUDIT_latest.json
```

Purpose:

```text
Re-parse saved TurboGrid .tst files and compare requested PyTurboGrid controls
against effective persisted controls before spending another CFX solve.
```

Current audit result:

```text
- 16 mesh attempts audited.
- Every state-backed R4BGD11 attempt still has unstuck requested controls.
- Every state-backed R4BGD11 attempt still has at least one low first-layer y+
  proxy for high-Re k-epsilon screening.
- The latest y45/tecut16/tip35 branch is confirmed to have hub/shroud y+ about
  33.54, main blade y+ about 35.02, and splitter blade y+ about 26.47, not the
  requested 45/45/45/35 set.
- The R50 outlet-extension mesh is solve-worthy for setup diagnostics: 1196001
  elements, max skewness about 0.708, 0% bad volume, and effective y+ proxies
  mostly about 63-71.
```

Decision:

```text
Run this audit before any new mesh solve. A mesh branch is not solve-worthy
unless the saved .tst proves that the target effective controls changed.
```
