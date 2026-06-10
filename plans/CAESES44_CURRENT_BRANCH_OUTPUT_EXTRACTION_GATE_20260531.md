# CAESES44 Current Branch Output Extraction Gate - 2026-05-31

Status: `CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_READY_BLOCKED_MISSING_CONVERGED_MRF`

## Source

- Source project: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Current branch status: `CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE`
- Current source evidence fresh: `False`
- Required object: `|02_solid|gearcase_final`
- Required stationary wall: `gearcase_wall`
- Output contract: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.json`

## Workbench Output Row Schema

| Field | Workbench | Status | Source |
|---|---|---|---|
| `designPointId` | `` | `required` | Workbench/CAESES design point identifier |
| `sourceMrfSummary` | `` | `required` | converged PyFluent MRF summary JSON |
| `sourceFdbLastWriteUtc` | `` | `required` | active CAESES .fdb timestamp |
| `O01_PROP_THRUST_N` | `O01_PROP_THRUST_N` | `required` | Fluent force report on rotating propeller walls only |
| `O02_PROP_TORQUE_NM` | `O02_PROP_TORQUE_NM` | `required` | Fluent moment report about shaft axis on rotating propeller walls only |
| `O03_KT_PROP_ONLY` | `O03_KT_PROP_ONLY` | `required` | postprocess from O01_PROP_THRUST_N |
| `O04_KQ_PROP_ONLY` | `O04_KQ_PROP_ONLY` | `required` | postprocess from O02_PROP_TORQUE_NM |
| `O05_ETA0_PROP_ONLY` | `O05_ETA0_PROP_ONLY` | `required` | postprocess from KT and KQ |
| `O06_GEARCASE_AXIAL_N` | `O06_GEARCASE_AXIAL_N` | `required` | Fluent force report on stationary gearcase_wall |
| `O07_INSTALLED_TOTAL_AXIAL_N` | `O07_INSTALLED_TOTAL_AXIAL_N` | `required` | sum of prop-only axial force and gearcase_wall axial force with consistent sign convention |
| `O08_MASS_IMBALANCE_PCT` | `O08_MASS_IMBALANCE_PCT` | `required` | Fluent inlet/outlet/farfield mass balance |
| `O09_LOAD_FLATNESS_PCT` | `O09_LOAD_FLATNESS_PCT` | `required` | last monitor window for thrust and torque |
| `O10_PROP_YPLUS_P95` | `O10_PROP_YPLUS_P95` | `required` | Fluent wall y+ statistics on prop walls |
| `O11_GEARCASE_YPLUS_P95` | `O11_GEARCASE_YPLUS_P95` | `required` | Fluent wall y+ statistics on gearcase_wall |
| `O12_MIN_PRESSURE_MARGIN` | `O12_MIN_PRESSURE_MARGIN` | `required` | Fluent pressure field postprocess |
| `C01_ETA0_LE_1` | `C01_ETA0_LE_1` | `required` | O05_ETA0_PROP_ONLY |
| `C02_KQ_POSITIVE` | `C02_KQ_POSITIVE` | `required` | O04_KQ_PROP_ONLY |
| `C03_MASS_IMBALANCE_MAX` | `C03_MASS_IMBALANCE_MAX` | `required` | O08_MASS_IMBALANCE_PCT |
| `C04_LOAD_FLATNESS_MAX` | `C04_LOAD_FLATNESS_MAX` | `required` | O09_LOAD_FLATNESS_PCT |
| `C05_GEARCASE_EXCLUDED` | `C05_GEARCASE_EXCLUDED` | `required` | gearcase_wall |
| `rowStatus` | `` | `required` | output extraction gate |
| `rowRejectReason` | `` | `required` | first hard-fail reject rule |

## Reject Rules

| Rule | Condition | Rejection |
|---|---|---|
| `missing_converged_mrf_summary` | `no accepted converged MRF summary` | `missing converged MRF summary` |
| `stale_mrf_summary` | `MRF summary older than source .fdb, design point, or mesh/run evidence` | `stale MRF summary` |
| `stale_current_source` | `currentSourceEvidenceFresh is false` | `current CAESES source evidence is not fresh` |
| `missing_or_merged_gearcase_wall` | `gearcase_wall missing or gearcase_wall merged into prop-only surfaces` | `gearcase_wall merged with prop report surfaces` |
| `unphysical_efficiency` | `eta0 > 1.0 or eta0 <= 0.0` | `eta0 > 1.0 or eta0 <= 0.0` |
| `nonpositive_torque` | `KQ <= 0` | `KQ <= 0` |
| `mass_balance_fail` | `mass imbalance > 0.5%` | `mass imbalance > 0.5%` |
| `load_monitor_unsettled` | `load flatness > 2%` | `load flatness > 2%` |
| `missing_load_separation` | `prop-only and gearcase installed loads are not reported separately` | `missing prop-only and gearcase load separation` |
| `missing_wall_quality_metrics` | `missing prop_yplus_p95 or gearcase_yplus_p95` | `missing y+ metrics` |

## Report Files

- `workbench_outputs.csv`: Flat DesignXplorer/RSO import row containing O01-O12, C01-C05, row status, and rejection reason. Freshness: newer than the accepted Fluent MRF summary and current design point evidence.
- `workbench_outputs.json`: Auditable companion to the CSV row with source paths, timestamps, formulas, and gate decisions. Freshness: same timestamp as workbench_outputs.csv.
- `prop_load_history.csv`: Time/iteration history for prop-only thrust, torque, KT, KQ, and eta0. Freshness: from the converged MRF run used for the Workbench row.
- `gearcase_load_history.csv`: Time/iteration history for stationary gearcase_wall axial force and installed total axial force. Freshness: from the same converged MRF run as prop_load_history.csv.
- `quality_history.csv`: Mass imbalance, load flatness, y+, and pressure/cavitation screening history. Freshness: from the same converged MRF run as the accepted Workbench row.

## Industry-Standard Sanity Check

Fail closed between Fluent and Workbench: only a fresh, converged MRF summary with prop-only force/moment reports, separate gearcase_wall installed-load reports, mass-balance/load-flatness proof, y+ evidence, and physical KT/KQ/eta may populate DesignXplorer, optiSLang, or RSO rows.

## References

- `PyFluent force monitors`: https://fluent.docs.pyansys.com/version/stable/api/solver/tui/solve/monitors/force/force_contents.html - Fluent exposes force and moment monitors, including coefficient and moment monitor setup.
- `Fluent Report Definitions`: https://storage.ansys.com/mbu-assets/exombu/fluent/SolMonitor/Using%20Report%20Definitions%20for%20Solution%20Monitoring%20in%20Fluent.pdf - Report Definitions compute and write force, moment, surface, volume, flux, and expression quantities.
- `Ansys Design Exploration`: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/wb2_help/wb2h_desexplore.html - DesignXplorer uses parameters, DOE, optimization methods, and response surfaces under Workbench.
