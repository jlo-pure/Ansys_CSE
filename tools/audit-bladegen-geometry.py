import argparse
import csv
import json
import math
from pathlib import Path


def parse_points(path):
    points = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            points.append((float(parts[0]), float(parts[1]), float(parts[2])))
        except ValueError:
            continue
    return points


def radius(point):
    return math.hypot(point[0], point[1])


def meridional_turns(points):
    rz = [(radius(point), point[2]) for point in points]
    turns = []
    for idx in range(1, len(rz) - 1):
        v1 = (rz[idx][1] - rz[idx - 1][1], rz[idx][0] - rz[idx - 1][0])
        v2 = (rz[idx + 1][1] - rz[idx][1], rz[idx + 1][0] - rz[idx][0])
        n1 = math.hypot(*v1)
        n2 = math.hypot(*v2)
        if n1 < 1.0e-9 or n2 < 1.0e-9:
            continue
        dot = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
        turns.append((idx, math.degrees(math.acos(dot))))
    return turns


def count_negative_tail_steps(points, start_index):
    # In the radial-exit tail, shroud axial coordinate should not reverse after
    # a height reduction. A reversal creates the visible hook/cusp at exducer.
    count = 0
    worst = 0.0
    for idx in range(max(start_index + 1, 1), len(points)):
        dz = points[idx][2] - points[idx - 1][2]
        if dz < -1.0e-5:
            count += 1
            worst = min(worst, dz)
    return count, worst


def audit_directory(directory, blade_exit_index, max_turn_deg, min_exit_width_mm, max_exit_width_mm):
    directory = Path(directory)
    hub_path = directory / "BG_hub.curve"
    shroud_path = directory / "BG_shroud.curve"
    result = {
        "path": str(directory),
        "exists": hub_path.exists() and shroud_path.exists(),
        "pass_geometry_gate": False,
        "failure_reasons": [],
    }
    if not result["exists"]:
        result["failure_reasons"].append("missing BG_hub.curve or BG_shroud.curve")
        return result

    hub = parse_points(hub_path)
    shroud = parse_points(shroud_path)
    result["point_count_hub"] = len(hub)
    result["point_count_shroud"] = len(shroud)
    if len(hub) != len(shroud) or not hub:
        result["failure_reasons"].append("hub/shroud point counts differ or are empty")
        return result

    exit_index = min(max(blade_exit_index, 0), len(hub) - 1)
    shroud_turns = meridional_turns(shroud)
    hub_turns = meridional_turns(hub)
    max_shroud_turn = max(shroud_turns, key=lambda item: item[1], default=(None, 0.0))
    max_hub_turn = max(hub_turns, key=lambda item: item[1], default=(None, 0.0))
    tail_reversals, worst_tail_dz = count_negative_tail_steps(shroud, exit_index)

    hub_exit_r = radius(hub[exit_index])
    shroud_exit_r = radius(shroud[exit_index])
    exit_width = hub[exit_index][2] - shroud[exit_index][2]
    outlet_width = hub[-1][2] - shroud[-1][2]

    result.update(
        {
            "blade_exit_index": exit_index,
            "inlet_radial_span_mm": radius(shroud[0]) - radius(hub[0]),
            "exit_radius_mm": shroud_exit_r,
            "hub_exit_radius_mm": hub_exit_r,
            "exit_radius_mismatch_mm": abs(shroud_exit_r - hub_exit_r),
            "exit_axial_width_mm": exit_width,
            "outlet_axial_width_mm": outlet_width,
            "max_shroud_turn_index": max_shroud_turn[0],
            "max_shroud_turn_deg": max_shroud_turn[1],
            "max_hub_turn_index": max_hub_turn[0],
            "max_hub_turn_deg": max_hub_turn[1],
            "shroud_tail_reverse_steps": tail_reversals,
            "worst_shroud_tail_dz_mm": worst_tail_dz,
        }
    )

    if max_shroud_turn[1] > max_turn_deg:
        result["failure_reasons"].append(
            f"shroud meridional cusp {max_shroud_turn[1]:.2f} deg exceeds {max_turn_deg:.2f} deg"
        )
    if tail_reversals:
        result["failure_reasons"].append(
            f"shroud tail reverses axial direction {tail_reversals} time(s), worst dz {worst_tail_dz:.4f} mm"
        )
    if exit_width < min_exit_width_mm:
        result["failure_reasons"].append(
            f"exit axial width {exit_width:.3f} mm below minimum {min_exit_width_mm:.3f} mm"
        )
    if exit_width > max_exit_width_mm:
        result["failure_reasons"].append(
            f"exit axial width {exit_width:.3f} mm above maximum {max_exit_width_mm:.3f} mm"
        )

    result["pass_geometry_gate"] = not result["failure_reasons"]
    return result


def discover_directories(root):
    root = Path(root)
    for shroud_path in root.rglob("BG_shroud.curve"):
        directory = shroud_path.parent
        if (directory / "BG_hub.curve").exists():
            yield directory


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", help="BladeGen export directories or roots to scan.")
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--blade-exit-index", type=int, default=90)
    parser.add_argument("--max-turn-deg", type=float, default=45.0)
    parser.add_argument("--min-exit-width-mm", type=float, default=2.5)
    parser.add_argument("--max-exit-width-mm", type=float, default=12.0)
    parser.add_argument("--json-out")
    parser.add_argument("--csv-out")
    args = parser.parse_args()

    directories = []
    for raw_path in args.paths:
        path = Path(raw_path)
        if args.recursive:
            directories.extend(discover_directories(path))
        else:
            directories.append(path)

    seen = set()
    results = []
    for directory in directories:
        key = str(directory.resolve())
        if key in seen:
            continue
        seen.add(key)
        results.append(
            audit_directory(
                directory=directory,
                blade_exit_index=args.blade_exit_index,
                max_turn_deg=args.max_turn_deg,
                min_exit_width_mm=args.min_exit_width_mm,
                max_exit_width_mm=args.max_exit_width_mm,
            )
        )

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(results, indent=2) + "\n", encoding="ascii")
    if args.csv_out:
        keys = sorted({key for result in results for key in result.keys()})
        with Path(args.csv_out).open("w", newline="", encoding="ascii") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(results)

    for result in results:
        status = "PASS" if result["pass_geometry_gate"] else "FAIL"
        reasons = "; ".join(result["failure_reasons"])
        print(f"{status} {result['path']}")
        if reasons:
            print(f"  {reasons}")

    if any(not result["pass_geometry_gate"] for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
