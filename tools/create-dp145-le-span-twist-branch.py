import argparse
import math
import re
import shutil
from pathlib import Path


def smoothstep(value):
    x = min(1.0, max(0.0, value))
    return x * x * (3.0 - 2.0 * x)


def span_from_header(header):
    match = re.search(r"at\s+([-+0-9.]+)%", header)
    if not match:
        return 0.0
    return max(0.0, min(1.0, float(match.group(1)) / 100.0))


def rotate_xy(x, y, delta_deg):
    delta = math.radians(delta_deg)
    c = math.cos(delta)
    s = math.sin(delta)
    return x * c - y * s, x * s + y * c


def le_shape(index, count, te_index, le_extent):
    if index <= te_index:
        chord = index / max(te_index, 1)
    else:
        chord = (count - 1 - index) / max(count - 1 - te_index, 1)
    if chord <= 0.0:
        return 0.0
    if chord >= le_extent:
        return 0.0
    x = chord / le_extent
    return math.sin(math.pi * x)


def transform_profile(text, hub_load_deg, shroud_unload_deg, te_index, le_extent):
    output = []
    span = 0.0
    section_points = []

    def flush_points():
        if not section_points:
            return
        count = len(section_points)
        setting = hub_load_deg * (1.0 - span) + shroud_unload_deg * span
        for idx, original in enumerate(section_points):
            line, parsed = original
            if parsed is None:
                output.append(line)
                continue
            x, y, z, suffix = parsed
            shape = le_shape(idx, count, te_index, le_extent)
            x_new, y_new = rotate_xy(x, y, setting * shape)
            output.append(f"{x_new:16.8f} {y_new:16.8f} {z:16.8f}{suffix}")
        section_points.clear()

    for line in text.splitlines():
        if line.startswith("# Profile"):
            flush_points()
            span = span_from_header(line)
            output.append(line)
            continue
        parts = line.split()
        if len(parts) < 3:
            section_points.append((line, None))
            continue
        try:
            x, y, z = (float(parts[0]), float(parts[1]), float(parts[2]))
        except ValueError:
            section_points.append((line, None))
            continue
        suffix = ""
        if len(parts) > 3:
            suffix = " " + " ".join(parts[3:])
        section_points.append((line, (x, y, z, suffix)))
    flush_points()
    return "\n".join(output) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-bg-dir", required=True)
    parser.add_argument("--output-bg-dir", required=True)
    parser.add_argument("--hub-load-deg", type=float, default=1.0)
    parser.add_argument("--shroud-unload-deg", type=float, default=-2.0)
    parser.add_argument("--te-index", type=int, default=60)
    parser.add_argument("--le-extent", type=float, default=0.38)
    args = parser.parse_args()

    src = Path(args.source_bg_dir)
    dst = Path(args.output_bg_dir)
    dst.mkdir(parents=True, exist_ok=True)
    for name in ["BG.inf", "BG_hub.curve", "BG_shroud.curve", "Blade.bgd"]:
        shutil.copy2(src / name, dst / name)

    profile_text = (src / "BG_profile.curve").read_text(encoding="utf-8", errors="replace")
    (dst / "BG_profile.curve").write_text(
        transform_profile(
            profile_text,
            hub_load_deg=args.hub_load_deg,
            shroud_unload_deg=args.shroud_unload_deg,
            te_index=args.te_index,
            le_extent=args.le_extent,
        ),
        encoding="ascii",
    )

    summary = (
        "DP145 spanwise LE twist branch\n"
        f"Source: {src}\n"
        f"Output: {dst}\n"
        f"Hub LE load delta: {args.hub_load_deg:+.3f} deg\n"
        f"Shroud LE unload delta: {args.shroud_unload_deg:+.3f} deg\n"
        f"TE index: {args.te_index}\n"
        f"LE extent fraction: {args.le_extent:.3f}\n"
    )
    (dst / "branch_summary.txt").write_text(summary, encoding="ascii")
    print(summary)


if __name__ == "__main__":
    main()
