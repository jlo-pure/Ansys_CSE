import argparse
import json
import traceback
from pathlib import Path

import FreeCAD as App
import Import
import Part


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
    doc = App.newDocument("tip_repair_source")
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


def export_shape(step_path, name, shape):
    doc = App.newDocument("tip_repair_export")
    obj = doc.addObject("Part::Feature", name)
    obj.Label = name
    obj.Shape = shape
    doc.recompute()
    Import.export([obj], str(step_path))
    App.closeDocument(doc.Name)


def parse_tolerance(text):
    parts = [float(item.strip()) for item in text.split(",")]
    if len(parts) != 3:
        raise ValueError(f"Tolerance set must be working,min,max: {text}")
    return parts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-step", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--summary", required=True)
    parser.add_argument(
        "--fix-tolerance",
        action="append",
        default=[],
        help="Shape.fix tolerance set as working,min,max in STEP units. May be repeated.",
    )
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
        "baseline": None,
        "candidates": [],
        "errors": [],
    }

    try:
        shape = collect_imported_shape(source_step)
        summary["baseline"] = shape_summary(shape)
        tolerance_sets = args.fix_tolerance or [
            "1e-7,1e-7,1e-4",
            "1e-6,1e-6,1e-3",
            "1e-5,1e-5,1e-2",
            "1e-4,1e-4,1e-1",
            "1e-3,1e-3,1e-1",
            "1e-2,1e-2,2e-1",
            "5e-2,5e-2,5e-1",
        ]
        for index, tolerance_text in enumerate(tolerance_sets, start=1):
            working, minimum, maximum = parse_tolerance(tolerance_text)
            candidate = shape.copy()
            fix_ok = bool(candidate.fix(working, minimum, maximum))
            candidate = clean_shape(candidate)
            name = f"shape_fix_{index:02d}_wp{working:g}_min{minimum:g}_max{maximum:g}".replace("+", "")
            out_step = out_dir / f"{name}.step"
            export_shape(out_step, name, candidate)
            row = {
                "name": name,
                "method": "Shape.fix",
                "workingPrecision": working,
                "minimumPrecision": minimum,
                "maximumPrecision": maximum,
                "fixOk": fix_ok,
                "stepPath": str(out_step),
                "stepBytes": out_step.stat().st_size if out_step.exists() else 0,
                "summary": shape_summary(candidate),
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
