import argparse
import csv
import json
from pathlib import Path


REQUIRED_FIELDS = {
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


def summarize_case(case_label, summary, run_summary, openprop_50_90_torque):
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
    pressure_delta = (
        negative_pressure - positive_pressure
        if negative_pressure is not None and positive_pressure is not None
        else None
    )
    field_names = (summary.get("fieldDataInfo") or {}).get("fields") or []
    prop_walls_requested = summary.get("propWallsRequested") or []
    prop_walls_used = summary.get("propWallsUsed") or prop_walls_requested
    diagnostics = {
        "caseLabel": case_label,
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
        "preferredOrthogonalQualityP05": preferred.get("orthogonalQualityP05"),
        "preferredCellVolumeMinM3": preferred.get("cellVolumeM3Min"),
        "negativeNThetaPressurePa": negative_band.get("pressurePaAreaWeighted"),
        "positiveNThetaPressurePa": positive_band.get("pressurePaAreaWeighted"),
        "negativeMinusPositivePressurePa": pressure_delta,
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
        and REQUIRED_FIELDS.issubset(set(field_names))
        and diagnostics["bandRowCount"] >= 9
        and diagnostics["sidePairRowCount"] >= 30
    )
    return {
        "diagnostics": diagnostics,
        "preferredBand": preferred,
        "negativeNThetaBand": negative_band,
        "positiveNThetaBand": positive_band,
        "highestPressureDeltaBin": highest_delta,
        "bandRows": band_rows,
        "sidePairRows": pair_rows,
    }


def metric_row(name, baseline, lower_yplus, units="", interpretation=""):
    return {
        "metric": name,
        "units": units,
        "baseline": baseline,
        "lowerYPlus": lower_yplus,
        "delta": delta(lower_yplus, baseline),
        "deltaPct": pct_delta(lower_yplus, baseline),
        "ratio": ratio(lower_yplus, baseline),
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
        "--baseline-audit",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--baseline-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_it0_20260525_1352/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--baseline-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_it0_20260525_1352/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--lower-yplus-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_bl3fh010_it100_20260525_1406/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--lower-yplus-run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_bl3fh010_it100_20260525_1406/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--section-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_WALL_LOBE_BL_COMPARISON_20260525.csv",
    )
    parser.add_argument(
        "--pair-csv",
        default="plans/OPENPROP_OP0057_WALL_LOBE_BL_COMPARISON_SIDE_PAIRS_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_WALL_LOBE_BL_COMPARISON_20260525.json",
    )
    args = parser.parse_args()

    baseline_audit = load_json(args.baseline_audit)
    section_rows = load_csv(args.section_csv)
    openprop_50_90_torque = (
        (baseline_audit.get("diagnostics") or {}).get("openPropSectorTorque50To90Nm")
        or section_openprop_torque(section_rows, 0.5, 0.9)
    )
    baseline = summarize_case(
        "baseline_clean_wall",
        load_json(args.baseline_summary),
        load_json(args.baseline_run_summary),
        openprop_50_90_torque,
    )
    lower_yplus = summarize_case(
        "lower_yplus_bl3fh010",
        load_json(args.lower_yplus_summary),
        load_json(args.lower_yplus_run_summary),
        openprop_50_90_torque,
    )
    b = baseline["diagnostics"]
    l = lower_yplus["diagnostics"]
    metric_rows = [
        metric_row(
            "preferredPressureMomentXNm",
            b.get("preferredPressureMomentXNm"),
            l.get("preferredPressureMomentXNm"),
            "N m",
            "Signed 50-90%R all-wall pressure moment; magnitude should collapse if high loading is purely y+ driven.",
        ),
        metric_row(
            "preferredAbsPressureMomentVsOpenProp50To90Torque",
            b.get("preferredAbsPressureMomentVsOpenProp50To90Torque"),
            l.get("preferredAbsPressureMomentVsOpenProp50To90Torque"),
            "ratio",
            "Ratio to OpenProp one-sector 50-90%R torque target.",
        ),
        metric_row(
            "preferredYPlusAreaWeighted",
            b.get("preferredYPlusAreaWeighted"),
            l.get("preferredYPlusAreaWeighted"),
            "y+",
            "Primary wall-resolution response from the BL branch.",
        ),
        metric_row(
            "preferredYPlusP95",
            b.get("preferredYPlusP95"),
            l.get("preferredYPlusP95"),
            "y+",
            "Upper-tail wall-resolution response from the BL branch.",
        ),
        metric_row(
            "preferredYPlusMax",
            b.get("preferredYPlusMax"),
            l.get("preferredYPlusMax"),
            "y+",
            "Maximum sampled y+ on the 50-90%R prop-wall band.",
        ),
        metric_row(
            "negativeMinusPositivePressurePa",
            b.get("negativeMinusPositivePressurePa"),
            l.get("negativeMinusPositivePressurePa"),
            "Pa",
            "Area-weighted pressure/suction side gap over 50-90%R.",
        ),
        metric_row(
            "highestPressureDeltaPa",
            b.get("highestPressureDeltaPa"),
            l.get("highestPressureDeltaPa"),
            "Pa",
            "Largest angular-bin pressure side gap in the 50-90%R band.",
        ),
        metric_row(
            "highestPressureDeltaThetaDeg",
            b.get("highestPressureDeltaThetaDeg"),
            l.get("highestPressureDeltaThetaDeg"),
            "deg",
            "Theta location of the largest pressure side gap.",
        ),
        metric_row(
            "highestPressureDeltaPositiveYPlus",
            b.get("highestPressureDeltaPositiveYPlus"),
            l.get("highestPressureDeltaPositiveYPlus"),
            "y+",
            "Low-pressure-side y+ in the highest-gap lobe.",
        ),
        metric_row(
            "highestPressureDeltaNegativeYPlus",
            b.get("highestPressureDeltaNegativeYPlus"),
            l.get("highestPressureDeltaNegativeYPlus"),
            "y+",
            "High-pressure-side y+ in the highest-gap lobe.",
        ),
        metric_row(
            "highestPressureDeltaPositiveOrthogonalQualityMin",
            b.get("highestPressureDeltaPositiveOrthogonalQualityMin"),
            l.get("highestPressureDeltaPositiveOrthogonalQualityMin"),
            "quality",
            "Local minimum orthogonal quality on the low-pressure side of the highest-gap lobe.",
        ),
        metric_row(
            "highestPressureDeltaNegativeOrthogonalQualityMin",
            b.get("highestPressureDeltaNegativeOrthogonalQualityMin"),
            l.get("highestPressureDeltaNegativeOrthogonalQualityMin"),
            "quality",
            "Local minimum orthogonal quality on the high-pressure side of the highest-gap lobe.",
        ),
        metric_row(
            "preferredOrthogonalQualityMin",
            b.get("preferredOrthogonalQualityMin"),
            l.get("preferredOrthogonalQualityMin"),
            "quality",
            "Global minimum orthogonal quality within the preferred 50-90%R wall band.",
        ),
        metric_row(
            "preferredCellVolumeMinM3",
            b.get("preferredCellVolumeMinM3"),
            l.get("preferredCellVolumeMinM3"),
            "m^3",
            "Smallest sampled near-wall cell volume in the preferred 50-90%R wall band.",
        ),
    ]
    pair_rows = prefixed_pair_rows("baseline_clean_wall", baseline["sidePairRows"]) + prefixed_pair_rows(
        "lower_yplus_bl3fh010",
        lower_yplus["sidePairRows"],
    )
    moment_abs_ratio = ratio(
        abs(as_float(l.get("preferredPressureMomentXNm"))),
        abs(as_float(b.get("preferredPressureMomentXNm"))),
    )
    yplus_ratio = ratio(l.get("preferredYPlusAreaWeighted"), b.get("preferredYPlusAreaWeighted"))
    pressure_gap_ratio = ratio(l.get("highestPressureDeltaPa"), b.get("highestPressureDeltaPa"))
    lobe_low_side_yplus_ratio = ratio(
        l.get("highestPressureDeltaPositiveYPlus"),
        b.get("highestPressureDeltaPositiveYPlus"),
    )
    diagnostics = {
        "baselineCasePass": b.get("casePass"),
        "lowerYPlusCasePass": l.get("casePass"),
        "baselineRunDurationSec": b.get("runDurationSec"),
        "lowerYPlusRunDurationSec": l.get("runDurationSec"),
        "baselinePropWallsUsedCount": b.get("propWallsUsedCount"),
        "lowerYPlusPropWallsUsedCount": l.get("propWallsUsedCount"),
        "baselinePreferredPressureMomentXNm": b.get("preferredPressureMomentXNm"),
        "lowerYPlusPreferredPressureMomentXNm": l.get("preferredPressureMomentXNm"),
        "momentAbsRatioLowerYPlusToBaseline": moment_abs_ratio,
        "momentAbsReductionPct": 100.0 * (1.0 - moment_abs_ratio)
        if moment_abs_ratio is not None
        else None,
        "baselinePreferredYPlusAreaWeighted": b.get("preferredYPlusAreaWeighted"),
        "lowerYPlusPreferredYPlusAreaWeighted": l.get("preferredYPlusAreaWeighted"),
        "preferredYPlusRatioLowerYPlusToBaseline": yplus_ratio,
        "preferredYPlusReductionPct": 100.0 * (1.0 - yplus_ratio)
        if yplus_ratio is not None
        else None,
        "baselineHighestPressureDeltaPa": b.get("highestPressureDeltaPa"),
        "lowerYPlusHighestPressureDeltaPa": l.get("highestPressureDeltaPa"),
        "highestPressureDeltaRatioLowerYPlusToBaseline": pressure_gap_ratio,
        "highestPressureDeltaReductionPct": 100.0 * (1.0 - pressure_gap_ratio)
        if pressure_gap_ratio is not None
        else None,
        "baselineHighestPressureDeltaThetaDeg": b.get("highestPressureDeltaThetaDeg"),
        "lowerYPlusHighestPressureDeltaThetaDeg": l.get("highestPressureDeltaThetaDeg"),
        "baselineHighestPressureDeltaPositiveYPlus": b.get(
            "highestPressureDeltaPositiveYPlus"
        ),
        "lowerYPlusHighestPressureDeltaPositiveYPlus": l.get(
            "highestPressureDeltaPositiveYPlus"
        ),
        "highestPressureDeltaPositiveYPlusRatioLowerYPlusToBaseline": lobe_low_side_yplus_ratio,
        "highestPressureDeltaPositiveYPlusReductionPct": 100.0
        * (1.0 - lobe_low_side_yplus_ratio)
        if lobe_low_side_yplus_ratio is not None
        else None,
        "lowerYPlusHighestPressureDeltaNegativeOrthogonalQualityMin": l.get(
            "highestPressureDeltaNegativeOrthogonalQualityMin"
        ),
        "lowerYPlusHighestPressureDeltaPositiveOrthogonalQualityMin": l.get(
            "highestPressureDeltaPositiveOrthogonalQualityMin"
        ),
    }
    diagnostics["comparisonPass"] = (
        diagnostics["baselineCasePass"] is True
        and diagnostics["lowerYPlusCasePass"] is True
        and b.get("propWallsUsedCount") == 9
        and l.get("propWallsUsedCount") == 6
        and 0.96 < as_float(moment_abs_ratio) < 0.99
        and 0.44 < as_float(yplus_ratio) < 0.49
        and 0.88 < as_float(pressure_gap_ratio) < 0.91
        and 0.43 < as_float(lobe_low_side_yplus_ratio) < 0.47
        and as_float(l.get("highestPressureDeltaNegativeOrthogonalQualityMin")) > 0.85
        and as_float(l.get("highestPressureDeltaPositiveOrthogonalQualityMin")) > 0.90
        and 90.0 < as_float(l.get("highestPressureDeltaThetaDeg")) < 96.0
    )
    comparison = {
        "source": {
            "baselineAudit": args.baseline_audit,
            "baselineSummary": args.baseline_summary,
            "baselineRunSummary": args.baseline_run_summary,
            "lowerYPlusSummary": args.lower_yplus_summary,
            "lowerYPlusRunSummary": args.lower_yplus_run_summary,
            "sectionCsv": args.section_csv,
        },
        "definition": (
            "Compares the accepted clean-wall root-overlap wall-lobe probe against the lower-y+ "
            "BL3 first-height 0.10 mm branch using the same 50-90%R pressure/y+/quality bins."
        ),
        "baseline": baseline,
        "lowerYPlus": lower_yplus,
        "diagnostics": diagnostics,
        "metricRows": metric_rows,
        "sidePairRows": pair_rows,
        "finding": (
            "The lower-y+ BL branch cut the preferred 50-90%R wall y+ by "
            f"{diagnostics['preferredYPlusReductionPct']:.1f}% and the highest-lobe low-side y+ by "
            f"{diagnostics['highestPressureDeltaPositiveYPlusReductionPct']:.1f}%, but the pressure moment "
            f"only fell {diagnostics['momentAbsReductionPct']:.1f}% and remains "
            f"{as_float(l.get('preferredAbsPressureMomentVsOpenProp50To90Torque')):.3f}x the OpenProp "
            "50-90%R sector torque. The highest side pressure gap also persists at "
            f"{as_float(l.get('highestPressureDeltaPa')):.1f} Pa. That rejects pure wall-resolution/y+ "
            "as a sufficient explanation."
        )
        if diagnostics["comparisonPass"]
        else "The lower-y+ wall-lobe comparison did not meet the expected accepted-case checks.",
        "nextAction": (
            "Do not move to DOE/RSO yet. Run a pressure-loading fidelity probe: first audit side/normal "
            "orientation and local geometry around the surviving lobe, then use a controlled Fluent "
            "model/discretization variant only if the geometry-side grouping is clean."
        ),
    }

    write_csv(args.csv, metric_rows)
    write_csv(args.pair_csv, pair_rows)
    Path(args.json).write_text(json.dumps(comparison, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "pairCsv": args.pair_csv,
                "json": args.json,
                "comparisonPass": diagnostics["comparisonPass"],
                "momentAbsReductionPct": diagnostics["momentAbsReductionPct"],
                "preferredYPlusReductionPct": diagnostics["preferredYPlusReductionPct"],
                "highestPressureDeltaReductionPct": diagnostics[
                    "highestPressureDeltaReductionPct"
                ],
                "highestPressureDeltaPositiveYPlusReductionPct": diagnostics[
                    "highestPressureDeltaPositiveYPlusReductionPct"
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
