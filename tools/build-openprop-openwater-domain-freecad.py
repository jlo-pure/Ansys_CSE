import argparse
import csv
import json
import math
import os
import sys
import traceback
from pathlib import Path

import FreeCAD as App
import Import
import Part
from FreeCAD import Vector


def shape_summary(shape):
    box = shape.BoundBox
    return {
        "isValid": bool(shape.isValid()),
        "volume": float(shape.Volume),
        "solids": len(shape.Solids),
        "faces": len(shape.Faces),
        "edges": len(shape.Edges),
        "bbox": {
            "x": [float(box.XMin), float(box.XMax)],
            "y": [float(box.YMin), float(box.YMax)],
            "z": [float(box.ZMin), float(box.ZMax)],
            "dx": float(box.XLength),
            "dy": float(box.YLength),
            "dz": float(box.ZLength),
        },
    }


def optional_float(value):
    if value is None or str(value).strip() == "":
        return None
    return float(value)


def normalized_angle_deg(angle):
    value = float(angle) % 360.0
    return value + 360.0 if value < 0.0 else value


def point_at_angle(x_value, radius, angle_deg):
    angle = math.radians(float(angle_deg))
    return Vector(float(x_value), float(radius) * math.cos(angle), float(radius) * math.sin(angle))


def face_from_points(points):
    return Part.Face(Part.makePolygon(list(points) + [points[0]]))


def make_sector_wedge(x_min, x_max, radius, center_deg, angle_deg):
    half_angle = 0.5 * float(angle_deg)
    low_angle = float(center_deg) - half_angle
    high_angle = float(center_deg) + half_angle

    p0 = Vector(float(x_min), 0, 0)
    p1 = point_at_angle(x_min, radius, low_angle)
    p2 = point_at_angle(x_min, radius, high_angle)
    p3 = Vector(float(x_max), 0, 0)
    p4 = point_at_angle(x_max, radius, low_angle)
    p5 = point_at_angle(x_max, radius, high_angle)

    faces = [
        face_from_points([p0, p1, p2]),
        face_from_points([p3, p5, p4]),
        face_from_points([p0, p3, p4, p1]),
        face_from_points([p0, p2, p5, p3]),
        face_from_points([p1, p4, p5, p2]),
    ]
    shell = Part.Shell(faces)
    solid = Part.Solid(shell)
    try:
        solid = solid.removeSplitter()
    except Exception:
        pass
    return solid, {
        "centerDeg": normalized_angle_deg(center_deg),
        "angleDeg": float(angle_deg),
        "lowAngleDeg": normalized_angle_deg(low_angle),
        "highAngleDeg": normalized_angle_deg(high_angle),
        "xMinMm": float(x_min),
        "xMaxMm": float(x_max),
        "radiusMm": float(radius),
        "periodicBoundaryPlanes": [
            {
                "name": "periodic_low",
                "angleDeg": normalized_angle_deg(low_angle),
                "radialDirectionYz": [
                    math.cos(math.radians(low_angle)),
                    math.sin(math.radians(low_angle)),
                ],
                "normalDirectionYz": [
                    -math.sin(math.radians(low_angle)),
                    math.cos(math.radians(low_angle)),
                ],
            },
            {
                "name": "periodic_high",
                "angleDeg": normalized_angle_deg(high_angle),
                "radialDirectionYz": [
                    math.cos(math.radians(high_angle)),
                    math.sin(math.radians(high_angle)),
                ],
                "normalDirectionYz": [
                    math.sin(math.radians(high_angle)),
                    -math.cos(math.radians(high_angle)),
                ],
            },
        ],
    }


def shape_yz_angle_deg(shape):
    try:
        center = shape.CenterOfMass
        if abs(center.y) + abs(center.z) > 1.0e-9:
            return normalized_angle_deg(math.degrees(math.atan2(center.z, center.y)))
    except Exception:
        pass
    box = shape.BoundBox
    center_y = 0.5 * (float(box.YMin) + float(box.YMax))
    center_z = 0.5 * (float(box.ZMin) + float(box.ZMax))
    if abs(center_y) + abs(center_z) <= 1.0e-9:
        return None
    return normalized_angle_deg(math.degrees(math.atan2(center_z, center_y)))


def choose_sector_center_deg(records, requested_center):
    if requested_center is not None:
        return normalized_angle_deg(requested_center), "requested"

    blade_records = [
        record for record in records if "blade" in prop_record_label(record)
    ]
    preferred = [
        record for record in blade_records if "blade_01" in prop_record_label(record)
    ]
    for source, candidates in (("blade_01_centroid", preferred), ("first_blade_centroid", blade_records)):
        for record in candidates:
            angle = shape_yz_angle_deg(record["shape"])
            if angle is not None:
                return angle, source
    return 90.0, "fallback_90deg"


def clipped_record_to_sector(record, sector_wedge, min_retained_fraction):
    original_shape = record["shape"]
    try:
        clipped = original_shape.common(sector_wedge)
        try:
            clipped = clipped.removeSplitter()
        except Exception:
            pass
    except Exception as exc:
        return None, {"name": record["name"], "label": record["label"], "error": repr(exc)}

    original_volume = abs(float(getattr(original_shape, "Volume", 0.0)))
    clipped_volume = abs(float(getattr(clipped, "Volume", 0.0)))
    retained_fraction = clipped_volume / original_volume if original_volume > 0.0 else 0.0
    row = {
        "name": record["name"],
        "label": record["label"],
        "originalVolume": original_volume,
        "clippedVolume": clipped_volume,
        "retainedFraction": retained_fraction,
        "shape": shape_summary(clipped),
    }
    if clipped_volume <= 1.0e-6 or retained_fraction < min_retained_fraction or len(clipped.Faces) == 0:
        return None, row

    clipped_record = dict(record)
    clipped_record["shape"] = clipped
    return clipped_record, row


def clip_records_to_sector(records, sector_wedge, min_retained_fraction):
    kept = []
    rows = []
    for record in records:
        clipped_record, row = clipped_record_to_sector(
            record,
            sector_wedge,
            min_retained_fraction,
        )
        rows.append(row)
        if clipped_record is not None:
            kept.append(clipped_record)
    return kept, rows


def collect_shapes(doc):
    shapes = []
    objects = []
    records = []
    for obj in doc.Objects:
        if hasattr(obj, "Shape") and not obj.Shape.isNull():
            box = obj.Shape.BoundBox
            if (
                len(obj.Shape.Faces) > 0
                and abs(box.XMin) < 1.0e6
                and abs(box.XMax) < 1.0e6
                and abs(box.YMin) < 1.0e6
                and abs(box.YMax) < 1.0e6
                and abs(box.ZMin) < 1.0e6
                and abs(box.ZMax) < 1.0e6
            ):
                shapes.append(obj.Shape)
                objects.append(obj.Name)
                records.append(
                    {
                        "name": obj.Name,
                        "label": getattr(obj, "Label", obj.Name),
                        "shape": obj.Shape,
                    }
                )
    return objects, shapes, records


def prop_record_label(record):
    return str(record.get("label") or record.get("name") or "").lower()


def select_prop_records(records):
    named_records = [
        record
        for record in records
        if "blade" in prop_record_label(record) or "hub" in prop_record_label(record)
    ]
    return named_records if named_records else records


def ordered_cut_records(records, hub_first=False):
    if hub_first:
        return sorted(records, key=lambda record: 0 if "hub" in prop_record_label(record) else 1)
    return sorted(records, key=lambda record: 1 if "hub" in prop_record_label(record) else 0)


def cut_fluid_with_records(base_shape, records, summary, hub_first=False):
    shape = base_shape
    summary["propCutShapeMode"] = "sequential"
    summary["propCutHubFirst"] = bool(hub_first)
    summary["propCutSequence"] = []
    for record in ordered_cut_records(records, hub_first=hub_first):
        shape = shape.cut(record["shape"])
        try:
            shape = shape.removeSplitter()
        except Exception:
            pass
        summary["propCutSequence"].append(
            {
                "name": record["name"],
                "label": record["label"],
                "fluidAfterCut": shape_summary(shape),
            }
        )
    return shape


def fused_cut_shape_from_records(records, summary, hub_first=False):
    ordered_records = ordered_cut_records(records, hub_first=hub_first)
    if not ordered_records:
        raise RuntimeError("No prop cut records are available to fuse.")

    shape = ordered_records[0]["shape"]
    rows = [
        {
            "name": ordered_records[0]["name"],
            "label": ordered_records[0]["label"],
            "shape": shape_summary(shape),
        }
    ]
    for record in ordered_records[1:]:
        shape = shape.fuse(record["shape"])
        try:
            shape = shape.removeSplitter()
        except Exception:
            pass
        rows.append(
            {
                "name": record["name"],
                "label": record["label"],
                "shape": shape_summary(shape),
            }
        )

    try:
        shape = shape.removeSplitter()
    except Exception:
        pass
    summary["propCutShapeMode"] = "fused"
    summary["propCutHubFirst"] = bool(hub_first)
    summary["propCutFusionSequence"] = rows
    summary["propCutFusedShape"] = shape_summary(shape)
    if not shape.isValid() or len(shape.Faces) == 0:
        raise RuntimeError("Fused prop cut shape is invalid.")
    return shape


def apply_blade_root_fillet(fused_shape, records, fillet_mm, min_edge_length_mm, summary):
    fillet = float(fillet_mm)
    if fillet <= 0.0:
        return fused_shape

    blade_shapes = [
        record["shape"] for record in records if "blade" in prop_record_label(record)
    ]
    hub_shapes = [
        record["shape"] for record in records if "hub" in prop_record_label(record)
    ]
    if not blade_shapes or not hub_shapes:
        raise RuntimeError("Blade root fillet requires both blade and hub cut records.")

    min_edge_length = float(min_edge_length_mm)
    blade_compound = Part.makeCompound(blade_shapes)
    hub_compound = Part.makeCompound(hub_shapes)
    selected_edges = []
    rows = []
    for index, edge in enumerate(fused_shape.Edges):
        try:
            blade_distance = float(edge.distToShape(blade_compound)[0])
            hub_distance = float(edge.distToShape(hub_compound)[0])
        except Exception as exc:
            rows.append({"edgeIndex": index, "error": repr(exc)})
            continue
        box = edge.BoundBox
        row = {
            "edgeIndex": index,
            "lengthMm": float(edge.Length),
            "bladeDistanceMm": blade_distance,
            "hubDistanceMm": hub_distance,
            "bbox": {
                "x": [float(box.XMin), float(box.XMax)],
                "y": [float(box.YMin), float(box.YMax)],
                "z": [float(box.ZMin), float(box.ZMax)],
            },
        }
        if edge.Length > max(1.0e-6, min_edge_length) and blade_distance <= 0.05 and hub_distance <= 0.05:
            selected_edges.append(edge)
            row["selected"] = True
        else:
            row["selected"] = False
        rows.append(row)

    attempts = []
    for radius in (fillet, fillet * 0.5, fillet * 0.25):
        if radius <= 0.0:
            continue
        try:
            filleted = fused_shape.makeFillet(radius, selected_edges)
            ok = bool(filleted.isValid() and len(filleted.Faces) > 0)
            attempts.append(
                {
                    "radiusMm": float(radius),
                    "ok": ok,
                    "shape": shape_summary(filleted),
                }
            )
            if ok:
                summary["bladeRootFillet"] = {
                    "requestedRadiusMm": fillet,
                    "appliedRadiusMm": float(radius),
                    "minEdgeLengthMm": min_edge_length,
                    "selectedEdgeCount": len(selected_edges),
                    "candidateEdges": rows,
                    "attempts": attempts,
                }
                return filleted
        except Exception as exc:
            attempts.append({"radiusMm": float(radius), "ok": False, "error": repr(exc)})

    summary["bladeRootFillet"] = {
        "requestedRadiusMm": fillet,
        "minEdgeLengthMm": min_edge_length,
        "selectedEdgeCount": len(selected_edges),
        "candidateEdges": rows,
        "attempts": attempts,
    }
    raise RuntimeError("Blade root fillet did not produce a valid fused cut shape.")


def apply_blade_root_clearance(records, clearance_mm, summary):
    clearance = float(clearance_mm)
    if clearance <= 0.0:
        return records

    hub_records = [
        record for record in records if "hub" in prop_record_label(record)
    ]
    if not hub_records:
        raise RuntimeError("Blade root clearance requires a hub cut record.")

    hub_compound = Part.makeCompound([record["shape"] for record in hub_records])
    hub_box = hub_compound.BoundBox
    hub_radius = max(
        abs(float(hub_box.YMin)),
        abs(float(hub_box.YMax)),
        abs(float(hub_box.ZMin)),
        abs(float(hub_box.ZMax)),
    )
    exclusion_radius = hub_radius + clearance
    exclusion_x_min = float(hub_box.XMin) - clearance
    exclusion_length = float(hub_box.XLength) + 2.0 * clearance
    exclusion = Part.makeCylinder(
        exclusion_radius,
        exclusion_length,
        Vector(exclusion_x_min, 0, 0),
        Vector(1, 0, 0),
    )

    adjusted = []
    rows = []
    for record in records:
        label = prop_record_label(record)
        if "blade" not in label:
            adjusted.append(record)
            continue

        original = record["shape"]
        trimmed = original.cut(exclusion)
        try:
            trimmed = trimmed.removeSplitter()
        except Exception:
            pass
        if len(trimmed.Solids) > 1:
            trimmed, discarded = keep_largest_solid(trimmed)
        else:
            discarded = []
        row = {
            "name": record["name"],
            "label": record["label"],
            "original": shape_summary(original),
            "trimmed": shape_summary(trimmed),
            "discardedSolids": discarded,
        }
        rows.append(row)
        if not trimmed.isValid() or trimmed.Volume <= 0.0:
            raise RuntimeError("Blade root clearance produced an invalid blade cut shape.")
        updated = dict(record)
        updated["shape"] = trimmed
        adjusted.append(updated)

    summary["bladeRootClearance"] = {
        "clearanceMm": clearance,
        "hubRadiusMm": float(hub_radius),
        "exclusionRadiusMm": float(exclusion_radius),
        "exclusionXMinMm": float(exclusion_x_min),
        "exclusionLengthMm": float(exclusion_length),
        "exclusion": shape_summary(exclusion),
        "blades": rows,
    }
    return adjusted


def keep_largest_solid(shape):
    if len(shape.Solids) <= 1:
        return shape, []

    solids = sorted(shape.Solids, key=lambda solid: abs(solid.Volume), reverse=True)
    return solids[0], [shape_summary(solid) for solid in solids[1:]]


def add_shape(doc, name, shape):
    obj = doc.addObject("Part::Feature", name)
    obj.Label = name
    obj.Shape = shape
    return obj


def stable_label(value):
    text = str(value or "").strip().lower()
    chars = [ch if ch.isalnum() else "_" for ch in text]
    label = "_".join(part for part in "".join(chars).split("_") if part)
    return label or "unnamed"


def read_section_points(path, scale):
    points = []
    with Path(path).open("r", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            points.append(
                Vector(
                    float(row["x"]) * scale,
                    float(row["y"]) * scale,
                    float(row["z"]) * scale,
                )
            )
    return points


def radial_overlap_points(points, overlap_mm):
    overlap = float(overlap_mm)
    if overlap <= 0.0:
        return list(points)

    adjusted = []
    for point in points:
        radius = math.hypot(float(point.y), float(point.z))
        if radius <= 1.0e-9:
            adjusted.append(Vector(point.x, point.y, point.z))
            continue
        target_radius = max(1.0e-6, radius - overlap)
        scale = target_radius / radius
        adjusted.append(Vector(point.x, point.y * scale, point.z * scale))
    return adjusted


def make_open_wire(points):
    if len(points) < 2:
        raise ValueError("Need at least two points for an open side wire.")
    if len(points) == 2:
        return Part.Wire([Part.makeLine(points[0], points[1])])
    curve = Part.BSplineCurve()
    curve.interpolate(points)
    return Part.Wire([curve.toShape()])


def split_section_sides(points, trailing_edge_min_gap_mm=0.0):
    if len(points) < 6:
        raise ValueError("Section has too few points to split into blade sides.")
    working = list(points)
    if working[0].distanceToPoint(working[-1]) <= 1.0e-7:
        working = working[:-1]

    # The OpenProp STEP exporter uses the first raw point as the flat TE cap
    # anchor, then lofts the remaining loop with a line between the two TE
    # cap endpoints. Keep that same convention here so the side shells track
    # the solid blade surfaces used in the CFD cutout.
    loop = working[1:]
    if len(loop) < 5:
        raise ValueError("Section loop has too few points after trailing-edge cap removal.")

    original_trailing_gap = loop[0].distanceToPoint(loop[-1])
    trailing_edge_adjusted = False
    if trailing_edge_min_gap_mm > 0.0 and original_trailing_gap < trailing_edge_min_gap_mm:
        if original_trailing_gap <= 1.0e-12:
            raise ValueError("Cannot widen a zero-length trailing-edge cap.")
        gap_direction = Vector(
            (loop[0].x - loop[-1].x) / original_trailing_gap,
            (loop[0].y - loop[-1].y) / original_trailing_gap,
            (loop[0].z - loop[-1].z) / original_trailing_gap,
        )
        half_delta = 0.5 * (float(trailing_edge_min_gap_mm) - original_trailing_gap)
        loop[0] = Vector(
            loop[0].x + gap_direction.x * half_delta,
            loop[0].y + gap_direction.y * half_delta,
            loop[0].z + gap_direction.z * half_delta,
        )
        loop[-1] = Vector(
            loop[-1].x - gap_direction.x * half_delta,
            loop[-1].y - gap_direction.y * half_delta,
            loop[-1].z - gap_direction.z * half_delta,
        )
        trailing_edge_adjusted = True

    trailing_mid = Vector(
        0.5 * (loop[0].x + loop[-1].x),
        0.5 * (loop[0].y + loop[-1].y),
        0.5 * (loop[0].z + loop[-1].z),
    )
    leading_index = max(
        range(1, len(loop) - 1),
        key=lambda index: loop[index].distanceToPoint(trailing_mid),
    )
    side_a = loop[: leading_index + 1]
    side_b = list(reversed(loop[leading_index:]))
    return side_a, side_b, {
        "pointCount": len(points),
        "loopPointCount": len(loop),
        "leadingIndex": leading_index,
        "sideAPointCount": len(side_a),
        "sideBPointCount": len(side_b),
        "trailingEndpointGapMm": float(loop[0].distanceToPoint(loop[-1])),
        "originalTrailingEndpointGapMm": float(original_trailing_gap),
        "trailingEdgeMinGapMm": float(trailing_edge_min_gap_mm),
        "trailingEdgeAdjusted": trailing_edge_adjusted,
        "chordProxyMm": float(loop[leading_index].distanceToPoint(trailing_mid)),
    }


def side_surface_records(section_dir, blade_count, export_scale, summary):
    section_root = Path(section_dir)
    if not section_root.is_dir():
        raise FileNotFoundError(str(section_root))

    records = []
    summary["sideSurfaceBuild"] = {
        "sectionDir": str(section_root),
        "bladeCount": int(blade_count),
        "exportScale": float(export_scale),
        "sections": [],
    }
    for blade_index in range(1, blade_count + 1):
        paths = sorted(section_root.glob("blade_%02d_section_*.csv" % blade_index))
        if len(paths) < 2:
            raise RuntimeError("Expected at least two section CSVs for blade_%02d." % blade_index)

        side_wires = {"side_a": [], "side_b": []}
        blade_section_summaries = []
        for path in paths:
            side_a, side_b, split_summary = split_section_sides(
                read_section_points(path, export_scale)
            )
            side_wires["side_a"].append(make_open_wire(side_a))
            side_wires["side_b"].append(make_open_wire(side_b))
            split_summary["section"] = path.name
            blade_section_summaries.append(split_summary)

        summary["sideSurfaceBuild"]["sections"].append(
            {
                "blade": blade_index,
                "sectionCount": len(paths),
                "first": blade_section_summaries[0],
                "mid": blade_section_summaries[len(blade_section_summaries) // 2],
                "last": blade_section_summaries[-1],
            }
        )

        for side_name, wires in side_wires.items():
            shape = Part.makeLoft(wires, False, False, False)
            try:
                shape = shape.removeSplitter()
            except Exception:
                pass
            records.append(
                {
                    "name": "blade_%02d_%s" % (blade_index, side_name),
                    "label": "blade_%02d_%s" % (blade_index, side_name),
                    "shape": shape,
                    "blade": blade_index,
                    "side": side_name,
                }
            )
    return records


def cap_section_face(side_a_wire, side_b_wire, te_wire, chamfer_a_wire=None, chamfer_b_wire=None):
    cap_edges = (
        list(side_a_wire.Edges)
        + list(side_b_wire.Edges)
        + list(te_wire.Edges)
    )
    if chamfer_a_wire is not None:
        cap_edges += list(chamfer_a_wire.Edges)
    if chamfer_b_wire is not None:
        cap_edges += list(chamfer_b_wire.Edges)
    return Part.makeFilledFace(Part.Wire(cap_edges).Edges)


def line_wire(p1, p2):
    return Part.Wire([Part.makeLine(p1, p2)])


def make_solid_from_faces(faces, tolerances=(1.0e-6, 1.0e-4, 1.0e-3, 1.0e-2, 1.0e-1)):
    attempts = []

    def try_solid(shell, method):
        for constructor_name, constructor in (
            ("Part.Solid", lambda item: Part.Solid(item)),
            ("Part.makeSolid", lambda item: Part.makeSolid(item)),
        ):
            try:
                solid = constructor(shell)
                ok = bool(solid.isValid() and solid.isClosed() and len(solid.Solids) > 0)
                attempts.append(
                    {
                        "method": method,
                        "constructor": constructor_name,
                        "ok": ok,
                        "shellClosed": bool(shell.isClosed()),
                        "solid": shape_summary(solid),
                    }
                )
                if ok:
                    return solid
            except Exception as exc:
                attempts.append(
                    {
                        "method": method,
                        "constructor": constructor_name,
                        "ok": False,
                        "error": repr(exc),
                    }
                )
        return None

    direct_shell = Part.Shell(faces)
    solid = try_solid(direct_shell, "direct")
    if solid is not None:
        return solid, attempts

    for tolerance in tolerances:
        shell = Part.Shell(faces)
        try:
            result = shell.sewShape(float(tolerance))
        except TypeError:
            result = shell.sewShape()
        except Exception as exc:
            attempts.append({"method": "sewShape", "tolerance": tolerance, "ok": False, "error": repr(exc)})
            continue
        if result is not None:
            shell = result
        solid = try_solid(shell, "sewShape_%g" % tolerance)
        if solid is not None:
            return solid, attempts

    return None, attempts


def side_split_blade_records(
    section_dir,
    blade_count,
    export_scale,
    summary,
    blade_edge_chamfer_mm=0.0,
    blade_root_overlap_mm=0.0,
):
    section_root = Path(section_dir)
    if not section_root.is_dir():
        raise FileNotFoundError(str(section_root))

    records = []
    build_rows = []
    for blade_index in range(1, blade_count + 1):
        paths = sorted(section_root.glob("blade_%02d_section_*.csv" % blade_index))
        if len(paths) < 2:
            raise RuntimeError("Expected at least two section CSVs for blade_%02d." % blade_index)

        side_a_wires = []
        side_b_wires = []
        te_wires = []
        cap_wires = []
        split_rows = []
        for section_index, path in enumerate(paths):
            raw_points = read_section_points(path, export_scale)
            section_points = raw_points
            section_name = path.name
            if section_index == 0 and blade_root_overlap_mm > 0.0:
                inner_points = radial_overlap_points(raw_points, blade_root_overlap_mm)
                side_a, side_b, split_summary = split_section_sides(
                    inner_points,
                    blade_edge_chamfer_mm,
                )
                side_a_wires.append(make_open_wire(side_a))
                side_b_wires.append(make_open_wire(side_b))
                te_wire = line_wire(side_a[0], side_b[0])
                te_wires.append(te_wire)
                cap_wires.append((side_a_wires[-1], side_b_wires[-1], te_wire))
                split_summary["section"] = path.name
                split_summary["syntheticRootOverlapSection"] = True
                split_summary["rootOverlapMm"] = float(blade_root_overlap_mm)
                split_rows.append(split_summary)

            side_a, side_b, split_summary = split_section_sides(
                section_points,
                blade_edge_chamfer_mm,
            )
            side_a_wires.append(make_open_wire(side_a))
            side_b_wires.append(make_open_wire(side_b))
            te_wire = line_wire(side_a[0], side_b[0])
            te_wires.append(te_wire)
            cap_wires.append((side_a_wires[-1], side_b_wires[-1], te_wire))
            split_summary["section"] = section_name
            split_summary["syntheticRootOverlapSection"] = False
            split_rows.append(split_summary)

        side_a_face = Part.makeLoft(side_a_wires, False, True, False)
        side_b_face = Part.makeLoft(side_b_wires, False, True, False)
        trailing_edge_face = Part.makeLoft(te_wires, False, True, False)
        root_cap = cap_section_face(*cap_wires[0])
        tip_cap = cap_section_face(*cap_wires[-1])
        faces = (
            list(side_a_face.Faces)
            + list(side_b_face.Faces)
            + list(trailing_edge_face.Faces)
            + [root_cap, tip_cap]
        )
        solid, solid_attempts = make_solid_from_faces(faces)
        if solid is None:
            summary.setdefault("sideSplitBladeBuildErrors", []).append(
                {"blade": blade_index, "solidAttempts": solid_attempts}
            )
            raise RuntimeError("Side-split blade_%02d did not produce a valid closed solid." % blade_index)
        try:
            solid = solid.removeSplitter()
        except Exception:
            pass

        records.append(
            {
                "name": "blade_%02d_side_split" % blade_index,
                "label": "blade_%02d_side_split" % blade_index,
                "shape": solid,
            }
        )
        build_rows.append(
            {
                "blade": blade_index,
                "sectionCount": len(paths),
                "shape": shape_summary(solid),
                "solidAttempts": solid_attempts,
                "faceBuild": {
                    "sideA": shape_summary(side_a_face),
                    "sideB": shape_summary(side_b_face),
                    "trailingEdge": shape_summary(trailing_edge_face),
                    "rootCap": shape_summary(root_cap),
                    "tipCap": shape_summary(tip_cap),
                },
                "first": split_rows[0],
                "mid": split_rows[len(split_rows) // 2],
                "last": split_rows[-1],
            }
        )

    summary["sideSplitBladeBuild"] = {
        "sectionDir": str(section_root),
        "bladeCount": int(blade_count),
        "exportScale": float(export_scale),
        "bladeEdgeCleanupMode": "minimum_trailing_edge_gap",
        "bladeEdgeChamferMm": float(blade_edge_chamfer_mm),
        "bladeRootOverlapMm": float(blade_root_overlap_mm),
        "blades": build_rows,
    }
    return records


def general_fuse_with_tools(base_shape, tool_shapes, tolerance):
    errors = []
    for args in ((tool_shapes, tolerance), (tool_shapes,)):
        try:
            return base_shape.generalFuse(*args)
        except Exception as exc:
            errors.append(repr(exc))
    raise RuntimeError("generalFuse failed: %s" % errors)


def select_imprinted_side_shape(history, input_index, original_shape):
    try:
        candidates = list(history[input_index])
    except Exception:
        return original_shape, {"source": "original_fallback", "candidateCount": 0}

    face_candidates = [
        candidate
        for candidate in candidates
        if len(getattr(candidate, "Faces", [])) > 0 and abs(float(candidate.Volume)) < 1.0e-6
    ]
    if not face_candidates:
        face_candidates = [
            candidate for candidate in candidates if len(getattr(candidate, "Faces", [])) > 0
        ]
    if not face_candidates:
        return original_shape, {"source": "original_fallback", "candidateCount": len(candidates)}

    shape = Part.makeCompound(face_candidates) if len(face_candidates) > 1 else face_candidates[0]
    return shape, {
        "source": "generalFuseHistory",
        "candidateCount": len(candidates),
        "faceCandidateCount": len(face_candidates),
    }


def imprint_side_surfaces(rotating_fluid, side_records, summary, tolerance):
    if not side_records:
        return rotating_fluid, []

    fused, history = general_fuse_with_tools(
        rotating_fluid,
        [record["shape"] for record in side_records],
        tolerance,
    )
    solids = sorted(fused.Solids, key=lambda solid: abs(solid.Volume), reverse=True)
    if not solids:
        raise RuntimeError("Side-surface imprint did not produce a solid rotating fluid body.")

    imprinted_fluid = solids[0]
    imprinted_records = []
    history_summary = []
    for index, record in enumerate(side_records, start=1):
        shape, shape_record = select_imprinted_side_shape(history, index, record["shape"])
        imprinted = dict(record)
        imprinted["shape"] = shape
        imprinted_records.append(imprinted)
        history_summary.append(
            {
                "name": record["name"],
                **shape_record,
                "shape": shape_summary(shape),
            }
        )

    summary["sideSurfaceImprint"] = {
        "tolerance": float(tolerance),
        "fused": shape_summary(fused),
        "solidCount": len(solids),
        "discardedSolids": [shape_summary(solid) for solid in solids[1:]],
        "sideHistory": history_summary,
    }
    return imprinted_fluid, imprinted_records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prop-step", default=os.environ.get("OPENPROP_PROP_STEP", ""))
    parser.add_argument("--out-step", default=os.environ.get("OPENPROP_OUT_STEP", ""))
    parser.add_argument("--summary", default=os.environ.get("OPENPROP_DOMAIN_SUMMARY", ""))
    parser.add_argument("--diameter-mm", type=float, default=381.0)
    parser.add_argument(
        "--upstream-diameters",
        type=float,
        default=float(os.environ.get("OPENPROP_UPSTREAM_DIAMETERS", "3.0")),
    )
    parser.add_argument(
        "--downstream-diameters",
        type=float,
        default=float(os.environ.get("OPENPROP_DOWNSTREAM_DIAMETERS", "4.0")),
    )
    parser.add_argument(
        "--outer-radius-diameters",
        type=float,
        default=float(os.environ.get("OPENPROP_OUTER_RADIUS_DIAMETERS", "4.0")),
    )
    parser.add_argument(
        "--rotor-radius-diameters",
        type=float,
        default=float(os.environ.get("OPENPROP_ROTOR_RADIUS_DIAMETERS", "0.65")),
    )
    parser.add_argument(
        "--rotor-half-length-diameters",
        type=float,
        default=float(os.environ.get("OPENPROP_ROTOR_HALF_LENGTH_DIAMETERS", "0.60")),
    )
    parser.add_argument("--section-dir", default=os.environ.get("OPENPROP_SECTION_DIR", ""))
    parser.add_argument("--blade-count", type=int, default=int(os.environ.get("OPENPROP_BLADE_COUNT", "3")))
    parser.add_argument("--export-scale", type=float, default=float(os.environ.get("OPENPROP_EXPORT_SCALE", "1000")))
    parser.add_argument(
        "--blade-solid-mode",
        choices=["imported", "side-split"],
        default=os.environ.get("OPENPROP_BLADE_SOLID_MODE", "imported"),
    )
    parser.add_argument(
        "--blade-edge-chamfer-mm",
        type=float,
        default=float(os.environ.get("OPENPROP_BLADE_EDGE_CHAMFER_MM", "0.0")),
    )
    parser.add_argument(
        "--blade-root-clearance-mm",
        type=float,
        default=float(os.environ.get("OPENPROP_BLADE_ROOT_CLEARANCE_MM", "0.0")),
    )
    parser.add_argument(
        "--blade-root-overlap-mm",
        type=float,
        default=float(os.environ.get("OPENPROP_BLADE_ROOT_OVERLAP_MM", "0.0")),
    )
    parser.add_argument(
        "--blade-root-fillet-mm",
        type=float,
        default=float(os.environ.get("OPENPROP_BLADE_ROOT_FILLET_MM", "0.0")),
    )
    parser.add_argument(
        "--blade-root-fillet-min-edge-mm",
        type=float,
        default=float(os.environ.get("OPENPROP_BLADE_ROOT_FILLET_MIN_EDGE_MM", "0.0")),
    )
    parser.add_argument(
        "--prop-cut-tool-mode",
        choices=["sequential", "fused"],
        default=os.environ.get("OPENPROP_PROP_CUT_TOOL_MODE", "sequential"),
    )
    parser.add_argument(
        "--side-surface-mode",
        choices=["detached", "imprint"],
        default=os.environ.get("OPENPROP_SIDE_SURFACE_MODE", "detached"),
    )
    parser.add_argument(
        "--imprint-tolerance",
        type=float,
        default=float(os.environ.get("OPENPROP_IMPRINT_TOLERANCE", "0.001")),
    )
    parser.add_argument(
        "--include-side-surface-baffles",
        action="store_true",
        default=os.environ.get("OPENPROP_INCLUDE_SIDE_SURFACE_BAFFLES", "").lower()
        in ("1", "true", "yes"),
    )
    parser.add_argument(
        "--include-blade-baffles",
        action="store_true",
        default=os.environ.get("OPENPROP_INCLUDE_BLADE_BAFFLES", "").lower() in ("1", "true", "yes"),
    )
    parser.add_argument(
        "--include-prop-solid-bodies",
        action="store_true",
        default=os.environ.get("OPENPROP_INCLUDE_PROP_SOLID_BODIES", "").lower() in ("1", "true", "yes"),
    )
    parser.add_argument(
        "--domain-mode",
        choices=["full", "sector"],
        default=os.environ.get("OPENPROP_DOMAIN_MODE", "full"),
    )
    parser.add_argument(
        "--sector-angle-deg",
        type=float,
        default=float(os.environ.get("OPENPROP_SECTOR_ANGLE_DEG", "120.0")),
    )
    parser.add_argument(
        "--sector-center-deg",
        type=optional_float,
        default=optional_float(os.environ.get("OPENPROP_SECTOR_CENTER_DEG", "")),
    )
    parser.add_argument(
        "--sector-min-retained-fraction",
        type=float,
        default=float(os.environ.get("OPENPROP_SECTOR_MIN_RETAINED_FRACTION", "0.02")),
    )
    argv = sys.argv[1:]
    if argv and argv[0].lower().endswith(".py"):
        argv = argv[1:]
    args = parser.parse_args(argv)
    if not args.prop_step or not args.out_step or not args.summary:
        raise SystemExit(
            "Set --prop-step/--out-step/--summary or OPENPROP_PROP_STEP, "
            "OPENPROP_OUT_STEP, and OPENPROP_DOMAIN_SUMMARY."
        )

    prop_step = Path(args.prop_step)
    out_step = Path(args.out_step)
    summary_path = Path(args.summary)
    out_step.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    d = args.diameter_mm
    upstream = args.upstream_diameters * d
    downstream = args.downstream_diameters * d
    outer_radius = args.outer_radius_diameters * d
    rotor_radius = args.rotor_radius_diameters * d
    rotor_half = args.rotor_half_length_diameters * d

    summary = {
        "success": False,
        "propStep": str(prop_step),
        "outStep": str(out_step),
        "diameterMm": d,
        "upstreamMm": upstream,
        "downstreamMm": downstream,
        "outerRadiusMm": outer_radius,
        "rotorRadiusMm": rotor_radius,
        "rotorXMinMm": -rotor_half,
        "rotorXMaxMm": rotor_half,
        "includeBladeBaffles": bool(args.include_blade_baffles),
        "includePropSolidBodies": bool(args.include_prop_solid_bodies),
        "includeSideSurfaceBaffles": bool(args.include_side_surface_baffles),
        "sideSurfaceMode": args.side_surface_mode,
        "imprintTolerance": float(args.imprint_tolerance),
        "sectionDir": str(args.section_dir),
        "bladeCount": int(args.blade_count),
        "bladeSolidMode": args.blade_solid_mode,
        "bladeEdgeChamferMm": float(args.blade_edge_chamfer_mm),
        "bladeRootClearanceMm": float(args.blade_root_clearance_mm),
        "bladeRootOverlapMm": float(args.blade_root_overlap_mm),
        "bladeRootFilletMm": float(args.blade_root_fillet_mm),
        "bladeRootFilletMinEdgeMm": float(args.blade_root_fillet_min_edge_mm),
        "propCutToolMode": args.prop_cut_tool_mode,
        "domainModeRequest": args.domain_mode,
        "errors": [],
    }

    try:
        if not prop_step.exists():
            raise FileNotFoundError(str(prop_step))

        source_doc = App.newDocument("openprop_source")
        Import.insert(str(prop_step), source_doc.Name)
        source_doc.recompute()
        object_names, _, source_records = collect_shapes(source_doc)
        selected_records = select_prop_records(source_records)
        if args.blade_solid_mode == "side-split":
            generated_blades = side_split_blade_records(
                args.section_dir,
                args.blade_count,
                args.export_scale,
                summary,
                args.blade_edge_chamfer_mm,
                args.blade_root_overlap_mm,
            )
            hub_records = [
                record
                for record in selected_records
                if "hub" in prop_record_label(record)
            ]
            if not hub_records:
                raise RuntimeError("Side-split blade mode requires a hub record from the imported STEP.")
            selected_records = generated_blades + hub_records
        prop_shapes = [record["shape"] for record in selected_records]
        if not prop_shapes:
            raise RuntimeError("No shapes were imported from prop STEP.")
        side_records = []
        if args.include_side_surface_baffles:
            side_records = side_surface_records(
                args.section_dir,
                args.blade_count,
                args.export_scale,
                summary,
            )

        outer_cylinder = Part.makeCylinder(
            outer_radius,
            upstream + downstream,
            Vector(-upstream, 0, 0),
            Vector(1, 0, 0),
        )
        rotor_cylinder = Part.makeCylinder(
            rotor_radius,
            2.0 * rotor_half,
            Vector(-rotor_half, 0, 0),
            Vector(1, 0, 0),
        )

        cut_records = selected_records
        side_records_for_export = side_records
        outer_base = outer_cylinder
        rotor_base = rotor_cylinder
        summary["sourceObjects"] = object_names
        summary["selectedSourceObjects"] = [record["name"] for record in selected_records]
        summary["propCompound"] = shape_summary(Part.makeCompound(prop_shapes))
        summary["domainMode"] = "full_prop_cutout"

        if args.domain_mode == "sector":
            if args.sector_angle_deg <= 0.0 or args.sector_angle_deg >= 360.0:
                raise ValueError("--sector-angle-deg must be greater than 0 and less than 360.")
            sector_center, sector_center_source = choose_sector_center_deg(
                selected_records,
                args.sector_center_deg,
            )
            sector_wedge, sector_meta = make_sector_wedge(
                -upstream,
                downstream,
                outer_radius * 1.25,
                sector_center,
                args.sector_angle_deg,
            )
            outer_base = outer_cylinder.common(sector_wedge)
            rotor_base = rotor_cylinder.common(sector_wedge)
            try:
                outer_base = outer_base.removeSplitter()
                rotor_base = rotor_base.removeSplitter()
            except Exception:
                pass
            cut_records, cut_rows = clip_records_to_sector(
                selected_records,
                sector_wedge,
                args.sector_min_retained_fraction,
            )
            side_records_for_export, side_rows = clip_records_to_sector(
                side_records,
                sector_wedge,
                args.sector_min_retained_fraction,
            )
            if not cut_records:
                raise RuntimeError("Sector clipping removed all prop cut records.")
            summary["domainMode"] = "sector_periodic_cutout"
            summary["sector"] = {
                **sector_meta,
                "centerSource": sector_center_source,
                "minRetainedFraction": float(args.sector_min_retained_fraction),
                "wedge": shape_summary(sector_wedge),
                "outerBase": shape_summary(outer_base),
                "rotorBase": shape_summary(rotor_base),
                "cutRecordRows": cut_rows,
                "sideSurfaceRows": side_rows,
                "keptCutLabels": [record["label"] for record in cut_records],
                "keptSideLabels": [record["label"] for record in side_records_for_export],
            }
            summary["selectedSectorObjects"] = [record["name"] for record in cut_records]

        cut_records = apply_blade_root_clearance(
            cut_records,
            args.blade_root_clearance_mm,
            summary,
        )
        summary["cutPropCompound"] = shape_summary(Part.makeCompound([record["shape"] for record in cut_records]))

        stationary_fluid = outer_base.cut(rotor_base)
        blade_wall_shapes = []
        try:
            if args.prop_cut_tool_mode == "fused":
                fused_cut_shape = fused_cut_shape_from_records(
                    cut_records,
                    summary,
                    hub_first=args.blade_solid_mode == "side-split",
                )
                fused_cut_shape = apply_blade_root_fillet(
                    fused_cut_shape,
                    cut_records,
                    args.blade_root_fillet_mm,
                    args.blade_root_fillet_min_edge_mm,
                    summary,
                )
                rotating_fluid = rotor_base.cut(fused_cut_shape)
            else:
                rotating_fluid = cut_fluid_with_records(
                    rotor_base,
                    cut_records,
                    summary,
                    hub_first=args.blade_solid_mode == "side-split",
                )
        except Exception as exc:
            summary["domainMode"] = (
                "hub_cutout_with_blade_wall_baffles"
                if args.include_blade_baffles
                else "hub_cutout_rotating_stationary_scaffold"
            )
            summary["fullPropCutoutError"] = repr(exc)
            hub_shapes = []
            for record in cut_records:
                label = str(record["label"]).lower()
                shape = record["shape"]
                if "hub" in label:
                    hub_shapes.append(shape)
                elif "blade" in label:
                    blade_wall_shapes.append(shape)
            if not hub_shapes:
                raise
            rotating_fluid = rotor_base.cut(Part.makeCompound(hub_shapes))

        for label, shape in [
            ("stationary_fluid", stationary_fluid),
            ("rotating_fluid", rotating_fluid),
        ]:
            try:
                shape = shape.removeSplitter()
            except Exception:
                pass
            if label == "stationary_fluid":
                stationary_fluid = shape
            else:
                rotating_fluid, discarded_solids = keep_largest_solid(shape)
                if discarded_solids:
                    summary["rotatingFluidDiscardedSolids"] = discarded_solids

        if args.include_side_surface_baffles and args.side_surface_mode == "imprint":
            rotating_fluid, side_records_for_export = imprint_side_surfaces(
                rotating_fluid,
                side_records_for_export,
                summary,
                args.imprint_tolerance,
            )

        summary["outerCylinder"] = shape_summary(outer_cylinder)
        summary["rotorCylinder"] = shape_summary(rotor_cylinder)
        summary["outerBase"] = shape_summary(outer_base)
        summary["rotorBase"] = shape_summary(rotor_base)
        summary["stationaryFluid"] = shape_summary(stationary_fluid)
        summary["rotatingFluid"] = shape_summary(rotating_fluid)
        summary["sideSurfaceBaffles"] = [
            {
                "name": record["name"],
                "blade": record["blade"],
                "side": record["side"],
                "shape": shape_summary(record["shape"]),
            }
            for record in side_records_for_export
        ]
        summary["propSolidBodies"] = [
            {
                "name": "prop_solid_%s" % stable_label(record["label"]),
                "sourceName": record["name"],
                "label": record["label"],
                "shape": shape_summary(record["shape"]),
            }
            for record in cut_records
        ]

        if not stationary_fluid.isValid():
            raise RuntimeError("stationary_fluid shape is invalid")
        if not rotating_fluid.isValid():
            raise RuntimeError("rotating_fluid shape is invalid")
        if stationary_fluid.Volume <= 0 or rotating_fluid.Volume <= 0:
            raise RuntimeError("fluid volume is not positive")

        out_doc = App.newDocument("openprop_openwater_domain")
        objects = []
        objects.append(add_shape(out_doc, "stationary_fluid", stationary_fluid))
        objects.append(add_shape(out_doc, "rotating_fluid", rotating_fluid))
        if args.include_prop_solid_bodies:
            for record in cut_records:
                objects.append(
                    add_shape(
                        out_doc,
                        "prop_solid_%s" % stable_label(record["label"]),
                        record["shape"],
                    )
                )
        for record in side_records_for_export:
            objects.append(add_shape(out_doc, record["name"], record["shape"]))
        if args.include_blade_baffles:
            for index, blade_shape in enumerate(blade_wall_shapes, start=1):
                objects.append(add_shape(out_doc, "blade_wall_%02d" % index, blade_shape))
        out_doc.recompute()
        Import.export(objects, str(out_step))

        summary["outStepExists"] = out_step.exists()
        summary["outStepBytes"] = out_step.stat().st_size if out_step.exists() else 0
        summary["success"] = bool(summary["outStepExists"] and summary["outStepBytes"] > 0)
    except Exception:
        summary["fatalTrace"] = traceback.format_exc()
        summary["errors"].append("build_domain")
    finally:
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return 0 if summary["success"] else 1


raise SystemExit(main())
