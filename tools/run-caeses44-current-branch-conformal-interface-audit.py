import argparse
import csv
import json
import math
import os
import traceback
from pathlib import Path


DEFAULT_TARGET_SURFACES = [
    "rotating_fluid-solid-stationary_fluid-solid_2",
    "rotating_fluid-solid-stationary_fluid-solid_2-shadow",
    "rotating_fluid-solid-stationary_fluid-solid_3",
    "rotating_fluid-solid-stationary_fluid-solid_3-shadow",
    "rotating_fluid-solid:1-stationary_fluid-solid_336",
    "rotating_fluid-solid:1-stationary_fluid-solid_337",
    "rotating_fluid-solid:1-stationary_fluid-solid_337:005",
]


def stringify(value, limit=12000):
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


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    if not fields:
        fields = ["empty"]
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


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


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def vector_or_none(value):
    if value is None:
        return None
    try:
        return [float(item) for item in value]
    except Exception:
        return None


def first_component(value):
    vector = vector_or_none(value)
    return vector[0] if vector else None


def safe_ratio(num, den):
    num = as_float(num)
    den = as_float(den)
    if num is None or den in (None, 0.0):
        return None
    return num / den


def source_report_membership(source_summary):
    reports = source_summary.get("reports") or {}
    membership = {}

    def add(group, role, surfaces):
        for surface in surfaces or []:
            membership.setdefault(str(surface), []).append(f"{group}:{role}")

    for group_name in ("propWallGroupReports", "installedWallGroupReports"):
        for role, item in (reports.get(group_name) or {}).items():
            if isinstance(item, dict):
                add(group_name, role, item.get("surfaces") or [])
    accounting = reports.get("installedLoadAccounting") or {}
    allowed_accounting_surface_roles = {
        "propCoefficientSurfaces",
        "gearcaseWallSurfaces",
        "fullSystemSurfaces",
    }
    for role, value in accounting.items():
        if role in allowed_accounting_surface_roles and isinstance(value, list):
            add("installedLoadAccounting", role, value)
    return membership


def source_targets(source_summary, explicit_targets):
    targets = []

    def add(value):
        if not value:
            return
        if isinstance(value, list):
            for item in value:
                add(item)
            return
        if isinstance(value, dict):
            for item in value.values():
                add(item)
            return
        text = str(value)
        if text and text not in targets:
            targets.append(text)

    for surface in explicit_targets:
        add(surface)
    boundary = source_summary.get("boundaryZoneMap") or {}
    for key in (
        "inlet",
        "outlet",
        "farfield",
        "farfieldZones",
        "rotatingInterface",
        "stationaryInterface",
        "rotorStatorInteriorShadowPairZones",
    ):
        add(boundary.get(key))
    for pair in boundary.get("rotorStatorInteriorShadowPairs") or []:
        if isinstance(pair, dict):
            add(pair.get("zones"))
            add(pair.get("rotating"))
            add(pair.get("stationary"))
    for surface in source_report_membership(source_summary):
        add(surface)
    return targets


def flatten_boundary_types(boundary_state):
    rows = []
    if not isinstance(boundary_state, dict):
        return rows
    for bc_type, zones in boundary_state.items():
        if isinstance(zones, dict):
            for name, state in zones.items():
                rows.append({"zone": str(name), "type": str(bc_type), "state": state})
        elif isinstance(zones, list):
            for item in zones:
                rows.append({"zone": str(item), "type": str(bc_type), "state": None})
    return rows


def field_data_value(field_rows, surface):
    if surface in field_rows:
        return field_rows[surface]
    for key, value in field_rows.items():
        if str(key) == str(surface):
            return value
    raise KeyError(surface)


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
        lowered = {str(key).lower(): value for key, value in surface_row.items()}
        for name in names:
            if name in surface_row:
                return surface_row[name]
            key = str(name).lower()
            if key in lowered:
                return lowered[key]
    raise KeyError(f"None of {names} found in surface data.")


def reduction_surface(session, surface):
    out = {
        "reductionOk": True,
        "areaM2": None,
        "centroidX": None,
        "centroidY": None,
        "centroidZ": None,
        "centroidRadiusM": None,
        "forceX": None,
        "forceY": None,
        "forceZ": None,
        "pressureForceX": None,
        "viscousForceX": None,
        "reductionError": "",
    }
    try:
        out["areaM2"] = as_float(session.fields.reduction.area(locations=[surface]))
        centroid = vector_or_none(session.fields.reduction.centroid(locations=[surface]))
        if centroid and len(centroid) >= 3:
            out["centroidX"], out["centroidY"], out["centroidZ"] = centroid[:3]
            out["centroidRadiusM"] = math.sqrt(centroid[1] ** 2 + centroid[2] ** 2)
        force = vector_or_none(session.fields.reduction.force(locations=[surface]))
        if force and len(force) >= 3:
            out["forceX"], out["forceY"], out["forceZ"] = force[:3]
        pressure_force = vector_or_none(session.fields.reduction.pressure_force(locations=[surface]))
        if pressure_force:
            out["pressureForceX"] = first_component(pressure_force)
        viscous_force = vector_or_none(session.fields.reduction.viscous_force(locations=[surface]))
        if viscous_force:
            out["viscousForceX"] = first_component(viscous_force)
    except Exception as exc:
        out["reductionOk"] = False
        out["reductionError"] = repr(exc)
    return out


def pressure_stats_surface(session, surface):
    import numpy as np
    from ansys.fluent.core.field_data_interfaces import ScalarFieldDataRequest, SurfaceDataType, SurfaceFieldDataRequest

    out = {
        "fieldDataOk": True,
        "fieldDataError": "",
        "faceCount": 0,
        "fieldAreaM2": None,
        "pressureAreaWeightedPa": None,
        "pressureMinPa": None,
        "pressureP05Pa": None,
        "pressureP50Pa": None,
        "pressureP95Pa": None,
        "pressureMaxPa": None,
    }
    try:
        pressure_rows = session.fields.field_data.get_field_data(
            ScalarFieldDataRequest(field_name="pressure", surfaces=[surface], node_value=False, boundary_value=True)
        )
        surface_rows = session.fields.field_data.get_field_data(
            SurfaceFieldDataRequest(data_types=[SurfaceDataType.FacesNormal], surfaces=[surface])
        )
        pressures = np.asarray(field_data_value(pressure_rows, surface), dtype=float).reshape((-1,))
        srow = field_data_value(surface_rows, surface)
        normals = np.asarray(surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"), dtype=float).reshape((-1, 3))
        n = min(len(pressures), len(normals))
        pressures = pressures[:n]
        areas = np.linalg.norm(normals[:n], axis=1)
        finite = np.isfinite(pressures) & np.isfinite(areas)
        out["faceCount"] = int(n)
        out["fieldAreaM2"] = float(np.sum(areas[finite])) if finite.any() else 0.0
        if finite.any() and float(np.sum(areas[finite])) > 0.0:
            p = pressures[finite]
            w = areas[finite]
            out.update(
                {
                    "pressureAreaWeightedPa": float(np.average(p, weights=w)),
                    "pressureMinPa": float(np.min(p)),
                    "pressureP05Pa": float(np.percentile(p, 5)),
                    "pressureP50Pa": float(np.percentile(p, 50)),
                    "pressureP95Pa": float(np.percentile(p, 95)),
                    "pressureMaxPa": float(np.max(p)),
                }
            )
    except Exception as exc:
        out["fieldDataOk"] = False
        out["fieldDataError"] = repr(exc)
    return out


def classify_surface(surface, bc_type, membership, source_summary):
    boundary = source_summary.get("boundaryZoneMap") or {}
    memberships = membership.get(surface) or []
    in_prop = any("prop_coefficient" in item or ":blade" in item or ":hub" in item for item in memberships)
    in_gearcase = any(":gearcase" in item or "gearcaseWallSurfaces" in item for item in memberships)
    in_full_system = any(":full_system" in item for item in memberships)
    rotor_stator_zones = set(boundary.get("rotorStatorInteriorShadowPairZones") or [])
    if surface in rotor_stator_zones or "rotating_fluid-solid-stationary_fluid-solid" in surface:
        if str(bc_type).lower() == "wall":
            return "blocked_rotor_stator_zone_is_wall"
        if in_gearcase or in_full_system:
            return "invalid_installed_report_surface"
        return "conformal_rotor_stator_interior"
    if in_gearcase:
        return "physical_installed_wall" if str(bc_type).lower() == "wall" else "invalid_installed_report_surface"
    if in_prop:
        return "physical_prop_wall" if str(bc_type).lower() == "wall" else "blocked_prop_report_surface_not_wall"
    if surface == boundary.get("inlet"):
        return "inlet_boundary"
    if surface == boundary.get("outlet"):
        return "outlet_boundary"
    if surface == boundary.get("farfield") or surface in (boundary.get("farfieldZones") or []):
        return "farfield_boundary"
    return "unknown"


def pair_rows(source_summary, surface_rows):
    by_surface = {row["surface"]: row for row in surface_rows}
    rows = []
    boundary = source_summary.get("boundaryZoneMap") or {}
    for pair in boundary.get("rotorStatorInteriorShadowPairs") or []:
        if not isinstance(pair, dict):
            continue
        zones = pair.get("zones") or []
        if len(zones) < 2:
            zones = [pair.get("rotating"), pair.get("stationary")]
        if len(zones) < 2:
            continue
        a = str(zones[0])
        b = str(zones[1])
        row_a = by_surface.get(a) or {}
        row_b = by_surface.get(b) or {}
        area_a = as_float(row_a.get("areaM2"))
        area_b = as_float(row_b.get("areaM2"))
        pressure_a = as_float(row_a.get("pressureAreaWeightedPa"))
        pressure_b = as_float(row_b.get("pressureAreaWeightedPa"))
        pressure_jump = None
        if pressure_a is not None and pressure_b is not None:
            pressure_jump = pressure_a - pressure_b
        rows.append(
            {
                "pair": f"{a} <-> {b}",
                "surfaceA": a,
                "surfaceB": b,
                "surfaceAExists": bool(row_a),
                "surfaceBExists": bool(row_b),
                "surfaceAType": row_a.get("boundaryType", ""),
                "surfaceBType": row_b.get("boundaryType", ""),
                "surfaceAClass": row_a.get("surfaceClass", ""),
                "surfaceBClass": row_b.get("surfaceClass", ""),
                "surfaceAAreaM2": area_a,
                "surfaceBAreaM2": area_b,
                "areaDeltaAbsM2": abs(area_a - area_b) if area_a is not None and area_b is not None else None,
                "areaDeltaRelPct": (
                    safe_ratio(abs(area_a - area_b) * 100.0, max(abs(area_a or 0.0), abs(area_b or 0.0)))
                    if area_a is not None and area_b is not None
                    else None
                ),
                "surfaceAPressurePa": pressure_a,
                "surfaceBPressurePa": pressure_b,
                "surfaceAMinusBPressurePa": pressure_jump,
                "absPressureJumpPa": abs(pressure_jump) if pressure_jump is not None else None,
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--source-summary", default="")
    parser.add_argument("--summary-name", default="caeses44_conformal_interface_audit_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--target-surfaces", default=",".join(DEFAULT_TARGET_SURFACES))
    parser.add_argument("--skip-field-data", action="store_true")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    summary_path = run_dir / args.summary_name
    surface_csv = run_dir / "caeses44_conformal_interface_surface_rows.csv"
    pair_csv = run_dir / "caeses44_conformal_interface_pair_rows.csv"
    source_summary = read_json(args.source_summary)
    case_data = Path(args.case_data)
    explicit_targets = [item.strip() for item in str(args.target_surfaces).split(",") if item.strip()]
    target_plan = source_targets(source_summary, explicit_targets)
    membership = source_report_membership(source_summary)

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "sourceMode": "case_data_restart_no_iterate",
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "sourceSummaryPath": str(args.source_summary),
        "sourceSummaryExists": Path(args.source_summary).exists() if args.source_summary else False,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "solverIterationsRun": 0,
        "targetPlan": target_plan,
        "sourceReportMembership": membership,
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
        record(summary, "mesh_check_after_read_case_data", lambda: session.settings.mesh.check())

        setup = session.settings.setup
        boundary_state = record(summary, "read_boundary_conditions", lambda: setup.boundary_conditions.get_state()) or {}
        boundary_types = flatten_boundary_types(boundary_state)
        by_zone = {row["zone"]: row for row in boundary_types}
        summary["boundaryTypes"] = boundary_types
        summary["cellZoneConditionsState"] = record(
            summary, "read_cell_zone_conditions", lambda: setup.cell_zone_conditions.get_state()
        )
        summary["meshInterfaces"] = record(summary, "read_mesh_interfaces", lambda: setup.mesh_interfaces.get_state())
        surfaces_info = record(summary, "read_surfaces_info", lambda: session.fields.field_info.get_surfaces_info(), fatal=True) or {}
        available = {str(key) for key in surfaces_info.keys()}
        targets = [surface for surface in target_plan if surface in available]
        missing_targets = [surface for surface in target_plan if surface not in available]
        summary["availableSurfaceCount"] = len(available)
        summary["targetSurfaces"] = targets
        summary["missingTargetSurfaces"] = missing_targets

        surface_rows = []
        for surface in targets:
            boundary_row = by_zone.get(surface) or {}
            bc_type = boundary_row.get("type", "")
            row = {
                "surface": surface,
                "exists": True,
                "boundaryType": bc_type,
                "sourceMembership": ";".join(membership.get(surface) or []),
                "surfaceClass": classify_surface(surface, bc_type, membership, source_summary),
            }
            row.update(reduction_surface(session, surface))
            if not args.skip_field_data:
                row.update(pressure_stats_surface(session, surface))
            surface_rows.append(row)
        for surface in missing_targets:
            surface_rows.append(
                {
                    "surface": surface,
                    "exists": False,
                    "boundaryType": "",
                    "sourceMembership": ";".join(membership.get(surface) or []),
                    "surfaceClass": "missing_target_surface",
                    "reductionOk": False,
                    "reductionError": "surface not found",
                }
            )
        conformal_pairs = pair_rows(source_summary, surface_rows)
        invalid_installed = [
            row
            for row in surface_rows
            if row.get("surfaceClass") == "invalid_installed_report_surface"
        ]
        rotor_wall = [
            row
            for row in surface_rows
            if row.get("surfaceClass") == "blocked_rotor_stator_zone_is_wall"
        ]
        prop_nonwall = [
            row
            for row in surface_rows
            if row.get("surfaceClass") == "blocked_prop_report_surface_not_wall"
        ]
        large_pair_pressure_jump = [
            row
            for row in conformal_pairs
            if (as_float(row.get("absPressureJumpPa")) or 0.0) > 25000.0
        ]
        pair_area_mismatch = [
            row
            for row in conformal_pairs
            if (as_float(row.get("areaDeltaRelPct")) or 0.0) > 0.1
        ]
        if rotor_wall or prop_nonwall or large_pair_pressure_jump or pair_area_mismatch:
            status = "CONFORMAL_INTERFACE_AUDIT_BLOCKED_TOPOLOGY_OR_PRESSURE_PAIR"
            next_gate = "repair_conformal_interface_or_report_surface_classification"
            next_command = (
                "Do not iterate. Repair any wall-typed rotor/stator interface, prop report non-wall surface, "
                "pair area mismatch, or large zero/restart pressure jump; then rerun this no-iteration audit."
            )
        elif invalid_installed:
            status = "CONFORMAL_INTERFACE_AUDIT_CLASSIFIED_INVALID_INSTALLED_REPORT_SURFACE"
            next_gate = "patch_installed_load_reporting_exclude_nonwall_surfaces"
            next_command = (
                "Patch installed load reporting so gearcase/full-system reports include only physical wall surfaces, "
                "then rerun the no-iteration audit before any Fluent iterations."
            )
        else:
            status = "CONFORMAL_INTERFACE_AUDIT_PASS_CONNECTIVITY_CLASSIFIED"
            next_gate = "bounded_pressure_control_stabilization_ab"
            next_command = (
                "Conformal interfaces and reportable wall groups are classified. The next bounded test is an explicit "
                "pressure-control stabilization A/B with relaxation/CFL controls exposed, still before convergence runs."
            )
        summary.update(
            {
                "status": status,
                "surfaceRows": surface_rows,
                "conformalPairRows": conformal_pairs,
                "invalidInstalledReportSurfaces": [row["surface"] for row in invalid_installed],
                "rotorStatorWalls": [row["surface"] for row in rotor_wall],
                "propReportNonWallSurfaces": [row["surface"] for row in prop_nonwall],
                "largePairPressureJumps": large_pair_pressure_jump,
                "pairAreaMismatches": pair_area_mismatch,
                "nextGate": next_gate,
                "nextCommand": next_command,
                "files": {"surfaceCsv": str(surface_csv), "pairCsv": str(pair_csv)},
                "success": True,
            }
        )
        write_csv(surface_csv, surface_rows)
        write_csv(pair_csv, conformal_pairs)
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
    print(json.dumps({"success": summary.get("success"), "summary": str(summary_path), "nextGate": summary.get("nextGate")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
