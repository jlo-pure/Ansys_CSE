# CAESES44 User TIP0.15 ACT No-Solve Readback Run - 2026-05-30

Status: `ACT_NOSOLVE_READBACK_PASS_REFRESHED_BRIDGE`

## Result

The first copied-project readback correctly rejected the current native ACT bridge because `P4 TIP_PARAMETER` still read `0.05`. The bridge-prep runner was patched to set recreated Workbench parameter expressions before the second ACT component update, then a refreshed copied bridge passed the same no-solve readback gate.

## Evidence

| Step | Status | Evidence |
|---|---|---|
| `current_bridge_readback` | `ACT_NOSOLVE_READBACK_FAIL_REFRESH_ACT_BRIDGE` | `C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_act_nosolve_readback_20260530_001\parameter_readback.csv` |
| `corrected_bridge_refresh` | `BRIDGE_REFRESH_TIP015_PASS` | `C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_act_bridge_refresh_tip015_20260530_002\summary.json` |
| `refreshed_bridge_readback` | `ACT_NOSOLVE_READBACK_PASS` | `C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_act_nosolve_readback_tip015_20260530_002\readback_summary.json` |

## Refreshed Parameter Readback

| Workbench | CAESES parameter | Expression | Expected | Match |
|---|---|---:|---:|---|
| `P1` | `00_parameters|RADIUS` | `190.5` | `190.5` | `True` |
| `P2` | `00_parameters|NOB` | `3` | `3` | `True` |
| `P3` | `00_parameters|RADIUS_HUB_NORMALIZED` | `0.30` | `0.3` | `True` |
| `P4` | `02_solid|tip|TIP_PARAMETER` | `0.15` | `0.15` | `True` |
| `P5` | `00_parameters|CAMBER_VALUE` | `0.03` | `0.03` | `True` |
| `P6` | `00_parameters|CHORD_AT_HUB` | `0.32` | `0.32` | `True` |
| `P7` | `00_parameters|PITCH_DELTA` | `0.47855286751601` | `0.47855286751601` | `True` |
| `P8` | `00_parameters|SKEW_TIP` | `0.30` | `0.3` | `True` |
| `P9` | `00_parameters|RAKE_TIP` | `0.15` | `0.15` | `True` |
| `P10` | `00_parameters|TIP_SMOOTHING` | `0.15` | `0.15` | `True` |

## Decision

The installed Workbench ACT bridge is now suitable for no-solve geometry design-point mechanics on a copied project. Solver DOE/RSO remains blocked until the CAESES gearcase_final object, stationary-domain, mesh/y+, signed-MRF convergence, separated reporting, and validation gates pass.

The smooth outboard nose-cone/gearcase is still a separate stationary `gearcase_wall` branch. This ACT pass proves geometry automation only; it does not approve CFD optimization.
