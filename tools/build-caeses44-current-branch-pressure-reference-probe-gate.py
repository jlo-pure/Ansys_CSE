import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_GATE_20260604"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def latest_probe_summary():
    candidates = sorted(
        POST_ROOT.glob("caeses44_current_branch_pressure_reference_probe_*/caeses44_pressure_reference_probe_summary.json"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def read_boundary_csv(path):
    if not path or not Path(path).exists():
        return []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    summary_path = latest_probe_summary()
    summary = read_json(summary_path)
    csv_path = Path(summary.get("boundaryPressureCsv") or "") if summary else None
    if csv_path and not csv_path.exists() and summary_path:
        csv_path = summary_path.parent / "caeses44_pressure_reference_boundary_pressure.csv"
    boundary_rows = summary.get("boundaryPressure") or read_boundary_csv(csv_path)

    reductions = summary.get("reductions") or {}
    prop = reductions.get("prop_coefficient") or {}
    blade = reductions.get("blade") or {}
    hub = reductions.get("hub") or {}
    gearcase = reductions.get("gearcase") or {}
    checks = summary.get("checks") or {}
    operating = summary.get("operatingConditions") or {}

    valid_boundary = [
        row
        for row in boundary_rows
        if str(row.get("ok", "")).lower() in ("true", "1", "yes") and as_float(row.get("areaWeightedPressurePa")) is not None
    ]
    physical_boundary = [row for row in valid_boundary if "interface" not in str(row.get("role", "")).lower()]
    max_abs_physical_pressure = max(
        (abs(as_float(row.get("areaWeightedPressurePa")) or 0.0) for row in physical_boundary),
        default=0.0,
    )
    max_abs_any_pressure = max(
        (abs(as_float(row.get("areaWeightedPressurePa")) or 0.0) for row in valid_boundary),
        default=0.0,
    )
    farfield_pressure = next((as_float(row.get("areaWeightedPressurePa")) for row in valid_boundary if row.get("role") == "farfield"), None)
    inlet_pressure = next((as_float(row.get("areaWeightedPressurePa")) for row in valid_boundary if row.get("role") == "inlet"), None)
    outlet_pressure = next((as_float(row.get("areaWeightedPressurePa")) for row in valid_boundary if row.get("role") == "outlet"), None)
    invalid_rows = [row for row in boundary_rows if str(row.get("ok", "")).lower() in ("false", "0", "no")]

    prop_pressure_fraction = as_float(prop.get("pressureFractionAbsFx"))
    prop_pressure_fx = (prop.get("pressureForceN") or [None])[0]
    blade_pressure_fx = (blade.get("pressureForceN") or [None])[0]
    hub_pressure_fx = (hub.get("pressureForceN") or [None])[0]
    gearcase_pressure_fx = (gearcase.get("pressureForceN") or [None])[0]
    op_pressure = as_float(operating.get("operating_pressure"))
    reference_location = operating.get("reference_pressure_location")

    pressure_field_unphysical = max_abs_physical_pressure > 1.0e6
    prop_pressure_dominated = bool(checks.get("propPressureDominated")) or (prop_pressure_fraction is not None and prop_pressure_fraction > 0.98)
    source_eta_impossible = bool(checks.get("sourceEtaPhysicallyImpossible"))
    boundary_rows_available = len(valid_boundary) >= 3

    if not summary:
        status = "CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_MISSING"
        next_gate = "bounded_fluent_surface_pressure_reference_probe"
        next_command = "Run the bounded pressure-reference/outlet/surface-force probe from the saved first-order initializer case/data."
        decision = "No pressure-reference probe summary was found."
    elif pressure_field_unphysical and prop_pressure_dominated:
        status = "CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_BLOCKED_BOUNDARY_PRESSURE_FIELD"
        next_gate = "bounded_fluent_boundary_condition_audit"
        next_command = (
            "Build/run a no-iteration Fluent case-data audit that reads inlet/outlet/farfield boundary-condition "
            "types and values, pressure reference settings, initialization method, outlet/backflow settings, "
            "and wall-motion assignments. Do not run more solver iterations."
        )
        decision = (
            "The surface-force split and boundary pressures show a nonphysical pressure field, not a simple "
            "installed-load accounting issue. Pressure reference is nominal, but inlet/farfield static pressures "
            "are multi-MPa while prop thrust is nearly all pressure force."
        )
    elif not boundary_rows_available:
        status = "CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_INCOMPLETE_BOUNDARY_ROWS"
        next_gate = "patch_pressure_reference_boundary_surface_filter"
        next_command = "Patch the pressure-reference probe surface filtering and rerun it without solver iterations."
        decision = "The probe succeeded but did not produce enough valid inlet/outlet/farfield pressure rows."
    else:
        status = "CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_REVIEW"
        next_gate = "review_pressure_reference_probe"
        next_command = "Review the pressure-reference probe evidence before any additional CFD iterations."
        decision = "The pressure-reference probe produced evidence but did not match an automatic pass/block rule."

    rows = [
        {
            "rowType": "input",
            "name": "pressure_reference_probe",
            "status": "found" if summary_path else "missing",
            "value": str(summary_path or ""),
            "limit": "latest pressure-reference probe summary",
            "note": "No-iteration case/data read from the saved first-order initializer.",
        },
        {
            "rowType": "setup",
            "name": "operating_pressure_reference",
            "status": "nominal" if op_pressure == 101325.0 else "review",
            "value": f"operatingPressure={fmt(op_pressure)}, referenceLocation={reference_location}",
            "limit": "101325 Pa, reference near origin",
            "note": "The reference setting itself is not enough to explain the multi-MPa pressure field.",
        },
        {
            "rowType": "boundary",
            "name": "physical_boundary_pressure",
            "status": "blocked" if pressure_field_unphysical else "review",
            "value": (
                f"inlet={fmt(inlet_pressure)}, outlet={fmt(outlet_pressure)}, "
                f"farfield={fmt(farfield_pressure)}, maxAbsPhysical={fmt(max_abs_physical_pressure)}"
            ),
            "limit": "order of dynamic pressure, not multi-MPa",
            "note": "Open-water static pressure should not be dominated by multi-MPa inlet/farfield values at this operating point.",
        },
        {
            "rowType": "force_split",
            "name": "prop_pressure_fraction",
            "status": "blocked" if prop_pressure_dominated else "review",
            "value": f"propPressureFraction={fmt(prop_pressure_fraction)}, propPressureFx={fmt(as_float(prop_pressure_fx))}",
            "limit": "pressure load cannot drive eta>1 baseline",
            "note": "The prop-only blade/hub load remains almost entirely pressure force.",
        },
        {
            "rowType": "force_split",
            "name": "blade_hub_gearcase_pressure_fx",
            "status": "evidence",
            "value": (
                f"blade={fmt(as_float(blade_pressure_fx))}, hub={fmt(as_float(hub_pressure_fx))}, "
                f"gearcase={fmt(as_float(gearcase_pressure_fx))}"
            ),
            "limit": "separate prop-only and installed loads",
            "note": "Gearcase load opposes prop load but is excluded from prop KT/KQ/eta.",
        },
        {
            "rowType": "boundary",
            "name": "invalid_boundary_surfaces",
            "status": "review" if invalid_rows else "pass",
            "value": "; ".join(f"{row.get('role')}={row.get('surface')}" for row in invalid_rows),
            "limit": "invalid optional interface rows should not block inlet/outlet/farfield evidence",
            "note": "The stale stationary interface shadow name is not the main pressure-field blocker.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "before more Fluent iterations",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "summaryPath": str(summary_path or ""),
        "boundaryCsvPath": str(csv_path or ""),
        "success": bool(summary.get("success")) if summary else False,
        "operatingPressurePa": op_pressure,
        "referencePressureLocation": reference_location,
        "boundaryRowsAvailable": boundary_rows_available,
        "maxAbsPhysicalBoundaryPressurePa": max_abs_physical_pressure,
        "maxAbsAnyBoundaryPressurePa": max_abs_any_pressure,
        "inletAreaWeightedPressurePa": inlet_pressure,
        "outletAreaWeightedPressurePa": outlet_pressure,
        "farfieldAreaWeightedPressurePa": farfield_pressure,
        "propPressureFractionAbsFx": prop_pressure_fraction,
        "propPressureForceXN": as_float(prop_pressure_fx),
        "bladePressureForceXN": as_float(blade_pressure_fx),
        "hubPressureForceXN": as_float(hub_pressure_fx),
        "gearcasePressureForceXN": as_float(gearcase_pressure_fx),
        "sourceEtaPhysicallyImpossible": source_eta_impossible,
        "pressureFieldUnphysical": pressure_field_unphysical,
        "propPressureDominated": prop_pressure_dominated,
        "invalidBoundaryRows": invalid_rows,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": rows,
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Pressure Reference Probe Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Key Evidence",
        "",
        f"- Summary: `{summary_path or ''}`",
        f"- Boundary CSV: `{csv_path or ''}`",
        f"- Operating pressure: `{fmt(op_pressure)} Pa`",
        f"- Inlet / outlet / farfield area-weighted pressure: `{fmt(inlet_pressure)}` / `{fmt(outlet_pressure)}` / `{fmt(farfield_pressure)} Pa`",
        f"- Max physical boundary pressure magnitude: `{fmt(max_abs_physical_pressure)} Pa`",
        f"- Prop pressure-force fraction: `{fmt(prop_pressure_fraction)}`",
        f"- Prop / blade / hub / gearcase pressure Fx: `{fmt(as_float(prop_pressure_fx))}` / `{fmt(as_float(blade_pressure_fx))}` / `{fmt(as_float(hub_pressure_fx))}` / `{fmt(as_float(gearcase_pressure_fx))} N`",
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
