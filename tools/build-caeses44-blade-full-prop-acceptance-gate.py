import argparse
import csv
import json
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def get_nested(data, keys, default=None):
    cur = data
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def as_float(value, default=None):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def fmt(value, digits=6):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.{digits}g}"
    return str(value)


def round_float(value, digits=6):
    value = as_float(value)
    if value is None:
        return None
    return round(value, digits)


def vector_x(value):
    if isinstance(value, list) and value:
        return as_float(value[0])
    return None


def coeffs_for(report):
    return report.get("coefficients") if isinstance(report, dict) else {}


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def group_row(name, report, total_fx_abs, total_mx_abs):
    coeffs = coeffs_for(report)
    fx = vector_x(report.get("force"))
    mx = as_float(report.get("momentXNm"))
    thrust_share = as_float(report.get("fractionOfTotalFx"))
    torque_share = as_float(report.get("fractionOfTotalMomentX"))
    if thrust_share is None and total_fx_abs and fx is not None:
        thrust_share = abs(fx) / total_fx_abs
    if torque_share is None and total_mx_abs and mx is not None:
        torque_share = abs(mx) / total_mx_abs
    return {
        "group": name,
        "surfaces": " ".join(report.get("surfaces", [])) if isinstance(report.get("surfaces"), list) else report.get("surfaces"),
        "forceX_N": fx,
        "momentX_Nm": mx,
        "absKT": as_float(coeffs.get("absKTFromFx")),
        "rawKT": as_float(coeffs.get("rawKTFromFx")),
        "absKQ": as_float(coeffs.get("absKQFromMx")),
        "rawKQ": as_float(coeffs.get("rawKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "thrustSharePct": 100.0 * thrust_share if thrust_share is not None else None,
        "torqueSharePct": 100.0 * torque_share if torque_share is not None else None,
    }


def monitor_rows(summary, cumulative_offset):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        coeffs = sample.get("coefficients") or {}
        load = sample.get("loadingHealth") or {}
        y_plus = load.get("yPlus") or {}
        rows.append(
            {
                "cumulativeIteration": cumulative_offset + int(sample.get("iteration", 0)),
                "segmentIteration": sample.get("iteration"),
                "forceX_N": vector_x(coeffs.get("forceVectorN")),
                "momentX_Nm": as_float(coeffs.get("momentXNm")),
                "absKT": as_float(coeffs.get("absKTFromFx")),
                "rawKT": as_float(coeffs.get("rawKTFromFx")),
                "absKQ": as_float(coeffs.get("absKQFromMx")),
                "rawKQ": as_float(coeffs.get("rawKQFromMx")),
                "absEta0": as_float(coeffs.get("absEta0")),
                "massImbalancePct": as_float(sample.get("massFlowImbalancePctOfInlet")),
                "yPlusP95": as_float(y_plus.get("p95")),
                "pressureRangePa": as_float(load.get("pressureRangePa")),
            }
        )
    return rows


def pct_delta(a, b):
    a = as_float(a)
    b = as_float(b)
    if a is None or b in (None, 0.0):
        return None
    return 100.0 * (a - b) / b


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mrf-summary", required=True)
    parser.add_argument("--out-stem", default="plans/CAESES44_USER_TIP015_BLADE_FULL_PROP_ACCEPTANCE_GATE_20260530")
    parser.add_argument("--cumulative-iteration-offset", type=int, default=0)
    parser.add_argument("--max-total-eta", type=float, default=1.0)
    parser.add_argument("--max-blade-eta", type=float, default=1.0)
    parser.add_argument("--max-hub-thrust-share-pct", type=float, default=5.0)
    parser.add_argument("--max-hub-low-torque-share-pct", type=float, default=2.0)
    parser.add_argument("--max-mass-imbalance-pct", type=float, default=0.1)
    parser.add_argument("--max-yplus-p95-wall-function", type=float, default=300.0)
    parser.add_argument("--max-last-kt-delta-pct", type=float, default=1.0)
    args = parser.parse_args()

    summary = read_json(args.mrf_summary)
    reports = summary.get("reports") or {}
    zone_map = summary.get("boundaryZoneMap") or {}
    group_reports = reports.get("propWallGroupReports") or {}
    total_coeffs = reports.get("coefficients") or summary.get("forceMomentCoefficients") or {}
    total_fx = vector_x(total_coeffs.get("forceVectorN"))
    total_mx = as_float(total_coeffs.get("momentXNm"))
    total_fx_abs = abs(total_fx) if total_fx is not None else None
    total_mx_abs = abs(total_mx) if total_mx is not None else None
    blade_report = group_reports.get("blade") or {}
    hub_report = group_reports.get("hub") or {}
    load = reports.get("loadingHealth") or {}
    y_plus = load.get("yPlus") or {}
    samples = monitor_rows(summary, args.cumulative_iteration_offset)

    total_row = {
        "group": "total_prop",
        "surfaces": " ".join(zone_map.get("propWalls") or []),
        "forceX_N": total_fx,
        "momentX_Nm": total_mx,
        "absKT": as_float(total_coeffs.get("absKTFromFx")),
        "rawKT": as_float(total_coeffs.get("rawKTFromFx")),
        "absKQ": as_float(total_coeffs.get("absKQFromMx")),
        "rawKQ": as_float(total_coeffs.get("rawKQFromMx")),
        "absEta0": as_float(total_coeffs.get("absEta0")),
        "thrustSharePct": 100.0,
        "torqueSharePct": 100.0,
    }
    blade_row = group_row("blade", blade_report, total_fx_abs, total_mx_abs)
    hub_row = group_row("hub", hub_report, total_fx_abs, total_mx_abs)

    last_sample = samples[-1] if samples else {}
    prev_sample = samples[-2] if len(samples) >= 2 else {}
    last_kt_delta_pct = pct_delta(last_sample.get("absKT"), prev_sample.get("absKT"))

    checks = {
        "summarySuccess": bool(summary.get("success")),
        "hasBladeHubGroups": bool(blade_report and hub_report),
        "massBalanceOk": as_float(reports.get("massFlowImbalancePctOfInlet"), 999.0) <= args.max_mass_imbalance_pct,
        "totalEtaPhysical": total_row["absEta0"] is not None and 0.0 < total_row["absEta0"] <= args.max_total_eta,
        "bladeEtaPhysical": blade_row["absEta0"] is not None and 0.0 < blade_row["absEta0"] <= args.max_blade_eta,
        "hubAxialLoadSmall": hub_row["thrustSharePct"] is not None and abs(hub_row["thrustSharePct"]) <= args.max_hub_thrust_share_pct,
        "hubLowTorqueContamination": (
            hub_row["thrustSharePct"] is not None
            and hub_row["torqueSharePct"] is not None
            and abs(hub_row["thrustSharePct"]) > args.max_hub_thrust_share_pct
            and abs(hub_row["torqueSharePct"]) <= args.max_hub_low_torque_share_pct
        ),
        "wallFunctionYplusOk": as_float(y_plus.get("p95"), 999999.0) <= args.max_yplus_p95_wall_function,
        "loadTrendSettled": last_kt_delta_pct is not None and abs(last_kt_delta_pct) <= args.max_last_kt_delta_pct,
    }

    full_prop_ready = all(
        [
            checks["summarySuccess"],
            checks["hasBladeHubGroups"],
            checks["massBalanceOk"],
            checks["totalEtaPhysical"],
            checks["hubAxialLoadSmall"],
            checks["wallFunctionYplusOk"],
            checks["loadTrendSettled"],
        ]
    )
    blade_only_screening_ready = all(
        [
            checks["summarySuccess"],
            checks["hasBladeHubGroups"],
            checks["massBalanceOk"],
            checks["bladeEtaPhysical"],
            checks["wallFunctionYplusOk"],
            checks["loadTrendSettled"],
        ]
    )

    if full_prop_ready:
        status = "FULL_PROP_READY_FOR_REFERENCE_COMPARISON"
        decision = "Full propeller force accounting is physically plausible; compare against a reference series/OpenProp target before DOE."
    elif blade_only_screening_ready and checks["hubLowTorqueContamination"]:
        status = "BLADE_ONLY_INTERIM_METRIC_HUB_CONTAMINATED"
        decision = "Blade-only force accounting is plausible, but full-prop coefficients are contaminated by hub axial load; fix or exclude hub load before DOE."
    elif checks["hubLowTorqueContamination"]:
        status = "DOE_BLOCKED_HUB_AXIAL_LOAD_CONTAMINATION"
        decision = "Hub axial force is too large relative to hub torque; do not use full-prop coefficients for optimization."
    else:
        status = "DOE_BLOCKED_BASELINE_NOT_PHYSICAL"
        decision = "The case is not a valid optimization baseline; repair force accounting, mesh, or geometry before DOE."

    metric_rows = []
    for name, row in (("total_prop", total_row), ("blade", blade_row), ("hub", hub_row)):
        metric_rows.append(
            {
                "rowType": "load_group",
                "name": name,
                "status": status,
                "forceX_N": round_float(row.get("forceX_N"), 6),
                "momentX_Nm": round_float(row.get("momentX_Nm"), 6),
                "absKT": round_float(row.get("absKT"), 6),
                "rawKT": round_float(row.get("rawKT"), 6),
                "absKQ": round_float(row.get("absKQ"), 6),
                "rawKQ": round_float(row.get("rawKQ"), 6),
                "absEta0": round_float(row.get("absEta0"), 6),
                "thrustSharePct": round_float(row.get("thrustSharePct"), 4),
                "torqueSharePct": round_float(row.get("torqueSharePct"), 4),
                "surfaces": row.get("surfaces"),
            }
        )
    for key, ok in checks.items():
        metric_rows.append(
            {
                "rowType": "check",
                "name": key,
                "status": "pass" if ok else "fail",
                "forceX_N": "",
                "momentX_Nm": "",
                "absKT": "",
                "rawKT": "",
                "absKQ": "",
                "rawKQ": "",
                "absEta0": "",
                "thrustSharePct": "",
                "torqueSharePct": "",
                "surfaces": "",
            }
        )
    for row in samples:
        metric_rows.append(
            {
                "rowType": "monitor",
                "name": row.get("cumulativeIteration"),
                "status": status,
                "forceX_N": round_float(row.get("forceX_N"), 6),
                "momentX_Nm": round_float(row.get("momentX_Nm"), 6),
                "absKT": round_float(row.get("absKT"), 6),
                "rawKT": round_float(row.get("rawKT"), 6),
                "absKQ": round_float(row.get("absKQ"), 6),
                "rawKQ": round_float(row.get("rawKQ"), 6),
                "absEta0": round_float(row.get("absEta0"), 6),
                "thrustSharePct": "",
                "torqueSharePct": "",
                "surfaces": "",
            }
        )

    output = {
        "status": status,
        "decision": decision,
        "sourceSummary": str(Path(args.mrf_summary)),
        "runDir": str(Path(args.mrf_summary).parent),
        "caseDataPath": summary.get("caseDataPath"),
        "operatingPoint": summary.get("operatingPointName"),
        "cumulativeIterationOffset": args.cumulative_iteration_offset,
        "thresholds": {
            "maxTotalEta": args.max_total_eta,
            "maxBladeEta": args.max_blade_eta,
            "maxHubThrustSharePct": args.max_hub_thrust_share_pct,
            "maxHubLowTorqueSharePct": args.max_hub_low_torque_share_pct,
            "maxMassImbalancePct": args.max_mass_imbalance_pct,
            "maxYplusP95WallFunction": args.max_yplus_p95_wall_function,
            "maxLastKtDeltaPct": args.max_last_kt_delta_pct,
        },
        "checks": checks,
        "loadGroups": {
            "totalProp": total_row,
            "blade": blade_row,
            "hub": hub_row,
        },
        "monitorSamples": samples,
        "lastKtDeltaPct": last_kt_delta_pct,
        "massFlowImbalancePctOfInlet": reports.get("massFlowImbalancePctOfInlet"),
        "yPlus": y_plus,
        "boundaryZoneMap": {
            "propWalls": zone_map.get("propWalls"),
            "propBladeWalls": zone_map.get("propBladeWalls"),
            "propHubWalls": zone_map.get("propHubWalls"),
            "classification": get_nested(zone_map, ["selectionEvidence", "propWallGroupClassification"]),
        },
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    write_csv(csv_path, metric_rows)

    lines = [
        "# CAESES44 User Tip015 Blade/Full-Prop Acceptance Gate - 2026-05-30",
        "",
        "## Decision",
        "",
        f"`{status}`.",
        "",
        decision,
        "",
        "## Source",
        "",
        f"- Summary: `{Path(args.mrf_summary)}`",
        f"- Run directory: `{Path(args.mrf_summary).parent}`",
        f"- Case/data: `{summary.get('caseDataPath')}`",
        f"- Operating point: `{summary.get('operatingPointName')}`",
        "",
        "## Load Accounting",
        "",
        "| Group | Fx N | Mx N-m | abs KT | raw KQ | abs eta0 | Thrust Share % | Torque Share % | Surfaces |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in (total_row, blade_row, hub_row):
        lines.append(
            "| `{group}` | `{fx}` | `{mx}` | `{kt}` | `{kq}` | `{eta}` | `{ts}` | `{qs}` | `{surfaces}` |".format(
                group=row["group"],
                fx=fmt(row.get("forceX_N")),
                mx=fmt(row.get("momentX_Nm")),
                kt=fmt(row.get("absKT")),
                kq=fmt(row.get("rawKQ")),
                eta=fmt(row.get("absEta0")),
                ts=fmt(row.get("thrustSharePct")),
                qs=fmt(row.get("torqueSharePct")),
                surfaces=row.get("surfaces") or "",
            )
        )
    lines += [
        "",
        "## Checks",
        "",
        "| Check | Result |",
        "|---|---:|",
    ]
    for key, ok in checks.items():
        lines.append(f"| `{key}` | `{'PASS' if ok else 'FAIL'}` |")
    lines += [
        "",
        "## Monitor Tail",
        "",
        "| Cum Iter | Fx N | Mx N-m | abs KT | raw KQ | abs eta0 | Mass Imbalance % | y+ p95 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in samples[-6:]:
        lines.append(
            "| `{it}` | `{fx}` | `{mx}` | `{kt}` | `{kq}` | `{eta}` | `{mass}` | `{yp}` |".format(
                it=row.get("cumulativeIteration"),
                fx=fmt(row.get("forceX_N")),
                mx=fmt(row.get("momentX_Nm")),
                kt=fmt(row.get("absKT")),
                kq=fmt(row.get("rawKQ")),
                eta=fmt(row.get("absEta0")),
                mass=fmt(row.get("massImbalancePct")),
                yp=fmt(row.get("yPlusP95")),
            )
        )
    lines += [
        "",
        "## Interpretation",
        "",
        "The separate wall groups are now usable for QA, but full-prop performance remains rejected when total `eta0 > 1` or when the hub produces meaningful axial force with negligible torque. In an open-water propeller coefficient set, that hub/nacelle axial load must be intentionally included as an appendage/system metric or excluded from propeller-only performance.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        "Do not start DOE/RSO from a coefficient set whose full-prop efficiency is above unity or whose hub/nacelle contributes large non-propulsive axial load. Use blade-only and full-geometry coefficients side by side until the hub/gearcase modeling decision is explicit, then validate against reference open-water data before response-surface optimization.",
        "",
        "## Next Step",
        "",
        "For the current flat-face hub with center hole, build a comparison branch that either suppresses/excludes hub axial load from propeller coefficients or replaces the hub environment with a realistic outboard hub/gearcase/nacelle treatment, then rerun this gate before DOE.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
