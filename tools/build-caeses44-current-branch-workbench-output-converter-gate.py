import csv
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
EXTRACTION_GATE = PLANS / "CAESES44_CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_20260531.json"
CONVERTER = REPO_ROOT / "tools" / "convert-caeses44-current-branch-mrf-to-workbench-outputs.py"
WRAPPER = REPO_ROOT / "tools" / "invoke-caeses44-current-branch-workbench-output-converter.ps1"
PREVIEW_DIR = PLANS / "CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_PREVIEW_20260531"
PREVIEW_JSON = PREVIEW_DIR / "workbench_outputs.json"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_20260531"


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
    extraction = read_json(EXTRACTION_GATE)
    preview = read_json(PREVIEW_JSON)
    preview_row = preview.get("row") or {}
    wrapper_text = WRAPPER.read_text(encoding="utf-8") if WRAPPER.exists() else ""
    converter_text = CONVERTER.read_text(encoding="utf-8") if CONVERTER.exists() else ""

    wrapper_checks = {
        "wrapperExists": WRAPPER.exists(),
        "converterExists": CONVERTER.exists(),
        "requiresExistingMrfSummaryWhenProvided": "MRF summary not found" in wrapper_text,
        "supportsRejectedPreviewRows": "AllowRejected" in wrapper_text,
        "blocksRejectedRowsByDefault": 'rowStatus -ne "accepted"' in wrapper_text,
        "returnsWorkbenchImportReadiness": "ReadyForWorkbenchImport" in wrapper_text,
        "returnsDoeRsoReadiness": "ReadyForDoeRso" in wrapper_text,
        "converterWritesWorkbenchOutputs": "workbench_outputs.csv" in converter_text and "workbench_outputs.json" in converter_text,
        "converterRejectsUnphysicalEta": "eta0 > 1.0 or eta0 <= 0.0" in converter_text,
        "converterKeepsGearcaseSeparate": "gearcase_excluded" in converter_text,
    }

    hard_stops = [
        {
            "name": "missing_mrf_summary",
            "status": "hard_stop",
            "condition": "No MRF summary path is provided for a release run, or the supplied path does not exist.",
            "effect": "Wrapper cannot release Workbench import unless the converter emits rowStatus=accepted.",
        },
        {
            "name": "rejected_output_row",
            "status": "hard_stop",
            "condition": "workbench_outputs.json row.rowStatus is rejected and -AllowRejected is not set.",
            "effect": "Stop before DesignXplorer, optiSLang, or RSO sees the row.",
        },
        {
            "name": "gearcase_wall_contamination",
            "status": "hard_stop",
            "condition": "gearcase_wall is absent or included in prop-only KT/KQ/eta or shaft torque surfaces.",
            "effect": "Reject output row and keep installed-load accounting separate.",
        },
        {
            "name": "unphysical_or_unsettled_solution",
            "status": "hard_stop",
            "condition": "eta0 > 1, KQ <= 0, mass imbalance > 0.5%, load flatness > 2%, or y+ evidence missing.",
            "effect": "Reject output row as invalid CFD evidence.",
        },
    ]

    output_files = [
        "workbench_outputs.csv",
        "workbench_outputs.json",
        "prop_load_history.csv",
        "gearcase_load_history.csv",
        "quality_history.csv",
    ]

    rows = []
    for name, value in wrapper_checks.items():
        rows.append(
            {
                "rowType": "wrapper_check",
                "name": name,
                "status": "pass" if value else "fail",
                "evidence": str(WRAPPER if name.startswith("wrapper") or "Rows" in name or "Readiness" in name else CONVERTER),
            }
        )
    for item in hard_stops:
        rows.append(
            {
                "rowType": "hard_stop",
                "name": item["name"],
                "status": item["status"],
                "condition": item["condition"],
                "effect": item["effect"],
            }
        )
    for item in output_files:
        rows.append(
            {
                "rowType": "output_file",
                "name": item,
                "status": "required",
                "evidence": str(PREVIEW_DIR / item),
            }
        )

    report = {
        "status": "CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_READY_BLOCKED_BY_REJECTED_PREVIEW_ROW",
        "date": "2026-05-31",
        "sourceProject": status.get("sourceProject", ""),
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "wrapperPath": str(WRAPPER),
        "converterPath": str(CONVERTER),
        "outputExtractionGate": str(EXTRACTION_GATE),
        "previewOutputDir": str(PREVIEW_DIR),
        "previewStatus": preview.get("status"),
        "previewRowStatus": preview_row.get("rowStatus"),
        "previewRejectReason": preview_row.get("rowRejectReason"),
        "previewCommand": (
            str(WRAPPER)
            + " -DesignPointId DP_PENDING_CONVERGED_MRF -OutputDir "
            + str(PREVIEW_DIR)
            + " -AllowRejected -PassThru"
        ),
        "releaseCommandTemplate": (
            str(WRAPPER)
            + " -MrfSummary <converged_openprop_pyfluent_mrf_summary.json> "
            + "-DesignPointId <workbench_design_point_id> "
            + "-OutputDir <workbench_output_row_dir> -PassThru"
        ),
        "wrapperChecks": wrapper_checks,
        "hardStops": hard_stops,
        "outputFiles": output_files,
        "readyForWorkbenchImport": False,
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": (
            "Treat Workbench output import as a release gate, not a formatting step: only accepted, converged, "
            "physically possible, separated-load rows may enter DesignXplorer/optiSLang/RSO."
        ),
        "references": extraction.get("references") or [],
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Workbench Output Converter Gate - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Source",
        "",
        f"- Source project: `{report['sourceProject']}`",
        f"- Current branch status: `{report['currentBranchStatus']}`",
        f"- Current source evidence fresh: `{report['currentSourceEvidenceFresh']}`",
        f"- Wrapper: `{WRAPPER}`",
        f"- Converter: `{CONVERTER}`",
        f"- Preview output: `{PREVIEW_DIR}`",
        f"- Preview row: `{report['previewRowStatus']}` - {report['previewRejectReason']}",
        "",
        "## Commands",
        "",
        f"- Preview: `{report['previewCommand']}`",
        f"- Release: `{report['releaseCommandTemplate']}`",
        "",
        "## Wrapper Checks",
        "",
        "| Check | Result |",
        "|---|---|",
    ]
    for name, value in wrapper_checks.items():
        lines.append(f"| `{name}` | `{'PASS' if value else 'FAIL'}` |")

    lines += [
        "",
        "## Hard Stops",
        "",
        "| Name | Condition | Effect |",
        "|---|---|---|",
    ]
    for item in hard_stops:
        lines.append(f"| `{item['name']}` | {item['condition']} | {item['effect']} |")

    lines += [
        "",
        "## Output Files",
        "",
    ]
    for item in output_files:
        lines.append(f"- `{item}`")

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
        marker = "## 2026-05-31 - Current Branch Workbench Output Converter Gate"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + f"A guarded Workbench-output conversion wrapper was staged at `{WRAPPER}`, with the gate documented in `{OUT_STEM.with_suffix('.md')}`. "
                + "The wrapper runs the Fluent MRF summary converter, writes Workbench/RSO output rows and load-history CSVs, and blocks by default if the row is rejected. "
                + "Preview mode uses `-AllowRejected` only to document the current blocked state while waiting for the saved CAESES gearcase and first converged MRF run.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
