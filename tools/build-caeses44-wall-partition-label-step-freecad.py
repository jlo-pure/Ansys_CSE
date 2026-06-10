import argparse
import json
import math
import os
import sys
import traceback
from pathlib import Path

import FreeCAD as App
import Import
import Part


def env_float(name, default):
    value = os.environ.get(name)
    if value is None or str(value).strip() == "":
        return default
    return float(value)


def shape_summary(shape):
    box = shape.BoundBox
    areas = sorted(float(face.Area) for face in shape.Faces)
    lengths = sorted(float(edge.Length) for edge in shape.Edges)

    def count_lt(values, threshold):
        return sum(1 for value in values if value < threshold)

    return {
        "isNull": bool(shape.isNull()),
        "isValid": bool(shape.isValid()),
        "solids": int(len(shape.Solids)),
        "shells": int(len(shape.Shells)),
        "faces": int(len(shape.Faces)),
        "edges": int(len(shape.Edges)),
        "area": float(shape.Area) if hasattr(shape, "Area") else None,
        "volume": float(shape.Volume) if hasattr(shape, "Volume") else None,
        "bbox": {
            "xMin": float(box.XMin),
            "xMax": float(box.XMax),
            "yMin": float(box.YMin),
            "yMax": float(box.YMax),
            "zMin": float(box.ZMin),
            "zMax": float(box.ZMax),
        },
        "faceStats": {
            "minAreaMm2": areas[0] if areas else None,
            "countLt0p001": count_lt(areas, 0.001),
            "countLt0p01": count_lt(areas, 0.01),
            "countLt0p1": count_lt(areas, 0.1),
            "countLt1p0": count_lt(areas, 1.0),
        },
        "edgeStats": {
            "minLengthMm": lengths[0] if lengths else None,
            "countLt0p01": count_lt(lengths, 0.01),
            "countLt0p05": count_lt(lengths, 0.05),
            "countLt0p1": count_lt(lengths, 0.1),
            "countLt0p5": count_lt(lengths, 0.5),
            "countLt1p0": count_lt(lengths, 1.0),
        },
    }


def bbox_center(box):
    return [
        0.5 * (float(box.XMin) + float(box.XMax)),
        0.5 * (float(box.YMin) + float(box.YMax)),
        0.5 * (float(box.ZMin) + float(box.ZMax)),
    ]


def radius_yz(y, z):
    return math.sqrt(y * y + z * z)


def angle_yz_deg(y, z):
    value = math.degrees(math.atan2(z, y))
    return value if value >= 0.0 else value + 360.0


def face_row(index, face):
    box = face.BoundBox
    center = bbox_center(box)
    corners = [
        (float(box.YMin), float(box.ZMin)),
        (float(box.YMin), float(box.ZMax)),
        (float(box.YMax), float(box.ZMin)),
        (float(box.YMax), float(box.ZMax)),
    ]
    radii = [radius_yz(y, z) for y, z in corners]
    return {
        "index": index,
        "areaMm2": float(face.Area),
        "bbox": {
            "xMin": float(box.XMin),
            "xMax": float(box.XMax),
            "yMin": float(box.YMin),
            "yMax": float(box.YMax),
            "zMin": float(box.ZMin),
            "zMax": float(box.ZMax),
        },
        "center": center,
        "radiusCenterMm": radius_yz(center[1], center[2]),
        "radiusMaxCornerMm": max(radii),
        "radiusMinCornerMm": min(radii),
        "thetaCenterDeg": angle_yz_deg(center[1], center[2]),
        "surfaceType": str(getattr(face, "Surface", ""))[:120],
    }


def collect_objects(doc):
    rows = []
    for obj in doc.Objects:
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull():
            continue
        rows.append(
            {
                "name": str(obj.Name),
                "label": str(obj.Label),
                "object": obj,
                "shape": shape,
                "summary": shape_summary(shape),
            }
        )
    return rows


def find_object(rows, token):
    token_lower = token.lower()
    for row in rows:
        if row["label"].lower() == token_lower or row["name"].lower() == token_lower:
            return row
    for row in rows:
        if token_lower in row["label"].lower() or token_lower in row["name"].lower():
            return row
    return None


def face_matches_gearcase(face, row, gearcase_shape, args):
    if gearcase_shape is None:
        return False
    gearcase_box = gearcase_shape.BoundBox
    center_x = float(row["center"][0])
    radius = float(row["radiusCenterMm"])
    gearcase_radial_max = max(
        abs(float(gearcase_box.YMin)),
        abs(float(gearcase_box.YMax)),
        abs(float(gearcase_box.ZMin)),
        abs(float(gearcase_box.ZMax)),
    )
    if center_x < float(gearcase_box.XMin) - args.gearcase_match_tol_mm:
        return False
    if center_x > float(gearcase_box.XMax) + args.gearcase_match_tol_mm:
        return False
    if radius > gearcase_radial_max + args.gearcase_match_tol_mm:
        return False
    try:
        distance = float(face.distToShape(gearcase_shape)[0])
    except Exception:
        return False
    return distance <= args.gearcase_match_tol_mm


def classify_rotating_face(row, args, face=None, gearcase_shape=None):
    if face is not None and face_matches_gearcase(face, row, gearcase_shape, args):
        return "gearcase_wall"

    bbox = row["bbox"]
    rmax = row["radiusMaxCornerMm"]
    x_min = bbox["xMin"]
    x_max = bbox["xMax"]
    touches_rotor_side = rmax >= args.rotor_radius_mm - args.radial_tol_mm
    touches_rotor_end = (
        (x_min <= -args.rotor_half_length_mm + args.length_tol_mm)
        or (x_max >= args.rotor_half_length_mm - args.length_tol_mm)
    ) and rmax >= args.hub_radius_mm + args.radial_tol_mm

    if touches_rotor_side or touches_rotor_end:
        return "mrf_interface"
    if rmax <= args.hub_radius_mm + args.hub_wall_tol_mm:
        return "prop_hub_wall"
    return "prop_blade_wall"


def compound_or_none(faces):
    if not faces:
        return None
    if len(faces) == 1:
        return faces[0].copy()
    return Part.makeCompound([face.copy() for face in faces])


def add_shape(doc, name, shape):
    obj = doc.addObject("Part::Feature", name)
    obj.Label = name
    obj.Shape = shape
    return obj


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain-step", default=os.environ.get("CAESES_DOMAIN_STEP", ""))
    parser.add_argument("--out-step", default=os.environ.get("CAESES_LABEL_OUT_STEP", ""))
    parser.add_argument("--summary", default=os.environ.get("CAESES_LABEL_SUMMARY", ""))
    parser.add_argument("--rotor-radius-mm", type=float, default=env_float("CAESES_ROTOR_RADIUS_MM", 247.65))
    parser.add_argument("--rotor-half-length-mm", type=float, default=env_float("CAESES_ROTOR_HALF_LENGTH_MM", 228.6))
    parser.add_argument("--hub-radius-mm", type=float, default=env_float("CAESES_HUB_RADIUS_MM", 57.15))
    parser.add_argument("--radial-tol-mm", type=float, default=env_float("CAESES_LABEL_RADIAL_TOL_MM", 3.0))
    parser.add_argument("--length-tol-mm", type=float, default=env_float("CAESES_LABEL_LENGTH_TOL_MM", 3.0))
    parser.add_argument("--hub-wall-tol-mm", type=float, default=env_float("CAESES_LABEL_HUB_WALL_TOL_MM", 18.0))
    parser.add_argument("--gearcase-match-tol-mm", type=float, default=env_float("CAESES_LABEL_GEARCASE_MATCH_TOL_MM", 0.05))
    parser.add_argument("--stationary-name", default=os.environ.get("CAESES_STATIONARY_NAME", "stationary_fluid"))
    parser.add_argument("--rotating-name", default=os.environ.get("CAESES_ROTATING_NAME", "rotating_fluid"))
    parser.add_argument("--gearcase-name", default=os.environ.get("CAESES_GEARCASE_NAME", "gearcase_solid"))
    parser.add_argument(
        "--gearcase-required",
        action="store_true",
        default=os.environ.get("CAESES_GEARCASE_REQUIRED", "").lower() in ("1", "true", "yes"),
    )
    parser.add_argument(
        "--export-detached-label-surfaces",
        action="store_true",
        default=os.environ.get("CAESES_EXPORT_DETACHED_LABEL_SURFACES", "").lower() in ("1", "true", "yes"),
    )
    argv = sys.argv[1:]
    if argv and argv[0].lower().endswith(".py"):
        argv = argv[1:]
    args, _unknown = parser.parse_known_args(argv)

    if not args.domain_step or not args.summary:
        raise SystemExit("Provide --domain-step and --summary.")
    if args.export_detached_label_surfaces and not args.out_step:
        raise SystemExit("Provide --out-step when exporting label surfaces.")

    domain_step = Path(args.domain_step)
    out_step = Path(args.out_step) if args.out_step else None
    summary_path = Path(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    if out_step:
        out_step.parent.mkdir(parents=True, exist_ok=True)

    summary = {
        "success": False,
        "domainStep": str(domain_step),
        "outStep": str(out_step) if out_step else "",
        "exportDetachedLabelSurfaces": bool(args.export_detached_label_surfaces),
        "classification": {
            "rotorRadiusMm": args.rotor_radius_mm,
            "rotorHalfLengthMm": args.rotor_half_length_mm,
            "hubRadiusMm": args.hub_radius_mm,
            "radialTolMm": args.radial_tol_mm,
            "lengthTolMm": args.length_tol_mm,
            "hubWallTolMm": args.hub_wall_tol_mm,
        },
        "gearcaseName": args.gearcase_name,
        "gearcaseRequired": bool(args.gearcase_required),
        "gearcaseWallSource": "rotating_fluid_cut_faces",
        "errors": [],
    }

    try:
        if not domain_step.exists():
            raise FileNotFoundError(str(domain_step))

        source_doc = App.newDocument("caeses_wall_partition_source")
        Import.insert(str(domain_step), source_doc.Name)
        source_doc.recompute()
        objects = collect_objects(source_doc)
        summary["sourceObjects"] = [
            {"name": row["name"], "label": row["label"], **row["summary"]} for row in objects
        ]
        stationary = find_object(objects, args.stationary_name)
        rotating = find_object(objects, args.rotating_name)
        gearcase = find_object(objects, args.gearcase_name)
        if stationary is None:
            raise RuntimeError(f"Could not find stationary object matching {args.stationary_name}")
        if rotating is None:
            raise RuntimeError(f"Could not find rotating object matching {args.rotating_name}")
        if args.gearcase_required and gearcase is None:
            raise RuntimeError(f"Could not find gearcase object matching {args.gearcase_name}")
        gearcase_shape = gearcase["shape"] if gearcase is not None else None
        if gearcase is not None:
            summary["gearcaseObject"] = {
                "name": gearcase["name"],
                "label": gearcase["label"],
                **gearcase["summary"],
            }

        rotating_shape = rotating["shape"]
        groups = {"mrf_interface": [], "prop_hub_wall": [], "prop_blade_wall": [], "gearcase_wall": []}
        face_rows = []
        for index, face in enumerate(rotating_shape.Faces, start=1):
            row = face_row(index, face)
            group = classify_rotating_face(row, args, face=face, gearcase_shape=gearcase_shape)
            row["group"] = group
            face_rows.append(row)
            groups[group].append(face)

        summary["rotatingFaceCount"] = len(face_rows)
        summary["rotatingFaces"] = face_rows
        summary["groupCounts"] = {name: len(faces) for name, faces in groups.items()}
        summary["groupAreasMm2"] = {
            name: sum(float(face.Area) for face in faces) for name, faces in groups.items()
        }
        summary["propWallFaceCount"] = summary["groupCounts"]["prop_hub_wall"] + summary["groupCounts"]["prop_blade_wall"]
        summary["propWallAreaMm2"] = summary["groupAreasMm2"]["prop_hub_wall"] + summary["groupAreasMm2"]["prop_blade_wall"]
        summary["industryGate"] = {
            "readyForMrfSmoke": False,
            "readyForDoeRso": False,
            "decision": (
                "This is a wall-partition diagnostic. CFD ranking still requires Fluent to preserve blade/hub zones "
                "on a valid volume mesh without overlapping prop solid bodies."
            ),
        }

        if args.export_detached_label_surfaces:
            out_doc = App.newDocument("caeses_wall_partition_labeled_export")
            exported_objects = []
            for name in ("mrf_interface", "prop_hub_wall", "prop_blade_wall"):
                compound = compound_or_none(groups[name])
                if compound is not None:
                    exported_objects.append(add_shape(out_doc, name, compound))
            if groups["gearcase_wall"]:
                exported_objects.append(add_shape(out_doc, "gearcase_wall", compound_or_none(groups["gearcase_wall"])))
            out_doc.recompute()
            Import.export(exported_objects, str(out_step))
            summary["outStepExists"] = out_step.exists()
            summary["outStepBytes"] = out_step.stat().st_size if out_step.exists() else 0
            summary["exportedObjects"] = [str(obj.Label) for obj in exported_objects]

        summary["success"] = (
            summary["propWallFaceCount"] > 0
            and summary["groupCounts"]["prop_hub_wall"] > 0
            and summary["groupCounts"]["prop_blade_wall"] > 0
            and (not args.gearcase_required or summary["groupCounts"].get("gearcase_wall", 0) > 0)
            and (
                not args.export_detached_label_surfaces
                or bool(summary.get("outStepExists") and summary.get("outStepBytes", 0) > 0)
            )
        )
    except Exception as exc:
        summary["fatalError"] = repr(exc)
        summary["fatalTrace"] = traceback.format_exc()
        summary["errors"].append("fatal")
    finally:
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return 0 if summary.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
