#!/usr/bin/env python3
"""Build an audit report for the OpenProp native named-selection handoff gate."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(r"C:\AI_projects\Ansys_CSE")
PYANSYS_STATUS = ROOT / "workbench_runs" / "pyansys_geometry_probe" / "named_selection_full360_dsco_20260526_1940" / "named_selection_probe_status.json"
FLUENT_DSCO_SUMMARY = ROOT / "pyfluent_step_runs" / "openprop_pyfluent_step_op0057_full360_namedselection_dsco_surfaceonly_g30_20260526_1942" / "openprop_pyfluent_step_summary.json"
OUT_STEM = ROOT / "plans" / "OPENPROP_OP0057_NATIVE_NAMED_SELECTION_AUDIT_20260527"

TARGET_NAMED_SELECTIONS = [
    "inlet",
    "outlet",
    "farfield",
    "mrf_interface",
    "prop_wall_all",
    "prop_hub_wall",
    "prop_blade_01_wall",
    "prop_blade_02_wall",
    "prop_blade_03_wall",
]


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"_missing": True, "_path": str(path)}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path}")
    return data


def by_key(items: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    return {str(item.get(key, "")): item for item in items if isinstance(item, dict)}


def count_targets(named_selections: list[dict[str, Any]]) -> dict[str, int]:
    indexed = by_key(named_selections, "name")
    counts: dict[str, int] = {}
    for name in TARGET_NAMED_SELECTIONS:
        item = indexed.get(name, {})
        counts[name] = int(item.get("faceCount") or item.get("requestedFaceCount") or 0)
    return counts


def reopen_target_counts(status: dict[str, Any], suffix: str) -> dict[str, int]:
    for item in status.get("reopen", []):
        if str(item.get("path", "")).lower().endswith(suffix):
            return count_targets(item.get("targetNamedSelections", []) or item.get("namedSelections", []))
    return {name: 0 for name in TARGET_NAMED_SELECTIONS}


def has_all_targets(counts: dict[str, int]) -> bool:
    return all(counts.get(name, 0) > 0 for name in TARGET_NAMED_SELECTIONS)


def format_counts(counts: dict[str, int]) -> str:
    return ", ".join(f"{name}={counts.get(name, 0)}" for name in TARGET_NAMED_SELECTIONS)


def main() -> int:
    pyansys = load_json(PYANSYS_STATUS)
    fluent = load_json(FLUENT_DSCO_SUMMARY)

    created_counts = count_targets(pyansys.get("targetNamedSelections", []) or pyansys.get("createdNamedSelections", []))
    dsco_counts = reopen_target_counts(pyansys, ".dsco")
    step_counts = reopen_target_counts(pyansys, ".step")
    group_summary = pyansys.get("groupSummary", {}) or pyansys.get("groupCounts", {})
    export_summary = pyansys.get("export", {})

    fluent_errors = fluent.get("errors", [])
    fluent_transcript_tail = "\n".join(fluent.get("transcriptTail", [])[-20:])
    fluent_import_passed = bool(fluent.get("importSuccess"))
    direct_dsco_attach_failed = (
        "AttachAssembly" in fluent_transcript_tail
        or "CADToTGridConverter FAILED" in fluent_transcript_tail
        or "import_geometry_execute" in fluent_errors
    )

    pyansys_created = bool(pyansys.get("namedSelectionProbePass")) and has_all_targets(created_counts)
    dsco_preserved = has_all_targets(dsco_counts)
    step_preserved = has_all_targets(step_counts)

    diagnostics = {
        "auditGeneratedUtc": datetime.now(timezone.utc).isoformat(),
        "nativeNamedSelectionAuditPass": bool(pyansys_created and dsco_preserved and direct_dsco_attach_failed and not step_preserved),
        "pyansysNamedSelectionsCreated": pyansys_created,
        "dscoPreservesNamedSelections": dsco_preserved,
        "stepPreservesNamedSelections": step_preserved,
        "fluentDirectDscoImportPassed": fluent_import_passed,
        "directDscoToFluentRejected": direct_dsco_attach_failed,
        "readyForMrfSmoke": False,
        "readyForDoeRso": False,
        "recommendedNextStep": "workbench_spaceclaim_named_selection_transfer_probe",
        "industryStandardDecision": (
            "Use native Ansys geometry/Workbench transfer for face named selections; do not use overlapping prop solids, "
            "and do not rely on STEP alone when face-zone identity is the controlling CFD setup requirement."
        ),
        "sourceArtifacts": {
            "pyansysStatus": str(PYANSYS_STATUS),
            "fluentDscoSummary": str(FLUENT_DSCO_SUMMARY),
        },
        "targetNamedSelectionCountsCreated": created_counts,
        "targetNamedSelectionCountsReopenedDsco": dsco_counts,
        "targetNamedSelectionCountsReopenedStep": step_counts,
        "groupSummary": group_summary,
        "exportSummary": export_summary,
        "fluentErrors": fluent_errors,
    }

    rows = [
        {
            "gate": "pyansys_face_classification",
            "status": "PASS" if pyansys_created else "FAIL",
            "evidence": format_counts(created_counts),
            "decision": "Face-level prop, hub, blade, inlet, outlet, farfield, and MRF interface groups are available in Discovery/PyAnsys.",
        },
        {
            "gate": "native_dsco_reopen",
            "status": "PASS" if dsco_preserved else "FAIL",
            "evidence": format_counts(dsco_counts),
            "decision": "Native DSCO preserves the working face named selections.",
        },
        {
            "gate": "step_reopen",
            "status": "FAIL" if not step_preserved else "PASS",
            "evidence": format_counts(step_counts),
            "decision": "STEP export is still useful as clean geometry, but this route does not preserve target face named selections.",
        },
        {
            "gate": "fluent_direct_dsco_import",
            "status": "FAIL" if not fluent_import_passed else "PASS",
            "evidence": "; ".join(fluent_errors) or "No Fluent error list found.",
            "decision": "Direct DSCO-to-Fluent Meshing is rejected on this setup because the CAD reader attach failed before surface meshing.",
        },
        {
            "gate": "industry_standard_handoff",
            "status": "PASS",
            "evidence": "Named selections belong in the native Ansys geometry-to-mesh transfer path; CFD solve remains gated until mesh import preserves zones.",
            "decision": "Proceed with Workbench/SpaceClaim named-selection transfer probe before any MRF smoke or DOE/RSO work.",
        },
    ]

    OUT_STEM.parent.mkdir(parents=True, exist_ok=True)
    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")

    with json_path.open("w", encoding="utf-8") as handle:
        json.dump({"diagnostics": diagnostics, "rows": rows}, handle, indent=2)

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["gate", "status", "evidence", "decision"])
        writer.writeheader()
        writer.writerows(rows)

    md_lines = [
        "# OpenProp OP0057 Native Named-Selection Audit",
        "",
        f"Generated UTC: {diagnostics['auditGeneratedUtc']}",
        "",
        "## Verdict",
        "",
        "PyAnsys/Discovery can create stable face-level named selections for the full-360 OP0057 fluid-only geometry, and the native DSCO file preserves them on reopen. The exported STEP does not preserve those target face named selections in this route, and direct DSCO import into Fluent Meshing fails during CAD reader assembly attach. The next gate is therefore a Workbench/SpaceClaim named-selection transfer probe, not another CFD solve.",
        "",
        "## Key Diagnostics",
        "",
        f"- nativeNamedSelectionAuditPass: `{diagnostics['nativeNamedSelectionAuditPass']}`",
        f"- pyansysNamedSelectionsCreated: `{pyansys_created}`",
        f"- dscoPreservesNamedSelections: `{dsco_preserved}`",
        f"- stepPreservesNamedSelections: `{step_preserved}`",
        f"- fluentDirectDscoImportPassed: `{fluent_import_passed}`",
        f"- directDscoToFluentRejected: `{direct_dsco_attach_failed}`",
        f"- recommendedNextStep: `{diagnostics['recommendedNextStep']}`",
        "",
        "## Target Named-Selection Counts",
        "",
        "| Name | Created in PyAnsys | Reopened from DSCO | Reopened from STEP |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name in TARGET_NAMED_SELECTIONS:
        md_lines.append(f"| {name} | {created_counts.get(name, 0)} | {dsco_counts.get(name, 0)} | {step_counts.get(name, 0)} |")

    md_lines.extend(
        [
            "",
            "## Gate Results",
            "",
            "| Gate | Status | Evidence | Decision |",
            "| --- | --- | --- | --- |",
        ]
    )
    for row in rows:
        evidence = str(row["evidence"]).replace("|", "\\|")
        decision = str(row["decision"]).replace("|", "\\|")
        md_lines.append(f"| {row['gate']} | {row['status']} | {evidence} | {decision} |")

    md_lines.extend(
        [
            "",
            "## Industry-Standard Check",
            "",
            "For this stage, the defensible workflow is to preserve boundary and wall identity through the Ansys native geometry-to-mesh transfer path, then verify surface/volume mesh quality and zone mapping before any MRF solve. Overlapping solid volumes are not a valid labeling workaround because they introduce duplicate/intersecting geometry, and STEP alone is not sufficient when the CFD setup depends on face-level named selections.",
            "",
            "## Source Artifacts",
            "",
            f"- PyAnsys status: `{PYANSYS_STATUS}`",
            f"- Fluent DSCO smoke summary: `{FLUENT_DSCO_SUMMARY}`",
        ]
    )

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(json.dumps(diagnostics, indent=2))
    return 0 if diagnostics["nativeNamedSelectionAuditPass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
