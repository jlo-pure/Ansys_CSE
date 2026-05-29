import argparse
import csv
import json
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_it0_20260525_1352/"
            "openprop_wall_lobe_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--run-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_it0_20260525_1352/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
    )
    parser.add_argument(
        "--section-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv",
    )
    parser.add_argument(
        "--side-pressure-audit",
        default="plans/OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--angular-csv",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_ANGULAR_20260525.csv",
    )
    parser.add_argument(
        "--pair-csv",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_SIDE_PAIRS_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    run_summary = load_json(args.run_summary)
    section_rows = load_csv(args.section_csv)
    side_audit = load_json(args.side_pressure_audit)
    band_rows = summary.get("bandRows") or []
    angular_rows = summary.get("angularRows") or []
    pair_rows = summary.get("sidePairRows") or []
    preferred = summary.get("preferredBand") or find_row(
        band_rows,
        sampleGroup="all_wall",
        label="blade_50_to_90R",
    )
    negative_band = find_row(band_rows, sampleGroup="negative_nTheta", label="blade_50_to_90R")
    positive_band = find_row(band_rows, sampleGroup="positive_nTheta", label="blade_50_to_90R")
    highest_delta = summary.get("highestPressureDeltaBin") or max(
        [row for row in pair_rows if row.get("label") == "blade_50_to_90R"],
        key=lambda row: as_float(row.get("highMinusLowPressurePa"), -1.0e99),
        default={},
    )
    highest_moment = summary.get("highestAbsMomentBin") or max(
        [row for row in pair_rows if row.get("label") == "blade_50_to_90R"],
        key=lambda row: abs(as_float(row.get("allPressureMomentXNm"), 0.0)),
        default={},
    )
    openprop_50_90_torque = section_openprop_torque(section_rows, 0.5, 0.9)
    preferred_moment = as_float(preferred.get("pressureMomentXNm"))
    side_diag = side_audit.get("diagnostics") or {}
    pressure_delta = (
        as_float(negative_band.get("pressurePaAreaWeighted"))
        - as_float(positive_band.get("pressurePaAreaWeighted"))
    )
    yplus_ratio = (
        as_float(positive_band.get("yPlusAreaWeighted"))
        / as_float(negative_band.get("yPlusAreaWeighted"))
        if as_float(negative_band.get("yPlusAreaWeighted")) not in (None, 0.0)
        else None
    )
    highest_delta_yplus_ratio = (
        as_float(highest_delta.get("positiveYPlusAreaWeighted"))
        / as_float(highest_delta.get("negativeYPlusAreaWeighted"))
        if as_float(highest_delta.get("negativeYPlusAreaWeighted")) not in (None, 0.0)
        else None
    )

    diagnostics = {
        "summarySuccess": summary.get("success"),
        "runExitCode": run_summary.get("ExitCode"),
        "runTimedOut": run_summary.get("TimedOut"),
        "sourceMode": summary.get("sourceMode"),
        "caseDataExists": summary.get("caseDataExists"),
        "processorCount": summary.get("processorCount"),
        "errorCount": len(summary.get("errors") or []),
        "warningCount": len(summary.get("warnings") or []),
        "fieldErrorCount": len(summary.get("fieldErrors") or []),
        "fieldNames": (summary.get("fieldDataInfo") or {}).get("fields") or [],
        "propWallCount": len(summary.get("propWallsRequested") or []),
        "bandRowCount": len(band_rows),
        "angularRowCount": len(angular_rows),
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
        "negativeMinusPositivePressurePa": pressure_delta,
        "sideResolvedHighMinusLowPressurePa": side_diag.get("preferredHighMinusLowPressureAreaWeightedMeanPa"),
        "negativeNThetaYPlusAreaWeighted": negative_band.get("yPlusAreaWeighted"),
        "positiveNThetaYPlusAreaWeighted": positive_band.get("yPlusAreaWeighted"),
        "positiveToNegativeYPlusRatio": yplus_ratio,
        "highestPressureDeltaThetaDeg": highest_delta.get("thetaAreaWeightedDeg"),
        "highestPressureDeltaPa": highest_delta.get("highMinusLowPressurePa"),
        "highestPressureDeltaHighSide": highest_delta.get("highPressureSide"),
        "highestPressureDeltaLowSide": highest_delta.get("lowPressureSide"),
        "highestPressureDeltaNegativeYPlus": highest_delta.get("negativeYPlusAreaWeighted"),
        "highestPressureDeltaPositiveYPlus": highest_delta.get("positiveYPlusAreaWeighted"),
        "highestPressureDeltaPositiveToNegativeYPlusRatio": highest_delta_yplus_ratio,
        "highestPressureDeltaNegativeOrthogonalQualityMin": highest_delta.get(
            "negativeOrthogonalQualityMin"
        ),
        "highestPressureDeltaPositiveOrthogonalQualityMin": highest_delta.get(
            "positiveOrthogonalQualityMin"
        ),
        "highestPressureDeltaNegativeCellVolumeMinM3": highest_delta.get("negativeCellVolumeMinM3"),
        "highestPressureDeltaPositiveCellVolumeMinM3": highest_delta.get("positiveCellVolumeMinM3"),
        "highestAbsMomentThetaDeg": highest_moment.get("thetaAreaWeightedDeg"),
        "highestAbsMomentXNm": highest_moment.get("allPressureMomentXNm"),
    }
    diagnostics["wallLobeNearwallAuditPass"] = (
        diagnostics["summarySuccess"] is True
        and diagnostics["runExitCode"] == 0
        and diagnostics["runTimedOut"] is False
        and diagnostics["processorCount"] == 6
        and diagnostics["errorCount"] == 0
        and diagnostics["warningCount"] == 0
        and diagnostics["fieldErrorCount"] == 0
        and {"pressure", "y-plus", "cell-volume", "orthogonal-quality", "cell-wall-distance"}.issubset(
            set(diagnostics["fieldNames"])
        )
        and diagnostics["propWallCount"] == 9
        and diagnostics["bandRowCount"] >= 9
        and diagnostics["sidePairRowCount"] >= 30
        and 3.2 < as_float(diagnostics["preferredAbsPressureMomentVsOpenProp50To90Torque"]) < 3.4
        and 4800.0 < as_float(diagnostics["negativeMinusPositivePressurePa"]) < 5100.0
        and 3.0 < as_float(diagnostics["positiveToNegativeYPlusRatio"]) < 4.0
        and 6000.0 < as_float(diagnostics["highestPressureDeltaPa"]) < 6500.0
        and 100.0 < as_float(diagnostics["highestPressureDeltaThetaDeg"]) < 108.0
        and 4.0 < as_float(diagnostics["highestPressureDeltaPositiveToNegativeYPlusRatio"]) < 5.0
        and as_float(diagnostics["highestPressureDeltaNegativeOrthogonalQualityMin"]) > 0.55
        and as_float(diagnostics["highestPressureDeltaPositiveOrthogonalQualityMin"]) > 0.55
        and as_float(diagnostics["preferredOrthogonalQualityMin"]) > 0.55
        and as_float(diagnostics["preferredCellVolumeMinM3"]) is not None
    )

    audit = {
        "source": {
            "summary": args.summary,
            "runSummary": args.run_summary,
            "sectionCsv": args.section_csv,
            "sidePressureAudit": args.side_pressure_audit,
        },
        "definition": (
            "Bins accepted-case prop-wall pressure, y-plus, wall distance, cell volume, and "
            "orthogonal quality by radius, theta, and tangential-normal side in the 50-90%R span."
        ),
        "diagnostics": diagnostics,
        "preferredBand": preferred,
        "negativeNThetaBand": negative_band,
        "positiveNThetaBand": positive_band,
        "highestPressureDeltaBin": highest_delta,
        "highestAbsMomentBin": highest_moment,
        "bandRows": band_rows,
        "angularRows": angular_rows,
        "sidePairRows": pair_rows,
        "finding": (
            "The high-load wall lobe is side-specific and near-wall sensitive. The 50-90%R "
            f"pressure moment is {preferred_moment:.6f} N m, "
            f"{diagnostics['preferredAbsPressureMomentVsOpenProp50To90Torque']:.3f}x the OpenProp "
            f"sector torque. The negative-nTheta side is high pressure at {as_float(negative_band.get('pressurePaAreaWeighted')):.1f} Pa, "
            f"while the positive-nTheta side is low pressure at {as_float(positive_band.get('pressurePaAreaWeighted')):.1f} Pa. "
            f"At theta {as_float(highest_delta.get('thetaAreaWeightedDeg')):.2f} deg the side gap reaches "
            f"{as_float(highest_delta.get('highMinusLowPressurePa')):.1f} Pa, and the low-pressure side y+ is "
            f"{as_float(highest_delta.get('positiveYPlusAreaWeighted')):.1f} versus "
            f"{as_float(highest_delta.get('negativeYPlusAreaWeighted')):.1f} on the high-pressure side. "
            "Local orthogonal quality remains above 0.55, so the immediate evidence points more to "
            "wall treatment / near-wall resolution asymmetry than to gross bad cells."
        )
        if diagnostics["wallLobeNearwallAuditPass"]
        else "The wall-lobe near-wall audit did not meet the expected accepted-case checks.",
        "nextAction": (
            "Run the same wall-lobe probe on the existing lower-y+ boundary-layer branch before any DOE/RSO. "
            "If the 6 kPa lobe and pressure-moment excess persist after the y+ reduction, shift to model/geometry "
            "pressure-loading fidelity; if they collapse, prioritize a robust lower-y+ blade-wall mesh branch."
        ),
    }

    write_csv(args.csv, band_rows)
    write_csv(args.angular_csv, angular_rows)
    write_csv(args.pair_csv, pair_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "angularCsv": args.angular_csv,
                "pairCsv": args.pair_csv,
                "json": args.json,
                "wallLobeNearwallAuditPass": diagnostics["wallLobeNearwallAuditPass"],
                "preferredAbsPressureMomentVsOpenProp50To90Torque": diagnostics[
                    "preferredAbsPressureMomentVsOpenProp50To90Torque"
                ],
                "negativeMinusPositivePressurePa": diagnostics[
                    "negativeMinusPositivePressurePa"
                ],
                "highestPressureDeltaPa": diagnostics["highestPressureDeltaPa"],
                "highestPressureDeltaThetaDeg": diagnostics["highestPressureDeltaThetaDeg"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
