import argparse
import importlib.util
import json
import re
from datetime import datetime
from pathlib import Path


def load_mesh_tool(repo_root):
    tool_path = repo_root / "tools" / "run-pyturbogrid-yplus-mesh.py"
    spec = importlib.util.spec_from_file_location("run_pyturbogrid_yplus_mesh", tool_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(path):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"_read_error": repr(exc)}


def number(value):
    if value is None:
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", str(value))
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def compact(value, limit=96):
    if value is None:
        return ""
    text = str(value)
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def requested_from_summary(summary):
    target = summary.get("target_yplus")
    use_absolute = any(
        summary.get(key) is not None
        for key in (
            "hub_vertex_distance_cm",
            "shroud_vertex_distance_cm",
            "blade_vertex_distance_cm",
            "tip_vertex_distance_cm",
        )
    )
    return {
        "use_absolute_vertex_distance": use_absolute,
        "hub_yplus": summary.get("hub_yplus", target),
        "shroud_yplus": summary.get("shroud_yplus", target),
        "blade_yplus": summary.get("blade_yplus", target),
        "tip_yplus": summary.get("tip_yplus", target),
        "hub_vertex_distance_cm": summary.get("hub_vertex_distance_cm"),
        "shroud_vertex_distance_cm": summary.get("shroud_vertex_distance_cm"),
        "blade_vertex_distance_cm": summary.get("blade_vertex_distance_cm"),
        "tip_vertex_distance_cm": summary.get("tip_vertex_distance_cm"),
        "le_cutoff_edge_split_factor": summary.get("le_cutoff_edge_split_factor"),
        "te_cutoff_edge_split_factor": summary.get("te_cutoff_edge_split_factor"),
        "shroud_tip_end_ratio": summary.get("shroud_tip_end_ratio"),
        "shroud_tip_elements": summary.get("shroud_tip_elements"),
        "le_shroud_tip_elements": summary.get("le_shroud_tip_elements"),
        "te_shroud_tip_elements": summary.get("te_shroud_tip_elements"),
        "blade_end_ratio": summary.get("blade_end_ratio"),
        "ogrid_expansion_rate": summary.get("ogrid_expansion_rate"),
        "edge_bl_element_count": summary.get("edge_bl_element_count"),
        "edge_bl_method": summary.get("edge_bl_method"),
        "edge_first_element_yplus": summary.get("edge_first_element_yplus"),
        "edge_first_element_offset": summary.get("edge_first_element_offset"),
        "vertex_offset_specification_mode": summary.get("vertex_offset_specification_mode"),
        "reynolds_number": summary.get("reynolds_number"),
    }


def mesh_quality(summary):
    stats = summary.get("mesh_statistics") or {}
    all_stats = stats.get("ALL") or {}
    skew = all_stats.get("Skewness") or {}
    ortho = all_stats.get("Minimum Face Angle") or all_stats.get("Orthogonality") or {}
    volume = all_stats.get("Element Volume Ratio") or {}
    return {
        "skewness_max": skew.get("Maximum"),
        "minimum_face_angle": ortho.get("Minimum"),
        "bad_volume_percent": volume.get("Percent Bad"),
    }


def effective_snapshot(effective):
    mesh = effective.get("mesh_data") or {}
    blades = effective.get("blade_mesh_data") or {}
    edges = effective.get("edge_split_control") or {}
    blade_out = {}
    for name, values in blades.items():
        blade_out[name] = {
            "blade_vertex_yplus": values.get("Blade Vertex YPlus"),
            "blade_vertex_distance": values.get("Blade Vertex Distance"),
            "le_shroud_tip_elements": values.get("Number Of Leading Edge Shroud Tip Elements"),
            "te_shroud_tip_elements": values.get("Number Of Trailing Edge Shroud Tip Elements"),
            "blade_end_ratio": values.get("Blade End Ratio"),
            "ogrid_expansion_rate": values.get("OGrid Mesh Expansion Rate"),
        }
    edge_out = {}
    for name, values in edges.items():
        edge_out[name] = {
            "automatic": values.get("Automatic"),
            "boundary_layer_specification_method": values.get("Boundary Layer Specification Method"),
            "target_first_element_yplus": values.get("Target First Element YPlus"),
            "actual_first_element_yplus": values.get("Actual First Element YPlus"),
            "target_first_element_offset": values.get("Target First Element Offset"),
            "actual_first_element_offset": values.get("Actual First Element Offset"),
            "target_bl_element_count": values.get("Target BL Element Count"),
        }
    return {
        "mesh": {
            "atm_constant_first_element_offset": mesh.get("ATM Constant First Element Offset"),
            "vertex_offset_specification_mode": mesh.get("Vertex Offset Specification Mode"),
            "reynolds_number": mesh.get("Reynolds Number"),
            "boundary_layer_specification_method": mesh.get("Boundary Layer Specification Method"),
            "boundary_layer_specification_mode": mesh.get("Boundary Layer Specification Mode"),
            "hub_vertex_yplus": mesh.get("Hub Vertex YPlus"),
            "shroud_vertex_yplus": mesh.get("Shroud Vertex YPlus"),
            "hub_tip_vertex_yplus": mesh.get("Hub Tip Vertex YPlus"),
            "shroud_tip_vertex_yplus": mesh.get("Shroud Tip Vertex YPlus"),
            "hub_vertex_distance": mesh.get("Hub Vertex Distance"),
            "shroud_vertex_distance": mesh.get("Shroud Vertex Distance"),
            "hub_tip_vertex_distance": mesh.get("Hub Tip Vertex Distance"),
            "shroud_tip_vertex_distance": mesh.get("Shroud Tip Vertex Distance"),
            "te_cutoff_edge_split_factor": mesh.get("TE Cutoff Edge Split Factor"),
            "shroud_tip_end_ratio": mesh.get("Shroud Tip End Ratio"),
            "number_of_shroud_tip_elements": mesh.get("Number Of Shroud Tip Elements"),
        },
        "blades": blade_out,
        "edge_split_controls": edge_out,
    }


def classify(warnings, snapshot):
    status = []
    if warnings:
        status.append("unstuck_requested_controls")

    mesh = snapshot["mesh"]
    yplus_values = [
        number(mesh.get("hub_vertex_yplus")),
        number(mesh.get("shroud_vertex_yplus")),
        number(mesh.get("hub_tip_vertex_yplus")),
        number(mesh.get("shroud_tip_vertex_yplus")),
    ]
    for blade in snapshot["blades"].values():
        yplus_values.append(number(blade.get("blade_vertex_yplus")))
    yplus_values = [value for value in yplus_values if value is not None]
    if yplus_values and min(yplus_values) < 30:
        status.append("ke_wall_function_low_first_layer")
    if not status:
        status.append("settings_persisted")
    return status


def audit_run(run_dir, mesh_tool):
    state_path = run_dir / "pytg_yplus_mesh_state.tst"
    summary_path = run_dir / "pyturbogrid_yplus_summary.json"
    summary = read_json(summary_path)
    effective = mesh_tool.parse_state_sections(str(state_path)) if state_path.exists() else {
        "mesh_data": {},
        "blade_mesh_data": {},
        "edge_split_control": {},
    }

    requested = requested_from_summary(summary)
    checker_summary = {}
    if summary and "_read_error" not in summary:
        mesh_tool.add_effective_setting_warnings(checker_summary, requested, effective)
    warnings = checker_summary.get("config_warnings") or []
    snapshot = effective_snapshot(effective)
    status = classify(warnings, snapshot) if state_path.exists() else ["missing_state_file"]

    return {
        "run": run_dir.name,
        "path": str(run_dir),
        "state_file": str(state_path) if state_path.exists() else None,
        "summary_file": str(summary_path) if summary_path.exists() else None,
        "requested": requested,
        "effective": snapshot,
        "quality": mesh_quality(summary),
        "config_warnings": warnings,
        "status": status,
    }


def write_markdown(audit, path):
    rows = []
    for run in audit["runs"]:
        mesh = run["effective"]["mesh"]
        blades = run["effective"]["blades"]
        blade_y = ", ".join(
            f"{name}:{compact(values.get('blade_vertex_yplus'), 18)}"
            for name, values in blades.items()
        )
        edge_methods = ", ".join(
            f"{name}:{compact(values.get('boundary_layer_specification_method'), 18)}"
            for name, values in run["effective"]["edge_split_controls"].items()
        )
        rows.append(
            "| {run} | {status} | {mode} | {hub} | {shroud} | {tip} | {blade} | {edge} | {te} | {warns} |".format(
                run=run["run"],
                status=", ".join(run["status"]),
                mode=compact(mesh.get("vertex_offset_specification_mode"), 18),
                hub=compact(mesh.get("hub_vertex_yplus"), 18),
                shroud=compact(mesh.get("shroud_vertex_yplus"), 18),
                tip=compact(mesh.get("shroud_tip_vertex_yplus"), 18),
                blade=compact(blade_y, 42),
                edge=compact(edge_methods, 42),
                te=compact(mesh.get("te_cutoff_edge_split_factor"), 18),
                warns=len(run["config_warnings"]),
            )
        )

    text = [
        "# TurboGrid Mesh Run Audit",
        "",
        f"Generated: {audit['generated_at_local']}",
        "",
        "This report re-parses saved TurboGrid `.tst` files and compares requested mesh controls against effective persisted controls. Use it before spending another CFX solve.",
        "",
        "| Run | Status | Vertex mode | Hub yplus | Shroud yplus | Shroud-tip yplus | Blade yplus | Edge BL method | TE cutoff | Warnings |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        *rows,
        "",
        "Key interpretation:",
        "",
        "- `unstuck_requested_controls` means at least one requested mesh input did not persist in the saved `.tst`.",
        "- `ke_wall_function_low_first_layer` means at least one effective first-layer yplus proxy is below 30, so the mesh is suspect for high-Re k-epsilon screening.",
        "- `settings_persisted` means this audit did not find a requested/effective mismatch; solver validity still needs CSE wall, conservation, and scalar gates.",
        "",
    ]
    path.write_text("\n".join(text), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="turbogrid_mesh_runs")
    parser.add_argument("--out", default="plans/CODEX_TT_650_67MM_TURBOGRID_MESH_AUDIT_latest.json")
    parser.add_argument("--markdown", default="plans/CODEX_TT_650_67MM_TURBOGRID_MESH_AUDIT_latest.md")
    args = parser.parse_args()

    repo_root = Path.cwd()
    mesh_tool = load_mesh_tool(repo_root)
    root = repo_root / args.root
    run_dirs = sorted(
        {path.parent for path in root.rglob("pytg_yplus_mesh_state.tst")}
        | {path.parent for path in root.rglob("pyturbogrid_yplus_summary.json")},
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    audit = {
        "generated_at_local": datetime.now().isoformat(timespec="seconds"),
        "root": str(root),
        "runs": [audit_run(run_dir, mesh_tool) for run_dir in run_dirs],
    }

    out_path = repo_root / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")

    md_path = repo_root / args.markdown
    md_path.parent.mkdir(parents=True, exist_ok=True)
    write_markdown(audit, md_path)

    print(f"Wrote {out_path}")
    print(f"Wrote {md_path}")
    print(f"Audited {len(audit['runs'])} run(s)")


if __name__ == "__main__":
    main()
