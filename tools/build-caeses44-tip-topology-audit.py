import argparse
import csv
import json
import traceback
from pathlib import Path

import FreeCAD as App
import Import
import Part
from FreeCAD import Vector


def parse_point(text):
    parts = [float(item.strip()) for item in text.split(",")]
    if len(parts) != 3:
        raise ValueError("Point must be x,y,z.")
    return Vector(parts[0], parts[1], parts[2])


def shape_summary(shape):
    box = shape.BoundBox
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
    }


def check_shape(shape):
    for args in ((True,), tuple()):
        try:
            result = shape.check(*args)
            return {"ok": True, "result": str(result)}
        except Exception as exc:
            last = repr(exc)
    return {"ok": False, "error": last}


def distance_to_point(shape, point):
    try:
        vertex = Part.Vertex(point)
        dist = shape.distToShape(vertex)[0]
        return float(dist)
    except Exception:
        box = shape.BoundBox
        cx = 0.5 * (box.XMin + box.XMax)
        cy = 0.5 * (box.YMin + box.YMax)
        cz = 0.5 * (box.ZMin + box.ZMax)
        return float((Vector(cx, cy, cz) - point).Length)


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


def edge_row(edge, index, point):
    return {
        "index": int(index),
        "lengthMm": float(edge.Length),
        "distanceToProbeMm": distance_to_point(edge, point),
        "isValid": bool(edge.isValid()),
        "bbox": bbox_dict(edge),
    }


def face_row(face, index, point):
    return {
        "index": int(index),
        "areaMm2": float(face.Area),
        "distanceToProbeMm": distance_to_point(face, point),
        "isValid": bool(face.isValid()),
        "bbox": bbox_dict(face),
    }


def count_lt(values, threshold):
    return int(sum(1 for value in values if value < threshold))


def collect_records(doc):
    records = []
    for obj in doc.Objects:
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull():
            continue
        records.append({"name": obj.Name, "label": obj.Label, "shape": shape})
    return records


def audit_shape(record, point, closest_count):
    shape = record["shape"]
    edges = [edge_row(edge, i, point) for i, edge in enumerate(shape.Edges, start=1)]
    faces = [face_row(face, i, point) for i, face in enumerate(shape.Faces, start=1)]
    edge_lengths = [row["lengthMm"] for row in edges]
    face_areas = [row["areaMm2"] for row in faces]
    x_max = shape.BoundBox.XMax
    tip_edges = [row for row in edges if row["bbox"]["xMax"] >= x_max - 2.0]
    tip_faces = [row for row in faces if row["bbox"]["xMax"] >= x_max - 2.0]
    return {
        "name": record["name"],
        "label": record["label"],
        "summary": shape_summary(shape),
        "check": check_shape(shape),
        "edgeStats": {
            "minLengthMm": min(edge_lengths) if edge_lengths else None,
            "countLt0p01": count_lt(edge_lengths, 0.01),
            "countLt0p05": count_lt(edge_lengths, 0.05),
            "countLt0p1": count_lt(edge_lengths, 0.1),
            "countLt0p5": count_lt(edge_lengths, 0.5),
            "countLt1p0": count_lt(edge_lengths, 1.0),
        },
        "faceStats": {
            "minAreaMm2": min(face_areas) if face_areas else None,
            "countLt0p001": count_lt(face_areas, 0.001),
            "countLt0p01": count_lt(face_areas, 0.01),
            "countLt0p1": count_lt(face_areas, 0.1),
            "countLt1p0": count_lt(face_areas, 1.0),
        },
        "closestEdgesToProbe": sorted(edges, key=lambda row: row["distanceToProbeMm"])[:closest_count],
        "closestFacesToProbe": sorted(faces, key=lambda row: row["distanceToProbeMm"])[:closest_count],
        "shortestEdges": sorted(edges, key=lambda row: row["lengthMm"])[:closest_count],
        "smallestFaces": sorted(faces, key=lambda row: row["areaMm2"])[:closest_count],
        "tipRegion": {
            "xMaxMm": float(x_max),
            "edgeCountWithin2MmOfXMax": len(tip_edges),
            "faceCountWithin2MmOfXMax": len(tip_faces),
            "minTipEdgeLengthMm": min([row["lengthMm"] for row in tip_edges]) if tip_edges else None,
            "minTipFaceAreaMm2": min([row["areaMm2"] for row in tip_faces]) if tip_faces else None,
            "closestTipEdgesToProbe": sorted(tip_edges, key=lambda row: row["distanceToProbeMm"])[:closest_count],
            "closestTipFacesToProbe": sorted(tip_faces, key=lambda row: row["distanceToProbeMm"])[:closest_count],
        },
    }


def audit_step(label, step_path, point, closest_count):
    doc = App.newDocument("audit_" + label.replace("-", "_"))
    Import.insert(str(step_path), doc.Name)
    doc.recompute()
    records = collect_records(doc)
    return {
        "label": label,
        "stepPath": str(step_path),
        "stepBytes": step_path.stat().st_size if step_path.exists() else 0,
        "objectCount": len(records),
        "objects": [audit_shape(record, point, closest_count) for record in records],
    }


def flatten_csv_rows(audit):
    rows = []
    for case in audit["cases"]:
        for obj in case["objects"]:
            summary = obj["summary"]
            edge_stats = obj["edgeStats"]
            face_stats = obj["faceStats"]
            tip = obj["tipRegion"]
            rows.append(
                {
                    "case": case["label"],
                    "object": obj["label"],
                    "isValid": summary["isValid"],
                    "checkOk": obj["check"]["ok"],
                    "solids": summary["solids"],
                    "faces": summary["faces"],
                    "edges": summary["edges"],
                    "volume": summary["volume"],
                    "area": summary["area"],
                    "xMax": summary["bbox"]["xMax"],
                    "minEdgeLengthMm": edge_stats["minLengthMm"],
                    "edgesLt0p1": edge_stats["countLt0p1"],
                    "edgesLt0p5": edge_stats["countLt0p5"],
                    "minFaceAreaMm2": face_stats["minAreaMm2"],
                    "facesLt0p1": face_stats["countLt0p1"],
                    "tipEdgeCountWithin2MmOfXMax": tip["edgeCountWithin2MmOfXMax"],
                    "tipFaceCountWithin2MmOfXMax": tip["faceCountWithin2MmOfXMax"],
                    "minTipEdgeLengthMm": tip["minTipEdgeLengthMm"],
                    "minTipFaceAreaMm2": tip["minTipFaceAreaMm2"],
                    "closestEdgeDistanceToProbeMm": obj["closestEdgesToProbe"][0]["distanceToProbeMm"] if obj["closestEdgesToProbe"] else None,
                    "closestEdgeLengthMm": obj["closestEdgesToProbe"][0]["lengthMm"] if obj["closestEdgesToProbe"] else None,
                    "closestFaceDistanceToProbeMm": obj["closestFacesToProbe"][0]["distanceToProbeMm"] if obj["closestFacesToProbe"] else None,
                    "closestFaceAreaMm2": obj["closestFacesToProbe"][0]["areaMm2"] if obj["closestFacesToProbe"] else None,
                }
            )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", action="append", default=[], help="Case in label=path form. May be repeated.")
    parser.add_argument("--probe-point", default="188.525513,26.455306,28.158678")
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--csv-out", required=True)
    parser.add_argument("--closest-count", type=int, default=8)
    args, _unknown = parser.parse_known_args()

    point = parse_point(args.probe_point)
    audit = {
        "success": False,
        "probePoint": {"x": float(point.x), "y": float(point.y), "z": float(point.z)},
        "cases": [],
        "errors": [],
    }
    try:
        if not args.case:
            raise ValueError("At least one --case label=path is required.")
        for item in args.case:
            if "=" not in item:
                raise ValueError("--case must be label=path.")
            label, path_text = item.split("=", 1)
            path = Path(path_text)
            if not path.exists():
                raise FileNotFoundError(str(path))
            audit["cases"].append(audit_step(label, path, point, args.closest_count))
        audit["success"] = True
    except Exception as exc:
        audit["errors"].append(repr(exc))
        audit["fatalTrace"] = traceback.format_exc()

    json_path = Path(args.json_out)
    csv_path = Path(args.csv_out)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(audit, indent=2, default=str), encoding="utf-8")
    rows = flatten_csv_rows(audit)
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()) if rows else ["case"])
        writer.writeheader()
        writer.writerows(rows)
    return 0 if audit["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
