import argparse
import json
import os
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
    report = {"attempts": []}
    pytg = None
    variants = [
        ("slash", "/MESH DATA"),
        ("noslash", "MESH DATA"),
        ("single_quoted", "'/MESH DATA'"),
        ("single_quoted_noslash", "'MESH DATA'"),
        ("escaped_space", "/MESH\\ DATA"),
        ("quoted_type", '"MESH DATA"'),
        ("bracketed", "[/MESH DATA]"),
    ]
    try:
        pytg = launch_turbogrid(turbogrid_path=args.cfxtg, log_filename_suffix="_object_probe")
        pytg.read_inf(os.path.join(args.bg_dir, "BG.inf"))
        for label, obj in variants:
            entry = {"label": label, "object": obj}
            try:
                entry["return"] = str(
                    pytg.set_obj_param(
                        object=obj,
                        param_val_pairs="Hub Vertex Distance = 0.009 [cm]",
                    )
                )
                state = os.path.join(args.run_dir, f"state_{label}.tst")
                pytg.save_state(state)
                entry["state"] = state
            except BaseException as exc:
                entry["error"] = repr(exc)
                entry["trace"] = traceback.format_exc()
            report["attempts"].append(entry)
    except BaseException as exc:
        report["fatal_error"] = repr(exc)
        report["fatal_trace"] = traceback.format_exc()
        return 1
    finally:
        if pytg is not None:
            try:
                pytg.quit()
            except Exception as exc:
                report["quit_error"] = repr(exc)
        with open(os.path.join(args.run_dir, "object_path_probe.json"), "w") as handle:
            json.dump(report, handle, indent=2)
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
