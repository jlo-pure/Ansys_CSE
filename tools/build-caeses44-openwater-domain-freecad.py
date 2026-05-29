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
from FreeCAD import Vector


def env_float(name, default):
    value = os.environ.get(name)
    if value is None or str(value).strip() == "":
        return default
    return float(value)


def shape_summary(shape):
    box = shape.BoundBox
    face_areas = sorted(float(face.Area) for face in shape.Faces)
    edge_lengths = sorted(float(edge.Length) for edge in shape.Edges)

    def count_lt(values, threshold):
        return sum(1 for value in values if value < threshold)

    return {
        "isNull": bool(shape.isNull()),
        "isValid": bool(shape.isValid()),
        "solids": int(len(shape.Solids)),
        "shells": int(len(shape.Shells)),
        "faces": int(len(shape.Faces)),
        "edges": int(len(shape.Edges)),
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
        "faceStats": {
            "minAreaMm2": face_areas[0] if face_areas else None,
            "countLt0p001": count_lt(face_areas, 0.001),
            "countLt0p01": count_lt(face_areas, 0.01),
            "countLt0p1": count_lt(face_areas, 0.1),
            "countLt1p0": count_lt(face_areas, 1.0),
        },
        "edgeStats": {
            "minLengthMm": edge_lengths[0] if edge_lengths else None,
            "countLt0p01": count_lt(edge_lengths, 0.01),
            "countLt0p05": count_lt(edge_lengths, 0.05),
            "countLt0p1": count_lt(edge_lengths, 0.1),
            "countLt0p5": count_lt(edge_lengths, 0.5),
            "countLt1p0": count_lt(edge_lengths, 1.0),
        },
    }


def clean_shape(shape):
    try:
        return shape.removeSplitter()
    except Exception:
        return shape


def align_shape_to_solver_axis(shape, source_axis):
    aligned = shape.copy()
    if source_axis == "x":
        return aligned
    if source_axis == "z":
        # CAESES marine propeller samples are shafted along global Z.  The
        # existing Fluent/MRF toolchain is built around +X, so rotate Z -> X.
        aligned.rotate(Vector(0, 0, 0), Vector(0, 1, 0), 90.0)
        return aligned
    if source_axis == "negativez":
        # Same shaft line as Z, but reversed axial convention: source -Z -> +X.
        aligned.rotate(Vector(0, 0, 0), Vector(0, 1, 0), -90.0)
        return aligned
    raise ValueError(f"Unsupported source axis: {source_axis}")


def collect_shape_records(doc):
    records = []
    for obj in doc.Objects:
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull():
            continue
        solids = list(shape.Solids)
        if solids:
            for index, solid in enumerate(solids, start=1):
                records.append(
                    {
                        "name": f"{obj.Name}_solid_{index}",
                        "label": f"{obj.Label}_solid_{index}",
                        "shape": solid,
                        "summary": shape_summary(solid),
                    }
                )
        elif shape.Faces:
            records.append(
                {
                    "name": obj.Name,
                    "label": obj.Label,
                    "shape": shape,
                    "summary": shape_summary(shape),
                }
            )
    return records


def make_valid_cut(base, tool, label, summary):
    rows = []
    candidates = [tool]
    try:
        candidates.append(clean_shape(tool))
    except Exception:
        pass
    for index, candidate in enumerate(candidates, start=1):
        try:
            result = clean_shape(base.cut(candidate))
            row = {
                "attempt": index,
                "label": label,
                "tool": shape_summary(candidate),
                "result": shape_summary(result),
            }
            rows.append(row)
            if result.isValid() and len(result.Solids) >= 1:
                summary.setdefault("cutAttempts", []).extend(rows)
                return result
        except Exception as exc:
            rows.append({"attempt": index, "label": label, "error": repr(exc)})
    summary.setdefault("cutAttempts", []).extend(rows)
    raise RuntimeError(f"Cut failed for {label}: {rows[-1] if rows else 'no attempts'}")


def largest_solid(shape):
    solids = sorted(shape.Solids, key=lambda solid: abs(float(solid.Volume)), reverse=True)
    if not solids:
        return shape
    return clean_shape(solids[0])


def export_step(path, named_shapes):
    doc = App.newDocument("caeses_openwater_export")
    objects = []
    for name, shape in named_shapes:
        obj = doc.addObject("Part::Feature", name)
        obj.Label = name
        obj.Shape = shape
        objects.append(obj)
    doc.recompute()
    Import.export(objects, str(path))
    return [obj.Label for obj in objects]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prop-step", default=os.environ.get("CAESES_PROP_STEP", ""))
    parser.add_argument("--out-step", default=os.environ.get("CAESES_OUT_STEP", ""))
    parser.add_argument("--summary", default=os.environ.get("CAESES_DOMAIN_SUMMARY", ""))
    parser.add_argument("--diameter-mm", type=float, default=env_float("CAESES_DIAMETER_MM", 381.0))
    parser.add_argument("--upstream-diameters", type=float, default=env_float("CAESES_UPSTREAM_DIAMETERS", 3.0))
    parser.add_argument("--downstream-diameters", type=float, default=env_float("CAESES_DOWNSTREAM_DIAMETERS", 4.0))
    parser.add_argument("--outer-radius-diameters", type=float, default=env_float("CAESES_OUTER_RADIUS_DIAMETERS", 4.0))
    parser.add_argument("--rotor-radius-diameters", type=float, default=env_float("CAESES_ROTOR_RADIUS_DIAMETERS", 0.65))
    parser.add_argument("--rotor-half-length-diameters", type=float, default=env_float("CAESES_ROTOR_HALF_LENGTH_DIAMETERS", 0.60))
    parser.add_argument(
        "--prop-axis",
        choices=("x", "z", "negativez"),
        default=os.environ.get("CAESES_PROP_AXIS", "x").strip().lower(),
        help="Shaft axis in the incoming CAESES STEP. z maps source +Z to solver +X; negativez maps source -Z to solver +X.",
    )
    parser.add_argument(
        "--include-prop-solid",
        action="store_true",
        default=os.environ.get("CAESES_INCLUDE_PROP_SOLID", "0").strip().lower() in {"1", "true", "yes"},
    )
    argv = sys.argv[1:]
    if argv and argv[0].lower().endswith(".py"):
        argv = argv[1:]
    args, _unknown = parser.parse_known_args(argv)

    if not args.prop_step or not args.out_step or not args.summary:
        raise SystemExit("Provide --prop-step, --out-step, and --summary.")

    prop_step = Path(args.prop_step)
    out_step = Path(args.out_step)
    summary_path = Path(args.summary)
    out_step.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    d = float(args.diameter_mm)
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
        "sourcePropAxis": args.prop_axis,
        "solverPropAxis": "x",
        "axisAlignment": {
            "x": "none",
            "z": "rotate_z_to_x_about_global_y_plus_90_deg",
            "negativez": "rotate_negative_z_to_x_about_global_y_minus_90_deg",
        }[args.prop_axis],
        "includePropSolid": bool(args.include_prop_solid),
        "errors": [],
    }

    try:
        if not prop_step.exists():
            raise FileNotFoundError(str(prop_step))

        source_doc = App.newDocument("caeses_source")
        Import.insert(str(prop_step), source_doc.Name)
        source_doc.recompute()
        records = collect_shape_records(source_doc)
        summary["sourceRecords"] = [
            {"name": row["name"], "label": row["label"], **row["summary"]}
            for row in records
        ]
        if not records:
            raise RuntimeError("No usable solids/faces imported from CAESES STEP.")

        aligned_records = [
            {
                **row,
                "shape": align_shape_to_solver_axis(row["shape"], args.prop_axis),
            }
            for row in records
        ]
        if args.prop_axis != "x":
            summary["alignedSourceRecords"] = [
                {"name": row["name"], "label": row["label"], **shape_summary(row["shape"])}
                for row in aligned_records
            ]

        prop_compound = clean_shape(Part.makeCompound([row["shape"] for row in aligned_records]))
        summary["propCompound"] = shape_summary(prop_compound)
        if not prop_compound.isValid():
            raise RuntimeError("Imported prop compound is invalid.")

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

        stationary_fluid = make_valid_cut(
            outer_cylinder,
            rotor_cylinder,
            "stationary_fluid_minus_rotor",
            summary,
        )
        rotating_cut = make_valid_cut(
            rotor_cylinder,
            prop_compound,
            "rotating_fluid_minus_caeses_prop",
            summary,
        )
        rotating_fluid = largest_solid(rotating_cut)
        summary["stationaryFluid"] = shape_summary(stationary_fluid)
        summary["rotatingFluidRaw"] = shape_summary(rotating_cut)
        summary["rotatingFluid"] = shape_summary(rotating_fluid)

        export_items = [
            ("stationary_fluid", stationary_fluid),
            ("rotating_fluid", rotating_fluid),
        ]
        if args.include_prop_solid:
            export_items.append(("caeses_prop_solid", prop_compound))
        summary["exportedObjects"] = export_step(out_step, export_items)
        summary["outStepBytes"] = out_step.stat().st_size if out_step.exists() else 0
        summary["success"] = bool(out_step.exists() and summary["outStepBytes"] > 0)
    except Exception as exc:
        summary["fatalError"] = repr(exc)
        summary["fatalTrace"] = traceback.format_exc()
        summary["errors"].append("fatal")
    finally:
        summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return 0 if summary.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
