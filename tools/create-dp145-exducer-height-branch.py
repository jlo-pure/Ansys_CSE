import argparse
import math
import os
import re
import shutil
from pathlib import Path


def parse_points(path):
    points = []
    raw_lines = path.read_text().splitlines()
    for line in raw_lines:
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            points.append((float(parts[0]), float(parts[1]), float(parts[2])))
        except ValueError:
            pass
    return points


def write_curve(path, points):
    lines = [f"{x:16.8f} {y:16.8f} {z:16.8f}" for x, y, z in points]
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def radius(point):
    return math.hypot(point[0], point[1])


def smoothstep(value):
    x = min(1.0, max(0.0, value))
    return x * x * (3.0 - 2.0 * x)


def span_from_header(header):
    match = re.search(r"at\s+([-+0-9.]+)%", header)
    if not match:
        return 0.0
    return max(0.0, min(1.0, float(match.group(1)) / 100.0))


def transform_shroud(points, blade_exit_index, start_index, target_te_height, target_outlet_height):
    hub_te_z = 0.0
    old_te_height = hub_te_z - points[blade_exit_index][2]
    old_outlet_height = hub_te_z - points[-1][2]
    te_delta = old_te_height - target_te_height
    outlet_delta = old_outlet_height - target_outlet_height

    transformed = []
    for idx, (x, y, z) in enumerate(points):
        if idx < start_index:
            delta = 0.0
        elif idx <= blade_exit_index:
            frac = smoothstep((idx - start_index) / max(blade_exit_index - start_index, 1))
            delta = te_delta * frac
        else:
            frac = (idx - blade_exit_index) / max(len(points) - 1 - blade_exit_index, 1)
            delta = te_delta + (outlet_delta - te_delta) * frac
        transformed.append((x, y, z + delta))
    return transformed, old_te_height, old_outlet_height


def transform_profile_text(text, start_radius, te_radius, te_delta):
    output = []
    span = 0.0
    for line in text.splitlines():
        if line.startswith("# Profile"):
            span = span_from_header(line)
            output.append(line)
            continue
        parts = line.split()
        if len(parts) < 3:
            output.append(line)
            continue
        try:
            x, y, z = (float(parts[0]), float(parts[1]), float(parts[2]))
        except ValueError:
            output.append(line)
            continue
        r = math.hypot(x, y)
        frac = smoothstep((r - start_radius) / max(te_radius - start_radius, 1.0e-9))
        z_new = z + te_delta * span * frac
        suffix = ""
        if len(parts) > 3:
            suffix = " " + " ".join(parts[3:])
        output.append(f"{x:16.8f} {y:16.8f} {z_new:16.8f}{suffix}")
    return "\n".join(output) + "\n"


def patch_bgd(text, target_te_height, target_outlet_height):
    text = re.sub(
        r"(?m)^(\s*)-13\.5971(\s+32\.9899\s+0\s+81\s*)$",
        rf"\g<1>{-target_te_height:.4f}\g<2>",
        text,
    )
    text = re.sub(
        r"(?m)^(\s*)-10\.7069(\s+46\.587\s+0\s+81\s*)$",
        rf"\g<1>{-target_outlet_height:.4f}\g<2>",
        text,
    )
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-bg-dir", required=True)
    parser.add_argument("--output-bg-dir", required=True)
    parser.add_argument("--target-te-height-mm", type=float, default=7.0)
    parser.add_argument("--target-outlet-height-mm", type=float, default=6.0)
    parser.add_argument("--blend-start-index", type=int, default=60)
    parser.add_argument("--blade-exit-index", type=int, default=90)
    args = parser.parse_args()

    src = Path(args.source_bg_dir)
    dst = Path(args.output_bg_dir)
    dst.mkdir(parents=True, exist_ok=True)

    for name in ["BG.inf", "BG_hub.curve"]:
        shutil.copy2(src / name, dst / name)

    shroud = parse_points(src / "BG_shroud.curve")
    new_shroud, old_te_height, old_outlet_height = transform_shroud(
        shroud,
        blade_exit_index=args.blade_exit_index,
        start_index=args.blend_start_index,
        target_te_height=args.target_te_height_mm,
        target_outlet_height=args.target_outlet_height_mm,
    )
    write_curve(dst / "BG_shroud.curve", new_shroud)

    start_r = radius(shroud[args.blend_start_index])
    te_r = radius(shroud[args.blade_exit_index])
    te_delta = old_te_height - args.target_te_height_mm
    profile_text = (src / "BG_profile.curve").read_text(encoding="utf-8", errors="replace")
    (dst / "BG_profile.curve").write_text(
        transform_profile_text(profile_text, start_r, te_r, te_delta),
        encoding="ascii",
    )

    bgd_text = (src / "Blade.bgd").read_text(encoding="utf-8", errors="replace")
    (dst / "Blade.bgd").write_text(
        patch_bgd(bgd_text, args.target_te_height_mm, args.target_outlet_height_mm),
        encoding="ascii",
    )

    summary = (
        "DP145 exducer-height branch\n"
        f"Source: {src}\n"
        f"Output: {dst}\n"
        f"Blade exit index: {args.blade_exit_index}\n"
        f"Blend start index: {args.blend_start_index}\n"
        f"Old blade-exit height: {old_te_height:.4f} mm\n"
        f"New blade-exit height: {args.target_te_height_mm:.4f} mm\n"
        f"Old outlet height: {old_outlet_height:.4f} mm\n"
        f"New outlet height: {args.target_outlet_height_mm:.4f} mm\n"
    )
    (dst / "branch_summary.txt").write_text(summary, encoding="ascii")
    print(summary)


if __name__ == "__main__":
    main()
