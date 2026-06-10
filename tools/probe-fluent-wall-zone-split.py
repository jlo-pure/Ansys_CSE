import argparse
import importlib.util
import json
import math
import traceback
from pathlib import Path

import ansys.fluent.core as pyfluent


def load_mrf_helpers():
    here = Path(__file__).resolve().parent
    helper_path = here / "run-openprop-pyfluent-mrf-smoke.py"
    spec = importlib.util.spec_from_file_location("openprop_mrf_helpers", helper_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def safe_dir(obj):
    try:
        return sorted(name for name in dir(obj) if not name.startswith("_"))
    except Exception as exc:
        return [f"<dir failed: {exc!r}>"]


def safe_doc(obj):
    try:
        doc = getattr(obj, "__doc__", "") or ""
        return " ".join(str(doc).split())[:1200]
    except Exception as exc:
        return f"<doc failed: {exc!r}>"


def safe_getattr(obj, dotted):
    current = obj
    for part in dotted.split("."):
        current = getattr(current, part)
    return current


def safe_call(summary, name, fn):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "value": str(value)[:2000]})
        return value
    except Exception as exc:
        summary["steps"].append(
            {
                "name": name,
                "ok": False,
                "error": repr(exc),
                "trace": traceback.format_exc(),
            }
        )
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh", required=True)
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=2)
    parser.add_argument("--split-angle-deg", type=float, default=45.0)
    parser.add_argument("--summary", default="")
    parser.add_argument("--probe-cell-register-create", action="store_true")
    parser.add_argument("--probe-cylinder-register-state", action="store_true")
    parser.add_argument("--attempt-hub-wall-split", action="store_true")
    parser.add_argument("--hub-register-radius-m", type=float, default=0.075)
    parser.add_argument("--hub-register-axis-min-x-m", type=float, default=-0.12)
    parser.add_argument("--hub-register-axis-max-x-m", type=float, default=0.12)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    summary_path = Path(args.summary) if args.summary else run_dir / "fluent_wall_zone_split_probe_summary.json"
    summary = {
        "success": False,
        "mesh": args.mesh,
        "runDir": str(run_dir),
        "steps": [],
        "errors": [],
        "introspection": {},
    }
    helper = load_mrf_helpers()
    session = None

    try:
        session = pyfluent.launch_fluent(
            product_version=args.product_version,
            mode="solver",
            dimension=3,
            precision="double",
            processor_count=args.processor_count,
            ui_mode="no_gui",
            cleanup_on_exit=True,
            start_transcript=True,
            cwd=str(run_dir),
            start_timeout=240,
        )
        version = safe_call(summary, "get_fluent_version", session.get_fluent_version)
        summary["fluentVersion"] = str(version) if version is not None else ""
        safe_call(summary, "read_mesh_as_case", lambda: session.settings.file.read_case(file_name=args.mesh))
        safe_call(summary, "mesh_check", lambda: session.settings.mesh.check())
        safe_call(
            summary,
            "split_stationary_outer_wall_by_angle",
            lambda: session.settings.mesh.modify_zones.sep_face_zone_angle(
                face_zone_name="stationary_fluid-solid:1",
                angle=math.radians(args.split_angle_deg),
                move_faces=True,
            ),
        )
        surfaces = helper.get_surfaces(session)
        metrics = helper.surface_metrics(session, surfaces)
        rotating_items = [
            item
            for item in metrics.items()
            if item[0].startswith("rotating_fluid-solid") and helper.usable_surface_item(item)
        ]
        if len(rotating_items) < 2 and "rotating_fluid-solid:1" in metrics:
            safe_call(
                summary,
                "split_rotating_boundary_by_angle",
                lambda: session.settings.mesh.modify_zones.sep_face_zone_angle(
                    face_zone_name="rotating_fluid-solid:1",
                    angle=math.radians(args.split_angle_deg),
                    move_faces=True,
                ),
            )
            surfaces = helper.get_surfaces(session)
            metrics = helper.surface_metrics(session, surfaces)
        summary["surfaceMetrics"] = metrics
        zones = helper.choose_boundary_zones(metrics, "full", "minus-x-to-plus-x")
        summary["boundaryZoneMap"] = zones

        if args.attempt_hub_wall_split:
            register_name = "prop_hub_axis_cells"
            prop_wall = zones["propWalls"][0]
            crs = session.settings.solution.cell_registers
            if register_name not in crs.get_object_names():
                safe_call(summary, "create_hub_axis_cell_register", lambda: crs.create(register_name))
            register = crs[register_name]
            cylinder_state = {
                "option": "cylinder",
                "cylinder": {
                    "axis_begin": [args.hub_register_axis_min_x_m, 0.0, 0.0],
                    "axis_end": [args.hub_register_axis_max_x_m, 0.0, 0.0],
                    "radius": args.hub_register_radius_m,
                    "inside": True,
                },
            }
            safe_call(
                summary,
                "set_hub_axis_cell_register_cylinder",
                lambda: register.type.set_state(cylinder_state),
            )
            summary["hubWallSplitAttempt"] = {
                "registerName": register_name,
                "sourcePropWall": prop_wall,
                "cylinderState": cylinder_state,
                "registerState": safe_call(summary, "hub_axis_register_get_state", register.get_state),
            }
            safe_call(
                summary,
                "split_prop_wall_by_hub_axis_register",
                lambda: session.settings.mesh.modify_zones.sep_face_zone_mark(
                    face_zone_name=prop_wall,
                    register_name=register_name,
                    move_faces=True,
                ),
            )
            surfaces_after = helper.get_surfaces(session)
            metrics_after = helper.surface_metrics(session, surfaces_after)
            zones_after = helper.choose_boundary_zones(metrics_after, "full", "minus-x-to-plus-x")
            summary["surfaceMetricsAfterHubSplit"] = metrics_after
            summary["boundaryZoneMapAfterHubSplit"] = zones_after
            split_walls = zones_after.get("propWalls") or []
            summary["hubWallSplitAttempt"]["splitWallCount"] = len(split_walls)
            summary["hubWallSplitAttempt"]["splitWalls"] = split_walls
            summary["hubWallSplitAttempt"]["splitWallAreas"] = {
                name: metrics_after.get(name, {}).get("area") for name in split_walls
            }

        if args.probe_cell_register_create:
            crs = session.settings.solution.cell_registers
            created = False
            for create_name, fn in (
                ("cell_registers.create_positional", lambda: crs.create("hub_axis_probe")),
                ("cell_registers.create_keyword", lambda: crs.create(name="hub_axis_probe")),
                ("cell_registers.create_no_args", lambda: crs.create()),
            ):
                result = safe_call(summary, create_name, fn)
                if result is not None or "hub_axis_probe" in safe_call(
                    summary, "cell_registers_names_after_create_attempt", crs.get_object_names
                ):
                    created = True
                    break
            summary["cellRegisterCreateProbe"] = {
                "created": created,
                "names": safe_call(summary, "cell_registers_get_object_names", crs.get_object_names),
            }
            if created and "hub_axis_probe" in crs.get_object_names():
                obj = crs["hub_axis_probe"]
                if args.probe_cylinder_register_state:
                    for set_name, fn in (
                        ("cell_register_type_set_option_cylinder", lambda: obj.type.option.set_state("cylinder")),
                        ("cell_register_type_set_state_cylinder", lambda: obj.type.set_state({"option": "cylinder"})),
                        ("cell_register_obj_set_state_cylinder", lambda: obj.set_state({"type": {"option": "cylinder"}})),
                    ):
                        safe_call(summary, set_name, fn)
                        try:
                            if obj.type.get_state().get("option") == "cylinder":
                                break
                        except Exception:
                            pass
                summary["cellRegisterCreateProbe"]["objectDir"] = safe_dir(obj)
                summary["cellRegisterCreateProbe"]["objectDoc"] = safe_doc(obj)
                summary["cellRegisterCreateProbe"]["objectState"] = safe_call(
                    summary, "cell_register_hub_axis_probe_get_state", obj.get_state
                )
                summary["cellRegisterCreateProbe"]["typeDir"] = safe_dir(obj.type)
                summary["cellRegisterCreateProbe"]["typeDoc"] = safe_doc(obj.type)
                summary["cellRegisterCreateProbe"]["typeState"] = safe_call(
                    summary, "cell_register_hub_axis_probe_type_get_state", obj.type.get_state
                )
                summary["cellRegisterCreateProbe"]["typeAttrs"] = safe_call(
                    summary, "cell_register_hub_axis_probe_type_get_attrs", obj.type.get_attrs
                )
                for child_name in ("cylinder", "sphere", "hexahedron", "boundary", "field_value"):
                    child = getattr(obj.type, child_name, None)
                    if child is None:
                        continue
                    summary["cellRegisterCreateProbe"][f"{child_name}Dir"] = safe_dir(child)
                    summary["cellRegisterCreateProbe"][f"{child_name}Doc"] = safe_doc(child)
                    summary["cellRegisterCreateProbe"][f"{child_name}State"] = safe_call(
                        summary, f"cell_register_hub_axis_probe_type_{child_name}_get_state", child.get_state
                    )
                    summary["cellRegisterCreateProbe"][f"{child_name}Attrs"] = safe_call(
                        summary, f"cell_register_hub_axis_probe_type_{child_name}_get_attrs", child.get_attrs
                    )

        target_names = [
            "settings.mesh.modify_zones",
            "settings.solution",
            "settings.solution.cell_registers",
            "tui",
            "tui.mesh",
            "tui.mesh.modify_zones",
            "tui.mesh.separate",
            "tui.boundary",
            "tui.boundary.separate",
            "tui.boundary.separate.local_regions",
            "tui.solve",
            "tui.solve.cell_registers",
            "tui.solve.cell_register_operations",
            "tui.mesh.adapt",
        ]
        for target_name in target_names:
            try:
                obj = safe_getattr(session, target_name)
                summary["introspection"][target_name] = {
                    "exists": True,
                    "dir": safe_dir(obj),
                    "doc": safe_doc(obj),
                }
            except Exception as exc:
                summary["introspection"][target_name] = {
                    "exists": False,
                    "error": repr(exc),
                }
        command_names = [
            "settings.mesh.modify_zones.sep_face_zone_angle",
            "settings.mesh.modify_zones.sep_face_zone_mark",
            "settings.mesh.modify_zones.sep_cell_zone_mark",
            "settings.mesh.modify_zones.sep_face_zone_region",
            "settings.mesh.modify_zones.sep_cell_zone_region",
            "settings.mesh.modify_zones.sep_face_zone_by_mark",
            "settings.mesh.modify_zones.sep_face_zone_by_cell_register",
            "settings.mesh.modify_zones.separate_face_zone_by_mark",
            "settings.mesh.modify_zones.separate_faces_by_mark",
            "tui.mesh.modify_zones.sep_face_zone_mark",
            "tui.mesh.modify_zones.sep_cell_zone_mark",
            "tui.mesh.modify_zones.sep_face_zone_region",
            "tui.mesh.modify_zones.sep_face_zone_by_mark",
            "tui.mesh.modify_zones.sep_face_zone_angle",
            "tui.boundary.separate.sep_face_zone_by_mark",
            "tui.boundary.separate.sep_face_zone_by_angle",
            "tui.boundary.separate.mark_faces_in_region",
            "tui.solve.cell_registers.add",
            "tui.solve.cell_registers.edit",
            "tui.solve.cell_registers.list",
            "tui.solve.cell_registers.list_properties",
            "tui.solve.cell_registers.delete",
        ]
        for command_name in command_names:
            try:
                obj = safe_getattr(session, command_name)
                summary["introspection"][command_name] = {
                    "exists": True,
                    "dir": safe_dir(obj),
                    "doc": safe_doc(obj),
                }
            except Exception as exc:
                summary["introspection"][command_name] = {
                    "exists": False,
                    "error": repr(exc),
                }
        summary["success"] = True
    except Exception as exc:
        summary["fatalError"] = repr(exc)
        summary["fatalTrace"] = traceback.format_exc()
        summary["errors"].append("fatal")
    finally:
        if session is not None:
            safe_call(summary, "exit_fluent", lambda: session.exit())
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(summary_path)


if __name__ == "__main__":
    main()
