#!/usr/bin/env python
"""Create a controlled R4BGD11 BladeGen outlet-extension package.

This is a setup-repair tool, not an aerodynamic geometry optimizer. It preserves
the blade LE/TE and profile data and extends only the post-TE radial outlet
tail in the exported BladeGen/TurboGrid package so CFX can put the pressure
boundary farther downstream.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path


PACKAGE_FILES = ["Blade.bgd", "BG.inf", "BG_hub.curve", "BG_shroud.curve", "BG_profile.curve"]


def read_xyz(path: Path) -> list[list[float]]:
    rows: list[list[float]] = []
    for line in path.read_text(encoding="ascii", errors="replace").splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        rows.append([float(parts[0]), float(parts[1]), float(parts[2])])
    return rows


def write_xyz(path: Path, rows: list[list[float]]) -> None:
    text = "".join(f"{x:16.8f}{y:16.8f}{z:16.8f}\n" for x, y, z in rows)
    path.write_text(text, encoding="ascii")


def radius(row: list[float]) -> float:
    return math.hypot(row[0], row[1])


def set_radius_preserve_angle(row: list[float], new_radius: float) -> list[float]:
    r = radius(row)
    if r <= 0:
        return [new_radius, 0.0, row[2]]
    scale = new_radius / r
    return [row[0] * scale, row[1] * scale, row[2]]


def extend_curve_tail(
    rows: list[list[float]],
    exit_index: int,
    target_outlet_radius_mm: float,
    outlet_z: float | None,
) -> tuple[list[list[float]], dict[str, float]]:
    if exit_index < 0 or exit_index >= len(rows) - 1:
        raise ValueError(f"exit_index {exit_index} is outside curve point range")
    start = rows[exit_index]
    old_outlet = rows[-1]
    start_radius = radius(start)
    old_outlet_radius = radius(old_outlet)
    if target_outlet_radius_mm <= start_radius:
        raise ValueError(
            f"target outlet radius {target_outlet_radius_mm:.4f} must exceed TE radius {start_radius:.4f}"
        )
    if outlet_z is None:
        outlet_z = old_outlet[2]

    n_tail = len(rows) - exit_index - 1
    out = [row[:] for row in rows]
    for idx in range(exit_index, len(rows)):
        frac = (idx - exit_index) / n_tail
        new_r = start_radius + frac * (target_outlet_radius_mm - start_radius)
        new_z = start[2] + frac * (outlet_z - start[2])
        out[idx] = set_radius_preserve_angle(rows[idx], new_r)
        out[idx][2] = new_z
    return out, {
        "start_radius_mm": start_radius,
        "old_outlet_radius_mm": old_outlet_radius,
        "new_outlet_radius_mm": target_outlet_radius_mm,
        "old_outlet_z_mm": old_outlet[2],
        "new_outlet_z_mm": outlet_z,
    }


def patch_bgd_text(
    text: str,
    old_outlet_radius: float,
    target_outlet_radius: float,
    old_shroud_outlet_z: float,
    target_shroud_outlet_z: float,
) -> str:
    old_r = f"{old_outlet_radius:.4f}"
    new_r = f"{target_outlet_radius:.4f}".rstrip("0").rstrip(".")
    old_z = f"{old_shroud_outlet_z:.4f}"
    new_z = f"{target_shroud_outlet_z:.4f}".rstrip("0").rstrip(".")
    patched = text
    patched = patched.replace(f"\t0 {old_r} 0 81", f"\t0 {new_r} 0 81")
    patched = patched.replace(f"\t{old_z} {old_r} 0 81", f"\t{new_z} {new_r} 0 81")
    patched = patched.replace(f"\t0 {old_r} 1 65", f"\t0 {new_r} 1 65")
    patched = patched.replace(f"\t{old_z} {old_r} 1 65", f"\t{new_z} {new_r} 1 65")
    return patched


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-bg-dir", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--target-outlet-radius-mm", type=float, default=50.0)
    parser.add_argument("--exit-index", type=int, default=90)
    parser.add_argument(
        "--shroud-outlet-z-mm",
        type=float,
        default=None,
        help="Defaults to preserving the source shroud outlet axial coordinate.",
    )
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for name in PACKAGE_FILES:
        src = args.source_bg_dir / name
        if not src.exists():
            raise FileNotFoundError(src)
        shutil.copy2(src, args.out_dir / name)

    hub_path = args.out_dir / "BG_hub.curve"
    shroud_path = args.out_dir / "BG_shroud.curve"
    bgd_path = args.out_dir / "Blade.bgd"

    hub_rows = read_xyz(hub_path)
    shroud_rows = read_xyz(shroud_path)
    if len(hub_rows) != len(shroud_rows):
        raise ValueError("hub/shroud curve point counts differ")

    old_outlet_radius = radius(hub_rows[-1])
    old_shroud_outlet_z = shroud_rows[-1][2]
    shroud_outlet_z = old_shroud_outlet_z if args.shroud_outlet_z_mm is None else args.shroud_outlet_z_mm

    hub_new, hub_meta = extend_curve_tail(
        hub_rows,
        exit_index=args.exit_index,
        target_outlet_radius_mm=args.target_outlet_radius_mm,
        outlet_z=hub_rows[-1][2],
    )
    shroud_new, shroud_meta = extend_curve_tail(
        shroud_rows,
        exit_index=args.exit_index,
        target_outlet_radius_mm=args.target_outlet_radius_mm,
        outlet_z=shroud_outlet_z,
    )

    write_xyz(hub_path, hub_new)
    write_xyz(shroud_path, shroud_new)
    bgd_path.write_text(
        patch_bgd_text(
            bgd_path.read_text(encoding="ascii", errors="replace"),
            old_outlet_radius=old_outlet_radius,
            target_outlet_radius=args.target_outlet_radius_mm,
            old_shroud_outlet_z=old_shroud_outlet_z,
            target_shroud_outlet_z=shroud_outlet_z,
        ),
        encoding="ascii",
    )

    summary = {
        "source_bg_dir": str(args.source_bg_dir),
        "out_dir": str(args.out_dir),
        "exit_index": args.exit_index,
        "target_outlet_radius_mm": args.target_outlet_radius_mm,
        "hub": hub_meta,
        "shroud": shroud_meta,
        "intent": "numerical downstream outlet extension only; LE/TE/profile retained",
    }
    (args.out_dir / "outlet_extension_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="ascii",
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
