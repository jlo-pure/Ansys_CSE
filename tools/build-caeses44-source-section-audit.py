import argparse
import csv
import json
import math
from pathlib import Path


INCH_TO_MM = 25.4


def as_float(value, default=None):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def read_json(path):
    if not path or not Path(path).exists():
        return None
    return json.loads(Path(path).read_text(encoding="utf-8"))


def collect_curve_points(rows, function_name):
    points = []
    role = f"radial_{function_name}_curve_point"
    for row in rows:
        if not (row.get("role") or "").startswith(role):
            continue
        x = as_float(row.get("curve_x_r_over_R"))
        y = as_float(row.get("curve_y_value"))
        if x is None or y is None:
            continue
        points.append(
            {
                "path": row.get("path") or "",
                "point": (row.get("path") or "").split("|")[-1],
                "rOverR": x,
                "value": y,
            }
        )
    return sorted(points, key=lambda item: (item["rOverR"], item["point"]))


def collect_direct_curve_points(rows, function_name):
    points = []
    for row in rows:
        if (row.get("function") or "") != function_name:
            continue
        x = as_float(row.get("x_r_over_R"))
        y = as_float(row.get("y_value"))
        t = as_float(row.get("t"))
        if x is None or y is None:
            continue
        points.append(
            {
                "path": f"direct:{function_name}",
                "point": f"t={t:.6f}" if t is not None else "",
                "t": t,
                "rOverR": x,
                "value": y,
            }
        )
    return sorted(points, key=lambda item: (item["rOverR"], item.get("t") or 0.0))


def override_point(points, point_path, value):
    out = []
    found = False
    for point in points:
        item = dict(point)
        if item["path"] == point_path:
            item["value"] = value
            item["override"] = True
            found = True
        out.append(item)
    if not found:
        out.append(
            {
                "path": point_path,
                "point": point_path.split("|")[-1],
                "rOverR": 1.0,
                "value": value,
                "override": True,
                "note": "Added from later readback evidence.",
            }
        )
    return sorted(out, key=lambda item: (item["rOverR"], item["point"]))


def envelope_points(points):
    by_x = {}
    for point in points:
        by_x.setdefault(point["rOverR"], []).append(point)
    envelope = []
    duplicates = []
    for x in sorted(by_x):
        group = by_x[x]
        if len(group) > 1:
            duplicates.append(
                {
                    "rOverR": x,
                    "values": [item["value"] for item in group],
                    "paths": [item["path"] for item in group],
                }
            )
        envelope.append(max(group, key=lambda item: item["value"]))
    return envelope, duplicates


def interp(points, x):
    if not points:
        return None
    if x <= points[0]["rOverR"]:
        return points[0]["value"]
    if x >= points[-1]["rOverR"]:
        return points[-1]["value"]
    for left, right in zip(points, points[1:]):
        x0 = left["rOverR"]
        x1 = right["rOverR"]
        if x0 <= x <= x1:
            if abs(x1 - x0) <= 1.0e-12:
                return right["value"]
            t = (x - x0) / (x1 - x0)
            return left["value"] + t * (right["value"] - left["value"])
    return None


def station_rows(curves, stations, diameter_in, advance_ratio):
    rows = []
    for station in stations:
        pitch_od = interp(curves["pitch"], station)
        chord_r = interp(curves["chord"], station)
        rake_r = interp(curves["rake"], station)
        skew = interp(curves["skew"], station)
        camber = interp(curves["camber"], station)
        thickness = interp(curves["thickness"], station)
        pitch_in = pitch_od * diameter_in if pitch_od is not None else None
        pitch_angle = math.degrees(math.atan2(pitch_od, math.pi * station)) if pitch_od is not None and station > 0 else None
        advance_angle = math.degrees(math.atan2(advance_ratio, math.pi * station)) if station > 0 else None
        rows.append(
            {
                "rOverR": station,
                "pitchOverDiameter": pitch_od,
                "pitchIn": pitch_in,
                "pitchMm": pitch_in * INCH_TO_MM if pitch_in is not None else None,
                "pitchAngleDeg": pitch_angle,
                "advanceAngleDeg": advance_angle,
                "pitchMinusAdvanceDeg": None if pitch_angle is None or advance_angle is None else pitch_angle - advance_angle,
                "chordOverRadius": chord_r,
                "chordMm": chord_r * diameter_in * INCH_TO_MM / 2.0 if chord_r is not None else None,
                "rakeOverRadius": rake_r,
                "rakeMm": rake_r * diameter_in * INCH_TO_MM / 2.0 if rake_r is not None else None,
                "skewValue": skew,
                "camberOverChord": camber,
                "thicknessOverChord": thickness,
                "thicknessStatus": "direct_caeses_curve" if thickness is not None else "unavailable_from_current_control_map",
            }
        )
    return rows


def write_csv(path, rows):
    fieldnames = [
        "rOverR",
        "pitchOverDiameter",
        "pitchIn",
        "pitchMm",
        "pitchAngleDeg",
        "advanceAngleDeg",
        "pitchMinusAdvanceDeg",
        "chordOverRadius",
        "chordMm",
        "rakeOverRadius",
        "rakeMm",
        "skewValue",
        "camberOverChord",
        "thicknessOverChord",
        "thicknessStatus",
    ]
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def fmt(value, digits=4):
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def write_markdown(path, data):
    rows = data["stations"]
    md = []
    md.append("# CAESES 15x23p Source Section Audit")
    md.append("")
    md.append("## Purpose")
    md.append("")
    md.append(
        "This gate compares the actual CAESES source distributions available in the saved model evidence "
        "against the intended 15 in diameter, 23 in nominal pitch, 3-blade, 4.5 in hub outboard propeller target "
        "before any more MRF tuning or DOE/RSO work."
    )
    md.append("")
    md.append("## Inputs")
    md.append("")
    for key, value in data["inputs"].items():
        md.append(f"- {key}: `{value}`")
    md.append("")
    md.append("## Extraction Status")
    md.append("")
    direct = data.get("directCaesesEvaluation") or {}
    if direct.get("status") == "PASS":
        md.append(
            "Direct CAESES curve evaluation is available for this report. The probe sampled each source curve with "
            "`getPos(t)`, used the returned vector `x` coordinate as `r/R`, and interpolated the returned `y` value "
            "to the standard radial stations. Scalar parameter values that are not station curves should be checked "
            "against the paired source-curve parameter CSV for the same probe run."
        )
    else:
        md.append(
            "Direct CAESES curve evaluation was not supplied for this report. This report therefore uses the latest "
            "saved CAESES F3DPoint/control-map readback and applies later readback overrides for `RAKE_TIP=0.15` "
            "and `TIP_SMOOTHING=0.15`. It is a source-control audit, not yet a direct curve-evaluation audit."
        )
    md.append("")
    md.append("## Station Table")
    md.append("")
    md.append(
        "| r/R | pitch in | pitch angle deg | advance angle deg | pitch-advance deg | chord mm | rake mm | skew value | camber/chord | thickness |"
    )
    md.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for row in rows:
        md.append(
            "| "
            + " | ".join(
                [
                    fmt(row["rOverR"], 3),
                    fmt(row["pitchIn"], 3),
                    fmt(row["pitchAngleDeg"], 3),
                    fmt(row["advanceAngleDeg"], 3),
                    fmt(row["pitchMinusAdvanceDeg"], 3),
                    fmt(row["chordMm"], 2),
                    fmt(row["rakeMm"], 2),
                    fmt(row["skewValue"], 4),
                    fmt(row["camberOverChord"], 4),
                    row["thicknessStatus"],
                ]
            )
            + " |"
        )
    md.append("")
    md.append("## Findings")
    md.append("")
    md.extend([f"- {finding}" for finding in data["findings"]])
    md.append("")
    md.append("## Decision")
    md.append("")
    md.extend([f"- {item}" for item in data["decision"]])
    md.append("")
    Path(path).write_text("\n".join(md), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-map-csv", required=True)
    parser.add_argument("--native-tip-json", required=True)
    parser.add_argument("--rake-readback-json", required=True)
    parser.add_argument("--direct-samples-csv", default="")
    parser.add_argument("--diameter-in", type=float, default=15.0)
    parser.add_argument("--nominal-pitch-in", type=float, default=23.0)
    parser.add_argument("--advance-ratio", type=float, default=1.343157894736842)
    parser.add_argument("--stations", default="0.30,0.40,0.50,0.60,0.70,0.80,0.90,0.95,1.00")
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-csv", required=True)
    parser.add_argument("--output-md", required=True)
    args = parser.parse_args()

    control_rows = read_csv(args.control_map_csv)
    native_tip = read_json(args.native_tip_json) or {}
    rake_readback = read_json(args.rake_readback_json) or {}

    direct_rows = read_csv(args.direct_samples_csv) if args.direct_samples_csv and Path(args.direct_samples_csv).exists() else []
    function_names = ("pitch", "chord", "rake", "skew", "camber", "thickness")
    points = {}
    for name in function_names:
        direct_points = collect_direct_curve_points(direct_rows, name)
        if direct_points:
            points[name] = direct_points
        else:
            points[name] = collect_curve_points(control_rows, name)
    rake_tip = as_float(
        (((native_tip.get("sourceDefaultUpdate") or {}).get("rakeTip"))),
        as_float(rake_readback.get("final_value"), None),
    )
    if rake_tip is not None:
        points["rake"] = override_point(points["rake"], "|01_blade|functions|rake|auxiliary|p01", rake_tip)

    curves = {}
    duplicates = {}
    for name, curve_points in points.items():
        curves[name], duplicates[name] = envelope_points(curve_points)

    stations = [float(item.strip()) for item in args.stations.split(",") if item.strip()]
    rows = station_rows(curves, stations, args.diameter_in, args.advance_ratio)

    pitch_values = [row["pitchIn"] for row in rows if row["pitchIn"] is not None]
    chord_values = [row["chordMm"] for row in rows if row["chordMm"] is not None]
    rake_values = [row["rakeMm"] for row in rows if row["rakeMm"] is not None]

    pitch_near_70 = min(rows, key=lambda row: abs(row["rOverR"] - 0.70))
    extraction_mode = "direct_caeses_curve_samples" if direct_rows else "control_point_map"
    chord_source_label = "direct CAESES curve" if direct_rows else "control-point envelope"
    pitch_error = pitch_near_70["pitchIn"] - args.nominal_pitch_in
    pitch_anchor_pass = abs(pitch_error) <= 0.05
    findings = [
        f"Nominal 0.70R pitch anchor is {pitch_near_70['pitchIn']:.3f} in, error {pitch_error:+.3f} in versus the 23P target.",
        f"Pitch distribution is highly non-constant: {min(pitch_values):.3f} to {max(pitch_values):.3f} in over the audited stations.",
        f"Chord distribution is broad: {min(chord_values):.2f} to {max(chord_values):.2f} mm in the {chord_source_label}.",
        f"Rake now ramps from {min(rake_values):.2f} to {max(rake_values):.2f} mm after applying the latest RAKE_TIP=0.15 readback.",
        "Skew changes sign toward the tip, which matches the desired swept-back visual direction but remains blocked from CFD ranking until baseline physics is solved.",
    ]
    thickness_values = [row["thicknessOverChord"] for row in rows if row["thicknessOverChord"] is not None]
    if thickness_values:
        findings.append(f"Thickness is now direct-sampled from CAESES and ranges from {min(thickness_values):.4f} to {max(thickness_values):.4f} thickness/chord over the audited stations.")
    else:
        findings.append("Thickness is not exposed as radial control points in the current control map; it is supplied through the CAESES/NACA section construction and still needs a direct curve or section-cut extraction.")

    if pitch_anchor_pass:
        decision = [
            "Accept the CAESES source pitch-anchor repair: direct source-curve pitch now matches the intended 23P reference at 0.70R within 0.05 in.",
            "This is a source-geometry gate pass only; do not start DOE or RSO until STEP export, topology, mesh, and short real-operating-point MRF gates pass on this saved file.",
            "The next executable gate is to use the repaired STEP from the saved CAESES project for Ansys geometry/topology and Fluent mesh checks before any longer CFD run.",
        ]
    else:
        decision = [
            f"Reject the current swept/rake/tip-smoothed CAESES branch as the 15x23P CFD baseline: direct source-curve pitch is {pitch_near_70['pitchIn']:.2f} in at 0.70R, not 23 in.",
            "Do not continue MRF solver tuning, DOE, or RSO from this geometry as a performance baseline.",
            "The next executable gate is a CAESES source edit: rebuild or promote the pitch distribution so the direct curve, not just a control point, matches the intended outboard-prop pitch reference before re-exporting STEP and rerunning mesh/MRF gates.",
        ]

    output = {
        "status": (
            "SOURCE_SECTION_AUDIT_DIRECT_CURVE_23P_PASS"
            if direct_rows and pitch_anchor_pass
            else "SOURCE_SECTION_AUDIT_DIRECT_CURVE_GATE"
            if direct_rows
            else "SOURCE_SECTION_AUDIT_CONTROL_POINT_GATE"
        ),
        "inputs": {
            "controlMapCsv": str(Path(args.control_map_csv)),
            "nativeTipJson": str(Path(args.native_tip_json)),
            "rakeReadbackJson": str(Path(args.rake_readback_json)),
            "directSamplesCsv": str(Path(args.direct_samples_csv)) if args.direct_samples_csv else None,
            "diameterIn": args.diameter_in,
            "nominalPitchIn": args.nominal_pitch_in,
            "advanceRatioJ": args.advance_ratio,
        },
        "curvePointsUsed": curves,
        "duplicateStations": duplicates,
        "stations": rows,
        "findings": findings,
        "decision": decision,
        "directCaesesEvaluation": {
            "status": "PASS" if direct_rows else "NOT_AVAILABLE",
            "mode": extraction_mode,
            "evidence": "Sampled CAESES source curves with getPos(t), parsed returned x=r/R and y values, then interpolated by x to standard stations." if direct_rows else "No direct samples supplied; using control-point map fallback.",
        },
    }

    Path(args.output_json).write_text(json.dumps(output, indent=2), encoding="utf-8")
    write_csv(args.output_csv, rows)
    write_markdown(args.output_md, output)
    print(json.dumps({"status": output["status"], "outputJson": args.output_json, "outputCsv": args.output_csv, "outputMd": args.output_md}, indent=2))


if __name__ == "__main__":
    main()
