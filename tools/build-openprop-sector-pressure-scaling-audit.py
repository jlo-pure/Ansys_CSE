import argparse
import csv
import json
import math
from pathlib import Path


OPENPROP_KT = 0.21475713581047939
OPENPROP_KQ = 0.05896


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def vec_x(value):
    if isinstance(value, list) and value:
        return float(value[0])
    return None


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def coefficient_denominators(summary):
    rho = float(summary["rho"])
    n_rev_s = float(summary["nRevS"])
    diameter = float(summary["diameterM"])
    kt_den = rho * (n_rev_s**2) * (diameter**4)
    kq_den = rho * (n_rev_s**2) * (diameter**5)
    return kt_den, kq_den


def classify_radius(r_mid, prop_radius, hub_radius):
    if r_mid < hub_radius:
        return "hub_or_root"
    if r_mid < 0.5 * prop_radius:
        return "blade_root_to_50R"
    if r_mid < 0.8 * prop_radius:
        return "blade_50_to_80R"
    if r_mid < prop_radius:
        return "blade_80_to_100R"
    return "beyond_nominal_radius_by_midpoint"


def add_category(categories, name, row):
    item = categories.setdefault(
        name,
        {
            "category": name,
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
    item["normalAreaM2"] += float((row.get("value") or {}).get("weightSum") or 0.0)
    item["sectorPressureMomentXNm"] += float(row.get("momentXNm") or 0.0)
    r_min = float(row.get("rMinM") or 0.0)
    r_max = float(row.get("rMaxM") or 0.0)
    item["minR"] = r_min if item["minR"] is None else min(item["minR"], r_min)
    item["maxR"] = r_max if item["maxR"] is None else max(item["maxR"], r_max)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_sector_periodic120_restart150_chunk25_20260523_2220/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--geometry-summary",
        default=(
            "openwater_domain_runs/"
            "op_0057_sector_periodic_120_20260523_212059/"
            "op_0057_side_named_openwater_domain_summary.json"
        ),
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_SECTOR_PRESSURE_SCALING_AUDIT_20260523.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_SECTOR_PRESSURE_SCALING_AUDIT_20260523.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    geometry = load_json(args.geometry_summary)
    reports = summary["reports"]
    native_moment = reports["nativeForceMomentQueries"]["moments_x"]["net-along-direction"]
    native_force = reports["nativeForceMomentQueries"]["forces_x"]["net-along-direction"]
    pressure_zone = reports["surfaceMomentDecomposition"]["zones"]["rotating_fluid-solid:1"]["pressure"]
    radial_bins = reports["surfaceMomentDecomposition"]["combined"]["pressure"]["radialBins"]

    diameter = float(summary["diameterM"])
    prop_radius = 0.5 * diameter
    hub_radius = 0.5 * float((geometry.get("sideSplitBladeBuild") or {}).get("hubDiameterM", 0.1143) or 0.1143)
    # The source target is a 4.5 inch hub, and the geometry summary records a 57.15 mm hub sector.
    hub_radius = 0.05715
    sector_angle = float(summary["sectorAngleDeg"])
    sector_repeat = 360.0 / sector_angle
    kt_den, kq_den = coefficient_denominators(summary)

    native_total_fx = float(reports["force"][0])
    native_total_mx = float(reports["momentXNm"])
    native_pressure_fx = float(native_force["net-pressure-force-along-direction"])
    native_pressure_mx = float(native_moment["net-pressure-moment-along-axis"])
    native_viscous_fx = float(native_force["net-viscous-force-along-direction"])
    native_viscous_mx = float(native_moment["net-viscous-moment-along-axis"])
    manual_pressure_fx = float(pressure_zone["forcePlusNormalN"][0])
    manual_pressure_mx = float(pressure_zone["momentPlusNormalNm"][0])

    expected_thrust = OPENPROP_KT * kt_den
    expected_torque = OPENPROP_KQ * kq_den
    manual_pressure_repeat_fx = manual_pressure_fx * sector_repeat
    manual_pressure_repeat_mx = manual_pressure_mx * sector_repeat
    native_pressure_fx_ratio = native_pressure_fx / manual_pressure_fx if manual_pressure_fx else None
    native_pressure_mx_ratio = native_pressure_mx / manual_pressure_mx if manual_pressure_mx else None

    categories = {}
    rows = []
    total_abs_moment = sum(abs(float(row.get("momentXNm") or 0.0)) for row in radial_bins) or 1.0
    fully_beyond_moment = 0.0
    midpoint_beyond_moment = 0.0
    max_r = 0.0
    for row in radial_bins:
        r_min = float(row["rMinM"])
        r_max = float(row["rMaxM"])
        r_mid = float(row["rMidM"])
        max_r = max(max_r, r_max)
        category = classify_radius(r_mid, prop_radius, hub_radius)
        add_category(categories, category, row)
        moment = float(row.get("momentXNm") or 0.0)
        if r_mid >= prop_radius:
            midpoint_beyond_moment += abs(moment)
        if r_min >= prop_radius:
            fully_beyond_moment += abs(moment)
        value = row.get("value") or {}
        rows.append(
            {
                "category": category,
                "rMinM": r_min,
                "rMidM": r_mid,
                "rMaxM": r_max,
                "rMidOverR": r_mid / prop_radius,
                "faceCount": int(row.get("count") or 0),
                "normalAreaM2": float(value.get("weightSum") or 0.0),
                "pressureAreaWeightedMeanPa": float(value.get("areaWeightedMean") or 0.0),
                "sectorPressureMomentXNm": moment,
                "fullEquivalentPressureMomentXNm": moment * sector_repeat,
                "absMomentSharePct": 100.0 * abs(moment) / total_abs_moment,
            }
        )

    for item in categories.values():
        item["fullEquivalentPressureMomentXNm"] = item["sectorPressureMomentXNm"] * sector_repeat
        item["absMomentSharePct"] = 100.0 * abs(item["sectorPressureMomentXNm"]) / total_abs_moment

    rotor_radius_m = float(geometry.get("rotorRadiusMm") or 0.0) / 1000.0
    audit = {
        "sourceSummary": str(Path(args.summary)),
        "geometrySummary": str(Path(args.geometry_summary)),
        "sectorAngleDeg": sector_angle,
        "sectorRepeatCount": sector_repeat,
        "diameterM": diameter,
        "propRadiusM": prop_radius,
        "hubRadiusM": hub_radius,
        "rotorRadiusM": rotor_radius_m,
        "maxPressureBinRadiusM": max_r,
        "openPropTarget": {
            "KT": OPENPROP_KT,
            "KQ": OPENPROP_KQ,
            "expectedThrustN": expected_thrust,
            "expectedTorqueNm": expected_torque,
        },
        "nativeFluentReport": {
            "forceXN": native_total_fx,
            "momentXNm": native_total_mx,
            "KT": native_total_fx / kt_den,
            "KQ": native_total_mx / kq_den,
            "absKT": abs(native_total_fx / kt_den),
            "absKQ": abs(native_total_mx / kq_den),
            "pressureForceXN": native_pressure_fx,
            "pressureMomentXNm": native_pressure_mx,
            "viscousForceXN": native_viscous_fx,
            "viscousMomentXNm": native_viscous_mx,
            "thrustVsOpenProp": native_total_fx / expected_thrust if expected_thrust else None,
            "torqueVsOpenProp": abs(native_total_mx) / expected_torque if expected_torque else None,
        },
        "sectorOnlyNativeEquivalent": {
            "forceXN": native_total_fx / sector_repeat,
            "momentXNm": native_total_mx / sector_repeat,
            "KT": (native_total_fx / sector_repeat) / kt_den,
            "KQ": (native_total_mx / sector_repeat) / kq_den,
            "absKT": abs((native_total_fx / sector_repeat) / kt_den),
            "absKQ": abs((native_total_mx / sector_repeat) / kq_den),
            "thrustVsOpenProp": (native_total_fx / sector_repeat) / expected_thrust if expected_thrust else None,
            "torqueVsOpenProp": abs(native_total_mx / sector_repeat) / expected_torque if expected_torque else None,
        },
        "manualSurfacePressureIntegration": {
            "sectorPressureForceXN": manual_pressure_fx,
            "sectorPressureMomentXNm": manual_pressure_mx,
            "fullEquivalentPressureForceXN": manual_pressure_repeat_fx,
            "fullEquivalentPressureMomentXNm": manual_pressure_repeat_mx,
            "nativePressureForceToManualSectorRatio": native_pressure_fx_ratio,
            "nativePressureMomentToManualSectorRatio": native_pressure_mx_ratio,
            "nativePressureRatioMatchesSectorRepeat": (
                native_pressure_mx_ratio is not None
                and abs(native_pressure_mx_ratio - sector_repeat) / sector_repeat < 0.10
            ),
        },
        "radialMomentCategories": list(categories.values()),
        "diagnostics": {
            "midpointBeyondNominalRadiusMomentSharePct": 100.0 * midpoint_beyond_moment / total_abs_moment,
            "fullyBeyondNominalRadiusMomentSharePct": 100.0 * fully_beyond_moment / total_abs_moment,
            "maxPressureBinRadiusOverPropRadius": max_r / prop_radius,
            "maxPressureBinRadiusOverRotorRadius": max_r / rotor_radius_m if rotor_radius_m else None,
            "pressureMomentDominatesNativeTorque": abs(native_pressure_mx) / max(abs(native_total_mx), 1.0e-12),
            "simpleSectorScalingDoesNotFixTorque": (
                abs(native_total_mx / sector_repeat) / expected_torque > 5.0
                if expected_torque
                else None
            ),
        },
        "finding": (
            "Native Fluent reports appear full-sector-periodic scaled, but even sector-only "
            "torque remains far above OpenProp. The radial pressure moment is dominated by "
            "outer/tip and beyond-nominal-radius faces, not by the hub/core."
        ),
    }

    csv_path = Path(args.csv)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    json_path = Path(args.json)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")

    print(json.dumps({
        "csv": str(csv_path),
        "json": str(json_path),
        "finding": audit["finding"],
        "nativePressureMomentToManualSectorRatio": native_pressure_mx_ratio,
        "sectorRepeatCount": sector_repeat,
        "sectorOnlyTorqueVsOpenProp": audit["sectorOnlyNativeEquivalent"]["torqueVsOpenProp"],
        "midpointBeyondNominalRadiusMomentSharePct": audit["diagnostics"]["midpointBeyondNominalRadiusMomentSharePct"],
    }, indent=2))


if __name__ == "__main__":
    main()
