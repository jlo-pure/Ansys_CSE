import argparse
import csv
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path


INCH_TO_MM = 25.4
MPH_TO_MPS = 0.44704


def read_csv(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def sorted_curve_points(rows, function_name):
    points = []
    for row in rows:
        path = row.get("path") or ""
        role = row.get("role") or ""
        if function_name not in path or not role.startswith(f"radial_{function_name}_curve_point"):
            continue
        x = as_float(row.get("curve_x_r_over_R"))
        y = as_float(row.get("curve_y_value"))
        if x is None or y is None:
            continue
        points.append(
            {
                "path": path,
                "point": path.split("|")[-1],
                "rOverR": x,
                "value": y,
            }
        )
    points.sort(key=lambda item: (item["rOverR"], item["point"]))
    return points


def envelope_points(points):
    by_x = {}
    for point in points:
        by_x.setdefault(point["rOverR"], []).append(point)
    envelope = []
    duplicates = []
    for x in sorted(by_x):
        group = by_x[x]
        if len(group) > 1:
            duplicates.append({"rOverR": x, "values": [item["value"] for item in group], "paths": [item["path"] for item in group]})
        selected = max(group, key=lambda item: item["value"])
        envelope.append(selected)
    return envelope, duplicates


def interp(points, x):
    if not points:
        return None
    if x <= points[0]["rOverR"]:
        return points[0]["value"]
    if x >= points[-1]["rOverR"]:
        return points[-1]["value"]
    for left, right in zip(points, points[1:]):
        x0, x1 = left["rOverR"], right["rOverR"]
        if x0 <= x <= x1:
            if abs(x1 - x0) <= 1.0e-12:
                return right["value"]
            t = (x - x0) / (x1 - x0)
            return left["value"] + t * (right["value"] - left["value"])
    return None


def trapezoid_integral(points, x_min=None, x_max=None):
    if len(points) < 2:
        return 0.0
    xs = sorted({point["rOverR"] for point in points})
    if x_min is not None:
        xs.append(x_min)
    if x_max is not None:
        xs.append(x_max)
    xs = sorted(x for x in set(xs) if (x_min is None or x >= x_min) and (x_max is None or x <= x_max))
    total = 0.0
    for x0, x1 in zip(xs, xs[1:]):
        y0 = interp(points, x0)
        y1 = interp(points, x1)
        if y0 is None or y1 is None:
            continue
        total += 0.5 * (y0 + y1) * (x1 - x0)
    return total


def pitch_station_rows(pitch_points, stations, diameter_in, advance_ratio):
    rows = []
    for station in stations:
        pitch_ratio = interp(pitch_points, station)
        if pitch_ratio is None:
            continue
        pitch_in = pitch_ratio * diameter_in
        pitch_beta_deg = math.degrees(math.atan2(pitch_ratio, math.pi * station)) if station > 0 else None
        advance_beta_deg = math.degrees(math.atan2(advance_ratio, math.pi * station)) if station > 0 else None
        rows.append(
            {
                "rOverR": station,
                "pitchOverDiameter": pitch_ratio,
                "pitchIn": pitch_in,
                "pitchMm": pitch_in * INCH_TO_MM,
                "pitchHelixAngleDeg": pitch_beta_deg,
                "advanceHelixAngleDeg": advance_beta_deg,
                "pitchMinusAdvanceDeg": None if pitch_beta_deg is None or advance_beta_deg is None else pitch_beta_deg - advance_beta_deg,
            }
        )
    return rows


def kinematics(args):
    prop_rpm = args.prop_rpm
    if prop_rpm is None:
        prop_rpm = args.engine_rpm / args.gear_ratio
    n_rev_s = prop_rpm / 60.0
    omega = 2.0 * math.pi * n_rev_s
    diameter_m = args.diameter_in * INCH_TO_MM / 1000.0
    va = args.speed_mph * MPH_TO_MPS
    advance_ratio = va / (n_rev_s * diameter_m)
    nominal_pitch_speed_mph = args.nominal_pitch_in * prop_rpm / 1056.0
    slip_pct = 100.0 * (nominal_pitch_speed_mph - args.speed_mph) / nominal_pitch_speed_mph
    return {
        "engineRpm": args.engine_rpm,
        "gearRatio": args.gear_ratio,
        "propRpm": prop_rpm,
        "nRevS": n_rev_s,
        "omegaRadS": omega,
        "diameterIn": args.diameter_in,
        "diameterM": diameter_m,
        "speedMph": args.speed_mph,
        "advanceVelocityMS": va,
        "advanceRatioJ": advance_ratio,
        "nominalPitchIn": args.nominal_pitch_in,
        "nominalPitchOverDiameter": args.nominal_pitch_in / args.diameter_in,
        "nominalPitchSpeedMph": nominal_pitch_speed_mph,
        "slipPctFromNominalPitch": slip_pct,
    }


def summarize_sign_matrix(path):
    if not path or not Path(path).exists():
        return {"available": False, "path": str(path) if path else None}
    rows = read_csv(path)
    rejected = [row for row in rows if (row.get("decision") or "").lower() == "rejected"]
    accepted = [row for row in rows if "accepted" in (row.get("case") or "")]
    best = None
    if rejected and accepted:
        target_kt = as_float(accepted[0].get("abs_kt"))
        for row in rejected:
            kt = as_float(row.get("abs_kt"))
            if kt is None or target_kt is None:
                continue
            error = abs(kt - target_kt)
            if best is None or error < best["absKtError"]:
                best = {
                    "case": row.get("case"),
                    "flowDirection": row.get("flow_direction"),
                    "omegaRadS": as_float(row.get("omega_rad_s")),
                    "absKT": kt,
                    "absKQ": as_float(row.get("abs_kq")),
                    "eta0": as_float(row.get("eta0")),
                    "absKtError": error,
                    "absKtRatioToAccepted": kt / target_kt if target_kt else None,
                    "runId": row.get("run_id"),
                }
    return {
        "available": True,
        "path": str(path),
        "rowCount": len(rows),
        "acceptedRows": accepted,
        "rejectedRows": rejected,
        "bestRejectedByKT": best,
    }


def run_freecad_step_audit(freecadcmd, step_path, prop_axis):
    if not step_path:
        return {"available": False, "reason": "No STEP path supplied."}
    freecad_path = Path(freecadcmd) if freecadcmd else None
    if freecad_path is None or not freecad_path.exists():
        return {"available": False, "reason": f"FreeCADCmd not found: {freecadcmd}"}
    step = Path(step_path)
    if not step.exists():
        return {"available": False, "reason": f"STEP not found: {step}"}

    script = r'''
import json
import math
import sys
from pathlib import Path

import FreeCAD as App
import Import

step_path = Path(sys.argv[1])
prop_axis = sys.argv[2].upper()
out_path = Path(sys.argv[3])

doc = App.newDocument("caeses_step_kinematics_audit")
Import.insert(str(step_path), doc.Name)
doc.recompute()

def bbox_dict(shape):
    b = shape.BoundBox
    return {
        "xMin": float(b.XMin), "xMax": float(b.XMax),
        "yMin": float(b.YMin), "yMax": float(b.YMax),
        "zMin": float(b.ZMin), "zMax": float(b.ZMax),
    }

def radial(point):
    if prop_axis == "Z":
        return math.hypot(float(point.x), float(point.y))
    if prop_axis == "X":
        return math.hypot(float(point.y), float(point.z))
    if prop_axis == "Y":
        return math.hypot(float(point.x), float(point.z))
    raise RuntimeError(f"Unsupported prop axis: {prop_axis}")

objects = []
all_radials = []
all_axis = []
for obj in doc.Objects:
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull():
        continue
    verts = [v.Point for v in shape.Vertexes]
    radials = [radial(p) for p in verts]
    if prop_axis == "Z":
        axis_values = [float(p.z) for p in verts]
    elif prop_axis == "X":
        axis_values = [float(p.x) for p in verts]
    else:
        axis_values = [float(p.y) for p in verts]
    all_radials.extend(radials)
    all_axis.extend(axis_values)
    objects.append({
        "name": str(obj.Name),
        "label": str(obj.Label),
        "type": str(obj.TypeId),
        "solids": int(len(shape.Solids)),
        "shells": int(len(shape.Shells)),
        "faces": int(len(shape.Faces)),
        "edges": int(len(shape.Edges)),
        "vertices": int(len(shape.Vertexes)),
        "areaMm2": float(shape.Area) if hasattr(shape, "Area") else None,
        "volumeMm3": float(shape.Volume) if hasattr(shape, "Volume") else None,
        "bbox": bbox_dict(shape),
        "radialMaxMm": max(radials) if radials else None,
        "radialMinMm": min(radials) if radials else None,
        "axisMinMm": min(axis_values) if axis_values else None,
        "axisMaxMm": max(axis_values) if axis_values else None,
    })

summary = {
    "available": True,
    "stepPath": str(step_path),
    "propAxis": prop_axis,
    "objectCount": len(objects),
    "objects": objects,
    "radialMaxMm": max(all_radials) if all_radials else None,
    "diameterFromVerticesMm": 2.0 * max(all_radials) if all_radials else None,
    "axisMinMm": min(all_axis) if all_axis else None,
    "axisMaxMm": max(all_axis) if all_axis else None,
    "axisSpanMm": (max(all_axis) - min(all_axis)) if all_axis else None,
}
out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
App.closeDocument(doc.Name)
'''

    with tempfile.TemporaryDirectory() as temp_dir:
        script_path = Path(temp_dir) / "step_audit.py"
        out_path = Path(temp_dir) / "step_audit.json"
        script_path.write_text(script, encoding="utf-8")
        launcher = (
            "import sys\n"
            f"sys.argv = {[str(script_path), str(step), prop_axis, str(out_path)]!r}\n"
            f"exec(open(r'{script_path}', 'r', encoding='utf-8').read())\n"
        )
        proc = subprocess.run(
            [str(freecad_path), "-c"],
            input=launcher,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=180,
        )
        if proc.returncode != 0 or not out_path.exists():
            return {
                "available": False,
                "reason": "FreeCAD STEP audit failed.",
                "returnCode": proc.returncode,
                "stdoutTail": proc.stdout[-4000:],
                "stderrTail": proc.stderr[-4000:],
            }
        return json.loads(out_path.read_text(encoding="utf-8"))


def write_pitch_csv(path, rows):
    fieldnames = [
        "rOverR",
        "pitchOverDiameter",
        "pitchIn",
        "pitchMm",
        "pitchHelixAngleDeg",
        "advanceHelixAngleDeg",
        "pitchMinusAdvanceDeg",
    ]
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-map-csv", required=True)
    parser.add_argument("--baseline-sign-csv", default="")
    parser.add_argument("--step", default="")
    parser.add_argument("--freecadcmd", default="C:/Users/ohara/AppData/Local/Programs/FreeCAD 1.1/bin/freecadcmd.exe")
    parser.add_argument("--prop-axis", choices=["X", "Y", "Z"], default="Z")
    parser.add_argument("--diameter-in", type=float, default=15.0)
    parser.add_argument("--nominal-pitch-in", type=float, default=23.0)
    parser.add_argument("--engine-rpm", type=float, default=3800.0)
    parser.add_argument("--gear-ratio", type=float, default=2.5)
    parser.add_argument("--prop-rpm", type=float, default=None)
    parser.add_argument("--speed-mph", type=float, default=29.0)
    parser.add_argument("--stations", default="0.3,0.5,0.6,0.70152732,0.8,0.9,1.0")
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-csv", required=True)
    args = parser.parse_args()

    rows = read_csv(args.control_map_csv)
    pitch_points_raw = sorted_curve_points(rows, "pitch")
    chord_points_raw = sorted_curve_points(rows, "chord")
    rake_points_raw = sorted_curve_points(rows, "rake")
    skew_points_raw = sorted_curve_points(rows, "skew")
    pitch_points, pitch_duplicates = envelope_points(pitch_points_raw)
    chord_points, chord_duplicates = envelope_points(chord_points_raw)
    stations = [float(item.strip()) for item in args.stations.split(",") if item.strip()]

    kin = kinematics(args)
    station_rows = pitch_station_rows(pitch_points, stations, args.diameter_in, kin["advanceRatioJ"])
    pitch_anchor = min(station_rows, key=lambda row: abs(row["rOverR"] - 0.7)) if station_rows else None
    pitch_error_in = None
    if pitch_anchor:
        pitch_error_in = pitch_anchor["pitchIn"] - args.nominal_pitch_in

    hub_station = min([p["rOverR"] for p in chord_points], default=0.3)
    chord_integral = trapezoid_integral(chord_points, hub_station, 1.0)
    blade_count = 3.0
    chord_area_proxy = blade_count * chord_integral / math.pi

    step_audit = run_freecad_step_audit(args.freecadcmd, args.step, args.prop_axis)
    sign_matrix = summarize_sign_matrix(args.baseline_sign_csv)

    decision = {
        "nominalPitchAnchor": (
            "pass" if pitch_error_in is not None and abs(pitch_error_in) <= 0.05 else "review"
        ),
        "operatingPoint": (
            "pass" if abs(kin["propRpm"] - 1520.0) <= 1.0 and abs(kin["omegaRadS"] - 159.174027781883) <= 0.01 else "review"
        ),
        "spanwisePitch": (
            "not_constant_pitch"
            if station_rows
            and (max(row["pitchIn"] for row in station_rows) - min(row["pitchIn"] for row in station_rows)) > 2.0
            else "near_constant_pitch"
        ),
        "flowOmegaConvention": (
            "not_resolved_by_sign_matrix"
            if sign_matrix.get("bestRejectedByKT")
            and (sign_matrix["bestRejectedByKT"].get("absKtRatioToAccepted") or 0) > 2.0
            else "review"
        ),
        "nextAction": "Audit actual blade section/chord/area and CAESES curve evaluation before more solver tuning or DOE.",
    }

    output = {
        "status": "GEOMETRY_KINEMATICS_AUDIT",
        "inputs": {
            "controlMapCsv": str(Path(args.control_map_csv)),
            "baselineSignCsv": str(Path(args.baseline_sign_csv)) if args.baseline_sign_csv else None,
            "step": str(Path(args.step)) if args.step else None,
            "propAxis": args.prop_axis,
        },
        "kinematics": kin,
        "pitchControlPoints": pitch_points_raw,
        "chordControlPoints": chord_points_raw,
        "rakeControlPoints": rake_points_raw,
        "skewControlPoints": skew_points_raw,
        "pitchEnvelopePointsUsed": pitch_points,
        "chordEnvelopePointsUsed": chord_points,
        "duplicatePitchStations": pitch_duplicates,
        "duplicateChordStations": chord_duplicates,
        "pitchStations": station_rows,
        "nominalPitchAnchor": pitch_anchor,
        "nominalPitchErrorIn": pitch_error_in,
        "chordAreaProxy": {
            "assumption": "chord curve values are treated as c/R; duplicate x=1 tip closure uses max chord for a conservative envelope.",
            "hubStationRoverR": hub_station,
            "integralChordOverRadius_dRoverR": chord_integral,
            "bladeCount": blade_count,
            "expandedAreaRatioProxy": chord_area_proxy,
        },
        "stepAudit": step_audit,
        "signMatrix": sign_matrix,
        "decision": decision,
    }

    Path(args.output_json).write_text(json.dumps(output, indent=2), encoding="utf-8")
    write_pitch_csv(args.output_csv, station_rows)
    print(json.dumps({"status": output["status"], "decision": decision, "outputJson": args.output_json, "outputCsv": args.output_csv}, indent=2))


if __name__ == "__main__":
    main()
