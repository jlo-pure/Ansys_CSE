import csv
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
CONTRACT = PLANS / "CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.json"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_20260531"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    status = read_json(STATUS)
    contract = read_json(CONTRACT)

    source_project = status.get("sourceProject") or contract.get("sourceProject", "")
    required_object = status.get("requiredObjectPath") or contract.get("requiredObjectPath", "|02_solid|gearcase_final")
    required_wall = status.get("requiredWallName") or contract.get("requiredWallName", "gearcase_wall")
    outputs = contract.get("outputParameters") or []
    constraints = contract.get("constraints") or []
    expected_outputs = [row.get("workbenchName", "") for row in outputs if row.get("workbenchName")]
    expected_constraints = [row.get("workbenchName", "") for row in constraints if row.get("workbenchName")]

    report_files = [
        {
            "name": "workbench_outputs.csv",
            "purpose": "Flat DesignXplorer/RSO import row containing O01-O12, C01-C05, row status, and rejection reason.",
            "freshness": "newer than the accepted Fluent MRF summary and current design point evidence",
        },
        {
            "name": "workbench_outputs.json",
            "purpose": "Auditable companion to the CSV row with source paths, timestamps, formulas, and gate decisions.",
            "freshness": "same timestamp as workbench_outputs.csv",
        },
        {
            "name": "prop_load_history.csv",
            "purpose": "Time/iteration history for prop-only thrust, torque, KT, KQ, and eta0.",
            "freshness": "from the converged MRF run used for the Workbench row",
        },
        {
            "name": "gearcase_load_history.csv",
            "purpose": "Time/iteration history for stationary gearcase_wall axial force and installed total axial force.",
            "freshness": "from the same converged MRF run as prop_load_history.csv",
        },
        {
            "name": "quality_history.csv",
            "purpose": "Mass imbalance, load flatness, y+, and pressure/cavitation screening history.",
            "freshness": "from the same converged MRF run as the accepted Workbench row",
        },
    ]

    reject_rules = [
        {
            "name": "missing_converged_mrf_summary",
            "condition": "no accepted converged MRF summary",
            "rowRejectReason": "missing converged MRF summary",
            "note": "Do not create Workbench/RSO output rows from mesh setup, transient startup, or dry-run evidence.",
        },
        {
            "name": "stale_mrf_summary",
            "condition": "MRF summary older than source .fdb, design point, or mesh/run evidence",
            "rowRejectReason": "stale MRF summary",
            "note": "Prevents older CFD rows from being attached to a newer CAESES geometry state.",
        },
        {
            "name": "stale_current_source",
            "condition": "currentSourceEvidenceFresh is false",
            "rowRejectReason": "current CAESES source evidence is not fresh",
            "note": "The active branch still requires a real manual save and post-save probe before solver release.",
        },
        {
            "name": "missing_or_merged_gearcase_wall",
            "condition": "gearcase_wall missing or gearcase_wall merged into prop-only surfaces",
            "rowRejectReason": "gearcase_wall merged with prop report surfaces",
            "note": "Prop-only KT/KQ/eta and shaft torque must exclude the stationary installed fairing.",
        },
        {
            "name": "unphysical_efficiency",
            "condition": "eta0 > 1.0 or eta0 <= 0.0",
            "rowRejectReason": "eta0 > 1.0 or eta0 <= 0.0",
            "note": "Open-water efficiency outside physical bounds indicates convergence, sign, or reporting failure.",
        },
        {
            "name": "nonpositive_torque",
            "condition": "KQ <= 0",
            "rowRejectReason": "KQ <= 0",
            "note": "Reject rows before RSO if the accepted torque sign convention is not positive.",
        },
        {
            "name": "mass_balance_fail",
            "condition": "mass imbalance > 0.5%",
            "rowRejectReason": "mass imbalance > 0.5%",
            "note": "Optimization rows must conserve mass tightly enough to be comparable.",
        },
        {
            "name": "load_monitor_unsettled",
            "condition": "load flatness > 2%",
            "rowRejectReason": "load flatness > 2%",
            "note": "Do not accept startup-transient force or moment values as steady MRF outputs.",
        },
        {
            "name": "missing_load_separation",
            "condition": "prop-only and gearcase installed loads are not reported separately",
            "rowRejectReason": "missing prop-only and gearcase load separation",
            "note": "Installed-system axial force is allowed, but it cannot replace prop-only coefficients.",
        },
        {
            "name": "missing_wall_quality_metrics",
            "condition": "missing prop_yplus_p95 or gearcase_yplus_p95",
            "rowRejectReason": "missing y+ metrics",
            "note": "Every accepted CFD design point must retain wall-quality evidence.",
        },
    ]

    row_schema = [
        {
            "rowType": "schema",
            "name": "designPointId",
            "workbenchName": "",
            "status": "required",
            "source": "Workbench/CAESES design point identifier",
            "note": "Stable key for joining geometry, mesh, solver, and optimizer artifacts.",
        },
        {
            "rowType": "schema",
            "name": "sourceMrfSummary",
            "workbenchName": "",
            "status": "required",
            "source": "converged PyFluent MRF summary JSON",
            "note": "Path to the exact MRF run used to produce O01-O12 and C01-C05.",
        },
        {
            "rowType": "schema",
            "name": "sourceFdbLastWriteUtc",
            "workbenchName": "",
            "status": "required",
            "source": "active CAESES .fdb timestamp",
            "note": "Freshness guard against stale geometry-to-CFD row pairing.",
        },
    ]
    for item in outputs:
        row_schema.append(
            {
                "rowType": "schema",
                "name": item.get("workbenchName", ""),
                "workbenchName": item.get("workbenchName", ""),
                "status": "required",
                "source": item.get("source", ""),
                "note": item.get("note", ""),
            }
        )
    for item in constraints:
        row_schema.append(
            {
                "rowType": "schema",
                "name": item.get("workbenchName", ""),
                "workbenchName": item.get("workbenchName", ""),
                "status": "required",
                "source": item.get("source", ""),
                "note": item.get("note", ""),
            }
        )
    row_schema.extend(
        [
            {
                "rowType": "schema",
                "name": "rowStatus",
                "workbenchName": "",
                "status": "required",
                "source": "output extraction gate",
                "note": "accepted or rejected.",
            },
            {
                "rowType": "schema",
                "name": "rowRejectReason",
                "workbenchName": "",
                "status": "required",
                "source": "first hard-fail reject rule",
                "note": "Non-empty whenever rowStatus is rejected.",
            },
        ]
    )

    rows = []
    rows.extend(row_schema)
    for rule in reject_rules:
        rows.append(
            {
                "rowType": "reject_rule",
                "name": rule["name"],
                "status": "hard_fail",
                "condition": rule["condition"],
                "note": rule["note"],
            }
        )
    for item in report_files:
        rows.append(
            {
                "rowType": "report_file",
                "name": item["name"],
                "status": "required",
                "source": item["purpose"],
                "note": item["freshness"],
            }
        )

    report = {
        "status": "CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_READY_BLOCKED_MISSING_CONVERGED_MRF",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "outputObjectiveContract": str(CONTRACT),
        "expectedWorkbenchOutputs": expected_outputs,
        "expectedConstraints": expected_constraints,
        "workbenchOutputRowSchema": row_schema,
        "rejectRules": reject_rules,
        "reportFiles": report_files,
        "passStatusWhenSatisfied": "CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_PASS_READY_FOR_WORKBENCH_OUTPUT_IMPORT",
        "readyForWorkbenchOutputs": False,
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": (
            "Fail closed between Fluent and Workbench: only a fresh, converged MRF summary with prop-only force/moment reports, "
            "separate gearcase_wall installed-load reports, mass-balance/load-flatness proof, y+ evidence, and physical KT/KQ/eta "
            "may populate DesignXplorer, optiSLang, or RSO rows."
        ),
        "references": contract.get("references") or [],
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Output Extraction Gate - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Source",
        "",
        f"- Source project: `{source_project}`",
        f"- Current branch status: `{report['currentBranchStatus']}`",
        f"- Current source evidence fresh: `{report['currentSourceEvidenceFresh']}`",
        f"- Required object: `{required_object}`",
        f"- Required stationary wall: `{required_wall}`",
        f"- Output contract: `{CONTRACT}`",
        "",
        "## Workbench Output Row Schema",
        "",
        "| Field | Workbench | Status | Source |",
        "|---|---|---|---|",
    ]
    for row in row_schema:
        lines.append(
            f"| `{row['name']}` | `{row.get('workbenchName', '')}` | `{row['status']}` | {row.get('source', '')} |"
        )

    lines += [
        "",
        "## Reject Rules",
        "",
        "| Rule | Condition | Rejection |",
        "|---|---|---|",
    ]
    for rule in reject_rules:
        lines.append(f"| `{rule['name']}` | `{rule['condition']}` | `{rule['rowRejectReason']}` |")

    lines += [
        "",
        "## Report Files",
        "",
    ]
    for item in report_files:
        lines.append(f"- `{item['name']}`: {item['purpose']} Freshness: {item['freshness']}.")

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
        lines.append(f"- `{ref.get('name', '')}`: {ref.get('url', '')} - {ref.get('note', '')}")

    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch Output Extraction Gate"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + f"A current-branch Fluent-to-Workbench output extraction gate was generated at `{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + "It converts the output/objective contract into a fail-closed Workbench row schema for O01-O12 and C01-C05, rejects stale/unconverged/unphysical rows, and blocks DesignXplorer, optiSLang, or RSO import until a fresh converged MRF summary proves separated `gearcase_wall` load accounting.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
