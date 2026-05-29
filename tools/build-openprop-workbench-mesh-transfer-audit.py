#!/usr/bin/env python3
"""Build an audit report for the OpenProp Workbench DSCO-to-mesh transfer gate."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(r"C:\AI_projects\Ansys_CSE")
GEOMETRY_ONLY_SUMMARY = ROOT / "workbench_runs" / "openprop_wb_geometry_namedselection_dsco_20260526_1954" / "openprop_step_geometry_summary.json"
MESH_TRANSFER_SUMMARY = ROOT / "workbench_runs" / "openprop_wb_mesh_transfer_dsco_20260526_2010" / "openprop_wb_mesh_transfer_summary.json"
MESH_TRANSFER_SAVEPART_SUMMARY = ROOT / "workbench_runs" / "openprop_wb_mesh_transfer_dsco_savepart_20260526_2032" / "openprop_wb_mesh_transfer_summary.json"
NATIVE_NS_AUDIT = ROOT / "plans" / "OPENPROP_OP0057_NATIVE_NAMED_SELECTION_AUDIT_20260527.json"
OUT_STEM = ROOT / "plans" / "OPENPROP_OP0057_WORKBENCH_MESH_TRANSFER_AUDIT_20260527"


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"_missing": True, "_path": str(path)}
    with path.open("r", encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path}")
    return data


def nested_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def geometry_named_selection_import_enabled(summary: dict[str, Any]) -> bool:
    for row in summary.get("geometryProperties") or []:
        props = str(row.get("properties") or "")
        attrs = row.get("interestingAttributes") or {}
        if "GeometryImportNamedSelections': True" in props or nested_bool(attrs.get("GeometryImportNamedSelections")):
            return True
    return False


def save_part_enabled(summary: dict[str, Any]) -> bool:
    for row in summary.get("geometryImportPropertyResults") or []:
        for setting in row.get("settings") or []:
            if setting.get("name") == "GeometryImportSavePartFile" and nested_bool(setting.get("new")):
                return True
    return False


def mesh_attach_error(summary: dict[str, Any]) -> bool:
    tail = "\n".join(str(item) for item in summary.get("eventTail") or [])
    return "Unable to attach geometry" in tail or "Unable to attach to geometry file" in tail


def main() -> int:
    geometry_only = load_json(GEOMETRY_ONLY_SUMMARY)
    mesh_transfer = load_json(MESH_TRANSFER_SUMMARY)
    mesh_transfer_savepart = load_json(MESH_TRANSFER_SAVEPART_SUMMARY)
    native_ns = load_json(NATIVE_NS_AUDIT)

    geometry_only_passed = (
        geometry_only.get("importSuccess") is True
        and geometry_only.get("updateSuccess") is True
        and geometry_only.get("geometryGatePassed") is True
    )
    geometry_named_enabled = geometry_named_selection_import_enabled(geometry_only)
    native_ns_passed = bool((native_ns.get("diagnostics") or {}).get("nativeNamedSelectionAuditPass"))

    mesh_system_created = bool(mesh_transfer.get("systemCreated"))
    mesh_component_present = bool(mesh_transfer.get("meshComponentPresent"))
    mesh_update_passed = bool(mesh_transfer.get("meshUpdateSuccess"))
    mesh_files_created = int(mesh_transfer.get("meshFileCount") or 0)
    mesh_attach_failed = mesh_attach_error(mesh_transfer)

    savepart_mesh_system_created = bool(mesh_transfer_savepart.get("systemCreated"))
    savepart_enabled = save_part_enabled(mesh_transfer_savepart)
    savepart_mesh_update_passed = bool(mesh_transfer_savepart.get("meshUpdateSuccess"))
    savepart_mesh_attach_failed = mesh_attach_error(mesh_transfer_savepart)

    diagnostics = {
        "auditGeneratedUtc": datetime.now(timezone.utc).isoformat(),
        "workbenchMeshTransferAuditPass": bool(
            native_ns_passed
            and geometry_only_passed
            and geometry_named_enabled
            and mesh_system_created
            and mesh_component_present
            and not mesh_update_passed
            and mesh_attach_failed
            and savepart_enabled
            and not savepart_mesh_update_passed
            and savepart_mesh_attach_failed
        ),
        "nativeNamedSelectionAuditPassed": native_ns_passed,
        "workbenchGeometryDscoImportPassed": geometry_only_passed,
        "geometryImportNamedSelectionsEnabled": geometry_named_enabled,
        "meshFluidFlowSystemCreated": mesh_system_created,
        "meshComponentPresent": mesh_component_present,
        "meshUpdatePassed": mesh_update_passed,
        "meshAttachFailed": mesh_attach_failed,
        "meshFileCount": mesh_files_created,
        "savePartRetrySystemCreated": savepart_mesh_system_created,
        "savePartFileEnabled": savepart_enabled,
        "savePartRetryMeshUpdatePassed": savepart_mesh_update_passed,
        "savePartRetryAttachFailed": savepart_mesh_attach_failed,
        "directDscoToWorkbenchMeshRejected": bool(mesh_attach_failed and savepart_mesh_attach_failed),
        "readyForMrfSmoke": False,
        "readyForDoeRso": False,
        "recommendedNextStep": "full360_named_wall_partition_geometry_or_non_dsco_native_export",
        "industryStandardDecision": (
            "Preserve CFD boundary identity through a mesh-readable Ansys-native geometry path or explicit wall partitions; "
            "do not use DSCO as the downstream Meshing/Fluent handoff when the Mesh cell cannot attach it."
        ),
        "sourceArtifacts": {
            "geometryOnlySummary": str(GEOMETRY_ONLY_SUMMARY),
            "meshTransferSummary": str(MESH_TRANSFER_SUMMARY),
            "meshTransferSavePartSummary": str(MESH_TRANSFER_SAVEPART_SUMMARY),
            "nativeNamedSelectionAudit": str(NATIVE_NS_AUDIT),
        },
    }

    rows = [
        {
            "gate": "native_named_selection_source",
            "status": "PASS" if native_ns_passed else "FAIL",
            "evidence": "PyAnsys/Discovery creates and DSCO-reopens all target face named selections.",
            "decision": "Use this as source evidence only; downstream mesh transfer still needs a passing gate.",
        },
        {
            "gate": "workbench_geometry_dsco_import",
            "status": "PASS" if geometry_only_passed else "FAIL",
            "evidence": f"import={geometry_only.get('importSuccess')}, update={geometry_only.get('updateSuccess')}, geometryGate={geometry_only.get('geometryGatePassed')}",
            "decision": "Workbench Geometry can import/update the DSCO.",
        },
        {
            "gate": "workbench_geometry_named_selection_option",
            "status": "PASS" if geometry_named_enabled else "FAIL",
            "evidence": f"GeometryImportNamedSelections={geometry_named_enabled}",
            "decision": "Workbench import is configured to transfer named selections.",
        },
        {
            "gate": "fluid_flow_mesh_transfer",
            "status": "FAIL" if not mesh_update_passed else "PASS",
            "evidence": f"systemCreated={mesh_system_created}, meshPresent={mesh_component_present}, meshUpdate={mesh_update_passed}, attachFailed={mesh_attach_failed}",
            "decision": "Direct DSCO-to-Workbench Mesh is rejected because the Mesh cell cannot attach the geometry.",
        },
        {
            "gate": "save_part_retry",
            "status": "FAIL" if not savepart_mesh_update_passed else "PASS",
            "evidence": f"GeometryImportSavePartFile={savepart_enabled}, meshUpdate={savepart_mesh_update_passed}, attachFailed={savepart_mesh_attach_failed}",
            "decision": "Forcing GeometryImportSavePartFile does not repair the Mesh attach failure.",
        },
        {
            "gate": "industry_standard_next_step",
            "status": "PASS",
            "evidence": "CFD solve and DOE/RSO remain blocked until named wall identity survives a mesh-readable geometry handoff.",
            "decision": "Proceed with explicit full-360 wall partitioning or a non-DSCO Ansys-native geometry export that Mesh can attach.",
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
        "# OpenProp OP0057 Workbench Mesh Transfer Audit",
        "",
        f"Generated UTC: {diagnostics['auditGeneratedUtc']}",
        "",
        "## Verdict",
        "",
        "Workbench can import and update the native DSCO in a Geometry cell with named-selection import enabled, but the downstream Fluid Flow (Fluent) Mesh cell cannot attach that DSCO geometry. Repeating the transfer with `GeometryImportSavePartFile=True` still fails with the same attach error. The DSCO route is therefore useful as a native named-selection proof and geometry project artifact, but not as the meshing handoff.",
        "",
        "## Key Diagnostics",
        "",
        f"- workbenchMeshTransferAuditPass: `{diagnostics['workbenchMeshTransferAuditPass']}`",
        f"- workbenchGeometryDscoImportPassed: `{geometry_only_passed}`",
        f"- geometryImportNamedSelectionsEnabled: `{geometry_named_enabled}`",
        f"- meshFluidFlowSystemCreated: `{mesh_system_created}`",
        f"- meshComponentPresent: `{mesh_component_present}`",
        f"- meshUpdatePassed: `{mesh_update_passed}`",
        f"- meshAttachFailed: `{mesh_attach_failed}`",
        f"- savePartFileEnabled: `{savepart_enabled}`",
        f"- savePartRetryMeshUpdatePassed: `{savepart_mesh_update_passed}`",
        f"- recommendedNextStep: `{diagnostics['recommendedNextStep']}`",
        "",
        "## Gate Results",
        "",
        "| Gate | Status | Evidence | Decision |",
        "| --- | --- | --- | --- |",
    ]
    for row in rows:
        evidence = str(row["evidence"]).replace("|", "\\|")
        decision = str(row["decision"]).replace("|", "\\|")
        md_lines.append(f"| {row['gate']} | {row['status']} | {evidence} | {decision} |")

    md_lines.extend(
        [
            "",
            "## Industry-Standard Check",
            "",
            "The boundary identity required for propeller CFD must survive into the mesh/solver setup before force reports, MRF/sliding-mesh checks, DOE, or RSO are meaningful. A Geometry-only DSCO import is not sufficient. The next defensible branch is either explicit wall partitioning in a mesh-readable full-360 geometry or a non-DSCO native Ansys export that the Mesh cell can attach while preserving named selections.",
            "",
            "## Source Artifacts",
            "",
            f"- Geometry-only Workbench summary: `{GEOMETRY_ONLY_SUMMARY}`",
            f"- Baseline mesh-transfer summary: `{MESH_TRANSFER_SUMMARY}`",
            f"- Save-part mesh-transfer summary: `{MESH_TRANSFER_SAVEPART_SUMMARY}`",
            f"- Native named-selection audit: `{NATIVE_NS_AUDIT}`",
        ]
    )

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json.dumps(diagnostics, indent=2))
    return 0 if diagnostics["workbenchMeshTransferAuditPass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
