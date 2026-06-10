import argparse
import csv
import json
import os
import traceback
from pathlib import Path


def stringify(value, limit=8000):
    return str(value)[:limit]


def read_json(path):
    if not path:
        return {}
    item = Path(path)
    if not item.exists():
        return {}
    return json.loads(item.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, default=str), encoding="ascii")


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary.setdefault("steps", []).append({"name": name, "ok": True, "value": stringify(value)})
        return value
    except Exception as exc:
        row = {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        summary.setdefault("steps", []).append(row)
        if fatal:
            summary.setdefault("errors", []).append(row)
            raise
        summary.setdefault("warnings", []).append(row)
        return None


def vector_or_none(value):
    if value is None:
        return None
    try:
        return [float(x) for x in value]
    except Exception:
        return None


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def first_component(value):
    vector = vector_or_none(value)
    return vector[0] if vector else None


def ratio(num, den):
    num = as_float(num)
    den = as_float(den)
    if num is None or den in (None, 0.0):
        return None
    return num / den


def source_groups(source_summary):
    reports = source_summary.get("reports") or {}
    groups = {}
    prop_groups = reports.get("propWallGroupReports") or {}
    installed_groups = reports.get("installedWallGroupReports") or {}
    for name in ("prop_coefficient", "blade", "hub", "gearcase"):
        item = prop_groups.get(name) or installed_groups.get(name) or {}
        surfaces = item.get("surfaces") or []
        groups[name] = [str(surface) for surface in surfaces]
    return groups


def boundary_surfaces(source_summary):
    boundary = source_summary.get("boundaryZoneMap") or {}
    rows = []

    def add(role, value):
        if not value:
            return
        if isinstance(value, list):
            for item in value:
                add(role, item)
            return
        rows.append({"role": role, "surface": str(value)})

    add("inlet", boundary.get("inlet"))
    add("outlet", boundary.get("outlet"))
    add("farfield", boundary.get("farfieldZones") or boundary.get("farfield"))
    add("rotating_interface", boundary.get("rotatingInterface"))
    add("stationary_interface", boundary.get("stationaryInterface"))
    seen = set()
    unique = []
    for row in rows:
        key = (row["role"], row["surface"])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    return unique


def reduction_group(session, label, surfaces):
    result = {
        "label": label,
        "surfaces": surfaces,
        "surfaceCount": len(surfaces),
        "areaM2": None,
        "forceN": None,
        "pressureForceN": None,
        "viscousForceN": None,
    }
    if not surfaces:
        result["missing"] = True
        return result
    result["areaM2"] = record(result, "area", lambda: float(session.fields.reduction.area(locations=surfaces)))
    result["forceN"] = vector_or_none(record(result, "force", lambda: session.fields.reduction.force(locations=surfaces)))
    result["pressureForceN"] = vector_or_none(
        record(result, "pressure_force", lambda: session.fields.reduction.pressure_force(locations=surfaces))
    )
    result["viscousForceN"] = vector_or_none(
        record(result, "viscous_force", lambda: session.fields.reduction.viscous_force(locations=surfaces))
    )
    force_x = first_component(result["forceN"])
    pressure_x = first_component(result["pressureForceN"])
    result["forceXPerAreaPa"] = ratio(force_x, result["areaM2"])
    result["pressureForceXPerAreaPa"] = ratio(pressure_x, result["areaM2"])
    result["pressureFractionAbsFx"] = ratio(abs(pressure_x), abs(force_x)) if force_x is not None and pressure_x is not None else None
    return result


def field_data_value(field_rows, surface):
    if surface in field_rows:
        return field_rows[surface]
    for key, value in field_rows.items():
        if str(key) == str(surface):
            return value
    raise KeyError(surface)


def boundary_pressure_rows(session, rows):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import ScalarFieldDataRequest, SurfaceDataType, SurfaceFieldDataRequest

    out = []
    for row in rows:
        surface = row["surface"]
        try:
            pressure_rows = session.fields.field_data.get_field_data(
                ScalarFieldDataRequest(field_name="pressure", surfaces=[surface], node_value=False, boundary_value=True)
            )
            surface_rows = session.fields.field_data.get_field_data(
                SurfaceFieldDataRequest(data_types=[SurfaceDataType.FacesNormal], surfaces=[surface])
            )
            pressures = np.asarray(field_data_value(pressure_rows, surface), dtype=float).reshape((-1,))
            sdata = field_data_value(surface_rows, surface)
        except Exception as exc:
            out.append(
                {
                    "role": row["role"],
                    "surface": surface,
                    "ok": False,
                    "error": repr(exc),
                    "faceCount": 0,
                    "areaM2": 0.0,
                    "areaWeightedPressurePa": None,
                    "minPa": None,
                    "maxPa": None,
                    "p05Pa": None,
                    "p50Pa": None,
                    "p95Pa": None,
                }
            )
            continue
        normals = np.asarray(getattr(sdata, "face_normals", None), dtype=float).reshape((-1, 3))
        n = min(len(pressures), len(normals))
        pressures = pressures[:n]
        normals = normals[:n]
        areas = np.linalg.norm(normals, axis=1)
        finite = np.isfinite(pressures) & np.isfinite(areas)
        if not finite.any() or float(np.sum(areas[finite])) == 0.0:
            stats = {"areaWeightedPressurePa": None, "minPa": None, "maxPa": None, "p05Pa": None, "p50Pa": None, "p95Pa": None}
        else:
            p = pressures[finite]
            w = areas[finite]
            stats = {
                "areaWeightedPressurePa": float(np.average(p, weights=w)),
                "minPa": float(np.min(p)),
                "maxPa": float(np.max(p)),
                "p05Pa": float(np.percentile(p, 5)),
                "p50Pa": float(np.percentile(p, 50)),
                "p95Pa": float(np.percentile(p, 95)),
            }
        out.append(
            {
                "role": row["role"],
                "surface": surface,
                "ok": True,
                "error": "",
                "faceCount": int(n),
                "areaM2": float(np.sum(areas[:n])),
                **stats,
            }
        )
    return out


def write_boundary_csv(path, rows):
    fields = [
        "role",
        "surface",
        "ok",
        "error",
        "faceCount",
        "areaM2",
        "areaWeightedPressurePa",
        "minPa",
        "p05Pa",
        "p50Pa",
        "p95Pa",
        "maxPa",
    ]
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--source-summary", required=True)
    parser.add_argument("--summary-name", default="caeses44_pressure_reference_probe_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=8)
    parser.add_argument("--skip-boundary-field-data", action="store_true")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    summary_path = run_dir / args.summary_name
    boundary_csv = run_dir / "caeses44_pressure_reference_boundary_pressure.csv"
    source_summary = read_json(args.source_summary)
    case_data = Path(args.case_data)
    groups = source_groups(source_summary)
    boundary_plan = boundary_surfaces(source_summary)
    source_coeffs = source_summary.get("forceMomentCoefficients") or {}

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "sourceSummaryPath": str(args.source_summary),
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "surfaceGroups": groups,
        "boundaryPlan": boundary_plan,
        "sourceCoefficients": source_coeffs,
        "steps": [],
        "warnings": [],
        "errors": [],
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
        record(summary, "read_existing_case_data", lambda: session.settings.file.read_case_data(file_name=str(case_data)), fatal=True)
        setup = session.settings.setup
        summary["operatingConditions"] = record(
            summary, "read_operating_conditions", lambda: setup.general.operating_conditions.get_state()
        )
        summary["solverState"] = record(summary, "read_solver_state", lambda: setup.general.solver.get_state())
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
        reductions = {}
        for label, surfaces in groups.items():
            reductions[label] = reduction_group(session, label, surfaces)
        summary["reductions"] = reductions
        summary["massFlow"] = {
            "inlet": record(
                summary,
                "mass_flow_inlet",
                lambda: session.fields.reduction.mass_flow_integral(expression="1", locations=[boundary_plan[0]["surface"]]),
            )
            if boundary_plan
            else None,
            "outlet": record(
                summary,
                "mass_flow_outlet",
                lambda: session.fields.reduction.mass_flow_integral(
                    expression="1",
                    locations=[next(row["surface"] for row in boundary_plan if row["role"] == "outlet")],
                ),
            )
            if any(row["role"] == "outlet" for row in boundary_plan)
            else None,
        }
        boundary_rows = []
        if args.skip_boundary_field_data:
            summary["warnings"].append({"step": "boundary_pressure_field_data", "skipped": True})
        else:
            boundary_rows = record(summary, "boundary_pressure_field_data", lambda: boundary_pressure_rows(session, boundary_plan))
        write_boundary_csv(boundary_csv, boundary_rows or [])
        summary["boundaryPressure"] = boundary_rows or []
        summary["boundaryPressureCsv"] = str(boundary_csv)
        prop = reductions.get("prop_coefficient") or {}
        blade = reductions.get("blade") or {}
        gearcase = reductions.get("gearcase") or {}
        prop_fx = first_component(prop.get("forceN"))
        blade_fx = first_component(blade.get("forceN"))
        gearcase_fx = first_component(gearcase.get("forceN"))
        summary["checks"] = {
            "propPressureDominated": (prop.get("pressureFractionAbsFx") or 0.0) >= 0.98,
            "bladeForceMatchesPropMajority": ratio(abs(blade_fx), abs(prop_fx)) if prop_fx is not None and blade_fx is not None else None,
            "gearcaseOpposesPropFx": prop_fx is not None and gearcase_fx is not None and prop_fx * gearcase_fx < 0.0,
            "sourceEtaPhysicallyImpossible": (source_coeffs.get("absEta0") or 0.0) > 1.0,
        }
        summary["success"] = True
    except Exception as exc:
        summary.setdefault("errors", []).append({"step": "main", "error": repr(exc), "trace": traceback.format_exc()})
        raise
    finally:
        write_json(summary_path, summary)
        if session is not None:
            try:
                session.exit()
            except Exception as exc:
                summary.setdefault("warnings", []).append({"step": "exit_fluent", "error": repr(exc)})
                write_json(summary_path, summary)


if __name__ == "__main__":
    main()
