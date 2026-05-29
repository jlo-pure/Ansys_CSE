import argparse
import json
import os
import time
import traceback

from ansys.turbogrid.core import launch_turbogrid


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--bg-dir", required=True)
    parser.add_argument("--cfxtg", required=True)
    args = parser.parse_args()

    os.makedirs(args.run_dir, exist_ok=True)
    os.chdir(args.run_dir)
    report_path = os.path.join(args.run_dir, "boundary_method_probe.json")
    report = {"attempts": []}
    pytg = None

    def flush():
        report["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        with open(report_path, "w") as handle:
            json.dump(report, handle, indent=2)

    def get(obj, param):
        try:
            return pytg.get_object_param(obj, param)
        except BaseException as exc:
            return "ERR:" + repr(exc)

    def attempt(label, pairs):
        mesh = "/MESH DATA"
        reads = [
            "Boundary Layer Specification Method",
            "Boundary Layer Specification Mode",
            "Vertex Offset Specification Mode",
            "ATM Constant First Element Offset",
            "Hub Vertex YPlus",
            "Shroud Vertex YPlus",
            "Hub Vertex Distance",
            "Shroud Vertex Distance",
            "Hub Boundary Layer Number Of Elements",
            "Shroud Boundary Layer Number Of Elements",
        ]
        entry = {"label": label, "pairs": pairs}
        try:
            entry["before"] = {name: get(mesh, name) for name in reads}
            entry["return"] = str(pytg.set_obj_param(object=mesh, param_val_pairs=pairs))
            entry["after"] = {name: get(mesh, name) for name in reads}
            entry["ok"] = True
        except BaseException as exc:
            entry["ok"] = False
            entry["error"] = repr(exc)
            entry["trace"] = traceback.format_exc()
        report["attempts"].append(entry)
        flush()

    try:
        pytg = launch_turbogrid(turbogrid_path=args.cfxtg, log_filename_suffix="_boundary_method_probe")
        pytg.read_inf(os.path.join(args.bg_dir, "BG.inf"))
        for value in [
            "Proportional",
            "y+",
            "Y+",
            "YPlus",
            "Yplus",
            "Y Plus",
            "Target YPlus",
            "Target y+",
            "Absolute Distance",
            "First Element Offset",
        ]:
            attempt("method_" + value.replace(" ", "_"), "Boundary Layer Specification Method = " + value)
        for value in ["Normalized", "Absolute", "y+", "YPlus", "Element Count and Size"]:
            attempt("mode_" + value.replace(" ", "_"), "Boundary Layer Specification Mode = " + value)
        attempt("method_yplus_then_values", "\n".join([
            "Boundary Layer Specification Method = y+",
            "Hub Vertex YPlus = 70",
            "Shroud Vertex YPlus = 70",
        ]))
        attempt("constant_off_then_yplus", "\n".join([
            "ATM Constant First Element Offset = false",
            "Hub Vertex YPlus = 70",
            "Shroud Vertex YPlus = 70",
        ]))
        flush()
        return 0
    except BaseException as exc:
        report["fatal_error"] = repr(exc)
        report["fatal_trace"] = traceback.format_exc()
        flush()
        return 1
    finally:
        flush()
        if pytg:
            try:
                pytg.quit()
            except BaseException as exc:
                report["quit_error"] = repr(exc)
                flush()


if __name__ == "__main__":
    raise SystemExit(main())
