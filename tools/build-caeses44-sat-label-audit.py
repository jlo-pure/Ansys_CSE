#!/usr/bin/env python3
"""Build the CAESES 4.4 SAT wall-label handoff audit."""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(r"C:\AI_projects\Ansys_CSE")
SAT_PATH = ROOT / "caeses_runs" / "caeses44_propeller_15x23p_regen_base_20260527_015824" / "propeller_final.sat"
SURFACE_RUN = ROOT / "pyfluent_step_runs" / "caeses44_15x23p_sat_fluent_surface_label_probe_20260527_0215"
COLOR_SIZING_RUN = ROOT / "pyfluent_step_runs" / "caeses44_15x23p_sat_fluent_color_label_sizing_probe_20260527_0220"
OUT_STEM = ROOT / "plans" / "CAESES44_15X23P_SAT_WALL_LABEL_AUDIT_20260527"


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"_missing": True, "_path": str(path)}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object in {path}")
    return data


def sat_color_counts(path: Path) -> dict[str, int]:
    counts: dict[str, int] = {}
    pattern = re.compile(
        r"rgb_color-st-attrib.*?\$(\d+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+#"
    )
    if not path.exists():
        return counts
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        match = pattern.search(line)
        if not match:
            continue
        rgb = tuple(round(float(match.group(index)) * 255) for index in (2, 3, 4))
        key = f"{rgb[0]}.{rgb[1]}.{rgb[2]}"
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def transcript_text(run_dir: Path) -> str:
    parts = []
    for path in sorted(run_dir.glob("fluent-*.trn")):
        parts.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def transcript_lines_with(text: str, patterns: list[str]) -> list[str]:
    rows = []
    for line in text.splitlines():
        if any(pattern in line for pattern in patterns):
            rows.append(line.strip())
    return rows


def nested_strings(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        rows: list[str] = []
        for item in value.values():
            rows.extend(nested_strings(item))
        return rows
    if isinstance(value, list):
        rows = []
        for item in value:
            rows.extend(nested_strings(item))
        return rows
    return [str(value)]


def task_args(summary: dict[str, Any], task_name: str) -> dict[str, Any]:
    task = summary.get("taskEvidence", {}).get(task_name, {})
    args = task.get("Arguments")
    if isinstance(args, dict):
        return args
    state = task.get("getState")
    if isinstance(state, dict) and isinstance(state.get("Arguments"), dict):
        return state["Arguments"]
    return {}


def main() -> int:
    surface_summary = load_json(SURFACE_RUN / "openprop_pyfluent_step_summary.json")
    color_sizing_summary = load_json(COLOR_SIZING_RUN / "openprop_pyfluent_step_summary.json")
    surface_transcript = transcript_text(SURFACE_RUN)
    color_sizing_transcript = transcript_text(COLOR_SIZING_RUN)

    color_counts = sat_color_counts(SAT_PATH)
    processed_color_names = sorted(set(re.findall(r"processing named selection '([^']+)'", surface_transcript)))
    removed_color_names = sorted(set(re.findall(r"removed named collections:\s+(.*)", surface_transcript)))
    original_zones = task_args(surface_summary, "Generate the Surface Mesh").get("OriginalZones", [])
    if not isinstance(original_zones, list):
        original_zones = [str(original_zones)]

    sizing_error = ""
    for step in color_sizing_summary.get("steps", []):
        if step.get("name") == "surface_mesh_execute" and not step.get("ok"):
            sizing_error = str(step.get("error", ""))
            break
    label_audit = color_sizing_summary.get("labelAudit", {})
    label_hits = label_audit.get("labelHits", {}) if isinstance(label_audit, dict) else {}
    all_labels_observed = bool(label_audit.get("allLabelsObservedInGeometryTasks")) if isinstance(label_audit, dict) else False

    surface_warnings = task_args(surface_summary, "Generate the Surface Mesh")
    generated_surface_warnings = surface_summary.get("taskEvidence", {}).get("Generate the Surface Mesh", {}).get("Warnings") or []
    transcript_quality_lines = transcript_lines_with(
        surface_transcript,
        [
            "folded/self-intersecting",
            "Smoothing resolved self-intersections",
            "maximum skewness",
            "non-positive areas",
            "Mesh check failed",
            "Grid check failed",
        ],
    )

    direct_sat_import_passed = bool(surface_summary.get("importSuccess") and surface_summary.get("surfaceMeshSuccess"))
    color_collections_detected = len(processed_color_names) > 0
    color_collections_removed = "removed named collections" in surface_transcript
    generic_zone_only = set(original_zones) <= {"solid", "propeller_final-solid"} and len(original_zones) <= 2
    color_labels_invalid_for_sizing = "does not evaluate to valid zone" in sizing_error
    label_gate_pass = bool(
        direct_sat_import_passed
        and color_collections_detected
        and not color_collections_removed
        and not generic_zone_only
        and all_labels_observed
        and not color_labels_invalid_for_sizing
    )

    diagnostics = {
        "auditGeneratedUtc": datetime.now(timezone.utc).isoformat(),
        "satPath": str(SAT_PATH),
        "surfaceRun": str(SURFACE_RUN),
        "colorSizingRun": str(COLOR_SIZING_RUN),
        "directSatImportPassed": direct_sat_import_passed,
        "surfaceMeshSuccess": bool(surface_summary.get("surfaceMeshSuccess")),
        "surfaceMeshWarnings": generated_surface_warnings,
        "satColorAttributeCounts": color_counts,
        "processedColorNamedSelections": processed_color_names,
        "colorCollectionsRemoved": color_collections_removed,
        "removedColorCollectionLines": removed_color_names,
        "surfaceOriginalZones": original_zones,
        "genericZoneOnly": generic_zone_only,
        "colorLabelSizingProbeSuccess": bool(color_sizing_summary.get("success")),
        "colorLabelsObservedInGeometryTasks": all_labels_observed,
        "colorLabelHits": label_hits,
        "colorLabelSizingError": sizing_error,
        "colorLabelsInvalidForSizing": color_labels_invalid_for_sizing,
        "meshQualityTranscriptEvidence": transcript_quality_lines,
        "readyForMrfSmoke": False,
        "readyForDoeRso": False,
        "caesesSatWallLabelAuditPass": label_gate_pass,
        "recommendedNextStep": "create_custom_named_caeses_colors_or_separate_exported_wall_objects_then_repeat_fluent_surface_label_probe",
        "industryStandardDecision": (
            "The geometry can regenerate and import, but CFD boundary identity is not preserved. "
            "Do not run MRF, sliding mesh, DOE, or RSO until blade and hub wall labels survive into a mesh-readable path."
        ),
        "referenceNotes": [
            "CAESES BRep documentation says custom color names transfer as identifiers to external CAE tools.",
            "CAESES batch documentation says individual geometry objects or scopes can be exported from an FSC script.",
        ],
    }

    rows = [
        {
            "gate": "caeses_sat_color_source",
            "status": "PASS" if bool(color_counts) else "FAIL",
            "evidence": ", ".join(f"{name}={count}" for name, count in color_counts.items()) or "No SAT color attributes found.",
            "decision": "The source SAT has RGB color metadata, but it is generic color naming, not explicit blade/hub identifiers.",
        },
        {
            "gate": "fluent_sat_surface_import",
            "status": "PASS" if direct_sat_import_passed else "FAIL",
            "evidence": f"import={surface_summary.get('importSuccess')}, surfaceMesh={surface_summary.get('surfaceMeshSuccess')}",
            "decision": "The SAT is mesh-readable as a prop-only surface import.",
        },
        {
            "gate": "color_named_selection_preservation",
            "status": "FAIL" if color_collections_removed else "PASS",
            "evidence": "; ".join(processed_color_names) or "No color named selections processed.",
            "decision": "Fluent CAD conversion processed the color collections, then removed them before meshing.",
        },
        {
            "gate": "mesh_zone_identity",
            "status": "FAIL" if generic_zone_only else "PASS",
            "evidence": ", ".join(original_zones) or "No OriginalZones recorded.",
            "decision": "The surface mesh exposes generic solid zones only, not blade/hub wall partitions.",
        },
        {
            "gate": "color_label_sizing_scope",
            "status": "FAIL" if color_labels_invalid_for_sizing else "PASS",
            "evidence": sizing_error or "No sizing error.",
            "decision": "The RGB color collection names are not valid zones/labels for Fluent local sizing or boundary-layer scoping.",
        },
        {
            "gate": "surface_mesh_quality",
            "status": "FAIL" if transcript_quality_lines else "PASS",
            "evidence": " | ".join(transcript_quality_lines[:4]) or "No quality warnings found.",
            "decision": "The prop-only SAT surface import is not a final CFD geometry gate because meshing repaired folded/self-intersecting faces.",
        },
        {
            "gate": "industry_standard_handoff",
            "status": "FAIL" if not label_gate_pass else "PASS",
            "evidence": diagnostics["industryStandardDecision"],
            "decision": diagnostics["recommendedNextStep"],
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
        "# CAESES 4.4 15x23p SAT Wall-Label Audit",
        "",
        f"Generated UTC: {diagnostics['auditGeneratedUtc']}",
        "",
        "## Verdict",
        "",
        "The target CAESES SAT is mesh-readable in Fluent Meshing, but the direct SAT route fails the wall-label gate. Fluent processes the CAESES RGB color collections during CAD conversion, removes them before meshing, and exposes only generic solid zones. The color names also fail as local-sizing face labels.",
        "",
        "## Key Diagnostics",
        "",
        f"- caesesSatWallLabelAuditPass: `{diagnostics['caesesSatWallLabelAuditPass']}`",
        f"- directSatImportPassed: `{diagnostics['directSatImportPassed']}`",
        f"- surfaceMeshSuccess: `{diagnostics['surfaceMeshSuccess']}`",
        f"- colorCollectionsRemoved: `{diagnostics['colorCollectionsRemoved']}`",
        f"- surfaceOriginalZones: `{', '.join(original_zones)}`",
        f"- colorLabelsInvalidForSizing: `{diagnostics['colorLabelsInvalidForSizing']}`",
        f"- readyForMrfSmoke: `{diagnostics['readyForMrfSmoke']}`",
        f"- recommendedNextStep: `{diagnostics['recommendedNextStep']}`",
        "",
        "## SAT Color Attributes",
        "",
        "| RGB name | Face attributes |",
        "| --- | ---: |",
    ]
    for name, count in color_counts.items():
        md_lines.append(f"| {name} | {count} |")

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
            "This is a hard pre-CFD gate. A propeller CFD setup needs stable blade and hub wall identity before force reports, boundary-layer controls, MRF/sliding-mesh setup, DOE, or RSO are meaningful. Generic RGB color collections and one broad solid wall are not enough.",
            "",
            "The repair should happen at the geometry source or native geometry transfer step: create custom-named CAESES colors such as `prop_blade_01_wall`, `prop_blade_02_wall`, `prop_blade_03_wall`, and `prop_hub_wall`, or export separate blade/hub wall objects/scopes that Fluent/Workbench can preserve as mesh-readable zones.",
            "",
            "## Source Artifacts",
            "",
            f"- SAT: `{SAT_PATH}`",
            f"- Surface import summary: `{SURFACE_RUN / 'openprop_pyfluent_step_summary.json'}`",
            f"- Color-label sizing summary: `{COLOR_SIZING_RUN / 'openprop_pyfluent_step_summary.json'}`",
        ]
    )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(json.dumps(diagnostics, indent=2))
    return 0 if diagnostics["caesesSatWallLabelAuditPass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
