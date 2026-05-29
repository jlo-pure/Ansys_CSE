#!/usr/bin/env python
"""Plot and audit BladeGen BGD meridional curves.

This is a lightweight visual gate for promoted BladeGen/BladeEditor candidates
when Workbench/DesignModeler batch image export is unavailable. It reads the
plain-text BGD curve blocks and plots the first hub/shroud flowpath curves plus
the first two cross-passage curves, which normally correspond to LE and TE.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt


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


def audit(path: Path) -> dict[str, object]:
    curve_sets = read_curve_sets(path)
    if len(curve_sets) < 4:
        raise ValueError(f"{path} has only {len(curve_sets)} parsed curve sets")
    hub = flatten(curve_sets[0])
    shroud = flatten(curve_sets[1])
    le = flatten(curve_sets[2])
    te = flatten(curve_sets[3])
    te_z = [p[0] for p in te]
    te_r = [p[1] for p in te]
    le_z = [p[0] for p in le]
    le_r = [p[1] for p in le]
    return {
        "file": str(path),
        "label": path.stem,
        "curve_sets": len(curve_sets),
        "hub_points": len(hub),
        "shroud_points": len(shroud),
        "le_radius_min_mm": min(le_r),
        "le_radius_max_mm": max(le_r),
        "le_axial_span_mm": max(le_z) - min(le_z),
        "te_radius_min_mm": min(te_r),
        "te_radius_max_mm": max(te_r),
        "te_axial_span_mm": max(te_z) - min(te_z),
        "max_flowpath_radius_mm": max([p[1] for p in hub + shroud]),
        "hub": hub,
        "shroud": shroud,
        "le": le,
        "te": te,
    }


def plot_case(row: dict[str, object], out_png: Path) -> None:
    hub = row["hub"]
    shroud = row["shroud"]
    le = row["le"]
    te = row["te"]

    fig, ax = plt.subplots(figsize=(10, 7), dpi=160)
    for pts, color, label, width in [
        (hub, "#20639b", "hub flowpath", 2.0),
        (shroud, "#d1495b", "shroud flowpath", 2.0),
        (le, "#3a7d44", "LE cross-passage", 1.8),
        (te, "#f28e2b", "TE/exducer cross-passage", 2.4),
    ]:
        z = [p[0] for p in pts]
        r = [p[1] for p in pts]
        ax.plot(z, r, marker="o", markersize=3, linewidth=width, label=label, color=color)
    te_span = float(row["te_axial_span_mm"])
    te_radius = 0.5 * (float(row["te_radius_min_mm"]) + float(row["te_radius_max_mm"]))
    ax.text(
        min([p[0] for p in te]),
        te_radius,
        f"TE axial span {te_span:.2f} mm",
        fontsize=10,
        color="#9a3412",
        va="bottom",
    )
    ax.set_title(f"{row['label']} BladeGen meridional audit")
    ax.set_xlabel("axial coordinate from BGD, mm")
    ax.set_ylabel("radius from BGD, mm")
    ax.grid(True, alpha=0.28)
    ax.set_aspect("equal", adjustable="box")
    ax.legend(loc="best")
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bgd", nargs="+", type=Path)
    parser.add_argument("--out-dir", type=Path, default=Path("visuals/bladegen_bgd"))
    parser.add_argument("--summary", type=Path, default=None)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for bgd in args.bgd:
        row = audit(bgd)
        out_png = args.out_dir / f"{bgd.stem}_meridional_audit.png"
        plot_case(row, out_png)
        public_row = {k: v for k, v in row.items() if k not in {"hub", "shroud", "le", "te"}}
        public_row["plot"] = str(out_png)
        rows.append(public_row)
        print(f"WROTE {out_png}")

    summary = args.summary or (args.out_dir / "bladegen_bgd_meridional_summary.csv")
    with summary.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"WROTE {summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
