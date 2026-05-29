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


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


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


def safe_float(value, default=None):
    try:
        if value is None or value == "":
            return default
        if isinstance(value, (list, tuple)) and len(value) == 1:
            return float(value[0])
        return float(value)
    except Exception:
        return default


def safe_ratio(numerator, denominator):
    numerator = safe_float(numerator)
    denominator = safe_float(denominator)
    if numerator is None or denominator in (None, 0.0):
        return None
    return numerator / denominator


def vector_or_none(value):
    if value is None:
        return None
    try:
        return [float(item) for item in value]
    except Exception:
        return None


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


def min_value(values):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    values = values[np.isfinite(values)]
    return float(np.min(values)) if values.size else None


def max_value(values):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    values = values[np.isfinite(values)]
    return float(np.max(values)) if values.size else None


def percentile(values, pct):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    values = values[np.isfinite(values)]
    return float(np.percentile(values, pct)) if values.size else None


def adjusted_theta_degrees(y_values, z_values):
    import numpy as np

    theta = np.degrees(np.arctan2(z_values, y_values))
    finite = np.isfinite(theta)
    if finite.any() and float(np.nanmax(theta[finite]) - np.nanmin(theta[finite])) > 180.0:
        theta = np.where(theta < 0.0, theta + 360.0, theta)
    return theta


def get_surfaces(session):
    return list(session.fields.field_info.get_surfaces_info().keys())


def reduction_area(session, surface):
    return safe_float(session.fields.reduction.area(locations=[surface]))


def reduction_centroid(session, surface):
    return vector_or_none(session.fields.reduction.centroid(locations=[surface]))


def surface_role(surface):
    if surface.endswith("-non-overlapping"):
        return "non_overlap"
    if surface.startswith("rotating_fluid"):
        return "rotating_interface" if surface.endswith(":021") or surface.endswith(":022") or surface.endswith(":023") else "rotating"
    if surface.startswith("stationary_fluid"):
        return "stationary_interface" if surface.endswith(":007") or surface.endswith(":008") or surface.endswith(":009") else "stationary"
    return "unknown"


def mesh_interface_rows(mesh_interfaces):
    interfaces = ((mesh_interfaces or {}).get("interface") or {})
    rows = []
    for name, state in interfaces.items():
        zone1 = list(state.get("zone1") or [])
        zone2 = list(state.get("zone2") or [])
        rows.append(
            {
                "interface": name,
                "kind": "rotor_stator" if name.startswith("rotor_interface") else "sector_periodic",
                "matching": state.get("matching"),
                "zone1": zone1,
                "zone2": zone2,
            }
        )
    return rows


def target_surfaces(interface_rows, available_surfaces):
    targets = set()
    for row in interface_rows:
        for zone in list(row["zone1"]) + list(row["zone2"]):
            if zone in available_surfaces:
                targets.add(zone)
            non_overlap = f"{zone}-non-overlapping"
            if non_overlap in available_surfaces:
                targets.add(non_overlap)
    for surface in available_surfaces:
        if surface.endswith("-non-overlapping") and (
            surface.startswith("rotating_fluid") or surface.startswith("stationary_fluid")
        ):
            targets.add(surface)
    return sorted(targets)


def query_field_data(session, surfaces, summary):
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
            try:
                values = np.asarray(field_data_value(rows, surface), dtype=float).reshape((-1,))
                n = min(n, len(values))
                scalars[field] = values
            except Exception as exc:
                field_errors.append({"field": field, "surface": surface, "error": repr(exc)})
        if n <= 0:
            continue
        result[surface] = {
            "centroids": centroids[:n],
            "normals": normals[:n],
            "areas": np.linalg.norm(normals[:n], axis=1),
            "scalars": {field: values[:n] for field, values in scalars.items()},
        }
    summary["fieldDataInfo"] = {
        "surfaceCount": len(result),
        "surfaces": sorted(result),
        "fields": sorted(scalar_rows),
        "fieldErrors": field_errors,
        "faceCounts": {surface: int(len(item.get("areas", []))) for surface, item in result.items()},
    }
    return result


def summarize_field_surface(surface, item, diameter_m):
    import numpy as np

    radius_m = diameter_m / 2.0
    centroids = item["centroids"]
    normals = item["normals"]
    areas = item["areas"]
    y = centroids[:, 1]
    z = centroids[:, 2]
    radial = np.sqrt(y**2 + z**2)
    theta = adjusted_theta_degrees(y, z)
    out = {
        "surface": surface,
        "role": surface_role(surface),
        "isNonOverlap": surface.endswith("-non-overlapping"),
        "faceCount": int(len(areas)),
        "fieldAreaM2": float(np.sum(areas)),
        "radiusMinM": min_value(radial),
        "radiusMaxM": max_value(radial),
        "radiusAreaWeightedM": weighted_mean(radial, areas),
        "rMinOverR": safe_ratio(min_value(radial), radius_m),
        "rMaxOverR": safe_ratio(max_value(radial), radius_m),
        "rAreaWeightedOverR": safe_ratio(weighted_mean(radial, areas), radius_m),
        "thetaMinDeg": min_value(theta),
        "thetaMaxDeg": max_value(theta),
        "thetaAreaWeightedDeg": weighted_mean(theta, areas),
    }
    for field, values in item["scalars"].items():
        prefix = {
            "pressure": "pressurePa",
            "y-plus": "yPlus",
            "cell-wall-distance": "wallDistanceM",
            "velocity-magnitude": "velocityMagnitudeMps",
            "orthogonal-quality": "orthogonalQuality",
        }.get(field, field.replace("-", "_"))
        out[f"{prefix}AreaWeighted"] = weighted_mean(values, areas)
        out[f"{prefix}Min"] = min_value(values)
        out[f"{prefix}P05"] = percentile(values, 5)
        out[f"{prefix}P95"] = percentile(values, 95)
        out[f"{prefix}Max"] = max_value(values)
    band_mask = (radial >= 0.5 * radius_m) & (radial <= 0.9 * radius_m)
    if band_mask.any():
        band_areas = areas[band_mask]
        out["blade50To90RFaceCount"] = int(np.sum(band_mask))
        out["blade50To90RAreaM2"] = float(np.sum(band_areas))
        out["blade50To90RAreaSharePct"] = safe_ratio(float(np.sum(band_areas)) * 100.0, float(np.sum(areas)))
        out["blade50To90RThetaMinDeg"] = min_value(theta[band_mask])
        out["blade50To90RThetaMaxDeg"] = max_value(theta[band_mask])
        out["blade50To90RThetaAreaWeightedDeg"] = weighted_mean(theta[band_mask], band_areas)
        pressure = item["scalars"].get("pressure")
        if pressure is not None:
            out["blade50To90RPressurePaAreaWeighted"] = weighted_mean(pressure[band_mask], band_areas)
    else:
        out["blade50To90RFaceCount"] = 0
        out["blade50To90RAreaM2"] = 0.0
        out["blade50To90RAreaSharePct"] = 0.0
    return out


def angular_rows_for_surface(surface, item, diameter_m, bin_count):
    import numpy as np

    radius_m = diameter_m / 2.0
    centroids = item["centroids"]
    areas = item["areas"]
    radial = np.sqrt(centroids[:, 1] ** 2 + centroids[:, 2] ** 2)
    theta = adjusted_theta_degrees(centroids[:, 1], centroids[:, 2])
    pressure = item["scalars"].get("pressure")
    band_mask = (radial >= 0.5 * radius_m) & (radial <= 0.9 * radius_m)
    if not band_mask.any():
        return []
    theta_band = theta[band_mask]
    finite = np.isfinite(theta_band)
    if not finite.any():
        return []
    theta_min = float(np.min(theta_band[finite]))
    theta_max = float(np.max(theta_band[finite]))
    if abs(theta_max - theta_min) < 1.0e-9:
        return []
    rows = []
    edges = np.linspace(theta_min, theta_max, bin_count + 1)
    for index in range(bin_count):
        lo = edges[index]
        hi = edges[index + 1]
        if index == bin_count - 1:
            mask = band_mask & (theta >= lo) & (theta <= hi)
        else:
            mask = band_mask & (theta >= lo) & (theta < hi)
        if not mask.any():
            continue
        row = {
            "surface": surface,
            "role": surface_role(surface),
            "isNonOverlap": surface.endswith("-non-overlapping"),
            "label": "blade_50_to_90R",
            "angularBin": index + 1,
            "angularBinCount": bin_count,
            "thetaBinMinDeg": float(lo),
            "thetaBinMaxDeg": float(hi),
            "thetaAreaWeightedDeg": weighted_mean(theta[mask], areas[mask]),
            "faceCount": int(np.sum(mask)),
            "areaM2": float(np.sum(areas[mask])),
        }
        if pressure is not None:
            row["pressurePaAreaWeighted"] = weighted_mean(pressure[mask], areas[mask])
            row["pressurePaMin"] = min_value(pressure[mask])
            row["pressurePaMax"] = max_value(pressure[mask])
        rows.append(row)
    return rows


def enrich_surface_rows(session, surfaces, field_data, diameter_m):
    rows = []
    for surface in surfaces:
        reduction = {
            "surface": surface,
            "role": surface_role(surface),
            "isNonOverlap": surface.endswith("-non-overlapping"),
            "areaReductionM2": reduction_area(session, surface),
            "centroid": reduction_centroid(session, surface),
        }
        centroid = reduction.get("centroid")
        if centroid:
            reduction["centroidX"] = centroid[0]
            reduction["centroidY"] = centroid[1]
            reduction["centroidZ"] = centroid[2]
            reduction["centroidRadiusM"] = math.sqrt(centroid[1] ** 2 + centroid[2] ** 2)
            reduction["centroidROverR"] = safe_ratio(reduction["centroidRadiusM"], diameter_m / 2.0)
            reduction["centroidThetaDeg"] = (math.degrees(math.atan2(centroid[2], centroid[1])) + 360.0) % 360.0
        item = field_data.get(surface)
        if item:
            row = summarize_field_surface(surface, item, diameter_m)
            row.update(reduction)
            rows.append(row)
        else:
            rows.append(reduction)
    return rows


def find_surface_row(surface_rows, surface):
    for row in surface_rows:
        if row.get("surface") == surface:
            return row
    return {}


def pair_rows(interface_rows, surface_rows):
    rows = []
    for item in interface_rows:
        if item["kind"] != "rotor_stator":
            continue
        zones1 = item.get("zone1") or []
        zones2 = item.get("zone2") or []
        if not zones1 or not zones2:
            continue
        zone1 = zones1[0]
        zone2 = zones2[0]
        row1 = find_surface_row(surface_rows, zone1)
        row2 = find_surface_row(surface_rows, zone2)
        non1 = find_surface_row(surface_rows, f"{zone1}-non-overlapping")
        non2 = find_surface_row(surface_rows, f"{zone2}-non-overlapping")
        pressure1 = row1.get("pressurePaAreaWeighted")
        pressure2 = row2.get("pressurePaAreaWeighted")
        pressure_jump = None
        if pressure1 is not None and pressure2 is not None:
            pressure_jump = pressure1 - pressure2
        area1 = row1.get("areaReductionM2")
        area2 = row2.get("areaReductionM2")
        non_area1 = non1.get("areaReductionM2")
        non_area2 = non2.get("areaReductionM2")
        centroid_distance = None
        if row1.get("centroid") and row2.get("centroid"):
            centroid_distance = math.sqrt(
                sum((float(a) - float(b)) ** 2 for a, b in zip(row1["centroid"], row2["centroid"]))
            )
        rows.append(
            {
                "interface": item["interface"],
                "matching": item.get("matching"),
                "zone1": zone1,
                "zone2": zone2,
                "zone1Role": row1.get("role"),
                "zone2Role": row2.get("role"),
                "zone1AreaM2": area1,
                "zone2AreaM2": area2,
                "areaDeltaAbsM2": abs(area1 - area2) if area1 is not None and area2 is not None else None,
                "areaDeltaRelPct": safe_ratio(abs(area1 - area2) * 100.0, max(abs(area1 or 0.0), abs(area2 or 0.0))),
                "centroidDistanceM": centroid_distance,
                "zone1PressurePaAreaWeighted": pressure1,
                "zone2PressurePaAreaWeighted": pressure2,
                "zone1MinusZone2PressurePa": pressure_jump,
                "absPressureJumpPa": abs(pressure_jump) if pressure_jump is not None else None,
                "zone1NonOverlap": non1.get("surface"),
                "zone2NonOverlap": non2.get("surface"),
                "zone1NonOverlapAreaM2": non_area1,
                "zone2NonOverlapAreaM2": non_area2,
                "totalNonOverlapAreaM2": (non_area1 or 0.0) + (non_area2 or 0.0),
                "totalNonOverlapPctVsAverageInterfaceArea": safe_ratio(
                    ((non_area1 or 0.0) + (non_area2 or 0.0)) * 100.0,
                    ((area1 or 0.0) + (area2 or 0.0)) / 2.0,
                ),
                "zone1NonOverlapROverR": non1.get("rAreaWeightedOverR"),
                "zone2NonOverlapROverR": non2.get("rAreaWeightedOverR"),
                "zone1NonOverlapThetaDeg": non1.get("thetaAreaWeightedDeg"),
                "zone2NonOverlapThetaDeg": non2.get("thetaAreaWeightedDeg"),
                "zone1Blade50To90RAreaSharePct": row1.get("blade50To90RAreaSharePct"),
                "zone2Blade50To90RAreaSharePct": row2.get("blade50To90RAreaSharePct"),
                "zone1NonOverlapBlade50To90RAreaSharePct": non1.get("blade50To90RAreaSharePct"),
                "zone2NonOverlapBlade50To90RAreaSharePct": non2.get("blade50To90RAreaSharePct"),
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--summary-name", default="openprop_interface_overlap_probe_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--angular-bin-count", type=int, default=12)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    summary_path = run_dir / args.summary_name
    surface_csv = run_dir / "openprop_interface_overlap_probe_surface_rows.csv"
    pair_csv = run_dir / "openprop_interface_overlap_probe_pair_rows.csv"
    angular_csv = run_dir / "openprop_interface_overlap_probe_angular_rows.csv"
    interface_csv = run_dir / "openprop_interface_overlap_probe_interface_rows.csv"
    summary = {
        "success": False,
        "runDir": str(run_dir),
        "sourceMode": "case_data_restart_no_iterate",
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "diameterM": args.diameter_m,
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
        mesh_interfaces = record(
            summary,
            "query_mesh_interfaces",
            lambda: session.settings.setup.mesh_interfaces.get_state(),
            fatal=True,
        )
        interface_rows = mesh_interface_rows(mesh_interfaces)
        available = set(get_surfaces(session))
        targets = target_surfaces(interface_rows, available)
        if not targets:
            raise RuntimeError("No interface or non-overlap surfaces found.")
        summary["initialSurfaceCount"] = len(available)
        summary["targetSurfaces"] = targets
        summary["meshInterfaces"] = mesh_interfaces
        summary["interfaceRows"] = interface_rows
        field_data = query_field_data(session, targets, summary)
        surface_rows = enrich_surface_rows(session, targets, field_data, args.diameter_m)
        probe_pair_rows = pair_rows(interface_rows, surface_rows)
        angular_rows = []
        for surface, item in field_data.items():
            if surface.endswith("-non-overlapping") or surface_role(surface).endswith("_interface"):
                angular_rows.extend(angular_rows_for_surface(surface, item, args.diameter_m, args.angular_bin_count))

        summary["surfaceRows"] = surface_rows
        summary["pairRows"] = probe_pair_rows
        summary["angularRows"] = angular_rows
        rotor_pairs = [row for row in probe_pair_rows if row.get("interface", "").startswith("rotor_interface")]
        non_overlap_pairs = [row for row in rotor_pairs if (row.get("totalNonOverlapAreaM2") or 0.0) > 0.0]
        pressure_jumps = [abs(row.get("absPressureJumpPa") or 0.0) for row in rotor_pairs]
        non_overlap_50_90 = [
            row
            for row in surface_rows
            if row.get("isNonOverlap") and (row.get("blade50To90RAreaM2") or 0.0) > 0.0
        ]
        summary["diagnostics"] = {
            "interfaceProbePass": True,
            "solverIterationsRun": 0,
            "rotorStatorInterfacePairCount": len(rotor_pairs),
            "rotorStatorPairsWithNonOverlap": len(non_overlap_pairs),
            "nonOverlapSurfaceCount": len([row for row in surface_rows if row.get("isNonOverlap")]),
            "nonOverlapSurfacesWith50To90RArea": len(non_overlap_50_90),
            "maxAbsPressureJumpPa": max(pressure_jumps) if pressure_jumps else None,
            "maxTotalNonOverlapPctVsAverageInterfaceArea": max(
                [row.get("totalNonOverlapPctVsAverageInterfaceArea") or 0.0 for row in rotor_pairs] or [0.0]
            ),
            "leadingRisk": "rotor_stator_nonoverlap" if non_overlap_pairs else "pressure_jump_without_nonoverlap",
        }
        write_csv(interface_csv, interface_rows)
        write_csv(surface_csv, surface_rows)
        write_csv(pair_csv, probe_pair_rows)
        write_csv(angular_csv, angular_rows)
        summary["files"] = {
            "interfaceCsv": str(interface_csv),
            "surfaceCsv": str(surface_csv),
            "pairCsv": str(pair_csv),
            "angularCsv": str(angular_csv),
        }
        summary["success"] = True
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
