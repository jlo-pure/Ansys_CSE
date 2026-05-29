# CAESES 15x23p Corrected-Axis Baseline Diagnostic - 2026-05-28

## Purpose

This gate checks whether the corrected-axis CAESES 15x23p MRF workflow can use the older accepted baseline as a validation target, and whether the corrected-axis non-rake baseline is stable enough to continue toward DOE/RSO.

Industry-standard check: a full 360-degree open-water propeller MRF baseline should keep the shaft axis, flow direction, rotating-frame axis, force vector, and moment axis consistent. For a symmetric full propeller, lateral force and lateral moment should be small relative to axial thrust and shaft torque. A baseline must also maintain small mass imbalance during monitored continuation before it is used for DOE or response-surface work.

## Evidence

- Old baseline-grid reference: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_mrf_cont50_from175_20260527_1846`
- Old fine-grid reference: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_15x23p_outboard29mph1520rpm_fine_g35v120_mrf_cont50_from150_20260527_1911`
- Corrected-axis initial baseline: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_baseline_negzaxis_to_x_repaired_defaultflow_mrf_it25_20260528_001`
- Corrected-axis continuation: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_baseline_negzaxis_to_x_defaultflow_mrf_cont75_from25_20260528_001`
- Machine-readable results: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_CORRECTED_AXIS_BASELINE_DIAGNOSTIC_20260528.csv` and `.json`

## Force/Moment Component Audit

| Case | Fx N | Fy N | Fz N | Lateral force / abs(Fx) | Mx N m | My N m | Mz N m | Lateral moment / abs(Mx) | Decision |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| old accepted baseline-grid | `-2287.451` | `1612.006` | `569.467` | `0.747398` | `-1065.276` | `165.521` | `-31.659` | `0.158195` | Historical only |
| old accepted fine-grid | `-2271.602` | `1580.202` | `586.831` | `0.742052` | `-1056.313` | `165.521` | `-34.457` | `0.160056` | Historical only |
| corrected-axis baseline, iter 25 | `24319.590` | `-29.878` | `1.082` | `0.001229` | `-1378.781` | `-1.895` | `2.062` | `0.002031` | Axis-clean, high-load |
| current swept/tip-smooth branch, iter 25 | `22755.208` | `-21.134` | `6.116` | `0.000967` | `-1360.730` | `-1.153` | `-0.586` | `0.000951` | Axis-clean, high-load |

The old accepted baseline is not a clean axis-aligned full-propeller reference. Its lateral force is about `74%` of axial force, and lateral moment is about `16%` of shaft moment. The corrected-axis runs are much cleaner geometrically, with lateral force and lateral moment near `0.1-0.2%`.

## Corrected-Axis Continuation

Restarted from:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_baseline_negzaxis_to_x_repaired_defaultflow_mrf_it25_20260528_001\op_0057_mrf_smoke.cas.h5`

Run settings:

- Operating point: `outboard_15x23_29mph_1520rpm`
- `V=12.96416 m/s`, `omega=159.174027781883 rad/s`
- Flow direction: `minus-x-to-plus-x`
- Source mode: `case_data_restart`
- Iterations: `75` in `25`-iteration chunks
- Core rule: `floor(354354 / 60000) = 5`, capped below `12`

| Cumulative iteration | Fx N | Mx N m | KT | KQ | eta0 | Mass imbalance % | Decision |
|---:|---:|---:|---:|---:|---:|---:|---|
| `25` | `24319.590` | `-1378.781` | `1.801582` | `0.268082` | `1.436591` | `0.000519` | Initial high-load |
| `50` | `35145.105` | `-1947.548` | `2.603531` | `0.378670` | `1.469768` | `0.001387` | Still high-load |
| `75` | `29058.008` | `-1564.668` | `2.152602` | `0.304225` | `1.512571` | `0.000203` | Still high-load |
| `100` | `-207472.258` | `8865.958` | `15.369435` | `1.723846` | `1.905928` | `46.608913` | Diverged |

The continuation does not trend toward a usable baseline. It remains high-load through cumulative iteration `75`, then diverges by cumulative iteration `100` with large reversed outlet flow, turbulent-viscosity limiting, and mass imbalance of `46.6%`.

## Decision

The old accepted baseline should be demoted to historical reference only. It is not the corrected-axis validation target because its lateral force/moment components show axis contamination.

The corrected-axis baseline is geometrically cleaner, but the MRF setup is not stable or physically valid yet. Do not run DOE/RSO from the corrected-axis baseline, the swept/rake branch, or the `TIP_SMOOTHING=0.15` branch.

## Verification

- Artifact parse checks passed for the diagnostic `.csv` and `.json`.
- Script parse checks passed for the touched PowerShell wrappers.
- Offline regression gate passed: `C:\AI_projects\Ansys_CSE\tools\test-openprop-regression.ps1 -FailOnError` returned `75` checks, `0` failures.

## Next Step

Run a conservative solver-stability gate from the corrected-axis baseline. The next useful branch is first-order startup or reduced pseudo-time controls from the corrected-axis case/data, then switch back to second-order/PRESTO only after mass balance and KT/KQ trends are stable.
