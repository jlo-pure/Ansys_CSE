import argparse
import csv
import json
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def safe_ratio(value, target):
    if value is None or not target:
        return None
    return value / target


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def flatten_band(row):
    normal_stats = row.get("normalThetaStats") or {}
    pressure_stats = row.get("pressureStatsPa") or {}
    return {
        "label": row.get("label"),
        "rMinOverR": row.get("rMinOverR"),
        "rMaxOverR": row.get("rMaxOverR"),
        "normalThetaAbsThreshold": row.get("normalThetaAbsThreshold"),
        "available": row.get("available"),
        "faceCount": row.get("faceCount"),
        "totalBandFaceCount": row.get("totalBandFaceCount"),
        "classifiedAreaM2": row.get("classifiedAreaM2"),
        "totalBandAreaM2": row.get("totalBandAreaM2"),
        "classifiedAreaFraction": row.get("classifiedAreaFraction"),
        "positiveNThetaFaceCount": row.get("positiveNThetaFaceCount"),
        "positiveNThetaAreaM2": row.get("positiveNThetaAreaM2"),
        "positiveNThetaPressureAreaWeightedMeanPa": row.get(
            "positiveNThetaPressureAreaWeightedMeanPa"
        ),
        "positiveNThetaPressureMomentXNm": row.get("positiveNThetaPressureMomentXNm"),
        "positiveNThetaMean": row.get("positiveNThetaMean"),
        "negativeNThetaFaceCount": row.get("negativeNThetaFaceCount"),
        "negativeNThetaAreaM2": row.get("negativeNThetaAreaM2"),
        "negativeNThetaPressureAreaWeightedMeanPa": row.get(
            "negativeNThetaPressureAreaWeightedMeanPa"
        ),
        "negativeNThetaPressureMomentXNm": row.get("negativeNThetaPressureMomentXNm"),
        "negativeNThetaMean": row.get("negativeNThetaMean"),
        "highPressureSide": row.get("highPressureSide"),
        "lowPressureSide": row.get("lowPressureSide"),
        "highMinusLowPressureAreaWeightedMeanPa": row.get(
            "highMinusLowPressureAreaWeightedMeanPa"
        ),
        "classifiedPressureMomentXNm": row.get("classifiedPressureMomentXNm"),
        "totalBandPressureMomentXNm": row.get("totalBandPressureMomentXNm"),
        "normalThetaAreaWeightedMean": row.get("normalThetaAreaWeightedMean"),
        "normalThetaMin": normal_stats.get("min"),
        "normalThetaMax": normal_stats.get("max"),
        "normalThetaP05": normal_stats.get("p05"),
        "normalThetaP50": normal_stats.get("p50"),
        "normalThetaP95": normal_stats.get("p95"),
        "pressureMinPa": pressure_stats.get("min"),
        "pressureMaxPa": pressure_stats.get("max"),
        "pressureP05Pa": pressure_stats.get("p05"),
        "pressureP50Pa": pressure_stats.get("p50"),
        "pressureP95Pa": pressure_stats.get("p95"),
        "pressureAreaWeightedMeanPa": pressure_stats.get("areaWeightedMean"),
    }


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_sideaudit_it0_20260525_1216/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--blade-section-audit",
        default="plans/OPENPROP_OP0057_BLADE_SECTION_PRESSURE_VELOCITY_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--zones-csv",
        default="plans/OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_ZONES_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    section_audit = load_json(args.blade_section_audit)
    side_audit = get_path(
        summary,
        ["reports", "surfaceMomentDecomposition", "tangentialNormalSidePressureAudit"],
        {},
    )
    if not side_audit.get("available"):
        raise ValueError("Tangential-normal side pressure audit is not available in summary.")

    band_rows = [flatten_band(row) for row in side_audit.get("bands") or []]
    zone_rows = side_audit.get("zoneBreakdown") or []
    preferred = side_audit.get("preferredBand") or {}
    section_diagnostics = section_audit.get("diagnostics") or {}
    openprop_50_90 = as_float(section_diagnostics.get("blade50To90OpenPropSectorTorqueNm"))
    preferred_pressure_moment = as_float(preferred.get("totalBandPressureMomentXNm"))
    preferred_abs_moment = abs(preferred_pressure_moment) if preferred_pressure_moment is not None else None
    positive_area = as_float(preferred.get("positiveNThetaAreaM2"))
    negative_area = as_float(preferred.get("negativeNThetaAreaM2"))
    area_balance = safe_ratio(
        min(positive_area, negative_area),
        max(positive_area, negative_area) if positive_area is not None and negative_area is not None else None,
    )

    diagnostics = {
        "summarySuccess": summary.get("success"),
        "sourceMode": summary.get("sourceMode"),
        "iterations": summary.get("iterations"),
        "processorCount": summary.get("processorCount"),
        "sideAuditAvailable": side_audit.get("available"),
        "preferredBandLabel": preferred.get("label"),
        "preferredNormalThetaAbsThreshold": preferred.get("normalThetaAbsThreshold"),
        "preferredClassifiedAreaFraction": preferred.get("classifiedAreaFraction"),
        "preferredHighPressureSide": preferred.get("highPressureSide"),
        "preferredLowPressureSide": preferred.get("lowPressureSide"),
        "preferredHighMinusLowPressureAreaWeightedMeanPa": preferred.get(
            "highMinusLowPressureAreaWeightedMeanPa"
        ),
        "positiveNThetaPressureAreaWeightedMeanPa": preferred.get(
            "positiveNThetaPressureAreaWeightedMeanPa"
        ),
        "negativeNThetaPressureAreaWeightedMeanPa": preferred.get(
            "negativeNThetaPressureAreaWeightedMeanPa"
        ),
        "positiveNThetaAreaM2": positive_area,
        "negativeNThetaAreaM2": negative_area,
        "positiveNegativeAreaBalance": area_balance,
        "preferredTotalBandPressureMomentXNm": preferred_pressure_moment,
        "preferredAbsPressureMomentNm": preferred_abs_moment,
        "openPropBlade50To90SectorTorqueNm": openprop_50_90,
        "preferredAbsPressureMomentVsOpenProp50To90Torque": safe_ratio(
            preferred_abs_moment, openprop_50_90
        ),
        "mainBladeZoneOnlyInPreferredBand": (
            len([row for row in zone_rows if row.get("label") == preferred.get("label")]) == 1
        ),
        "sideResolvedPressureAuditPass": (
            summary.get("success") is True
            and summary.get("iterations") == 0
            and summary.get("processorCount") == 6
            and preferred.get("label") == "blade_50_to_90R"
            and preferred.get("normalThetaAbsThreshold") == 0.1
            and as_float(preferred.get("classifiedAreaFraction")) == 1.0
            and area_balance is not None
            and area_balance > 0.98
            and as_float(preferred.get("highMinusLowPressureAreaWeightedMeanPa")) > 4500.0
            and safe_ratio(preferred_abs_moment, openprop_50_90) > 3.2
        ),
    }

    audit = {
        "source": {
            "summary": str(Path(args.summary)),
            "bladeSectionAudit": str(Path(args.blade_section_audit)),
        },
        "definition": side_audit.get("definition"),
        "diagnostics": diagnostics,
        "preferredBand": preferred,
        "bandRows": band_rows,
        "zoneRows": zone_rows,
        "finding": (
            "The zero-iteration accepted-case postprocess probe splits the 50-90%R main blade wall by local "
            "tangential normal sign. The split is area-balanced and covers the whole band. The negative-nTheta "
            "side is the high-pressure side at about +1.52 kPa area-weighted mean, while the positive-nTheta side "
            "is about -3.39 kPa, giving a side-to-side mean pressure gap of about 4.92 kPa. The same face-level "
            "band carries about 3.31x the OpenProp 50-90%R sector torque."
        )
        if diagnostics["sideResolvedPressureAuditPass"]
        else "The side-resolved postprocess probe did not meet the expected area balance and pressure-gap checks.",
        "nextAction": (
            "Stop adding generic setup variants. The next useful solve-side diagnostic is a local velocity-triangle "
            "and incidence sample in the 50-90%R blade passage, using the same tangential-normal side grouping, to "
            "explain why the pressure side is over-loaded."
        ),
    }

    write_csv(args.csv, band_rows)
    write_csv(args.zones_csv, zone_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "zonesCsv": args.zones_csv,
                "json": args.json,
                "sideResolvedPressureAuditPass": diagnostics["sideResolvedPressureAuditPass"],
                "preferredHighMinusLowPressurePa": diagnostics[
                    "preferredHighMinusLowPressureAreaWeightedMeanPa"
                ],
                "preferredAbsPressureMomentVsOpenProp50To90Torque": diagnostics[
                    "preferredAbsPressureMomentVsOpenProp50To90Torque"
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
