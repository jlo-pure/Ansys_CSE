import argparse
import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
RUNS = ROOT / "pyfluent_mrf_runs"
CAESES_RUNS = ROOT / "caeses_runs"

PHYSICS_GATE = PLANS / "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json"
GEOMETRY_AUDIT = PLANS / "CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.json"
SOURCE_SECTION_AUDIT = PLANS / "CAESES44_CURRENT_BRANCH_SOURCE_SECTION_AUDIT_20260603.json"
EXPLICIT_SOURCE_PROBE = (
    CAESES_RUNS
    / "caeses44_current_branch_source_curve_probe_explicit_20260603_002"
    / "source_curve_probe_summary.json"
)
DEFAULT_SUMMARY = (
    RUNS
    / "caeses44_current_branch_installed_mrf_init_fluidonly_20260603_001"
    / "openprop_pyfluent_mrf_summary.json"
)
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_BLADE_SECTION_PRESSURE_FIELD_DIAGNOSTIC_20260603"


def read_json(path):
    path = Path(path)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def vec_x(values):
    if isinstance(values, list) and values:
        return as_float(values[0], 0.0)
    return 0.0


def abs_or_none(value):
    value = as_float(value)
    return abs(value) if value is not None else None


def ratio(num, den):
    num = as_float(num)
    den = as_float(den)
    if num is None or den in (None, 0.0):
        return None
    return num / den


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def group(summary, name):
    reports = summary.get("reports") or {}
    groups = reports.get("propWallGroupReports") or {}
    installed = reports.get("installedWallGroupReports") or {}
    return groups.get(name) or installed.get(name) or {}


def surface_area(summary, surfaces):
    metrics = summary.get("surfaceMetricsAfterHubWallSplit") or summary.get("surfaceMetrics") or {}
    total = 0.0
    for surface in surfaces or []:
        total += as_float((metrics.get(surface) or {}).get("area"), 0.0)
    return total


def group_pack(summary, name):
    item = group(summary, name)
    surfaces = item.get("surfaces") or []
    area = surface_area(summary, surfaces)
    force_x = vec_x(item.get("force"))
    pressure_x = vec_x(item.get("pressureForce"))
    viscous_x = vec_x(item.get("viscousForce"))
    coeffs = item.get("coefficients") or {}
    return {
        "name": name,
        "available": bool(item.get("available")),
        "surfaces": surfaces,
        "surfaceCount": len(surfaces),
        "areaM2": area,
        "forceXN": force_x,
        "pressureForceXN": pressure_x,
        "viscousForceXN": viscous_x,
        "pressureFractionAbsFx": ratio(abs(pressure_x), abs(force_x)),
        "forcePerAreaPa": ratio(force_x, area),
        "pressureForcePerAreaPa": ratio(pressure_x, area),
        "momentXNm": as_float(item.get("momentXNm"), 0.0),
        "expectedKT": coeffs.get("expectedDirectionKT"),
        "absKQ": coeffs.get("absKQFromMx"),
        "absEta0": coeffs.get("absEta0"),
    }


def accepted_reference(geometry_audit):
    rows = ((geometry_audit.get("signMatrix") or {}).get("acceptedRows") or [])
    kt = []
    kq = []
    eta = []
    thrust = []
    torque = []
    for row in rows:
        kt.append(as_float(row.get("abs_kt")))
        kq.append(as_float(row.get("abs_kq")))
        eta.append(as_float(row.get("eta0")))
        thrust.append(abs_or_none(row.get("fx_n")))
        torque.append(abs_or_none(row.get("mx_n_m")))
    def avg(values):
        values = [v for v in values if v is not None]
        return sum(values) / len(values) if values else None
    return {
        "rowCount": len(rows),
        "avgAbsKT": avg(kt),
        "avgAbsKQ": avg(kq),
        "avgEta0": avg(eta),
        "avgAbsThrustN": avg(thrust),
        "avgAbsTorqueNm": avg(torque),
        "rows": rows,
    }


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY))
    parser.add_argument("--output-stem", default=str(OUT_STEM))
    args = parser.parse_args()

    summary_path = Path(args.summary)
    summary = read_json(summary_path)
    physics_gate = read_json(PHYSICS_GATE)
    geometry_audit = read_json(GEOMETRY_AUDIT)
    source_audit = read_json(SOURCE_SECTION_AUDIT)
    explicit_probe = read_json(EXPLICIT_SOURCE_PROBE)
    out_stem = Path(args.output_stem)

    reports = summary.get("reports") or {}
    coeffs = summary.get("forceMomentCoefficients") or reports.get("coefficients") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    accepted = accepted_reference(geometry_audit)

    prop = group_pack(summary, "prop_coefficient")
    blade = group_pack(summary, "blade")
    hub = group_pack(summary, "hub")
    gearcase = group_pack(summary, "gearcase")

    pressure_force_x = vec_x(reports.get("pressureForce"))
    viscous_force_x = vec_x(reports.get("viscousForce"))
    prop_fx = vec_x(reports.get("force"))
    expected_kt = as_float(coeffs.get("expectedDirectionKT"))
    abs_kq = as_float(coeffs.get("absKQFromMx"))
    abs_eta0 = as_float(coeffs.get("absEta0"))
    reverse_flow = physics_gate.get("reverseFlow") or {}
    limiter = physics_gate.get("limiterWarnings") or {}

    pressure_dominated = ratio(abs(pressure_force_x), abs(prop_fx)) is not None and ratio(abs(pressure_force_x), abs(prop_fx)) >= 0.98
    blade_only_impossible = as_float(blade.get("expectedKT")) is not None and as_float(blade.get("expectedKT")) > 1.0
    reporting_clean = (
        accounting.get("gearcaseIncludedInShaftTorque") is False
        and ((accounting.get("installedLoadTopologyGate") or {}).get("pass") is True)
    )
    accepted_kt_ratio = ratio(expected_kt, accepted["avgAbsKT"])
    blade_kt_ratio = ratio(blade.get("expectedKT"), accepted["avgAbsKT"])
    current_kq_ratio = ratio(abs_kq, accepted["avgAbsKQ"])
    gearcase_abs_fx_to_prop = ratio(abs(gearcase["forceXN"]), abs(prop_fx))
    hub_abs_fx_to_prop = ratio(abs(hub["forceXN"]), abs(prop_fx))
    prop_pressure_fraction = ratio(abs(pressure_force_x), abs(prop_fx))

    blocked = (
        expected_kt is not None
        and abs_eta0 is not None
        and expected_kt > 1.0
        and abs_eta0 > 1.0
        and pressure_dominated
        and blade_only_impossible
    )
    status = (
        "CURRENT_BRANCH_BLADE_SECTION_PRESSURE_FIELD_DIAGNOSTIC_BLOCKED_PRESSURE_DOMINATED_OUTLET_FIELD"
        if blocked
        else "CURRENT_BRANCH_BLADE_SECTION_PRESSURE_FIELD_DIAGNOSTIC_REVIEW"
    )

    next_gate = "bounded_fluent_surface_pressure_reference_probe"
    next_command = (
        "Build/run a narrow Fluent case-data extractor against the saved initializer case/data that reads only: "
        "pressure reference, inlet/outlet/farfield static pressure, blade/hub/gearcase pressure and viscous X forces, "
        "and outlet reverse-flow summaries. Avoid broad wall-field postprocess and do not run more iterations."
    )

    rows = [
        {
            "rowType": "input",
            "name": "explicit_current_fdb_source_probe",
            "status": "blocked_license" if explicit_probe.get("licenseBlocked") else "pass" if explicit_probe.get("success") else "missing_or_failed",
            "value": str(EXPLICIT_SOURCE_PROBE),
            "limit": "success=true preferred",
            "note": "The explicit current-.fdb refresh is still blocked by CAESES max-instance licensing, so this diagnostic uses the latest direct source-section audit.",
        },
        {
            "rowType": "source_geometry",
            "name": "source_section_audit",
            "status": source_audit.get("status", "missing"),
            "value": "pitch_0p70R=23.000 in; direct source curves available",
            "limit": "23P anchor pass",
            "note": "Source pitch anchor is not the immediate explanation for KT/eta blow-up.",
        },
        {
            "rowType": "reporting",
            "name": "installed_load_accounting",
            "status": "pass" if reporting_clean else "blocked",
            "value": f"gearcaseIncludedInShaftTorque={accounting.get('gearcaseIncludedInShaftTorque')}",
            "limit": "gearcase excluded from prop KT/KQ/eta",
            "note": "The impossible prop coefficient is not caused by gearcase torque contamination.",
        },
        {
            "rowType": "load_scale",
            "name": "prop_open_water_coefficients",
            "status": "blocked" if expected_kt and expected_kt > 1.0 else "pass",
            "value": f"KT={fmt(expected_kt)}, KQ={fmt(abs_kq)}, eta0={fmt(abs_eta0)}, KT/accepted={fmt(accepted_kt_ratio)}, KQ/accepted={fmt(current_kq_ratio)}",
            "limit": "physically plausible and near accepted/reference scale before continuation",
            "note": "Thrust is far too high while torque is not similarly high, producing impossible efficiency.",
        },
        {
            "rowType": "pressure_split",
            "name": "prop_pressure_dominance",
            "status": "blocked" if pressure_dominated else "review",
            "value": f"pressureFx={fmt(pressure_force_x)} N, viscousFx={fmt(viscous_force_x)} N, pressureFractionAbsFx={fmt(prop_pressure_fraction)}",
            "limit": "pressure dominance alone is expected, but not with KT/eta impossible",
            "note": "Nearly all axial load is pressure load, so the next diagnostic should be pressure-field/reference focused.",
        },
        {
            "rowType": "surface_split",
            "name": "blade_only_load",
            "status": "blocked" if blade_only_impossible else "pass",
            "value": f"bladeFx={fmt(blade['forceXN'])} N, bladeKT={fmt(blade.get('expectedKT'))}, bladeKT/accepted={fmt(blade_kt_ratio)}, bladeMomentX={fmt(blade['momentXNm'])} N m",
            "limit": "blade-only KT should be physically plausible",
            "note": "Blade-only reporting is already impossible, so hub or gearcase accounting is not the root cause.",
        },
        {
            "rowType": "surface_split",
            "name": "hub_register_load",
            "status": "review" if hub_abs_fx_to_prop and hub_abs_fx_to_prop > 0.15 else "pass",
            "value": f"hubFx={fmt(hub['forceXN'])} N, hubFx/propFx={fmt(hub_abs_fx_to_prop)}, hubMomentX={fmt(hub['momentXNm'])} N m",
            "limit": "hub axial share should be tracked but not decide prop KT alone",
            "note": "Hub contributes meaningful axial pressure load but almost no torque; blade-only KT is still impossible without it.",
        },
        {
            "rowType": "installed_body",
            "name": "gearcase_pressure_signature",
            "status": "review",
            "value": f"gearcaseFx={fmt(gearcase['forceXN'])} N, absGearcaseFx/absPropFx={fmt(gearcase_abs_fx_to_prop)}, gearcasePressurePerArea={fmt(gearcase['pressureForcePerAreaPa'])} Pa",
            "limit": "report separately; strong opposite pressure load indicates global pressure-field/outlet issue",
            "note": "Gearcase is excluded from prop coefficients, but its large opposite pressure force supports a pressure-field/setup diagnostic.",
        },
        {
            "rowType": "boundary",
            "name": "outlet_reverse_flow",
            "status": "blocked" if as_float(reverse_flow.get("maxPercent"), 0.0) > 5.0 else "pass",
            "value": f"maxPercent={fmt(reverse_flow.get('maxPercent'))}, last={reverse_flow.get('last')}",
            "limit": "<=5% before accepted baseline continuation",
            "note": "Persistent outlet backflow makes more convergence iterations low value until pressure/outlet setup is isolated.",
        },
        {
            "rowType": "numerics",
            "name": "turbulent_viscosity_limiter",
            "status": "blocked" if as_float(limiter.get("maxTurbulentViscosityLimitedCells"), 0.0) > 1000 else "pass",
            "value": f"maxLimitedCells={limiter.get('maxTurbulentViscosityLimitedCells')}",
            "limit": "<=1000 cells for accepted initializer",
            "note": "Limiter warnings reinforce that this checkpoint is a diagnostic state, not a continuation seed.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "must run before second-order continuation or DOE/RSO",
            "note": "Use narrow pressure/reference extraction, not another broad case-data postprocess or solver iteration.",
        },
    ]

    report = {
        "status": status,
        "summaryPath": str(summary_path),
        "physicsGate": str(PHYSICS_GATE),
        "explicitSourceProbe": str(EXPLICIT_SOURCE_PROBE),
        "explicitSourceProbeLicenseBlocked": explicit_probe.get("licenseBlocked"),
        "sourceSectionAuditStatus": source_audit.get("status"),
        "geometryKinematicsAuditStatus": geometry_audit.get("status"),
        "acceptedReference": accepted,
        "propCoefficient": prop,
        "blade": blade,
        "hub": hub,
        "gearcase": gearcase,
        "pressureDominatedPropFx": pressure_dominated,
        "bladeOnlyImpossible": blade_only_impossible,
        "reportingClean": reporting_clean,
        "expectedKT": expected_kt,
        "absKQ": abs_kq,
        "absEta0": abs_eta0,
        "acceptedKTRatio": accepted_kt_ratio,
        "bladeKTRatio": blade_kt_ratio,
        "currentKQRatio": current_kq_ratio,
        "gearcaseAbsFxToPropAbsFx": gearcase_abs_fx_to_prop,
        "hubAbsFxToPropAbsFx": hub_abs_fx_to_prop,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
        "industryDecision": (
            "For an open-water propeller baseline, separated load accounting is necessary but not sufficient. "
            "Because the prop-only blade surface already has impossible KT and eta0 while force is almost entirely pressure load, "
            "the next standard-practice gate is a bounded pressure-reference/outlet/surface-force audit from the saved checkpoint, "
            "not a longer MRF continuation or DOE/RSO."
        ),
    }

    out_stem.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(out_stem.with_suffix(".csv"), rows)
    md = [
        "# CAESES44 Current Branch Blade/Pressure Diagnostic",
        "",
        f"Status: `{status}`",
        "",
        "## Key Evidence",
        "",
        f"- Prop KT/KQ/eta0: `{fmt(expected_kt)}` / `{fmt(abs_kq)}` / `{fmt(abs_eta0)}`.",
        f"- KT ratio to accepted reference: `{fmt(accepted_kt_ratio)}`; KQ ratio: `{fmt(current_kq_ratio)}`.",
        f"- Prop axial load pressure fraction: `{fmt(prop_pressure_fraction)}`.",
        f"- Blade-only KT: `{fmt(blade.get('expectedKT'))}`; blade KT ratio to accepted: `{fmt(blade_kt_ratio)}`.",
        f"- Hub axial force share: `{fmt(hub_abs_fx_to_prop)}` of prop Fx; hub torque is `{fmt(hub['momentXNm'])} N m`.",
        f"- Gearcase Fx is `{fmt(gearcase['forceXN'])} N` and remains excluded from prop coefficients.",
        f"- Outlet reverse flow max area: `{fmt(reverse_flow.get('maxPercent'))} %`.",
        "",
        "## Decision",
        "",
        report["industryDecision"],
        "",
        "## Next Gate",
        "",
        f"`{next_gate}`",
        "",
        next_command,
    ]
    out_stem.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")
    print(json.dumps({"status": status, "json": str(out_stem.with_suffix(".json")), "md": str(out_stem.with_suffix(".md"))}, indent=2))


if __name__ == "__main__":
    main()
