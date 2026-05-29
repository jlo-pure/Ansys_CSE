# CODEX_TT_650_67MM Automotive Metric Ranges

These ranges are the current screening rules for the 67 mm twin-turbo compressor track. They are intended for meanline and early CFD promotion, not final turbo matching.

## Required Metrics

Every presented candidate for this track should include:

| Metric | Required Display | Initial Range |
|---|---|---|
| Pressure ratio | Compressor total pressure ratio and manifold PR context | 3.45 to 3.65 practical, 3.65 to 3.75 stretch |
| Corrected flow | lb/min per turbo and total twin-turbo lb/min | 35 to 41 lb/min per turbo practical, 41 to 45 stretch |
| Power support index | Estimated total flywheel hp and whp band from airflow | Must bracket ~650 whp total |
| Corrected speed | krpm, plus speed-sensor note | Prefer the lowest speed that meets PR/flow |
| Wheel diameter | `D3ShrUser` primary and `D5` secondary | `D3ShrUser <= 67.0 mm` |
| Tip speed | `pi * D3ShrUser * rpm / 60` | <=560 m/s preferred, 560-600 caution, >600 reject until rotor stress is justified |
| Tip Mach | Tip speed divided by 25 C inlet speed of sound | Track only; high-boost 67 mm wheels will be high |
| Efficiency | Isentropic and polytropic | `EtaIsen >= 0.72` usable seed, `>= 0.75` strong at this PR |
| Compressor power | kW/hp per turbo and total twin-turbo hp | Used for turbine matching and heat rejection |
| Specific work | kJ/kg | Cross-checks power, PR, and efficiency |
| Outlet temperature | Estimated compressor discharge temp before intercooler | <=190 C preferred, 190-210 C caution, >210 C high thermal burden |
| Flow coefficient | Global `Q / (A_tip * U_tip)` | Trend metric; avoid chasing high flow by overspeed alone |
| Loading coefficient | Ideal and actual `head / U_tip^2` | Trend metric; high values need Mach/efficiency scrutiny |
| Specific speed/diameter | Cordier-style sanity metrics | Trend metric only until geometry is refined |
| Aerodynamic gates | `MachU5`, `MrelLEshr`, `MrelLErms`, incidence | `MachU5 <= 1.35` initial, <=1.30 preferred; `MrelLEshr <= 1.15` initial, <=1.05 preferred |
| Map margins | Surge, choke, speed-line margin | Required before final turbo selection; not available from one meanline point |
| System matching | EMAP/IMAP, turbine corrected flow, wastegate margin, intercooler pressure drop | Required before final hardware decision; not available from compressor-only meanline |

## Current Rev 2 Screening

| DP | Flow lb/min/turbo | PR | Speed krpm | EtaIsen | Outlet F | Tip m/s | MachU5 | MrelLEshr | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| DP 2 | 37.04 | 3.45 | 150 | 0.7503 | 381 | 526 | 1.3837 | 1.2452 | Best seed, not CFD-ready |
| DP 3 | 37.04 | 3.50 | 155 | 0.7427 | 388 | 544 | 1.4029 | 1.2774 | More PR, too much Mach |
| DP 4 | 37.70 | 3.55 | 160 | 0.7323 | 397 | 561 | 1.4258 | 1.3184 | Tip-speed caution |
| DP 7 | 39.68 | 3.45 | 165 | 0.7043 | 400 | 579 | 1.4304 | 1.3776 | Flow good, aero poor |
| DP 10 | 42.33 | 3.65 | 185 | 0.6549 | 444 | 649 | 1.5340 | 1.5513 | Reject until major aero/stress changes |

## Basis

The compressor-map framing follows modern turbocharger practice: pressure ratio must use absolute pressures, flow should be considered as mass/corrected flow, and map decisions need efficiency, speed, surge, and choke context. Garrett's compressor-mapping guide and product pages also show why speed limit and speed-sensor planning matter for high-output turbo use. BorgWarner's EFR documentation reinforces that compressor maps, dimensions, turbine matching, and power range are all part of the selection problem.

Reference links:

- https://www.garrettmotion.com/wp-content/uploads/2019/10/GAM_Turbo-Tech-103_Expert-1.pdf
- https://www.garrettmotion.com/racing-and-performance/performance-catalog/turbo/g-series-g35-900/
- https://www.borgwarner.com/aftermarket/boosting-technologies/performance-turbochargers/efr-series-turbochargers
