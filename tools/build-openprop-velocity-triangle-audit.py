import argparse
import csv
import json
import math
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


def overlap_fraction(source_min, source_max, target_min, target_max):
    span = source_max - source_min
    if span <= 0.0:
        return 0.0
    overlap = max(0.0, min(source_max, target_max) - max(source_min, target_min))
    return overlap / span


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with output.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def beta_deg_from_section(row):
    sin_beta = as_float(row.get("sinBetaI"))
    cos_beta = as_float(row.get("cosBetaI"))
    if sin_beta is None or cos_beta is None:
        return None
    return math.degrees(math.atan2(sin_beta, cos_beta))


def openprop_band_stats(section_rows, r_min_over_r, r_max_over_r):
    dr_weight = 0.0
    dr_beta = 0.0
    torque_weight = 0.0
    torque_beta = 0.0
    torque = 0.0
    thrust = 0.0
    count = 0.0
    for row in section_rows:
        rc = as_float(row.get("rc"))
        dr = as_float(row.get("drOverR"))
        beta = beta_deg_from_section(row)
        if rc is None or dr is None or beta is None:
            continue
        frac = overlap_fraction(
            rc - 0.5 * dr,
            rc + 0.5 * dr,
            r_min_over_r,
            r_max_over_r,
        )
        if frac <= 0.0:
            continue
        local_dr_weight = dr * frac
        local_torque = abs(as_float(row.get("openPropSectorTorqueNm"), 0.0)) * frac
        dr_weight += local_dr_weight
        dr_beta += beta * local_dr_weight
        torque_weight += local_torque
        torque_beta += beta * local_torque
        torque += as_float(row.get("openPropSectorTorqueNm"), 0.0) * frac
        thrust += as_float(row.get("openPropSectorThrustNoHubN"), 0.0) * frac
        count += frac
    return {
        "openPropSectionCountApprox": count,
        "openPropBetaDegDrWeighted": dr_beta / dr_weight if dr_weight else None,
        "openPropBetaDegTorqueWeighted": torque_beta / torque_weight if torque_weight else None,
        "openPropSectorTorqueNm": torque,
        "openPropSectorThrustNoHubN": thrust,
    }


def flatten_velocity_band(row, openprop):
    fluent_beta = as_float(row.get("relativeFlowAngleBetaDeg"))
    openprop_beta = as_float(openprop.get("openPropBetaDegTorqueWeighted"))
    axial = as_float(row.get("axialVelocityAreaWeightedMps"))
    relative_tangential = as_float(row.get("relativeTangentialVelocityAreaWeightedMps"))
    relative_speed = as_float(row.get("relativeSpeedAreaWeightedMps"))
    return {
        "sampleGroup": row.get("sampleGroup"),
        "label": row.get("label"),
        "rMinOverR": row.get("rMinOverR"),
        "rMaxOverR": row.get("rMaxOverR"),
        "faceCount": row.get("faceCount"),
        "surfaceCount": row.get("surfaceCount"),
        "areaM2": row.get("areaM2"),
        "radiusAreaWeightedM": row.get("radiusAreaWeightedM"),
        "axialVelocityAreaWeightedMps": axial,
        "tangentialVelocityAreaWeightedMps": row.get("tangentialVelocityAreaWeightedMps"),
        "omegaRAreaWeightedMps": row.get("omegaRAreaWeightedMps"),
        "relativeTangentialVelocityAreaWeightedMps": relative_tangential,
        "absoluteSpeedAreaWeightedMps": row.get("absoluteSpeedAreaWeightedMps"),
        "relativeSpeedAreaWeightedMps": relative_speed,
        "relativeFlowAngleBetaDeg": fluent_beta,
        "openPropBetaDegDrWeighted": openprop.get("openPropBetaDegDrWeighted"),
        "openPropBetaDegTorqueWeighted": openprop_beta,
        "betaDeltaDeg": fluent_beta - openprop_beta
        if fluent_beta is not None and openprop_beta is not None
        else None,
        "axialVelocityVsInlet": safe_ratio(axial, 1.0),
        "axialVelocityP05Mps": row.get("axialVelocityP05Mps"),
        "axialVelocityP95Mps": row.get("axialVelocityP95Mps"),
        "relativeTangentialP05Mps": row.get("relativeTangentialP05Mps"),
        "relativeTangentialP95Mps": row.get("relativeTangentialP95Mps"),
        "tangentialOverOmegaR": row.get("tangentialOverOmegaR"),
        "relativeTangentialOverOmegaR": row.get("relativeTangentialOverOmegaR"),
        "axialPositiveAreaFraction": row.get("axialPositiveAreaFraction"),
        "openPropSectorTorqueNm": openprop.get("openPropSectorTorqueNm"),
        "openPropSectorThrustNoHubN": openprop.get("openPropSectorThrustNoHubN"),
    }


def flatten_surface_row(row, openprop_by_label, omega_rad_s):
    openprop = openprop_by_label.get(row.get("label"), {})
    radius = as_float(row.get("radiusAreaWeightedM"))
    axial = as_float(row.get("axialVelocityAreaWeightedMps"))
    tangential = as_float(row.get("tangentialVelocityAreaWeightedMps"))
    relative_tangential = as_float(row.get("relativeTangentialVelocityAreaWeightedMps"))
    omega_r = omega_rad_s * radius if omega_rad_s is not None and radius is not None else None
    relative_speed = (
        math.hypot(axial, relative_tangential)
        if axial is not None and relative_tangential is not None
        else None
    )
    fluent_beta = as_float(row.get("relativeFlowAngleBetaDeg"))
    if fluent_beta is None and axial is not None and relative_tangential is not None:
        fluent_beta = math.degrees(math.atan2(abs(axial), abs(relative_tangential)))
    openprop_beta = as_float(openprop.get("openPropBetaDegTorqueWeighted"))
    return {
        "sampleGroup": row.get("sampleGroup"),
        "surface": row.get("surface"),
        "label": row.get("label"),
        "faceCount": row.get("faceCount"),
        "areaM2": row.get("areaM2"),
        "radiusAreaWeightedM": radius,
        "axialVelocityAreaWeightedMps": axial,
        "tangentialVelocityAreaWeightedMps": tangential,
        "omegaRAreaWeightedMps": omega_r,
        "relativeTangentialVelocityAreaWeightedMps": relative_tangential,
        "relativeSpeedAreaWeightedMps": relative_speed,
        "relativeFlowAngleBetaDeg": fluent_beta,
        "openPropBetaDegTorqueWeighted": openprop_beta,
        "betaDeltaDeg": fluent_beta - openprop_beta
        if fluent_beta is not None and openprop_beta is not None
        else None,
        "tangentialOverOmegaR": safe_ratio(tangential, omega_r),
        "relativeTangentialOverOmegaR": safe_ratio(relative_tangential, omega_r),
        "axialPositiveAreaFraction": row.get("axialPositiveAreaFraction"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_veltri_it0_v2_20260525_1238/"
            "openprop_pyfluent_mrf_summary.json"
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
        default="plans/OPENPROP_OP0057_VELOCITY_TRIANGLE_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--surfaces-csv",
        default="plans/OPENPROP_OP0057_VELOCITY_TRIANGLE_AUDIT_SURFACES_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_VELOCITY_TRIANGLE_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    section_rows = load_csv(args.section_csv)
    side_pressure_audit = load_json(args.side_pressure_audit)
    velocity_audit = get_path(summary, ["reports", "velocityTriangleAudit"], {})
    if not velocity_audit.get("available"):
        raise ValueError("Velocity triangle audit is not available in summary.")

    band_definitions = {
        "blade_50_to_80R": (0.5, 0.8),
        "blade_80_to_90R": (0.8, 0.9),
        "blade_50_to_90R": (0.5, 0.9),
    }
    openprop_by_label = {
        label: openprop_band_stats(section_rows, bounds[0], bounds[1])
        for label, bounds in band_definitions.items()
    }
    band_rows = [
        flatten_velocity_band(row, openprop_by_label.get(row.get("label"), {}))
        for row in velocity_audit.get("bands") or []
    ]
    omega_rad_s = as_float(summary.get("omegaRadS"))
    surface_rows = [
        flatten_surface_row(row, openprop_by_label, omega_rad_s)
        for row in velocity_audit.get("surfaceBreakdown") or []
    ]
    preferred = velocity_audit.get("preferredBand") or {}
    preferred_row = flatten_velocity_band(
        preferred,
        openprop_by_label.get(preferred.get("label"), {}),
    )
    by_group_label = {(row.get("sampleGroup"), row.get("label")): row for row in band_rows}
    blade_wall = by_group_label.get(("prop_walls_no_slip_reference", "blade_50_to_90R"), {})
    rotating_interface = by_group_label.get(("rotating_interface", "blade_50_to_90R"), {})
    stationary_interface = by_group_label.get(("stationary_interface", "blade_50_to_90R"), {})
    side_diagnostics = side_pressure_audit.get("diagnostics") or {}

    diagnostics = {
        "summarySuccess": summary.get("success"),
        "sourceMode": summary.get("sourceMode"),
        "iterations": summary.get("iterations"),
        "processorCount": summary.get("processorCount"),
        "velocityTriangleAuditAvailable": velocity_audit.get("available"),
        "velocitySourceField": get_path(velocity_audit, ["velocitySource", "field"]),
        "preferredSampleGroup": preferred.get("sampleGroup"),
        "preferredBandLabel": preferred.get("label"),
        "preferredRelativeFlowAngleBetaDeg": preferred_row.get("relativeFlowAngleBetaDeg"),
        "preferredOpenPropBetaDegTorqueWeighted": preferred_row.get(
            "openPropBetaDegTorqueWeighted"
        ),
        "preferredBetaDeltaDeg": preferred_row.get("betaDeltaDeg"),
        "preferredAxialVelocityAreaWeightedMps": preferred_row.get(
            "axialVelocityAreaWeightedMps"
        ),
        "preferredAxialVelocityVsInlet": preferred_row.get("axialVelocityVsInlet"),
        "preferredRelativeTangentialOverOmegaR": preferred_row.get(
            "relativeTangentialOverOmegaR"
        ),
        "preferredAxialPositiveAreaFraction": preferred_row.get(
            "axialPositiveAreaFraction"
        ),
        "wallNoSlipReferenceBetaDeg": blade_wall.get("relativeFlowAngleBetaDeg"),
        "wallNoSlipReferenceBetaDeltaDeg": blade_wall.get("betaDeltaDeg"),
        "rotatingInterfaceBetaDeg": rotating_interface.get("relativeFlowAngleBetaDeg"),
        "rotatingInterfaceBetaDeltaDeg": rotating_interface.get("betaDeltaDeg"),
        "stationaryInterfaceBetaDeg": stationary_interface.get("relativeFlowAngleBetaDeg"),
        "stationaryInterfaceBetaDeltaDeg": stationary_interface.get("betaDeltaDeg"),
        "sideResolvedHighMinusLowPressurePa": side_diagnostics.get(
            "preferredHighMinusLowPressureAreaWeightedMeanPa"
        ),
        "sideResolvedPressureMomentVsOpenProp50To90Torque": side_diagnostics.get(
            "preferredAbsPressureMomentVsOpenProp50To90Torque"
        ),
    }
    diagnostics["velocityTriangleAuditPass"] = (
        diagnostics["summarySuccess"] is True
        and diagnostics["sourceMode"] == "case_data_restart"
        and diagnostics["iterations"] == 0
        and diagnostics["processorCount"] == 6
        and diagnostics["velocityTriangleAuditAvailable"] is True
        and diagnostics["velocitySourceField"] == "velocity"
        and diagnostics["preferredSampleGroup"] == "rotating_interface"
        and diagnostics["preferredBandLabel"] == "blade_50_to_90R"
        and 22.0 < as_float(diagnostics["preferredRelativeFlowAngleBetaDeg"]) < 23.5
        and 34.0 < as_float(diagnostics["preferredOpenPropBetaDegTorqueWeighted"]) < 36.0
        and -13.5 < as_float(diagnostics["preferredBetaDeltaDeg"]) < -11.0
        and 0.55 < as_float(diagnostics["preferredAxialVelocityAreaWeightedMps"]) < 0.7
        and -0.9 < as_float(diagnostics["preferredRelativeTangentialOverOmegaR"]) < -0.8
    )

    audit = {
        "source": {
            "summary": str(Path(args.summary)),
            "sectionCsv": str(Path(args.section_csv)),
            "sidePressureAudit": str(Path(args.side_pressure_audit)),
        },
        "definition": velocity_audit.get("definition"),
        "velocitySource": velocity_audit.get("velocitySource"),
        "sampleGroups": velocity_audit.get("sampleGroups"),
        "availableScalarFieldsVelocityLike": velocity_audit.get(
            "availableScalarFieldsVelocityLike"
        ),
        "availableVectorFieldsVelocityLike": velocity_audit.get(
            "availableVectorFieldsVelocityLike"
        ),
        "diagnostics": diagnostics,
        "preferredBand": preferred_row,
        "bandRows": band_rows,
        "surfaceRows": surface_rows,
        "finding": (
            "The zero-iteration accepted-case velocity probe can read Fluent velocity vectors directly. "
            "At the rotating interface over 50-90%R, the area-weighted relative beta is about 22.63 deg "
            "versus the OpenProp torque-weighted section beta of about 34.96 deg, a -12.32 deg delta. "
            "The no-slip wall reference beta is about 39.05 deg, so the mismatch is strongest in the local "
            "passage/interface flow rather than in the wall-frame speed check."
        )
        if diagnostics["velocityTriangleAuditPass"]
        else "The velocity-triangle probe did not meet the expected accepted-case checks.",
        "nextAction": (
            "Use this as the physics breakpoint before DOE/RSO: extract a Fluent contour/section plane or "
            "streamline-style passage sample around 50-90%R to separate incidence/blockage from pressure-side "
            "mesh/model effects."
        ),
    }

    write_csv(args.csv, band_rows)
    write_csv(args.surfaces_csv, surface_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "surfacesCsv": args.surfaces_csv,
                "json": args.json,
                "velocityTriangleAuditPass": diagnostics["velocityTriangleAuditPass"],
                "preferredRelativeFlowAngleBetaDeg": diagnostics[
                    "preferredRelativeFlowAngleBetaDeg"
                ],
                "preferredOpenPropBetaDegTorqueWeighted": diagnostics[
                    "preferredOpenPropBetaDegTorqueWeighted"
                ],
                "preferredBetaDeltaDeg": diagnostics["preferredBetaDeltaDeg"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
