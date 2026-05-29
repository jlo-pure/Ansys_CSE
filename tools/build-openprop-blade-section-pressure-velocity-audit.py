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


def overlap_fraction(source_min, source_max, target_min, target_max):
    span = source_max - source_min
    if span <= 0:
        return 0.0
    overlap = max(0.0, min(source_max, target_max) - max(source_min, target_min))
    return overlap / span


def overlap_length(source_min, source_max, target_min, target_max):
    return max(0.0, min(source_max, target_max) - max(source_min, target_min))


def bin_value(row, key, default=None):
    value = row.get("value") or {}
    return as_float(value.get(key), default)


def weighted_field_stats(radial_bins, target_min_m, target_max_m):
    weight_sum = 0.0
    weighted_mean = 0.0
    weighted_p05 = 0.0
    weighted_p95 = 0.0
    min_value = None
    max_value = None
    count = 0.0
    for item in radial_bins:
        r_min = as_float(item.get("rMinM"))
        r_max = as_float(item.get("rMaxM"))
        frac = overlap_fraction(r_min, r_max, target_min_m, target_max_m)
        if frac <= 0.0:
            continue
        value = item.get("value") or {}
        weight = as_float(value.get("weightSum"), 0.0) * frac
        if weight <= 0.0:
            continue
        awm = as_float(value.get("areaWeightedMean"))
        p05 = as_float(value.get("p05"))
        p95 = as_float(value.get("p95"))
        weight_sum += weight
        weighted_mean += awm * weight
        weighted_p05 += p05 * weight
        weighted_p95 += p95 * weight
        count += as_float(item.get("count"), 0.0) * frac
        local_min = as_float(value.get("min"))
        local_max = as_float(value.get("max"))
        min_value = local_min if min_value is None else min(min_value, local_min)
        max_value = local_max if max_value is None else max(max_value, local_max)
    if weight_sum <= 0.0:
        return {
            "countApprox": 0.0,
            "areaWeightedMean": None,
            "p05Weighted": None,
            "p95Weighted": None,
            "min": min_value,
            "max": max_value,
            "weightSum": 0.0,
        }
    return {
        "countApprox": count,
        "areaWeightedMean": weighted_mean / weight_sum,
        "p05Weighted": weighted_p05 / weight_sum,
        "p95Weighted": weighted_p95 / weight_sum,
        "min": min_value,
        "max": max_value,
        "weightSum": weight_sum,
    }


def weighted_speed_stats(speed_bins, target_min_m, target_max_m):
    length_sum = 0.0
    observed = 0.0
    expected = 0.0
    ratio = 0.0
    min_ratio = None
    max_ratio = None
    for item in speed_bins:
        r_min = as_float(item.get("rMinM"))
        r_max = as_float(item.get("rMaxM"))
        length = overlap_length(r_min, r_max, target_min_m, target_max_m)
        if length <= 0.0:
            continue
        item_ratio = as_float(item.get("observedOverExpected"))
        length_sum += length
        observed += as_float(item.get("observedMps"), 0.0) * length
        expected += as_float(item.get("expectedOmegaRMps"), 0.0) * length
        ratio += item_ratio * length
        min_ratio = item_ratio if min_ratio is None else min(min_ratio, item_ratio)
        max_ratio = item_ratio if max_ratio is None else max(max_ratio, item_ratio)
    if length_sum <= 0.0:
        return {
            "observedMps": None,
            "expectedOmegaRMps": None,
            "observedOverExpected": None,
            "minObservedOverExpected": min_ratio,
            "maxObservedOverExpected": max_ratio,
        }
    return {
        "observedMps": observed / length_sum,
        "expectedOmegaRMps": expected / length_sum,
        "observedOverExpected": ratio / length_sum,
        "minObservedOverExpected": min_ratio,
        "maxObservedOverExpected": max_ratio,
    }


def fluent_pressure_torque(radial_bins, target_min_m, target_max_m):
    moment = 0.0
    abs_moment = 0.0
    count = 0.0
    area = 0.0
    for item in radial_bins:
        r_min = as_float(item.get("rMinM"))
        r_max = as_float(item.get("rMaxM"))
        frac = overlap_fraction(r_min, r_max, target_min_m, target_max_m)
        if frac <= 0.0:
            continue
        local = as_float(item.get("momentXNm"), 0.0) * frac
        moment += local
        abs_moment += abs(as_float(item.get("momentXNm"), 0.0)) * frac
        count += as_float(item.get("count"), 0.0) * frac
        area += bin_value(item, "weightSum", 0.0) * frac
    return {
        "sectorPressureMomentXNm": moment,
        "sectorPressureTorqueAbsNm": abs_moment,
        "faceCountApprox": count,
        "normalAreaApproxM2": area,
    }


def openprop_section_torque(sections, target_min_over_r, target_max_over_r):
    torque = 0.0
    lift = 0.0
    drag = 0.0
    thrust = 0.0
    count = 0.0
    for row in sections:
        rc = as_float(row.get("rc"))
        dr = as_float(row.get("drOverR"))
        source_min = rc - 0.5 * dr
        source_max = rc + 0.5 * dr
        frac = overlap_fraction(source_min, source_max, target_min_over_r, target_max_over_r)
        if frac <= 0.0:
            continue
        torque += as_float(row.get("openPropSectorTorqueNm"), 0.0) * frac
        lift += as_float(row.get("openPropSectorLiftTorqueNm"), 0.0) * frac
        drag += as_float(row.get("openPropSectorDragTorqueNm"), 0.0) * frac
        thrust += as_float(row.get("openPropSectorThrustNoHubN"), 0.0) * frac
        count += frac
    return {
        "sectionCountApprox": count,
        "openPropSectorTorqueNm": torque,
        "openPropSectorLiftTorqueNm": lift,
        "openPropSectorDragTorqueNm": drag,
        "openPropSectorThrustNoHubN": thrust,
    }


def section_loading_bin_map(rows):
    return {int(row.get("binIndex")): row for row in rows if row.get("binIndex")}


def build_radial_rows(summary, section_bin_rows):
    reports = summary.get("reports") or {}
    wall_fields = get_path(reports, ["wallFieldDiagnostics", "fields"], {})
    speed_bins = get_path(
        reports,
        ["wallFieldDiagnostics", "wallSpeedCheck", "velocity-magnitude", "radialBins"],
        [],
    )
    pressure_bins = get_path(
        reports,
        ["surfaceMomentDecomposition", "combined", "pressure", "radialBins"],
        [],
    )
    yplus_bins = get_path(wall_fields, ["y-plus", "combined", "radialBins"], [])
    speed_by_index = {index + 1: item for index, item in enumerate(speed_bins)}
    yplus_by_index = {index + 1: item for index, item in enumerate(yplus_bins)}
    section_by_index = section_loading_bin_map(section_bin_rows)
    radius = 0.5 * as_float(summary.get("diameterM"))
    rows = []
    for index, item in enumerate(pressure_bins, start=1):
        section = section_by_index.get(index, {})
        speed = speed_by_index.get(index, {})
        yplus = yplus_by_index.get(index, {})
        rows.append(
            {
                "binIndex": index,
                "category": section.get("category"),
                "rMinOverR": as_float(item.get("rMinM")) / radius,
                "rMaxOverR": as_float(item.get("rMaxM")) / radius,
                "rMidOverR": as_float(item.get("rMidM")) / radius,
                "fluentFaceCount": item.get("count"),
                "fluentNormalAreaM2": bin_value(item, "weightSum"),
                "fluentPressureAreaWeightedMeanPa": bin_value(item, "areaWeightedMean"),
                "fluentPressureP05Pa": bin_value(item, "p05"),
                "fluentPressureP95Pa": bin_value(item, "p95"),
                "fluentSectorPressureMomentXNm": item.get("momentXNm"),
                "fluentSectorPressureTorqueAbsNm": abs(as_float(item.get("momentXNm"), 0.0)),
                "wallSpeedObservedOverExpected": speed.get("observedOverExpected"),
                "wallSpeedObservedMps": speed.get("observedMps"),
                "wallSpeedExpectedOmegaRMps": speed.get("expectedOmegaRMps"),
                "yPlusAreaWeightedMean": bin_value(yplus, "areaWeightedMean"),
                "yPlusP95": bin_value(yplus, "p95"),
                "openPropSectorTorqueNm": section.get("openPropSectorTotalTorqueNm"),
                "fluentPressureAbsVsOpenPropTotalRatio": section.get(
                    "fluentPressureAbsVsOpenPropTotalRatio"
                ),
            }
        )
    return rows


def build_band_row(label, r_min_over_r, r_max_over_r, summary, sections, total_fluent_abs, total_openprop):
    reports = summary.get("reports") or {}
    wall_fields = get_path(reports, ["wallFieldDiagnostics", "fields"], {})
    pressure_bins = get_path(
        reports,
        ["surfaceMomentDecomposition", "combined", "pressure", "radialBins"],
        [],
    )
    pressure_field_bins = get_path(wall_fields, ["pressure", "combined", "radialBins"], pressure_bins)
    yplus_bins = get_path(wall_fields, ["y-plus", "combined", "radialBins"], [])
    speed_bins = get_path(
        reports,
        ["wallFieldDiagnostics", "wallSpeedCheck", "velocity-magnitude", "radialBins"],
        [],
    )

    radius = 0.5 * as_float(summary.get("diameterM"))
    target_min_m = r_min_over_r * radius
    target_max_m = r_max_over_r * radius
    fluent = fluent_pressure_torque(pressure_bins, target_min_m, target_max_m)
    pressure_stats = weighted_field_stats(pressure_field_bins, target_min_m, target_max_m)
    yplus_stats = weighted_field_stats(yplus_bins, target_min_m, target_max_m)
    speed_stats = weighted_speed_stats(speed_bins, target_min_m, target_max_m)
    openprop = openprop_section_torque(sections, r_min_over_r, r_max_over_r)

    row = {
        "label": label,
        "rMinOverR": r_min_over_r,
        "rMaxOverR": r_max_over_r,
        "rMinM": target_min_m,
        "rMaxM": target_max_m,
        "fluentFaceCountApprox": fluent["faceCountApprox"],
        "fluentNormalAreaApproxM2": fluent["normalAreaApproxM2"],
        "fluentSectorPressureMomentXNm": fluent["sectorPressureMomentXNm"],
        "fluentSectorPressureTorqueAbsNm": fluent["sectorPressureTorqueAbsNm"],
        "fluentPressureTorqueSharePct": safe_ratio(
            100.0 * fluent["sectorPressureTorqueAbsNm"], total_fluent_abs
        ),
        "openPropSectionCountApprox": openprop["sectionCountApprox"],
        "openPropSectorTorqueNm": openprop["openPropSectorTorqueNm"],
        "openPropSectorLiftTorqueNm": openprop["openPropSectorLiftTorqueNm"],
        "openPropSectorDragTorqueNm": openprop["openPropSectorDragTorqueNm"],
        "openPropSectorThrustNoHubN": openprop["openPropSectorThrustNoHubN"],
        "openPropTorqueSharePct": safe_ratio(
            100.0 * openprop["openPropSectorTorqueNm"], total_openprop
        ),
        "fluentPressureAbsVsOpenPropSectorTorqueRatio": safe_ratio(
            fluent["sectorPressureTorqueAbsNm"], openprop["openPropSectorTorqueNm"]
        ),
        "pressureAreaWeightedMeanPa": pressure_stats["areaWeightedMean"],
        "pressureP05WeightedPa": pressure_stats["p05Weighted"],
        "pressureP95WeightedPa": pressure_stats["p95Weighted"],
        "pressureMinPa": pressure_stats["min"],
        "pressureMaxPa": pressure_stats["max"],
        "pressureWeightSumM2": pressure_stats["weightSum"],
        "wallSpeedObservedMps": speed_stats["observedMps"],
        "wallSpeedExpectedOmegaRMps": speed_stats["expectedOmegaRMps"],
        "wallSpeedObservedOverExpected": speed_stats["observedOverExpected"],
        "wallSpeedMinObservedOverExpected": speed_stats["minObservedOverExpected"],
        "wallSpeedMaxObservedOverExpected": speed_stats["maxObservedOverExpected"],
        "yPlusAreaWeightedMean": yplus_stats["areaWeightedMean"],
        "yPlusP05Weighted": yplus_stats["p05Weighted"],
        "yPlusP95Weighted": yplus_stats["p95Weighted"],
        "yPlusMin": yplus_stats["min"],
        "yPlusMax": yplus_stats["max"],
    }
    return row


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
            "openprop_pyfluent_mrf_op0057_rootoverlap200_nonconf_g30_v150_it150_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--section-bins-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--sections-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_BLADE_SECTION_PRESSURE_VELOCITY_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--radial-csv",
        default="plans/OPENPROP_OP0057_BLADE_SECTION_PRESSURE_VELOCITY_AUDIT_RADIAL_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_BLADE_SECTION_PRESSURE_VELOCITY_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    sections = load_csv(args.sections_csv)
    section_bin_rows = load_csv(args.section_bins_csv)
    reports = summary.get("reports") or {}
    pressure_bins = get_path(
        reports,
        ["surfaceMomentDecomposition", "combined", "pressure", "radialBins"],
        [],
    )
    if not pressure_bins:
        raise ValueError("Accepted summary has no combined pressure radial bins.")

    total_fluent_abs = sum(abs(as_float(item.get("momentXNm"), 0.0)) for item in pressure_bins)
    total_openprop = sum(as_float(row.get("openPropSectorTorqueNm"), 0.0) for row in sections)

    band_specs = [
        ("blade_50_to_80R", 0.50, 0.80),
        ("blade_80_to_90R", 0.80, 0.90),
        ("blade_90_to_100R", 0.90, 1.00),
        ("blade_80_to_100R", 0.80, 1.00),
        ("blade_50_to_90R", 0.50, 0.90),
    ]
    band_rows = [
        build_band_row(label, r_min, r_max, summary, sections, total_fluent_abs, total_openprop)
        for label, r_min, r_max in band_specs
    ]
    radial_rows = build_radial_rows(summary, section_bin_rows)
    by_label = {row["label"]: row for row in band_rows}
    blade_50_90 = by_label["blade_50_to_90R"]
    blade_50_80 = by_label["blade_50_to_80R"]
    blade_80_90 = by_label["blade_80_to_90R"]

    paired = get_path(reports, ["surfaceMomentDecomposition", "pairedWallPressureLoading"], {})
    speed_available = (
        get_path(
            reports,
            ["wallFieldDiagnostics", "wallSpeedCheck", "velocity-magnitude", "radialBins"],
            [],
        )
        != []
    )
    diagnostics = {
        "summarySuccess": summary.get("success"),
        "sourceMode": summary.get("sourceMode"),
        "iterations": summary.get("iterations"),
        "processorCount": summary.get("processorCount"),
        "wallSpeedCheckAvailable": speed_available,
        "pairedWallPressureAvailable": paired.get("available"),
        "pairedWallPressureReason": paired.get("reason"),
        "totalFluentSectorPressureTorqueAbsNm": total_fluent_abs,
        "totalOpenPropSectorTorqueNm": total_openprop,
        "totalFluentPressureAbsVsOpenPropSectorTorqueRatio": safe_ratio(
            total_fluent_abs, total_openprop
        ),
        "blade50To90FluentPressureTorqueAbsNm": blade_50_90[
            "fluentSectorPressureTorqueAbsNm"
        ],
        "blade50To90OpenPropSectorTorqueNm": blade_50_90["openPropSectorTorqueNm"],
        "blade50To90FluentPressureAbsVsOpenPropRatio": blade_50_90[
            "fluentPressureAbsVsOpenPropSectorTorqueRatio"
        ],
        "blade50To90FluentPressureTorqueSharePct": blade_50_90[
            "fluentPressureTorqueSharePct"
        ],
        "blade50To90OpenPropTorqueSharePct": blade_50_90["openPropTorqueSharePct"],
        "blade50To90WallSpeedObservedOverExpected": blade_50_90[
            "wallSpeedObservedOverExpected"
        ],
        "blade50To90YPlusAreaWeightedMean": blade_50_90["yPlusAreaWeightedMean"],
        "blade50To90PressureAreaWeightedMeanPa": blade_50_90[
            "pressureAreaWeightedMeanPa"
        ],
        "blade50To80FluentPressureAbsVsOpenPropRatio": blade_50_80[
            "fluentPressureAbsVsOpenPropSectorTorqueRatio"
        ],
        "blade80To90FluentPressureAbsVsOpenPropRatio": blade_80_90[
            "fluentPressureAbsVsOpenPropSectorTorqueRatio"
        ],
        "velocityFrameInBandPass": (
            speed_available
            and 0.98
            < blade_50_90["wallSpeedObservedOverExpected"]
            < 1.02
        ),
        "pressureLoadingInBandTooHigh": (
            blade_50_90["fluentPressureAbsVsOpenPropSectorTorqueRatio"] > 3.0
        ),
        "sectionPressureVelocityAuditPass": (
            summary.get("success") is True
            and speed_available
            and 0.98
            < blade_50_90["wallSpeedObservedOverExpected"]
            < 1.02
            and blade_50_90["fluentPressureAbsVsOpenPropSectorTorqueRatio"] > 3.0
            and blade_50_90["fluentPressureTorqueSharePct"] > 70.0
            and paired.get("available") is False
        ),
    }

    audit = {
        "source": {
            "summary": str(Path(args.summary)),
            "sectionBinsCsv": str(Path(args.section_bins_csv)),
            "sectionsCsv": str(Path(args.sections_csv)),
        },
        "diagnostics": diagnostics,
        "bandRows": band_rows,
        "radialRows": radial_rows,
        "finding": (
            "The stored accepted positive-omega wall fields already isolate the blocker to blade loading. "
            "Across 50-90%R, wall speed remains within about 1% of omega*r, but the physical-sector Fluent "
            "pressure torque is more than three times the OpenProp section torque over the same span. This "
            "points to an excessive pressure-loading solution on the blade, not a wall-speed frame mismatch."
        )
        if diagnostics["sectionPressureVelocityAuditPass"]
        else (
            "The stored accepted wall fields did not meet the expected pressure/velocity checks; inspect the "
            "radial rows before launching another Fluent probe."
        ),
        "limitation": (
            "Paired pressure/suction-side pressure delta is not available in this accepted summary because "
            f"{paired.get('reason')}"
        ),
        "nextAction": (
            "Do not proceed to DOE/RSO yet. Add side-resolved 50-90%R pressure/suction sampling in the accepted "
            "Fluent case, or preserve pressure/suction side names through the repaired STEP/NDF route, so the next "
            "run can separate true blade incidence/loading from side-label or wall-zone aggregation."
        ),
    }

    write_csv(args.csv, band_rows)
    write_csv(args.radial_csv, radial_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "radialCsv": args.radial_csv,
                "json": args.json,
                "sectionPressureVelocityAuditPass": diagnostics[
                    "sectionPressureVelocityAuditPass"
                ],
                "blade50To90FluentPressureAbsVsOpenPropRatio": diagnostics[
                    "blade50To90FluentPressureAbsVsOpenPropRatio"
                ],
                "blade50To90WallSpeedObservedOverExpected": diagnostics[
                    "blade50To90WallSpeedObservedOverExpected"
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
