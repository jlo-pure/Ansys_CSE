import csv
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLAN_STEM = "CAESES44_15X23P_STEP_LABEL_AUDIT_20260527"
STEP_RUN = ROOT / "pyfluent_step_runs" / "caeses44_15x23p_step_fluent_label_probe_20260527_0242"
ZONE_METRICS = STEP_RUN / "op_0057_surface_mesh_workflow_files" / "caeses_step_taskobject3_zone_metrics.json"
ZONE_SIZING_RUN = ROOT / "pyfluent_step_runs" / "caeses44_15x23p_step_zone_sizing_probe_20260527_0950"
FULLNAME_SIZING_RUN = ROOT / "pyfluent_step_runs" / "caeses44_15x23p_step_fullname_label_sizing_probe_20260527_0955"
COLOR_SIZING_RUN = ROOT / "pyfluent_step_runs" / "caeses44_15x23p_step_namedcolor_label_probe_20260527_0245"
STEP_EXPORT_RUN = ROOT / "caeses_runs" / "caeses44_15x23p_step_export_syntax_probe_20260527_024022"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def task_args(summary, task_name):
    return (
        (summary.get("taskEvidence") or {})
        .get(task_name, {})
        .get("Arguments")
        or {}
    )


def first_error(summary):
    for step in summary.get("steps") or []:
        if not step.get("ok"):
            return step.get("error") or step.get("trace") or ""
    return summary.get("fatalError") or ""


def bool_status(value):
    return "PASS" if value else "FAIL"


def write_csv(path, rows):
    columns = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    with path.open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    step_summary = load_json(STEP_RUN / "openprop_pyfluent_step_summary.json")
    zone_metrics = load_json(ZONE_METRICS)
    zone_sizing = load_json(ZONE_SIZING_RUN / "openprop_pyfluent_step_summary.json")
    fullname_sizing = load_json(FULLNAME_SIZING_RUN / "openprop_pyfluent_step_summary.json")
    color_sizing = load_json(COLOR_SIZING_RUN / "openprop_pyfluent_step_summary.json")

    original_zones = task_args(step_summary, "Generate the Surface Mesh").get("OriginalZones") or []
    zone_rows = zone_metrics.get("rows") or []
    hub_rows = [row for row in zone_rows if row.get("classification") == "hub_like"]
    blade_rows = [row for row in zone_rows if row.get("classification") == "blade_or_mixed_prop_like"]
    post_mesh_partition_ok = bool(hub_rows and blade_rows)
    zone_sizing_error = first_error(zone_sizing)
    fullname_sizing_error = first_error(fullname_sizing)
    color_sizing_error = first_error(color_sizing)
    scoped_sizing_ok = not any(
        "does not evaluate to valid zone" in text
        for text in (zone_sizing_error, fullname_sizing_error, color_sizing_error)
    )

    rows = [
        {
            "gate": "caeses_step_export",
            "status": "PASS" if (STEP_EXPORT_RUN / "caeses_15x23p_final_exportStep.step").exists() else "CHECK",
            "evidence": "exportStep command produced a 15x23p STEP from the CAESES 4.4 file.",
            "decision": "STEP is the cleaner geometry handoff than SAT for this target.",
        },
        {
            "gate": "fluent_step_import_surface_mesh",
            "status": bool_status(step_summary.get("importSuccess") and step_summary.get("surfaceMeshSuccess")),
            "evidence": f"import={step_summary.get('importSuccess')}; surfaceMesh={step_summary.get('surfaceMeshSuccess')}; originalZones={original_zones}",
            "decision": "Direct Fluent Meshing can import and surface-mesh the CAESES STEP.",
        },
        {
            "gate": "post_mesh_wall_identity",
            "status": bool_status(post_mesh_partition_ok),
            "evidence": "; ".join(
                f"{row.get('name')}={row.get('classification')}, rMax={row.get('radiusMaxM'):.6f} m, faces={row.get('faceCount')}"
                for row in zone_rows
            ),
            "decision": "The resulting Fluent surface mesh has a hub-like wall and a blade/mixed-prop wall.",
        },
        {
            "gate": "pre_surface_scoped_sizing",
            "status": "FAIL" if not scoped_sizing_ok else "PASS",
            "evidence": "Original zone names, full HDF5 zone names, and injected STEP color names all failed Fluent local-sizing scope before surface mesh.",
            "decision": "Use global surface sizing for this direct STEP path, or create true Ansys named selections/groups before Fluent Meshing if scoped local sizing is mandatory.",
        },
        {
            "gate": "cfd_ready_geometry",
            "status": "FAIL",
            "evidence": "This is still a prop-solid geometry gate only; no enclosure, rotating fluid region, interfaces, or volume mesh has passed yet.",
            "decision": "Do not start DOE/RSO or solver optimization from this artifact until the open-water fluid-domain gate passes.",
        },
    ]

    audit = {
        "auditGeneratedUtc": datetime.now(timezone.utc).isoformat(),
        "stepRun": str(STEP_RUN),
        "stepExportRun": str(STEP_EXPORT_RUN),
        "zoneMetrics": str(ZONE_METRICS),
        "zoneSizingRun": str(ZONE_SIZING_RUN),
        "fullnameSizingRun": str(FULLNAME_SIZING_RUN),
        "colorSizingRun": str(COLOR_SIZING_RUN),
        "diagnostics": {
            "originalZones": original_zones,
            "postMeshPartitionOk": post_mesh_partition_ok,
            "scopedPreSurfaceSizingOk": scoped_sizing_ok,
            "hubRows": hub_rows,
            "bladeRows": blade_rows,
            "zoneSizingError": zone_sizing_error,
            "fullnameSizingError": fullname_sizing_error,
            "colorSizingError": color_sizing_error,
        },
        "rows": rows,
        "decision": (
            "CAESES STEP is the active geometry handoff candidate because it imports cleanly and preserves physical wall zones after surface meshing. "
            "It is not CFD/DOE-ready yet because direct Fluent local sizing cannot scope those zones before surface meshing and no open-water fluid-domain mesh has passed."
        ),
        "industryStandardCheck": (
            "For propeller CFD, the geometry handoff must retain boundary identity for blade/hub walls and support boundary-layer mesh controls before solver validation. "
            "This audit accepts the post-mesh wall identity but keeps the workflow gated until fluid domain, MRF/sliding setup, y-plus, force/torque, and mass-balance checks pass."
        ),
    }

    plans = ROOT / "plans"
    plans.mkdir(parents=True, exist_ok=True)
    json_path = plans / f"{PLAN_STEM}.json"
    csv_path = plans / f"{PLAN_STEM}.csv"
    md_path = plans / f"{PLAN_STEM}.md"
    json_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
    write_csv(csv_path, rows)

    md_lines = [
        "# CAESES 4.4 15x23p STEP Label Audit",
        "",
        audit["decision"],
        "",
        "## Gate Results",
        "",
        "| Gate | Status | Evidence | Decision |",
        "|---|---:|---|---|",
    ]
    for row in rows:
        md_lines.append(
            f"| {row['gate']} | {row['status']} | {row['evidence']} | {row['decision']} |"
        )
    md_lines.extend(
        [
            "",
            "## Zone Metrics",
            "",
            "| Zone | Class | Faces | Area m2 | rMax m | r95 m | rAreaWeighted m |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for row in zone_rows:
        md_lines.append(
            "| {name} | {classification} | {faces} | {area:.9f} | {rmax:.6f} | {r95:.6f} | {raw:.6f} |".format(
                name=row.get("name"),
                classification=row.get("classification"),
                faces=row.get("faceCount"),
                area=row.get("areaM2") or 0.0,
                rmax=row.get("radiusMaxM") or 0.0,
                r95=row.get("radiusP95M") or 0.0,
                raw=row.get("radiusAreaWeightedM") or 0.0,
            )
        )
    md_lines.extend(
        [
            "",
            "## Industry-Standard Check",
            "",
            audit["industryStandardCheck"],
            "",
            "## Recommended Next Step",
            "",
            "Build the open-water fluid domain around the CAESES STEP while preserving the two post-mesh wall zones; use global surface sizing first, then only re-introduce scoped local sizing if a Workbench/SpaceClaim/Geometry named-selection bridge can expose true pre-surface labels.",
        ]
    )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json.dumps({"md": str(md_path), "json": str(json_path), "csv": str(csv_path)}, indent=2))


if __name__ == "__main__":
    main()
