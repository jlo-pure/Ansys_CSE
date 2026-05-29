import argparse
import json
import os
import traceback

from ansys.turbogrid.core import launch_turbogrid


NEEDLES = (
    "yplus",
    "yplus",
    "y plus",
    "y+",
    "boundary layer",
    "vertex",
    "offset",
    "first element",
    "near wall",
    "near-wall",
    "shroud tip",
    "blade vertex",
)


def relevant(text):
    low = (text or "").lower()
    return any(needle in low for needle in NEEDLES)


def safe_call(label, fn):
    try:
        return {"ok": True, "value": fn()}
    except Exception as exc:
        return {"ok": False, "error": repr(exc), "trace": traceback.format_exc()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--bg-dir", required=True)
    parser.add_argument("--cfxtg", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    os.makedirs(args.run_dir, exist_ok=True)
    os.chdir(args.run_dir)
    report = {"pytg_dir": [], "db_candidates": [], "objects": []}
    pytg = None
    try:
        pytg = launch_turbogrid(turbogrid_path=args.cfxtg, log_filename_suffix="_live_ccl_db_probe")
        pytg.read_inf(os.path.join(args.bg_dir, "BG.inf"))
        report["pytg_dir"] = [name for name in dir(pytg) if not name.startswith("__")]
        for name in report["pytg_dir"]:
            value = getattr(pytg, name, None)
            if any(token in name.lower() for token in ("ccl", "object", "db", "rule", "state")):
                report["db_candidates"].append({"name": name, "type": str(type(value))})

        # Try common object DB locations exposed by ansys-turbogrid-core 0.6.x.
        db = None
        for name in ("ccl_object_db", "_ccl_object_db", "object_db", "_object_db", "ccl_db", "_ccl_db"):
            if hasattr(pytg, name):
                db = getattr(pytg, name)
                report["selected_db_attr"] = name
                break

        if db is not None:
            paths_result = safe_call("get_object_path_list", lambda: db.get_object_path_list())
            report["object_path_list"] = paths_result
            paths = paths_result.get("value") if paths_result.get("ok") else []
            for path in paths:
                if not relevant(path):
                    continue
                obj_result = safe_call("get_object_by_path", lambda path=path: db.get_object_by_path(path))
                entry = {"path": path, "object_result_ok": obj_result["ok"]}
                if obj_result["ok"] and obj_result["value"] is not None:
                    obj = obj_result["value"]
                    entry["name"] = safe_call("get_name", obj.get_name)
                    entry["type"] = safe_call("get_type", obj.get_type)
                    entry["option"] = safe_call("get_option_name", obj.get_option_name)
                    entry["param_names"] = safe_call("get_param_names", obj.get_param_names)
                    entry["essential"] = safe_call("get_essential_parameter_list", obj.get_essential_parameter_list)
                    entry["optional"] = safe_call("get_optional_parameter_list", obj.get_optional_parameter_list)
                    params = []
                    names = []
                    if entry["param_names"].get("ok"):
                        names = entry["param_names"]["value"]
                    for param in names:
                        if relevant(param):
                            params.append(
                                {
                                    "name": param,
                                    "type": safe_call("get_param_type", lambda param=param: obj.get_param_type(param)),
                                    "value": safe_call("get_value", lambda param=param: obj.get_value(param)),
                                }
                            )
                    entry["relevant_params"] = params
                    state = safe_call("get_state", obj.get_state)
                    if state.get("ok"):
                        lines = [line for line in state["value"].splitlines() if relevant(line)]
                        entry["relevant_state_lines"] = lines[:200]
                else:
                    entry["object_result"] = obj_result
                report["objects"].append(entry)
        else:
            report["selected_db_attr"] = None

        # Fallback: direct get_object_param known objects for all names containing target substrings.
        report["direct_known_objects"] = []
        known_paths = ["/MESH DATA", "/MESH DATA/BLADE MESH DATA:Main Blade", "/MESH DATA/BLADE MESH DATA:Splitter Blade 1"]
        known_params = [
            "Boundary Layer Specification Method",
            "Boundary Layer Specification Mode",
            "Vertex Offset Specification Mode",
            "ATM Constant First Element Offset",
            "Hub Vertex YPlus",
            "Shroud Vertex YPlus",
            "Hub Tip Vertex YPlus",
            "Shroud Tip Vertex YPlus",
            "Blade Vertex YPlus",
            "Blade Vertex Distance",
            "Target First Element YPlus",
        ]
        for path in known_paths:
            report["direct_known_objects"].append(
                {
                    "path": path,
                    "params": {
                        param: safe_call("get_object_param", lambda path=path, param=param: pytg.get_object_param(path, param))
                        for param in known_params
                    },
                }
            )
        return 0
    except Exception as exc:
        report["fatal_error"] = repr(exc)
        report["fatal_trace"] = traceback.format_exc()
        return 1
    finally:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, default=str)
        if pytg:
            try:
                pytg.quit()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
