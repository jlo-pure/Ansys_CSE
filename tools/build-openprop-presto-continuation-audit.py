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


def ratio(variant, baseline):
    variant = as_float(variant)
    baseline = as_float(baseline)
    if variant is None or baseline in (None, 0.0):
        return None
    return variant / baseline


def pct_delta(variant, baseline):
    value_ratio = ratio(variant, baseline)
    if value_ratio is None:
        return None
    return 100.0 * (value_ratio - 1.0)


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


def mrf_case(label, summary, run_summary, cumulative_iterations):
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
    implicit_bodyforce = nested_get(solution_methods, ["expert", "implicit_bodyforce_treatment"])
    monitor_samples = summary.get("monitorSamples") or []
    monitor = []
    for sample in monitor_samples:
        sample_coeffs = sample.get("coefficients") or {}
        monitor.append(
            {
                "caseLabel": label,
                "iterationInRun": sample.get("iteration"),
                "reportedLabel": sample.get("label"),
                "momentXNm": sample.get("momentXNm"),
                "absKQ": sample_coeffs.get("absKQFromMx"),
                "absKT": sample_coeffs.get("absKTFromFx"),
                "forceXN": report_value(sample.get("forceXReport")),
                "massFlowImbalancePctOfInlet": sample.get("massFlowImbalancePctOfInlet"),
            }
        )
    metrics = {
        "caseLabel": label,
        "summarySuccess": summary.get("success"),
        "runExitCode": run_summary.get("ExitCode"),
        "runTimedOut": run_summary.get("TimedOut"),
        "runDurationSec": run_summary.get("DurationSec"),
        "sourceMode": summary.get("sourceMode"),
        "processorCount": summary.get("processorCount"),
        "iterationsInRun": summary.get("iterations"),
        "cumulativeIterations": cumulative_iterations,
        "chunkIterations": summary.get("chunkIterations"),
        "pressureSchemeRequest": summary.get("pressureSchemeRequest"),
        "implicitBodyforceTreatmentRequest": summary.get("implicitBodyforceTreatmentRequest"),
        "pressureSchemeApplied": pressure_scheme,
        "momentumSchemeApplied": momentum_scheme,
        "implicitBodyforceTreatmentApplied": implicit_bodyforce,
        "momentXNm": reports.get("momentXNm"),
        "forceXN": report_value(reports.get("forceXReport")),
        "absKQ": coeffs.get("absKQFromMx"),
        "absKT": coeffs.get("absKTFromFx"),
        "absEta0": coeffs.get("absEta0"),
        "massFlowImbalancePctOfInlet": reports.get("massFlowImbalancePctOfInlet"),
        "wallYPlusAreaWeightedMean": nested_get(
            reports,
            ["loadingHealth", "yPlus", "areaWeightedMean"],
        ),
        "pressureRangePa": nested_get(reports, ["loadingHealth", "pressureRangePa"]),
        "monitorSampleCount": len(monitor),
    }
    metrics["casePass"] = (
        metrics["summarySuccess"] is True
        and metrics["runExitCode"] == 0
        and metrics["runTimedOut"] is False
        and metrics["processorCount"] == 6
        and as_float(metrics["momentXNm"]) is not None
        and as_float(metrics["absKQ"]) is not None
        and as_float(metrics["absKT"]) is not None
    )
    return {"metrics": metrics, "monitorRows": monitor}


def wall_case(label, summary, run_summary, openprop_50_90_torque):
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
    fields = (summary.get("fieldDataInfo") or {}).get("fields") or []
    prop_walls_requested = summary.get("propWallsRequested") or []
    prop_walls_used = summary.get("propWallsUsed") or prop_walls_requested
    metrics = {
        "caseLabel": label,
        "summarySuccess": summary.get("success"),
        "runExitCode": run_summary.get("ExitCode"),
        "runTimedOut": run_summary.get("TimedOut"),
        "runDurationSec": run_summary.get("DurationSec"),
        "sourceMode": summary.get("sourceMode"),
        "processorCount": summary.get("processorCount"),
        "errorCount": len(summary.get("errors") or []),
        "warningCount": len(summary.get("warnings") or []),
        "fieldErrorCount": len(summary.get("fieldErrors") or []),
        "missingRequestedPropWallCount": len(summary.get("missingRequestedPropWalls") or []),
        "fieldNames": fields,
        "propWallsUsedCount": len(prop_walls_used),
        "bandRowCount": len(band_rows),
        "sidePairRowCount": len(pair_rows),
        "pressureMomentXNm": preferred_moment,
        "absMomentVsOpenProp50To90": (
            abs(preferred_moment) / abs(openprop_50_90_torque)
            if preferred_moment is not None and openprop_50_90_torque
            else None
        ),
        "pressurePaAreaWeighted": preferred.get("pressurePaAreaWeighted"),
        "yPlusAreaWeighted": preferred.get("yPlusAreaWeighted"),
        "negativeMinusPositivePressurePa": (
            negative_pressure - positive_pressure
            if negative_pressure is not None and positive_pressure is not None
            else None
        ),
        "highestPressureDeltaPa": highest_delta.get("highMinusLowPressurePa"),
        "highestPressureDeltaThetaDeg": highest_delta.get("thetaAreaWeightedDeg"),
        "highestPressureDeltaNegativeYPlus": highest_delta.get("negativeYPlusAreaWeighted"),
        "highestPressureDeltaPositiveYPlus": highest_delta.get("positiveYPlusAreaWeighted"),
        "highestPressureDeltaNegativeOQMin": highest_delta.get(
            "negativeOrthogonalQualityMin"
        ),
        "highestPressureDeltaPositiveOQMin": highest_delta.get(
            "positiveOrthogonalQualityMin"
        ),
    }
    metrics["casePass"] = (
        metrics["summarySuccess"] is True
        and metrics["runExitCode"] == 0
        and metrics["runTimedOut"] is False
        and metrics["processorCount"] == 6
        and metrics["errorCount"] == 0
        and metrics["warningCount"] == 0
        and metrics["fieldErrorCount"] == 0
        and metrics["missingRequestedPropWallCount"] == 0
        and REQUIRED_WALL_FIELDS.issubset(set(fields))
        and metrics["propWallsUsedCount"] == 9
        and metrics["bandRowCount"] >= 9
        and metrics["sidePairRowCount"] >= 30
    )
    return {"metrics": metrics, "sidePairRows": pair_rows}


def metric_row(
    name,
    baseline,
    presto25,
    presto100,
    presto175,
    presto250,
    units="",
    interpretation="",
):
    return {
        "metric": name,
        "units": units,
        "baselineSecondOrder": baseline,
        "prestoIbf25": presto25,
        "prestoIbf100Equivalent": presto100,
        "prestoIbf175Equivalent": presto175,
        "prestoIbf250Equivalent": presto250,
        "presto25DeltaPctVsBaseline": pct_delta(presto25, baseline),
        "presto100DeltaPctVsBaseline": pct_delta(presto100, baseline),
        "presto175DeltaPctVsBaseline": pct_delta(presto175, baseline),
        "presto250DeltaPctVsBaseline": pct_delta(presto250, baseline),
        "presto100DeltaPctVsPresto25": pct_delta(presto100, presto25),
        "presto175DeltaPctVsPresto100": pct_delta(presto175, presto100),
        "presto250DeltaPctVsPresto175": pct_delta(presto250, presto175),
        "presto100RatioVsBaseline": ratio(presto100, baseline),
        "presto175RatioVsBaseline": ratio(presto175, baseline),
        "presto250RatioVsBaseline": ratio(presto250, baseline),
        "presto100RatioVsPresto25": ratio(presto100, presto25),
        "presto175RatioVsPresto100": ratio(presto175, presto100),
        "presto250RatioVsPresto175": ratio(presto250, presto175),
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
        "--presto25-mrf-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_it25_chunk5_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--presto25-mrf-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_it25_chunk5_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
    )
    parser.add_argument(
        "--presto100-mrf-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart100_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--presto100-mrf-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart100_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
    )
    parser.add_argument(
        "--presto175-mrf-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart175_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--presto175-mrf-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart175_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
    )
    parser.add_argument(
        "--presto250-mrf-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart250_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--presto250-mrf-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart250_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
    )
    parser.add_argument(
        "--baseline-wall-audit",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--presto25-wall-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_it25_20260525_1435/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--presto25-wall-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_it25_20260525_1435/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--presto100-wall-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart100_20260525_1450/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--presto100-wall-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart100_20260525_1450/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--presto175-wall-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart175_20260525_1505/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--presto175-wall-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart175_20260525_1505/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--presto250-wall-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart250_20260525_1520/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--presto250-wall-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart250_20260525_1520/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--section-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_PRESTO_CONTINUATION_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--monitor-csv",
        default="plans/OPENPROP_OP0057_PRESTO_CONTINUATION_MONITOR_20260525.csv",
    )
    parser.add_argument(
        "--wall-pair-csv",
        default="plans/OPENPROP_OP0057_PRESTO_CONTINUATION_WALL_LOBE_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_PRESTO_CONTINUATION_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    section_rows = load_csv(args.section_csv)
    baseline_wall_audit = load_json(args.baseline_wall_audit)
    openprop_50_90_torque = (
        (baseline_wall_audit.get("diagnostics") or {}).get("openPropSectorTorque50To90Nm")
        or section_openprop_torque(section_rows, 0.5, 0.9)
    )
    baseline_mrf = mrf_case(
        "baseline_second_order",
        load_json(args.baseline_mrf_summary),
        load_json(args.baseline_mrf_run_summary),
        150,
    )
    presto25_mrf = mrf_case(
        "presto_ibf_25",
        load_json(args.presto25_mrf_summary),
        load_json(args.presto25_mrf_run_summary),
        25,
    )
    presto100_mrf = mrf_case(
        "presto_ibf_100_equivalent",
        load_json(args.presto100_mrf_summary),
        load_json(args.presto100_mrf_run_summary),
        100,
    )
    presto175_mrf = mrf_case(
        "presto_ibf_175_equivalent",
        load_json(args.presto175_mrf_summary),
        load_json(args.presto175_mrf_run_summary),
        175,
    )
    presto250_mrf = mrf_case(
        "presto_ibf_250_equivalent",
        load_json(args.presto250_mrf_summary),
        load_json(args.presto250_mrf_run_summary),
        250,
    )
    baseline_wall = {
        "metrics": baseline_wall_audit.get("diagnostics") or {},
        "sidePairRows": baseline_wall_audit.get("sidePairRows") or [],
    }
    presto25_wall = wall_case(
        "presto_ibf_25",
        load_json(args.presto25_wall_summary),
        load_json(args.presto25_wall_run_summary),
        openprop_50_90_torque,
    )
    presto100_wall = wall_case(
        "presto_ibf_100_equivalent",
        load_json(args.presto100_wall_summary),
        load_json(args.presto100_wall_run_summary),
        openprop_50_90_torque,
    )
    presto175_wall = wall_case(
        "presto_ibf_175_equivalent",
        load_json(args.presto175_wall_summary),
        load_json(args.presto175_wall_run_summary),
        openprop_50_90_torque,
    )
    presto250_wall = wall_case(
        "presto_ibf_250_equivalent",
        load_json(args.presto250_wall_summary),
        load_json(args.presto250_wall_run_summary),
        openprop_50_90_torque,
    )

    bm = baseline_mrf["metrics"]
    p25m = presto25_mrf["metrics"]
    p100m = presto100_mrf["metrics"]
    p175m = presto175_mrf["metrics"]
    p250m = presto250_mrf["metrics"]
    bw = baseline_wall["metrics"]
    p25w = presto25_wall["metrics"]
    p100w = presto100_wall["metrics"]
    p175w = presto175_wall["metrics"]
    p250w = presto250_wall["metrics"]

    metric_rows = [
        metric_row(
            "mrfMomentAbsNm",
            abs(as_float(bm.get("momentXNm"))),
            abs(as_float(p25m.get("momentXNm"))),
            abs(as_float(p100m.get("momentXNm"))),
            abs(as_float(p175m.get("momentXNm"))),
            abs(as_float(p250m.get("momentXNm"))),
            "N m",
            "Final Fluent prop-wall shaft torque magnitude.",
        ),
        metric_row(
            "mrfAbsKQ",
            bm.get("absKQ"),
            p25m.get("absKQ"),
            p100m.get("absKQ"),
            p175m.get("absKQ"),
            p250m.get("absKQ"),
            "coefficient",
            "Torque coefficient magnitude from Fluent reports.",
        ),
        metric_row(
            "mrfAbsKT",
            bm.get("absKT"),
            p25m.get("absKT"),
            p100m.get("absKT"),
            p175m.get("absKT"),
            p250m.get("absKT"),
            "coefficient",
            "Thrust coefficient magnitude from Fluent reports.",
        ),
        metric_row(
            "mrfForceXN",
            bm.get("forceXN"),
            p25m.get("forceXN"),
            p100m.get("forceXN"),
            p175m.get("forceXN"),
            p250m.get("forceXN"),
            "N",
            "Axial prop-wall force.",
        ),
        metric_row(
            "massFlowImbalancePctOfInlet",
            bm.get("massFlowImbalancePctOfInlet"),
            p25m.get("massFlowImbalancePctOfInlet"),
            p100m.get("massFlowImbalancePctOfInlet"),
            p175m.get("massFlowImbalancePctOfInlet"),
            p250m.get("massFlowImbalancePctOfInlet"),
            "%",
            "Continuity health check.",
        ),
        metric_row(
            "wallLobeMomentAbsNm",
            abs(as_float(bw.get("preferredPressureMomentXNm"))),
            abs(as_float(p25w.get("pressureMomentXNm"))),
            abs(as_float(p100w.get("pressureMomentXNm"))),
            abs(as_float(p175w.get("pressureMomentXNm"))),
            abs(as_float(p250w.get("pressureMomentXNm"))),
            "N m",
            "50-90%R wall-lobe pressure moment magnitude.",
        ),
        metric_row(
            "wallLobeVsOpenProp50To90",
            bw.get("preferredAbsPressureMomentVsOpenProp50To90Torque"),
            p25w.get("absMomentVsOpenProp50To90"),
            p100w.get("absMomentVsOpenProp50To90"),
            p175w.get("absMomentVsOpenProp50To90"),
            p250w.get("absMomentVsOpenProp50To90"),
            "ratio",
            "Wall-lobe pressure moment magnitude versus OpenProp 50-90%R sector torque.",
        ),
        metric_row(
            "wallLobeNegativeMinusPositivePressurePa",
            bw.get("negativeMinusPositivePressurePa"),
            p25w.get("negativeMinusPositivePressurePa"),
            p100w.get("negativeMinusPositivePressurePa"),
            p175w.get("negativeMinusPositivePressurePa"),
            p250w.get("negativeMinusPositivePressurePa"),
            "Pa",
            "Area-weighted pressure/suction side gap over 50-90%R.",
        ),
        metric_row(
            "wallLobeHighestPressureDeltaPa",
            bw.get("highestPressureDeltaPa"),
            p25w.get("highestPressureDeltaPa"),
            p100w.get("highestPressureDeltaPa"),
            p175w.get("highestPressureDeltaPa"),
            p250w.get("highestPressureDeltaPa"),
            "Pa",
            "Largest angular-bin side pressure gap.",
        ),
        metric_row(
            "wallLobePreferredYPlusAreaWeighted",
            bw.get("preferredYPlusAreaWeighted"),
            p25w.get("yPlusAreaWeighted"),
            p100w.get("yPlusAreaWeighted"),
            p175w.get("yPlusAreaWeighted"),
            p250w.get("yPlusAreaWeighted"),
            "y+",
            "Area-weighted y+ for the same wall band.",
        ),
    ]
    monitor_rows = [
        dict(row, cumulativeIteration=row.get("iterationInRun"))
        for row in presto25_mrf["monitorRows"]
    ] + [
        dict(row, cumulativeIteration=(row.get("iterationInRun") or 0) + 25)
        for row in presto100_mrf["monitorRows"]
    ] + [
        dict(row, cumulativeIteration=(row.get("iterationInRun") or 0) + 100)
        for row in presto175_mrf["monitorRows"]
    ] + [
        dict(row, cumulativeIteration=(row.get("iterationInRun") or 0) + 175)
        for row in presto250_mrf["monitorRows"]
    ]
    wall_pair_rows = (
        prefixed_pair_rows("baseline_second_order", baseline_wall["sidePairRows"])
        + prefixed_pair_rows("presto_ibf_25", presto25_wall["sidePairRows"])
        + prefixed_pair_rows("presto_ibf_100_equivalent", presto100_wall["sidePairRows"])
        + prefixed_pair_rows("presto_ibf_175_equivalent", presto175_wall["sidePairRows"])
        + prefixed_pair_rows("presto_ibf_250_equivalent", presto250_wall["sidePairRows"])
    )

    last_two_monitor = monitor_rows[-2:]
    last_chunk_abs_kq_delta_pct = (
        pct_delta(last_two_monitor[-1].get("absKQ"), last_two_monitor[0].get("absKQ"))
        if len(last_two_monitor) == 2
        else None
    )
    diagnostics = {
        "baselineMrfCasePass": bm.get("casePass"),
        "presto25MrfCasePass": p25m.get("casePass"),
        "presto100MrfCasePass": p100m.get("casePass"),
        "presto175MrfCasePass": p175m.get("casePass"),
        "presto250MrfCasePass": p250m.get("casePass"),
        "presto25WallCasePass": p25w.get("casePass"),
        "presto100WallCasePass": p100w.get("casePass"),
        "presto175WallCasePass": p175w.get("casePass"),
        "presto250WallCasePass": p250w.get("casePass"),
        "presto100PressureSchemeApplied": p100m.get("pressureSchemeApplied"),
        "presto100ImplicitBodyforceTreatmentApplied": p100m.get(
            "implicitBodyforceTreatmentApplied"
        ),
        "presto175PressureSchemeApplied": p175m.get("pressureSchemeApplied"),
        "presto175ImplicitBodyforceTreatmentApplied": p175m.get(
            "implicitBodyforceTreatmentApplied"
        ),
        "presto250PressureSchemeApplied": p250m.get("pressureSchemeApplied"),
        "presto250ImplicitBodyforceTreatmentApplied": p250m.get(
            "implicitBodyforceTreatmentApplied"
        ),
        "baselineMomentXNm": bm.get("momentXNm"),
        "presto25MomentXNm": p25m.get("momentXNm"),
        "presto100MomentXNm": p100m.get("momentXNm"),
        "presto175MomentXNm": p175m.get("momentXNm"),
        "presto250MomentXNm": p250m.get("momentXNm"),
        "presto100AbsMomentReductionPctVsBaseline": reduction_pct(
            abs(as_float(p100m.get("momentXNm"))),
            abs(as_float(bm.get("momentXNm"))),
        ),
        "presto100AbsMomentReductionPctVsPresto25": reduction_pct(
            abs(as_float(p100m.get("momentXNm"))),
            abs(as_float(p25m.get("momentXNm"))),
        ),
        "presto175AbsMomentReductionPctVsBaseline": reduction_pct(
            abs(as_float(p175m.get("momentXNm"))),
            abs(as_float(bm.get("momentXNm"))),
        ),
        "presto175AbsMomentReductionPctVsPresto100": reduction_pct(
            abs(as_float(p175m.get("momentXNm"))),
            abs(as_float(p100m.get("momentXNm"))),
        ),
        "presto250AbsMomentReductionPctVsBaseline": reduction_pct(
            abs(as_float(p250m.get("momentXNm"))),
            abs(as_float(bm.get("momentXNm"))),
        ),
        "presto250AbsMomentReductionPctVsPresto175": reduction_pct(
            abs(as_float(p250m.get("momentXNm"))),
            abs(as_float(p175m.get("momentXNm"))),
        ),
        "presto100AbsKQ": p100m.get("absKQ"),
        "presto100AbsKQReductionPctVsBaseline": reduction_pct(
            p100m.get("absKQ"),
            bm.get("absKQ"),
        ),
        "presto175AbsKQ": p175m.get("absKQ"),
        "presto175AbsKQReductionPctVsBaseline": reduction_pct(
            p175m.get("absKQ"),
            bm.get("absKQ"),
        ),
        "presto175AbsKQReductionPctVsPresto100": reduction_pct(
            p175m.get("absKQ"),
            p100m.get("absKQ"),
        ),
        "presto250AbsKQ": p250m.get("absKQ"),
        "presto250AbsKQReductionPctVsBaseline": reduction_pct(
            p250m.get("absKQ"),
            bm.get("absKQ"),
        ),
        "presto250AbsKQReductionPctVsPresto175": reduction_pct(
            p250m.get("absKQ"),
            p175m.get("absKQ"),
        ),
        "presto100AbsKT": p100m.get("absKT"),
        "presto100AbsKTReductionPctVsBaseline": reduction_pct(
            p100m.get("absKT"),
            bm.get("absKT"),
        ),
        "presto175AbsKT": p175m.get("absKT"),
        "presto175AbsKTReductionPctVsBaseline": reduction_pct(
            p175m.get("absKT"),
            bm.get("absKT"),
        ),
        "presto250AbsKT": p250m.get("absKT"),
        "presto250AbsKTReductionPctVsBaseline": reduction_pct(
            p250m.get("absKT"),
            bm.get("absKT"),
        ),
        "presto100MassFlowImbalancePct": p100m.get("massFlowImbalancePctOfInlet"),
        "presto175MassFlowImbalancePct": p175m.get("massFlowImbalancePctOfInlet"),
        "presto250MassFlowImbalancePct": p250m.get("massFlowImbalancePctOfInlet"),
        "presto100WallLobeMomentXNm": p100w.get("pressureMomentXNm"),
        "presto100WallLobeMomentReductionPctVsBaseline": reduction_pct(
            abs(as_float(p100w.get("pressureMomentXNm"))),
            abs(as_float(bw.get("preferredPressureMomentXNm"))),
        ),
        "presto100WallLobeMomentReductionPctVsPresto25": reduction_pct(
            abs(as_float(p100w.get("pressureMomentXNm"))),
            abs(as_float(p25w.get("pressureMomentXNm"))),
        ),
        "presto100WallLobeVsOpenProp50To90": p100w.get("absMomentVsOpenProp50To90"),
        "presto175WallLobeMomentXNm": p175w.get("pressureMomentXNm"),
        "presto175WallLobeMomentReductionPctVsBaseline": reduction_pct(
            abs(as_float(p175w.get("pressureMomentXNm"))),
            abs(as_float(bw.get("preferredPressureMomentXNm"))),
        ),
        "presto175WallLobeMomentReductionPctVsPresto100": reduction_pct(
            abs(as_float(p175w.get("pressureMomentXNm"))),
            abs(as_float(p100w.get("pressureMomentXNm"))),
        ),
        "presto175WallLobeVsOpenProp50To90": p175w.get("absMomentVsOpenProp50To90"),
        "presto250WallLobeMomentXNm": p250w.get("pressureMomentXNm"),
        "presto250WallLobeMomentReductionPctVsBaseline": reduction_pct(
            abs(as_float(p250w.get("pressureMomentXNm"))),
            abs(as_float(bw.get("preferredPressureMomentXNm"))),
        ),
        "presto250WallLobeMomentReductionPctVsPresto175": reduction_pct(
            abs(as_float(p250w.get("pressureMomentXNm"))),
            abs(as_float(p175w.get("pressureMomentXNm"))),
        ),
        "presto250WallLobeVsOpenProp50To90": p250w.get("absMomentVsOpenProp50To90"),
        "presto100HighestPressureDeltaPa": p100w.get("highestPressureDeltaPa"),
        "presto100HighestPressureDeltaReductionPctVsBaseline": reduction_pct(
            p100w.get("highestPressureDeltaPa"),
            bw.get("highestPressureDeltaPa"),
        ),
        "presto100HighestPressureDeltaThetaDeg": p100w.get(
            "highestPressureDeltaThetaDeg"
        ),
        "presto100WallYPlusAreaWeighted": p100w.get("yPlusAreaWeighted"),
        "presto175HighestPressureDeltaPa": p175w.get("highestPressureDeltaPa"),
        "presto175HighestPressureDeltaReductionPctVsBaseline": reduction_pct(
            p175w.get("highestPressureDeltaPa"),
            bw.get("highestPressureDeltaPa"),
        ),
        "presto175HighestPressureDeltaThetaDeg": p175w.get(
            "highestPressureDeltaThetaDeg"
        ),
        "presto175WallYPlusAreaWeighted": p175w.get("yPlusAreaWeighted"),
        "presto250HighestPressureDeltaPa": p250w.get("highestPressureDeltaPa"),
        "presto250HighestPressureDeltaReductionPctVsBaseline": reduction_pct(
            p250w.get("highestPressureDeltaPa"),
            bw.get("highestPressureDeltaPa"),
        ),
        "presto250HighestPressureDeltaThetaDeg": p250w.get(
            "highestPressureDeltaThetaDeg"
        ),
        "presto250WallYPlusAreaWeighted": p250w.get("yPlusAreaWeighted"),
        "lastChunkAbsKQDeltaPct": last_chunk_abs_kq_delta_pct,
        "monitorSampleCount": len(monitor_rows),
    }
    diagnostics["prestoContinuationAuditPass"] = (
        diagnostics["baselineMrfCasePass"] is True
        and diagnostics["presto25MrfCasePass"] is True
        and diagnostics["presto100MrfCasePass"] is True
        and diagnostics["presto175MrfCasePass"] is True
        and diagnostics["presto250MrfCasePass"] is True
        and diagnostics["presto25WallCasePass"] is True
        and diagnostics["presto100WallCasePass"] is True
        and diagnostics["presto175WallCasePass"] is True
        and diagnostics["presto250WallCasePass"] is True
        and diagnostics["presto100PressureSchemeApplied"] == "presto!"
        and diagnostics["presto100ImplicitBodyforceTreatmentApplied"] is True
        and diagnostics["presto175PressureSchemeApplied"] == "presto!"
        and diagnostics["presto175ImplicitBodyforceTreatmentApplied"] is True
        and diagnostics["presto250PressureSchemeApplied"] == "presto!"
        and diagnostics["presto250ImplicitBodyforceTreatmentApplied"] is True
        and 25.0 < as_float(diagnostics["presto100AbsMomentReductionPctVsBaseline"]) < 28.0
        and 12.0 < as_float(diagnostics["presto100AbsMomentReductionPctVsPresto25"]) < 15.0
        and 30.0 < as_float(diagnostics["presto175AbsMomentReductionPctVsBaseline"]) < 34.0
        and 6.0 < as_float(diagnostics["presto175AbsMomentReductionPctVsPresto100"]) < 10.0
        and 34.0 < as_float(diagnostics["presto250AbsMomentReductionPctVsBaseline"]) < 36.0
        and 2.0 < as_float(diagnostics["presto250AbsMomentReductionPctVsPresto175"]) < 5.0
        and 25.0 < as_float(diagnostics["presto100AbsKQReductionPctVsBaseline"]) < 28.0
        and 30.0 < as_float(diagnostics["presto175AbsKQReductionPctVsBaseline"]) < 34.0
        and 6.0 < as_float(diagnostics["presto175AbsKQReductionPctVsPresto100"]) < 10.0
        and 34.0 < as_float(diagnostics["presto250AbsKQReductionPctVsBaseline"]) < 36.0
        and 2.0 < as_float(diagnostics["presto250AbsKQReductionPctVsPresto175"]) < 5.0
        and 20.0 < as_float(diagnostics["presto100AbsKTReductionPctVsBaseline"]) < 24.0
        and 28.0 < as_float(diagnostics["presto175AbsKTReductionPctVsBaseline"]) < 32.0
        and 31.0 < as_float(diagnostics["presto250AbsKTReductionPctVsBaseline"]) < 34.0
        and as_float(diagnostics["presto100MassFlowImbalancePct"]) < 0.01
        and as_float(diagnostics["presto175MassFlowImbalancePct"]) < 0.01
        and as_float(diagnostics["presto250MassFlowImbalancePct"]) < 0.01
        and 28.0 < as_float(diagnostics["presto100WallLobeMomentReductionPctVsBaseline"]) < 31.0
        and 12.0 < as_float(diagnostics["presto100WallLobeMomentReductionPctVsPresto25"]) < 15.0
        and 34.0 < as_float(diagnostics["presto175WallLobeMomentReductionPctVsBaseline"]) < 38.0
        and 8.0 < as_float(diagnostics["presto175WallLobeMomentReductionPctVsPresto100"]) < 12.0
        and 38.0 < as_float(diagnostics["presto250WallLobeMomentReductionPctVsBaseline"]) < 41.0
        and 3.0 < as_float(diagnostics["presto250WallLobeMomentReductionPctVsPresto175"]) < 7.0
        and 2.25 < as_float(diagnostics["presto100WallLobeVsOpenProp50To90"]) < 2.45
        and 2.05 < as_float(diagnostics["presto175WallLobeVsOpenProp50To90"]) < 2.20
        and 1.98 < as_float(diagnostics["presto250WallLobeVsOpenProp50To90"]) < 2.05
        and 4600.0 < as_float(diagnostics["presto100HighestPressureDeltaPa"]) < 4900.0
        and 4000.0 < as_float(diagnostics["presto175HighestPressureDeltaPa"]) < 4200.0
        and 3400.0 < as_float(diagnostics["presto250HighestPressureDeltaPa"]) < 3650.0
        and 102.0 < as_float(diagnostics["presto100HighestPressureDeltaThetaDeg"]) < 106.0
        and 102.0 < as_float(diagnostics["presto175HighestPressureDeltaThetaDeg"]) < 106.0
        and 102.0 < as_float(diagnostics["presto250HighestPressureDeltaThetaDeg"]) < 106.0
        and -1.0 < as_float(diagnostics["lastChunkAbsKQDeltaPct"]) < -0.2
    )
    audit = {
        "source": {
            "baselineMrfSummary": args.baseline_mrf_summary,
            "presto25MrfSummary": args.presto25_mrf_summary,
            "presto100MrfSummary": args.presto100_mrf_summary,
            "presto175MrfSummary": args.presto175_mrf_summary,
            "presto250MrfSummary": args.presto250_mrf_summary,
            "baselineWallAudit": args.baseline_wall_audit,
            "presto25WallSummary": args.presto25_wall_summary,
            "presto100WallSummary": args.presto100_wall_summary,
            "presto175WallSummary": args.presto175_wall_summary,
            "presto250WallSummary": args.presto250_wall_summary,
            "sectionCsv": args.section_csv,
        },
        "definition": (
            "Compares the accepted second-order MRF branch, the first PRESTO/implicit-body-force "
            "25-iteration branch, and same-method continuations to 100-, 175-, and "
            "250-iteration-equivalent states."
        ),
        "baselineMrf": baseline_mrf,
        "presto25Mrf": presto25_mrf,
        "presto100Mrf": presto100_mrf,
        "presto175Mrf": presto175_mrf,
        "presto250Mrf": presto250_mrf,
        "baselineWallLobe": baseline_wall,
        "presto25WallLobe": presto25_wall,
        "presto100WallLobe": presto100_wall,
        "presto175WallLobe": presto175_wall,
        "presto250WallLobe": presto250_wall,
        "diagnostics": diagnostics,
        "metricRows": metric_rows,
        "monitorRows": monitor_rows,
        "wallPairRows": wall_pair_rows,
        "finding": (
            "The same-method PRESTO/implicit-body-force continuation keeps reducing the overload. "
            f"At the 250-iteration-equivalent state, final shaft-torque magnitude is down "
            f"{diagnostics['presto250AbsMomentReductionPctVsBaseline']:.1f}% from the accepted second-order case "
            f"and {diagnostics['presto250AbsMomentReductionPctVsPresto175']:.1f}% from the 175-equivalent PRESTO point. "
            "The wall-lobe moment is down "
            f"{diagnostics['presto250WallLobeMomentReductionPctVsBaseline']:.1f}% from baseline, but remains "
            f"{diagnostics['presto250WallLobeVsOpenProp50To90']:.3f}x the OpenProp 50-90%R sector torque. "
            f"The last 25-iteration chunk still changed absKQ by {diagnostics['lastChunkAbsKQDeltaPct']:.2f}%, "
            "which is below the 1% convergence-probe gate."
        )
        if diagnostics["prestoContinuationAuditPass"]
        else "The PRESTO/implicit-body-force continuation audit did not meet the expected checks.",
        "nextAction": (
            "Stop same-method convergence probing for this branch. The next controlled step is a domain/wake/"
            "rotating-region physics A/B case on 6 cores because the last-chunk absKQ drift is below about "
            "1% while the wall lobe remains just above 2x OpenProp."
        ),
    }

    write_csv(args.csv, metric_rows)
    write_csv(args.monitor_csv, monitor_rows)
    write_csv(args.wall_pair_csv, wall_pair_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "monitorCsv": args.monitor_csv,
                "wallPairCsv": args.wall_pair_csv,
                "json": args.json,
                "prestoContinuationAuditPass": diagnostics["prestoContinuationAuditPass"],
                "presto100AbsMomentReductionPctVsBaseline": diagnostics[
                    "presto100AbsMomentReductionPctVsBaseline"
                ],
                "presto175AbsMomentReductionPctVsBaseline": diagnostics[
                    "presto175AbsMomentReductionPctVsBaseline"
                ],
                "presto250AbsMomentReductionPctVsBaseline": diagnostics[
                    "presto250AbsMomentReductionPctVsBaseline"
                ],
                "presto100WallLobeMomentReductionPctVsBaseline": diagnostics[
                    "presto100WallLobeMomentReductionPctVsBaseline"
                ],
                "presto175WallLobeMomentReductionPctVsBaseline": diagnostics[
                    "presto175WallLobeMomentReductionPctVsBaseline"
                ],
                "presto250WallLobeMomentReductionPctVsBaseline": diagnostics[
                    "presto250WallLobeMomentReductionPctVsBaseline"
                ],
                "presto100WallLobeVsOpenProp50To90": diagnostics[
                    "presto100WallLobeVsOpenProp50To90"
                ],
                "presto175WallLobeVsOpenProp50To90": diagnostics[
                    "presto175WallLobeVsOpenProp50To90"
                ],
                "presto250WallLobeVsOpenProp50To90": diagnostics[
                    "presto250WallLobeVsOpenProp50To90"
                ],
                "lastChunkAbsKQDeltaPct": diagnostics["lastChunkAbsKQDeltaPct"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
