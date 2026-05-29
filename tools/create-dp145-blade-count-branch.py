import argparse
import re
import shutil
from pathlib import Path


def patch_inf(text, blade_count):
    text = re.sub(
        r"(?m)^Number of Blade Sets:\s*\d+\s*$",
        f"Number of Blade Sets: {blade_count}",
        text,
    )
    return text


def patch_bgd(text, old_count, blade_count):
    lines = text.splitlines()
    replaced = False
    for index, line in enumerate(lines):
        if line.strip() == str(old_count):
            lines[index] = str(blade_count)
            replaced = True
            break
    if not replaced:
        raise ValueError(f"Could not find standalone old blade count {old_count} in Blade.bgd")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-bg-dir", required=True)
    parser.add_argument("--output-bg-dir", required=True)
    parser.add_argument("--old-count", type=int, default=16)
    parser.add_argument("--blade-count", type=int, required=True)
    args = parser.parse_args()

    src = Path(args.source_bg_dir)
    dst = Path(args.output_bg_dir)
    dst.mkdir(parents=True, exist_ok=True)

    for name in ["BG_hub.curve", "BG_shroud.curve", "BG_profile.curve"]:
        shutil.copy2(src / name, dst / name)

    inf_text = (src / "BG.inf").read_text(encoding="utf-8", errors="replace")
    (dst / "BG.inf").write_text(patch_inf(inf_text, args.blade_count), encoding="ascii")

    bgd_text = (src / "Blade.bgd").read_text(encoding="utf-8", errors="replace")
    (dst / "Blade.bgd").write_text(
        patch_bgd(bgd_text, args.old_count, args.blade_count),
        encoding="ascii",
    )

    summary = (
        "DP145 blade-count branch\n"
        f"Source: {src}\n"
        f"Output: {dst}\n"
        f"Old blade count: {args.old_count}\n"
        f"New blade count: {args.blade_count}\n"
        "Splitter blades: none\n"
    )
    (dst / "branch_summary.txt").write_text(summary, encoding="ascii")
    print(summary)


if __name__ == "__main__":
    main()
