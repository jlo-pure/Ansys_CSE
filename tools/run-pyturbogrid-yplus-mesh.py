import argparse
import json
import os
import re
import shutil
import time
import traceback


def record(summary, name, fn):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "value": str(value)[:2000]})
        return value
    except Exception as exc:
        summary["steps"].append(
            {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        )
        summary["errors"].append(name)
        raise


def parse_state_sections(state_path):
    sections = {
        "mesh_data": {},
        "blade_mesh_data": {},
        "edge_split_control": {},
    }
    if not os.path.exists(state_path):
        return sections

    current_kind = None
    current_name = None
    in_mesh_data = False
    with open(state_path, "r", encoding="utf-8", errors="replace") as handle:
        for raw_line in handle:
            line = raw_line.rstrip("\r\n")
            stripped = line.strip()
            indent = len(line) - len(line.lstrip())
            if stripped == "MESH DATA:":
                in_mesh_data = True
                current_kind = "mesh_data"
                current_name = "MESH DATA"
                continue
            match = re.match(r"^BLADE MESH DATA:(.+)$", stripped)
            if match and not (in_mesh_data and indent > 0):
                match = None
            if match:
                current_kind = "blade_mesh_data"
                current_name = match.group(1).strip()
                sections[current_kind].setdefault(current_name, {})
                continue
            match = re.match(r"^EDGE SPLIT CONTROL:(.+)$", stripped)
            if match and not (in_mesh_data and indent > 0):
                match = None
            if match:
                current_kind = "edge_split_control"
                current_name = match.group(1).strip()
                sections[current_kind].setdefault(current_name, {})
                continue
            if stripped == "END":
                if in_mesh_data and current_kind in {"blade_mesh_data", "edge_split_control"} and indent > 0:
                    current_kind = "mesh_data"
                    current_name = "MESH DATA"
                elif in_mesh_data and current_kind == "mesh_data":
                    in_mesh_data = False
                    current_kind = None
                    current_name = None
                else:
                    current_kind = None
                    current_name = None
                continue
            if current_kind is None or "=" not in stripped:
                continue
            key, value = [part.strip() for part in stripped.split("=", 1)]
            if current_kind == "mesh_data":
                sections[current_kind][key] = value
            else:
                sections[current_kind][current_name][key] = value
    return sections


def add_effective_setting_warnings(summary, requested, effective):
    warnings = []
    mesh = effective.get("mesh_data", {})
    blades = effective.get("blade_mesh_data", {})
    edges = effective.get("edge_split_control", {})

    def fmt(value):
        if value is None:
            return None
        if isinstance(value, int):
            return str(value)
        if isinstance(value, float):
            return f"{value:.9g}"
        return str(value)

    def warn_if_not_contains(scope, key, requested_value, actual):
        expected = fmt(requested_value)
        if expected is None:
            return
        if expected not in (actual or ""):
            warnings.append(f"Requested {scope} {key} {expected}, effective state is {actual or '<missing>'}.")

    requested_mode = requested.get("vertex_offset_specification_mode")
    if requested_mode:
        warn_if_not_contains(
            "mesh",
            "Vertex Offset Specification Mode",
            requested_mode,
            mesh.get("Vertex Offset Specification Mode", ""),
        )

    if requested.get("use_absolute_vertex_distance"):
        mode = mesh.get("Vertex Offset Specification Mode", "")
        if mode and mode.lower() not in {"normalized", "absolute", "absolute distance"}:
            warnings.append(
                "Requested explicit vertex distances, but TurboGrid state still reports "
                f"Vertex Offset Specification Mode = {mode or '<missing>'}; compare requested "
                "and effective distances before solving."
            )
    else:
        for label, key, requested_value in [
            ("hub", "Hub Vertex YPlus", requested.get("hub_yplus")),
            ("shroud", "Shroud Vertex YPlus", requested.get("shroud_yplus")),
            ("hub_tip", "Hub Tip Vertex YPlus", requested.get("tip_yplus")),
            ("shroud_tip", "Shroud Tip Vertex YPlus", requested.get("tip_yplus")),
        ]:
            warn_if_not_contains(label, key, requested_value, mesh.get(key, ""))

    for label, key, requested_value in [
        ("hub", "Hub Vertex Distance", requested.get("hub_vertex_distance_cm")),
        ("shroud", "Shroud Vertex Distance", requested.get("shroud_vertex_distance_cm")),
        ("hub_tip", "Hub Tip Vertex Distance", requested.get("tip_vertex_distance_cm")),
        ("shroud_tip", "Shroud Tip Vertex Distance", requested.get("tip_vertex_distance_cm")),
    ]:
        if requested_value is None:
            continue
        actual = mesh.get(key, "")
        warn_if_not_contains(label, key, requested_value, actual)

    for label, key, requested_value in [
        ("mesh", "LE Cutoff Edge Split Factor", requested.get("le_cutoff_edge_split_factor")),
        ("mesh", "TE Cutoff Edge Split Factor", requested.get("te_cutoff_edge_split_factor")),
        ("mesh", "Shroud Tip End Ratio", requested.get("shroud_tip_end_ratio")),
        ("mesh", "Number Of Shroud Tip Elements", requested.get("shroud_tip_elements")),
        ("mesh", "Reynolds Number", requested.get("reynolds_number")),
    ]:
        warn_if_not_contains(label, key, requested_value, mesh.get(key, ""))

    blade_requested = requested.get("blade_vertex_distance_cm")
    if blade_requested is not None:
        for blade_name, blade_data in blades.items():
            warn_if_not_contains(
                blade_name,
                "Blade Vertex Distance",
                blade_requested,
                blade_data.get("Blade Vertex Distance", ""),
            )

    for key, requested_value in [
        ("Blade Vertex YPlus", requested.get("blade_yplus") if not requested.get("use_absolute_vertex_distance") else None),
        ("Number Of Leading Edge Shroud Tip Elements", requested.get("le_shroud_tip_elements")),
        ("Number Of Trailing Edge Shroud Tip Elements", requested.get("te_shroud_tip_elements")),
        ("Blade End Ratio", requested.get("blade_end_ratio")),
        ("OGrid Mesh Expansion Rate", requested.get("ogrid_expansion_rate")),
    ]:
        for blade_name, blade_data in blades.items():
            warn_if_not_contains(blade_name, key, requested_value, blade_data.get(key, ""))

    requested_edge_count = requested.get("edge_bl_element_count")
    if requested_edge_count is not None:
        for edge_name, edge_data in edges.items():
            actual = edge_data.get("Target BL Element Count", "")
            warn_if_not_contains(edge_name, "Target BL Element Count", requested_edge_count, actual)

    requested_edge_method = requested.get("edge_bl_method")
    if requested_edge_method:
        for edge_name, edge_data in edges.items():
            actual = edge_data.get("Boundary Layer Specification Method", "")
            warn_if_not_contains(edge_name, "Boundary Layer Specification Method", requested_edge_method, actual)

    requested_edge_yplus = requested.get("edge_first_element_yplus")
    if requested_edge_yplus is not None:
        for edge_name, edge_data in edges.items():
            actual = edge_data.get("Target First Element YPlus", "")
            warn_if_not_contains(edge_name, "Target First Element YPlus", requested_edge_yplus, actual)

    requested_edge_offset = requested.get("edge_first_element_offset")
    if requested_edge_offset is not None:
        for edge_name, edge_data in edges.items():
            actual = edge_data.get("Target First Element Offset", "")
            warn_if_not_contains(edge_name, "Target First Element Offset", requested_edge_offset, actual)

    summary["effective_settings"] = effective
    summary["config_warnings"] = warnings


def parse_state_sections_with_retry(state_path, attempts=60, delay_sec=0.5):
    parsed = None
    for _ in range(max(1, attempts)):
        parsed = parse_state_sections(state_path)
        if parsed.get("mesh_data") or parsed.get("blade_mesh_data") or parsed.get("edge_split_control"):
            return parsed
        time.sleep(delay_sec)
    return parsed or {"mesh_data": {}, "blade_mesh_data": {}, "edge_split_control": {}}


def main() -> int:
    from ansys.turbogrid.core import launch_turbogrid

    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--bg-dir", required=True)
    parser.add_argument("--cfxtg", required=True)
    parser.add_argument("--target-yplus", type=int, default=75)
    parser.add_argument("--hub-yplus", type=int, default=None)
    parser.add_argument("--shroud-yplus", type=int, default=None)
    parser.add_argument("--blade-yplus", type=int, default=None)
    parser.add_argument("--tip-yplus", type=int, default=None)
    parser.add_argument("--hub-vertex-distance-cm", type=float, default=None)
    parser.add_argument("--shroud-vertex-distance-cm", type=float, default=None)
    parser.add_argument("--blade-vertex-distance-cm", type=float, default=None)
    parser.add_argument("--tip-vertex-distance-cm", type=float, default=None)
    parser.add_argument("--blade-tip-first-element-factor", type=float, default=None)
    parser.add_argument("--global-size-factor", default="1.15")
    parser.add_argument("--boundary-layer-elements", type=int, default=5)
    parser.add_argument("--boundary-layer-expansion-rate", default="1.2")
    parser.add_argument("--edge-bl-element-count", type=int, default=21)
    parser.add_argument("--edge-bl-method", default=None)
    parser.add_argument("--edge-first-element-yplus", type=float, default=None)
    parser.add_argument("--edge-first-element-offset", type=float, default=None)
    parser.add_argument("--vertex-offset-specification-mode", default=None)
    parser.add_argument("--reynolds-number", type=float, default=None)
    parser.add_argument("--te-cutoff-edge-split-factor", type=float, default=None)
    parser.add_argument("--le-cutoff-edge-split-factor", type=float, default=None)
    parser.add_argument("--shroud-tip-end-ratio", type=float, default=None)
    parser.add_argument("--shroud-tip-elements", type=int, default=None)
    parser.add_argument("--le-shroud-tip-elements", type=int, default=None)
    parser.add_argument("--te-shroud-tip-elements", type=int, default=None)
    parser.add_argument("--blade-end-ratio", type=float, default=None)
    parser.add_argument("--ogrid-expansion-rate", type=float, default=None)
    parser.add_argument("--fail-on-unstuck-settings", action="store_true")
    parser.add_argument("--mesh-name", default="pytg_yplus_mesh.gtm")
    args = parser.parse_args()

    os.makedirs(args.run_dir, exist_ok=True)
    for name in ["BG.inf", "BG_hub.curve", "BG_shroud.curve", "BG_profile.curve", "Blade.bgd"]:
        shutil.copy2(os.path.join(args.bg_dir, name), os.path.join(args.run_dir, name))

    summary = {
        "run_dir": args.run_dir,
        "bg_dir": args.bg_dir,
        "target_yplus": args.target_yplus,
        "hub_yplus": args.hub_yplus if args.hub_yplus is not None else args.target_yplus,
        "shroud_yplus": args.shroud_yplus if args.shroud_yplus is not None else args.target_yplus,
        "blade_yplus": args.blade_yplus if args.blade_yplus is not None else args.target_yplus,
        "tip_yplus": args.tip_yplus if args.tip_yplus is not None else args.target_yplus,
        "hub_vertex_distance_cm": args.hub_vertex_distance_cm,
        "shroud_vertex_distance_cm": args.shroud_vertex_distance_cm,
        "blade_vertex_distance_cm": args.blade_vertex_distance_cm,
        "tip_vertex_distance_cm": args.tip_vertex_distance_cm,
        "blade_tip_first_element_factor": args.blade_tip_first_element_factor,
        "global_size_factor": args.global_size_factor,
        "boundary_layer_elements": args.boundary_layer_elements,
        "boundary_layer_expansion_rate": args.boundary_layer_expansion_rate,
        "edge_bl_element_count": args.edge_bl_element_count,
        "edge_bl_method": args.edge_bl_method,
        "edge_first_element_yplus": args.edge_first_element_yplus,
        "edge_first_element_offset": args.edge_first_element_offset,
        "vertex_offset_specification_mode": args.vertex_offset_specification_mode,
        "reynolds_number": args.reynolds_number,
        "te_cutoff_edge_split_factor": args.te_cutoff_edge_split_factor,
        "le_cutoff_edge_split_factor": args.le_cutoff_edge_split_factor,
        "shroud_tip_end_ratio": args.shroud_tip_end_ratio,
        "shroud_tip_elements": args.shroud_tip_elements,
        "le_shroud_tip_elements": args.le_shroud_tip_elements,
        "te_shroud_tip_elements": args.te_shroud_tip_elements,
        "blade_end_ratio": args.blade_end_ratio,
        "ogrid_expansion_rate": args.ogrid_expansion_rate,
        "fail_on_unstuck_settings": args.fail_on_unstuck_settings,
        "mesh_name": args.mesh_name,
        "steps": [],
        "errors": [],
    }
    pytg = None
    try:
        os.chdir(args.run_dir)
        mesh_obj = "/MESH DATA"
        topology_obj = "/TOPOLOGY SET"
        blade_objects = [
            "/MESH DATA/BLADE MESH DATA:Main Blade",
            "/MESH DATA/BLADE MESH DATA:Splitter Blade 1",
        ]
        edge_objects = [
            "/MESH DATA/EDGE SPLIT CONTROL:Main Blade Boundary Layer Control",
            "/MESH DATA/EDGE SPLIT CONTROL:Splitter Blade 1 Boundary Layer Control",
        ]
        pytg = record(
            summary,
            "launch",
            lambda: launch_turbogrid(
                turbogrid_path=args.cfxtg,
                log_filename_suffix="_codex_yplus",
            ),
        )
        record(summary, "read_inf", lambda: pytg.read_inf(os.path.join(args.run_dir, "BG.inf")))
        record(summary, "set_global_size_factor", lambda: pytg.set_global_size_factor(args.global_size_factor))
        record(summary, "unsuspend_topology", lambda: pytg.unsuspend(object=topology_obj))
        hub_y = str(args.hub_yplus if args.hub_yplus is not None else args.target_yplus)
        shroud_y = str(args.shroud_yplus if args.shroud_yplus is not None else args.target_yplus)
        blade_y = str(args.blade_yplus if args.blade_yplus is not None else args.target_yplus)
        tip_y = str(args.tip_yplus if args.tip_yplus is not None else args.target_yplus)
        use_absolute_vertex_distance = any(
            value is not None
            for value in [
                args.hub_vertex_distance_cm,
                args.shroud_vertex_distance_cm,
                args.blade_vertex_distance_cm,
                args.tip_vertex_distance_cm,
            ]
        )
        hub_distance = args.hub_vertex_distance_cm
        shroud_distance = args.shroud_vertex_distance_cm
        blade_distance = args.blade_vertex_distance_cm
        tip_distance = args.tip_vertex_distance_cm
        bl_elements = str(args.boundary_layer_elements)
        bl_expansion = str(args.boundary_layer_expansion_rate)
        edge_bl_elements = str(args.edge_bl_element_count)
        mesh_pairs = []
        if use_absolute_vertex_distance:
            mesh_pairs.append("ATM Constant First Element Offset = false")
            if args.vertex_offset_specification_mode:
                mesh_pairs.append(f"Vertex Offset Specification Mode = {args.vertex_offset_specification_mode}")
            if hub_distance is not None:
                mesh_pairs.append(f"Hub Vertex Distance = {hub_distance:.9g} [cm]")
            if shroud_distance is not None:
                mesh_pairs.append(f"Shroud Vertex Distance = {shroud_distance:.9g} [cm]")
            if tip_distance is not None:
                mesh_pairs.append(f"Hub Tip Vertex Distance = {tip_distance:.9g} [cm]")
                mesh_pairs.append(f"Shroud Tip Vertex Distance = {tip_distance:.9g} [cm]")
        else:
            mesh_pairs = [
                "ATM Constant First Element Offset = false",
            ]
            if args.vertex_offset_specification_mode:
                mesh_pairs.append(f"Vertex Offset Specification Mode = {args.vertex_offset_specification_mode}")
            mesh_pairs += [
                f"Hub Vertex YPlus = {hub_y}",
                f"Shroud Vertex YPlus = {shroud_y}",
                f"Hub Tip Vertex YPlus = {tip_y}",
                f"Shroud Tip Vertex YPlus = {tip_y}",
            ]
        if args.blade_tip_first_element_factor is not None:
            mesh_pairs.append("Use Blade Tip First Element Size Factor = true")
            mesh_pairs.append(f"Blade Tip First Element Size Factor = {args.blade_tip_first_element_factor:.9g}")
        if args.reynolds_number is not None:
            mesh_pairs.append(f"Reynolds Number = {args.reynolds_number:.9g}")
        if args.le_cutoff_edge_split_factor is not None:
            mesh_pairs.append(f"LE Cutoff Edge Split Factor = {args.le_cutoff_edge_split_factor:.9g}")
        if args.te_cutoff_edge_split_factor is not None:
            mesh_pairs.append(f"TE Cutoff Edge Split Factor = {args.te_cutoff_edge_split_factor:.9g}")
        if args.shroud_tip_end_ratio is not None:
            mesh_pairs.append(f"Shroud Tip End Ratio = {args.shroud_tip_end_ratio:.9g}")
        if args.shroud_tip_elements is not None:
            mesh_pairs.append(f"Number Of Shroud Tip Elements = {args.shroud_tip_elements}")
        for index, mesh_pair in enumerate(mesh_pairs, start=1):
            label = mesh_pair.split("=", 1)[0].strip().replace(" ", "_")
            record(
                summary,
                f"set_mesh_data_{index}_{label}",
                lambda mesh_pair=mesh_pair: pytg.set_obj_param(object=mesh_obj, param_val_pairs=mesh_pair),
            )
        blade_pairs = []
        if blade_distance is not None:
            blade_pairs.append(f"Blade Vertex Distance = {blade_distance:.9g} [cm]")
        else:
            blade_pairs.append(f"Blade Vertex YPlus = {blade_y}")
        if args.le_shroud_tip_elements is not None:
            blade_pairs.append(f"Number Of Leading Edge Shroud Tip Elements = {args.le_shroud_tip_elements}")
        if args.te_shroud_tip_elements is not None:
            blade_pairs.append(f"Number Of Trailing Edge Shroud Tip Elements = {args.te_shroud_tip_elements}")
        if args.blade_end_ratio is not None:
            blade_pairs.append(f"Blade End Ratio = {args.blade_end_ratio:.9g}")
        if args.ogrid_expansion_rate is not None:
            blade_pairs.append(f"OGrid Mesh Expansion Rate = {args.ogrid_expansion_rate:.9g}")
        for blade_object in blade_objects:
            blade_label = blade_object.split(":")[-1].replace(" ", "_")
            for index, blade_pair in enumerate(blade_pairs, start=1):
                label = blade_pair.split("=", 1)[0].strip().replace(" ", "_")
                record(
                    summary,
                    f"set_blade_mesh_data_{blade_label}_{index}_{label}",
                    lambda blade_object=blade_object, blade_pair=blade_pair: pytg.set_obj_param(
                        object=blade_object, param_val_pairs=blade_pair
                    ),
                )
        edge_pairs = [
            "Automatic = Off",
            f"Target BL Element Count = {edge_bl_elements}",
        ]
        if args.edge_bl_method:
            edge_pairs.append(f"Boundary Layer Specification Method = {args.edge_bl_method}")
        if args.edge_first_element_yplus is not None:
            edge_pairs.append(f"Target First Element YPlus = {args.edge_first_element_yplus:.9g}")
        if args.edge_first_element_offset is not None:
            edge_pairs.append(f"Target First Element Offset = {args.edge_first_element_offset:.9g}")
        for edge_object in edge_objects:
            edge_label = edge_object.split(":")[-1].replace(" ", "_")
            for index, edge_pair in enumerate(edge_pairs, start=1):
                label = edge_pair.split("=", 1)[0].strip().replace(" ", "_")
                record(
                    summary,
                    f"set_edge_split_control_{edge_label}_{index}_{label}",
                    lambda edge_object=edge_object, edge_pair=edge_pair: pytg.set_obj_param(
                        object=edge_object, param_val_pairs=edge_pair
                    ),
                )
        record(
            summary,
            "mesh_generation_true",
            lambda: pytg.set_obj_param(object=mesh_obj, param_val_pairs="Mesh Generation = true"),
        )
        state_path = os.path.join(args.run_dir, "pytg_yplus_mesh_state.tst")
        record(summary, "save_state", lambda: pytg.save_state(state_path))
        requested = {
            "use_absolute_vertex_distance": use_absolute_vertex_distance,
            "hub_vertex_distance_cm": hub_distance,
            "shroud_vertex_distance_cm": shroud_distance,
            "blade_vertex_distance_cm": blade_distance,
            "tip_vertex_distance_cm": tip_distance,
            "hub_yplus": args.hub_yplus if args.hub_yplus is not None else args.target_yplus,
            "shroud_yplus": args.shroud_yplus if args.shroud_yplus is not None else args.target_yplus,
            "blade_yplus": args.blade_yplus if args.blade_yplus is not None else args.target_yplus,
            "tip_yplus": args.tip_yplus if args.tip_yplus is not None else args.target_yplus,
            "edge_bl_element_count": args.edge_bl_element_count,
            "edge_bl_method": args.edge_bl_method,
            "edge_first_element_yplus": args.edge_first_element_yplus,
            "edge_first_element_offset": args.edge_first_element_offset,
            "vertex_offset_specification_mode": args.vertex_offset_specification_mode,
            "reynolds_number": args.reynolds_number,
            "te_cutoff_edge_split_factor": args.te_cutoff_edge_split_factor,
            "le_cutoff_edge_split_factor": args.le_cutoff_edge_split_factor,
            "shroud_tip_end_ratio": args.shroud_tip_end_ratio,
            "shroud_tip_elements": args.shroud_tip_elements,
            "le_shroud_tip_elements": args.le_shroud_tip_elements,
            "te_shroud_tip_elements": args.te_shroud_tip_elements,
            "blade_end_ratio": args.blade_end_ratio,
            "ogrid_expansion_rate": args.ogrid_expansion_rate,
        }
        add_effective_setting_warnings(summary, requested, parse_state_sections_with_retry(state_path))
        if args.fail_on_unstuck_settings and summary.get("config_warnings"):
            raise RuntimeError("TurboGrid did not honor one or more requested mesh settings.")
        for domain in ["Passage Main", "R1", "ALL"]:
            try:
                summary.setdefault("mesh_statistics", {})[domain] = pytg.query_mesh_statistics(domain)
            except Exception as exc:
                summary.setdefault("mesh_statistics_errors", {})[domain] = repr(exc)
        mesh_path = os.path.join(args.run_dir, args.mesh_name)
        record(summary, "save_mesh", lambda: pytg.save_mesh(mesh_path, "true", "true"))
        return 0
    except Exception:
        return 1
    finally:
        if pytg is not None:
            try:
                pytg.quit()
            except Exception as exc:
                summary["quit_error"] = repr(exc)
        summary["files"] = sorted(
            [
                {"name": f, "size": os.path.getsize(os.path.join(args.run_dir, f))}
                for f in os.listdir(args.run_dir)
                if os.path.isfile(os.path.join(args.run_dir, f))
            ],
            key=lambda item: item["name"],
        )
        with open(os.path.join(args.run_dir, "pyturbogrid_yplus_summary.json"), "w") as handle:
            json.dump(summary, handle, indent=2)
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
