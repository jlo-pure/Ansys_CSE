import argparse
import math
import re
import shutil
from pathlib import Path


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


def sine_bump(distance, extent):
    if extent <= 0 or distance <= 0 or distance >= extent:
        return 0.0
    return math.sin(math.pi * distance / extent)


def le_shape(index, count, te_index, le_extent):
    if index <= te_index:
        chord = index / max(te_index, 1)
    else:
        chord = (count - 1 - index) / max(count - 1 - te_index, 1)
    return sine_bump(chord, le_extent)


def te_shape(index, count, te_index, te_extent):
    if index <= te_index:
        distance = (te_index - index) / max(te_index, 1)
    else:
        distance = (index - te_index) / max(count - 1 - te_index, 1)
    return sine_bump(distance, te_extent)


def transform_profile(
    text,
    le_hub_delta_deg,
    le_shroud_delta_deg,
    te_hub_delta_deg,
    te_shroud_delta_deg,
    te_index,
    le_extent,
    te_extent,
):
    output = []
    span = 0.0
    section_points = []

    def flush_points():
        if not section_points:
            return
        count = len(section_points)
        le_setting = le_hub_delta_deg * (1.0 - span) + le_shroud_delta_deg * span
        te_setting = te_hub_delta_deg * (1.0 - span) + te_shroud_delta_deg * span
        for idx, original in enumerate(section_points):
            line, parsed = original
            if parsed is None:
                output.append(line)
                continue
            x, y, z, suffix = parsed
            delta = le_setting * le_shape(idx, count, te_index, le_extent)
            delta += te_setting * te_shape(idx, count, te_index, te_extent)
            x_new, y_new = rotate_xy(x, y, delta)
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
    parser.add_argument("--le-hub-delta-deg", type=float, default=0.25)
    parser.add_argument("--le-shroud-delta-deg", type=float, default=-0.50)
    parser.add_argument("--te-hub-delta-deg", type=float, default=-0.10)
    parser.add_argument("--te-shroud-delta-deg", type=float, default=0.35)
    parser.add_argument("--te-index", type=int, default=60)
    parser.add_argument("--le-extent", type=float, default=0.30)
    parser.add_argument("--te-extent", type=float, default=0.22)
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
            le_hub_delta_deg=args.le_hub_delta_deg,
            le_shroud_delta_deg=args.le_shroud_delta_deg,
            te_hub_delta_deg=args.te_hub_delta_deg,
            te_shroud_delta_deg=args.te_shroud_delta_deg,
            te_index=args.te_index,
            le_extent=args.le_extent,
            te_extent=args.te_extent,
        ),
        encoding="ascii",
    )

    summary = (
        "DP145 balanced LE/TE profile branch\n"
        f"Source: {src}\n"
        f"Output: {dst}\n"
        f"LE hub delta: {args.le_hub_delta_deg:+.3f} deg\n"
        f"LE shroud delta: {args.le_shroud_delta_deg:+.3f} deg\n"
        f"TE hub delta: {args.te_hub_delta_deg:+.3f} deg\n"
        f"TE shroud delta: {args.te_shroud_delta_deg:+.3f} deg\n"
        f"TE index: {args.te_index}\n"
        f"LE extent fraction: {args.le_extent:.3f}\n"
        f"TE extent fraction: {args.te_extent:.3f}\n"
    )
    (dst / "branch_summary.txt").write_text(summary, encoding="ascii")
    print(summary)


if __name__ == "__main__":
    main()
