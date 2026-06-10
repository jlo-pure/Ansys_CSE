# CAESES44 Current Branch Low-Omega Growth Gate - 2026-06-04

Status: `CURRENT_BRANCH_LOWOMEGA_GROWTH_TRACE_REJECTED_PRESSURE_DOMAIN_INTERFACE`

## Decision

Patched restart classification preserves the stationary gearcase wall, but the 10% omega trace still develops impossible pressure-dominated loads. Stop solver continuation and run a no-iteration pressure/reference, boundary, and interface probe from the saved growth checkpoint.

## Evidence

- Growth trace summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_20260604_001\openprop_pyfluent_mrf_summary.json`
- Gearcase wall recovered: `rotating_fluid-solid:1-stationary_fluid-solid_336`
- Final prop-only thrust: `100173.068146 N`
- Final KT/KQ/eta0: `742.076762755` / `4.41401105211` / `359.387209723`
- Final prop pressure/viscous Fx: `-100190.003326 N` / `16.935179535 N`
- Final gearcase Fx: `98244.5761078 N`
- Thrust growth ratio: `14.4959274476`
- Mass imbalance: `8.55670206452 % of inlet`

## Iteration Trace

| Iter | Prop thrust N | Gearcase Fx N | KT | eta0 | Mass imbalance % |
|---|---:|---:|---:|---:|---:|
| 1 | 6910.42836055 | 8390.87907664 | 51.1920858765 | 30.5010715313 | 11.3892067364 |
| 2 | 35661.3686009 | 35665.897781 | 264.177522527 | 139.027093567 | 2.6234596536 |
| 3 | 78141.9944149 | 75957.6664694 | 578.871739918 | 313.70651779 | 3.44187472738 |
| 4 | 103312.747467 | 99967.0520122 | 765.335340229 | 443.958524719 | 2.44326054289 |
| 5 | 100173.068146 | 98244.5761078 | 742.076762755 | 359.387209723 | 8.55670206452 |

## Next Gate

`lowomega_pressure_domain_interface_probe`

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-pressure-reference-probe.ps1 -CaseDataRemotePath 'C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_20260604_001\op_0057_mrf_smoke.cas.h5' -SourceSummaryLocalPath 'C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_20260604_001\openprop_pyfluent_mrf_summary.json' -RunId caeses44_current_branch_pressure_reference_probe_lowomega_growth_20260604_001 -ProcessorCount 8 -TimeoutSec 2400 -PassThru
```
