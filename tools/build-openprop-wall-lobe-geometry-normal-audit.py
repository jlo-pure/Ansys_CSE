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


def safe_ratio(value, target):
    value = as_float(value)
    target = as_float(target)
    if value is None or target in (None, 0.0):
        return None
    return value / target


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


def bool_text(value):
    return "true" if value else "false"


def metric_row(name, value, units="", status="", interpretation=""):
    return {
        "metric": name,
        "value": value,
        "units": units,
        "status": status,
        "interpretation": interpretation,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--wall-lobe-audit",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--wall-lobe-side-pairs",
        default="plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_SIDE_PAIRS_20260525.csv",
    )
    parser.add_argument(
        "--wall-lobe-surfaces",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_it0_20260525_1352/"
            "openprop_wall_lobe_probe_surface_rows.csv"
        ),
    )
    parser.add_argument(
        "--side-pressure-audit",
        default="plans/OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--export-geometry-audit",
        default="plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--domain-delta-audit",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_DOMAIN_DELTA_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--bl-comparison",
        default="plans/OPENPROP_OP0057_WALL_LOBE_BL_COMPARISON_20260525.json",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_WALL_LOBE_GEOMETRY_NORMAL_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--bin-csv",
        default="plans/OPENPROP_OP0057_WALL_LOBE_GEOMETRY_NORMAL_AUDIT_BINS_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_WALL_LOBE_GEOMETRY_NORMAL_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    wall_audit = load_json(args.wall_lobe_audit)
    side_audit = load_json(args.side_pressure_audit)
    export_audit = load_json(args.export_geometry_audit)
    domain_audit = load_json(args.domain_delta_audit)
    bl_comparison = load_json(args.bl_comparison)
    pair_rows = [
        row
        for row in load_csv(args.wall_lobe_side_pairs)
        if row.get("label") == "blade_50_to_90R"
    ]
    surface_rows = [
        row
        for row in load_csv(args.wall_lobe_surfaces)
        if row.get("label") == "blade_50_to_90R"
    ]
    wall_diag = wall_audit.get("diagnostics") or {}
    side_diag = side_audit.get("diagnostics") or {}
    export_diag = export_audit.get("diagnostics") or {}
    domain_diag = domain_audit.get("diagnostics") or {}
    bl_diag = bl_comparison.get("diagnostics") or {}
    preferred = wall_audit.get("preferredBand") or {}

    high_side_negative_count = sum(row.get("highPressureSide") == "negative_nTheta" for row in pair_rows)
    high_side_positive_count = sum(row.get("highPressureSide") == "positive_nTheta" for row in pair_rows)
    same_sign_side_moment_count = sum(
        (
            as_float(row.get("negativePressureMomentXNm"), 0.0)
            * as_float(row.get("positivePressureMomentXNm"), 0.0)
        )
        > 0.0
        for row in pair_rows
    )
    net_negative_moment_count = sum(
        as_float(row.get("allPressureMomentXNm"), 0.0) < 0.0 for row in pair_rows
    )
    full_classified_area_count = sum(
        abs(
            as_float(row.get("classifiedAreaM2"), 0.0)
            - as_float(row.get("allAreaM2"), 1.0)
        )
        < 1.0e-12
        for row in pair_rows
    )
    total_abs_bin_moment = sum(abs(as_float(row.get("allPressureMomentXNm"), 0.0)) for row in pair_rows)
    total_bin_moment = sum(as_float(row.get("allPressureMomentXNm"), 0.0) for row in pair_rows)
    net_to_abs_bin_moment_ratio = safe_ratio(abs(total_bin_moment), total_abs_bin_moment)
    preferred_net_to_face_abs_moment_ratio = safe_ratio(
        abs(as_float(preferred.get("pressureMomentXNm"))),
        preferred.get("pressureMomentAbsFaceSumNm"),
    )
    surface_50_90_count = len(surface_rows)
    surface_names = sorted({row.get("surface") for row in surface_rows if row.get("surface")})
    surface_area_sum = sum(as_float(row.get("areaM2"), 0.0) for row in surface_rows)
    surface_area_vs_preferred = safe_ratio(surface_area_sum, preferred.get("areaM2"))

    highest_pair = max(
        pair_rows,
        key=lambda row: as_float(row.get("highMinusLowPressurePa"), -1.0e99),
        default={},
    )
    negative_pressure_moment_sum = sum(
        as_float(row.get("negativePressureMomentXNm"), 0.0) for row in pair_rows
    )
    positive_pressure_moment_sum = sum(
        as_float(row.get("positivePressureMomentXNm"), 0.0) for row in pair_rows
    )

    bin_rows = []
    for row in pair_rows:
        neg_moment = as_float(row.get("negativePressureMomentXNm"))
        pos_moment = as_float(row.get("positivePressureMomentXNm"))
        bin_rows.append(
            {
                "label": row.get("label"),
                "angularBin": row.get("angularBin"),
                "thetaAreaWeightedDeg": row.get("thetaAreaWeightedDeg"),
                "highPressureSide": row.get("highPressureSide"),
                "highMinusLowPressurePa": row.get("highMinusLowPressurePa"),
                "negativePressurePa": row.get("negativePressurePa"),
                "positivePressurePa": row.get("positivePressurePa"),
                "allPressureMomentXNm": row.get("allPressureMomentXNm"),
                "negativePressureMomentXNm": row.get("negativePressureMomentXNm"),
                "positivePressureMomentXNm": row.get("positivePressureMomentXNm"),
                "sideMomentsSameSign": bool_text(
                    neg_moment is not None and pos_moment is not None and neg_moment * pos_moment > 0.0
                ),
                "netMomentNegative": bool_text(as_float(row.get("allPressureMomentXNm"), 0.0) < 0.0),
                "classifiedAreaEqualsAllArea": bool_text(
                    abs(
                        as_float(row.get("classifiedAreaM2"), 0.0)
                        - as_float(row.get("allAreaM2"), 1.0)
                    )
                    < 1.0e-12
                ),
                "negativeOrthogonalQualityMin": row.get("negativeOrthogonalQualityMin"),
                "positiveOrthogonalQualityMin": row.get("positiveOrthogonalQualityMin"),
                "negativeCellVolumeMinM3": row.get("negativeCellVolumeMinM3"),
                "positiveCellVolumeMinM3": row.get("positiveCellVolumeMinM3"),
            }
        )

    diagnostics = {
        "wallLobeNearwallAuditPass": wall_diag.get("wallLobeNearwallAuditPass"),
        "sideResolvedPressureAuditPass": side_diag.get("sideResolvedPressureAuditPass"),
        "geometryConventionPass": export_diag.get("geometryConventionPass"),
        "domainDeltaPass": domain_diag.get("domainDeltaPass"),
        "wallLobeBlComparisonPass": bl_diag.get("comparisonPass"),
        "binCount50To90": len(pair_rows),
        "highSideNegativeNThetaCount": high_side_negative_count,
        "highSidePositiveNThetaCount": high_side_positive_count,
        "sameSignSideMomentBinCount": same_sign_side_moment_count,
        "netNegativeMomentBinCount": net_negative_moment_count,
        "fullClassifiedAreaBinCount": full_classified_area_count,
        "netToAbsBinMomentRatio": net_to_abs_bin_moment_ratio,
        "preferredNetToFaceAbsMomentRatio": preferred_net_to_face_abs_moment_ratio,
        "negativePressureMomentSumXNm": negative_pressure_moment_sum,
        "positivePressureMomentSumXNm": positive_pressure_moment_sum,
        "sideMomentSumsSameSign": negative_pressure_moment_sum * positive_pressure_moment_sum > 0.0,
        "preferredHighPressureSide": side_diag.get("preferredHighPressureSide"),
        "preferredLowPressureSide": side_diag.get("preferredLowPressureSide"),
        "positiveNegativeAreaBalance": side_diag.get("positiveNegativeAreaBalance"),
        "preferredClassifiedAreaFraction": side_diag.get("preferredClassifiedAreaFraction"),
        "preferredHighMinusLowPressurePa": side_diag.get(
            "preferredHighMinusLowPressureAreaWeightedMeanPa"
        ),
        "preferredAbsPressureMomentVsOpenProp50To90Torque": wall_diag.get(
            "preferredAbsPressureMomentVsOpenProp50To90Torque"
        ),
        "highestPressureDeltaThetaDeg": highest_pair.get("thetaAreaWeightedDeg"),
        "highestPressureDeltaPa": highest_pair.get("highMinusLowPressurePa"),
        "highestPressureDeltaHighSide": highest_pair.get("highPressureSide"),
        "surface50To90Count": surface_50_90_count,
        "surface50To90Names": surface_names,
        "surfaceAreaVsPreferredArea": surface_area_vs_preferred,
        "stepAllBladeSolidsValidClosed": export_diag.get("stepAllBladeSolidsValidClosed"),
        "stepBladeAreaSpreadPct": export_diag.get("stepBladeAreaSpreadPct"),
        "maxAbsCamThkPitchErrorDeg": export_diag.get("maxAbsCamThkPitchErrorDeg"),
        "maxAbsCamThkCamberErrorPctChord": export_diag.get(
            "maxAbsCamThkCamberErrorPctChord"
        ),
        "ndfCamThkThetaDirection": (export_diag.get("ndfCamThkMetadata") or {}).get(
            "thetaDirection"
        ),
        "ndfCamThkBladeType": (export_diag.get("ndfCamThkMetadata") or {}).get("bladeType"),
        "acceptedMeanBladeAreaVsCleanRatio": domain_diag.get(
            "acceptedMeanBladeAreaVsCleanRatio"
        ),
        "acceptedMeanBladeRadiusMinDeltaM": domain_diag.get(
            "acceptedMeanBladeRadiusMinDeltaM"
        ),
        "acceptedMeanBladeRadiusMaxDeltaM": domain_diag.get(
            "acceptedMeanBladeRadiusMaxDeltaM"
        ),
        "domainContainsOneBladeAndOneThirdHub": domain_diag.get(
            "domainContainsOneBladeAndOneThirdHub"
        ),
        "wallLobeGeometryNormalAuditPass": False,
    }
    diagnostics["wallLobeGeometryNormalAuditPass"] = (
        diagnostics["wallLobeNearwallAuditPass"] is True
        and diagnostics["sideResolvedPressureAuditPass"] is True
        and diagnostics["geometryConventionPass"] is True
        and diagnostics["domainDeltaPass"] is True
        and diagnostics["wallLobeBlComparisonPass"] is True
        and diagnostics["binCount50To90"] == 12
        and diagnostics["highSideNegativeNThetaCount"] == 12
        and diagnostics["sameSignSideMomentBinCount"] >= 11
        and diagnostics["netNegativeMomentBinCount"] == 12
        and diagnostics["fullClassifiedAreaBinCount"] == 12
        and as_float(diagnostics["netToAbsBinMomentRatio"]) > 0.98
        and as_float(diagnostics["preferredNetToFaceAbsMomentRatio"]) > 0.95
        and diagnostics["sideMomentSumsSameSign"] is True
        and diagnostics["preferredHighPressureSide"] == "negative_nTheta"
        and diagnostics["preferredLowPressureSide"] == "positive_nTheta"
        and as_float(diagnostics["positiveNegativeAreaBalance"]) > 0.99
        and as_float(diagnostics["preferredClassifiedAreaFraction"]) == 1.0
        and as_float(diagnostics["preferredHighMinusLowPressurePa"]) > 4800.0
        and as_float(diagnostics["preferredAbsPressureMomentVsOpenProp50To90Torque"]) > 3.2
        and diagnostics["surface50To90Count"] == 1
        and diagnostics["surface50To90Names"] == ["rotating_fluid-solid:1"]
        and 0.99 < as_float(diagnostics["surfaceAreaVsPreferredArea"]) < 1.01
        and diagnostics["stepAllBladeSolidsValidClosed"] is True
        and as_float(diagnostics["stepBladeAreaSpreadPct"]) < 0.02
        and as_float(diagnostics["maxAbsCamThkPitchErrorDeg"]) < 1.0e-3
        and as_float(diagnostics["maxAbsCamThkCamberErrorPctChord"]) < 0.02
        and diagnostics["domainContainsOneBladeAndOneThirdHub"] is True
        and 1.0 < as_float(diagnostics["acceptedMeanBladeAreaVsCleanRatio"]) < 1.03
        and -0.0021 < as_float(diagnostics["acceptedMeanBladeRadiusMinDeltaM"]) < -0.0019
        and abs(as_float(diagnostics["acceptedMeanBladeRadiusMaxDeltaM"])) < 1.0e-5
    )

    metric_rows = [
        metric_row(
            "wallLobeGeometryNormalAuditPass",
            bool_text(diagnostics["wallLobeGeometryNormalAuditPass"]),
            status="pass" if diagnostics["wallLobeGeometryNormalAuditPass"] else "fail",
            interpretation="Overall gate for rejecting side-normal bookkeeping as the pressure-lobe cause.",
        ),
        metric_row(
            "highSideNegativeNThetaCount",
            high_side_negative_count,
            "bins",
            "pass" if high_side_negative_count == 12 else "fail",
            "Every 50-90%R angular bin has the same high-pressure side.",
        ),
        metric_row(
            "sameSignSideMomentBinCount",
            same_sign_side_moment_count,
            "bins",
            "pass" if same_sign_side_moment_count >= 11 else "fail",
            "Pressure and suction side moments mostly add instead of canceling.",
        ),
        metric_row(
            "netNegativeMomentBinCount",
            net_negative_moment_count,
            "bins",
            "pass" if net_negative_moment_count == 12 else "fail",
            "Every angular bin contributes the same shaft-moment sign.",
        ),
        metric_row(
            "preferredNetToFaceAbsMomentRatio",
            preferred_net_to_face_abs_moment_ratio,
            "ratio",
            "pass" if as_float(preferred_net_to_face_abs_moment_ratio) > 0.95 else "fail",
            "Near-one means low cancellation between individual face moment contributions.",
        ),
        metric_row(
            "positiveNegativeAreaBalance",
            diagnostics["positiveNegativeAreaBalance"],
            "ratio",
            "pass" if as_float(diagnostics["positiveNegativeAreaBalance"]) > 0.99 else "fail",
            "The tangential-normal split is area-balanced, not a one-sided sampling artifact.",
        ),
        metric_row(
            "surface50To90Names",
            ";".join(surface_names),
            status="pass" if surface_names == ["rotating_fluid-solid:1"] else "fail",
            interpretation="The lobe is on the main blade wall zone, not hub/cap/interface remnants.",
        ),
        metric_row(
            "geometryConventionPass",
            bool_text(export_diag.get("geometryConventionPass")),
            status="pass" if export_diag.get("geometryConventionPass") else "fail",
            interpretation="Clean STEP/NDF pitch, camber, thickness, scale, and handedness remain cleared.",
        ),
        metric_row(
            "domainDeltaPass",
            bool_text(domain_diag.get("domainDeltaPass")),
            status="pass" if domain_diag.get("domainDeltaPass") else "fail",
            interpretation="Accepted CFD-domain root-overlap geometry is bounded against the clean source geometry.",
        ),
        metric_row(
            "acceptedMeanBladeAreaVsCleanRatio",
            diagnostics["acceptedMeanBladeAreaVsCleanRatio"],
            "ratio",
            "pass"
            if 1.0 < as_float(diagnostics["acceptedMeanBladeAreaVsCleanRatio"]) < 1.03
            else "fail",
            "Area delta is small enough that hidden scale/area inflation is not the lobe explanation.",
        ),
        metric_row(
            "highestPressureDelta",
            diagnostics["highestPressureDeltaPa"],
            "Pa",
            "pass" if as_float(diagnostics["highestPressureDeltaPa"]) > 6000.0 else "fail",
            f"Peak side gap remains on {diagnostics['highestPressureDeltaHighSide']} near theta {diagnostics['highestPressureDeltaThetaDeg']} deg.",
        ),
    ]

    audit = {
        "source": {
            "wallLobeAudit": args.wall_lobe_audit,
            "wallLobeSidePairs": args.wall_lobe_side_pairs,
            "wallLobeSurfaces": args.wall_lobe_surfaces,
            "sidePressureAudit": args.side_pressure_audit,
            "exportGeometryAudit": args.export_geometry_audit,
            "domainDeltaAudit": args.domain_delta_audit,
            "blComparison": args.bl_comparison,
        },
        "definition": (
            "Checks whether the surviving 50-90%R pressure lobe can be explained by side-label, "
            "normal-sign, surface-selection, or root-overlap geometry bookkeeping before launching "
            "another Fluent model variant."
        ),
        "diagnostics": diagnostics,
        "metricRows": metric_rows,
        "binRows": bin_rows,
        "surfaceRows": surface_rows,
        "finding": (
            "The lobe is not explained by side/normal bookkeeping. All 12 50-90%R angular bins put "
            "the high-pressure side on negative nTheta, every bin has net negative shaft moment, and "
            "11 of 12 bins have pressure and suction side moments with the same sign. The net preferred "
            f"moment is {preferred_net_to_face_abs_moment_ratio:.3f} of the face-absolute moment sum, "
            "so cancellation or report sign handling is not hiding the result. The band is entirely on "
            "`rotating_fluid-solid:1`, the side split is area-balanced, clean STEP/NDF geometry convention "
            "still passes, and the root-overlap CFD-domain delta is root-local. The remaining issue is "
            "a real pressure-loading fidelity problem around the lobe."
        )
        if diagnostics["wallLobeGeometryNormalAuditPass"]
        else "The geometry/normal audit did not meet the expected side consistency and geometry checks.",
        "nextAction": (
            "Proceed to a controlled Fluent pressure-loading model probe from the same accepted case/data: "
            "enable a higher-order pressure/momentum discretization variant or equivalent pressure-field "
            "fidelity check, then rerun the same wall-lobe audit. Keep it to 6 cores and do not start DOE/RSO."
        ),
    }

    write_csv(args.csv, metric_rows)
    write_csv(args.bin_csv, bin_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "binCsv": args.bin_csv,
                "json": args.json,
                "wallLobeGeometryNormalAuditPass": diagnostics[
                    "wallLobeGeometryNormalAuditPass"
                ],
                "highSideNegativeNThetaCount": high_side_negative_count,
                "sameSignSideMomentBinCount": same_sign_side_moment_count,
                "preferredNetToFaceAbsMomentRatio": preferred_net_to_face_abs_moment_ratio,
                "surface50To90Names": surface_names,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
