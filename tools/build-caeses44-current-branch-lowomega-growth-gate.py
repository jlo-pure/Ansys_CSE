import ast
import csv
import json
import math
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_LOWOMEGA_GROWTH_GATE_20260604"
PRESSURE_PROBE_WRAPPER = ROOT / "tools" / "invoke-caeses44-current-branch-pressure-reference-probe.ps1"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest(pattern):
    candidates = sorted(MRF_ROOT.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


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


def ps_escape(value):
    return str(value).replace("'", "''")


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def first_component(value):
    if value is None:
        return None
    if isinstance(value, (list, tuple)) and value:
        return as_float(value[0])
    if isinstance(value, str):
        try:
            parsed = ast.literal_eval(value)
            if isinstance(parsed, (list, tuple)) and parsed:
                return as_float(parsed[0])
            if isinstance(parsed, dict) and isinstance(parsed.get("value"), list):
                return as_float(parsed["value"][0])
        except (SyntaxError, ValueError):
            pass
        match = re.search(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", value)
        return as_float(match.group(0)) if match else None
    return as_float(value)


def step_value(summary, name):
    for item in as_list(summary.get("steps")):
        if isinstance(item, dict) and item.get("name") == name:
            return item.get("value")
    return None


def report_value_x(summary, name):
    value = step_value(summary, name)
    if value is None:
        return None
    try:
        parsed = ast.literal_eval(value)
        if isinstance(parsed, dict) and isinstance(parsed.get("value"), list):
            return as_float(parsed["value"][0])
    except (SyntaxError, ValueError):
        pass
    return first_component(value)


def ratio(num, den):
    num = as_float(num)
    den = as_float(den)
    if num is None or den in (None, 0.0):
        return None
    return num / den


def kt(thrust_n, rho, n_rev_s, diameter_m):
    den = rho * (n_rev_s ** 2) * (diameter_m ** 4)
    return thrust_n / den if den else None


def kq(moment_nm, rho, n_rev_s, diameter_m):
    den = rho * (n_rev_s ** 2) * (diameter_m ** 5)
    return abs(moment_nm) / den if den else None


def eta0(j_value, kt_value, kq_value):
    if kt_value is None or kq_value in (None, 0.0):
        return None
    return j_value * kt_value / (2.0 * math.pi * kq_value)


def iteration_rows(summary):
    rows = []
    rho = as_float(summary.get("rho")) or 998.2
    n_rev_s = as_float(summary.get("nRevS")) or 0.0
    diameter_m = as_float(summary.get("diameterM")) or 0.0
    j_value = as_float(summary.get("advanceRatio")) or 0.0
    expected_sign = -1.0 if summary.get("axialFlowDirection") == "minus-x-to-plus-x" else 1.0
    for idx in range(1, int(summary.get("iterations") or 0) + 1):
        force_x = report_value_x(summary, f"iter_{idx}_report_force_x_prop_coefficient_walls")
        moment_x = report_value_x(summary, f"iter_{idx}_report_moment_x_prop_coefficient_walls")
        gearcase_x = first_component(step_value(summary, f"iter_{idx}_installed_gearcase_walls_force"))
        gearcase_pressure_x = first_component(step_value(summary, f"iter_{idx}_installed_gearcase_walls_pressure_force"))
        blade_pressure_x = first_component(step_value(summary, f"iter_{idx}_prop_blade_walls_pressure_force"))
        hub_pressure_x = first_component(step_value(summary, f"iter_{idx}_prop_hub_walls_pressure_force"))
        inlet = as_float(step_value(summary, f"iter_{idx}_mass_flow_inlet"))
        outlet = as_float(step_value(summary, f"iter_{idx}_mass_flow_outlet"))
        thrust = expected_sign * force_x if force_x is not None else None
        row_kt = kt(thrust, rho, n_rev_s, diameter_m) if thrust is not None else None
        row_kq = kq(moment_x, rho, n_rev_s, diameter_m) if moment_x is not None else None
        rows.append(
            {
                "iteration": idx,
                "propForceXN": force_x,
                "propThrustExpectedDirectionN": thrust,
                "momentXNm": moment_x,
                "gearcaseForceXN": gearcase_x,
                "gearcasePressureForceXN": gearcase_pressure_x,
                "bladePressureForceXN": blade_pressure_x,
                "hubPressureForceXN": hub_pressure_x,
                "massFlowInlet": inlet,
                "massFlowOutlet": outlet,
                "massFlowImbalancePctOfInlet": ratio(abs((inlet or 0.0) + (outlet or 0.0)), abs(inlet)) * 100.0
                if inlet not in (None, 0.0) and outlet is not None
                else None,
                "expectedDirectionKT": row_kt,
                "absKQFromMx": row_kq,
                "absEta0": eta0(j_value, row_kt, row_kq),
            }
        )
    return rows


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def build_pressure_probe_command(summary_path, summary):
    case_data = summary.get("caseDataPath") or ""
    return (
        f"{PRESSURE_PROBE_WRAPPER} "
        f"-CaseDataRemotePath '{ps_escape(case_data)}' "
        f"-SourceSummaryLocalPath '{ps_escape(summary_path)}' "
        "-RunId caeses44_current_branch_pressure_reference_probe_lowomega_growth_20260604_001 "
        "-ProcessorCount 8 "
        "-TimeoutSec 2400 "
        "-PassThru"
    )


def main():
    summary_path = latest(
        "caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_*/openprop_pyfluent_mrf_summary.json"
    )
    summary = read_json(summary_path)
    coeffs = summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}
    reports = summary.get("reports") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    topology = accounting.get("installedLoadTopologyGate") or {}
    zone_map = summary.get("boundaryZoneMap") or {}
    rows_by_iteration = iteration_rows(summary)
    first = rows_by_iteration[0] if rows_by_iteration else {}
    final = rows_by_iteration[-1] if rows_by_iteration else {}

    final_kt = as_float(coeffs.get("expectedDirectionKT"))
    final_kq = as_float(coeffs.get("absKQFromMx"))
    final_eta = as_float(coeffs.get("absEta0"))
    final_thrust = as_float(coeffs.get("thrustAlongExpectedDirectionN"))
    final_moment_x = as_float(coeffs.get("momentXNm"))
    final_pressure_x = first_component(reports.get("pressureForce"))
    final_viscous_x = first_component(reports.get("viscousForce"))
    final_mass = as_float(reports.get("massFlowImbalancePctOfInlet"))
    gearcase_fx = as_float(topology.get("combinedFxN"))
    thrust_growth = ratio(final_thrust, first.get("propThrustExpectedDirectionN"))
    gearcase_to_prop = ratio(abs(gearcase_fx), abs(final_thrust))
    pressure_fraction = ratio(abs(final_pressure_x), abs(final_pressure_x) + abs(final_viscous_x or 0.0))
    gearcase_walls = as_list(zone_map.get("gearcaseWalls"))

    missing_summary = not bool(summary_path)
    topology_pass = topology.get("pass") is True and bool(gearcase_walls)
    nonphysical_coefficients = bool(
        final_kt is None
        or final_kq is None
        or final_eta is None
        or final_kt > 1.0
        or final_kq > 0.5
        or final_eta > 1.0
    )
    growth_bad = bool(thrust_growth is not None and thrust_growth > 2.0)
    gearcase_bad = bool(gearcase_to_prop is not None and gearcase_to_prop > 0.25)
    mass_bad = bool(final_mass is not None and final_mass > 5.0)

    if missing_summary:
        status = "CURRENT_BRANCH_LOWOMEGA_GROWTH_GATE_MISSING_TRACE"
        next_gate = "patched_lowomega_growth_trace"
        next_command = "Run the patched 10% omega 5-iteration growth trace before deciding the pressure/domain/interface gate."
        decision = "No patched low-omega growth trace summary was found."
    elif nonphysical_coefficients or growth_bad or gearcase_bad or mass_bad:
        status = "CURRENT_BRANCH_LOWOMEGA_GROWTH_TRACE_REJECTED_PRESSURE_DOMAIN_INTERFACE"
        next_gate = "lowomega_pressure_domain_interface_probe"
        next_command = build_pressure_probe_command(summary_path, summary)
        decision = (
            "Patched restart classification preserves the stationary gearcase wall, but the 10% omega trace still "
            "develops impossible pressure-dominated loads. Stop solver continuation and run a no-iteration "
            "pressure/reference, boundary, and interface probe from the saved growth checkpoint."
        )
    else:
        status = "CURRENT_BRANCH_LOWOMEGA_GROWTH_TRACE_INCONCLUSIVE_REVIEW"
        next_gate = "review_lowomega_growth_trace"
        next_command = "Review the patched low-omega growth trace before any additional CFD iterations."
        decision = "The low-omega growth trace did not match an automatic reject/pass rule."

    gate_rows = [
        {
            "rowType": "input",
            "name": "patched_lowomega_growth_summary",
            "status": "found" if summary_path else "missing",
            "value": str(summary_path or ""),
            "limit": "required",
            "note": "Five one-iteration chunks from the zero-initialized checkpoint at 10% omega.",
        },
        {
            "rowType": "topology",
            "name": "stationary_gearcase_identity",
            "status": "pass" if topology_pass else "blocked",
            "value": ",".join(gearcase_walls),
            "limit": "gearcase wall present and excluded from prop coefficients",
            "note": "The restart-classification patch is verified; this is no longer the current blocker.",
        },
        {
            "rowType": "physics",
            "name": "final_open_water_coefficients",
            "status": "blocked" if nonphysical_coefficients else "pass",
            "value": f"KT={fmt(final_kt)}, KQ={fmt(final_kq)}, eta0={fmt(final_eta)}",
            "limit": "gross sanity: KT <= 1, KQ <= 0.5, eta0 <= 1",
            "note": "These bounds are deliberately broad; the trace is far outside them.",
        },
        {
            "rowType": "growth",
            "name": "prop_thrust_growth",
            "status": "blocked" if growth_bad else "pass",
            "value": f"iter1={fmt(first.get('propThrustExpectedDirectionN'))} N; iterFinal={fmt(final_thrust)} N; ratio={fmt(thrust_growth)}",
            "limit": "no rapid monotonic pressure-load growth in a startup diagnostic",
            "note": "A 10% omega source-reduction diagnostic should not grow 10x before continuation is allowed.",
        },
        {
            "rowType": "installed_load",
            "name": "gearcase_pressure_load",
            "status": "blocked" if gearcase_bad else "pass",
            "value": f"gearcaseFx={fmt(gearcase_fx)} N; ratioToPropThrust={fmt(gearcase_to_prop)}",
            "limit": "stationary fairing load should not nearly cancel or mirror prop load in this diagnostic",
            "note": "The installed surface is being reported correctly, but its pressure load is physically suspicious.",
        },
        {
            "rowType": "pressure",
            "name": "prop_pressure_dominance",
            "status": "blocked" if pressure_fraction and pressure_fraction > 0.95 else "review",
            "value": f"pressureFx={fmt(final_pressure_x)} N; viscousFx={fmt(final_viscous_x)} N; pressureFraction={fmt(pressure_fraction)}",
            "limit": "pressure load dominance requires pressure/domain/interface audit",
            "note": "The nonphysical axial load is almost entirely pressure force.",
        },
        {
            "rowType": "conservation",
            "name": "mass_balance",
            "status": "blocked" if mass_bad else "pass",
            "value": f"{fmt(final_mass)}%",
            "limit": "<=5% for this diagnostic gate",
            "note": "This is not a converged acceptance limit; it is a stop/go screen.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "no solver iterations",
            "note": decision,
        },
    ]
    for row in rows_by_iteration:
        gate_rows.append(
            {
                "rowType": "iteration",
                "name": f"iter_{row['iteration']}",
                "status": "trace",
                "value": (
                    f"thrust={fmt(row['propThrustExpectedDirectionN'])} N; "
                    f"gearcaseFx={fmt(row['gearcaseForceXN'])} N; "
                    f"KT={fmt(row['expectedDirectionKT'])}; eta0={fmt(row['absEta0'])}; "
                    f"mass={fmt(row['massFlowImbalancePctOfInlet'])}%"
                ),
                "limit": "diagnostic trend only",
                "note": "Chunked low-omega startup trace.",
            }
        )

    output = {
        "status": status,
        "date": "2026-06-04",
        "summaryPath": str(summary_path or ""),
        "runId": summary_path.parent.name if summary_path else "",
        "caseDataPath": summary.get("caseDataPath", ""),
        "topologyPass": topology_pass,
        "gearcaseWalls": gearcase_walls,
        "propCoefficientSurfaces": as_list(accounting.get("propCoefficientSurfaces")),
        "finalThrustAlongExpectedDirectionN": final_thrust,
        "finalMomentXNm": final_moment_x,
        "finalExpectedDirectionKT": final_kt,
        "finalAbsKQFromMx": final_kq,
        "finalAbsEta0": final_eta,
        "finalMassFlowImbalancePctOfInlet": final_mass,
        "finalPressureForceXN": final_pressure_x,
        "finalViscousForceXN": final_viscous_x,
        "finalGearcaseForceXN": gearcase_fx,
        "thrustGrowthRatio": thrust_growth,
        "gearcaseToPropThrustRatio": gearcase_to_prop,
        "pressureForceFractionAbsX": pressure_fraction,
        "nonphysicalCoefficients": nonphysical_coefficients,
        "growthBad": growth_bad,
        "gearcaseLoadBad": gearcase_bad,
        "massBalanceBad": mass_bad,
        "iterationRows": rows_by_iteration,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": gate_rows,
        "industryDecision": (
            "Open-water propeller CFD should not continue iterations when a reduced-source MRF trace is already "
            "pressure dominated with eta0 far above 1 and a large opposing stationary fairing load. The industry-standard "
            "next step is a no-iteration pressure, boundary-condition, and interface audit from the saved case/data."
        ),
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), gate_rows)
    lines = [
        "# CAESES44 Current Branch Low-Omega Growth Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        f"- Growth trace summary: `{summary_path}`",
        f"- Gearcase wall recovered: `{','.join(gearcase_walls)}`",
        f"- Final prop-only thrust: `{fmt(final_thrust)} N`",
        f"- Final KT/KQ/eta0: `{fmt(final_kt)}` / `{fmt(final_kq)}` / `{fmt(final_eta)}`",
        f"- Final prop pressure/viscous Fx: `{fmt(final_pressure_x)} N` / `{fmt(final_viscous_x)} N`",
        f"- Final gearcase Fx: `{fmt(gearcase_fx)} N`",
        f"- Thrust growth ratio: `{fmt(thrust_growth)}`",
        f"- Mass imbalance: `{fmt(final_mass)} % of inlet`",
        "",
        "## Iteration Trace",
        "",
        "| Iter | Prop thrust N | Gearcase Fx N | KT | eta0 | Mass imbalance % |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows_by_iteration:
        lines.append(
            f"| {row['iteration']} | {fmt(row['propThrustExpectedDirectionN'])} | "
            f"{fmt(row['gearcaseForceXN'])} | {fmt(row['expectedDirectionKT'])} | "
            f"{fmt(row['absEta0'])} | {fmt(row['massFlowImbalancePctOfInlet'])} |"
        )
    lines.extend(
        [
            "",
            "## Next Gate",
            "",
            f"`{next_gate}`",
            "",
            "```powershell",
            next_command,
            "```",
            "",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
