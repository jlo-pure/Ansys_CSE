import argparse
import csv
import json
import math
import os
import traceback
from pathlib import Path


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True})
        return value
    except Exception as exc:
        row = {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        summary["steps"].append(row)
        if fatal:
            summary["errors"].append(row)
            raise
        summary["warnings"].append(row)
        return None


def vector_or_none(value):
    if value is None:
        return None
    try:
        return [float(item) for item in value]
    except Exception:
        return None


def field_data_value(field_rows, surface):
    if surface in field_rows:
        return field_rows[surface]
    for key, value in field_rows.items():
        if str(key) == str(surface):
            return value
    raise KeyError(f"Surface {surface} not found in field data keys: {list(field_rows.keys())}")


def surface_data_value(surface_row, *names):
    alias_map = {
        "centroid": "face_centroids",
        "face-normal": "face_normals",
        "face_normal": "face_normals",
    }
    for name in names:
        attribute = getattr(name, "value", None)
        if attribute and hasattr(surface_row, attribute):
            return getattr(surface_row, attribute)
        if attribute and attribute in alias_map and hasattr(surface_row, alias_map[attribute]):
            return getattr(surface_row, alias_map[attribute])
        if isinstance(name, str) and hasattr(surface_row, name):
            return getattr(surface_row, name)
        if isinstance(name, str) and name in alias_map and hasattr(surface_row, alias_map[name]):
            return getattr(surface_row, alias_map[name])
    if hasattr(surface_row, "items"):
        for name in names:
            if name in surface_row:
                return surface_row[name]
        lowered = {str(key).lower(): value for key, value in surface_row.items()}
        for name in names:
            key = str(name).lower()
            if key in lowered:
                return lowered[key]
    raise KeyError(f"None of {names} found in surface data keys.")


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


def get_surfaces(session):
    return list(session.fields.field_info.get_surfaces_info().keys())


def choose_pressure_field(scalar_names, requested):
    if requested and requested in scalar_names:
        return requested
    for candidate in ("pressure", "static-pressure", "absolute-pressure"):
        if candidate in scalar_names:
            return candidate
    pressure_like = [name for name in scalar_names if "press" in name.lower()]
    if pressure_like:
        return pressure_like[0]
    raise RuntimeError("No pressure-like scalar field was found.")


def choose_surfaces(surfaces, requested):
    requested = requested or []
    if isinstance(requested, str):
        requested = [requested]
    chosen = []
    lower = {surface.lower(): surface for surface in surfaces}
    for item in requested:
        token = str(item).strip()
        if not token:
            continue
        token_lower = token.lower()
        if token in surfaces:
            chosen.append(token)
        elif token_lower in lower:
            chosen.append(lower[token_lower])
        else:
            chosen.extend(surface for surface in surfaces if token_lower in surface.lower())
    unique = []
    for surface in chosen:
        if surface not in unique:
            unique.append(surface)
    return unique


def weighted_mean(values, weights):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    weights = np.asarray(weights, dtype=float).reshape((-1,))
    n = min(len(values), len(weights))
    values = values[:n]
    weights = weights[:n]
    mask = np.isfinite(values) & np.isfinite(weights)
    if not mask.any() or float(np.sum(weights[mask])) == 0.0:
        return None
    return float(np.average(values[mask], weights=weights[mask]))


def scalar_stats(values, weights=None):
    import numpy as np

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
        "p05": float(np.percentile(arr, 5)),
        "p50": float(np.percentile(arr, 50)),
        "p95": float(np.percentile(arr, 95)),
    }
    if weights is not None:
        w = np.asarray(weights, dtype=float).reshape((-1,))
        if len(w) >= len(mask):
            w = w[: len(mask)][mask]
        else:
            w = None
        if w is not None and len(w) == len(arr) and np.isfinite(w).any() and float(np.sum(w)) != 0.0:
            row["areaWeightedMean"] = float(np.average(arr, weights=w))
            row["weightSum"] = float(np.sum(w))
    return row


def flatten_stats(prefix, stats):
    return {f"{prefix}{key[0].upper()}{key[1:]}": value for key, value in (stats or {}).items()}


def vector_error(a, b):
    if a is None or b is None:
        return None
    try:
        return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))
    except Exception:
        return None


def safe_ratio(a, b):
    if a is None or b in (None, 0.0):
        return None
    return a / b


def safe_name(value):
    return "".join(ch if ch.isalnum() else "_" for ch in str(value)).strip("_")


def theta_degrees(y_values, z_values):
    import numpy as np

    return (np.degrees(np.arctan2(z_values, y_values)) + 360.0) % 360.0


def query_wall_field_data(session, walls, pressure_field, optional_fields, summary):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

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
    for field in optional_fields:
        try:
            optional_rows[field] = session.fields.field_data.get_field_data(
                ScalarFieldDataRequest(
                    field_name=field,
                    surfaces=walls,
                    node_value=False,
                    boundary_value=True,
                )
            )
        except Exception as exc:
            summary["warnings"].append({"step": f"optional_scalar_{field}", "error": repr(exc)})

    chunks = {"centroids": [], "normals": [], "pressure": [], "surface": []}
    scalar_chunks = {field: [] for field in optional_rows}
    surface_summaries = []
    for wall in walls:
        srow = field_data_value(surface_rows, wall)
        centroids = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"),
            dtype=float,
        ).reshape((-1, 3))
        normals = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"),
            dtype=float,
        ).reshape((-1, 3))
        pressure = np.asarray(field_data_value(pressure_rows, wall), dtype=float).reshape((-1,))
        n = min(len(centroids), len(normals), len(pressure))
        if n <= 0:
            continue
        centroids = centroids[:n]
        normals = normals[:n]
        pressure = pressure[:n]
        chunks["centroids"].append(centroids)
        chunks["normals"].append(normals)
        chunks["pressure"].append(pressure)
        chunks["surface"].append(np.asarray([wall] * n, dtype=object))
        surface_summaries.append(
            {
                "surface": wall,
                "faceCount": int(n),
                "normalAreaM2": float(np.linalg.norm(normals, axis=1).sum()),
            }
        )
        for field, rows in optional_rows.items():
            values = np.asarray(field_data_value(rows, wall), dtype=float).reshape((-1,))
            if len(values) >= n:
                scalar_chunks[field].append(values[:n])

    if not chunks["centroids"]:
        raise RuntimeError("No field-data faces were collected from requested wall surfaces.")

    centroids = np.vstack(chunks["centroids"])
    normals = np.vstack(chunks["normals"])
    pressure = np.concatenate(chunks["pressure"])
    surface = np.concatenate(chunks["surface"])
    scalars = {
        field: np.concatenate(parts)
        for field, parts in scalar_chunks.items()
        if len(parts) == len(surface_summaries)
    }
    finite = (
        np.all(np.isfinite(centroids), axis=1)
        & np.all(np.isfinite(normals), axis=1)
        & np.isfinite(pressure)
    )
    centroids = centroids[finite]
    normals = normals[finite]
    pressure = pressure[finite]
    surface = surface[finite]
    scalars = {name: values[finite] for name, values in scalars.items()}
    return {
        "centroids": centroids,
        "normals": normals,
        "pressure": pressure,
        "surface": surface,
        "scalars": scalars,
        "surfaceSummaries": surface_summaries,
    }


def summarize_mask(
    name,
    row_type,
    definition,
    mask,
    arrays,
    native_pressure_force_x,
    scale_factor,
):
    import numpy as np

    face_count = int(np.sum(mask))
    row = {
        "rowType": row_type,
        "name": name,
        "definition": definition,
        "faceCount": face_count,
    }
    if face_count == 0:
        return row

    centroids = arrays["centroids"][mask]
    normals = arrays["normals"][mask]
    pressure = arrays["pressure"][mask]
    area = arrays["area"][mask]
    radius = arrays["radius"][mask]
    theta = arrays["theta"][mask]
    force_faces = arrays["pressureForceFaces"][mask]
    moment_faces = arrays["pressureMomentFaces"][mask]
    signed_normals = arrays["signedNormals"][mask]
    force = np.sum(force_faces, axis=0)
    moment = np.sum(moment_faces, axis=0)
    force_scaled = scale_factor * force
    moment_scaled = scale_factor * moment
    local_pressure_reference = weighted_mean(pressure, area)
    global_pressure_reference = arrays.get("globalPressureAreaWeightedMean")
    local_demeaned_force = np.sum((pressure - local_pressure_reference)[:, None] * signed_normals, axis=0) if local_pressure_reference is not None else np.array([np.nan, np.nan, np.nan])
    global_demeaned_force = np.sum((pressure - global_pressure_reference)[:, None] * signed_normals, axis=0) if global_pressure_reference is not None else np.array([np.nan, np.nan, np.nan])
    local_demeaned_force_scaled = scale_factor * local_demeaned_force
    global_demeaned_force_scaled = scale_factor * global_demeaned_force

    radial_unit = np.zeros_like(normals)
    nonzero = radius > 1.0e-12
    radial_unit[nonzero, 1] = centroids[nonzero, 1] / radius[nonzero]
    radial_unit[nonzero, 2] = centroids[nonzero, 2] / radius[nonzero]
    tangential_unit = np.zeros_like(normals)
    tangential_unit[nonzero, 1] = -centroids[nonzero, 2] / radius[nonzero]
    tangential_unit[nonzero, 2] = centroids[nonzero, 1] / radius[nonzero]

    area_sum = float(np.sum(area))
    axial_abs_area = float(np.sum(np.abs(normals[:, 0])))
    radial_abs_area = float(np.sum(np.abs(np.sum(normals * radial_unit, axis=1))))
    tangential_abs_area = float(np.sum(np.abs(np.sum(normals * tangential_unit, axis=1))))
    normal_unit = np.zeros_like(normals)
    nonzero_area = area > 1.0e-18
    normal_unit[nonzero_area] = normals[nonzero_area] / area[nonzero_area, None]
    radial_normal_component = np.sum(normal_unit * radial_unit, axis=1)
    tangential_normal_component = np.sum(normal_unit * tangential_unit, axis=1)

    row.update(
        {
            "normalAreaM2": area_sum,
            "normalAreaScaledM2": scale_factor * area_sum,
            "rMinM": float(np.min(radius)),
            "rMaxM": float(np.max(radius)),
            "rAreaWeightedM": weighted_mean(radius, area),
            "xMinM": float(np.min(centroids[:, 0])),
            "xMaxM": float(np.max(centroids[:, 0])),
            "xAreaWeightedM": weighted_mean(centroids[:, 0], area),
            "thetaMinDeg": float(np.min(theta)),
            "thetaMaxDeg": float(np.max(theta)),
            "thetaAreaWeightedDeg": weighted_mean(theta, area),
            "pressureForceXRawN": float(force[0]),
            "pressureForceYRawN": float(force[1]),
            "pressureForceZRawN": float(force[2]),
            "pressureForceXScaledN": float(force_scaled[0]),
            "pressureForceYScaledN": float(force_scaled[1]),
            "pressureForceZScaledN": float(force_scaled[2]),
            "pressureForceXShareOfNativePct": (
                100.0 * float(force_scaled[0]) / native_pressure_force_x
                if native_pressure_force_x not in (None, 0.0)
                else None
            ),
            "absPressureForceXShareOfNativePct": (
                100.0 * abs(float(force_scaled[0])) / abs(native_pressure_force_x)
                if native_pressure_force_x not in (None, 0.0)
                else None
            ),
            "localPressureReferencePa": local_pressure_reference,
            "globalPressureReferencePa": global_pressure_reference,
            "pressureForceXDemeanedLocalScaledN": float(local_demeaned_force_scaled[0]),
            "pressureForceYDemeanedLocalScaledN": float(local_demeaned_force_scaled[1]),
            "pressureForceZDemeanedLocalScaledN": float(local_demeaned_force_scaled[2]),
            "pressureForceXDemeanedGlobalScaledN": float(global_demeaned_force_scaled[0]),
            "pressureForceYDemeanedGlobalScaledN": float(global_demeaned_force_scaled[1]),
            "pressureForceZDemeanedGlobalScaledN": float(global_demeaned_force_scaled[2]),
            "pressureForceXLocalReferenceOffsetN": float(force_scaled[0] - local_demeaned_force_scaled[0]),
            "pressureForceXGlobalReferenceOffsetN": float(force_scaled[0] - global_demeaned_force_scaled[0]),
            "pressureMomentXRawNm": float(moment[0]),
            "pressureMomentYRawNm": float(moment[1]),
            "pressureMomentZRawNm": float(moment[2]),
            "pressureMomentXScaledNm": float(moment_scaled[0]),
            "pressureMomentYScaledNm": float(moment_scaled[1]),
            "pressureMomentZScaledNm": float(moment_scaled[2]),
            "axialNormalAbsAreaPct": 100.0 * axial_abs_area / area_sum if area_sum else None,
            "radialNormalAbsAreaPct": 100.0 * radial_abs_area / area_sum if area_sum else None,
            "tangentialNormalAbsAreaPct": 100.0 * tangential_abs_area / area_sum if area_sum else None,
            "unitNormalXAreaWeighted": weighted_mean(normal_unit[:, 0], area),
            "unitNormalRadialAreaWeighted": weighted_mean(radial_normal_component, area),
            "unitNormalTangentialAreaWeighted": weighted_mean(tangential_normal_component, area),
            "positiveXNormalAbsAreaPct": (
                100.0 * float(np.sum(np.maximum(normals[:, 0], 0.0))) / area_sum if area_sum else None
            ),
            "negativeXNormalAbsAreaPct": (
                100.0 * float(np.sum(np.maximum(-normals[:, 0], 0.0))) / area_sum if area_sum else None
            ),
        }
    )
    row.update(flatten_stats("pressurePa", scalar_stats(pressure, area)))
    for field, values in arrays["scalars"].items():
        safe = "".join(ch if ch.isalnum() else "_" for ch in field).strip("_")
        row.update(flatten_stats(safe, scalar_stats(values[mask], area)))
    return row


def build_distribution_rows(arrays, args, native_pressure_force_x, scale_factor):
    import numpy as np

    radius = arrays["radius"]
    theta = arrays["theta"]
    x = arrays["centroids"][:, 0]
    normals = arrays["normals"]
    area = arrays["area"]
    prop_radius = 0.5 * args.diameter_m
    hub_radius = 0.5 * args.hub_diameter_m
    rows = []

    for surface in sorted(set(str(item) for item in arrays["surface"])):
        mask = arrays["surface"] == surface
        rows.append(
            summarize_mask(
                surface,
                "surface",
                f"all faces from {surface}",
                mask,
                arrays,
                native_pressure_force_x,
                scale_factor,
            )
        )

    radial_defs = [
        ("all_wall", np.ones_like(radius, dtype=bool), "all selected prop-wall faces"),
        ("hub_0_to_0p30R", radius <= hub_radius, f"r <= hub radius {hub_radius:.6g} m"),
        ("root_0p30_to_0p50R", (radius > hub_radius) & (radius <= 0.50 * prop_radius), "hub radius < r <= 0.50R"),
        ("blade_0p50_to_0p80R", (radius > 0.50 * prop_radius) & (radius <= 0.80 * prop_radius), "0.50R < r <= 0.80R"),
        ("blade_0p80_to_0p90R", (radius > 0.80 * prop_radius) & (radius <= 0.90 * prop_radius), "0.80R < r <= 0.90R"),
        ("tip_0p90_to_1p02R", (radius > 0.90 * prop_radius) & (radius <= 1.02 * prop_radius), "0.90R < r <= 1.02R"),
        ("beyond_1p02R", radius > 1.02 * prop_radius, "r > 1.02R"),
    ]
    for name, mask, definition in radial_defs:
        rows.append(
            summarize_mask(name, "radial_band", definition, mask, arrays, native_pressure_force_x, scale_factor)
        )

    normal_unit = np.zeros_like(normals)
    nonzero_area = area > 1.0e-18
    normal_unit[nonzero_area] = normals[nonzero_area] / area[nonzero_area, None]
    radial_unit = np.zeros_like(normals)
    nonzero_radius = radius > 1.0e-12
    radial_unit[nonzero_radius, 1] = arrays["centroids"][nonzero_radius, 1] / radius[nonzero_radius]
    radial_unit[nonzero_radius, 2] = arrays["centroids"][nonzero_radius, 2] / radius[nonzero_radius]
    tangential_unit = np.zeros_like(normals)
    tangential_unit[nonzero_radius, 1] = -arrays["centroids"][nonzero_radius, 2] / radius[nonzero_radius]
    tangential_unit[nonzero_radius, 2] = arrays["centroids"][nonzero_radius, 1] / radius[nonzero_radius]
    axial_n = normal_unit[:, 0]
    radial_n = np.sum(normal_unit * radial_unit, axis=1)
    tangential_n = np.sum(normal_unit * tangential_unit, axis=1)
    normal_threshold = args.normal_component_threshold
    orientation_defs = [
        ("axial_face_plus_x", axial_n >= normal_threshold, f"unit normal x >= {normal_threshold:.3g}"),
        ("axial_face_minus_x", axial_n <= -normal_threshold, f"unit normal x <= -{normal_threshold:.3g}"),
        ("axial_faces_abs", np.abs(axial_n) >= normal_threshold, f"abs(unit normal x) >= {normal_threshold:.3g}"),
        ("radial_outer_faces", radial_n >= normal_threshold, f"unit normal radial >= {normal_threshold:.3g}"),
        ("radial_inner_bore_faces", radial_n <= -normal_threshold, f"unit normal radial <= -{normal_threshold:.3g}"),
        ("tangential_plus_faces", tangential_n >= normal_threshold, f"unit normal theta >= {normal_threshold:.3g}"),
        ("tangential_minus_faces", tangential_n <= -normal_threshold, f"unit normal theta <= -{normal_threshold:.3g}"),
        (
            "oblique_or_blend_faces",
            (np.abs(axial_n) < normal_threshold)
            & (np.abs(radial_n) < normal_threshold)
            & (np.abs(tangential_n) < normal_threshold),
            f"no axial, radial, or tangential normal component reaches {normal_threshold:.3g}",
        ),
    ]
    for name, mask, definition in orientation_defs:
        rows.append(
            summarize_mask(
                name,
                "normal_orientation_band",
                definition,
                mask,
                arrays,
                native_pressure_force_x,
                scale_factor,
            )
        )

    x_edges = np.linspace(float(np.min(x)), float(np.max(x)), args.axial_bin_count + 1)
    for index in range(len(x_edges) - 1):
        lo = x_edges[index]
        hi = x_edges[index + 1]
        mask = (x >= lo) & ((x <= hi) if index == len(x_edges) - 2 else (x < hi))
        rows.append(
            summarize_mask(
                f"x_bin_{index + 1:02d}",
                "axial_bin",
                f"{lo:.8g} <= x {'<=' if index == len(x_edges) - 2 else '<'} {hi:.8g}",
                mask,
                arrays,
                native_pressure_force_x,
                scale_factor,
            )
        )

    theta_edges = np.linspace(0.0, 360.0, args.angular_bin_count + 1)
    blade_mask = (radius >= hub_radius) & (radius <= 1.02 * prop_radius)
    for index in range(len(theta_edges) - 1):
        lo = theta_edges[index]
        hi = theta_edges[index + 1]
        mask = blade_mask & (theta >= lo) & ((theta <= hi) if index == len(theta_edges) - 2 else (theta < hi))
        rows.append(
            summarize_mask(
                f"blade_theta_bin_{index + 1:02d}",
                "blade_theta_bin",
                f"hub radius <= r <= 1.02R and {lo:.4g} <= theta {'<=' if index == len(theta_edges) - 2 else '<'} {hi:.4g} deg",
                mask,
                arrays,
                native_pressure_force_x,
                scale_factor,
            )
        )

    focused_bands = [
        ("root_30_50R", (radius > hub_radius) & (radius <= 0.50 * prop_radius)),
        ("mid_50_80R", (radius > 0.50 * prop_radius) & (radius <= 0.80 * prop_radius)),
        ("tip_80_102R", (radius > 0.80 * prop_radius) & (radius <= 1.02 * prop_radius)),
    ]
    for band_name, band_mask in focused_bands:
        for index in range(len(theta_edges) - 1):
            lo = theta_edges[index]
            hi = theta_edges[index + 1]
            mask = band_mask & (theta >= lo) & ((theta <= hi) if index == len(theta_edges) - 2 else (theta < hi))
            rows.append(
                summarize_mask(
                    f"{band_name}_theta_bin_{index + 1:02d}",
                    "radial_theta_bin",
                    f"{band_name}; {lo:.4g} <= theta {'<=' if index == len(theta_edges) - 2 else '<'} {hi:.4g} deg",
                    mask,
                    arrays,
                    native_pressure_force_x,
                    scale_factor,
                )
            )
    return rows


def write_csv(path, rows):
    columns = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run_audit(session, summary, args):
    import numpy as np

    surfaces = get_surfaces(session)
    walls = choose_surfaces(surfaces, args.prop_wall)
    missing = [wall for wall in args.prop_wall if wall not in surfaces]
    if not walls:
        raise RuntimeError(f"No requested prop wall surfaces found. Requested={args.prop_wall}")

    scalar_names = available_field_names(session, "scalar")
    pressure_field = choose_pressure_field(scalar_names, args.pressure_field)
    optional_fields = []
    for field in ("y-plus", "y-star", "cell-wall-distance", "velocity-magnitude", "rel-velocity-magnitude", "cell-volume", "orthogonal-quality"):
        if field in scalar_names and field != pressure_field:
            optional_fields.append(field)

    native_pressure = vector_or_none(
        record(summary, "native_pressure_force", lambda: session.fields.reduction.pressure_force(locations=walls))
    )
    native_viscous = vector_or_none(
        record(summary, "native_viscous_force", lambda: session.fields.reduction.viscous_force(locations=walls))
    )
    native_total = vector_or_none(
        record(summary, "native_total_force", lambda: session.fields.reduction.force(locations=walls))
    )
    reduction_area = record(summary, "native_reduction_area", lambda: float(session.fields.reduction.area(locations=walls)))
    native_per_surface = {}
    for wall in walls:
        token = safe_name(wall)
        native_per_surface[wall] = {
            "pressureForceN": vector_or_none(
                record(
                    summary,
                    f"native_pressure_force_{token}",
                    lambda wall=wall: session.fields.reduction.pressure_force(locations=[wall]),
                )
            ),
            "viscousForceN": vector_or_none(
                record(
                    summary,
                    f"native_viscous_force_{token}",
                    lambda wall=wall: session.fields.reduction.viscous_force(locations=[wall]),
                )
            ),
            "totalForceN": vector_or_none(
                record(
                    summary,
                    f"native_total_force_{token}",
                    lambda wall=wall: session.fields.reduction.force(locations=[wall]),
                )
            ),
            "areaM2": record(
                summary,
                f"native_reduction_area_{token}",
                lambda wall=wall: float(session.fields.reduction.area(locations=[wall])),
            ),
        }

    data = query_wall_field_data(session, walls, pressure_field, optional_fields, summary)
    centroids = data["centroids"]
    normals = data["normals"]
    pressure = data["pressure"]
    area = np.linalg.norm(normals, axis=1)
    normal_area_sum = float(np.sum(area))
    area_scale = reduction_area / normal_area_sum if reduction_area and normal_area_sum else 1.0

    pressure_force_plus = pressure[:, None] * normals
    pressure_force_minus = -pressure_force_plus
    plus_total = np.sum(pressure_force_plus, axis=0)
    minus_total = np.sum(pressure_force_minus, axis=0)
    native_target = native_pressure
    plus_error = vector_error(area_scale * plus_total, native_target)
    minus_error = vector_error(area_scale * minus_total, native_target)
    normal_sign = -1 if minus_error is not None and (plus_error is None or minus_error < plus_error) else 1
    pressure_force_faces = pressure_force_minus if normal_sign == -1 else pressure_force_plus
    pressure_moment_faces = np.cross(centroids, pressure_force_faces)

    radius = np.sqrt(centroids[:, 1] ** 2 + centroids[:, 2] ** 2)
    arrays = {
        "centroids": centroids,
        "normals": normals,
        "pressure": pressure,
        "area": area,
        "radius": radius,
        "theta": theta_degrees(centroids[:, 1], centroids[:, 2]),
        "surface": data["surface"],
        "scalars": data["scalars"],
        "pressureForceFaces": pressure_force_faces,
        "pressureMomentFaces": pressure_moment_faces,
        "signedNormals": normal_sign * normals,
        "globalPressureAreaWeightedMean": weighted_mean(pressure, area),
    }
    native_pressure_x = native_pressure[0] if native_pressure else None
    rows = build_distribution_rows(arrays, args, native_pressure_x, area_scale)
    rows_nonzero = [row for row in rows if int(row.get("faceCount") or 0) > 0]
    ranked_by_abs_fx = sorted(
        [row for row in rows_nonzero if row.get("rowType") != "radial_band" or row.get("name") != "all_wall"],
        key=lambda row: abs(float(row.get("pressureForceXScaledN") or 0.0)),
        reverse=True,
    )
    ranked_by_pos_fx = sorted(
        rows_nonzero,
        key=lambda row: float(row.get("pressureForceXScaledN") or -1.0e99),
        reverse=True,
    )
    ranked_by_neg_fx = sorted(
        rows_nonzero,
        key=lambda row: float(row.get("pressureForceXScaledN") or 1.0e99),
    )

    manual_selected = np.sum(pressure_force_faces, axis=0)
    summary.update(
        {
            "availableSurfaceCount": len(surfaces),
            "propWallsRequested": args.prop_wall,
            "propWallsUsed": walls,
            "missingRequestedPropWalls": missing,
            "pressureField": pressure_field,
            "optionalScalarFields": optional_fields,
            "nativeFluentReductions": {
                "pressureForceN": native_pressure,
                "viscousForceN": native_viscous,
                "totalForceN": native_total,
                "areaM2": reduction_area,
            },
            "nativeFluentPerSurfaceReductions": native_per_surface,
            "fieldData": {
                "faceCount": int(len(pressure)),
                "normalAreaM2": normal_area_sum,
                "surfaceSummaries": data["surfaceSummaries"],
            },
            "normalSignAndScale": {
                "selectedNormalSign": normal_sign,
                "reductionAreaToFieldNormalAreaScale": area_scale,
                "plusNormalRawPressureForceN": [float(x) for x in plus_total],
                "minusNormalRawPressureForceN": [float(x) for x in minus_total],
                "plusNormalAreaScaledPressureForceN": [float(x) for x in area_scale * plus_total],
                "minusNormalAreaScaledPressureForceN": [float(x) for x in area_scale * minus_total],
                "plusNormalAreaScaledErrorToNativeN": plus_error,
                "minusNormalAreaScaledErrorToNativeN": minus_error,
            },
            "manualSelectedTotals": {
                "pressureForceRawN": [float(x) for x in manual_selected],
                "pressureForceAreaScaledN": [float(x) for x in area_scale * manual_selected],
                "pressureMomentRawNm": [float(x) for x in np.sum(pressure_moment_faces, axis=0)],
                "pressureMomentAreaScaledNm": [float(x) for x in area_scale * np.sum(pressure_moment_faces, axis=0)],
            },
            "distributionRows": rows,
            "topAbsAxialPressureForceRows": ranked_by_abs_fx[: args.top_count],
            "topPositiveAxialPressureForceRows": ranked_by_pos_fx[: args.top_count],
            "topNegativeAxialPressureForceRows": ranked_by_neg_fx[: args.top_count],
        }
    )
    summary["success"] = True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--summary-name", default="openprop_axial_pressure_force_audit_summary.json")
    parser.add_argument("--csv-name", default="openprop_axial_pressure_force_audit_rows.csv")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=5)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--hub-diameter-m", type=float, default=0.1143)
    parser.add_argument("--pressure-field", default="pressure")
    parser.add_argument("--prop-wall", action="append", default=None)
    parser.add_argument("--angular-bin-count", type=int, default=12)
    parser.add_argument("--axial-bin-count", type=int, default=8)
    parser.add_argument("--normal-component-threshold", type=float, default=0.75)
    parser.add_argument("--top-count", type=int, default=12)
    parser.add_argument("--skip-mesh-check-after-read-case-data", action="store_true")
    args = parser.parse_args()
    if not args.prop_wall:
        args.prop_wall = ["rotating_fluid-solid:16"]

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    summary_path = run_dir / args.summary_name
    csv_path = run_dir / args.csv_name
    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "diameterM": args.diameter_m,
        "hubDiameterM": args.hub_diameter_m,
        "angularBinCount": args.angular_bin_count,
        "axialBinCount": args.axial_bin_count,
        "steps": [],
        "errors": [],
        "warnings": [],
    }
    session = None
    try:
        if not case_data.exists():
            raise FileNotFoundError(str(case_data))
        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")
        import ansys.fluent.core as pyfluent

        session = record(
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
            lambda: session.settings.file.read_case_data(file_name=str(case_data)),
            fatal=True,
        )
        if args.skip_mesh_check_after_read_case_data:
            skip_note = {
                "step": "mesh_check_after_read_case_data",
                "skipped": True,
                "reason": "restart_integrity_probe",
                "note": "Skipped to avoid the known Fluent restart crash trigger for this branch. This audit does not release mesh quality or CFD convergence.",
            }
            summary["meshCheckAfterReadCaseData"] = skip_note
            summary.setdefault("warnings", []).append(skip_note)
        else:
            record(summary, "mesh_check_after_read_case_data", lambda: session.settings.mesh.check())
        run_audit(session, summary, args)
        write_csv(csv_path, summary["distributionRows"])
        summary["files"] = {"csv": str(csv_path)}
    except Exception as exc:
        summary["errors"].append({"step": "main", "error": repr(exc), "trace": traceback.format_exc()})
        raise
    finally:
        summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="ascii")
        if session is not None:
            try:
                session.exit()
            except Exception as exc:
                summary["warnings"].append({"step": "session_exit", "error": repr(exc)})
                summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="ascii")


if __name__ == "__main__":
    main()

