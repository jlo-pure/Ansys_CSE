import argparse
import csv
import json
import math
import os
from pathlib import Path


DEFAULT_PROP_WALLS = [
    "rotating_fluid-solid:1",
    "rotating_fluid-solid:1:010",
    "rotating_fluid-solid:1:012",
    "rotating_fluid-solid:1:013",
    "rotating_fluid-solid:1:016",
    "rotating_fluid-solid:1:018",
    "rotating_fluid-solid:1:019",
    "rotating_fluid-solid:1:020",
    "rotating_fluid-solid:1:024",
]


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


def get_surfaces(session):
    return list(session.fields.field_info.get_surfaces_info().keys())


def query_wall_fields(session, surfaces, summary):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
    )

    surface_rows = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=surfaces,
        )
    )
    scalar_fields = [
        "pressure",
        "y-plus",
        "cell-wall-distance",
        "velocity-magnitude",
        "cell-volume",
        "orthogonal-quality",
    ]
    scalar_rows = {}
    field_errors = []
    for field in scalar_fields:
        try:
            scalar_rows[field] = session.fields.field_data.get_field_data(
                ScalarFieldDataRequest(
                    field_name=field,
                    surfaces=surfaces,
                    node_value=False,
                    boundary_value=True,
                )
            )
        except Exception as exc:
            field_errors.append({"field": field, "error": repr(exc)})
    if "pressure" not in scalar_rows:
        raise RuntimeError("Pressure field is required for wall-lobe probing.")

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
        n = min(len(centroids), len(normals))
        scalars = {}
        for field, rows in scalar_rows.items():
            values = np.asarray(field_data_value(rows, surface), dtype=float).reshape((-1,))
            n = min(n, len(values))
            scalars[field] = values
        if n <= 0:
            continue
        result[surface] = {
            "centroids": centroids[:n],
            "normals": normals[:n],
            "areas": np.linalg.norm(normals[:n], axis=1),
            "scalars": {field: values[:n] for field, values in scalars.items()},
        }
    summary["fieldErrors"] = field_errors
    summary["fieldDataInfo"] = {
        "surfaceCount": len(result),
        "surfaces": sorted(result),
        "fields": sorted(scalar_rows),
        "fieldErrors": field_errors,
        "faceCounts": {surface: int(len(item.get("areas", []))) for surface, item in result.items()},
    }
    return result


def flatten_surface_arrays(surface_name, item):
    import numpy as np

    centroids = item["centroids"]
    normals = item["normals"]
    areas = item["areas"]
    y = centroids[:, 1]
    z = centroids[:, 2]
    radius = np.sqrt(y**2 + z**2)
    radius_safe = np.where(radius > 1.0e-12, radius, 1.0)
    e_theta = np.column_stack((np.zeros_like(radius), -z / radius_safe, y / radius_safe))
    normal_unit = normals / np.where(areas > 1.0e-30, areas, 1.0)[:, None]
    n_theta = np.sum(normal_unit * e_theta, axis=1)
    pressure = item["scalars"]["pressure"]
    pressure_moment_x = pressure * np.cross(centroids, normals)[:, 0]
    return {
        "surface": surface_name,
        "areas": areas,
        "radius": radius,
        "theta": adjusted_theta_degrees(y, z),
        "nTheta": n_theta,
        "pressureMomentX": pressure_moment_x,
        "scalars": item["scalars"],
    }


def combine_arrays(arrays_list):
    import numpy as np

    combined = {}
    for key in ("areas", "radius", "theta", "nTheta", "pressureMomentX"):
        combined[key] = np.concatenate([arrays[key] for arrays in arrays_list])
    combined["surface"] = np.concatenate(
        [np.asarray([arrays["surface"]] * len(arrays["areas"]), dtype=object) for arrays in arrays_list]
    )
    fields = sorted({field for arrays in arrays_list for field in arrays["scalars"]})
    combined["scalars"] = {}
    for field in fields:
        parts = []
        for arrays in arrays_list:
            if field in arrays["scalars"]:
                parts.append(arrays["scalars"][field])
            else:
                parts.append(np.full(len(arrays["areas"]), np.nan))
        combined["scalars"][field] = np.concatenate(parts)
    return combined


def side_mask(arrays, side, threshold):
    import numpy as np

    if side == "all_wall":
        return np.ones_like(arrays["areas"], dtype=bool)
    if side == "negative_nTheta":
        return arrays["nTheta"] <= -threshold
    if side == "positive_nTheta":
        return arrays["nTheta"] >= threshold
    if side == "neutral_nTheta":
        return np.abs(arrays["nTheta"]) < threshold
    raise ValueError(side)


def summarize(label, sample_group, arrays, mask, side_threshold):
    import numpy as np

    areas = arrays["areas"][mask]
    area = float(np.sum(areas))
    scalars = {key: value[mask] for key, value in arrays["scalars"].items()}

    def scalar_row(field, prefix):
        values = scalars.get(field)
        if values is None:
            return {
                f"{prefix}AreaWeighted": None,
                f"{prefix}Min": None,
                f"{prefix}P05": None,
                f"{prefix}P95": None,
                f"{prefix}Max": None,
            }
        return {
            f"{prefix}AreaWeighted": weighted_mean(values, areas),
            f"{prefix}Min": min_value(values),
            f"{prefix}P05": percentile(values, 5),
            f"{prefix}P95": percentile(values, 95),
            f"{prefix}Max": max_value(values),
        }

    row = {
        "sampleGroup": sample_group,
        "label": label,
        "sideThreshold": side_threshold,
        "faceCount": int(np.sum(mask)),
        "areaM2": area,
        "radiusAreaWeightedM": weighted_mean(arrays["radius"][mask], areas),
        "thetaMinDeg": min_value(arrays["theta"][mask]),
        "thetaMaxDeg": max_value(arrays["theta"][mask]),
        "thetaAreaWeightedDeg": weighted_mean(arrays["theta"][mask], areas),
        "normalThetaAreaWeighted": weighted_mean(arrays["nTheta"][mask], areas),
        "normalThetaAbsAreaWeighted": weighted_mean(np.abs(arrays["nTheta"][mask]), areas),
        "pressureMomentXNm": float(np.sum(arrays["pressureMomentX"][mask])),
        "absPressureMomentXNm": float(abs(np.sum(arrays["pressureMomentX"][mask]))),
        "pressureMomentAbsFaceSumNm": float(np.sum(np.abs(arrays["pressureMomentX"][mask]))),
        "axialPressureForceN": float(np.sum(scalars["pressure"] * arrays["areas"][mask])),
    }
    row.update(scalar_row("pressure", "pressurePa"))
    row.update(scalar_row("y-plus", "yPlus"))
    row.update(scalar_row("cell-wall-distance", "wallDistanceM"))
    row.update(scalar_row("velocity-magnitude", "wallVelocityMagnitudeMps"))
    row.update(scalar_row("cell-volume", "cellVolumeM3"))
    row.update(scalar_row("orthogonal-quality", "orthogonalQuality"))
    return row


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


def build_rows(surface_arrays, diameter_m, angular_bin_count, side_threshold):
    import numpy as np

    radius_m = 0.5 * diameter_m
    bands = (
        ("blade_50_to_80R", 0.50, 0.80),
        ("blade_80_to_90R", 0.80, 0.90),
        ("blade_50_to_90R", 0.50, 0.90),
    )
    sides = ("all_wall", "negative_nTheta", "positive_nTheta", "neutral_nTheta")
    combined = combine_arrays([row["arrays"] for row in surface_arrays])
    band_rows = []
    angular_rows = []
    surface_rows = []
    pair_rows = []

    for band_label, r_min_over_r, r_max_over_r in bands:
        band_mask = (combined["radius"] >= r_min_over_r * radius_m) & (
            combined["radius"] <= r_max_over_r * radius_m
        )
        if not band_mask.any():
            continue
        for side in sides:
            mask = band_mask & side_mask(combined, side, side_threshold)
            if not mask.any():
                continue
            row = summarize(band_label, side, combined, mask, side_threshold)
            row.update({"rMinOverR": r_min_over_r, "rMaxOverR": r_max_over_r})
            band_rows.append(row)

        theta = combined["theta"][band_mask]
        edges = np.linspace(float(np.min(theta)), float(np.max(theta)), angular_bin_count + 1)
        for index in range(len(edges) - 1):
            lo = edges[index]
            hi = edges[index + 1]
            theta_mask = band_mask & (combined["theta"] >= lo) & (
                (combined["theta"] <= hi) if index == len(edges) - 2 else (combined["theta"] < hi)
            )
            if not theta_mask.any():
                continue
            side_rows = {}
            for side in sides:
                mask = theta_mask & side_mask(combined, side, side_threshold)
                if not mask.any():
                    continue
                row = summarize(band_label, side, combined, mask, side_threshold)
                row.update(
                    {
                        "rMinOverR": r_min_over_r,
                        "rMaxOverR": r_max_over_r,
                        "angularBin": index + 1,
                        "angularBinCount": angular_bin_count,
                        "thetaBinMinDeg": float(lo),
                        "thetaBinMaxDeg": float(hi),
                    }
                )
                angular_rows.append(row)
                side_rows[side] = row
            neg = side_rows.get("negative_nTheta")
            pos = side_rows.get("positive_nTheta")
            if neg and pos:
                neg_p = neg.get("pressurePaAreaWeighted")
                pos_p = pos.get("pressurePaAreaWeighted")
                if neg_p is not None and pos_p is not None:
                    if neg_p >= pos_p:
                        high_side, low_side = "negative_nTheta", "positive_nTheta"
                        high_p, low_p = neg_p, pos_p
                    else:
                        high_side, low_side = "positive_nTheta", "negative_nTheta"
                        high_p, low_p = pos_p, neg_p
                    pair_rows.append(
                        {
                            "label": band_label,
                            "rMinOverR": r_min_over_r,
                            "rMaxOverR": r_max_over_r,
                            "angularBin": index + 1,
                            "angularBinCount": angular_bin_count,
                            "thetaBinMinDeg": float(lo),
                            "thetaBinMaxDeg": float(hi),
                            "thetaAreaWeightedDeg": side_rows["all_wall"].get("thetaAreaWeightedDeg"),
                            "highPressureSide": high_side,
                            "lowPressureSide": low_side,
                            "highMinusLowPressurePa": high_p - low_p,
                            "negativePressurePa": neg_p,
                            "positivePressurePa": pos_p,
                            "negativeYPlusAreaWeighted": neg.get("yPlusAreaWeighted"),
                            "positiveYPlusAreaWeighted": pos.get("yPlusAreaWeighted"),
                            "negativeOrthogonalQualityMin": neg.get("orthogonalQualityMin"),
                            "positiveOrthogonalQualityMin": pos.get("orthogonalQualityMin"),
                            "negativeCellVolumeMinM3": neg.get("cellVolumeM3Min"),
                            "positiveCellVolumeMinM3": pos.get("cellVolumeM3Min"),
                            "allPressureMomentXNm": side_rows["all_wall"].get("pressureMomentXNm"),
                            "negativePressureMomentXNm": neg.get("pressureMomentXNm"),
                            "positivePressureMomentXNm": pos.get("pressureMomentXNm"),
                            "classifiedAreaM2": (neg.get("areaM2") or 0.0) + (pos.get("areaM2") or 0.0),
                            "allAreaM2": side_rows["all_wall"].get("areaM2"),
                        }
                    )

    for row in surface_arrays:
        arrays = row["arrays"]
        for band_label, r_min_over_r, r_max_over_r in bands:
            mask = (arrays["radius"] >= r_min_over_r * radius_m) & (
                arrays["radius"] <= r_max_over_r * radius_m
            )
            if not mask.any():
                continue
            out = summarize(band_label, "surface_wall", arrays, mask, side_threshold)
            out.update(
                {
                    "surface": row["surface"],
                    "rMinOverR": r_min_over_r,
                    "rMaxOverR": r_max_over_r,
                }
            )
            surface_rows.append(out)

    return band_rows, angular_rows, pair_rows, surface_rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--summary-name", default="openprop_wall_lobe_probe_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--side-threshold", type=float, default=0.1)
    parser.add_argument("--angular-bin-count", type=int, default=12)
    parser.add_argument("--prop-wall", action="append", default=None)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    prop_walls = args.prop_wall if args.prop_wall else DEFAULT_PROP_WALLS
    summary_path = run_dir / args.summary_name
    band_csv = run_dir / "openprop_wall_lobe_probe_band_rows.csv"
    angular_csv = run_dir / "openprop_wall_lobe_probe_angular_rows.csv"
    pair_csv = run_dir / "openprop_wall_lobe_probe_side_pair_rows.csv"
    surface_csv = run_dir / "openprop_wall_lobe_probe_surface_rows.csv"
    summary = {
        "success": False,
        "runDir": str(run_dir),
        "sourceMode": "case_data_restart",
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "diameterM": args.diameter_m,
        "propWallsRequested": prop_walls,
        "sideThreshold": args.side_threshold,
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
        missing = [surface for surface in prop_walls if surface not in available]
        if missing:
            summary["warnings"].append(
                {
                    "step": "prop_wall_subset",
                    "missingRequestedPropWalls": missing,
                }
            )
            prop_walls = [surface for surface in prop_walls if surface in available]
        if not prop_walls:
            raise RuntimeError(f"No requested prop wall surfaces were found. Missing: {missing}")
        summary["propWallsUsed"] = prop_walls
        summary["missingRequestedPropWalls"] = missing
        summary["initialSurfaceCount"] = len(available)
        field_data = query_wall_fields(session, prop_walls, summary)
        surface_arrays = []
        for surface, item in field_data.items():
            surface_arrays.append({"surface": surface, "arrays": flatten_surface_arrays(surface, item)})
        if not surface_arrays:
            raise RuntimeError("No wall-lobe field data was collected.")
        band_rows, angular_rows, pair_rows, surface_rows = build_rows(
            surface_arrays,
            args.diameter_m,
            args.angular_bin_count,
            args.side_threshold,
        )
        summary["bandRows"] = band_rows
        summary["angularRows"] = angular_rows
        summary["sidePairRows"] = pair_rows
        summary["surfaceRows"] = surface_rows
        summary["preferredBand"] = next(
            (
                row
                for row in band_rows
                if row.get("sampleGroup") == "all_wall" and row.get("label") == "blade_50_to_90R"
            ),
            None,
        )
        summary["preferredSidePairBand"] = next(
            (
                row
                for row in pair_rows
                if row.get("label") == "blade_50_to_90R"
                and row.get("angularBin") == 0
            ),
            None,
        )
        summary["highestPressureDeltaBin"] = max(
            [row for row in pair_rows if row.get("label") == "blade_50_to_90R"],
            key=lambda row: row.get("highMinusLowPressurePa") or -1.0e99,
            default=None,
        )
        summary["highestAbsMomentBin"] = max(
            [row for row in pair_rows if row.get("label") == "blade_50_to_90R"],
            key=lambda row: abs(row.get("allPressureMomentXNm") or 0.0),
            default=None,
        )
        summary["success"] = True
        write_csv(band_csv, band_rows)
        write_csv(angular_csv, angular_rows)
        write_csv(pair_csv, pair_rows)
        write_csv(surface_csv, surface_rows)
        summary["files"] = {
            "bandCsv": str(band_csv),
            "angularCsv": str(angular_csv),
            "sidePairCsv": str(pair_csv),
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
