# CAESES44 Current Branch Output Objective Contract - 2026-05-31

Status: `CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_READY_BLOCKED_BY_GEOMETRY_GATE`

## Source

- Source project: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Required object: `|02_solid|gearcase_final`
- Required stationary wall: `gearcase_wall`
- Operating point: `outboard_15x23_29mph_1520rpm`; `1520` rpm, `12.96376` m/s, `D=0.381` m

## Workbench Output Parameters

| Name | Workbench | Role | Source | Gate |
|---|---|---|---|---|
| `prop_only_thrust_N` | `O01_PROP_THRUST_N` | `primary_response` | `Fluent force report on rotating propeller walls only` | `installed_load_accounting` |
| `prop_only_torque_Nm` | `O02_PROP_TORQUE_NM` | `primary_response` | `Fluent moment report about shaft axis on rotating propeller walls only` | `installed_load_accounting` |
| `KT` | `O03_KT_PROP_ONLY` | `derived_response` | `postprocess from O01_PROP_THRUST_N` | `signed_coefficient_gate` |
| `KQ` | `O04_KQ_PROP_ONLY` | `derived_response` | `postprocess from O02_PROP_TORQUE_NM` | `signed_coefficient_gate` |
| `eta0` | `O05_ETA0_PROP_ONLY` | `objective_candidate` | `postprocess from KT and KQ` | `physical_validity_gate` |
| `gearcase_wall_axial_force_N` | `O06_GEARCASE_AXIAL_N` | `installed_load_response` | `Fluent force report on stationary gearcase_wall` | `installed_load_accounting` |
| `installed_total_axial_force_N` | `O07_INSTALLED_TOTAL_AXIAL_N` | `installed_load_response` | `sum of prop-only axial force and gearcase_wall axial force with consistent sign convention` | `installed_load_accounting` |
| `mass_imbalance_percent` | `O08_MASS_IMBALANCE_PCT` | `quality_response` | `Fluent inlet/outlet/farfield mass balance` | `convergence_quality_gate` |
| `load_monitor_flatness_percent` | `O09_LOAD_FLATNESS_PCT` | `quality_response` | `last monitor window for thrust and torque` | `convergence_quality_gate` |
| `prop_yplus_p95` | `O10_PROP_YPLUS_P95` | `mesh_quality_response` | `Fluent wall y+ statistics on prop walls` | `mesh_quality_gate` |
| `gearcase_yplus_p95` | `O11_GEARCASE_YPLUS_P95` | `mesh_quality_response` | `Fluent wall y+ statistics on gearcase_wall` | `mesh_quality_gate` |
| `min_pressure_or_cavitation_margin` | `O12_MIN_PRESSURE_MARGIN` | `screening_response` | `Fluent pressure field postprocess` | `cavitation_screening_gate` |

## Optimizer Constraints

| Constraint | Workbench | Source | Bounds | Status |
|---|---|---|---|---|
| `eta0_physical_upper_bound` | `C01_ETA0_LE_1` | `O05_ETA0_PROP_ONLY` | `0 .. 1.0` | `hard_fail` |
| `positive_prop_torque` | `C02_KQ_POSITIVE` | `O04_KQ_PROP_ONLY` | `0 .. ` | `hard_fail` |
| `mass_balance_limit` | `C03_MASS_IMBALANCE_MAX` | `O08_MASS_IMBALANCE_PCT` | `0 .. 0.5` | `hard_fail` |
| `load_flatness_limit` | `C04_LOAD_FLATNESS_MAX` | `O09_LOAD_FLATNESS_PCT` | `0 .. 2.0` | `hard_fail` |
| `gearcase_excluded_from_prop_reports` | `C05_GEARCASE_EXCLUDED` | `gearcase_wall` | `true .. true` | `hard_fail` |

## Objective Policy

- First baseline: `none; establish a converged reference before optimization`
- Primary optimizer objective after baseline: `maximize O05_ETA0_PROP_ONLY`
- Required constraints: `C01_ETA0_LE_1`, `C02_KQ_POSITIVE`, `C03_MASS_IMBALANCE_MAX`, `C04_LOAD_FLATNESS_MAX`, `C05_GEARCASE_EXCLUDED`

## Report Files

- `prop_load_history.csv`: O01_PROP_THRUST_N, O02_PROP_TORQUE_NM, O03_KT_PROP_ONLY, O04_KQ_PROP_ONLY, O05_ETA0_PROP_ONLY; freshness `newer than current designPoint.wbdp or run summary`.
- `gearcase_load_history.csv`: O06_GEARCASE_AXIAL_N, O07_INSTALLED_TOTAL_AXIAL_N; freshness `newer than current designPoint.wbdp or run summary`.
- `quality_history.csv`: O08_MASS_IMBALANCE_PCT, O09_LOAD_FLATNESS_PCT, O10_PROP_YPLUS_P95, O11_GEARCASE_YPLUS_P95; freshness `newer than current designPoint.wbdp or run summary`.

## Release Gates

- `manual_caeses_save`: `manual_caeses_save` - Current CAESES file must be freshly saved with gearcase_final before reports can be trusted.
- `mesh_fluent_preflight`: `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_GEOMETRY_DOMAIN` - Wrappers must reject ungated geometry before mesh/Fluent.
- `first_cfd`: `CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_READY_BLOCKED_BY_GEOMETRY_AND_ACT` - First CFD must produce converged, physically possible reports before optimizer release.
- `doe_rso`: `CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_GEOMETRY_GATE` - DOE/RSO remains blocked until geometry, ACT, mesh, MRF, and reporting gates pass.

## Industry-Standard Sanity Check

Use Fluent Report Definitions / force and moment monitors to produce prop-only thrust/torque histories, derive KT/KQ/eta from those prop-only values, and carry gearcase_wall as a separate installed-load response. DesignXplorer/RSO should only see rows that pass mass balance, monitor flatness, wall-label separation, and physical-efficiency gates.

## References

- `PyFluent force monitors`: https://fluent.docs.pyansys.com/version/stable/api/solver/tui/solve/monitors/force/force_contents.html - Fluent exposes force and moment monitors, including coefficient and moment monitor setup.
- `Fluent Report Definitions`: https://storage.ansys.com/mbu-assets/exombu/fluent/SolMonitor/Using%20Report%20Definitions%20for%20Solution%20Monitoring%20in%20Fluent.pdf - Report Definitions compute and write force, moment, surface, volume, flux, and expression quantities.
- `Ansys Design Exploration`: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/wb2_help/wb2h_desexplore.html - DesignXplorer uses parameters, DOE, optimization methods, and response surfaces under Workbench.
