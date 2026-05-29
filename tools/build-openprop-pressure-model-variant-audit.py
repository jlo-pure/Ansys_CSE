import argparse
import csv
import json
from pathlib import Path


REQUIRED_WALL_FIELDS = {
    "cell-volume",
    "cell-wall-distance",
    "orthogonal-quality",
    "pressure",
    "velocity-magnitude",
    "y-plus",
}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def delta(variant, baseline):
    variant = as_float(variant)
    baseline = as_float(baseline)
    if variant is None or baseline is None:
        return None
    return variant - baseline


def pct_delta(variant, baseline):
    variant = as_float(variant)
    baseline = as_float(baseline)
    if variant is None or baseline in (None, 0.0):
        return None
    return 100.0 * (variant - baseline) / abs(baseline)


def ratio(variant, baseline):
    variant = as_float(variant)
    baseline = as_float(baseline)
    if variant is None or baseline in (None, 0.0):
        return None
    return variant / baseline


def reduction_pct(variant, baseline):
    value_ratio = ratio(variant, baseline)
    if value_ratio is None:
        return None
    return 100.0 * (1.0 - value_ratio)


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with output.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def find_row(rows, **criteria):
    for row in rows:
        if all(str(row.get(key)) == str(value) for key, value in criteria.items()):
            return row
    return {}


def section_openprop_torque(section_rows, r_min, r_max):
    torque = 0.0
    for row in section_rows:
        rc = as_float(row.get("rc"))
        dr = as_float(row.get("drOverR"))
        if rc is None or dr is None:
            continue
        lo = rc - 0.5 * dr
        hi = rc + 0.5 * dr
        span = hi - lo
        if span <= 0.0:
            continue
        overlap = max(0.0, min(hi, r_max) - max(lo, r_min))
        if overlap <= 0.0:
            continue
        torque += as_float(row.get("openPropSectorTorqueNm"), 0.0) * overlap / span
    return torque


def nested_get(data, keys, default=None):
    current = data
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def report_value(report):
    if isinstance(report, list) and report:
        return report[0]
    if isinstance(report, dict):
        value = report.get("value")
        if isinstance(value, list) and value:
            return value[0]
    return None


def final_mrf_case(label, summary, run_summary):
    reports = summary.get("reports") or {}
    coeffs = summary.get("forceMomentCoefficients") or reports.get("coefficients") or {}
    solution_methods = (summary.get("setupState") or {}).get("solutionMethods") or {}
    pressure_scheme = nested_get(
        solution_methods,
        ["spatial_discretization", "discretization_scheme", "pressure"],
    )
    momentum_scheme = nested_get(
        solution_methods,
        ["spatial_discretization", "discretization_scheme", "mom"],
    )
    implicit_bodyforce = nested_get(
        solution_methods,
        ["expert", "implicit_bodyforce_treatment"],
    )
    prop_walls = reports.get("propWalls") or []
    metrics = {
        "caseLabel": label,
        "summarySuccess": summary.get("success"),
        "runExitCode": run_summary.get("ExitCode"),
        "runTimedOut": run_summary.get("TimedOut"),
        "runDurationSec": run_summary.get("DurationSec"),
        "sourceMode": summary.get("sourceMode"),
        "processorCount": summary.get("processorCount"),
        "iterations": summary.get("iterations"),
        "chunkIterations": summary.get("chunkIterations"),
        "pressureSchemeRequest": summary.get("pressureSchemeRequest"),
        "momentumSchemeRequest": summary.get("momentumSchemeRequest"),
        "implicitBodyforceTreatmentRequest": summary.get(
            "implicitBodyforceTreatmentRequest"
        ),
        "pressureSchemeApplied": pressure_scheme,
        "momentumSchemeApplied": momentum_scheme,
        "implicitBodyforceTreatmentApplied": implicit_bodyforce,
        "velocityFormulation": summary.get("velocityFormulation"),
        "viscousModelRequest": summary.get("viscousModelRequest"),
        "propWallMode": summary.get("propWallMode"),
        "propWallCount": len(prop_walls),
        "errorCount": len(summary.get("errors") or []),
        "warningCount": len(summary.get("warnings") or []),
        "forceXN": report_value(reports.get("forceXReport")),
        "momentXNm": reports.get("momentXNm"),
        "momentYNm": reports.get("momentYNm"),
        "momentZNm": reports.get("momentZNm"),
        "absKT": coeffs.get("absKTFromFx"),
        "absKQ": coeffs.get("absKQFromMx"),
        "absEta0": coeffs.get("absEta0"),
        "massFlowInletKgS": reports.get("massFlowInlet"),
        "massFlowOutletKgS": reports.get("massFlowOutlet"),
        "massFlowImbalancePctOfInlet": reports.get("massFlowImbalancePctOfInlet"),
        "wallYPlusAreaWeightedMean": nested_get(
            reports,
            ["wallFieldDiagnostics", "y-plus", "combined", "stats", "areaWeightedMean"],
        ),
        "wallPressureRangePa": nested_get(
            reports,
            ["wallFieldDiagnostics", "pressure", "combined", "stats", "range"],
        ),
    }
    metrics["casePass"] = (
        metrics["summarySuccess"] is True
        and metrics["runExitCode"] == 0
        and metrics["runTimedOut"] is False
        and metrics["processorCount"] == 6
        and metrics["errorCount"] == 0
        and metrics["warningCount"] == 0
        and metrics["propWallCount"] == 9
        and as_float(metrics["momentXNm"]) is not None
        and as_float(metrics["absKQ"]) is not None
        and as_float(metrics["absKT"]) is not None
    )
    return metrics


def wall_lobe_case(label, summary, run_summary, openprop_50_90_torque):
    band_rows = summary.get("bandRows") or []
    pair_rows = summary.get("sidePairRows") or []
    preferred = summary.get("preferredBand") or find_row(
        band_rows,
        sampleGroup="all_wall",
        label="blade_50_to_90R",
    )
    negative_band = find_row(
        band_rows,
        sampleGroup="negative_nTheta",
        label="blade_50_to_90R",
    )
    positive_band = find_row(
        band_rows,
        sampleGroup="positive_nTheta",
        label="blade_50_to_90R",
    )
    highest_delta = summary.get("highestPressureDeltaBin") or max(
        [row for row in pair_rows if row.get("label") == "blade_50_to_90R"],
        key=lambda row: as_float(row.get("highMinusLowPressurePa"), -1.0e99),
        default={},
    )
    preferred_moment = as_float(preferred.get("pressureMomentXNm"))
    negative_pressure = as_float(negative_band.get("pressurePaAreaWeighted"))
    positive_pressure = as_float(positive_band.get("pressurePaAreaWeighted"))
    field_names = (summary.get("fieldDataInfo") or {}).get("fields") or []
    prop_walls_requested = summary.get("propWallsRequested") or []
    prop_walls_used = summary.get("propWallsUsed") or prop_walls_requested
    diagnostics = {
        "caseLabel": label,
        "summarySuccess": summary.get("success"),
        "runExitCode": run_summary.get("ExitCode"),
        "runTimedOut": run_summary.get("TimedOut"),
        "runDurationSec": run_summary.get("DurationSec"),
        "sourceMode": summary.get("sourceMode"),
        "caseDataPath": summary.get("caseDataPath"),
        "caseDataExists": summary.get("caseDataExists"),
        "processorCount": summary.get("processorCount"),
        "errorCount": len(summary.get("errors") or []),
        "warningCount": len(summary.get("warnings") or []),
        "fieldErrorCount": len(summary.get("fieldErrors") or []),
        "fieldNames": field_names,
        "propWallsRequestedCount": len(prop_walls_requested),
        "propWallsUsedCount": len(prop_walls_used),
        "missingRequestedPropWallCount": len(summary.get("missingRequestedPropWalls") or []),
        "bandRowCount": len(band_rows),
        "angularRowCount": len(summary.get("angularRows") or []),
        "sidePairRowCount": len(pair_rows),
        "preferredPressureMomentXNm": preferred_moment,
        "openPropSectorTorque50To90Nm": openprop_50_90_torque,
        "preferredAbsPressureMomentVsOpenProp50To90Torque": (
            abs(preferred_moment) / abs(openprop_50_90_torque)
            if preferred_moment is not None and openprop_50_90_torque
            else None
        ),
        "preferredPressurePaAreaWeighted": preferred.get("pressurePaAreaWeighted"),
        "preferredYPlusAreaWeighted": preferred.get("yPlusAreaWeighted"),
        "preferredYPlusP95": preferred.get("yPlusP95"),
        "preferredYPlusMax": preferred.get("yPlusMax"),
        "preferredOrthogonalQualityMin": preferred.get("orthogonalQualityMin"),
        "preferredCellVolumeMinM3": preferred.get("cellVolumeM3Min"),
        "negativeNThetaPressurePa": negative_band.get("pressurePaAreaWeighted"),
        "positiveNThetaPressurePa": positive_band.get("pressurePaAreaWeighted"),
        "negativeMinusPositivePressurePa": (
            negative_pressure - positive_pressure
            if negative_pressure is not None and positive_pressure is not None
            else None
        ),
        "negativeNThetaYPlusAreaWeighted": negative_band.get("yPlusAreaWeighted"),
        "positiveNThetaYPlusAreaWeighted": positive_band.get("yPlusAreaWeighted"),
        "highestPressureDeltaThetaDeg": highest_delta.get("thetaAreaWeightedDeg"),
        "highestPressureDeltaPa": highest_delta.get("highMinusLowPressurePa"),
        "highestPressureDeltaHighSide": highest_delta.get("highPressureSide"),
        "highestPressureDeltaLowSide": highest_delta.get("lowPressureSide"),
        "highestPressureDeltaNegativeYPlus": highest_delta.get("negativeYPlusAreaWeighted"),
        "highestPressureDeltaPositiveYPlus": highest_delta.get("positiveYPlusAreaWeighted"),
        "highestPressureDeltaNegativeOrthogonalQualityMin": highest_delta.get(
            "negativeOrthogonalQualityMin"
        ),
        "highestPressureDeltaPositiveOrthogonalQualityMin": highest_delta.get(
            "positiveOrthogonalQualityMin"
        ),
        "highestPressureDeltaNegativeCellVolumeMinM3": highest_delta.get(
            "negativeCellVolumeMinM3"
        ),
        "highestPressureDeltaPositiveCellVolumeMinM3": highest_delta.get(
            "positiveCellVolumeMinM3"
        ),
    }
    diagnostics["casePass"] = (
        diagnostics["summarySuccess"] is True
        and diagnostics["runExitCode"] == 0
        and diagnostics["runTimedOut"] is False
        and diagnostics["processorCount"] == 6
        and diagnostics["errorCount"] == 0
        and diagnostics["warningCount"] == 0
        and diagnostics["fieldErrorCount"] == 0
        and diagnostics["missingRequestedPropWallCount"] == 0
        and REQUIRED_WALL_FIELDS.issubset(set(field_names))
        and diagnostics["bandRowCount"] >= 9
        and diagnostics["sidePairRowCount"] >= 30
    )
    return {
        "diagnostics": diagnostics,
        "preferredBand": preferred,
        "negativeNThetaBand": negative_band,
        "positiveNThetaBand": positive_band,
        "highestPressureDeltaBin": highest_delta,
        "sidePairRows": pair_rows,
    }


def metric_row(name, baseline, variant, units="", interpretation=""):
    return {
        "metric": name,
        "units": units,
        "baseline": baseline,
        "prestoImplicitBodyforce": variant,
        "delta": delta(variant, baseline),
        "deltaPct": pct_delta(variant, baseline),
        "ratio": ratio(variant, baseline),
        "interpretation": interpretation,
    }


def prefixed_pair_rows(case_label, pair_rows):
    rows = []
    for row in pair_rows:
        rows.append(
            {
                "case": case_label,
                "label": row.get("label"),
                "angularBin": row.get("angularBin"),
                "thetaAreaWeightedDeg": row.get("thetaAreaWeightedDeg"),
                "highMinusLowPressurePa": row.get("highMinusLowPressurePa"),
                "highPressureSide": row.get("highPressureSide"),
                "lowPressureSide": row.get("lowPressureSide"),
                "allPressureMomentXNm": row.get("allPressureMomentXNm"),
                "negativeYPlusAreaWeighted": row.get("negativeYPlusAreaWeighted"),
                "positiveYPlusAreaWeighted": row.get("positiveYPlusAreaWeighted"),
                "negativeOrthogonalQualityMin": row.get("negativeOrthogonalQualityMin"),
                "positiveOrthogonalQualityMin": row.get("positiveOrthogonalQualityMin"),
                "negativeCellVolumeMinM3": row.get("negativeCellVolumeMinM3"),
                "positiveCellVolumeMinM3": row.get("positiveCellVolumeMinM3"),
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--baseline-mrf-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_nonconf_g30_v150_it150_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--baseline-mrf-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_nonconf_g30_v150_it150_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
    )
    parser.add_argument(
        "--variant-mrf-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_it25_chunk5_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--variant-mrf-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_it25_chunk5_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
    )
    parser.add_argument(
        "--baseline-wall-audit",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--variant-wall-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_it25_20260525_1435/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--variant-wall-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_it25_20260525_1435/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--section-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_PRESSURE_MODEL_VARIANT_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--wall-pair-csv",
        default="plans/OPENPROP_OP0057_PRESSURE_MODEL_VARIANT_WALL_LOBE_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_PRESSURE_MODEL_VARIANT_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    section_rows = load_csv(args.section_csv)
    baseline_wall_audit = load_json(args.baseline_wall_audit)
    openprop_50_90_torque = (
        (baseline_wall_audit.get("diagnostics") or {}).get("openPropSectorTorque50To90Nm")
        or section_openprop_torque(section_rows, 0.5, 0.9)
    )
    baseline_mrf = final_mrf_case(
        "baseline_second_order",
        load_json(args.baseline_mrf_summary),
        load_json(args.baseline_mrf_run_summary),
    )
    variant_mrf = final_mrf_case(
        "presto_implicit_bodyforce",
        load_json(args.variant_mrf_summary),
        load_json(args.variant_mrf_run_summary),
    )
    baseline_wall = {
        "diagnostics": baseline_wall_audit.get("diagnostics") or {},
        "sidePairRows": baseline_wall_audit.get("sidePairRows") or [],
    }
    variant_wall = wall_lobe_case(
        "presto_implicit_bodyforce",
        load_json(args.variant_wall_summary),
        load_json(args.variant_wall_run_summary),
        openprop_50_90_torque,
    )
    bw = baseline_wall["diagnostics"]
    vw = variant_wall["diagnostics"]

    abs_moment_reduction = reduction_pct(
        abs(as_float(variant_mrf.get("momentXNm"))),
        abs(as_float(baseline_mrf.get("momentXNm"))),
    )
    abs_kq_reduction = reduction_pct(variant_mrf.get("absKQ"), baseline_mrf.get("absKQ"))
    abs_kt_reduction = reduction_pct(variant_mrf.get("absKT"), baseline_mrf.get("absKT"))
    wall_moment_reduction = reduction_pct(
        abs(as_float(vw.get("preferredPressureMomentXNm"))),
        abs(as_float(bw.get("preferredPressureMomentXNm"))),
    )
    wall_gap_reduction = reduction_pct(
        vw.get("highestPressureDeltaPa"),
        bw.get("highestPressureDeltaPa"),
    )
    side_gap_reduction = reduction_pct(
        vw.get("negativeMinusPositivePressurePa"),
        bw.get("negativeMinusPositivePressurePa"),
    )

    metric_rows = [
        metric_row(
            "mrfMomentXNm",
            baseline_mrf.get("momentXNm"),
            variant_mrf.get("momentXNm"),
            "N m",
            "Final Fluent prop-wall shaft moment. Signed value stays negative for the accepted rotation convention.",
        ),
        metric_row(
            "mrfAbsKQ",
            baseline_mrf.get("absKQ"),
            variant_mrf.get("absKQ"),
            "coefficient",
            "Torque coefficient magnitude from the Fluent report.",
        ),
        metric_row(
            "mrfAbsKT",
            baseline_mrf.get("absKT"),
            variant_mrf.get("absKT"),
            "coefficient",
            "Thrust coefficient magnitude from the Fluent report.",
        ),
        metric_row(
            "mrfForceX",
            baseline_mrf.get("forceXN"),
            variant_mrf.get("forceXN"),
            "N",
            "Axial prop-wall force from the Fluent report.",
        ),
        metric_row(
            "massFlowImbalancePctOfInlet",
            baseline_mrf.get("massFlowImbalancePctOfInlet"),
            variant_mrf.get("massFlowImbalancePctOfInlet"),
            "%",
            "Continuity health check; lower is better, but both are far below 0.01%.",
        ),
        metric_row(
            "wallLobePressureMomentXNm",
            bw.get("preferredPressureMomentXNm"),
            vw.get("preferredPressureMomentXNm"),
            "N m",
            "50-90%R pressure moment from the wall-lobe postprocess.",
        ),
        metric_row(
            "wallLobeAbsMomentVsOpenProp50To90Torque",
            bw.get("preferredAbsPressureMomentVsOpenProp50To90Torque"),
            vw.get("preferredAbsPressureMomentVsOpenProp50To90Torque"),
            "ratio",
            "Pressure-lobe torque magnitude versus OpenProp 50-90%R sector torque.",
        ),
        metric_row(
            "wallLobeNegativeMinusPositivePressurePa",
            bw.get("negativeMinusPositivePressurePa"),
            vw.get("negativeMinusPositivePressurePa"),
            "Pa",
            "Area-weighted pressure/suction side gap over 50-90%R.",
        ),
        metric_row(
            "wallLobeHighestPressureDeltaPa",
            bw.get("highestPressureDeltaPa"),
            vw.get("highestPressureDeltaPa"),
            "Pa",
            "Largest angular-bin pressure-side gap in the 50-90%R band.",
        ),
        metric_row(
            "wallLobeHighestPressureDeltaThetaDeg",
            bw.get("highestPressureDeltaThetaDeg"),
            vw.get("highestPressureDeltaThetaDeg"),
            "deg",
            "Theta location of the largest pressure-side gap.",
        ),
        metric_row(
            "wallLobePreferredYPlusAreaWeighted",
            bw.get("preferredYPlusAreaWeighted"),
            vw.get("preferredYPlusAreaWeighted"),
            "y+",
            "Area-weighted y+ for the same 50-90%R wall band.",
        ),
        metric_row(
            "wallLobeHighestDeltaPositiveYPlus",
            bw.get("highestPressureDeltaPositiveYPlus"),
            vw.get("highestPressureDeltaPositiveYPlus"),
            "y+",
            "Low-pressure-side y+ in the strongest angular lobe.",
        ),
        metric_row(
            "wallLobeHighestDeltaNegativeYPlus",
            bw.get("highestPressureDeltaNegativeYPlus"),
            vw.get("highestPressureDeltaNegativeYPlus"),
            "y+",
            "High-pressure-side y+ in the strongest angular lobe.",
        ),
        metric_row(
            "wallLobeHighestDeltaPositiveOQMin",
            bw.get("highestPressureDeltaPositiveOrthogonalQualityMin"),
            vw.get("highestPressureDeltaPositiveOrthogonalQualityMin"),
            "quality",
            "Local minimum orthogonal quality on the low-pressure side.",
        ),
        metric_row(
            "wallLobeHighestDeltaNegativeOQMin",
            bw.get("highestPressureDeltaNegativeOrthogonalQualityMin"),
            vw.get("highestPressureDeltaNegativeOrthogonalQualityMin"),
            "quality",
            "Local minimum orthogonal quality on the high-pressure side.",
        ),
    ]
    wall_pair_rows = prefixed_pair_rows(
        "baseline_second_order",
        baseline_wall["sidePairRows"],
    ) + prefixed_pair_rows(
        "presto_implicit_bodyforce",
        variant_wall["sidePairRows"],
    )

    method_probe_pass = (
        variant_mrf.get("pressureSchemeRequest") == "presto"
        and variant_mrf.get("implicitBodyforceTreatmentRequest") == "enable"
        and variant_mrf.get("pressureSchemeApplied") == "presto!"
        and variant_mrf.get("implicitBodyforceTreatmentApplied") is True
        and variant_mrf.get("momentumSchemeApplied") == "second-order-upwind"
    )
    diagnostics = {
        "baselineMrfCasePass": baseline_mrf.get("casePass"),
        "variantMrfCasePass": variant_mrf.get("casePass"),
        "variantWallLobeCasePass": vw.get("casePass"),
        "methodProbePass": method_probe_pass,
        "baselineMrfMomentXNm": baseline_mrf.get("momentXNm"),
        "variantMrfMomentXNm": variant_mrf.get("momentXNm"),
        "mrfAbsMomentReductionPct": abs_moment_reduction,
        "baselineAbsKQ": baseline_mrf.get("absKQ"),
        "variantAbsKQ": variant_mrf.get("absKQ"),
        "absKQReductionPct": abs_kq_reduction,
        "baselineAbsKT": baseline_mrf.get("absKT"),
        "variantAbsKT": variant_mrf.get("absKT"),
        "absKTReductionPct": abs_kt_reduction,
        "baselineMassFlowImbalancePct": baseline_mrf.get("massFlowImbalancePctOfInlet"),
        "variantMassFlowImbalancePct": variant_mrf.get("massFlowImbalancePctOfInlet"),
        "variantPressureSchemeApplied": variant_mrf.get("pressureSchemeApplied"),
        "variantMomentumSchemeApplied": variant_mrf.get("momentumSchemeApplied"),
        "variantImplicitBodyforceTreatmentApplied": variant_mrf.get(
            "implicitBodyforceTreatmentApplied"
        ),
        "baselineWallLobePressureMomentXNm": bw.get("preferredPressureMomentXNm"),
        "variantWallLobePressureMomentXNm": vw.get("preferredPressureMomentXNm"),
        "wallLobeAbsMomentReductionPct": wall_moment_reduction,
        "baselineWallLobeVsOpenProp50To90": bw.get(
            "preferredAbsPressureMomentVsOpenProp50To90Torque"
        ),
        "variantWallLobeVsOpenProp50To90": vw.get(
            "preferredAbsPressureMomentVsOpenProp50To90Torque"
        ),
        "baselineNegativeMinusPositivePressurePa": bw.get(
            "negativeMinusPositivePressurePa"
        ),
        "variantNegativeMinusPositivePressurePa": vw.get(
            "negativeMinusPositivePressurePa"
        ),
        "negativeMinusPositivePressureReductionPct": side_gap_reduction,
        "baselineHighestPressureDeltaPa": bw.get("highestPressureDeltaPa"),
        "variantHighestPressureDeltaPa": vw.get("highestPressureDeltaPa"),
        "highestPressureDeltaReductionPct": wall_gap_reduction,
        "baselineHighestPressureDeltaThetaDeg": bw.get("highestPressureDeltaThetaDeg"),
        "variantHighestPressureDeltaThetaDeg": vw.get("highestPressureDeltaThetaDeg"),
        "variantPreferredYPlusAreaWeighted": vw.get("preferredYPlusAreaWeighted"),
        "variantHighestPressureDeltaNegativeYPlus": vw.get(
            "highestPressureDeltaNegativeYPlus"
        ),
        "variantHighestPressureDeltaPositiveYPlus": vw.get(
            "highestPressureDeltaPositiveYPlus"
        ),
        "variantHighestPressureDeltaNegativeOrthogonalQualityMin": vw.get(
            "highestPressureDeltaNegativeOrthogonalQualityMin"
        ),
        "variantHighestPressureDeltaPositiveOrthogonalQualityMin": vw.get(
            "highestPressureDeltaPositiveOrthogonalQualityMin"
        ),
        "variantPropWallsUsedCount": vw.get("propWallsUsedCount"),
    }
    diagnostics["pressureModelVariantAuditPass"] = (
        diagnostics["baselineMrfCasePass"] is True
        and diagnostics["variantMrfCasePass"] is True
        and diagnostics["variantWallLobeCasePass"] is True
        and diagnostics["methodProbePass"] is True
        and 13.0 < as_float(abs_moment_reduction) < 16.0
        and 13.0 < as_float(abs_kq_reduction) < 16.0
        and 8.0 < as_float(abs_kt_reduction) < 10.0
        and 17.0 < as_float(wall_moment_reduction) < 20.0
        and 17.0 < as_float(wall_gap_reduction) < 20.5
        and 17.0 < as_float(side_gap_reduction) < 20.5
        and 2.6 < as_float(diagnostics["variantWallLobeVsOpenProp50To90"]) < 2.8
        and 5000.0 < as_float(diagnostics["variantHighestPressureDeltaPa"]) < 5200.0
        and 106.0 < as_float(diagnostics["variantHighestPressureDeltaThetaDeg"]) < 112.0
        and as_float(diagnostics["variantHighestPressureDeltaNegativeOrthogonalQualityMin"])
        > 0.55
        and as_float(diagnostics["variantHighestPressureDeltaPositiveOrthogonalQualityMin"])
        > 0.55
        and as_float(diagnostics["variantMassFlowImbalancePct"]) < 0.01
        and diagnostics["variantPropWallsUsedCount"] == 9
    )
    audit = {
        "source": {
            "baselineMrfSummary": args.baseline_mrf_summary,
            "baselineMrfRunSummary": args.baseline_mrf_run_summary,
            "variantMrfSummary": args.variant_mrf_summary,
            "variantMrfRunSummary": args.variant_mrf_run_summary,
            "baselineWallAudit": args.baseline_wall_audit,
            "variantWallSummary": args.variant_wall_summary,
            "variantWallRunSummary": args.variant_wall_run_summary,
            "sectionCsv": args.section_csv,
        },
        "definition": (
            "Compares the accepted second-order Fluent MRF root-overlap run against a controlled "
            "PRESTO pressure plus implicit-body-force variant, then checks the same 50-90%R wall "
            "pressure lobe on the variant case."
        ),
        "baselineMrf": baseline_mrf,
        "variantMrf": variant_mrf,
        "baselineWallLobe": baseline_wall,
        "variantWallLobe": variant_wall,
        "diagnostics": diagnostics,
        "metricRows": metric_rows,
        "wallPairRows": wall_pair_rows,
        "finding": (
            "PRESTO plus implicit body-force treatment materially reduces the overload: final "
            f"shaft-torque magnitude falls {abs_moment_reduction:.1f}%, absKQ falls "
            f"{abs_kq_reduction:.1f}%, and the 50-90%R wall-lobe pressure moment falls "
            f"{wall_moment_reduction:.1f}%. The lobe does not disappear: the variant still carries "
            f"{vw.get('preferredAbsPressureMomentVsOpenProp50To90Torque'):.3f}x the OpenProp "
            f"50-90%R sector torque, with a strongest side gap of "
            f"{as_float(vw.get('highestPressureDeltaPa')):.1f} Pa near "
            f"{as_float(vw.get('highestPressureDeltaThetaDeg')):.2f} deg."
        )
        if diagnostics["pressureModelVariantAuditPass"]
        else "The PRESTO plus implicit-body-force pressure-model audit did not meet the expected checks.",
        "nextAction": (
            "Do not move to DOE/RSO yet. Keep PRESTO/implicit-body-force as the current preferred "
            "MRF pressure setup, then run a same-method longer continuation or a matched lower-y+ "
            "PRESTO/implicit-body-force branch to see whether the remaining 2.7x lobe is convergence, "
            "wall treatment, or open-water domain physics."
        ),
    }

    write_csv(args.csv, metric_rows)
    write_csv(args.wall_pair_csv, wall_pair_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "wallPairCsv": args.wall_pair_csv,
                "json": args.json,
                "pressureModelVariantAuditPass": diagnostics[
                    "pressureModelVariantAuditPass"
                ],
                "mrfAbsMomentReductionPct": abs_moment_reduction,
                "absKQReductionPct": abs_kq_reduction,
                "absKTReductionPct": abs_kt_reduction,
                "wallLobeAbsMomentReductionPct": wall_moment_reduction,
                "highestPressureDeltaReductionPct": wall_gap_reduction,
                "variantWallLobeVsOpenProp50To90": diagnostics[
                    "variantWallLobeVsOpenProp50To90"
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
