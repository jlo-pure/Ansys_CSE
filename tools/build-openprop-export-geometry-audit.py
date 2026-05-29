import argparse
import csv
import json
import math
import os
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


DEFAULT_CANDIDATE_CSV = (
    "C:/AI_projects/openprop/OpenProp_v334/OpenProp_v3.3.4/Examples/"
    "ExP08_Outboard_15x23/outboard_15x23_candidates/openprop_ansys_candidates.csv"
)
DEFAULT_FREECAD = "C:/Users/ohara/AppData/Local/Programs/FreeCAD 1.1/bin/freecadcmd.exe"


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_candidate(path, candidate_id):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("candidate_id") == candidate_id:
                return row
    raise KeyError(f"Candidate not found: {candidate_id}")


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def point_distance(a, b):
    return math.sqrt(sum((a[index] - b[index]) ** 2 for index in range(3)))


def polygon_points(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        points = [
            (float(row["x"]), float(row["y"]), float(row["z"]))
            for row in csv.DictReader(handle)
        ]
    if points and point_distance(points[0], points[-1]) <= 1.0e-10:
        points = points[:-1]
    return points


def signed_angle_delta(a, b):
    value = b - a
    while value <= -math.pi:
        value += 2.0 * math.pi
    while value > math.pi:
        value -= 2.0 * math.pi
    return value


def farthest_pair(points):
    best = (0.0, 0, 0)
    for i, point_i in enumerate(points):
        for j in range(i + 1, len(points)):
            distance = point_distance(point_i, points[j])
            if distance > best[0]:
                best = (distance, i, j)
    return best


def section_metric(points, prop_radius_m, diameter_m):
    chord_m, i, j = farthest_pair(points)
    p0 = points[i]
    p1 = points[j]
    radii = [math.hypot(point[1], point[2]) for point in points]
    r_m = sum(radii) / len(radii)
    theta0 = math.atan2(p0[2], p0[1])
    theta1 = math.atan2(p1[2], p1[1])
    dtheta = signed_angle_delta(theta0, theta1)
    dx = p1[0] - p0[0]
    arc_m = r_m * dtheta
    pitch_angle_deg = math.degrees(math.atan2(abs(dx), abs(arc_m))) if arc_m else None
    signed_pitch_angle_deg = math.degrees(math.atan2(dx, arc_m)) if arc_m else None
    pitch_over_d = (
        math.pi * (r_m / prop_radius_m) * math.tan(math.radians(pitch_angle_deg))
        if pitch_angle_deg is not None
        else None
    )
    return {
        "rOverR": r_m / prop_radius_m,
        "rM": r_m,
        "chordM": chord_m,
        "chordOverD": chord_m / diameter_m,
        "pitchAngleDeg": pitch_angle_deg,
        "signedPitchAngleDeg": signed_pitch_angle_deg,
        "pitchOverD": pitch_over_d,
        "chordPointIndexA": i + 1,
        "chordPointIndexB": j + 1,
        "chordDxM": dx,
        "chordDthetaRad": dtheta,
    }


def read_geometry_table(path):
    rows = []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        parts = line.split()
        if len(parts) != 8:
            continue
        try:
            values = [float(part) for part in parts]
        except ValueError:
            continue
        rows.append(
            {
                "sectionIndex": len(rows) + 1,
                "referenceROverR": values[0],
                "referenceChordOverD": values[1],
                "referenceThicknessOverChord": values[2],
                "referenceCamberOverChord": values[3],
                "referencePitchOverD": values[4],
                "referencePitchAngleDeg": values[5],
                "referenceSkewDeg": values[6],
                "referenceRakeOverD": values[7],
            }
        )
    if not rows:
        raise ValueError(f"No geometry rows found in {path}")
    return rows


def parse_ndf_profiles(path):
    root = ET.parse(path).getroot()
    profiles = []
    for profile in root.findall(".//profile"):
        index = int(profile.findtext("profile-index"))
        points = []
        for point in profile.findall(".//profile-point"):
            points.append(
                (
                    float(point.findtext("first-coord")),
                    float(point.findtext("second-coord")),
                    float(point.findtext("third-coord")),
                )
            )
        if points and point_distance(points[0], points[-1]) <= 1.0e-10:
            points = points[:-1]
        profiles.append((index, points))
    profiles.sort(key=lambda item: item[0])
    return [points for _, points in profiles]


def parse_ndf_metadata(path):
    root = ET.parse(path).getroot()
    layer_values = [
        float(item.findtext("constant-layer-value"))
        for item in root.findall(".//constant-layer-definition")
        if item.findtext("constant-layer-value") is not None
    ]
    return {
        "version": root.findtext(".//version"),
        "lengthUnit": root.findtext(".//length-unit"),
        "angularUnit": root.findtext(".//angular-unit"),
        "betaDefinition": root.findtext(".//beta-definition"),
        "thetaDirection": root.findtext(".//theta-direction"),
        "machineType": root.findtext(".//machine-type"),
        "bladeType": root.findtext(".//blade-type"),
        "numberBladeSet": int(root.findtext(".//number-blade-set")),
        "surfaceConstruction": root.findtext(".//surface-construction"),
        "thicknessConstruction": root.findtext(".//thickness-construction"),
        "numberAlongBlade": int(root.findtext(".//number-along-blade")),
        "numberAtLe": int(root.findtext(".//number-at-le")),
        "numberAtTe": int(root.findtext(".//number-at-te")),
        "profileCount": len(root.findall(".//profile")),
        "layerCount": len(layer_values),
        "layerMin": min(layer_values) if layer_values else None,
        "layerMax": max(layer_values) if layer_values else None,
    }


def read_camthk_points(path, prop_radius_m, diameter_m):
    grouped = {}
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            layer = int(row["layer_index"])
            grouped.setdefault(layer, []).append(
                {
                    "layerIndex": layer,
                    "rOverR": float(row["r_over_R"]),
                    "spanFraction": float(row["span_fraction"]),
                    "xOverChord": float(row["x_over_chord"]),
                    "meridionalM": float(row["meridional_m"]),
                    "thetaRad": float(row["theta_rad"]),
                    "thicknessM": float(row["thickness_m"]),
                }
            )

    rows = []
    for layer, points in sorted(grouped.items()):
        r_over_r = points[0]["rOverR"]
        radius_m = r_over_r * prop_radius_m
        start = points[0]
        end = points[-1]
        start_2d = (start["meridionalM"], radius_m * start["thetaRad"])
        end_2d = (end["meridionalM"], radius_m * end["thetaRad"])
        dx = end_2d[0] - start_2d[0]
        dy = end_2d[1] - start_2d[1]
        chord_m = math.hypot(dx, dy)
        max_thickness_m = max(point["thicknessM"] for point in points)

        max_abs_camber_m = 0.0
        signed_camber_m = 0.0
        for point in points:
            p_2d = (point["meridionalM"], radius_m * point["thetaRad"])
            cross = dx * (p_2d[1] - start_2d[1]) - dy * (p_2d[0] - start_2d[0])
            camber_m = cross / chord_m if chord_m else 0.0
            if abs(camber_m) > max_abs_camber_m:
                max_abs_camber_m = abs(camber_m)
                signed_camber_m = camber_m

        pitch_angle_deg = math.degrees(math.atan2(abs(dx), abs(dy))) if dy else None
        rows.append(
            {
                "sectionIndex": layer + 1,
                "camThkROverR": r_over_r,
                "camThkChordM": chord_m,
                "camThkChordOverD": chord_m / diameter_m,
                "camThkPitchAngleDeg": pitch_angle_deg,
                "camThkPitchOverD": (
                    math.pi * r_over_r * math.tan(math.radians(pitch_angle_deg))
                    if pitch_angle_deg is not None
                    else None
                ),
                "camThkMaxThicknessM": max_thickness_m,
                "camThkThicknessOverChord": max_thickness_m / chord_m if chord_m else None,
                "camThkSignedCamberM": signed_camber_m,
                "camThkCamberOverChord": abs(signed_camber_m) / chord_m if chord_m else None,
                "camThkSignedCamberOverChord": signed_camber_m / chord_m if chord_m else None,
            }
        )
    return rows


def triangle_area(a, b, c):
    ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    cross = (
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    )
    return 0.5 * math.sqrt(sum(component * component for component in cross))


def polygon_area_3d(points):
    if len(points) < 3:
        return 0.0
    origin = points[0]
    return sum(triangle_area(origin, points[index], points[index + 1]) for index in range(1, len(points) - 1))


def section_surface_mesh_area(section_points):
    if len(section_points) < 2:
        return 0.0
    side_area = 0.0
    count = len(section_points[0])
    for lower, upper in zip(section_points, section_points[1:]):
        for index in range(count):
            next_index = (index + 1) % count
            side_area += triangle_area(lower[index], upper[index], upper[next_index])
            side_area += triangle_area(lower[index], upper[next_index], lower[next_index])
    cap_area = polygon_area_3d(section_points[0]) + polygon_area_3d(section_points[-1])
    return side_area + cap_area


def run_freecad_step_audit(freecadcmd, step_path):
    freecad_path = Path(freecadcmd)
    if not freecad_path.exists():
        return {
            "success": False,
            "error": f"FreeCADCmd not found: {freecad_path}",
            "objects": [],
        }

    with tempfile.TemporaryDirectory(prefix="openprop_step_audit_") as tmp:
        tmp_path = Path(tmp)
        script_path = tmp_path / "step_audit.py"
        output_path = tmp_path / "step_audit.json"
        script_path.write_text(
            f"""
import json
import Import
import FreeCAD as App

step_path = r'''{Path(step_path).as_posix()}'''
output_path = r'''{output_path.as_posix()}'''
Import.open(step_path)
doc = App.ActiveDocument
objects = []
for obj in doc.Objects:
    if getattr(obj, "TypeId", "") != "Part::Feature":
        continue
    shape = obj.Shape
    bbox = shape.BoundBox
    objects.append({{
        "name": obj.Name,
        "label": obj.Label,
        "faceCount": len(shape.Faces),
        "edgeCount": len(shape.Edges),
        "solidCount": len(shape.Solids),
        "areaM2": shape.Area / 1.0e6,
        "volumeM3": shape.Volume / 1.0e9,
        "valid": bool(shape.isValid()),
        "closed": bool(shape.isClosed()),
        "bboxXLengthM": bbox.XLength / 1000.0,
        "bboxYLengthM": bbox.YLength / 1000.0,
        "bboxZLengthM": bbox.ZLength / 1000.0,
        "bboxXMinM": bbox.XMin / 1000.0,
        "bboxXMaxM": bbox.XMax / 1000.0,
        "bboxYMinM": bbox.YMin / 1000.0,
        "bboxYMaxM": bbox.YMax / 1000.0,
        "bboxZMinM": bbox.ZMin / 1000.0,
        "bboxZMaxM": bbox.ZMax / 1000.0,
    }})
Path = __import__("pathlib").Path
Path(output_path).write_text(json.dumps({{"success": True, "objects": objects}}, indent=2), encoding="ascii")
""",
            encoding="ascii",
        )
        completed = subprocess.run(
            [str(freecad_path), str(script_path)],
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if completed.returncode != 0:
            return {
                "success": False,
                "returnCode": completed.returncode,
                "stdout": completed.stdout[-4000:],
                "stderr": completed.stderr[-4000:],
                "objects": [],
            }
        return json.loads(output_path.read_text(encoding="ascii"))


def max_abs(rows, key):
    values = [abs(as_float(row.get(key), 0.0)) for row in rows if row.get(key) not in (None, "")]
    return max(values) if values else None


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-csv", default=DEFAULT_CANDIDATE_CSV)
    parser.add_argument("--candidate-id", default="op_0057")
    parser.add_argument("--freecadcmd", default=DEFAULT_FREECAD)
    parser.add_argument(
        "--sections-csv",
        default="plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--step-csv",
        default="plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_STEP_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    candidate = load_candidate(args.candidate_csv, args.candidate_id)
    diameter_m = as_float(candidate["D"])
    prop_radius_m = 0.5 * diameter_m
    hub_diameter_m = as_float(candidate["Dhub"])
    z_blades = int(as_float(candidate["Z"]))
    candidate_dir = Path(candidate["mat_file"]).parent
    section_dir = candidate_dir / f"{args.candidate_id}_Ansys_sections"
    geometry_txt = candidate_dir / f"{args.candidate_id}_Geometry.txt"
    ndf_profile = Path(candidate["ndf_file"])
    ndf_camthk = candidate_dir / f"{args.candidate_id}_Ansys_CamThk.ndf"
    camthk_points = candidate_dir / f"{args.candidate_id}_Ansys_CamThk_points.csv"
    step_path = Path(candidate["step_file"])

    reference_rows = read_geometry_table(geometry_txt)
    blade1_sections = [
        polygon_points(section_dir / f"blade_01_section_{index:03d}.csv")
        for index in range(1, len(reference_rows) + 1)
    ]
    section_metrics = [
        section_metric(points, prop_radius_m, diameter_m) for points in blade1_sections
    ]
    ndf_profiles = parse_ndf_profiles(ndf_profile)
    ndf_metrics = [
        section_metric(points, prop_radius_m, diameter_m) for points in ndf_profiles
    ]
    camthk_rows = read_camthk_points(camthk_points, prop_radius_m, diameter_m)

    rows = []
    for ref, section, ndf, camthk in zip(reference_rows, section_metrics, ndf_metrics, camthk_rows):
        row = {}
        row.update(ref)
        row.update(
            {
                "sectionCsvROverR": section["rOverR"],
                "sectionCsvChordOverD": section["chordOverD"],
                "sectionCsvPitchAngleDeg": section["pitchAngleDeg"],
                "sectionCsvPitchOverD": section["pitchOverD"],
                "sectionCsvSignedPitchAngleDeg": section["signedPitchAngleDeg"],
                "sectionCsvChordPointIndexA": section["chordPointIndexA"],
                "sectionCsvChordPointIndexB": section["chordPointIndexB"],
                "ndfROverR": ndf["rOverR"],
                "ndfChordOverD": ndf["chordOverD"],
                "ndfPitchAngleDeg": ndf["pitchAngleDeg"],
                "ndfPitchOverD": ndf["pitchOverD"],
                "ndfSignedPitchAngleDeg": ndf["signedPitchAngleDeg"],
                "camThkROverR": camthk["camThkROverR"],
                "camThkChordOverD": camthk["camThkChordOverD"],
                "camThkPitchAngleDeg": camthk["camThkPitchAngleDeg"],
                "camThkPitchOverD": camthk["camThkPitchOverD"],
                "camThkThicknessOverChord": camthk["camThkThicknessOverChord"],
                "camThkCamberOverChord": camthk["camThkCamberOverChord"],
                "camThkSignedCamberOverChord": camthk["camThkSignedCamberOverChord"],
            }
        )
        row["sectionCsvChordErrorPct"] = 100.0 * (
            row["sectionCsvChordOverD"] - row["referenceChordOverD"]
        ) / row["referenceChordOverD"]
        row["sectionCsvPitchErrorDeg"] = (
            row["sectionCsvPitchAngleDeg"] - row["referencePitchAngleDeg"]
        )
        row["ndfChordErrorPct"] = 100.0 * (
            row["ndfChordOverD"] - row["referenceChordOverD"]
        ) / row["referenceChordOverD"]
        row["ndfPitchErrorDeg"] = row["ndfPitchAngleDeg"] - row["referencePitchAngleDeg"]
        row["camThkChordErrorPct"] = 100.0 * (
            row["camThkChordOverD"] - row["referenceChordOverD"]
        ) / row["referenceChordOverD"]
        row["camThkPitchErrorDeg"] = row["camThkPitchAngleDeg"] - row["referencePitchAngleDeg"]
        row["camThkThicknessErrorPctChord"] = 100.0 * (
            row["camThkThicknessOverChord"] - row["referenceThicknessOverChord"]
        )
        row["camThkCamberErrorPctChord"] = 100.0 * (
            row["camThkCamberOverChord"] - row["referenceCamberOverChord"]
        )
        rows.append(row)

    step_audit = run_freecad_step_audit(args.freecadcmd, step_path)
    step_rows = step_audit.get("objects") or []
    blade_step_rows = [row for row in step_rows if str(row.get("label", "")).startswith("blade_")]
    hub_step_rows = [row for row in step_rows if row.get("label") == "hub"]

    section_mesh_area_m2 = section_surface_mesh_area(blade1_sections)
    step_blade_areas = [as_float(row.get("areaM2")) for row in blade_step_rows]
    step_mean_blade_area = mean(step_blade_areas)
    step_area_spread_pct = (
        100.0 * (max(step_blade_areas) - min(step_blade_areas)) / step_mean_blade_area
        if step_blade_areas and step_mean_blade_area
        else None
    )

    profile_meta = parse_ndf_metadata(ndf_profile)
    camthk_meta = parse_ndf_metadata(ndf_camthk)
    hub = hub_step_rows[0] if hub_step_rows else {}

    diagnostics = {
        "candidateId": args.candidate_id,
        "diameterM": diameter_m,
        "hubDiameterM": hub_diameter_m,
        "bladeCountExpected": z_blades,
        "sectionCountExpected": len(reference_rows),
        "sectionCsvCount": len(blade1_sections),
        "ndfProfileCount": len(ndf_profiles),
        "camThkLayerCount": camthk_meta.get("layerCount"),
        "stepReadSuccess": step_audit.get("success") is True,
        "stepBladeCount": len(blade_step_rows),
        "stepHubCount": len(hub_step_rows),
        "stepAllBladeSolidsValidClosed": all(
            row.get("valid") is True and row.get("closed") is True for row in blade_step_rows
        ),
        "stepHubDiameterYErrorM": as_float(hub.get("bboxYLengthM"), 0.0) - hub_diameter_m
        if hub
        else None,
        "stepHubDiameterZErrorM": as_float(hub.get("bboxZLengthM"), 0.0) - hub_diameter_m
        if hub
        else None,
        "stepMeanBladeAreaM2": step_mean_blade_area,
        "stepBladeAreaSpreadPct": step_area_spread_pct,
        "sectionMeshAreaM2": section_mesh_area_m2,
        "stepMeanAreaVsSectionMeshAreaRatio": (
            step_mean_blade_area / section_mesh_area_m2
            if step_mean_blade_area and section_mesh_area_m2
            else None
        ),
        "maxAbsSectionCsvChordErrorPct": max_abs(rows, "sectionCsvChordErrorPct"),
        "maxAbsSectionCsvPitchErrorDeg": max_abs(rows, "sectionCsvPitchErrorDeg"),
        "maxAbsNdfChordErrorPct": max_abs(rows, "ndfChordErrorPct"),
        "maxAbsNdfPitchErrorDeg": max_abs(rows, "ndfPitchErrorDeg"),
        "maxAbsCamThkChordErrorPct": max_abs(rows, "camThkChordErrorPct"),
        "maxAbsCamThkPitchErrorDeg": max_abs(rows, "camThkPitchErrorDeg"),
        "maxAbsCamThkThicknessErrorPctChord": max_abs(rows, "camThkThicknessErrorPctChord"),
        "maxAbsCamThkCamberErrorPctChord": max_abs(rows, "camThkCamberErrorPctChord"),
        "sectionCsvPitchSignUnique": sorted(
            {1 if row["sectionCsvSignedPitchAngleDeg"] > 0 else -1 for row in rows}
        ),
        "ndfPitchSignUnique": sorted(
            {1 if row["ndfSignedPitchAngleDeg"] > 0 else -1 for row in rows}
        ),
        "camThkCamberSignUnique": sorted(
            {1 if row["camThkSignedCamberOverChord"] > 0 else -1 for row in rows}
        ),
        "ndfProfileMetadata": profile_meta,
        "ndfCamThkMetadata": camthk_meta,
    }
    diagnostics["maxAbsSectionCsvVsNdfProfileChordDeltaPct"] = max(
        abs(100.0 * (row["sectionCsvChordOverD"] - row["ndfChordOverD"]) / row["ndfChordOverD"])
        for row in rows
    )
    diagnostics["maxAbsSectionCsvVsNdfProfilePitchDeltaDeg"] = max(
        abs(row["sectionCsvPitchAngleDeg"] - row["ndfPitchAngleDeg"]) for row in rows
    )
    diagnostics["profilePointChordProxyNote"] = (
        "The profile-point NDF and section CSV chord is measured as the farthest distance between "
        "discrete surface points; it under-reports the design chord on cambered/thick cutoff sections. "
        "Use the CamThk NDF chord, thickness, and camber rows as the authoritative section convention check."
    )

    diagnostics["geometryConventionPass"] = (
        diagnostics["stepReadSuccess"]
        and diagnostics["stepBladeCount"] == z_blades
        and diagnostics["stepHubCount"] == 1
        and diagnostics["stepAllBladeSolidsValidClosed"]
        and diagnostics["ndfProfileCount"] == len(reference_rows)
        and diagnostics["camThkLayerCount"] == len(reference_rows)
        and diagnostics["maxAbsSectionCsvVsNdfProfileChordDeltaPct"] < 1.0e-9
        and diagnostics["maxAbsSectionCsvVsNdfProfilePitchDeltaDeg"] < 1.0e-9
        and diagnostics["maxAbsNdfPitchErrorDeg"] < 1.0
        and diagnostics["maxAbsCamThkChordErrorPct"] < 0.25
        and diagnostics["maxAbsCamThkPitchErrorDeg"] < 1.0
        and diagnostics["maxAbsCamThkThicknessErrorPctChord"] < 0.25
        and diagnostics["maxAbsCamThkCamberErrorPctChord"] < 0.25
        and diagnostics["stepBladeAreaSpreadPct"] is not None
        and diagnostics["stepBladeAreaSpreadPct"] < 0.05
    )

    audit = {
        "source": {
            "candidateCsv": str(Path(args.candidate_csv)),
            "sectionDir": str(section_dir),
            "geometryTxt": str(geometry_txt),
            "profileNdf": str(ndf_profile),
            "camThkNdf": str(ndf_camthk),
            "camThkPointsCsv": str(camthk_points),
            "step": str(step_path),
            "freecadcmd": str(Path(args.freecadcmd)),
        },
        "candidate": candidate,
        "diagnostics": diagnostics,
        "stepObjects": step_rows,
        "finding": (
            "STEP, profile-point NDF, and CamThk NDF preserve the expected per-blade geometry. "
            "The profile-point NDF/section CSV point clouds match each other exactly; CamThk NDF "
            "matches the OpenProp chord, pitch, thickness, and camber convention within tight tolerances."
            if diagnostics["geometryConventionPass"]
            else "At least one exported-geometry convention check failed; inspect diagnostics before another solve."
        ),
        "nextAction": (
            "With export convention cleared, the remaining CFD high-loading issue is more likely in the "
            "fluid setup/geometry repair branch than in OpenProp-to-STEP/NDF scale or blade-count convention."
            if diagnostics["geometryConventionPass"]
            else "Fix the failed STEP/NDF convention check before launching more Fluent runs."
        ),
        "rows": rows,
    }

    write_csv(args.sections_csv, rows)
    write_csv(args.step_csv, step_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")

    print(
        json.dumps(
            {
                "sectionsCsv": args.sections_csv,
                "stepCsv": args.step_csv,
                "json": args.json,
                "geometryConventionPass": diagnostics["geometryConventionPass"],
                "stepBladeCount": diagnostics["stepBladeCount"],
                "stepBladeAreaSpreadPct": diagnostics["stepBladeAreaSpreadPct"],
                "maxAbsNdfChordErrorPct": diagnostics["maxAbsNdfChordErrorPct"],
                "maxAbsNdfPitchErrorDeg": diagnostics["maxAbsNdfPitchErrorDeg"],
                "maxAbsCamThkThicknessErrorPctChord": diagnostics[
                    "maxAbsCamThkThicknessErrorPctChord"
                ],
                "maxAbsCamThkCamberErrorPctChord": diagnostics[
                    "maxAbsCamThkCamberErrorPctChord"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
