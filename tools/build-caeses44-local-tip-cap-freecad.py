import argparse
import json
import math
import traceback
from pathlib import Path

import FreeCAD as App
import Import
import Part
from FreeCAD import Vector


def shape_summary(shape):
    box = shape.BoundBox
    edge_lengths = sorted(float(edge.Length) for edge in shape.Edges)
    face_areas = sorted(float(face.Area) for face in shape.Faces)

    def count_lt(values, threshold):
        return int(sum(1 for value in values if value < threshold))

    return {
        "isNull": bool(shape.isNull()),
        "isValid": bool(shape.isValid()),
        "solids": int(len(shape.Solids)),
        "shells": int(len(shape.Shells)),
        "faces": int(len(shape.Faces)),
        "edges": int(len(shape.Edges)),
        "vertices": int(len(shape.Vertexes)),
        "volume": float(shape.Volume) if hasattr(shape, "Volume") else None,
        "area": float(shape.Area) if hasattr(shape, "Area") else None,
        "bbox": {
            "xMin": float(box.XMin),
            "xMax": float(box.XMax),
            "yMin": float(box.YMin),
            "yMax": float(box.YMax),
            "zMin": float(box.ZMin),
            "zMax": float(box.ZMax),
        },
        "edgeStats": {
            "minLengthMm": edge_lengths[0] if edge_lengths else None,
            "countLt0p01": count_lt(edge_lengths, 0.01),
            "countLt0p05": count_lt(edge_lengths, 0.05),
            "countLt0p1": count_lt(edge_lengths, 0.1),
            "countLt0p5": count_lt(edge_lengths, 0.5),
            "countLt1p0": count_lt(edge_lengths, 1.0),
        },
        "faceStats": {
            "minAreaMm2": face_areas[0] if face_areas else None,
            "countLt0p001": count_lt(face_areas, 0.001),
            "countLt0p01": count_lt(face_areas, 0.01),
            "countLt0p1": count_lt(face_areas, 0.1),
            "countLt1p0": count_lt(face_areas, 1.0),
        },
    }


def clean_shape(shape):
    try:
        return shape.removeSplitter()
    except Exception:
        return shape


def largest_solid(shape):
    if shape.isNull() or not shape.Faces:
        raise RuntimeError("Boolean result is empty.")
    solids = sorted(shape.Solids, key=lambda solid: abs(float(solid.Volume)), reverse=True)
    if solids:
        return clean_shape(solids[0])
    return clean_shape(shape)


def collect_imported_shape(step_path):
    doc = App.newDocument("local_tip_cap_source")
    Import.insert(str(step_path), doc.Name)
    doc.recompute()
    shapes = []
    for obj in doc.Objects:
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull():
            continue
        solids = list(shape.Solids)
        if solids:
            shapes.extend(solids)
        elif shape.Faces:
            shapes.append(shape)
    if not shapes:
        raise RuntimeError(f"No shapes imported from {step_path}.")
    if len(shapes) == 1:
        return clean_shape(shapes[0])
    return clean_shape(Part.makeCompound(shapes))


def edge_center(edge):
    box = edge.BoundBox
    return Vector(
        0.5 * (box.XMin + box.XMax),
        0.5 * (box.YMin + box.YMax),
        0.5 * (box.ZMin + box.ZMax),
    )


def unit(vector):
    length = float(vector.Length)
    if length <= 1.0e-12:
        raise ValueError("Cannot normalize zero vector.")
    return vector.multiply(1.0 / length)


def unique_short_tip_points(shape, threshold_mm):
    points = []
    for edge in shape.Edges:
        if float(edge.Length) >= threshold_mm:
            continue
        center = edge_center(edge)
        radial = math.hypot(float(center.x), float(center.y))
        points.append({"point": center, "edgeLengthMm": float(edge.Length), "radialMm": radial})
    points.sort(key=lambda row: row["radialMm"], reverse=True)
    unique = []
    for row in points:
        point = row["point"]
        if any((point - prior["point"]).Length < 1.0e-3 for prior in unique):
            continue
        unique.append(row)
    return unique


def make_local_cap_cut_tool(point, depth_mm, tangential_width_mm, z_height_mm, outward_length_mm):
    radial = unit(Vector(point.x, point.y, 0.0))
    tangent = unit(Vector(-radial.y, radial.x, 0.0))
    z_axis = Vector(0.0, 0.0, 1.0)
    plane_center = point - radial.multiply(depth_mm)
    half_w = 0.5 * tangential_width_mm
    half_h = 0.5 * z_height_mm
    origin = plane_center - tangent.multiply(half_w) - z_axis.multiply(half_h)

    # Build an axis-aligned box and map local X/Y/Z to radial/tangential/Z.
    # This avoids occasional OCC failures from manually assembled shells.
    tool = Part.makeBox(outward_length_mm, tangential_width_mm, z_height_mm)
    matrix = App.Matrix()
    matrix.A11 = radial.x
    matrix.A12 = tangent.x
    matrix.A13 = z_axis.x
    matrix.A14 = origin.x
    matrix.A21 = radial.y
    matrix.A22 = tangent.y
    matrix.A23 = z_axis.y
    matrix.A24 = origin.y
    matrix.A31 = radial.z
    matrix.A32 = tangent.z
    matrix.A33 = z_axis.z
    matrix.A34 = origin.z
    matrix.A44 = 1.0
    tool.transformShape(matrix)
    return clean_shape(tool)


def export_shape(step_path, name, shape):
    doc = App.newDocument("local_tip_cap_export")
    obj = doc.addObject("Part::Feature", name)
    obj.Label = name
    obj.Shape = shape
    doc.recompute()
    Import.export([obj], str(step_path))
    App.closeDocument(doc.Name)


def parse_float_list(text):
    return [float(item.strip()) for item in text.split(",") if item.strip()]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-step", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--short-edge-threshold-mm", type=float, default=0.1)
    parser.add_argument("--depths-mm", default="0.15,0.25,0.4,0.6,0.8,1.0")
    parser.add_argument("--widths-mm", default="8,12,18,24")
    parser.add_argument("--z-height-mm", type=float, default=36.0)
    parser.add_argument("--outward-length-mm", type=float, default=18.0)
    args, _unknown = parser.parse_known_args()

    source_step = Path(args.source_step)
    out_dir = Path(args.out_dir)
    summary_path = Path(args.summary)
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    summary = {
        "success": False,
        "sourceStep": str(source_step),
        "outDir": str(out_dir),
        "shortEdgeThresholdMm": args.short_edge_threshold_mm,
        "depthsMm": parse_float_list(args.depths_mm),
        "widthsMm": parse_float_list(args.widths_mm),
        "zHeightMm": args.z_height_mm,
        "outwardLengthMm": args.outward_length_mm,
        "baseline": None,
        "tipPoints": [],
        "candidates": [],
        "errors": [],
    }

    try:
        shape = collect_imported_shape(source_step)
        summary["baseline"] = shape_summary(shape)
        tip_points = unique_short_tip_points(shape, args.short_edge_threshold_mm)
        summary["tipPoints"] = [
            {
                "x": float(row["point"].x),
                "y": float(row["point"].y),
                "z": float(row["point"].z),
                "edgeLengthMm": row["edgeLengthMm"],
                "radialMm": row["radialMm"],
            }
            for row in tip_points
        ]
        if len(tip_points) < 3:
            raise RuntimeError(f"Expected at least 3 degenerate tip points, found {len(tip_points)}.")

        for depth in summary["depthsMm"]:
            for width in summary["widthsMm"]:
                name = f"local_tip_cap_d{depth:g}_w{width:g}_z{args.z_height_mm:g}".replace("+", "")
                try:
                    candidate = shape.copy()
                    tools = []
                    for row in tip_points:
                        tools.append(
                            make_local_cap_cut_tool(
                                row["point"],
                                depth,
                                width,
                                args.z_height_mm,
                                args.outward_length_mm,
                            )
                        )
                    for tool in tools:
                        candidate = largest_solid(candidate.cut(tool))
                    out_step = out_dir / f"{name}.step"
                    export_shape(out_step, name, candidate)
                    row = {
                        "name": name,
                        "method": "local_oriented_plane_cap_cut",
                        "depthMm": depth,
                        "tangentialWidthMm": width,
                        "zHeightMm": args.z_height_mm,
                        "outwardLengthMm": args.outward_length_mm,
                        "stepPath": str(out_step),
                        "stepBytes": out_step.stat().st_size if out_step.exists() else 0,
                        "summary": shape_summary(candidate),
                    }
                except Exception as exc:
                    row = {
                        "name": name,
                        "method": "local_oriented_plane_cap_cut",
                        "depthMm": depth,
                        "tangentialWidthMm": width,
                        "zHeightMm": args.z_height_mm,
                        "outwardLengthMm": args.outward_length_mm,
                        "error": repr(exc),
                    }
                summary["candidates"].append(row)
        summary["success"] = True
    except Exception as exc:
        summary["errors"].append(repr(exc))
        summary["fatalTrace"] = traceback.format_exc()
    finally:
        summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return 0 if summary.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
