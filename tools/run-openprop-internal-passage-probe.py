import argparse
import csv
import json
import math
import os
from pathlib import Path


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "value": value})
        return value
    except Exception as exc:
        row = {"name": name, "ok": False, "error": repr(exc)}
        summary["steps"].append(row)
        if fatal:
            summary["errors"].append(row)
            raise
        summary["warnings"].append(row)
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
            if str(name).lower() in lowered:
                return lowered[str(name).lower()]
    raise KeyError(f"None of {names} found in surface data keys.")


def safe_ratio(numerator, denominator):
    if numerator is None or denominator in (None, 0.0):
        return None
    return numerator / denominator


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


def percentile(values, pct):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    values = values[np.isfinite(values)]
    if values.size == 0:
        return None
    return float(np.percentile(values, pct))


def min_value(values):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    values = values[np.isfinite(values)]
    if values.size == 0:
        return None
    return float(np.min(values))


def max_value(values):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    values = values[np.isfinite(values)]
    if values.size == 0:
        return None
    return float(np.max(values))


def adjusted_theta_degrees(y_values, z_values):
    import numpy as np

    theta = np.degrees(np.arctan2(z_values, y_values))
    finite = np.isfinite(theta)
    if finite.any() and float(np.nanmax(theta[finite]) - np.nanmin(theta[finite])) > 180.0:
        theta = np.where(theta < 0.0, theta + 360.0, theta)
    return theta


def derived_fields(centroids, velocity, omega):
    import numpy as np

    y = centroids[:, 1]
    z = centroids[:, 2]
    radius = np.sqrt(y**2 + z**2)
    radius_safe = np.where(radius > 1.0e-12, radius, 1.0)
    e_theta = np.column_stack((np.zeros_like(radius), -z / radius_safe, y / radius_safe))
    axial = velocity[:, 0]
    tangential = np.sum(velocity * e_theta, axis=1)
    omega_r = omega * radius
    relative_tangential = tangential - omega_r
    relative_speed = np.sqrt(axial**2 + relative_tangential**2)
    beta = np.degrees(np.arctan2(np.abs(axial), np.abs(relative_tangential)))
    theta = adjusted_theta_degrees(y, z)
    return {
        "radius": radius,
        "theta": theta,
        "axial": axial,
        "tangential": tangential,
        "omegaR": omega_r,
        "relativeTangential": relative_tangential,
        "relativeSpeed": relative_speed,
        "beta": beta,
    }


def get_field_array(rows, surface, expected_len=None):
    import numpy as np

    values = np.asarray(field_data_value(rows, surface), dtype=float)
    if values.ndim == 1:
        values = values.reshape((-1,))
    if expected_len is not None:
        values = values[:expected_len]
    return values


def get_surfaces(session):
    return list(session.fields.field_info.get_surfaces_info().keys())


def create_plane_surface(session, name, x_value, radius_m):
    before = set(get_surfaces(session))
    if name in before:
        return {"name": name, "surfaces": [name], "alreadyExists": True, "attempts": []}

    attempts = [
        {
            "method": "yz-plane",
            "name_format": name,
            "x": float(x_value),
            "surfaces": 1,
            "spacing": 0.0,
        },
        {
            "method": "point-and-normal",
            "name_format": name,
            "point": [float(x_value), 0.0, 0.0],
            "normal_computation_method": "direct",
            "normal": [1.0, 0.0, 0.0],
            "surfaces": 1,
            "spacing": 0.0,
        },
        {
            "method": "three-points",
            "name_format": name,
            "p0": [float(x_value), -radius_m, -radius_m],
            "p1": [float(x_value), radius_m, -radius_m],
            "p2": [float(x_value), -radius_m, radius_m],
            "bounded": False,
            "surfaces": 1,
            "spacing": 0.0,
        },
    ]
    command = session.settings.results.surfaces.create_multiple_plane_surfaces
    result = {"name": name, "surfaces": [], "alreadyExists": False, "attempts": []}
    for kwargs in attempts:
        attempt = {"kwargs": kwargs}
        try:
            value = command(**kwargs)
            after = set(get_surfaces(session))
            created = sorted(after - before)
            selected = [surface for surface in created if name in surface]
            if not selected and name in after:
                selected = [name]
            if not selected:
                selected = created
            attempt.update({"ok": True, "value": str(value), "createdSurfaces": created})
            result["attempts"].append(attempt)
            if selected:
                result["surfaces"] = selected
                return result
            before = after
        except Exception as exc:
            attempt.update({"ok": False, "error": repr(exc)})
            result["attempts"].append(attempt)
    return result


def query_surface_fields(session, surfaces):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
        VectorFieldDataRequest,
    )

    surface_rows = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=surfaces,
        )
    )
    velocity_rows = session.fields.field_data.get_field_data(
        VectorFieldDataRequest(field_name="velocity", surfaces=surfaces)
    )
    scalar_fields = [
        "pressure",
        "cell-volume",
        "orthogonal-quality",
        "cell-equiangle-skew",
        "cell-equivolume-skew",
    ]
    scalar_rows = {}
    for field in scalar_fields:
        scalar_rows[field] = session.fields.field_data.get_field_data(
            ScalarFieldDataRequest(
                field_name=field,
                surfaces=surfaces,
                node_value=False,
                boundary_value=True,
            )
        )

    result = {}
    for surface in surfaces:
        srow = field_data_value(surface_rows, surface)
        centroids = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"),
            dtype=float,
        ).reshape((-1, 3))
        normals = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"),
            dtype=float,
        ).reshape((-1, 3))
        velocity = np.asarray(field_data_value(velocity_rows, surface), dtype=float).reshape((-1, 3))
        n = min(len(centroids), len(normals), len(velocity))
        scalars = {}
        for field, rows in scalar_rows.items():
            values = np.asarray(field_data_value(rows, surface), dtype=float).reshape((-1,))
            n = min(n, len(values))
            scalars[field] = values
        if n <= 0:
            continue
        result[surface] = {
            "centroids": centroids[:n],
            "areas": np.linalg.norm(normals[:n], axis=1),
            "velocity": velocity[:n],
            "scalars": {field: values[:n] for field, values in scalars.items()},
        }
    return result


def compact_field_data_step(field_data):
    fields = [
        "pressure",
        "cell-volume",
        "orthogonal-quality",
        "cell-equiangle-skew",
        "cell-equivolume-skew",
    ]
    return {
        "name": "query_internal_passage_surface_fields",
        "ok": True,
        "surfaceCount": len(field_data),
        "surfaces": sorted(field_data),
        "fields": ["velocity", *fields],
        "faceCounts": {
            surface: int(len(item.get("areas", []))) for surface, item in field_data.items()
        },
    }


def summarize(label, sample_group, x_plane_m, arrays, mask):
    import numpy as np

    local = {
        key: value[mask]
        for key, value in arrays.items()
        if key not in ("surface", "scalars")
    }
    areas = local["areas"]
    area = float(np.sum(areas))
    scalars = {key: value[mask] for key, value in arrays["scalars"].items()}
    return {
        "sampleGroup": sample_group,
        "label": label,
        "xPlaneM": x_plane_m,
        "faceCount": int(np.sum(mask)),
        "areaM2": area,
        "radiusAreaWeightedM": weighted_mean(local["radius"], areas),
        "thetaMinDeg": min_value(local["theta"]),
        "thetaMaxDeg": max_value(local["theta"]),
        "thetaAreaWeightedDeg": weighted_mean(local["theta"], areas),
        "axialVelocityAreaWeightedMps": weighted_mean(local["axial"], areas),
        "tangentialVelocityAreaWeightedMps": weighted_mean(local["tangential"], areas),
        "omegaRAreaWeightedMps": weighted_mean(local["omegaR"], areas),
        "relativeTangentialVelocityAreaWeightedMps": weighted_mean(
            local["relativeTangential"],
            areas,
        ),
        "relativeSpeedAreaWeightedMps": weighted_mean(local["relativeSpeed"], areas),
        "relativeFlowAngleBetaDeg": weighted_mean(local["beta"], areas),
        "relativeFlowAngleBetaP05Deg": percentile(local["beta"], 5),
        "relativeFlowAngleBetaP95Deg": percentile(local["beta"], 95),
        "axialVelocityP05Mps": percentile(local["axial"], 5),
        "axialVelocityP95Mps": percentile(local["axial"], 95),
        "relativeTangentialP05Mps": percentile(local["relativeTangential"], 5),
        "relativeTangentialP95Mps": percentile(local["relativeTangential"], 95),
        "tangentialOverOmegaR": safe_ratio(
            weighted_mean(local["tangential"], areas),
            weighted_mean(local["omegaR"], areas),
        ),
        "relativeTangentialOverOmegaR": safe_ratio(
            weighted_mean(local["relativeTangential"], areas),
            weighted_mean(local["omegaR"], areas),
        ),
        "axialPositiveAreaFraction": (
            float(np.average((local["axial"] > 0.0).astype(float), weights=areas)) if area else None
        ),
        "pressureAreaWeightedMeanPa": weighted_mean(scalars["pressure"], areas),
        "pressureP05Pa": percentile(scalars["pressure"], 5),
        "pressureP95Pa": percentile(scalars["pressure"], 95),
        "cellVolumeAreaWeightedM3": weighted_mean(scalars["cell-volume"], areas),
        "cellVolumeMinM3": min_value(scalars["cell-volume"]),
        "cellVolumeP05M3": percentile(scalars["cell-volume"], 5),
        "cellVolumeP95M3": percentile(scalars["cell-volume"], 95),
        "orthogonalQualityAreaWeighted": weighted_mean(scalars["orthogonal-quality"], areas),
        "orthogonalQualityMin": min_value(scalars["orthogonal-quality"]),
        "orthogonalQualityP05": percentile(scalars["orthogonal-quality"], 5),
        "orthogonalQualityP95": percentile(scalars["orthogonal-quality"], 95),
        "equiangleSkewAreaWeighted": weighted_mean(scalars["cell-equiangle-skew"], areas),
        "equiangleSkewMax": max_value(scalars["cell-equiangle-skew"]),
        "equiangleSkewP95": percentile(scalars["cell-equiangle-skew"], 95),
        "equivolumeSkewAreaWeighted": weighted_mean(scalars["cell-equivolume-skew"], areas),
        "equivolumeSkewMax": max_value(scalars["cell-equivolume-skew"]),
        "equivolumeSkewP95": percentile(scalars["cell-equivolume-skew"], 95),
    }


def flatten_surface_arrays(surface_name, item, omega):
    derived = derived_fields(item["centroids"], item["velocity"], omega)
    scalars = item["scalars"]
    return {
        "surface": surface_name,
        "areas": item["areas"],
        "radius": derived["radius"],
        "theta": derived["theta"],
        "axial": derived["axial"],
        "tangential": derived["tangential"],
        "omegaR": derived["omegaR"],
        "relativeTangential": derived["relativeTangential"],
        "relativeSpeed": derived["relativeSpeed"],
        "beta": derived["beta"],
        "scalars": scalars,
    }


def array_diagnostics(surface_arrays, diameter_m):
    import numpy as np

    radius_m = 0.5 * diameter_m
    rows = []
    for row in surface_arrays:
        arrays = row["arrays"]
        radius = np.asarray(arrays["radius"], dtype=float).reshape((-1,))
        areas = np.asarray(arrays["areas"], dtype=float).reshape((-1,))
        n = min(radius.size, areas.size)
        radius_n = radius[:n]
        areas_n = areas[:n]
        finite_radius = radius[np.isfinite(radius)]
        finite_area = areas[np.isfinite(areas)]
        main_span = (
            (radius_n >= 0.50 * radius_m)
            & (radius_n <= 0.90 * radius_m)
            & np.isfinite(radius_n)
            & np.isfinite(areas_n)
        )
        rows.append(
            {
                "surface": row["surface"],
                "xPlaneM": row["xPlaneM"],
                "faceCount": int(radius.size),
                "areaCount": int(areas.size),
                "areaSumM2": float(np.sum(finite_area)) if finite_area.size else None,
                "radiusMinM": float(np.min(finite_radius)) if finite_radius.size else None,
                "radiusMaxM": float(np.max(finite_radius)) if finite_radius.size else None,
                "mainSpanFaceCount": int(np.sum(main_span)),
                "mainSpanAreaM2": float(np.sum(areas_n[main_span])) if main_span.size else None,
            }
        )
    return rows


def combine_arrays(arrays_list):
    import numpy as np

    combined = {}
    for key in (
        "areas",
        "radius",
        "theta",
        "axial",
        "tangential",
        "omegaR",
        "relativeTangential",
        "relativeSpeed",
        "beta",
    ):
        combined[key] = np.concatenate([arrays[key] for arrays in arrays_list])
    combined["scalars"] = {}
    for field in arrays_list[0]["scalars"]:
        combined["scalars"][field] = np.concatenate(
            [arrays["scalars"][field] for arrays in arrays_list]
        )
    return combined


def write_csv(path, rows):
    if not rows:
        return
    fieldnames = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_rows(surface_arrays, diameter_m, angular_bin_count):
    import numpy as np

    radius_m = 0.5 * diameter_m
    bands = (
        ("blade_50_to_80R", 0.50, 0.80),
        ("blade_80_to_90R", 0.80, 0.90),
        ("blade_50_to_90R", 0.50, 0.90),
    )
    band_rows = []
    angular_rows = []
    surface_rows = []
    all_arrays = combine_arrays([row["arrays"] for row in surface_arrays])
    sample_sets = [(row["surface"], row["xPlaneM"], row["arrays"]) for row in surface_arrays]
    sample_sets.append(("all_internal_x_planes", None, all_arrays))

    for surface, x_plane, arrays in sample_sets:
        sample_group = "internal_passage_plane" if x_plane is not None else "internal_passage_planes_aggregate"
        for band_label, r_min_over_r, r_max_over_r in bands:
            band_mask = (arrays["radius"] >= r_min_over_r * radius_m) & (
                arrays["radius"] <= r_max_over_r * radius_m
            )
            if not band_mask.any():
                continue
            row = summarize(band_label, sample_group, x_plane, arrays, band_mask)
            row.update({"rMinOverR": r_min_over_r, "rMaxOverR": r_max_over_r})
            if x_plane is not None:
                row["surface"] = surface
                surface_rows.append(row)
            band_rows.append(row)

            theta = arrays["theta"][band_mask]
            theta_min = float(np.min(theta))
            theta_max = float(np.max(theta))
            if theta_max <= theta_min:
                edges = np.asarray([theta_min, theta_min + 1.0e-9])
            else:
                edges = np.linspace(theta_min, theta_max, angular_bin_count + 1)
            for index in range(len(edges) - 1):
                lo = edges[index]
                hi = edges[index + 1]
                local = band_mask & (arrays["theta"] >= lo) & (
                    (arrays["theta"] <= hi) if index == len(edges) - 2 else (arrays["theta"] < hi)
                )
                if not local.any():
                    continue
                angular = summarize(band_label, sample_group, x_plane, arrays, local)
                angular.update(
                    {
                        "surface": surface if x_plane is not None else "",
                        "rMinOverR": r_min_over_r,
                        "rMaxOverR": r_max_over_r,
                        "angularBin": index + 1,
                        "angularBinCount": angular_bin_count,
                        "thetaBinMinDeg": float(lo),
                        "thetaBinMaxDeg": float(hi),
                    }
                )
                angular_rows.append(angular)
    return band_rows, angular_rows, surface_rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--summary-name", default="openprop_internal_passage_probe_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--operating-point-name", default="")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--omega-rad-s", type=float, default=13.1930400151272)
    parser.add_argument("--rotating-zone", default="rotating_fluid-solid")
    parser.add_argument("--plane-x", type=float, action="append", default=None)
    parser.add_argument("--angular-bin-count", type=int, default=12)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    plane_x = args.plane_x if args.plane_x else [-0.04, 0.0, 0.04]
    summary_path = run_dir / args.summary_name
    band_csv = run_dir / "openprop_internal_passage_probe_band_rows.csv"
    angular_csv = run_dir / "openprop_internal_passage_probe_angular_rows.csv"
    surface_csv = run_dir / "openprop_internal_passage_probe_surface_rows.csv"
    summary = {
        "success": False,
        "runDir": str(run_dir),
        "sourceMode": "case_data_restart",
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "productVersion": args.product_version,
        "operatingPointName": args.operating_point_name,
        "processorCount": args.processor_count,
        "diameterM": args.diameter_m,
        "omegaRadS": args.omega_rad_s,
        "rotatingZone": args.rotating_zone,
        "planeXM": plane_x,
        "angularBinCount": args.angular_bin_count,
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
        record(summary, "mesh_check_after_read_case_data", lambda: session.settings.mesh.check())
        available = set(get_surfaces(session))
        summary["initialSurfaceCount"] = len(available)
        radius_m = 0.5 * args.diameter_m
        created = []
        for index, x_value in enumerate(plane_x, start=1):
            name = f"internal_passage_x{index:02d}"
            state = record(
                summary,
                f"create_internal_passage_surface_{index}",
                lambda name=name, x_value=x_value, radius_m=radius_m: create_plane_surface(
                    session,
                    name,
                    x_value,
                    radius_m,
                ),
                fatal=True,
            )
            for surface in state.get("surfaces") or [name]:
                created.append({"surface": surface, "xPlaneM": x_value, "state": state})
        summary["createdSurfaces"] = created
        surfaces = [row["surface"] for row in created]
        try:
            field_data = query_surface_fields(session, surfaces)
            summary["steps"].append(compact_field_data_step(field_data))
        except Exception as exc:
            row = {
                "name": "query_internal_passage_surface_fields",
                "ok": False,
                "error": repr(exc),
            }
            summary["steps"].append(row)
            summary["errors"].append(row)
            raise
        surface_arrays = []
        for row in created:
            surface = row["surface"]
            item = field_data.get(surface)
            if not item:
                continue
            surface_arrays.append(
                {
                    "surface": surface,
                    "xPlaneM": row["xPlaneM"],
                    "arrays": flatten_surface_arrays(surface, item, args.omega_rad_s),
                }
            )
        summary["surfaceArrayDiagnostics"] = array_diagnostics(surface_arrays, args.diameter_m)
        if not surface_arrays:
            raise RuntimeError("No internal passage plane field data was collected.")
        band_rows, angular_rows, surface_rows = build_rows(
            surface_arrays,
            args.diameter_m,
            args.angular_bin_count,
        )
        summary["bandRows"] = band_rows
        summary["angularRows"] = angular_rows
        summary["surfaceRows"] = surface_rows
        preferred = next(
            (
                row
                for row in band_rows
                if row.get("sampleGroup") == "internal_passage_planes_aggregate"
                and row.get("label") == "blade_50_to_90R"
            ),
            None,
        )
        summary["preferredBand"] = preferred
        low_beta_candidates = [
            row
            for row in angular_rows
            if row.get("sampleGroup") == "internal_passage_planes_aggregate"
            and row.get("label") == "blade_50_to_90R"
        ]
        summary["lowestBetaAggregateBin"] = (
            min(low_beta_candidates, key=lambda row: row.get("relativeFlowAngleBetaDeg"))
            if low_beta_candidates
            else None
        )
        summary["success"] = True
        write_csv(band_csv, band_rows)
        write_csv(angular_csv, angular_rows)
        write_csv(surface_csv, surface_rows)
        summary["files"] = {
            "bandCsv": str(band_csv),
            "angularCsv": str(angular_csv),
            "surfaceCsv": str(surface_csv),
        }
    except Exception as exc:
        summary["errors"].append({"step": "main", "error": repr(exc)})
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
