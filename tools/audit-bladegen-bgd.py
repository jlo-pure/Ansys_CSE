#!/usr/bin/env python
"""Pass/fail audit for BladeGen ``.bgd`` meridional geometry.

Use this when BladeGen/BladeEditor only emits ``Blade.bgd`` instead of the
``BG_hub.curve`` / ``BG_shroud.curve`` export package. The audit is deliberately
limited to BGD-level geometry gates; it does not replace meanline Mach/D5/PR
screening or a DesignModeler visual check.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def _floats(line: str) -> list[float]:
    vals: list[float] = []
    for item in line.split():
        try:
            vals.append(float(item.strip('"')))
        except ValueError:
            pass
    return vals


def read_curve_sets(path: Path) -> list[list[list[tuple[float, float]]]]:
    lines = path.read_text(errors="replace").splitlines()
    sets: list[list[list[tuple[float, float]]]] = []
    i = 0
    while i < len(lines):
        parts = lines[i].split()
        if len(parts) == 2:
            try:
                float(parts[0])
                nseg = int(float(parts[1]))
            except ValueError:
                i += 1
                continue
            i += 1
            curve_set: list[list[tuple[float, float]]] = []
            ok = True
            for _ in range(nseg):
                while i < len(lines) and not lines[i].strip():
                    i += 1
                if i >= len(lines) or not lines[i].lstrip().startswith("v"):
                    ok = False
                    break
                i += 1
                while i < len(lines) and not lines[i].strip():
                    i += 1
                if i >= len(lines):
                    ok = False
                    break
                try:
                    npts = int(float(lines[i].strip().split()[0]))
                except (ValueError, IndexError):
                    ok = False
                    break
                i += 1
                pts: list[tuple[float, float]] = []
                for _pt in range(npts):
                    if i >= len(lines):
                        ok = False
                        break
                    nums = _floats(lines[i])
                    if len(nums) >= 2:
                        pts.append((nums[0], nums[1]))
                    i += 1
                curve_set.append(pts)
            if ok and curve_set:
                sets.append(curve_set)
            continue
        i += 1
    return sets


def flatten(curve_set: list[list[tuple[float, float]]]) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for segment in curve_set:
        if pts and segment and pts[-1] == segment[0]:
            pts.extend(segment[1:])
        else:
            pts.extend(segment)
    return pts


def _span(values: list[float]) -> float:
    return max(values) - min(values)


def audit_bgd(
    path: Path,
    max_te_span_mm: float,
    max_flowpath_radius_mm: float,
    min_curve_sets: int,
) -> dict[str, object]:
    result: dict[str, object] = {
        "file": str(path),
        "label": path.stem,
        "exists": path.exists(),
        "pass_bgd_gate": False,
        "failure_reasons": [],
    }
    if not path.exists():
        result["failure_reasons"].append("missing BGD file")
        return result

    curve_sets = read_curve_sets(path)
    result["curve_sets"] = len(curve_sets)
    if len(curve_sets) < min_curve_sets:
        result["failure_reasons"].append(
            f"parsed curve sets {len(curve_sets)} below required {min_curve_sets}"
        )
        return result
    if len(curve_sets) < 4:
        result["failure_reasons"].append("missing required hub/shroud/LE/TE curve sets")
        return result

    hub = flatten(curve_sets[0])
    shroud = flatten(curve_sets[1])
    le = flatten(curve_sets[2])
    te = flatten(curve_sets[3])
    if not hub or not shroud or not le or not te:
        result["failure_reasons"].append("empty required BGD curve")
        return result

    hub_z = [p[0] for p in hub]
    hub_r = [p[1] for p in hub]
    shroud_z = [p[0] for p in shroud]
    shroud_r = [p[1] for p in shroud]
    le_z = [p[0] for p in le]
    le_r = [p[1] for p in le]
    te_z = [p[0] for p in te]
    te_r = [p[1] for p in te]
    max_flowpath = max(hub_r + shroud_r)
    te_span = _span(te_z)

    result.update(
        {
            "hub_points": len(hub),
            "shroud_points": len(shroud),
            "le_points": len(le),
            "te_points": len(te),
            "hub_axial_span_mm": _span(hub_z),
            "shroud_axial_span_mm": _span(shroud_z),
            "le_axial_span_mm": _span(le_z),
            "te_axial_span_mm": te_span,
            "le_radius_min_mm": min(le_r),
            "le_radius_max_mm": max(le_r),
            "te_radius_min_mm": min(te_r),
            "te_radius_max_mm": max(te_r),
            "max_flowpath_radius_mm": max_flowpath,
            "max_te_span_gate_mm": max_te_span_mm,
            "max_flowpath_radius_gate_mm": max_flowpath_radius_mm,
        }
    )

    if te_span > max_te_span_mm:
        result["failure_reasons"].append(
            f"TE/exducer axial span {te_span:.4f} mm exceeds {max_te_span_mm:.4f} mm"
        )
    if max_flowpath > max_flowpath_radius_mm:
        result["failure_reasons"].append(
            f"max flowpath radius {max_flowpath:.4f} mm exceeds {max_flowpath_radius_mm:.4f} mm"
        )
    if min(te_r) <= 0 or min(le_r) <= 0:
        result["failure_reasons"].append("non-positive LE/TE radius detected")
    if abs(max(te_r) - min(te_r)) > 1.0e-3:
        result["failure_reasons"].append(
            f"TE cross-passage radius varies by {abs(max(te_r) - min(te_r)):.4f} mm"
        )

    result["pass_bgd_gate"] = not result["failure_reasons"]
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bgd", nargs="+", type=Path)
    parser.add_argument("--max-te-span-mm", type=float, default=10.0)
    parser.add_argument("--max-flowpath-radius-mm", type=float, default=45.0)
    parser.add_argument("--min-curve-sets", type=int, default=4)
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--csv-out", type=Path)
    args = parser.parse_args()

    results = [
        audit_bgd(
            path=path,
            max_te_span_mm=args.max_te_span_mm,
            max_flowpath_radius_mm=args.max_flowpath_radius_mm,
            min_curve_sets=args.min_curve_sets,
        )
        for path in args.bgd
    ]

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="ascii")
    if args.csv_out:
        args.csv_out.parent.mkdir(parents=True, exist_ok=True)
        keys = sorted({key for result in results for key in result.keys()})
        with args.csv_out.open("w", newline="", encoding="ascii") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys)
            writer.writeheader()
            writer.writerows(results)

    for result in results:
        status = "PASS" if result["pass_bgd_gate"] else "FAIL"
        print(f"{status} {result['file']}")
        for reason in result["failure_reasons"]:
            print(f"  {reason}")

    return 1 if any(not result["pass_bgd_gate"] for result in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
