#!/usr/bin/env python
"""Create a BladeGen BGD-derived wheel preview.

This is not a CAD screenshot. It is a deterministic visual gate generated from
the plain-text BladeGen ``.bgd`` curves so a promoted candidate can be checked
for obvious blade-count and meridional/exducer issues before CFX work.
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Circle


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
    all_flow = hub + shroud
    le_z = [p[0] for p in le]
    le_r = [p[1] for p in le]
    te_z = [p[0] for p in te]
    te_r = [p[1] for p in te]
    return {
        "file": str(path),
        "label": path.stem,
        "curve_sets": len(curve_sets),
        "hub": hub,
        "shroud": shroud,
        "le": le,
        "te": te,
        "le_radius_min_mm": min(le_r),
        "le_radius_max_mm": max(le_r),
        "le_axial_span_mm": max(le_z) - min(le_z),
        "te_radius_min_mm": min(te_r),
        "te_radius_max_mm": max(te_r),
        "te_axial_span_mm": max(te_z) - min(te_z),
        "max_flowpath_radius_mm": max(p[1] for p in all_flow),
    }


def _draw_spiral_blade(
    ax,
    theta0: float,
    r0: float,
    r1: float,
    sweep_rad: float,
    color: str,
    lw: float,
    alpha: float,
    label: str | None = None,
) -> None:
    steps = 48
    xs: list[float] = []
    ys: list[float] = []
    for idx in range(steps):
        t = idx / (steps - 1)
        r = r0 + (r1 - r0) * t
        theta = theta0 + sweep_rad * (0.2 + 0.8 * t) * t
        xs.append(r * math.cos(theta))
        ys.append(r * math.sin(theta))
    ax.plot(xs, ys, color=color, lw=lw, alpha=alpha, solid_capstyle="round", label=label)


def plot_preview(row: dict[str, object], out_png: Path, main_blades: int, splitter_blades: int) -> None:
    hub = row["hub"]
    shroud = row["shroud"]
    le = row["le"]
    te = row["te"]
    le_inner = float(row["le_radius_min_mm"])
    le_outer = float(row["le_radius_max_mm"])
    te_outer = float(row["te_radius_max_mm"])
    casing_outer = float(row["max_flowpath_radius_mm"])
    main_start = max(le_inner, 0.15 * casing_outer)
    main_end = te_outer
    splitter_start = main_start + 0.42 * (main_end - main_start)

    fig = plt.figure(figsize=(14, 7.5), dpi=160)
    grid = fig.add_gridspec(1, 2, width_ratios=[1.05, 1.0])
    ax_m = fig.add_subplot(grid[0, 0])
    ax_w = fig.add_subplot(grid[0, 1])

    for pts, color, label, width in [
        (hub, "#20639b", "hub flowpath", 2.0),
        (shroud, "#d1495b", "shroud flowpath", 2.0),
        (le, "#3a7d44", "LE cross-passage", 1.8),
        (te, "#f28e2b", "TE/exducer cross-passage", 2.4),
    ]:
        z = [p[0] for p in pts]
        r = [p[1] for p in pts]
        ax_m.plot(z, r, marker="o", markersize=3, linewidth=width, label=label, color=color)
    ax_m.set_title("BGD meridional gate")
    ax_m.set_xlabel("axial coordinate, mm")
    ax_m.set_ylabel("radius, mm")
    ax_m.set_aspect("equal", adjustable="box")
    ax_m.grid(True, alpha=0.28)
    ax_m.legend(loc="best", fontsize=8)
    ax_m.text(
        0.02,
        0.02,
        f"TE axial span {float(row['te_axial_span_mm']):.3f} mm\n"
        f"max flowpath radius {casing_outer:.3f} mm",
        transform=ax_m.transAxes,
        fontsize=9,
        va="bottom",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": "#cccccc", "alpha": 0.9},
    )

    ax_w.add_patch(Circle((0, 0), casing_outer, fill=False, ec="#999999", lw=1.2, ls="--"))
    ax_w.add_patch(Circle((0, 0), main_end, fill=False, ec="#f28e2b", lw=1.5))
    ax_w.add_patch(Circle((0, 0), le_outer, fill=False, ec="#3a7d44", lw=1.2))
    ax_w.add_patch(Circle((0, 0), le_inner, fill=False, ec="#20639b", lw=1.2))
    sweep = math.radians(62)
    for idx in range(main_blades):
        theta = 2 * math.pi * idx / main_blades
        _draw_spiral_blade(
            ax_w,
            theta,
            main_start,
            main_end,
            sweep,
            "#214e7a",
            2.4,
            0.92,
            "main blades" if idx == 0 else None,
        )
    if splitter_blades:
        for idx in range(splitter_blades):
            theta = 2 * math.pi * (idx + 0.5) / splitter_blades
            _draw_spiral_blade(
                ax_w,
                theta,
                splitter_start,
                main_end * 0.985,
                sweep * 0.82,
                "#d1495b",
                1.8,
                0.82,
                "splitters" if idx == 0 else None,
            )
    ax_w.set_title(f"BGD-derived layout preview: {main_blades}+{splitter_blades}")
    ax_w.set_xlabel("mm")
    ax_w.set_ylabel("mm")
    ax_w.set_aspect("equal", adjustable="box")
    limit = casing_outer * 1.10
    ax_w.set_xlim(-limit, limit)
    ax_w.set_ylim(-limit, limit)
    ax_w.grid(True, alpha=0.18)
    ax_w.legend(loc="upper right", fontsize=8)
    ax_w.text(
        0.02,
        0.02,
        "Preview only: generated from BGD curves,\nnot a DesignModeler/CAD screenshot.",
        transform=ax_w.transAxes,
        fontsize=8,
        va="bottom",
        color="#555555",
    )

    fig.suptitle(f"{row['label']} pre-CFX geometry preview", fontsize=14)
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bgd", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--summary", type=Path, default=None)
    parser.add_argument("--main-blades", type=int, required=True)
    parser.add_argument("--splitter-blades", type=int, default=0)
    args = parser.parse_args()

    row = audit(args.bgd)
    out_png = args.out or args.bgd.with_name(f"{args.bgd.stem}_wheel_preview.png")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plot_preview(row, out_png, args.main_blades, args.splitter_blades)
    print(f"WROTE {out_png}")

    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        public_row = {k: v for k, v in row.items() if k not in {"hub", "shroud", "le", "te"}}
        public_row["main_blades"] = args.main_blades
        public_row["splitter_blades"] = args.splitter_blades
        public_row["preview"] = str(out_png)
        with args.summary.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(public_row.keys()))
            writer.writeheader()
            writer.writerow(public_row)
        print(f"WROTE {args.summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
