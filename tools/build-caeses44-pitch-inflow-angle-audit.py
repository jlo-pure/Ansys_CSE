import argparse
import csv
import json
import math
from pathlib import Path


def read_rows(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def as_float(row, key, default=None):
    value = row.get(key)
    if value in (None, ""):
        return default
    return float(value)


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def round_or_none(value, digits=6):
    if value is None:
        return None
    return round(float(value), digits)


def classify_margin(angle_margin_deg, pitch_margin_in):
    if angle_margin_deg is None or pitch_margin_in is None:
        return "unknown"
    if angle_margin_deg < -0.5 or pitch_margin_in < -0.25:
        return "towed_or_negative_incidence_risk"
    if angle_margin_deg <= 0.5:
        return "near_neutral"
    if angle_margin_deg <= 4.0:
        return "positive_propulsive_margin"
    return "high_positive_margin"


def weighted_mean(rows, value_key, weight_key="chordMm", min_r=0.5, max_r=0.95):
    total = 0.0
    accum = 0.0
    for row in rows:
        r = row.get("rOverR")
        value = row.get(value_key)
        weight = row.get(weight_key)
        if r is None or value is None or weight is None:
            continue
        if min_r <= float(r) <= max_r and float(weight) > 0.0:
            accum += float(value) * float(weight)
            total += float(weight)
    return accum / total if total else None


def build_case(label, rows, rpm, speed_mph, diameter_in):
    advance_per_rev_in = speed_mph * 1056.0 / rpm
    n_rev_s = rpm / 60.0
    speed_mps = speed_mph * 0.44704
    omega_rad_s = 2.0 * math.pi * n_rev_s
    diameter_m = diameter_in * 0.0254
    j = speed_mps / (n_rev_s * diameter_m)

    out_rows = []
    for row in rows:
        r_over_r = as_float(row, "rOverR")
        pitch_in = as_float(row, "pitchIn")
        chord_mm = as_float(row, "chordMm")
        pitch_angle_deg = as_float(row, "pitchAngleDeg")
        advance_angle_deg = as_float(row, "advanceAngleDeg")
        if r_over_r is None or pitch_in is None:
            continue
        if pitch_angle_deg is None or advance_angle_deg is None:
            radius_in = 0.5 * diameter_in * r_over_r
            pitch_angle_deg = math.degrees(math.atan(pitch_in / (2.0 * math.pi * radius_in)))
            advance_angle_deg = math.degrees(math.atan(advance_per_rev_in / (2.0 * math.pi * radius_in)))
        pitch_margin_in = pitch_in - advance_per_rev_in
        angle_margin_deg = pitch_angle_deg - advance_angle_deg
        zero_slip_speed_mph = pitch_in * rpm / 1056.0
        slip_pct_local = 100.0 * pitch_margin_in / pitch_in if pitch_in else None
        out_rows.append(
            {
                "case": label,
                "rOverR": round_or_none(r_over_r, 4),
                "pitchIn": round_or_none(pitch_in, 4),
                "advancePerRevIn": round_or_none(advance_per_rev_in, 4),
                "pitchMinusAdvanceIn": round_or_none(pitch_margin_in, 4),
                "zeroSlipSpeedMph": round_or_none(zero_slip_speed_mph, 3),
                "targetSpeedMph": round_or_none(speed_mph, 3),
                "localSlipPct": round_or_none(slip_pct_local, 3),
                "pitchAngleDeg": round_or_none(pitch_angle_deg, 4),
                "advanceAngleDeg": round_or_none(advance_angle_deg, 4),
                "pitchMinusAdvanceDeg": round_or_none(angle_margin_deg, 4),
                "chordMm": round_or_none(chord_mm, 3),
                "classification": classify_margin(angle_margin_deg, pitch_margin_in),
            }
        )
    main_span = [row for row in out_rows if 0.5 <= float(row["rOverR"]) <= 0.95]
    negative_main = [row for row in main_span if row["classification"] == "towed_or_negative_incidence_risk"]
    summary = {
        "case": label,
        "stationCount": len(out_rows),
        "mainSpanStationCount": len(main_span),
        "negativeMainSpanStationCount": len(negative_main),
        "chordWeightedMainSpanPitchMinusAdvanceDeg": round_or_none(weighted_mean(out_rows, "pitchMinusAdvanceDeg"), 4),
        "chordWeightedMainSpanPitchMinusAdvanceIn": round_or_none(weighted_mean(out_rows, "pitchMinusAdvanceIn"), 4),
        "minPitchMinusAdvanceDeg": round_or_none(min((row["pitchMinusAdvanceDeg"] for row in out_rows), default=None), 4),
        "maxPitchMinusAdvanceDeg": round_or_none(max((row["pitchMinusAdvanceDeg"] for row in out_rows), default=None), 4),
        "minZeroSlipSpeedMph": round_or_none(min((row["zeroSlipSpeedMph"] for row in out_rows), default=None), 3),
        "maxZeroSlipSpeedMph": round_or_none(max((row["zeroSlipSpeedMph"] for row in out_rows), default=None), 3),
        "mainSpanClassifications": sorted(set(row["classification"] for row in main_span)),
    }
    operating = {
        "rpm": rpm,
        "speedMph": speed_mph,
        "advancePerRevIn": advance_per_rev_in,
        "diameterIn": diameter_in,
        "advanceRatioJ": j,
        "nRevS": n_rev_s,
        "omegaRadS": omega_rad_s,
    }
    return operating, out_rows, summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old-section-csv", required=True)
    parser.add_argument("--repaired-section-csv", required=True)
    parser.add_argument("--output-stem", required=True)
    parser.add_argument("--rpm", type=float, default=1520.0)
    parser.add_argument("--speed-mph", type=float, default=29.0)
    parser.add_argument("--diameter-in", type=float, default=15.0)
    args = parser.parse_args()

    operating_old, old_rows, old_summary = build_case(
        "pre_repair_pitch19p2_at_70R",
        read_rows(args.old_section_csv),
        args.rpm,
        args.speed_mph,
        args.diameter_in,
    )
    operating_new, new_rows, new_summary = build_case(
        "repaired_pitch23_at_70R",
        read_rows(args.repaired_section_csv),
        args.rpm,
        args.speed_mph,
        args.diameter_in,
    )
    output_stem = Path(args.output_stem)
    output_stem.parent.mkdir(parents=True, exist_ok=True)
    rows = old_rows + new_rows
    summary = {
        "status": "PITCH_INFLOW_ANGLE_AUDIT_COMPLETE",
        "operatingPoint": operating_new,
        "cases": [old_summary, new_summary],
        "finding": [
            "The pre-repair CAESES pitch curve is below the 29 mph / 1520 rpm advance per revolution across the main blade, so the incoming water helix is faster than the local geometric pitch over most stations.",
            "The repaired curve restores positive main-span pitch margin from roughly 0.5R through 0.95R, so the old low-pitch/towed-regime explanation is real but does not by itself explain the still-high repaired MRF load.",
            "This is a geometric/BEM-style precheck only. Induced velocity, camber, viscous effects, and local 3D flow still require CFD, but this audit is the correct sanity gate before spending more MRF compute.",
        ],
        "decision": [
            "Do not use the pre-repair branch for CFD ranking.",
            "Keep the repaired pitch23 branch as the source-pitch baseline, but continue setup diagnostics because the repaired MRF smoke remains nonphysical.",
            "The next diagnostic should vary omega/flow sign and/or inspect blade handedness while holding the repaired geometry fixed.",
        ],
    }

    json_path = output_stem.with_suffix(".json")
    csv_path = output_stem.with_suffix(".csv")
    md_path = output_stem.with_suffix(".md")
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES 15x23p Pitch-Inflow Angle Audit - 2026-05-29",
        "",
        f"Status: `{summary['status']}`",
        "",
        "## Operating Point",
        "",
        f"- Target speed: `{args.speed_mph} mph`",
        f"- Propeller speed: `{args.rpm} rpm`",
        f"- Advance per revolution: `{operating_new['advancePerRevIn']:.4f} in/rev`",
        f"- Advance ratio J: `{operating_new['advanceRatioJ']:.6f}`",
        "",
        "## Case Summary",
        "",
        "| Case | Main-span negative stations | Chord-weighted margin deg | Chord-weighted margin in | Zero-slip speed range mph | Decision |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for item in summary["cases"]:
        if item["case"] == "pre_repair_pitch19p2_at_70R":
            decision = "Reject: water advance exceeds local pitch over the main blade."
        else:
            decision = "Accept source pitch: main-span pitch margin is positive, but CFD setup still fails."
        lines.append(
            f"| `{item['case']}` | `{item['negativeMainSpanStationCount']}/{item['mainSpanStationCount']}` | "
            f"`{item['chordWeightedMainSpanPitchMinusAdvanceDeg']}` | "
            f"`{item['chordWeightedMainSpanPitchMinusAdvanceIn']}` | "
            f"`{item['minZeroSlipSpeedMph']}-{item['maxZeroSlipSpeedMph']}` | {decision} |"
        )
    lines.extend(
        [
            "",
            "## Station Detail",
            "",
            "| Case | r/R | pitch in | advance in | zero-slip mph | pitch-advance deg | classification |",
            "|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    for row in rows:
        lines.append(
            f"| `{row['case']}` | `{row['rOverR']}` | `{row['pitchIn']}` | "
            f"`{row['advancePerRevIn']}` | `{row['zeroSlipSpeedMph']}` | "
            f"`{row['pitchMinusAdvanceDeg']}` | `{row['classification']}` |"
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- The pre-repair branch was effectively being advanced faster than its local geometric pitch over the useful blade span. That can make the prop behave like it is being driven/towed by the flow rather than cleanly loading as a 23P propeller.",
            "- The repaired branch removes that specific low-pitch defect over the main span, but the repaired MRF smoke still has nonphysical load and y+, so the remaining blocker is probably setup/handedness/sign/wall-treatment rather than only pitch magnitude.",
            "- This is an industry-standard pre-CFD sanity check: compare local geometric helix angle against the inflow helix angle before trusting force coefficients.",
        ]
    )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
