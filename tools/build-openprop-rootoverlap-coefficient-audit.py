import argparse
import csv
import json
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_candidate(path, candidate_id):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("candidate_id") == candidate_id:
                return row
    raise KeyError(f"Candidate not found: {candidate_id}")


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def vec_x(value):
    if isinstance(value, list) and value:
        return as_float(value[0])
    return None


def coefficient_denominators(rho, n_rev_s, diameter):
    kt_den = rho * (n_rev_s**2) * (diameter**4)
    kq_den = rho * (n_rev_s**2) * (diameter**5)
    return kt_den, kq_den


def coefficient(value, denom):
    if value is None or not denom:
        return None
    return value / denom


def safe_ratio(value, target):
    if value is None or not target:
        return None
    return value / target


def signed_abs(value):
    return abs(value) if value is not None else None


def add_radial_categories(radial_bins, prop_radius, hub_radius, sector_repeat):
    categories = {}
    rows = []
    total_abs_moment = sum(abs(as_float(row.get("momentXNm"), 0.0)) for row in radial_bins) or 1.0
    for row in radial_bins:
        r_min = as_float(row.get("rMinM"), 0.0)
        r_mid = as_float(row.get("rMidM"), 0.0)
        r_max = as_float(row.get("rMaxM"), 0.0)
        if r_mid < hub_radius:
            category = "hub_or_root"
        elif r_mid < 0.5 * prop_radius:
            category = "blade_root_to_50R"
        elif r_mid < 0.8 * prop_radius:
            category = "blade_50_to_80R"
        elif r_mid < prop_radius:
            category = "blade_80_to_100R"
        else:
            category = "beyond_nominal_radius_by_midpoint"

        value = row.get("value") or {}
        moment = as_float(row.get("momentXNm"), 0.0)
        item = categories.setdefault(
            category,
            {
                "category": category,
                "binCount": 0,
                "faceCount": 0,
                "normalAreaM2": 0.0,
                "sectorPressureMomentXNm": 0.0,
                "minR": None,
                "maxR": None,
            },
        )
        item["binCount"] += 1
        item["faceCount"] += int(row.get("count") or 0)
        item["normalAreaM2"] += as_float(value.get("weightSum"), 0.0)
        item["sectorPressureMomentXNm"] += moment
        item["minR"] = r_min if item["minR"] is None else min(item["minR"], r_min)
        item["maxR"] = r_max if item["maxR"] is None else max(item["maxR"], r_max)

        rows.append(
            {
                "category": category,
                "rMinM": r_min,
                "rMidM": r_mid,
                "rMaxM": r_max,
                "rMidOverR": r_mid / prop_radius if prop_radius else None,
                "faceCount": int(row.get("count") or 0),
                "normalAreaM2": as_float(value.get("weightSum"), 0.0),
                "pressureAreaWeightedMeanPa": as_float(value.get("areaWeightedMean"), 0.0),
                "sectorPressureMomentXNm": moment,
                "fullEquivalentPressureMomentXNm": moment * sector_repeat,
                "absMomentSharePct": 100.0 * abs(moment) / total_abs_moment,
            }
        )

    for item in categories.values():
        item["fullEquivalentPressureMomentXNm"] = item["sectorPressureMomentXNm"] * sector_repeat
        item["absMomentSharePct"] = 100.0 * abs(item["sectorPressureMomentXNm"]) / total_abs_moment
    return list(categories.values()), rows


def build_row(summary, sample, openprop, sector_repeat, kt_den, kq_den):
    native_force_x = vec_x(sample.get("force"))
    native_moment_x = as_float(sample.get("momentXNm"))
    native_pressure_force_x = as_float(
        get_path(
            sample,
            ["nativeForceMomentQueries", "forces_x", "net-along-direction", "net-pressure-force-along-direction"],
        )
    )
    native_pressure_moment_x = as_float(
        get_path(
            sample,
            ["nativeForceMomentQueries", "moments_x", "net-along-direction", "net-pressure-moment-along-axis"],
        )
    )
    native_viscous_force_x = as_float(
        get_path(
            sample,
            ["nativeForceMomentQueries", "forces_x", "net-along-direction", "net-viscous-force-along-direction"],
        )
    )
    native_viscous_moment_x = as_float(
        get_path(
            sample,
            ["nativeForceMomentQueries", "moments_x", "net-along-direction", "net-viscous-moment-along-axis"],
        )
    )
    manual_pressure_force_x = vec_x(
        get_path(sample, ["surfaceMomentDecomposition", "combined", "pressure", "forceN"])
    )
    manual_pressure_moment_x = vec_x(
        get_path(sample, ["surfaceMomentDecomposition", "combined", "pressure", "momentNm"])
    )

    expected_thrust = openprop["expectedThrustN"]
    expected_torque = openprop["expectedTorqueNm"]
    expected_sector_thrust = expected_thrust / sector_repeat
    expected_sector_torque = expected_torque / sector_repeat

    native_sector_force_x = native_force_x / sector_repeat if native_force_x is not None else None
    native_sector_moment_x = native_moment_x / sector_repeat if native_moment_x is not None else None
    manual_full_pressure_force_x = (
        manual_pressure_force_x * sector_repeat if manual_pressure_force_x is not None else None
    )
    manual_full_pressure_moment_x = (
        manual_pressure_moment_x * sector_repeat if manual_pressure_moment_x is not None else None
    )

    return {
        "iteration": int(sample.get("iteration")),
        "nativeFullForceXN": native_force_x,
        "nativeFullMomentXNm": native_moment_x,
        "nativeFullAbsKT": signed_abs(coefficient(native_force_x, kt_den)),
        "nativeFullAbsKQ": signed_abs(coefficient(native_moment_x, kq_den)),
        "nativeFullThrustVsOpenPropFull": safe_ratio(native_force_x, expected_thrust),
        "nativeFullTorqueVsOpenPropFull": safe_ratio(signed_abs(native_moment_x), expected_torque),
        "nativeDivRepeatForceXN": native_sector_force_x,
        "nativeDivRepeatMomentXNm": native_sector_moment_x,
        "nativeDivRepeatAbsKT": signed_abs(coefficient(native_sector_force_x, kt_den)),
        "nativeDivRepeatAbsKQ": signed_abs(coefficient(native_sector_moment_x, kq_den)),
        "nativeDivRepeatThrustVsOpenPropFull": safe_ratio(native_sector_force_x, expected_thrust),
        "nativeDivRepeatTorqueVsOpenPropFull": safe_ratio(signed_abs(native_sector_moment_x), expected_torque),
        "nativeDivRepeatThrustVsExpectedSector": safe_ratio(native_sector_force_x, expected_sector_thrust),
        "nativeDivRepeatTorqueVsExpectedSector": safe_ratio(signed_abs(native_sector_moment_x), expected_sector_torque),
        "nativePressureForceXN": native_pressure_force_x,
        "nativePressureMomentXNm": native_pressure_moment_x,
        "nativeViscousForceXN": native_viscous_force_x,
        "nativeViscousMomentXNm": native_viscous_moment_x,
        "manualSectorPressureForceXN": manual_pressure_force_x,
        "manualSectorPressureMomentXNm": manual_pressure_moment_x,
        "manualSectorPressureAbsKT": signed_abs(coefficient(manual_pressure_force_x, kt_den)),
        "manualSectorPressureAbsKQ": signed_abs(coefficient(manual_pressure_moment_x, kq_den)),
        "manualSectorPressureThrustVsExpectedSector": safe_ratio(manual_pressure_force_x, expected_sector_thrust),
        "manualSectorPressureTorqueVsExpectedSector": safe_ratio(
            signed_abs(manual_pressure_moment_x), expected_sector_torque
        ),
        "manualSectorPressureThrustVsOpenPropFull": safe_ratio(manual_pressure_force_x, expected_thrust),
        "manualSectorPressureTorqueVsOpenPropFull": safe_ratio(
            signed_abs(manual_pressure_moment_x), expected_torque
        ),
        "manualFullEquivalentPressureForceXN": manual_full_pressure_force_x,
        "manualFullEquivalentPressureMomentXNm": manual_full_pressure_moment_x,
        "nativePressureToManualSectorForceRatio": safe_ratio(
            native_pressure_force_x, manual_pressure_force_x
        ),
        "nativePressureToManualSectorMomentRatio": safe_ratio(
            native_pressure_moment_x, manual_pressure_moment_x
        ),
        "massFlowImbalancePctOfInlet": as_float(sample.get("massFlowImbalancePctOfInlet")),
        "yPlusAreaWeighted": as_float(
            get_path(sample, ["loadingHealth", "yPlus", "areaWeightedMean"])
        ),
    }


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
        "--geometry-summary",
        default=(
            "openwater_domain_runs/"
            "op_0057_sector_periodic_120_tegap100_rootoverlap200_fusedcut_fluidsonly_20260524_01/"
            "op_0057_side_named_openwater_domain_summary.json"
        ),
    )
    parser.add_argument(
        "--candidate-csv",
        default=(
            "C:/AI_projects/openprop/OpenProp_v334/OpenProp_v3.3.4/Examples/"
            "ExP08_Outboard_15x23/outboard_15x23_candidates/openprop_ansys_candidates.csv"
        ),
    )
    parser.add_argument("--candidate-id", default="op_0057")
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--radial-csv",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_RADIAL_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    geometry = load_json(args.geometry_summary)
    candidate = load_candidate(args.candidate_csv, args.candidate_id)

    rho = as_float(summary["rho"])
    diameter = as_float(summary["diameterM"])
    n_rev_s = as_float(summary["nRevS"])
    kt_den, kq_den = coefficient_denominators(rho, n_rev_s, diameter)

    sector_angle = as_float(summary.get("sectorAngleDeg"), as_float(get_path(geometry, ["sector", "angleDeg"]), 360.0))
    sector_repeat = 360.0 / sector_angle
    z_blades = as_float(candidate["Z"])
    prop_radius = 0.5 * diameter
    hub_radius = 0.5 * as_float(candidate["Dhub"])
    rotor_radius = as_float(geometry.get("rotorRadiusMm"), 0.0) / 1000.0

    openprop = {
        "candidateId": args.candidate_id,
        "Z": z_blades,
        "D": as_float(candidate["D"]),
        "Dhub": as_float(candidate["Dhub"]),
        "N_rpm": as_float(candidate["N"]),
        "nRevS": as_float(candidate["N"]) / 60.0,
        "Js": as_float(candidate["Js"]),
        "CT": as_float(candidate["CT"]),
        "CQ": as_float(candidate["CQ"]),
        "KT": as_float(candidate["KT"]),
        "KQ": as_float(candidate["KQ"]),
        "EFFY": as_float(candidate["EFFY"]),
        "expectedThrustN": as_float(candidate["KT"]) * kt_den,
        "expectedTorqueNm": as_float(candidate["KQ"]) * kq_den,
    }
    openprop["expectedSectorThrustN"] = openprop["expectedThrustN"] / sector_repeat
    openprop["expectedSectorTorqueNm"] = openprop["expectedTorqueNm"] / sector_repeat

    monitor_samples = summary.get("monitorSamples") or [summary["reports"]]
    rows = [build_row(summary, sample, openprop, sector_repeat, kt_den, kq_den) for sample in monitor_samples]
    final = rows[-1]

    radial_bins = get_path(
        monitor_samples[-1],
        ["surfaceMomentDecomposition", "combined", "pressure", "radialBins"],
        [],
    )
    radial_categories, radial_rows = add_radial_categories(radial_bins, prop_radius, hub_radius, sector_repeat)

    final_pressure_moment_ratio = final.get("nativePressureToManualSectorMomentRatio")
    final_pressure_force_ratio = final.get("nativePressureToManualSectorForceRatio")
    pressure_moment_ratio_error_pct = (
        100.0 * abs(final_pressure_moment_ratio - sector_repeat) / sector_repeat
        if final_pressure_moment_ratio is not None
        else None
    )
    pressure_force_ratio_error_pct = (
        100.0 * abs(final_pressure_force_ratio - sector_repeat) / sector_repeat
        if final_pressure_force_ratio is not None
        else None
    )

    audit = {
        "sourceSummary": str(Path(args.summary)),
        "geometrySummary": str(Path(args.geometry_summary)),
        "candidateCsv": str(Path(args.candidate_csv)),
        "candidate": candidate,
        "openPropConvention": {
            "sourceFile": "C:/AI_projects/openprop/OpenProp_v334/OpenProp_v3.3.4/SourceCode/Forces.m",
            "evidence": [
                "CQ is assembled with a 4*Z multiplier.",
                "CT is documented as total thrust coefficient.",
                "KT and KQ are documented as total thrust and total torque coefficients.",
            ],
            "interpretation": "OpenProp KT/KQ are full-prop coefficients for Z=3, not per-blade coefficients.",
        },
        "geometry": {
            "sectorAngleDeg": sector_angle,
            "sectorRepeatCount": sector_repeat,
            "bladeCount": z_blades,
            "sectorRepeatMatchesBladeCount": abs(sector_repeat - z_blades) < 1.0e-9,
            "selectedSectorObjects": geometry.get("selectedSectorObjects"),
            "keptCutLabels": get_path(geometry, ["sector", "keptCutLabels"], []),
            "propRadiusM": prop_radius,
            "hubRadiusM": hub_radius,
            "rotorRadiusM": rotor_radius,
        },
        "coefficientInputs": {
            "rho": rho,
            "diameterM": diameter,
            "nRevS": n_rev_s,
            "thrustDenominator": kt_den,
            "torqueDenominator": kq_den,
        },
        "openPropTargets": openprop,
        "finalIteration": final,
        "radialMomentCategories": radial_categories,
        "diagnostics": {
            "nativePressureMomentToManualSectorRatio": final_pressure_moment_ratio,
            "nativePressureForceToManualSectorRatio": final_pressure_force_ratio,
            "sectorRepeatCount": sector_repeat,
            "pressureMomentRatioErrorFromSectorRepeatPct": pressure_moment_ratio_error_pct,
            "pressureForceRatioErrorFromSectorRepeatPct": pressure_force_ratio_error_pct,
            "nativeReportIsPeriodicFullEquivalent": (
                pressure_moment_ratio_error_pct is not None and pressure_moment_ratio_error_pct < 2.0
            ),
            "nativeFullTorqueVsOpenPropFull": final.get("nativeFullTorqueVsOpenPropFull"),
            "nativeDivRepeatTorqueVsOpenPropFull": final.get("nativeDivRepeatTorqueVsOpenPropFull"),
            "nativeDivRepeatTorqueVsExpectedSector": final.get("nativeDivRepeatTorqueVsExpectedSector"),
            "manualSectorPressureTorqueVsExpectedSector": final.get(
                "manualSectorPressureTorqueVsExpectedSector"
            ),
            "manualSectorPressureTorqueVsOpenPropFull": final.get(
                "manualSectorPressureTorqueVsOpenPropFull"
            ),
        },
        "finding": (
            "Fluent native reports are already scaled to the 120-degree sector repeat count. "
            "OpenProp KT/KQ are full-prop coefficients, so full-prop comparison should use the native "
            "full-equivalent Fluent values. Dividing Fluent by three only creates a diagnostic one-sector "
            "quantity; it should be compared to one-third of the OpenProp target, not to the full OpenProp "
            "target. On that correct sector basis, the current physical sector is still producing roughly "
            "three times the expected sector torque."
        ),
        "nextAction": (
            "Audit radial/section loading and geometry equivalence: compare OpenProp per-section dT/dQ "
            "against the Fluent radial pressure bins, and verify whether exported chord/area/camber are "
            "being interpreted with the intended per-blade convention."
        ),
        "rows": rows,
    }

    csv_path = Path(args.csv)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    radial_csv_path = Path(args.radial_csv)
    with radial_csv_path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(radial_rows[0].keys()))
        writer.writeheader()
        writer.writerows(radial_rows)

    json_path = Path(args.json)
    json_path.write_text(json.dumps(audit, indent=2), encoding="ascii")

    print(
        json.dumps(
            {
                "csv": str(csv_path),
                "radialCsv": str(radial_csv_path),
                "json": str(json_path),
                "nativeReportIsPeriodicFullEquivalent": audit["diagnostics"][
                    "nativeReportIsPeriodicFullEquivalent"
                ],
                "nativeFullTorqueVsOpenPropFull": final["nativeFullTorqueVsOpenPropFull"],
                "nativeDivRepeatTorqueVsExpectedSector": final[
                    "nativeDivRepeatTorqueVsExpectedSector"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
