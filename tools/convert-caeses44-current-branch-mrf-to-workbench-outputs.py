import argparse
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
STATUS_PATH = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
CONTRACT_PATH = PLANS / "CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.json"
GATE_PATH = PLANS / "CAESES44_CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_20260531.json"
DEFAULT_OUT_DIR = PLANS / "CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_PREVIEW_20260531"


def read_json(path):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def listify(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def as_float(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def first_number(value):
    if isinstance(value, (list, tuple)) and value:
        return as_float(value[0])
    return as_float(value)


def force_x(row):
    return first_number((row or {}).get("force"))


def moment_x(row):
    return as_float((row or {}).get("momentXNm"))


def final_reports(summary):
    reports = summary.get("reports")
    if isinstance(reports, dict) and reports:
        return reports
    samples = summary.get("monitorSamples") or []
    for sample in reversed(samples):
        if isinstance(sample, dict) and sample:
            return sample
    return {}


def operating_point(summary, contract):
    contract_op = contract.get("operatingPoint") or {}
    diameter_m = as_float(summary.get("diameterM")) or as_float(contract.get("diameterM")) or as_float(contract_op.get("diameterM")) or 0.381
    rho = as_float(summary.get("rho")) or 998.2
    n_rev_s = as_float(summary.get("nRevS"))
    if n_rev_s is None:
        omega = as_float(summary.get("omegaRadS"))
        if omega is not None:
            n_rev_s = omega / (2.0 * math.pi)
    if n_rev_s is None:
        prop_rpm = as_float(contract.get("propRpm")) or as_float(contract_op.get("propRpm")) or 1520.0
        n_rev_s = prop_rpm / 60.0
    advance_speed_ms = as_float(summary.get("inletVelocityMS")) or as_float(contract.get("advanceSpeedMS")) or as_float(contract_op.get("advanceSpeedMS")) or 12.96376
    return {
        "diameterM": diameter_m,
        "rho": rho,
        "nRevS": n_rev_s,
        "propRpm": 60.0 * n_rev_s,
        "advanceSpeedMS": advance_speed_ms,
    }


def coefficient_values(thrust_n, torque_nm, op):
    if thrust_n is None or torque_nm is None:
        return {"KT": None, "KQ": None, "eta0": None}
    denom_t = op["rho"] * (op["nRevS"] ** 2) * (op["diameterM"] ** 4)
    denom_q = op["rho"] * (op["nRevS"] ** 2) * (op["diameterM"] ** 5)
    kt = thrust_n / denom_t if denom_t else None
    kq = torque_nm / denom_q if denom_q else None
    eta = op["advanceSpeedMS"] * thrust_n / (2.0 * math.pi * op["nRevS"] * torque_nm) if op["nRevS"] and torque_nm else None
    return {"KT": kt, "KQ": kq, "eta0": eta}


def group_reports(reports):
    installed = reports.get("installedWallGroupReports") or {}
    prop_group = installed.get("prop_coefficient") or {}
    gearcase_group = installed.get("gearcase") or {}
    full_system_group = installed.get("full_system") or {}
    if not prop_group:
        prop_group = {
            "available": bool(reports.get("force") and reports.get("momentXNm") is not None),
            "surfaces": reports.get("propWalls") or [],
            "force": reports.get("force"),
            "momentXNm": reports.get("momentXNm"),
            "coefficients": reports.get("coefficients") or {},
        }
    return prop_group, gearcase_group, full_system_group


def prop_values_from_reports(reports, op):
    prop_group, gearcase_group, full_system_group = group_reports(reports)
    prop_fx = force_x(prop_group)
    prop_mx = moment_x(prop_group)
    if prop_fx is None:
        prop_fx = force_x(reports)
    if prop_mx is None:
        prop_mx = moment_x(reports)

    thrust_n = abs(prop_fx) if prop_fx is not None else None
    torque_nm = abs(prop_mx) if prop_mx is not None else None
    coeffs = dict((prop_group.get("coefficients") or reports.get("coefficients") or {}))
    kt = as_float(coeffs.get("absKTFromFx")) or as_float(coeffs.get("expectedDirectionKT")) or as_float(coeffs.get("rawKTFromFx"))
    kq = as_float(coeffs.get("absKQFromMx")) or as_float(coeffs.get("rawKQFromMx"))
    eta = as_float(coeffs.get("absEta0")) or as_float(coeffs.get("rawEta0"))
    if kt is None or kq is None or eta is None:
        computed = coefficient_values(thrust_n, torque_nm, op)
        kt = kt if kt is not None else computed["KT"]
        kq = kq if kq is not None else computed["KQ"]
        eta = eta if eta is not None else computed["eta0"]
    if kt is not None:
        kt = abs(kt)
    if kq is not None:
        kq = abs(kq)
    if eta is not None:
        eta = abs(eta)

    gearcase_fx = force_x(gearcase_group)
    full_system_fx = force_x(full_system_group)
    if full_system_fx is None and prop_fx is not None and gearcase_fx is not None:
        full_system_fx = prop_fx + gearcase_fx

    return {
        "propGroup": prop_group,
        "gearcaseGroup": gearcase_group,
        "fullSystemGroup": full_system_group,
        "rawPropForceX": prop_fx,
        "rawPropMomentX": prop_mx,
        "propThrustN": thrust_n,
        "propTorqueNm": torque_nm,
        "KT": kt,
        "KQ": kq,
        "eta0": eta,
        "gearcaseAxialN": gearcase_fx,
        "installedTotalAxialN": full_system_fx,
    }


def load_flatness_percent(summary, op):
    samples = summary.get("monitorSamples") or []
    if len(samples) < 3:
        return None
    window = samples[-min(5, len(samples)) :]
    thrusts = []
    torques = []
    for sample in window:
        values = prop_values_from_reports(sample, op)
        if values["propThrustN"] is not None:
            thrusts.append(values["propThrustN"])
        if values["propTorqueNm"] is not None:
            torques.append(values["propTorqueNm"])
    spreads = []
    for series in (thrusts, torques):
        if len(series) >= 3:
            denom = max(abs(series[-1]), 1.0e-12)
            spreads.append(100.0 * (max(series) - min(series)) / denom)
    return max(spreads) if spreads else None


def pressure_margin(reports):
    loading = reports.get("loadingHealth") or {}
    for key in ("minPressureMarginPa", "minimumPressureMarginPa", "cavitationPressureMarginPa"):
        value = as_float(loading.get(key))
        if value is not None:
            return value
    pressure = loading.get("pressurePa") or {}
    return as_float(pressure.get("min"))


def yplus_p95(reports, group_name):
    groups = reports.get("installedWallGroupReports") or {}
    group = groups.get(group_name) or {}
    for candidate in (
        ((group.get("loadingHealth") or {}).get("yPlus") or {}).get("p95"),
        ((group.get("wallQuality") or {}).get("yPlus") or {}).get("p95"),
        group.get("yPlusP95"),
    ):
        value = as_float(candidate)
        if value is not None:
            return value
    if group_name == "prop_coefficient":
        loading = reports.get("loadingHealth") or {}
        value = as_float((loading.get("yPlus") or {}).get("p95"))
        if value is not None:
            return value
    return None


def gearcase_excluded(reports):
    accounting = reports.get("installedLoadAccounting") or {}
    prop_surfaces = set(accounting.get("propCoefficientSurfaces") or [])
    shaft_surfaces = set(accounting.get("shaftTorqueSurfaces") or [])
    gearcase_surfaces = set(accounting.get("gearcaseWallSurfaces") or [])
    if not gearcase_surfaces:
        return False
    if accounting.get("gearcaseIncludedInShaftTorque") is not False:
        return False
    return gearcase_surfaces.isdisjoint(prop_surfaces) and gearcase_surfaces.isdisjoint(shaft_surfaces)


def build_history_rows(summary, op):
    prop_rows = []
    gearcase_rows = []
    quality_rows = []
    for sample in summary.get("monitorSamples") or []:
        reports = sample if isinstance(sample, dict) else {}
        values = prop_values_from_reports(reports, op)
        iteration = reports.get("iteration")
        prop_rows.append(
            {
                "iteration": iteration,
                "O01_PROP_THRUST_N": values["propThrustN"],
                "O02_PROP_TORQUE_NM": values["propTorqueNm"],
                "O03_KT_PROP_ONLY": values["KT"],
                "O04_KQ_PROP_ONLY": values["KQ"],
                "O05_ETA0_PROP_ONLY": values["eta0"],
            }
        )
        gearcase_rows.append(
            {
                "iteration": iteration,
                "O06_GEARCASE_AXIAL_N": values["gearcaseAxialN"],
                "O07_INSTALLED_TOTAL_AXIAL_N": values["installedTotalAxialN"],
            }
        )
        quality_rows.append(
            {
                "iteration": iteration,
                "O08_MASS_IMBALANCE_PCT": as_float(reports.get("massFlowImbalancePctOfInlet")),
                "O09_LOAD_FLATNESS_PCT": "",
                "O10_PROP_YPLUS_P95": yplus_p95(reports, "prop_coefficient"),
                "O11_GEARCASE_YPLUS_P95": yplus_p95(reports, "gearcase"),
                "O12_MIN_PRESSURE_MARGIN": pressure_margin(reports),
            }
        )
    return prop_rows, gearcase_rows, quality_rows


def reject_reasons(summary, status, reports, values, row, mrf_summary_path):
    reasons = []
    if not mrf_summary_path:
        reasons.append("missing converged MRF summary")
    if mrf_summary_path and not summary:
        reasons.append("missing converged MRF summary")
    if summary and summary.get("success") is not True:
        reasons.append("MRF summary did not report success")
    if status.get("currentSourceEvidenceFresh") is not True:
        reasons.append("current CAESES source evidence is not fresh")
    if summary and not gearcase_excluded(reports):
        reasons.append("gearcase_wall merged with prop report surfaces")
    eta = as_float(row.get("O05_ETA0_PROP_ONLY"))
    if eta is None or eta <= 0.0 or eta > 1.0:
        reasons.append("eta0 > 1.0 or eta0 <= 0.0")
    kq = as_float(row.get("O04_KQ_PROP_ONLY"))
    if kq is None or kq <= 0.0:
        reasons.append("KQ <= 0")
    mass = as_float(row.get("O08_MASS_IMBALANCE_PCT"))
    if mass is None or mass > 0.5:
        reasons.append("mass imbalance > 0.5%")
    flatness = as_float(row.get("O09_LOAD_FLATNESS_PCT"))
    if flatness is None or flatness > 2.0:
        reasons.append("load flatness > 2%")
    if summary and (values["gearcaseAxialN"] is None or values["installedTotalAxialN"] is None):
        reasons.append("missing prop-only and gearcase load separation")
    if row.get("O10_PROP_YPLUS_P95") in (None, "") or row.get("O11_GEARCASE_YPLUS_P95") in (None, ""):
        reasons.append("missing y+ metrics")
    return reasons


def build_output_package(summary, contract, gate, status, design_point_id, mrf_summary_path=""):
    summary = summary or {}
    reports = final_reports(summary)
    op = operating_point(summary, contract)
    values = prop_values_from_reports(reports, op)
    mass_imbalance = as_float(reports.get("massFlowImbalancePctOfInlet"))
    flatness = load_flatness_percent(summary, op)
    prop_yplus = yplus_p95(reports, "prop_coefficient")
    gearcase_yplus = yplus_p95(reports, "gearcase")
    min_pressure = pressure_margin(reports)

    row = {
        "designPointId": design_point_id,
        "sourceMrfSummary": mrf_summary_path,
        "sourceFdbLastWriteUtc": status.get("sourceProjectLastWriteUtcLatestPreflight")
        or status.get("latestPostsaveFdbLastWriteUtc")
        or "",
        "O01_PROP_THRUST_N": values["propThrustN"],
        "O02_PROP_TORQUE_NM": values["propTorqueNm"],
        "O03_KT_PROP_ONLY": values["KT"],
        "O04_KQ_PROP_ONLY": values["KQ"],
        "O05_ETA0_PROP_ONLY": values["eta0"],
        "O06_GEARCASE_AXIAL_N": values["gearcaseAxialN"],
        "O07_INSTALLED_TOTAL_AXIAL_N": values["installedTotalAxialN"],
        "O08_MASS_IMBALANCE_PCT": mass_imbalance,
        "O09_LOAD_FLATNESS_PCT": flatness,
        "O10_PROP_YPLUS_P95": prop_yplus,
        "O11_GEARCASE_YPLUS_P95": gearcase_yplus,
        "O12_MIN_PRESSURE_MARGIN": min_pressure,
        "C01_ETA0_LE_1": values["eta0"],
        "C02_KQ_POSITIVE": values["KQ"],
        "C03_MASS_IMBALANCE_MAX": mass_imbalance,
        "C04_LOAD_FLATNESS_MAX": flatness,
        "C05_GEARCASE_EXCLUDED": gearcase_excluded(reports),
    }
    reasons = reject_reasons(summary, status, reports, values, row, mrf_summary_path)
    row["rowStatus"] = "rejected" if reasons else "accepted"
    row["rowRejectReason"] = "; ".join(dict.fromkeys(reasons))

    prop_history, gearcase_history, quality_history = build_history_rows(summary, op)
    if quality_history and flatness is not None:
        quality_history[-1]["O09_LOAD_FLATNESS_PCT"] = flatness

    audit = {
        "status": "WORKBENCH_OUTPUT_ROW_ACCEPTED" if not reasons else "WORKBENCH_OUTPUT_ROW_REJECTED",
        "generatedAtUtc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "designPointId": design_point_id,
        "mrfSummary": mrf_summary_path,
        "sourceProject": status.get("sourceProject") or contract.get("sourceProject", ""),
        "outputObjectiveContract": str(CONTRACT_PATH),
        "outputExtractionGate": str(GATE_PATH),
        "operatingPoint": op,
        "row": row,
        "rejectReasons": reasons,
        "rawAudit": {
            "rawPropForceX": values["rawPropForceX"],
            "rawPropMomentX": values["rawPropMomentX"],
            "propSurfaces": values["propGroup"].get("surfaces"),
            "gearcaseSurfaces": values["gearcaseGroup"].get("surfaces"),
            "fullSystemSurfaces": values["fullSystemGroup"].get("surfaces"),
            "installedLoadAccounting": reports.get("installedLoadAccounting") or {},
        },
        "reportFiles": [row.get("name") for row in gate.get("reportFiles") or []],
        "industryDecision": gate.get("industryDecision", ""),
    }
    return {
        "audit": audit,
        "workbenchRows": [row],
        "propHistory": prop_history,
        "gearcaseHistory": gearcase_history,
        "qualityHistory": quality_history,
    }


def write_output_package(package, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "workbench_outputs.json").write_text(json.dumps(package["audit"], indent=2), encoding="ascii")
    write_csv(out_dir / "workbench_outputs.csv", package["workbenchRows"])
    write_csv(out_dir / "prop_load_history.csv", package["propHistory"])
    write_csv(out_dir / "gearcase_load_history.csv", package["gearcaseHistory"])
    write_csv(out_dir / "quality_history.csv", package["qualityHistory"])
    return out_dir


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mrf-summary", default="")
    parser.add_argument("--design-point-id", default="DP_PENDING_CONVERGED_MRF")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    args = parser.parse_args()

    contract = read_json(CONTRACT_PATH)
    gate = read_json(GATE_PATH)
    status = read_json(STATUS_PATH)
    mrf_summary_path = str(Path(args.mrf_summary).resolve()) if args.mrf_summary else ""
    summary = read_json(mrf_summary_path) if mrf_summary_path and Path(mrf_summary_path).exists() else {}
    package = build_output_package(summary, contract, gate, status, args.design_point_id, mrf_summary_path)
    out_dir = write_output_package(package, args.out_dir)
    print(
        json.dumps(
            {
                "status": package["audit"]["status"],
                "rowStatus": package["workbenchRows"][0]["rowStatus"],
                "rowRejectReason": package["workbenchRows"][0]["rowRejectReason"],
                "outDir": str(out_dir),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
