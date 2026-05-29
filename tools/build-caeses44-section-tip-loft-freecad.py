import argparse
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


def largest_solid(shape):
    if shape.isNull() or not shape.Faces:
        raise RuntimeError("Boolean result is empty.")
    solids = sorted(shape.Solids, key=lambda solid: abs(float(solid.Volume)), reverse=True)
    if solids:
        return clean_shape(solids[0])
    return clean_shape(shape)


def collect_imported_shape(step_path):
    doc = App.newDocument("section_tip_loft_source")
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


def make_cut_tool(point, radial, tangent, z_axis, offset_mm, tangential_width_mm, z_height_mm, outward_length_mm):
    plane_center = vsub(point, vscale(radial, offset_mm))
    half_w = 0.5 * tangential_width_mm
    half_h = 0.5 * z_height_mm
    origin = vsub(vsub(plane_center, vscale(tangent, half_w)), vscale(z_axis, half_h))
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


def sort_edges_for_wire(edges):
    sorted_result = Part.sortEdges(edges)
    if sorted_result and isinstance(sorted_result[0], list):
        groups = sorted_result
        groups.sort(key=lambda group: sum(float(edge.Length) for edge in group), reverse=True)
        return groups[0]
    return sorted_result


def section_wire(shape, point, radial, tangent, z_axis, offset_mm, width_mm, height_mm):
    plane_center = vsub(point, vscale(radial, offset_mm))
    face = make_section_face(plane_center, tangent, z_axis, width_mm, height_mm)
    section = shape.section(face)
    edges = [edge for edge in section.Edges if float(edge.Length) > 1.0e-6]
    if not edges:
        raise RuntimeError(f"No section edges at offset {offset_mm}.")
    sorted_edges = sort_edges_for_wire(edges)
    wire = Part.Wire(sorted_edges)
    if not wire.isClosed():
        raise RuntimeError(f"Section wire at offset {offset_mm} is not closed.")
    return wire, plane_center


def sample_wire_points(wire, samples_per_edge):
    try:
        total_samples = max(12, len(wire.Edges) * max(3, samples_per_edge))
        points = wire.discretize(Number=total_samples)
        if points and float(vsub(points[0], points[-1]).Length) > 1.0e-5:
            points.append(points[0])
        if len(points) >= 4:
            return points
    except Exception:
        pass
    points = []
    for edge in wire.Edges:
        try:
            edge_points = edge.discretize(Number=max(3, samples_per_edge))
        except Exception:
            edge_points = [vertex.Point for vertex in edge.Vertexes]
        for point in edge_points:
            if points and float(vsub(point, points[-1]).Length) < 1.0e-5:
                continue
            points.append(point)
    if points and float(vsub(points[0], points[-1]).Length) > 1.0e-5:
        points.append(points[0])
    return points


def make_scaled_terminal_points(points, plane_center, terminal_center, tangent, z_axis, scale):
    local_t = [dot(vsub(point, plane_center), tangent) for point in points[:-1]]
    local_z = [dot(vsub(point, plane_center), z_axis) for point in points[:-1]]
    centroid_t = sum(local_t) / len(local_t)
    centroid_z = sum(local_z) / len(local_z)
    target_points = []
    for point in points[:-1]:
        delta = vsub(point, plane_center)
        t = dot(delta, tangent)
        z = dot(delta, z_axis)
        target = terminal_center
        target = vadd(target, vscale(tangent, (t - centroid_t) * scale))
        target = vadd(target, vscale(z_axis, (z - centroid_z) * scale))
        target_points.append(target)
    target_points.append(target_points[0])
    return target_points


def make_scaled_terminal_wire(points, plane_center, terminal_center, tangent, z_axis, scale):
    target_points = make_scaled_terminal_points(points, plane_center, terminal_center, tangent, z_axis, scale)
    return Part.Wire(Part.makePolygon(target_points))


def make_polygon_wire(points):
    if len(points) < 4:
        raise RuntimeError("Need at least three points plus closure for polygon wire.")
    closed = list(points)
    if float(vsub(closed[0], closed[-1]).Length) > 1.0e-5:
        closed.append(closed[0])
    return Part.Wire(Part.makePolygon(closed))


def make_loft_with_fallback(wires):
    errors = []
    for solid in (True, False):
        for ruled in (False, True):
            try:
                return clean_shape(Part.makeLoft(wires, solid, ruled, False)), {
                    "solidRequested": solid,
                    "ruled": ruled,
                }
            except Exception as exc:
                errors.append(f"solid={solid} ruled={ruled}: {repr(exc)}")
    raise RuntimeError("; ".join(errors))


def make_ruled_face_cap(base_points, target_points):
    if len(base_points) != len(target_points):
        raise RuntimeError("Base and target loops must have the same point count.")
    faces = []
    for index in range(len(base_points) - 1):
        p0 = base_points[index]
        p1 = base_points[index + 1]
        q1 = target_points[index + 1]
        q0 = target_points[index]
        if float(vsub(p0, p1).Length) < 1.0e-8 or float(vsub(q0, q1).Length) < 1.0e-8:
            continue
        faces.append(Part.Face(Part.makePolygon([p0, p1, q1, q0, p0])))
    faces.append(Part.Face(Part.makePolygon(target_points)))
    faces.append(Part.Face(Part.makePolygon(list(reversed(base_points)))))
    try:
        shell = Part.makeShell(faces)
        return clean_shape(Part.Solid(shell)), {"fallback": "ruled_face_solid"}
    except Exception:
        return clean_shape(Part.makeCompound(faces)), {"fallback": "ruled_face_compound"}


def export_shape(step_path, name, shape):
    doc = App.newDocument("section_tip_loft_export")
    obj = doc.addObject("Part::Feature", name)
    obj.Label = name
    obj.Shape = shape
    doc.recompute()
    Import.export([obj], str(step_path))
    App.closeDocument(doc.Name)


def parse_float_list(text):
    return [float(item.strip()) for item in text.split(",") if item.strip()]


def build_candidate(
    shape,
    tip_points,
    offset_mm,
    terminal_backoff_mm,
    terminal_scale,
    width_mm,
    height_mm,
    outward_length_mm,
    samples_per_edge,
    cap_only,
):
    candidate = shape.copy()
    z_axis = Vector(0.0, 0.0, 1.0)
    cap_rows = []
    caps = []
    for tip_index, row in enumerate(tip_points, start=1):
        point = row["point"]
        radial = unit(Vector(point.x, point.y, 0.0))
        tangent = unit(Vector(-radial.y, radial.x, 0.0))
        wire, plane_center = section_wire(shape, point, radial, tangent, z_axis, offset_mm, width_mm, height_mm)
        sample_points = sample_wire_points(wire, samples_per_edge)
        terminal_center = vsub(point, vscale(radial, terminal_backoff_mm))
        base_wire = make_polygon_wire(sample_points)
        terminal_points = make_scaled_terminal_points(sample_points, plane_center, terminal_center, tangent, z_axis, terminal_scale)
        terminal_wire = Part.Wire(Part.makePolygon(terminal_points))
        try:
            cap, loft_options = make_loft_with_fallback([base_wire, terminal_wire])
        except Exception as loft_exc:
            cap, loft_options = make_ruled_face_cap(sample_points, terminal_points)
            loft_options["loftError"] = repr(loft_exc)
        try:
            loft_options["fixOk"] = bool(cap.fix(1.0e-6, 1.0e-6, 1.0e-3))
            cap = clean_shape(cap)
        except Exception as fix_exc:
            loft_options["fixError"] = repr(fix_exc)
        if cap_only:
            caps.append(cap)
        else:
            tool = make_cut_tool(point, radial, tangent, z_axis, offset_mm, width_mm, height_mm, outward_length_mm)
            candidate = largest_solid(candidate.cut(tool))
            candidate = largest_solid(candidate.fuse(cap))
        cap_rows.append(
            {
                "tipIndex": tip_index,
                "sectionWireEdges": len(wire.Edges),
                "sectionWireLengthMm": float(wire.Length),
                "baseLoftWireEdges": len(base_wire.Edges),
                "baseLoftWireLengthMm": float(base_wire.Length),
                "terminalWireEdges": len(terminal_wire.Edges),
                "terminalWireLengthMm": float(terminal_wire.Length),
                "loftOptions": loft_options,
                "capSummary": shape_summary(cap),
            }
        )
    if cap_only:
        return clean_shape(Part.makeCompound(caps)), cap_rows
    return clean_shape(candidate), cap_rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-step", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--short-edge-threshold-mm", type=float, default=0.1)
    parser.add_argument("--offsets-mm", default="0.75,1.0,1.5")
    parser.add_argument("--terminal-backoffs-mm", default="0.10,0.25")
    parser.add_argument("--terminal-scales", default="0.18,0.25,0.35")
    parser.add_argument("--section-width-mm", type=float, default=90.0)
    parser.add_argument("--section-height-mm", type=float, default=140.0)
    parser.add_argument("--outward-length-mm", type=float, default=20.0)
    parser.add_argument("--samples-per-edge", type=int, default=24)
    parser.add_argument("--cap-only", action="store_true")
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
        "offsetsMm": parse_float_list(args.offsets_mm),
        "terminalBackoffsMm": parse_float_list(args.terminal_backoffs_mm),
        "terminalScales": parse_float_list(args.terminal_scales),
        "sectionWidthMm": args.section_width_mm,
        "sectionHeightMm": args.section_height_mm,
        "outwardLengthMm": args.outward_length_mm,
        "samplesPerEdge": args.samples_per_edge,
        "capOnly": bool(args.cap_only),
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
        for offset in summary["offsetsMm"]:
            for backoff in summary["terminalBackoffsMm"]:
                for scale in summary["terminalScales"]:
                    name = f"section_loft_o{offset:g}_b{backoff:g}_s{scale:g}".replace(".", "p")
                    try:
                        candidate, cap_rows = build_candidate(
                            shape,
                            tip_points,
                            offset,
                            backoff,
                            scale,
                            args.section_width_mm,
                            args.section_height_mm,
                            args.outward_length_mm,
                            args.samples_per_edge,
                            args.cap_only,
                        )
                        out_step = out_dir / f"{name}.step"
                        export_shape(out_step, name, candidate)
                        row = {
                            "name": name,
                            "method": "section_curve_loft_to_finite_terminal_wire",
                            "capOnly": bool(args.cap_only),
                            "offsetMm": offset,
                            "terminalBackoffMm": backoff,
                            "terminalScale": scale,
                            "stepPath": str(out_step),
                            "stepBytes": out_step.stat().st_size if out_step.exists() else 0,
                            "capRows": cap_rows,
                            "summary": shape_summary(candidate),
                        }
                    except Exception as exc:
                        row = {
                            "name": name,
                            "method": "section_curve_loft_to_finite_terminal_wire",
                            "offsetMm": offset,
                            "terminalBackoffMm": backoff,
                            "terminalScale": scale,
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
