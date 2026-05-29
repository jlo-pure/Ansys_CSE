import argparse
import math
import re
import shutil
from pathlib import Path


def smoothstep(value):
    x = min(1.0, max(0.0, value))
    return x * x * (3.0 - 2.0 * x)


def radius(point):
    return math.hypot(point[0], point[1])


def scale_xy_to_radius(x, y, new_radius):
    old_radius = math.hypot(x, y)
    if old_radius <= 1.0e-12:
        return new_radius, 0.0
    scale = new_radius / old_radius
    return x * scale, y * scale


def parse_points(path):
    points = []
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            points.append((float(parts[0]), float(parts[1]), float(parts[2])))
        except ValueError:
            pass
    return points


def write_curve(path, points):
    path.write_text(
        "\n".join(f"{x:16.8f} {y:16.8f} {z:16.8f}" for x, y, z in points) + "\n",
        encoding="ascii",
    )


def span_from_header(header):
    match = re.search(r"at\s+([-+0-9.]+)%", header)
    if not match:
        return 0.0
    return max(0.0, min(1.0, float(match.group(1)) / 100.0))


def open_shroud_curve(points, open_fraction, hold_to_index, blend_end_index):
    base_radius = radius(points[0])
    max_delta = base_radius * open_fraction
    transformed = []
    for idx, (x, y, z) in enumerate(points):
        if idx <= hold_to_index:
            delta = max_delta
        elif idx >= blend_end_index:
            delta = 0.0
        else:
            frac = (idx - hold_to_index) / max(blend_end_index - hold_to_index, 1)
            delta = max_delta * (1.0 - smoothstep(frac))
        r_new = radius((x, y, z)) + delta
        x_new, y_new = scale_xy_to_radius(x, y, r_new)
        transformed.append((x_new, y_new, z))
    return transformed, base_radius, base_radius + max_delta


def open_profile_text(text, inlet_radius, exit_radius, open_fraction):
    max_delta = inlet_radius * open_fraction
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
        frontness = 1.0 - smoothstep((r - inlet_radius) / max(exit_radius - inlet_radius, 1.0e-9))
        delta = max_delta * span * frontness
        x_new, y_new = scale_xy_to_radius(x, y, r + delta)
        suffix = ""
        if len(parts) > 3:
            suffix = " " + " ".join(parts[3:])
        output.append(f"{x_new:16.8f} {y_new:16.8f} {z:16.8f}{suffix}")
    return "\n".join(output) + "\n"


def patch_bgd(text, old_inlet_radius, new_inlet_radius):
    return re.sub(
        rf"(?m)(\s[-+0-9.]+\s+){old_inlet_radius:.4f}(\s+0\s+8[01]\s*)$",
        rf"\g<1>{new_inlet_radius:.4f}\g<2>",
        text,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-bg-dir", required=True)
    parser.add_argument("--output-bg-dir", required=True)
    parser.add_argument("--open-fraction", type=float, default=0.04)
    parser.add_argument("--hold-to-index", type=int, default=35)
    parser.add_argument("--blend-end-index", type=int, default=90)
    args = parser.parse_args()

    src = Path(args.source_bg_dir)
    dst = Path(args.output_bg_dir)
    dst.mkdir(parents=True, exist_ok=True)

    for name in ["BG.inf", "BG_hub.curve"]:
        shutil.copy2(src / name, dst / name)

    shroud = parse_points(src / "BG_shroud.curve")
    new_shroud, old_inlet_radius, new_inlet_radius = open_shroud_curve(
        shroud,
        open_fraction=args.open_fraction,
        hold_to_index=args.hold_to_index,
        blend_end_index=args.blend_end_index,
    )
    write_curve(dst / "BG_shroud.curve", new_shroud)

    exit_radius = radius(shroud[args.blend_end_index])
    profile_text = (src / "BG_profile.curve").read_text(encoding="utf-8", errors="replace")
    (dst / "BG_profile.curve").write_text(
        open_profile_text(profile_text, old_inlet_radius, exit_radius, args.open_fraction),
        encoding="ascii",
    )

    bgd_text = (src / "Blade.bgd").read_text(encoding="utf-8", errors="replace")
    (dst / "Blade.bgd").write_text(
        patch_bgd(bgd_text, old_inlet_radius, new_inlet_radius),
        encoding="ascii",
    )

    summary = (
        "DP145 inducer-open branch\n"
        f"Source: {src}\n"
        f"Output: {dst}\n"
        f"Open fraction: {100.0 * args.open_fraction:.2f}%\n"
        f"Old inlet shroud radius: {old_inlet_radius:.4f} mm\n"
        f"New inlet shroud radius: {new_inlet_radius:.4f} mm\n"
        f"Hold to index: {args.hold_to_index}\n"
        f"Blend end index: {args.blend_end_index}\n"
    )
    (dst / "branch_summary.txt").write_text(summary, encoding="ascii")
    print(summary)


if __name__ == "__main__":
    main()
