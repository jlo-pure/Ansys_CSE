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


def read_json(path):
    if not path:
        return None
    item = Path(path)
    if not item.exists():
        return None
    return json.loads(item.read_text(encoding="utf-8"))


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


def finite(values):
    import numpy as np

    arr = np.asarray(values, dtype=float).reshape((-1,))
    return arr[np.isfinite(arr)]


def stat_row(values):
    import numpy as np

    arr = finite(values)
    if arr.size == 0:
        return {"min": None, "max": None, "mean": None, "p05": None, "p50": None, "p95": None}
    return {
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "mean": float(np.mean(arr)),
        "p05": float(np.percentile(arr, 5)),
        "p50": float(np.percentile(arr, 50)),
        "p95": float(np.percentile(arr, 95)),
    }


def weighted_mean(values, weights):
    import numpy as np

    values = np.asarray(values, dtype=float).reshape((-1,))
    weights = np.asarray(weights, dtype=float).reshape((-1,))
    n = min(len(values), len(weights))
    values = values[:n]
    weights = weights[:n]
    mask = np.isfinite(values) & np.isfinite(weights)
    total = float(np.sum(weights[mask])) if mask.any() else 0.0
    if total == 0.0:
        return None
    return float(np.average(values[mask], weights=weights[mask]))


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


def build_surface_plan(boundary_map):
    rows = []

    def add(role, name):
        if not name:
            return
        if isinstance(name, list):
            for item in name:
                add(role, item)
            return
        rows.append({"role": role, "surface": str(name)})

    add("inlet", boundary_map.get("inlet"))
    add("outlet", boundary_map.get("outlet"))
    add("farfield", boundary_map.get("farfieldZones") or boundary_map.get("farfield"))
    add("stationaryInterface", boundary_map.get("stationaryInterface"))
    add("rotatingInterface", boundary_map.get("rotatingInterface"))
    add("propWall", boundary_map.get("propWalls"))

    seen = set()
    unique = []
    for row in rows:
        key = (row["role"], row["surface"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
    return unique


def reduction_metric(session, surface):
    row = {"areaReductionM2": None, "centroidReduction": None}
    try:
        row["areaReductionM2"] = float(session.fields.reduction.area(locations=[surface]))
    except Exception as exc:
        row["areaReductionError"] = repr(exc)
    try:
        centroid = session.fields.reduction.centroid(locations=[surface])
        row["centroidReduction"] = [float(value) for value in centroid]
    except Exception as exc:
        row["centroidReductionError"] = repr(exc)
    return row


def query_surface_fields(session, surface_rows, rho):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import (
        ScalarFieldDataRequest,
        SurfaceDataType,
        SurfaceFieldDataRequest,
        VectorFieldDataRequest,
    )

    surfaces = [row["surface"] for row in surface_rows]
    surface_data = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=surfaces,
        )
    )
    velocity_rows = session.fields.field_data.get_field_data(
        VectorFieldDataRequest(field_name="velocity", surfaces=surfaces)
    )
    pressure_rows = session.fields.field_data.get_field_data(
        ScalarFieldDataRequest(
            field_name="pressure",
            surfaces=surfaces,
            node_value=False,
            boundary_value=True,
        )
    )

    rows = []
    for surface_row in surface_rows:
        surface = surface_row["surface"]
        reduction = reduction_metric(session, surface)
        srow = field_data_value(surface_data, surface)
        centroids = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"),
            dtype=float,
        ).reshape((-1, 3))
        normals = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"),
            dtype=float,
        ).reshape((-1, 3))
        velocity = np.asarray(field_data_value(velocity_rows, surface), dtype=float).reshape((-1, 3))
        pressure = get_field_array(pressure_rows, surface)
        n = min(len(centroids), len(normals), len(velocity), len(pressure))
        if n <= 0:
            continue
        centroids = centroids[:n]
        normals = normals[:n]
        velocity = velocity[:n]
        pressure = pressure[:n]
        areas = np.linalg.norm(normals, axis=1)
        normal_velocity_integral = np.sum(np.einsum("ij,ij->i", velocity, normals))
        mass_flow = rho * normal_velocity_integral
        p_stats = stat_row(pressure)
        centroid = [
            weighted_mean(centroids[:, axis], areas)
            for axis in range(3)
        ]
        rows.append(
            {
                "role": surface_row["role"],
                "surface": surface,
                "faceCount": int(n),
                "areaFieldDataM2": float(np.sum(areas)),
                "areaReductionM2": reduction.get("areaReductionM2"),
                "centroidX": centroid[0],
                "centroidY": centroid[1],
                "centroidZ": centroid[2],
                "centroidReductionX": (
                    reduction.get("centroidReduction") or [None, None, None]
                )[0],
                "centroidReductionY": (
                    reduction.get("centroidReduction") or [None, None, None]
                )[1],
                "centroidReductionZ": (
                    reduction.get("centroidReduction") or [None, None, None]
                )[2],
                "pressureAreaWeightedPa": weighted_mean(pressure, areas),
                "pressureMinPa": p_stats["min"],
                "pressureP05Pa": p_stats["p05"],
                "pressureP50Pa": p_stats["p50"],
                "pressureP95Pa": p_stats["p95"],
                "pressureMaxPa": p_stats["max"],
                "velocityXAreaWeightedMps": weighted_mean(velocity[:, 0], areas),
                "velocityYAreaWeightedMps": weighted_mean(velocity[:, 1], areas),
                "velocityZAreaWeightedMps": weighted_mean(velocity[:, 2], areas),
                "normalVelocityIntegralM3S": float(normal_velocity_integral),
                "massFlowKgS": float(mass_flow),
                "notes": "field-data pressure uses face-normal magnitudes as weights; reduction area is authoritative for area",
            }
        )
    return rows


def write_csv(path, rows):
    if not rows:
        Path(path).write_text("", encoding="ascii")
        return
    fields = list(rows[0].keys())
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def safe_get(mapping, *keys):
    value = mapping
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--source-summary", default="")
    parser.add_argument("--summary-name", default="openprop_pressure_frame_audit_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=5)
    parser.add_argument("--rho", type=float, default=998.2)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--omega-rad-s", type=float, default=159.174028)
    parser.add_argument("--inlet-velocity-ms", type=float, default=12.96358)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    summary_path = run_dir / args.summary_name
    surface_csv = run_dir / "openprop_pressure_frame_surface_rows.csv"
    source_summary = read_json(args.source_summary)
    boundary_map = (source_summary or {}).get("boundaryZoneMap") or {}
    surface_plan = build_surface_plan(boundary_map)

    n_rev_s = args.omega_rad_s / (2.0 * math.pi)
    dynamic_pressure = 0.5 * args.rho * args.inlet_velocity_ms**2
    tip_speed = abs(args.omega_rad_s) * args.diameter_m / 2.0
    tip_dynamic_pressure = 0.5 * args.rho * tip_speed**2
    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "sourceSummaryPath": str(args.source_summary) if args.source_summary else None,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "rho": args.rho,
        "diameterM": args.diameter_m,
        "omegaRadS": args.omega_rad_s,
        "nRevS": n_rev_s,
        "inletVelocityMS": args.inlet_velocity_ms,
        "advanceRatio": args.inlet_velocity_ms / (n_rev_s * args.diameter_m) if n_rev_s else None,
        "dynamicPressurePa": dynamic_pressure,
        "tipSpeedMps": tip_speed,
        "tipDynamicPressurePa": tip_dynamic_pressure,
        "boundaryZoneMap": boundary_map,
        "surfacePlan": surface_plan,
        "sourceCoefficients": (source_summary or {}).get("forceMomentCoefficients"),
        "sourceReports": (source_summary or {}).get("reports"),
        "sourceMonitorSamples": (source_summary or {}).get("monitorSamples"),
        "steps": [],
        "warnings": [],
        "errors": [],
    }
    session = None
    try:
        if not case_data.exists():
            raise FileNotFoundError(str(case_data))
        if not surface_plan:
            raise RuntimeError("No boundary surfaces were found in the source summary boundaryZoneMap.")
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
        missing = [row for row in surface_plan if row["surface"] not in available]
        summary["missingSurfacePlanRows"] = missing
        if missing:
            raise RuntimeError(f"Mapped surfaces are missing from Fluent case: {missing}")

        setup = session.settings.setup
        summary["solverState"] = record(summary, "read_solver_state", lambda: setup.general.solver.get_state())
        summary["operatingConditions"] = record(
            summary,
            "read_operating_conditions",
            lambda: setup.general.operating_conditions.get_state(),
        )
        summary["solutionMethods"] = record(
            summary,
            "read_solution_methods",
            lambda: session.settings.solution.methods.get_state(),
        )
        summary["boundaryConditionsSubset"] = record(
            summary,
            "read_boundary_conditions_state",
            lambda: setup.boundary_conditions.get_state(),
        )
        summary["rotatingFrameState"] = record(
            summary,
            "read_rotating_frame_state",
            lambda: setup.cell_zone_conditions.fluid["rotating_fluid-solid"].reference_frame.get_state(),
        )
        summary["stationaryFrameState"] = record(
            summary,
            "read_stationary_frame_state",
            lambda: setup.cell_zone_conditions.fluid["stationary_fluid-solid"].reference_frame.get_state(),
        )
        summary["fluidZonesState"] = record(
            summary,
            "read_fluid_zone_state",
            lambda: setup.cell_zone_conditions.get_state(),
        )
        summary["surfaceRows"] = record(
            summary,
            "query_boundary_surface_fields",
            lambda: query_surface_fields(session, surface_plan, args.rho),
            fatal=True,
        )
        prop_walls = boundary_map.get("propWalls") or []
        if prop_walls:
            reductions = {}
            reductions["force"] = record(
                summary,
                "reduction_force_prop_walls",
                lambda: session.fields.reduction.force(locations=prop_walls),
            )
            reductions["pressureForce"] = record(
                summary,
                "reduction_pressure_force_prop_walls",
                lambda: session.fields.reduction.pressure_force(locations=prop_walls),
            )
            reductions["viscousForce"] = record(
                summary,
                "reduction_viscous_force_prop_walls",
                lambda: session.fields.reduction.viscous_force(locations=prop_walls),
            )
            reductions["massFlowInlet"] = record(
                summary,
                "reduction_mass_flow_inlet",
                lambda: session.fields.reduction.mass_flow_integral(expression="1", locations=[boundary_map["inlet"]]),
            )
            reductions["massFlowOutlet"] = record(
                summary,
                "reduction_mass_flow_outlet",
                lambda: session.fields.reduction.mass_flow_integral(expression="1", locations=[boundary_map["outlet"]]),
            )
            summary["reductions"] = reductions

        # Keep the health checks explicit and conservative; this audit is a gate, not a fix.
        operating_pressure = safe_get(summary, "operatingConditions", "operating_pressure")
        mrf_omega = safe_get(summary, "rotatingFrameState", "mrf_omega", "value")
        frame_motion = safe_get(summary, "rotatingFrameState", "frame_motion")
        solver_velocity = safe_get(summary, "solverState", "velocity_formulation")
        source_coeffs = summary.get("sourceCoefficients") or {}
        eta = source_coeffs.get("absEta0")
        kt = source_coeffs.get("absKTFromFx")
        summary["auditChecks"] = {
            "operatingPressurePa": operating_pressure,
            "operatingPressureLooksDefaultPa": abs(float(operating_pressure or 0.0) - 101325.0) < 1.0,
            "rotatingFrameMotionEnabled": bool(frame_motion),
            "rotatingFrameOmegaMatchesRequest": abs(float(mrf_omega or 0.0) - args.omega_rad_s) < 1.0e-6,
            "solverVelocityFormulation": solver_velocity,
            "absEta0PhysicallyImpossible": eta is not None and float(eta) > 1.0,
            "absKT": kt,
        }
        write_csv(surface_csv, summary["surfaceRows"])
        summary["files"] = {"surfaceCsv": str(surface_csv)}
        summary["success"] = True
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
