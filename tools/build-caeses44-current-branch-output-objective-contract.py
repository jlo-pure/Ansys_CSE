import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
FIRST_CFD = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
DOE_RSO = PLANS / "CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531.json"
MESH_GATE = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "workbenchName", "role", "source", "gate", "status", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def output(name, wb, role, source, gate, status, note, units="", formula=""):
    return {
        "rowType": "output",
        "name": name,
        "workbenchName": wb,
        "role": role,
        "source": source,
        "gate": gate,
        "status": status,
        "units": units,
        "formula": formula,
        "note": note,
    }


def constraint(name, wb, source, gate, status, note, lower="", upper=""):
    return {
        "rowType": "constraint",
        "name": name,
        "workbenchName": wb,
        "role": "optimizer_constraint",
        "source": source,
        "gate": gate,
        "status": status,
        "lower": lower,
        "upper": upper,
        "note": note,
    }


def main():
    status = read_json(STATUS)
    first_cfd = read_json(FIRST_CFD)
    doe = read_json(DOE_RSO)
    mesh_gate = read_json(MESH_GATE)

    source_project = status.get("sourceProject") or first_cfd.get("sourceProject", "")
    operating = first_cfd.get("operatingPoint") or {}
    diameter_m = operating.get("diameterM", 0.381)
    prop_rpm = operating.get("propRpm", 1520)
    advance_speed = operating.get("advanceSpeedMS", 12.96376)
    required_wall = status.get("requiredWallName") or first_cfd.get("requiredWallName", "gearcase_wall")
    required_object = status.get("requiredObjectPath") or first_cfd.get("requiredObjectPath", "|02_solid|gearcase_final")

    output_parameters = [
        output(
            "prop_only_thrust_N",
            "O01_PROP_THRUST_N",
            "primary_response",
            "Fluent force report on rotating propeller walls only",
            "installed_load_accounting",
            "required",
            "Axial force on prop walls; excludes stationary gearcase_wall.",
            "N",
        ),
        output(
            "prop_only_torque_Nm",
            "O02_PROP_TORQUE_NM",
            "primary_response",
            "Fluent moment report about shaft axis on rotating propeller walls only",
            "installed_load_accounting",
            "required",
            "Shaft torque/moment on prop walls; excludes stationary gearcase_wall.",
            "N m",
        ),
        output(
            "KT",
            "O03_KT_PROP_ONLY",
            "derived_response",
            "postprocess from O01_PROP_THRUST_N",
            "signed_coefficient_gate",
            "required",
            "Use the prop-only thrust coefficient for DOE/RSO ranking.",
            "",
            "T / (rho * n^2 * D^4)",
        ),
        output(
            "KQ",
            "O04_KQ_PROP_ONLY",
            "derived_response",
            "postprocess from O02_PROP_TORQUE_NM",
            "signed_coefficient_gate",
            "required",
            "Use the prop-only torque coefficient; do not mix with 10*KQ plotting convention.",
            "",
            "Q / (rho * n^2 * D^5)",
        ),
        output(
            "eta0",
            "O05_ETA0_PROP_ONLY",
            "objective_candidate",
            "postprocess from KT and KQ",
            "physical_validity_gate",
            "required",
            "Candidate objective after convergence and physical-validity gates pass.",
            "",
            "V_A * T / (2*pi*n*Q)",
        ),
        output(
            "gearcase_wall_axial_force_N",
            "O06_GEARCASE_AXIAL_N",
            "installed_load_response",
            f"Fluent force report on stationary {required_wall}",
            "installed_load_accounting",
            "required",
            "Report installed appendage/fairing force separately from prop-only coefficients.",
            "N",
        ),
        output(
            "installed_total_axial_force_N",
            "O07_INSTALLED_TOTAL_AXIAL_N",
            "installed_load_response",
            "sum of prop-only axial force and gearcase_wall axial force with consistent sign convention",
            "installed_load_accounting",
            "required",
            "Installed-system axial metric; not a substitute for prop-only KT/KQ/eta.",
            "N",
        ),
        output(
            "mass_imbalance_percent",
            "O08_MASS_IMBALANCE_PCT",
            "quality_response",
            "Fluent inlet/outlet/farfield mass balance",
            "convergence_quality_gate",
            "required",
            "Hard optimization filter; stale or imbalanced rows must not enter RSO.",
            "%",
        ),
        output(
            "load_monitor_flatness_percent",
            "O09_LOAD_FLATNESS_PCT",
            "quality_response",
            "last monitor window for thrust and torque",
            "convergence_quality_gate",
            "required",
            "Reject rows whose thrust or torque monitor has not flattened.",
            "%",
        ),
        output(
            "prop_yplus_p95",
            "O10_PROP_YPLUS_P95",
            "mesh_quality_response",
            "Fluent wall y+ statistics on prop walls",
            "mesh_quality_gate",
            "required",
            "Track wall treatment quality for prop walls at every design point.",
            "",
        ),
        output(
            "gearcase_yplus_p95",
            "O11_GEARCASE_YPLUS_P95",
            "mesh_quality_response",
            f"Fluent wall y+ statistics on {required_wall}",
            "mesh_quality_gate",
            "required",
            "Track wall treatment quality for the stationary fairing separately.",
            "",
        ),
        output(
            "min_pressure_or_cavitation_margin",
            "O12_MIN_PRESSURE_MARGIN",
            "screening_response",
            "Fluent pressure field postprocess",
            "cavitation_screening_gate",
            "advisory_first_branch",
            "Record for screening; do not use as a hard cavitation claim until cavitation model/validation exists.",
            "Pa",
        ),
    ]

    constraints = [
        constraint(
            "eta0_physical_upper_bound",
            "C01_ETA0_LE_1",
            "O05_ETA0_PROP_ONLY",
            "physical_validity_gate",
            "hard_fail",
            "Open-water efficiency above 1.0 is physically impossible and indicates reporting, convergence, or setup failure.",
            0,
            1.0,
        ),
        constraint(
            "positive_prop_torque",
            "C02_KQ_POSITIVE",
            "O04_KQ_PROP_ONLY",
            "signed_coefficient_gate",
            "hard_fail",
            "KQ must have the accepted sign convention after signed postprocessing.",
            0,
            "",
        ),
        constraint(
            "mass_balance_limit",
            "C03_MASS_IMBALANCE_MAX",
            "O08_MASS_IMBALANCE_PCT",
            "convergence_quality_gate",
            "hard_fail",
            "Rows with poor mass conservation are not valid optimizer samples.",
            0,
            0.5,
        ),
        constraint(
            "load_flatness_limit",
            "C04_LOAD_FLATNESS_MAX",
            "O09_LOAD_FLATNESS_PCT",
            "convergence_quality_gate",
            "hard_fail",
            "Thrust and torque must be flat before coefficients are accepted.",
            0,
            2.0,
        ),
        constraint(
            "gearcase_excluded_from_prop_reports",
            "C05_GEARCASE_EXCLUDED",
            required_wall,
            "installed_load_accounting",
            "hard_fail",
            "gearcase_wall must be absent from prop-only coefficient and shaft-torque surface lists.",
            "true",
            "true",
        ),
    ]

    objective_policy = {
        "primaryObjectiveAfterBaseline": "maximize O05_ETA0_PROP_ONLY",
        "firstBaselineObjective": "none; establish a converged reference before optimization",
        "requiredConstraints": [item["workbenchName"] for item in constraints],
        "doNotOptimizeUntil": [
            "manual_caeses_save",
            "geometry_shape_gate",
            "domain_load_accounting_gate",
            "installed_act_no_solve_gate",
            "mesh_fluent_preflight_gate",
            "single_converged_baseline_gate",
        ],
        "doeReleaseFrom": "CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531",
    }

    report_files = [
        {
            "name": "prop_load_history.csv",
            "contains": "O01_PROP_THRUST_N, O02_PROP_TORQUE_NM, O03_KT_PROP_ONLY, O04_KQ_PROP_ONLY, O05_ETA0_PROP_ONLY",
            "requiredFreshness": "newer than current designPoint.wbdp or run summary",
        },
        {
            "name": "gearcase_load_history.csv",
            "contains": "O06_GEARCASE_AXIAL_N, O07_INSTALLED_TOTAL_AXIAL_N",
            "requiredFreshness": "newer than current designPoint.wbdp or run summary",
        },
        {
            "name": "quality_history.csv",
            "contains": "O08_MASS_IMBALANCE_PCT, O09_LOAD_FLATNESS_PCT, O10_PROP_YPLUS_P95, O11_GEARCASE_YPLUS_P95",
            "requiredFreshness": "newer than current designPoint.wbdp or run summary",
        },
    ]

    gates = [
        {
            "name": "manual_caeses_save",
            "status": status.get("nextGate", "manual_caeses_save"),
            "note": "Current CAESES file must be freshly saved with gearcase_final before reports can be trusted.",
        },
        {
            "name": "mesh_fluent_preflight",
            "status": mesh_gate.get("status", ""),
            "note": "Wrappers must reject ungated geometry before mesh/Fluent.",
        },
        {
            "name": "first_cfd",
            "status": first_cfd.get("status", ""),
            "note": "First CFD must produce converged, physically possible reports before optimizer release.",
        },
        {
            "name": "doe_rso",
            "status": doe.get("status", ""),
            "note": "DOE/RSO remains blocked until geometry, ACT, mesh, MRF, and reporting gates pass.",
        },
    ]

    rows = []
    for item in output_parameters:
        rows.append(item)
    for item in constraints:
        rows.append(item)
    for item in gates:
        rows.append(
            {
                "rowType": "release_gate",
                "name": item["name"],
                "workbenchName": "",
                "role": "required_before_output_trust",
                "source": "",
                "gate": item["name"],
                "status": item["status"],
                "note": item["note"],
            }
        )

    report = {
        "status": "CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_READY_BLOCKED_BY_GEOMETRY_GATE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "operatingPoint": operating,
        "diameterM": diameter_m,
        "propRpm": prop_rpm,
        "advanceSpeedMS": advance_speed,
        "outputParameters": output_parameters,
        "constraints": constraints,
        "objectivePolicy": objective_policy,
        "reportFiles": report_files,
        "releaseGates": gates,
        "readyForWorkbenchOutputs": False,
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": (
            "Use Fluent Report Definitions / force and moment monitors to produce prop-only thrust/torque histories, "
            "derive KT/KQ/eta from those prop-only values, and carry gearcase_wall as a separate installed-load response. "
            "DesignXplorer/RSO should only see rows that pass mass balance, monitor flatness, wall-label separation, and physical-efficiency gates."
        ),
        "references": [
            {
                "name": "PyFluent force monitors",
                "url": "https://fluent.docs.pyansys.com/version/stable/api/solver/tui/solve/monitors/force/force_contents.html",
                "note": "Fluent exposes force and moment monitors, including coefficient and moment monitor setup.",
            },
            {
                "name": "Fluent Report Definitions",
                "url": "https://storage.ansys.com/mbu-assets/exombu/fluent/SolMonitor/Using%20Report%20Definitions%20for%20Solution%20Monitoring%20in%20Fluent.pdf",
                "note": "Report Definitions compute and write force, moment, surface, volume, flux, and expression quantities.",
            },
            {
                "name": "Ansys Design Exploration",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/wb2_help/wb2h_desexplore.html",
                "note": "DesignXplorer uses parameters, DOE, optimization methods, and response surfaces under Workbench.",
            },
        ],
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Output Objective Contract - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Source",
        "",
        f"- Source project: `{source_project}`",
        f"- Required object: `{required_object}`",
        f"- Required stationary wall: `{required_wall}`",
        f"- Operating point: `{operating.get('name', '')}`; `{prop_rpm}` rpm, `{advance_speed}` m/s, `D={diameter_m}` m",
        "",
        "## Workbench Output Parameters",
        "",
        "| Name | Workbench | Role | Source | Gate |",
        "|---|---|---|---|---|",
    ]
    for item in output_parameters:
        lines.append(
            f"| `{item['name']}` | `{item['workbenchName']}` | `{item['role']}` | `{item['source']}` | `{item['gate']}` |"
        )

    lines += [
        "",
        "## Optimizer Constraints",
        "",
        "| Constraint | Workbench | Source | Bounds | Status |",
        "|---|---|---|---|---|",
    ]
    for item in constraints:
        bounds = f"{item.get('lower', '')} .. {item.get('upper', '')}"
        lines.append(f"| `{item['name']}` | `{item['workbenchName']}` | `{item['source']}` | `{bounds}` | `{item['status']}` |")

    lines += [
        "",
        "## Objective Policy",
        "",
        f"- First baseline: `{objective_policy['firstBaselineObjective']}`",
        f"- Primary optimizer objective after baseline: `{objective_policy['primaryObjectiveAfterBaseline']}`",
        "- Required constraints: `" + "`, `".join(objective_policy["requiredConstraints"]) + "`",
        "",
        "## Report Files",
        "",
    ]
    for item in report_files:
        lines.append(f"- `{item['name']}`: {item['contains']}; freshness `{item['requiredFreshness']}`.")

    lines += [
        "",
        "## Release Gates",
        "",
    ]
    for item in gates:
        lines.append(f"- `{item['name']}`: `{item['status']}` - {item['note']}")

    lines += [
        "",
        "## Industry-Standard Sanity Check",
        "",
        report["industryDecision"],
        "",
        "## References",
        "",
    ]
    for ref in report["references"]:
        lines.append(f"- `{ref['name']}`: {ref['url']} - {ref['note']}")

    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch Output Objective Contract"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + f"A current-branch Fluent/Workbench output-objective contract was generated at `{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + "It defines Workbench-safe output names O01-O12, hard constraints C01-C05, prop-only KT/KQ/eta derivation, separated gearcase_wall installed-load reporting, and report-file freshness rules before DesignXplorer, optiSLang, or RSO release.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
