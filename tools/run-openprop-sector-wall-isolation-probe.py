import argparse
import csv
import fnmatch
import json
import math
import os
import traceback
from pathlib import Path


def stringify(value, limit=12000):
    return str(value)[:limit]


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


def optional_value(summary, name, fn):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "optional": True, "value": stringify(value)})
        return value
    except Exception as exc:
        summary["steps"].append(
            {
                "name": name,
                "ok": False,
                "optional": True,
                "error": repr(exc),
                "trace": traceback.format_exc(),
            }
        )
        summary["warnings"].append({"step": name, "error": repr(exc)})
        return None


def write_summary(summary, path):
    summary["files"] = file_rows(summary["runDir"])
    Path(path).write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")


def get_surfaces(session):
    return list(session.fields.field_info.get_surfaces_info().keys())


def available_field_names(session, kind):
    try:
        if kind == "scalar":
            info = session.fields.field_info.get_scalar_fields_info()
        else:
            info = session.fields.field_info.get_vector_fields_info()
        if isinstance(info, dict):
            return sorted(str(name) for name in info.keys())
        return sorted(str(name) for name in info)
    except Exception:
        return []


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


def vector_or_none(value):
    if value is None:
        return None
    try:
        return [float(x) for x in value]
    except Exception:
        return None


def first_component_or_none(value):
    if value is None:
        return None
    if isinstance(value, dict):
        for key in ("value", "result", "compute"):
            if key in value:
                return first_component_or_none(value[key])
        return None
    if isinstance(value, (list, tuple)):
        if not value:
            return None
        return first_component_or_none(value[0])
    try:
        return float(value)
    except Exception:
        return None


def extract_report_value(result, name):
    rows = result if isinstance(result, list) else [result]
    for row in rows:
        if isinstance(row, dict) and name in row:
            return row[name]
    return result


def report_definition_value(session, category, name, state):
    report_defs = session.settings.solution.report_definitions
    collection = getattr(report_defs, category)
    if name not in collection.get_object_names():
        collection.create(name)
    collection[name].set_state(state)
    result = report_defs.compute(report_defs=[name])
    return {
        "name": name,
        "category": category,
        "state": state,
        "compute": result,
        "value": extract_report_value(result, name),
    }


def vector_error(candidate, target):
    if candidate is None or target is None:
        return None
    return math.sqrt(sum((float(a) - float(b)) ** 2 for a, b in zip(candidate, target)))


def scalar_stats(values, weights=None):
    try:
        import numpy as np
    except Exception:
        return None
    arr = np.asarray(values, dtype=float).reshape((-1,))
    mask = np.isfinite(arr)
    arr = arr[mask]
    if arr.size == 0:
        return {"count": 0}
    row = {
        "count": int(arr.size),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr)),
        "p01": float(np.percentile(arr, 1)),
        "p05": float(np.percentile(arr, 5)),
        "p50": float(np.percentile(arr, 50)),
        "p95": float(np.percentile(arr, 95)),
        "p99": float(np.percentile(arr, 99)),
    }
    if weights is not None:
        w = np.asarray(weights, dtype=float).reshape((-1,))
        w = w[: len(mask)][mask] if len(w) >= len(mask) else w
        if len(w) == len(arr) and np.isfinite(w).any() and float(np.sum(w)) != 0.0:
            row["areaWeightedMean"] = float(np.average(arr, weights=w))
            row["weightSum"] = float(np.sum(w))
    return row


def choose_surfaces(surfaces, requested):
    tokens = [token.strip() for token in str(requested or "").split(",") if token.strip()]
    lower = {surface.lower(): surface for surface in surfaces}
    chosen = []

    def add_many(items):
        for item in sorted(items):
            if item not in chosen:
                chosen.append(item)

    for token in tokens:
        token_lower = token.lower()
        if token in surfaces:
            add_many([token])
        elif token_lower in lower:
            add_many([lower[token_lower]])
        elif token_lower in ("prop_solid", "prop-solid", "prop_solid_*"):
            add_many(
                surface
                for surface in surfaces
                if surface.lower().startswith("prop_solid") and "shadow" not in surface.lower()
            )
        elif any(ch in token for ch in "*?[]"):
            add_many(surface for surface in surfaces if fnmatch.fnmatchcase(surface.lower(), token_lower))
        else:
            add_many(surface for surface in surfaces if token_lower in surface.lower())

    if chosen:
        return chosen

    candidates = [
        surface
        for surface in surfaces
        if "rotating_fluid-solid" in surface.lower()
        and "shadow" not in surface.lower()
        and "periodic" not in surface.lower()
    ]
    if candidates:
        return sorted(candidates, key=lambda name: (name != requested, len(name), name))[:1]
    raise RuntimeError(f"Wall surface {requested!r} not found. Available surfaces: {surfaces[:120]}")


def choose_pressure_field(scalar_names, requested):
    if requested:
        if requested not in scalar_names:
            raise RuntimeError(f"Requested pressure field {requested!r} not in scalar fields.")
        return requested
    for name in ("pressure", "static-pressure", "absolute-pressure"):
        if name in scalar_names:
            return name
    for name in scalar_names:
        if "press" in name.lower():
            return name
    raise RuntimeError("No pressure-like scalar field was available.")


def flatten_stats(prefix, stats):
    row = {}
    for key in ("count", "min", "max", "mean", "std", "p05", "p50", "p95", "areaWeightedMean"):
        row[f"{prefix}{key[0].upper()}{key[1:]}"] = None if not stats else stats.get(key)
    return row


def build_category_masks(args, centroids, radius):
    import numpy as np

    x = centroids[:, 0]
    body_x_min = min(args.blade_x_min_m, args.hub_x_min_m) - args.axial_margin_m
    body_x_max = max(args.blade_x_max_m, args.hub_x_max_m) + args.axial_margin_m
    r_hub = args.hub_radius_m + args.radial_margin_m
    r_tip_inner = max(args.hub_radius_m, args.prop_radius_m - args.tip_band_m)
    r_50 = 0.50 * args.prop_radius_m
    r_80 = 0.80 * args.prop_radius_m

    outer = radius > (args.prop_radius_m + args.radial_margin_m)
    axial_cap = (~outer) & ((x < body_x_min) | (x > body_x_max))
    hub = (~outer) & (~axial_cap) & (radius <= r_hub)
    blade_root_to_50 = (~outer) & (~axial_cap) & (radius > r_hub) & (radius <= r_50)
    blade_50_to_80 = (~outer) & (~axial_cap) & (radius > r_50) & (radius <= r_80)
    blade_80_to_tip_band = (~outer) & (~axial_cap) & (radius > r_80) & (radius < r_tip_inner)
    tip_band = (~outer) & (~axial_cap) & (radius >= r_tip_inner) & (radius <= args.prop_radius_m + args.radial_margin_m)
    assigned = outer | axial_cap | hub | blade_root_to_50 | blade_50_to_80 | blade_80_to_tip_band | tip_band
    unclassified = ~assigned

    categories = [
        ("hub_wall_candidate", hub),
        ("blade_root_to_50R_candidate", blade_root_to_50),
        ("blade_50_to_80R_candidate", blade_50_to_80),
        ("blade_80R_to_tip_band_candidate", blade_80_to_tip_band),
        ("blade_tip_band_candidate", tip_band),
        ("rotor_axial_cap_candidate", axial_cap),
        ("rotor_outer_cylinder_candidate", outer),
        ("unclassified_prop_wall_candidate", unclassified),
    ]
    rollups = [
        (
            "blade_hub_strict",
            hub | blade_root_to_50 | blade_50_to_80 | blade_80_to_tip_band,
            "Hub plus blade span below the configurable tip band; excludes rotor caps and outer cylinder.",
        ),
        (
            "blade_hub_with_tip_band",
            hub | blade_root_to_50 | blade_50_to_80 | blade_80_to_tip_band | tip_band,
            "Hub plus blade span including the nominal blade-tip band.",
        ),
        (
            "rotor_boundary_or_artifact_candidate",
            axial_cap | outer | unclassified,
            "Faces outside the prop body axial/radial envelope; these should not be included in blade+hub torque.",
        ),
        (
            "all_wall",
            np.ones_like(radius, dtype=bool),
            "All faces in the Fluent wall surface.",
        ),
        (
            "beyond_nominal_prop_radius",
            radius > args.prop_radius_m,
            "Faces with centroids beyond the nominal 15-inch propeller radius.",
        ),
    ]
    geometry = {
        "bodyXMinM": float(body_x_min),
        "bodyXMaxM": float(body_x_max),
        "hubLimitM": float(r_hub),
        "tipBandInnerM": float(r_tip_inner),
        "blade50RadiusM": float(r_50),
        "blade80RadiusM": float(r_80),
    }
    return categories, rollups, geometry


def summarize_mask(
    name,
    mask,
    centroids,
    radius,
    normals,
    area,
    pressure,
    pressure_force_faces,
    pressure_moment_faces,
    scalar_fields,
    row_type,
    definition=None,
):
    import numpy as np

    face_count = int(np.sum(mask))
    if face_count == 0:
        return {
            "rowType": row_type,
            "name": name,
            "definition": definition,
            "faceCount": 0,
            "normalAreaM2": 0.0,
        }

    c = centroids[mask]
    r = radius[mask]
    n = normals[mask]
    a = area[mask]
    p = pressure[mask]
    f = pressure_force_faces[mask]
    m = pressure_moment_faces[mask]
    area_sum = float(np.sum(a))
    force = np.sum(f, axis=0)
    moment = np.sum(m, axis=0)

    radial_unit = np.zeros_like(n)
    nonzero_r = r > 1.0e-12
    radial_unit[nonzero_r, 1] = c[nonzero_r, 1] / r[nonzero_r]
    radial_unit[nonzero_r, 2] = c[nonzero_r, 2] / r[nonzero_r]
    tangential_unit = np.zeros_like(n)
    tangential_unit[nonzero_r, 1] = -c[nonzero_r, 2] / r[nonzero_r]
    tangential_unit[nonzero_r, 2] = c[nonzero_r, 1] / r[nonzero_r]

    axial_abs_area = float(np.sum(np.abs(n[:, 0])))
    radial_abs_area = float(np.sum(np.abs(np.sum(n * radial_unit, axis=1))))
    tangential_abs_area = float(np.sum(np.abs(np.sum(n * tangential_unit, axis=1))))

    row = {
        "rowType": row_type,
        "name": name,
        "definition": definition,
        "faceCount": face_count,
        "normalAreaM2": area_sum,
        "rMinM": float(np.min(r)),
        "rMaxM": float(np.max(r)),
        "rMeanM": float(np.mean(r)),
        "xMinM": float(np.min(c[:, 0])),
        "xMaxM": float(np.max(c[:, 0])),
        "xMeanM": float(np.mean(c[:, 0])),
        "pressureForceXN": float(force[0]),
        "pressureForceYN": float(force[1]),
        "pressureForceZN": float(force[2]),
        "pressureMomentXNm": float(moment[0]),
        "pressureMomentYNm": float(moment[1]),
        "pressureMomentZNm": float(moment[2]),
        "axialNormalAbsAreaPct": 100.0 * axial_abs_area / area_sum if area_sum else None,
        "radialNormalAbsAreaPct": 100.0 * radial_abs_area / area_sum if area_sum else None,
        "tangentialNormalAbsAreaPct": 100.0 * tangential_abs_area / area_sum if area_sum else None,
    }
    row.update(flatten_stats("pressure", scalar_stats(p, a)))
    for field_name, values in scalar_fields.items():
        safe_name = "".join(ch if ch.isalnum() else "_" for ch in field_name).strip("_")
        row.update(flatten_stats(f"{safe_name}_", scalar_stats(values[mask], a)))
    return row


def write_csv(path, rows):
    if not rows:
        Path(path).write_text("", encoding="ascii")
        return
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


def run_probe(session, summary, args):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

    surfaces = get_surfaces(session)
    walls = choose_surfaces(surfaces, args.wall_surface)
    scalar_names = available_field_names(session, "scalar")
    pressure_field = choose_pressure_field(scalar_names, args.pressure_field)
    optional_scalar_names = []
    for candidate in (args.yplus_field, "y-plus", "y-star", "cell-wall-distance", "velocity-magnitude", "rel-velocity-magnitude"):
        if candidate and candidate in scalar_names and candidate not in optional_scalar_names and candidate != pressure_field:
            optional_scalar_names.append(candidate)

    summary["availableSurfaces"] = surfaces
    summary["selectedWallSurface"] = walls[0] if len(walls) == 1 else None
    summary["selectedWallSurfaces"] = walls
    summary["pressureField"] = pressure_field
    summary["optionalScalarFields"] = optional_scalar_names
    summary["pressureLikeScalarFields"] = [name for name in scalar_names if "press" in name.lower()][:60]
    summary["yPlusLikeScalarFields"] = [
        name
        for name in scalar_names
        if any(token in name.lower() for token in ("yplus", "y-plus", "y-star", "wall-y"))
    ][:60]

    native = {}
    native["pressureForceN"] = vector_or_none(
        optional_value(summary, "native_pressure_force", lambda: session.fields.reduction.pressure_force(locations=walls))
    )
    native["viscousForceN"] = vector_or_none(
        optional_value(summary, "native_viscous_force", lambda: session.fields.reduction.viscous_force(locations=walls))
    )
    native["totalForceN"] = vector_or_none(
        optional_value(summary, "native_total_force", lambda: session.fields.reduction.force(locations=walls))
    )
    native["momentXReport"] = optional_value(
        summary,
        "native_moment_x_report",
        lambda: report_definition_value(
            session,
            "moment",
            "prop_wall_probe_moment_x",
            {
                "zones": walls,
                "mom_center": [0.0, 0.0, 0.0],
                "mom_axis": [1.0, 0.0, 0.0],
                "report_output_type": "Moment",
            },
        ),
    )
    native["momentXNm"] = first_component_or_none(native.get("momentXReport"))
    native["resultsForceMomentQueries"] = optional_value(
        summary,
        "native_results_force_moment_queries",
        lambda: {
            "forces_x": session.settings.results.report.get_forces(
                option="forces",
                wall_zones=walls,
                direction_vector=[1.0, 0.0, 0.0],
            ),
            "moments_x": session.settings.results.report.get_forces(
                option="moments",
                wall_zones=walls,
                momentum_center=[0.0, 0.0, 0.0],
                momentum_axis=[1.0, 0.0, 0.0],
            ),
        },
    )
    summary["nativeFluentReports"] = native

    surface_rows = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=walls,
        )
    )
    pressure_rows = session.fields.field_data.get_field_data(
        ScalarFieldDataRequest(
            field_name=pressure_field,
            surfaces=walls,
            node_value=False,
            boundary_value=True,
        )
    )
    optional_rows = {}
    for field_name in optional_scalar_names:
        try:
            optional_rows[field_name] = session.fields.field_data.get_field_data(
                ScalarFieldDataRequest(
                    field_name=field_name,
                    surfaces=walls,
                    node_value=False,
                    boundary_value=True,
                )
            )
        except Exception as exc:
            summary["warnings"].append({"step": f"optional_scalar_{field_name}", "error": repr(exc)})

    centroid_chunks = []
    normal_chunks = []
    pressure_chunks = []
    scalar_chunks = {field_name: [] for field_name in optional_rows}
    surface_summaries = []
    for wall in walls:
        srow = field_data_value(surface_rows, wall)
        wall_centroids = np.asarray(surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"), dtype=float).reshape((-1, 3))
        wall_normals = np.asarray(surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"), dtype=float).reshape((-1, 3))
        wall_pressure = np.asarray(field_data_value(pressure_rows, wall), dtype=float).reshape((-1,))
        n = min(len(wall_centroids), len(wall_normals), len(wall_pressure))
        wall_centroids = wall_centroids[:n]
        wall_normals = wall_normals[:n]
        wall_pressure = wall_pressure[:n]
        centroid_chunks.append(wall_centroids)
        normal_chunks.append(wall_normals)
        pressure_chunks.append(wall_pressure)
        surface_summaries.append(
            {
                "surface": wall,
                "faceCount": int(n),
                "normalAreaM2": float(np.linalg.norm(wall_normals, axis=1).sum()) if n else 0.0,
            }
        )
        for field_name, rows in optional_rows.items():
            values = np.asarray(field_data_value(rows, wall), dtype=float).reshape((-1,))
            if len(values) >= n:
                scalar_chunks[field_name].append(values[:n])

    centroids = np.vstack(centroid_chunks) if centroid_chunks else np.asarray([]).reshape((0, 3))
    normals = np.vstack(normal_chunks) if normal_chunks else np.asarray([]).reshape((0, 3))
    pressure = np.concatenate(pressure_chunks) if pressure_chunks else np.asarray([])
    scalar_fields = {
        field_name: np.concatenate(chunks)
        for field_name, chunks in scalar_chunks.items()
        if len(chunks) == len(walls)
    }
    summary["selectedWallSurfaceSummaries"] = surface_summaries

    finite = (
        np.all(np.isfinite(centroids), axis=1)
        & np.all(np.isfinite(normals), axis=1)
        & np.isfinite(pressure)
    )
    centroids = centroids[finite]
    normals = normals[finite]
    pressure = pressure[finite]
    scalar_fields = {name: values[finite] for name, values in scalar_fields.items()}
    radius = np.sqrt(centroids[:, 1] ** 2 + centroids[:, 2] ** 2)
    area = np.linalg.norm(normals, axis=1)

    pressure_force_plus = pressure[:, None] * normals
    pressure_force_minus = -pressure_force_plus
    pressure_force_plus_total = np.sum(pressure_force_plus, axis=0)
    pressure_force_minus_total = -pressure_force_plus_total
    sector_repeat = 360.0 / args.sector_angle_deg if args.sector_angle_deg else 1.0
    native_pressure = native.get("pressureForceN")
    plus_error = vector_error(sector_repeat * pressure_force_plus_total, native_pressure)
    minus_error = vector_error(sector_repeat * pressure_force_minus_total, native_pressure)
    normal_sign = -1 if minus_error is not None and (plus_error is None or minus_error < plus_error) else 1
    pressure_force_faces = pressure_force_plus if normal_sign == 1 else pressure_force_minus
    pressure_moment_faces = np.cross(centroids, pressure_force_faces)

    categories, rollups, geometry_limits = build_category_masks(args, centroids, radius)
    category_rows = [
        summarize_mask(
            name,
            mask,
            centroids,
            radius,
            normals,
            area,
            pressure,
            pressure_force_faces,
            pressure_moment_faces,
            scalar_fields,
            "category",
        )
        for name, mask in categories
    ]
    rollup_rows = [
        summarize_mask(
            name,
            mask,
            centroids,
            radius,
            normals,
            area,
            pressure,
            pressure_force_faces,
            pressure_moment_faces,
            scalar_fields,
            "rollup",
            definition,
        )
        for name, mask, definition in rollups
    ]
    all_wall = next(row for row in rollup_rows if row["name"] == "all_wall")
    abs_all_moment = abs(float(all_wall.get("pressureMomentXNm") or 0.0))
    abs_category_sum = sum(abs(float(row.get("pressureMomentXNm") or 0.0)) for row in category_rows)
    for row in category_rows + rollup_rows:
        mx = float(row.get("pressureMomentXNm") or 0.0)
        row["sectorRepeatCount"] = sector_repeat
        row["fullEquivalentPressureMomentXNm"] = sector_repeat * mx
        row["absMomentShareOfAllPressureMomentPct"] = 100.0 * abs(mx) / abs_all_moment if abs_all_moment else None
        row["absMomentShareOfCategorySumPct"] = 100.0 * abs(mx) / abs_category_sum if abs_category_sum else None

    strict = next(row for row in rollup_rows if row["name"] == "blade_hub_strict")
    with_tip = next(row for row in rollup_rows if row["name"] == "blade_hub_with_tip_band")
    artifact = next(row for row in rollup_rows if row["name"] == "rotor_boundary_or_artifact_candidate")
    beyond_radius = next(row for row in rollup_rows if row["name"] == "beyond_nominal_prop_radius")
    expected_torque = args.openprop_expected_torque_nm
    diagnostics = {
        "sectorRepeatCount": sector_repeat,
        "selectedPressureNormalSign": normal_sign,
        "normalSignSelection": {
            "comparesSectorRepeatManualPressureForceToNativePressureForce": True,
            "plusNormalFullEquivalentErrorN": plus_error,
            "minusNormalFullEquivalentErrorN": minus_error,
        },
        "allWallSectorPressureMomentXNm": all_wall.get("pressureMomentXNm"),
        "allWallFullEquivalentPressureMomentXNm": all_wall.get("fullEquivalentPressureMomentXNm"),
        "strictBladeHubSectorPressureMomentXNm": strict.get("pressureMomentXNm"),
        "strictBladeHubFullEquivalentPressureMomentXNm": strict.get("fullEquivalentPressureMomentXNm"),
        "bladeHubWithTipBandSectorPressureMomentXNm": with_tip.get("pressureMomentXNm"),
        "bladeHubWithTipBandFullEquivalentPressureMomentXNm": with_tip.get("fullEquivalentPressureMomentXNm"),
        "rotorBoundaryArtifactMomentShareOfAllPct": artifact.get("absMomentShareOfAllPressureMomentPct"),
        "beyondNominalRadiusMomentShareOfAllPct": beyond_radius.get("absMomentShareOfAllPressureMomentPct"),
        "strictBladeHubFullEquivalentTorqueVsOpenProp": (
            abs(float(strict.get("fullEquivalentPressureMomentXNm") or 0.0)) / expected_torque if expected_torque else None
        ),
        "bladeHubWithTipBandFullEquivalentTorqueVsOpenProp": (
            abs(float(with_tip.get("fullEquivalentPressureMomentXNm") or 0.0)) / expected_torque if expected_torque else None
        ),
        "allWallFullEquivalentTorqueVsOpenProp": (
            abs(float(all_wall.get("fullEquivalentPressureMomentXNm") or 0.0)) / expected_torque if expected_torque else None
        ),
        "nativeMomentXNm": native.get("momentXNm"),
        "nativeTotalForceN": native.get("totalForceN"),
        "nativePressureForceN": native.get("pressureForceN"),
        "faceCountFinite": int(len(pressure)),
    }

    summary["geometryClassificationLimits"] = geometry_limits
    summary["manualSurfaceIntegration"] = {
        "pressureForcePlusNormalSectorN": [float(x) for x in pressure_force_plus_total],
        "pressureForceMinusNormalSectorN": [float(x) for x in pressure_force_minus_total],
        "selectedPressureForceSectorN": [float(x) for x in np.sum(pressure_force_faces, axis=0)],
        "selectedPressureMomentSectorNm": [float(x) for x in np.sum(pressure_moment_faces, axis=0)],
        "selectedPressureForceFullEquivalentN": [
            float(x) for x in sector_repeat * np.sum(pressure_force_faces, axis=0)
        ],
        "selectedPressureMomentFullEquivalentNm": [
            float(x) for x in sector_repeat * np.sum(pressure_moment_faces, axis=0)
        ],
    }
    summary["categoryRows"] = category_rows
    summary["rollupRows"] = rollup_rows
    summary["diagnostics"] = diagnostics
    write_csv(Path(args.run_dir) / args.csv_name, category_rows + rollup_rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--summary-name", default="openprop_sector_wall_isolation_probe_summary.json")
    parser.add_argument("--csv-name", default="openprop_sector_wall_isolation_probe.csv")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--wall-surface", default="rotating_fluid-solid:1")
    parser.add_argument("--pressure-field", default="")
    parser.add_argument("--yplus-field", default="")
    parser.add_argument("--sector-angle-deg", type=float, default=120.0)
    parser.add_argument("--prop-radius-m", type=float, default=0.1905)
    parser.add_argument("--hub-radius-m", type=float, default=0.05715)
    parser.add_argument("--rotor-radius-m", type=float, default=0.24765)
    parser.add_argument("--blade-x-min-m", type=float, default=-0.061617383638709185)
    parser.add_argument("--blade-x-max-m", type=float, default=0.06866799005223308)
    parser.add_argument("--hub-x-min-m", type=float, default=-0.0714375)
    parser.add_argument("--hub-x-max-m", type=float, default=0.0714375)
    parser.add_argument("--rotor-x-min-m", type=float, default=-0.2286)
    parser.add_argument("--rotor-x-max-m", type=float, default=0.2286)
    parser.add_argument("--axial-margin-m", type=float, default=0.015)
    parser.add_argument("--radial-margin-m", type=float, default=0.003)
    parser.add_argument("--tip-band-m", type=float, default=0.010)
    parser.add_argument("--openprop-expected-torque-nm", type=float, default=2.0831950809779127)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data_path = Path(args.case_data)
    summary_path = run_dir / args.summary_name

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseDataPath": str(case_data_path),
        "caseDataExists": case_data_path.exists(),
        "caseDataBytes": case_data_path.stat().st_size if case_data_path.exists() else None,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "wallSurfaceRequest": args.wall_surface,
        "sectorAngleDeg": args.sector_angle_deg,
        "propRadiusM": args.prop_radius_m,
        "hubRadiusM": args.hub_radius_m,
        "rotorRadiusM": args.rotor_radius_m,
        "bladeXMinM": args.blade_x_min_m,
        "bladeXMaxM": args.blade_x_max_m,
        "hubXMinM": args.hub_x_min_m,
        "hubXMaxM": args.hub_x_max_m,
        "rotorXMinM": args.rotor_x_min_m,
        "rotorXMaxM": args.rotor_x_max_m,
        "axialMarginM": args.axial_margin_m,
        "radialMarginM": args.radial_margin_m,
        "tipBandM": args.tip_band_m,
        "openPropExpectedTorqueNm": args.openprop_expected_torque_nm,
        "steps": [],
        "errors": [],
        "warnings": [],
    }
    session = None
    try:
        if not case_data_path.exists():
            raise FileNotFoundError(str(case_data_path))
        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")
        import ansys.fluent.core as pyfluent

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
        record(
            summary,
            "read_existing_case_data",
            lambda: session.settings.file.read_case_data(file_name=str(case_data_path)),
            fatal=True,
        )
        record(summary, "mesh_check_after_read_case_data", lambda: session.settings.mesh.check())
        record(summary, "run_zero_iteration_wall_probe", lambda: run_probe(session, summary, args), fatal=True)
        summary["success"] = len(summary["errors"]) == 0
    except Exception as exc:
        summary["fatalError"] = repr(exc)
        summary["fatalTrace"] = traceback.format_exc()
        summary["errors"].append("fatal")
    finally:
        if session is not None:
            try:
                session.exit()
            except Exception as exc:
                summary["warnings"].append({"step": "session_exit", "error": repr(exc)})
        write_summary(summary, summary_path)
    return 0 if summary.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
