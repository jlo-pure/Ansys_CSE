import argparse
import json
import os
import traceback
import time

from ansys.turbogrid.core import launch_turbogrid


def normalize_names(value):
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--bg-dir", required=True)
    parser.add_argument("--cfxtg", required=True)
    parser.add_argument("--blade-names", default="Main Blade,Splitter Blade 1")
    parser.add_argument("--edge-names", default="Main Blade Boundary Layer Control,Splitter Blade 1 Boundary Layer Control")
    parser.add_argument("--include-invalid-mode-sweep", action="store_true")
    args = parser.parse_args()

    os.makedirs(args.run_dir, exist_ok=True)
    os.chdir(args.run_dir)
    pytg = None
    report = {"attempts": []}
    report_path = os.path.join(args.run_dir, "param_probe.json")

    def flush_report():
        report["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        with open(report_path, "w") as handle:
            json.dump(report, handle, indent=2)

    def get(obj, param):
        try:
            return pytg.get_object_param(obj, param)
        except Exception as exc:
            return "ERR:" + repr(exc)

    def attempt(label, obj, pairs, reads):
        entry = {"label": label, "object": obj, "pairs": pairs}
        try:
            entry["before"] = {param: get(obj, param) for param in reads}
            entry["return"] = str(pytg.set_obj_param(object=obj, param_val_pairs=pairs))
            entry["after"] = {param: get(obj, param) for param in reads}
            entry["ok"] = True
        except BaseException as exc:
            entry["ok"] = False
            entry["error"] = repr(exc)
            entry["trace"] = traceback.format_exc()
        report["attempts"].append(entry)
        flush_report()

    try:
        pytg = launch_turbogrid(turbogrid_path=args.cfxtg, log_filename_suffix="_param_probe")
        pytg.read_inf(os.path.join(args.bg_dir, "BG.inf"))
        mesh = "/MESH DATA"
        blades = ["/MESH DATA/BLADE MESH DATA:" + name for name in normalize_names(args.blade_names)]
        edges = ["/MESH DATA/EDGE SPLIT CONTROL:" + name for name in normalize_names(args.edge_names)]
        reads_mesh = [
            "Vertex Offset Specification Mode",
            "Hub Vertex YPlus",
            "Shroud Vertex YPlus",
            "Hub Tip Vertex YPlus",
            "Shroud Tip Vertex YPlus",
            "Hub Vertex Distance",
            "Shroud Vertex Distance",
            "Hub Tip Vertex Distance",
            "Shroud Tip Vertex Distance",
            "Boundary Layer Specification Method",
            "Boundary Layer Specification Mode",
            "Hub Boundary Layer Number Of Elements",
            "Hub Boundary Layer Expansion Rate",
            "Shroud Boundary Layer Number Of Elements",
            "Shroud Boundary Layer Expansion Rate",
            "TE Cutoff Edge Split Factor",
            "Number Of Shroud Tip Elements",
        ]
        reads_blade = [
            "Blade Vertex YPlus",
            "Blade Vertex Distance",
            "Blade End Ratio",
            "OGrid Mesh Expansion Rate",
            "Number Of Leading Edge Shroud Tip Elements",
            "Number Of Trailing Edge Shroud Tip Elements",
            "Override Shroud Tip Element Count Calculation",
            "Cutoff Blade Edge Expansion Factor",
        ]
        reads_edge = ["Target First Element YPlus", "Target First Element Offset", "Target BL Element Count", "Actual Edge Count", "Automatic"]

        if args.include_invalid_mode_sweep:
            for value in ["y+", "Y+", "YPlus", "Yplus", "Y Plus", "YPLUS"]:
                attempt(
                    "vertex_mode_" + value,
                    mesh,
                    "Vertex Offset Specification Mode = " + value,
                    reads_mesh,
                )
        attempt("vertex_mode_normalized", mesh, "Vertex Offset Specification Mode = Normalized", reads_mesh)
        for param in [
            "Hub Vertex YPlus",
            "Shroud Vertex YPlus",
            "Hub Tip Vertex YPlus",
            "Shroud Tip Vertex YPlus",
        ]:
            attempt(param.replace(" ", "_").lower() + "_80", mesh, f"{param} = 80", reads_mesh)
        for param in [
            "Hub Vertex Distance",
            "Shroud Vertex Distance",
            "Hub Tip Vertex Distance",
            "Shroud Tip Vertex Distance",
        ]:
            attempt(param.replace(" ", "_").lower() + "_0035cm", mesh, f"{param} = 0.0035 [cm]", reads_mesh)
        attempt(
            "mesh_yplus_300_only",
            mesh,
            "\n".join(
                [
                    "Hub Vertex YPlus = 300",
                    "Shroud Vertex YPlus = 300",
                    "Hub Tip Vertex YPlus = 300",
                    "Shroud Tip Vertex YPlus = 300",
                ]
            ),
            reads_mesh,
        )
        attempt(
            "tecut_16_tip_local",
            mesh,
            "TE Cutoff Edge Split Factor = 1.6",
            reads_mesh,
        )
        attempt("number_of_shroud_tip_elements_7", mesh, "Number Of Shroud Tip Elements = 7", reads_mesh)
        attempt(
            "boundary_absolute",
            mesh,
            "Boundary Layer Specification Method = Absolute\nBoundary Layer Specification Mode = Absolute",
            reads_mesh,
        )
        attempt(
            "boundary_elem_5",
            mesh,
            "\n".join(
                [
                    "Hub Boundary Layer Number Of Elements = 5",
                    "Hub Boundary Layer Expansion Rate = 1.2",
                    "Shroud Boundary Layer Number Of Elements = 5",
                    "Shroud Boundary Layer Expansion Rate = 1.2",
                ]
            ),
            reads_mesh,
        )
        for blade in blades:
            blade_label = blade.split(":", 1)[-1].replace(" ", "_")
            attempt(
                "blade_yplus_80_" + blade_label,
                blade,
                "Blade Vertex YPlus = 80",
                reads_blade,
            )
            attempt(
                "ogrid_expansion_11_" + blade_label,
                blade,
                "OGrid Mesh Expansion Rate = 1.1",
                reads_blade,
            )
            attempt(
                "le_shroud_tip_elements_3_" + blade_label,
                blade,
                "Number Of Leading Edge Shroud Tip Elements = 3",
                reads_blade,
            )
            attempt(
                "te_shroud_tip_elements_4_" + blade_label,
                blade,
                "Number Of Trailing Edge Shroud Tip Elements = 4",
                reads_blade,
            )
            attempt(
                "blade_distance_0035_" + blade_label,
                blade,
                "Blade Vertex Distance = 0.0035 [cm]",
                reads_blade,
            )
        for edge in edges:
            edge_label = edge.split(":", 1)[-1].replace(" ", "_")
            attempt(
                "edge_yplus_80_" + edge_label,
                edge,
                "Automatic = Off\nTarget First Element YPlus = 80",
                reads_edge,
            )
            attempt(
                "edge_count_plus2_" + edge_label,
                edge,
                "Automatic = Off\nTarget BL Element Count = 21",
                reads_edge,
            )
        pytg.save_state(os.path.join(args.run_dir, "param_probe_state.tst"))
        flush_report()
    except BaseException as exc:
        report["fatal_error"] = repr(exc)
        report["fatal_trace"] = traceback.format_exc()
        return 1
    finally:
        flush_report()
        if pytg:
            try:
                pytg.quit()
            except Exception as exc:
                report["quit_error"] = repr(exc)
        flush_report()
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
