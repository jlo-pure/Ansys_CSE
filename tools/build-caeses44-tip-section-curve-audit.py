import argparse
import csv
import json
import math
import traceback
from pathlib import Path

import FreeCAD as App
import Import
import Part
from FreeCAD import Vector


def vadd(a, b):
    return Vector(a.x + b.x, a.y + b.y, a.z + b.z)


def vsub(a, b):
    return Vector(a.x - b.x, a.y - b.y, a.z - b.z)


def vscale(a, factor):
    return Vector(a.x * factor, a.y * factor, a.z * factor)


def dot(a, b):
    return float(a.x * b.x + a.y * b.y + a.z * b.z)


def unit(vector):
    length = float(vector.Length)
    if length <= 1.0e-12:
        raise ValueError("Cannot normalize zero vector.")
    return vscale(vector, 1.0 / length)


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


def collect_imported_shape(step_path):
    doc = App.newDocument("tip_section_source")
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


def bbox_dict(shape):
    box = shape.BoundBox
    return {
        "xMin": float(box.XMin),
        "xMax": float(box.XMax),
        "yMin": float(box.YMin),
        "yMax": float(box.YMax),
        "zMin": float(box.ZMin),
        "zMax": float(box.ZMax),
    }


def edge_center(edge):
    box = edge.BoundBox
    return Vector(
        0.5 * (box.XMin + box.XMax),
        0.5 * (box.YMin + box.YMax),
        0.5 * (box.ZMin + box.ZMax),
    )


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
        if any(float(vsub(point, prior["point"]).Length) < 1.0e-3 for prior in unique):
            continue
        unique.append(row)
    return unique


def make_section_face(center, tangent, z_axis, width_mm, height_mm):
    half_w = 0.5 * width_mm
    half_h = 0.5 * height_mm
    p0 = vsub(vsub(center, vscale(tangent, half_w)), vscale(z_axis, half_h))
    p1 = vadd(p0, vscale(tangent, width_mm))
    p2 = vadd(p1, vscale(z_axis, height_mm))
    p3 = vadd(p0, vscale(z_axis, height_mm))
    return Part.Face(Part.makePolygon([p0, p1, p2, p3, p0]))


def local_coords(point, origin, radial, tangent, z_axis):
    delta = vsub(point, origin)
    return {
        "radial": dot(delta, radial),
        "tangent": dot(delta, tangent),
        "z": dot(delta, z_axis),
    }


def cluster_points(points, tolerance):
    clusters = []
    for point in points:
        matched = None
        for cluster in clusters:
            if float(vsub(point, cluster["center"]).Length) <= tolerance:
                matched = cluster
                break
        if matched is None:
            clusters.append({"center": point, "count": 1})
        else:
            count = matched["count"]
            matched["center"] = vscale(vadd(vscale(matched["center"], count), point), 1.0 / (count + 1))
            matched["count"] = count + 1
    return clusters


def endpoint_closure(edges, tolerance):
    endpoints = []
    for edge in edges:
        try:
            endpoints.append(edge.Vertexes[0].Point)
            endpoints.append(edge.Vertexes[-1].Point)
        except Exception:
            pass
    clusters = cluster_points(endpoints, tolerance)
    odd = [cluster for cluster in clusters if cluster["count"] % 2 != 0]
    return {
        "endpointCount": len(endpoints),
        "clusterCount": len(clusters),
        "oddClusterCount": len(odd),
        "closedByEndpointParity": bool(endpoints) and len(odd) == 0,
    }


def edge_row(edge, index, plane_center, radial, tangent, z_axis):
    center = edge_center(edge)
    coords = local_coords(center, plane_center, radial, tangent, z_axis)
    return {
        "index": int(index),
        "lengthMm": float(edge.Length),
        "center": {"x": float(center.x), "y": float(center.y), "z": float(center.z)},
        "local": coords,
        "bbox": bbox_dict(edge),
    }


def summarize_section(edges, plane_center, radial, tangent, z_axis, close_tol_mm):
    rows = [edge_row(edge, index, plane_center, radial, tangent, z_axis) for index, edge in enumerate(edges, start=1)]
    total_length = sum(row["lengthMm"] for row in rows)
    if rows:
        tangents = [row["local"]["tangent"] for row in rows]
        zs = [row["local"]["z"] for row in rows]
        radials = [row["local"]["radial"] for row in rows]
        extents = {
            "radialMin": min(radials),
            "radialMax": max(radials),
            "tangentMin": min(tangents),
            "tangentMax": max(tangents),
            "zMin": min(zs),
            "zMax": max(zs),
        }
    else:
        extents = {}
    closure = endpoint_closure(edges, close_tol_mm)
    return {
        "edgeCount": len(edges),
        "totalLengthMm": float(total_length),
        "localExtents": extents,
        "closure": closure,
        "edges": rows,
    }


def export_section_edges(step_path, sections):
    doc = App.newDocument("tip_section_export")
    objects = []
    for section in sections:
        edges = section.get("_edges", [])
        if not edges:
            continue
        compound = Part.makeCompound(edges)
        obj = doc.addObject("Part::Feature", section["name"])
        obj.Label = section["name"]
        obj.Shape = compound
        objects.append(obj)
    if objects:
        doc.recompute()
        Import.export(objects, str(step_path))
    App.closeDocument(doc.Name)


def parse_float_list(text):
    return [float(item.strip()) for item in text.split(",") if item.strip()]


def write_csv(csv_path, audit):
    rows = []
    for tip in audit["tips"]:
        for section in tip["sections"]:
            ext = section["section"].get("localExtents", {})
            closure = section["section"].get("closure", {})
            rows.append(
                {
                    "tipIndex": tip["tipIndex"],
                    "tipX": tip["point"]["x"],
                    "tipY": tip["point"]["y"],
                    "tipZ": tip["point"]["z"],
                    "tipRadialMm": tip["radialMm"],
                    "offsetMm": section["offsetMm"],
                    "edgeCount": section["section"]["edgeCount"],
                    "totalLengthMm": section["section"]["totalLengthMm"],
                    "closedByEndpointParity": closure.get("closedByEndpointParity"),
                    "oddClusterCount": closure.get("oddClusterCount"),
                    "clusterCount": closure.get("clusterCount"),
                    "tangentMin": ext.get("tangentMin"),
                    "tangentMax": ext.get("tangentMax"),
                    "zMin": ext.get("zMin"),
                    "zMax": ext.get("zMax"),
                }
            )
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else ["tipIndex"])
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-step", required=True)
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--csv-out", required=True)
    parser.add_argument("--section-step-out", default="")
    parser.add_argument("--short-edge-threshold-mm", type=float, default=0.1)
    parser.add_argument("--offsets-mm", default="0.5,1.0,1.5,2.0,3.0,4.0")
    parser.add_argument("--section-width-mm", type=float, default=70.0)
    parser.add_argument("--section-height-mm", type=float, default=130.0)
    parser.add_argument("--close-tolerance-mm", type=float, default=0.05)
    args, _unknown = parser.parse_known_args()

    source_step = Path(args.source_step)
    json_path = Path(args.json_out)
    csv_path = Path(args.csv_out)
    section_step_path = Path(args.section_step_out) if args.section_step_out else None
    z_axis = Vector(0.0, 0.0, 1.0)
    audit = {
        "success": False,
        "sourceStep": str(source_step),
        "shortEdgeThresholdMm": args.short_edge_threshold_mm,
        "offsetsMm": parse_float_list(args.offsets_mm),
        "sectionWidthMm": args.section_width_mm,
        "sectionHeightMm": args.section_height_mm,
        "closeToleranceMm": args.close_tolerance_mm,
        "baseline": None,
        "tips": [],
        "errors": [],
    }
    section_export_rows = []
    try:
        shape = collect_imported_shape(source_step)
        audit["baseline"] = shape_summary(shape)
        tip_points = unique_short_tip_points(shape, args.short_edge_threshold_mm)
        if not tip_points:
            raise RuntimeError("No short tip points found.")
        for tip_index, row in enumerate(tip_points, start=1):
            point = row["point"]
            radial = unit(Vector(point.x, point.y, 0.0))
            tangent = unit(Vector(-radial.y, radial.x, 0.0))
            tip_result = {
                "tipIndex": tip_index,
                "point": {"x": float(point.x), "y": float(point.y), "z": float(point.z)},
                "edgeLengthMm": row["edgeLengthMm"],
                "radialMm": row["radialMm"],
                "frame": {
                    "radial": {"x": float(radial.x), "y": float(radial.y), "z": float(radial.z)},
                    "tangent": {"x": float(tangent.x), "y": float(tangent.y), "z": float(tangent.z)},
                },
                "sections": [],
            }
            for offset in audit["offsetsMm"]:
                plane_center = vsub(point, vscale(radial, offset))
                face = make_section_face(plane_center, tangent, z_axis, args.section_width_mm, args.section_height_mm)
                section_shape = shape.section(face)
                edges = [edge for edge in section_shape.Edges if float(edge.Length) > 1.0e-6]
                section = {
                    "name": f"tip{tip_index:02d}_offset{offset:g}mm".replace(".", "p"),
                    "offsetMm": offset,
                    "planeCenter": {
                        "x": float(plane_center.x),
                        "y": float(plane_center.y),
                        "z": float(plane_center.z),
                    },
                    "section": summarize_section(edges, plane_center, radial, tangent, z_axis, args.close_tolerance_mm),
                }
                section_export_rows.append({**section, "_edges": edges})
                tip_result["sections"].append(section)
            audit["tips"].append(tip_result)
        if section_step_path:
            section_step_path.parent.mkdir(parents=True, exist_ok=True)
            export_section_edges(section_step_path, section_export_rows)
            audit["sectionStepOut"] = str(section_step_path)
            audit["sectionStepBytes"] = section_step_path.stat().st_size if section_step_path.exists() else 0
        audit["success"] = True
    except Exception as exc:
        audit["errors"].append(repr(exc))
        audit["fatalTrace"] = traceback.format_exc()
    finally:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(audit, indent=2, default=str), encoding="utf-8")
        write_csv(csv_path, audit)
    return 0 if audit.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
