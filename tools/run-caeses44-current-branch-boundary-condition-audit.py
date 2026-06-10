import argparse
import json
import traceback
from pathlib import Path


def stringify(value, limit=20000):
    return str(value)[:limit]


def read_json(path):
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
    return rows


def flatten_boundary_types(boundary_state):
    out = []
    if not isinstance(boundary_state, dict):
        return out
    for bc_type, zones in boundary_state.items():
        if isinstance(zones, dict):
            for name, state in zones.items():
                out.append({"zone": str(name), "type": str(bc_type), "state": state})
        elif isinstance(zones, list):
            for item in zones:
                out.append({"zone": str(item), "type": str(bc_type), "state": None})
    return out


def compact_state(value):
    if value is None:
        return None
    text = stringify(value, limit=4000)
    return text


def find_boundary_rows(boundary_types, plan):
    by_zone = {row["zone"]: row for row in boundary_types}
    rows = []
    for item in plan:
        zone = item["surface"]
        found = by_zone.get(zone)
        rows.append(
            {
                "role": item["role"],
                "zone": zone,
                "found": found is not None,
                "type": found["type"] if found else "",
                "state": compact_state(found.get("state")) if found else "",
            }
        )
    return rows


def classify(rows):
    by_role = {}
    for row in rows:
        by_role.setdefault(row["role"], []).append(row)
    blockers = []
    warnings = []
    inlet_types = {row["type"] for row in by_role.get("inlet", []) if row["type"]}
    outlet_types = {row["type"] for row in by_role.get("outlet", []) if row["type"]}
    farfield_types = {row["type"] for row in by_role.get("farfield", []) if row["type"]}
    if not inlet_types:
        blockers.append("inlet boundary type not found")
    if not outlet_types:
        blockers.append("outlet boundary type not found")
    if not farfield_types:
        blockers.append("farfield boundary type not found")
    if any("wall" in item.lower() for item in farfield_types):
        blockers.append("farfield is configured as a wall; this can create pipe/blockage pressure loading")
    if any("wall" in item.lower() for item in inlet_types):
        blockers.append("inlet is configured as a wall")
    if any("wall" in item.lower() for item in outlet_types):
        blockers.append("outlet is configured as a wall")
    if not any("outlet" in item.lower() or "far-field" in item.lower() for item in outlet_types):
        warnings.append(f"outlet type is {sorted(outlet_types)}; verify it is intended for open-water outflow")
    if not any("inlet" in item.lower() or "far-field" in item.lower() for item in inlet_types):
        warnings.append(f"inlet type is {sorted(inlet_types)}; verify it is intended for open-water inflow")
    if farfield_types and not any(
        token in item.lower() for item in farfield_types for token in ("symmetry", "pressure-far-field", "velocity-inlet")
    ):
        warnings.append(f"farfield type is {sorted(farfield_types)}; verify radial boundary is open/slip, not confining")
    return blockers, warnings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--source-summary", required=True)
    parser.add_argument("--summary-name", default="caeses44_boundary_condition_audit_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=8)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    summary_path = run_dir / args.summary_name
    source_summary = read_json(args.source_summary)
    case_data = Path(args.case_data)
    boundary_plan = boundary_surfaces(source_summary)
    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "sourceSummaryPath": str(args.source_summary),
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "boundaryPlan": boundary_plan,
        "steps": [],
        "warnings": [],
        "errors": [],
    }
    session = None
    try:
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
        solution = session.settings.solution
        summary["operatingConditions"] = record(
            summary, "read_operating_conditions", lambda: setup.general.operating_conditions.get_state()
        )
        summary["solverState"] = record(summary, "read_solver_state", lambda: setup.general.solver.get_state())
        summary["boundaryConditionsState"] = record(
            summary, "read_boundary_conditions", lambda: setup.boundary_conditions.get_state()
        )
        summary["cellZoneConditionsState"] = record(
            summary, "read_cell_zone_conditions", lambda: setup.cell_zone_conditions.get_state()
        )
        summary["referenceValuesState"] = record(summary, "read_reference_values", lambda: setup.reference_values.get_state())
        summary["initializationState"] = record(
            summary, "read_solution_initialization", lambda: solution.initialization.get_state()
        )
        summary["methodsState"] = record(summary, "read_solution_methods", lambda: solution.methods.get_state())
        boundary_types = flatten_boundary_types(summary.get("boundaryConditionsState") or {})
        role_rows = find_boundary_rows(boundary_types, boundary_plan)
        blockers, audit_warnings = classify(role_rows)
        summary["boundaryTypes"] = boundary_types
        summary["roleBoundaryRows"] = role_rows
        summary["auditWarnings"] = audit_warnings
        summary["blockers"] = blockers
        summary["nextGate"] = "repair_open_water_boundary_conditions" if blockers else "review_boundary_condition_values"
        summary["nextCommand"] = (
            "Repair the Fluent boundary-condition setup and rerun the no-iteration setup/pressure audit before any iterations."
            if blockers
            else "Review boundary condition values/backflow/init settings, then define the smallest corrected zero-iteration audit."
        )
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
    print(json.dumps({"success": summary["success"], "summary": str(summary_path), "nextGate": summary.get("nextGate")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
