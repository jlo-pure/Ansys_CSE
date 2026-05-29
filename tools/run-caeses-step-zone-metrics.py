import argparse
import csv
import json
import math
import os
import traceback
from pathlib import Path


def stringify(value, limit=8000):
    return str(value)[:limit]


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "value": stringify(value)})
        return True, value
    except Exception as exc:
        summary["steps"].append(
            {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        )
        summary["errors"].append(name)
        if fatal:
            raise
        return False, None


def file_rows(path):
    rows = []
    root = Path(path)
    if not root.is_dir():
        return rows
    for item in sorted(root.rglob("*")):
        if not item.is_file():
            continue
        try:
            size = item.stat().st_size
        except OSError:
            size = None
        rows.append({"relativePath": str(item.relative_to(root)), "length": size})
    return rows


def write_csv(path, rows):
    columns = []
    for row in rows:
        for key in row.keys():
            if key not in columns:
                columns.append(key)
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def surface_data_value(surface_row, *names):
    attribute_map = {
        "centroid": "face_centroids",
        "face-normal": "face_normals",
        "vertices": "vertices",
        "faces": "connectivity",
    }
    for name in names:
        name_value = getattr(name, "value", name)
        attribute = attribute_map.get(str(name_value))
        if attribute and hasattr(surface_row, attribute):
            value = getattr(surface_row, attribute)
            if value is not None:
                return value
    if hasattr(surface_row, "items"):
        for name in names:
            if name in surface_row:
                return surface_row[name]
        wanted = {str(getattr(name, "value", name)) for name in names}
        for key, value in surface_row.items():
            key_value = getattr(key, "value", key)
            if str(key_value) in wanted or str(key) in wanted:
                return value
    raise KeyError(f"None of {names} found in surface data keys: {list(surface_row.keys())}")


def field_data_value(field_rows, surface):
    if surface in field_rows:
        return field_rows[surface]
    for key, value in field_rows.items():
        if str(key) == str(surface):
            return value
    if len(field_rows) == 1:
        return next(iter(field_rows.values()))
    raise KeyError(f"Surface {surface} not found in field data keys: {list(field_rows.keys())}")


def weighted_mean(values, weights):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    weights = np.asarray(weights, dtype=float).reshape((-1,))
    n = min(len(values), len(weights))
    values = values[:n]
    weights = weights[:n]
    mask = np.isfinite(values) & np.isfinite(weights) & (weights > 0.0)
    if not mask.any():
        return None
    return float(np.average(values[mask], weights=weights[mask]))


def percentile(values, q):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    values = values[np.isfinite(values)]
    if values.size == 0:
        return None
    return float(np.percentile(values, q))


def unit_scale_from_radius(max_radius, target_radius_m):
    if max_radius <= 0.0:
        return 1.0, "unknown"
    ratio_m = abs(max_radius - target_radius_m) / max(target_radius_m, 1.0e-12)
    ratio_mm = abs(max_radius * 0.001 - target_radius_m) / max(target_radius_m, 1.0e-12)
    if ratio_mm < ratio_m:
        return 0.001, "mm"
    return 1.0, "m"


def classify_zone(row, target_radius_m, hub_radius_m):
    r_max = row.get("radiusMaxM") or 0.0
    r_p95 = row.get("radiusP95M") or 0.0
    r_area = row.get("radiusAreaWeightedM") or 0.0
    area = row.get("normalAreaM2") or 0.0
    if area <= 0.0:
        return "empty"
    if r_max < 1.25 * hub_radius_m and r_area < 1.15 * hub_radius_m:
        return "hub_like"
    if r_max > 0.85 * target_radius_m and r_p95 > 0.70 * target_radius_m:
        return "blade_or_mixed_prop_like"
    if r_max > 0.55 * target_radius_m:
        return "mid_radius_prop_like"
    return "unclassified_wall"


def summarize_surface(surface, surface_row, scale_to_m, target_radius_m, hub_radius_m):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import SurfaceDataType

    centroids_raw = np.asarray(
        surface_data_value(surface_row, SurfaceDataType.FacesCentroid, "centroid"),
        dtype=float,
    ).reshape((-1, 3))
    normals_raw = np.asarray(
        surface_data_value(surface_row, SurfaceDataType.FacesNormal, "face-normal"),
        dtype=float,
    ).reshape((-1, 3))
    n = min(len(centroids_raw), len(normals_raw))
    centroids = centroids_raw[:n] * scale_to_m
    normals = normals_raw[:n] * (scale_to_m**2)
    areas = np.linalg.norm(normals, axis=1)
    finite = np.all(np.isfinite(centroids), axis=1) & np.isfinite(areas)
    centroids = centroids[finite]
    normals = normals[finite]
    areas = areas[finite]
    if centroids.size == 0:
        return {
            "surface": surface,
            "faceCount": 0,
            "normalAreaM2": 0.0,
            "classification": "empty",
        }

    x = centroids[:, 0]
    y = centroids[:, 1]
    z = centroids[:, 2]
    r = np.sqrt(y**2 + z**2)
    area_sum = float(np.sum(areas))
    normal_abs = np.abs(normals)
    radial_unit = np.column_stack(
        [
            np.zeros_like(r),
            np.divide(y, r, out=np.zeros_like(r), where=r > 1.0e-12),
            np.divide(z, r, out=np.zeros_like(r), where=r > 1.0e-12),
        ]
    )
    tangential_unit = np.column_stack(
        [
            np.zeros_like(r),
            np.divide(-z, r, out=np.zeros_like(r), where=r > 1.0e-12),
            np.divide(y, r, out=np.zeros_like(r), where=r > 1.0e-12),
        ]
    )
    radial_normal = np.abs(np.sum(normals * radial_unit, axis=1))
    tangential_normal = np.abs(np.sum(normals * tangential_unit, axis=1))

    row = {
        "surface": surface,
        "faceCount": int(len(centroids)),
        "normalAreaM2": area_sum,
        "xMinM": float(np.min(x)),
        "xMaxM": float(np.max(x)),
        "yMinM": float(np.min(y)),
        "yMaxM": float(np.max(y)),
        "zMinM": float(np.min(z)),
        "zMaxM": float(np.max(z)),
        "radiusMinM": float(np.min(r)),
        "radiusP05M": percentile(r, 5),
        "radiusP50M": percentile(r, 50),
        "radiusP95M": percentile(r, 95),
        "radiusMaxM": float(np.max(r)),
        "radiusAreaWeightedM": weighted_mean(r, areas),
        "radiusMaxOverTarget": float(np.max(r)) / target_radius_m if target_radius_m else None,
        "radiusAreaWeightedOverTarget": (
            weighted_mean(r, areas) / target_radius_m if target_radius_m else None
        ),
        "radiusMaxOverHub": float(np.max(r)) / hub_radius_m if hub_radius_m else None,
        "axialNormalAbsAreaPct": 100.0 * float(np.sum(normal_abs[:, 0])) / area_sum if area_sum else None,
        "radialNormalAbsAreaPct": 100.0 * float(np.sum(radial_normal)) / area_sum if area_sum else None,
        "tangentialNormalAbsAreaPct": (
            100.0 * float(np.sum(tangential_normal)) / area_sum if area_sum else None
        ),
    }
    row["classification"] = classify_zone(row, target_radius_m, hub_radius_m)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case", default="")
    parser.add_argument("--step", default="")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--target-radius-mm", type=float, default=190.5)
    parser.add_argument("--target-hub-radius-mm", type=float, default=57.15)
    parser.add_argument("--surface-filter", default="s02_solid_final")
    parser.add_argument("--length-unit", default="mm")
    parser.add_argument("--surface-max-size", type=float, default=8.0)
    parser.add_argument("--surface-min-size", type=float, default=0.8)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_path = Path(args.case) if args.case else None
    step_path = Path(args.step) if args.step else None
    summary_path = run_dir / "caeses_step_zone_metrics_summary.json"
    csv_path = run_dir / "caeses_step_zone_metrics.csv"
    target_radius_m = args.target_radius_mm * 0.001
    hub_radius_m = args.target_hub_radius_mm * 0.001

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "casePath": str(case_path) if case_path else "",
        "caseExists": case_path.exists() if case_path else False,
        "stepPath": str(step_path) if step_path else "",
        "stepExists": step_path.exists() if step_path else False,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "targetRadiusM": target_radius_m,
        "targetHubRadiusM": hub_radius_m,
        "surfaceFilter": args.surface_filter,
        "lengthUnit": args.length_unit,
        "surfaceMaxSize": args.surface_max_size,
        "surfaceMinSize": args.surface_min_size,
        "steps": [],
        "errors": [],
        "warnings": [],
    }

    session = None
    query_session = None
    try:
        if step_path is None and case_path is None:
            raise ValueError("Provide --step or --case.")
        if step_path is not None and not step_path.exists():
            raise FileNotFoundError(str(step_path))
        if case_path is not None and not case_path.exists():
            raise FileNotFoundError(str(case_path))
        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")
        import ansys.fluent.core as pyfluent
        from ansys.fluent.core.field_data_interfaces import (
            SurfaceDataType,
            SurfaceFieldDataRequest,
        )

        if step_path is not None:
            _, session = record(
                summary,
                "launch_fluent_meshing",
                lambda: pyfluent.launch_fluent(
                    product_version=args.product_version,
                    mode="meshing",
                    dimension=3,
                    precision="double",
                    processor_count=args.processor_count,
                    ui_mode="no_gui",
                    cleanup_on_exit=True,
                    start_transcript=True,
                    cwd=str(run_dir),
                    start_timeout=240,
                ),
                fatal=True,
            )
            record(summary, "get_fluent_version", lambda: summary.update({"fluentVersion": session.get_fluent_version()}))
            workflow = session.workflow
            record(
                summary,
                "initialize_watertight_geometry",
                lambda: workflow.InitializeWorkflow(WorkflowType="Watertight Geometry"),
                fatal=True,
            )
            tasks = workflow.TaskObject
            import_geometry = tasks["Import Geometry"]
            record(
                summary,
                "import_geometry_set_arguments",
                lambda: import_geometry.Arguments.set_state(
                    {"FileName": str(step_path), "LengthUnit": args.length_unit}
                ),
                fatal=True,
            )
            record(summary, "import_geometry_execute", lambda: import_geometry.Execute(), fatal=True)
            summary["importTaskState"] = import_geometry.get_state()

            surface_mesh = tasks["Generate the Surface Mesh"]
            record(
                summary,
                "surface_mesh_set_arguments",
                lambda: surface_mesh.Arguments.set_state(
                    {
                        "CFDSurfaceMeshControls": {
                            "MaxSize": args.surface_max_size,
                            "MinSize": args.surface_min_size,
                        },
                        "ExecuteShareTopology": "No",
                    }
                ),
                fatal=True,
            )
            record(summary, "surface_mesh_execute", lambda: surface_mesh.Execute(), fatal=True)
            summary["surfaceMeshTaskState"] = surface_mesh.get_state()
            query_session = session
        else:
            _, session = record(
                summary,
                "launch_fluent_solver",
                lambda: pyfluent.launch_fluent(
                    product_version=args.product_version,
                    mode="solver",
                    dimension=3,
                    precision="double",
                    processor_count=args.processor_count,
                    ui_mode="no_gui",
                    cleanup_on_exit=True,
                    start_transcript=True,
                    cwd=str(run_dir),
                    start_timeout=240,
                ),
                fatal=True,
            )
            record(summary, "get_fluent_version", lambda: summary.update({"fluentVersion": session.get_fluent_version()}))

            if case_path.name.lower().endswith((".msh", ".msh.h5")):
                record(
                    summary,
                    "read_mesh_as_case",
                    lambda: session.settings.file.read_case(file_name=str(case_path)),
                    fatal=True,
                )
            else:
                ok, _ = record(
                    summary,
                    "read_case_data",
                    lambda: session.settings.file.read_case_data(file_name=str(case_path)),
                )
                if not ok:
                    record(
                        summary,
                        "read_case",
                        lambda: session.settings.file.read_case(file_name=str(case_path)),
                        fatal=True,
                    )
            record(summary, "mesh_check", lambda: session.settings.mesh.check())
            query_session = session

        ok, surfaces_info = record(
            summary,
            "query_surfaces_info",
            lambda: query_session.fields.field_info.get_surfaces_info(),
        )
        if not ok and hasattr(query_session, "switch_to_solver"):
            _, query_session = record(
                summary,
                "switch_to_solver_for_field_data",
                lambda: query_session.switch_to_solver(),
                fatal=True,
            )
            record(
                summary,
                "query_surfaces_info_after_switch",
                lambda: query_session.fields.field_info.get_surfaces_info(),
                fatal=True,
            )
            surfaces_info = query_session.fields.field_info.get_surfaces_info()
        elif not ok:
            raise RuntimeError("No field-data surface API available in this Fluent session.")

        surfaces = list(surfaces_info.keys())
        filtered = [surface for surface in surfaces if args.surface_filter.lower() in surface.lower()]
        if not filtered:
            filtered = surfaces
        summary["availableSurfaces"] = surfaces
        summary["selectedSurfaces"] = filtered

        raw_rows = query_session.fields.field_data.get_field_data(
            SurfaceFieldDataRequest(
                data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
                surfaces=filtered,
            )
        )

        preliminary_rows = []
        for surface in filtered:
            row = field_data_value(raw_rows, surface)
            centroids = surface_data_value(row, SurfaceDataType.FacesCentroid, "centroid")
            import numpy as np

            xyz = np.asarray(centroids, dtype=float).reshape((-1, 3))
            r = np.sqrt(xyz[:, 1] ** 2 + xyz[:, 2] ** 2)
            preliminary_rows.append(float(np.nanmax(r)) if len(r) else 0.0)
        max_radius_raw = max(preliminary_rows) if preliminary_rows else 0.0
        scale_to_m, detected_unit = unit_scale_from_radius(max_radius_raw, target_radius_m)
        summary["detectedCoordinateUnit"] = detected_unit
        summary["coordinateScaleToM"] = scale_to_m
        summary["maxRadiusRaw"] = max_radius_raw

        rows = []
        for surface in filtered:
            rows.append(
                summarize_surface(
                    surface,
                    field_data_value(raw_rows, surface),
                    scale_to_m,
                    target_radius_m,
                    hub_radius_m,
                )
            )

        classifications = {row["surface"]: row.get("classification") for row in rows}
        blade_like = [name for name, klass in classifications.items() if klass == "blade_or_mixed_prop_like"]
        hub_like = [name for name, klass in classifications.items() if klass == "hub_like"]
        mixed_or_missing = bool(blade_like) and not hub_like
        summary["zoneRows"] = rows
        summary["classifications"] = classifications
        summary["labelGate"] = {
            "surfaceCount": len(rows),
            "bladeLikeSurfaces": blade_like,
            "hubLikeSurfaces": hub_like,
            "passForSeparateBladeHubWalls": bool(blade_like and hub_like),
            "mixedPropWallOnly": mixed_or_missing,
            "decision": (
                "STEP surfaces separate a blade-like wall and a hub-like wall."
                if blade_like and hub_like
                else "STEP surfaces do not provide separate blade/hub wall labels."
            ),
        }
        write_csv(csv_path, rows)
        summary["success"] = True
    except Exception as exc:
        summary["fatalError"] = repr(exc)
        summary["fatalTrace"] = traceback.format_exc()
        summary["errors"].append("fatal")
    finally:
        if query_session is not None and query_session is not session:
            try:
                query_session.exit()
            except Exception as exc:
                summary["warnings"].append({"step": "query_session_exit", "error": repr(exc)})
        if session is not None:
            try:
                session.exit()
            except Exception as exc:
                summary["warnings"].append({"step": "session_exit", "error": repr(exc)})
        summary["files"] = file_rows(run_dir)
        summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return 0 if summary.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
