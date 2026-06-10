import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_GATE_20260604"
PRESSURE_GATE = PLANS / "CAESES44_CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_GATE_20260604.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest_summary():
    candidates = sorted(
        POST_ROOT.glob("caeses44_current_branch_boundary_condition_audit_*/caeses44_boundary_condition_audit_summary.json"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def find_role(rows, role):
    for row in rows or []:
        if row.get("role") == role:
            return row
    return {}


def main():
    summary_path = latest_summary()
    summary = read_json(summary_path)
    pressure_gate = read_json(PRESSURE_GATE)
    rows = summary.get("roleBoundaryRows") or []
    inlet = find_role(rows, "inlet")
    outlet = find_role(rows, "outlet")
    farfield = find_role(rows, "farfield")
    blockers = list(summary.get("blockers") or [])
    audit_warnings = list(summary.get("auditWarnings") or [])
    initialization = summary.get("initializationState") or {}
    pressure_field_unphysical = bool(pressure_gate.get("pressureFieldUnphysical"))

    if not summary:
        status = "CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_MISSING"
        next_gate = "bounded_fluent_boundary_condition_audit"
        next_command = "Run the no-iteration Fluent boundary-condition audit from saved case/data."
        decision = "No boundary-condition audit summary was found."
    elif blockers:
        status = "CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_BLOCKED_BC_TYPES"
        next_gate = "repair_open_water_boundary_conditions"
        next_command = "Repair boundary-condition type assignments, then rerun zero-iteration MRF setup and pressure-reference audits."
        decision = "One or more open-water boundary roles have invalid or missing boundary-condition types."
    elif pressure_field_unphysical:
        status = "CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_REVIEW_INITIALIZATION_PRESSURE_FIELD"
        next_gate = "fresh_zero_iteration_initialized_pressure_field_audit"
        next_command = (
            "Run a fresh accepted-mesh MRF setup with zero solver iterations but with case/data written immediately "
            "after initialization, then run the pressure-reference probe on that zero-iteration checkpoint. If the "
            "boundary pressure is already multi-MPa, fix initialization/reference/frame settings; if it is sane, "
            "the blow-up develops during first-order iterations and the next diagnostic is outlet/domain/numerics."
        )
        decision = (
            "Boundary types are sane enough for an open-water setup, but the saved 100-iteration checkpoint has a "
            "multi-MPa pressure field. Isolate initialization from iteration growth before another solve."
        )
    else:
        status = "CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_REVIEW_VALUES"
        next_gate = "review_boundary_condition_values"
        next_command = "Review boundary-condition values and pressure-reference evidence before defining another CFD run."
        decision = "Boundary condition types were found and no automatic blocker was triggered."

    output = {
        "status": status,
        "summaryPath": str(summary_path or ""),
        "pressureReferenceGate": str(PRESSURE_GATE),
        "inletType": inlet.get("type"),
        "inletState": inlet.get("state"),
        "outletType": outlet.get("type"),
        "outletState": outlet.get("state"),
        "farfieldType": farfield.get("type"),
        "farfieldState": farfield.get("state"),
        "initializationType": initialization.get("initialization_type"),
        "initializationReferenceFrame": initialization.get("reference_frame"),
        "blockers": blockers,
        "auditWarnings": audit_warnings,
        "pressureFieldUnphysical": pressure_field_unphysical,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    lines = [
        "# CAESES44 Current Branch Boundary Condition Audit Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        f"- Summary: `{summary_path or ''}`",
        f"- Inlet: `{inlet.get('type')}` / `{inlet.get('state')}`",
        f"- Outlet: `{outlet.get('type')}` / `{outlet.get('state')}`",
        f"- Farfield: `{farfield.get('type')}` / `{farfield.get('state')}`",
        f"- Initialization: `{initialization.get('initialization_type')}`, reference frame `{initialization.get('reference_frame')}`",
        f"- Pressure-field unphysical: `{pressure_field_unphysical}`",
        "",
        "## Next Gate",
        "",
        f"`{next_gate}`",
        "",
        next_command,
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
