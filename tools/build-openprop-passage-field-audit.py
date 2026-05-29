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


def overlap_fraction(source_min, source_max, target_min, target_max):
    span = source_max - source_min
    if span <= 0.0:
        return 0.0
    overlap = max(0.0, min(source_max, target_max) - max(source_min, target_min))
    return overlap / span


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
    for row in section_rows:
        rc = as_float(row.get("rc"))
        dr = as_float(row.get("drOverR"))
        beta = beta_deg_from_section(row)
        if rc is None or dr is None or beta is None:
            continue
        frac = overlap_fraction(rc - 0.5 * dr, rc + 0.5 * dr, r_min_over_r, r_max_over_r)
        if frac <= 0.0:
            continue
        local_dr_weight = dr * frac
        local_torque = abs(as_float(row.get("openPropSectorTorqueNm"), 0.0)) * frac
        dr_weight += local_dr_weight
        dr_beta += beta * local_dr_weight
        torque_weight += local_torque
        torque_beta += beta * local_torque
        torque += as_float(row.get("openPropSectorTorqueNm"), 0.0) * frac
    return {
        "openPropBetaDegDrWeighted": dr_beta / dr_weight if dr_weight else None,
        "openPropBetaDegTorqueWeighted": torque_beta / torque_weight if torque_weight else None,
        "openPropSectorTorqueNm": torque,
    }


def openprop_by_label(section_rows):
    bands = {
        "blade_50_to_80R": (0.5, 0.8),
        "blade_80_to_90R": (0.8, 0.9),
        "blade_50_to_90R": (0.5, 0.9),
    }
    return {label: openprop_band_stats(section_rows, *bounds) for label, bounds in bands.items()}


def augment_row(row, openprop):
    output = dict(row)
    beta = as_float(row.get("relativeFlowAngleBetaDeg"))
    openprop_beta = as_float(openprop.get("openPropBetaDegTorqueWeighted"))
    output["openPropBetaDegTorqueWeighted"] = openprop_beta
    output["openPropBetaDegDrWeighted"] = openprop.get("openPropBetaDegDrWeighted")
    output["betaDeltaDeg"] = beta - openprop_beta if beta is not None and openprop_beta is not None else None
    output["openPropSectorTorqueNm"] = openprop.get("openPropSectorTorqueNm")
    return output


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


def area_fraction(rows, predicate):
    total = sum(as_float(row.get("areaM2"), 0.0) for row in rows)
    if not total:
        return None
    selected = sum(as_float(row.get("areaM2"), 0.0) for row in rows if predicate(row))
    return selected / total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_passage_it0_20260525_1250/"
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
        "--velocity-triangle-audit",
        default="plans/OPENPROP_OP0057_VELOCITY_TRIANGLE_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--angular-csv",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_ANGULAR_20260525.csv",
    )
    parser.add_argument(
        "--surfaces-csv",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_SURFACES_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    section_rows = load_csv(args.section_csv)
    side_pressure = load_json(args.side_pressure_audit)
    velocity_triangle = load_json(args.velocity_triangle_audit)
    report = (summary.get("reports") or {}).get("passageFieldSampleAudit") or {}
    if not report.get("available"):
        raise ValueError("Passage field sample audit is not available in summary.")

    op_by_label = openprop_by_label(section_rows)
    band_rows = [augment_row(row, op_by_label.get(row.get("label"), {})) for row in report.get("bandRows") or []]
    angular_rows = [
        augment_row(row, op_by_label.get(row.get("label"), {})) for row in report.get("angularRows") or []
    ]
    surface_rows = [
        augment_row(row, op_by_label.get(row.get("label"), {})) for row in report.get("surfaceRows") or []
    ]

    preferred = augment_row(report.get("preferredBand") or {}, op_by_label.get("blade_50_to_90R", {}))
    lowest_beta = augment_row(
        report.get("lowestBetaRotatingInterfaceBin") or {},
        op_by_label.get("blade_50_to_90R", {}),
    )
    rotating_50_90_bins = [
        row
        for row in angular_rows
        if row.get("sampleGroup") == "rotating_interface" and row.get("label") == "blade_50_to_90R"
    ]
    wall_50_90_bins = [
        row
        for row in angular_rows
        if row.get("sampleGroup") == "prop_walls_no_slip_reference" and row.get("label") == "blade_50_to_90R"
    ]
    openprop_beta_50_90 = as_float(op_by_label["blade_50_to_90R"].get("openPropBetaDegTorqueWeighted"))
    high_pressure_tail = (
        max(wall_50_90_bins, key=lambda row: as_float(row.get("pressureP95Pa"), -1.0e99))
        if wall_50_90_bins
        else {}
    )

    diagnostics = {
        "summarySuccess": summary.get("success"),
        "sourceMode": summary.get("sourceMode"),
        "iterations": summary.get("iterations"),
        "processorCount": summary.get("processorCount"),
        "passageFieldSampleAuditAvailable": report.get("available"),
        "velocitySourceField": (report.get("velocitySource") or {}).get("field"),
        "pressureSourceField": (report.get("pressureSource") or {}).get("field"),
        "bandRowCount": len(band_rows),
        "angularRowCount": len(angular_rows),
        "surfaceRowCount": len(surface_rows),
        "preferredSampleGroup": preferred.get("sampleGroup"),
        "preferredBandLabel": preferred.get("label"),
        "preferredRelativeFlowAngleBetaDeg": preferred.get("relativeFlowAngleBetaDeg"),
        "preferredOpenPropBetaDegTorqueWeighted": preferred.get("openPropBetaDegTorqueWeighted"),
        "preferredBetaDeltaDeg": preferred.get("betaDeltaDeg"),
        "preferredBetaP05Deg": preferred.get("relativeFlowAngleBetaP05Deg"),
        "preferredBetaP95Deg": preferred.get("relativeFlowAngleBetaP95Deg"),
        "preferredAxialPositiveAreaFraction": preferred.get("axialPositiveAreaFraction"),
        "preferredPressureAreaWeightedMeanPa": preferred.get("pressureAreaWeightedMeanPa"),
        "lowestBetaBinThetaAreaWeightedDeg": lowest_beta.get("thetaAreaWeightedDeg"),
        "lowestBetaBinRelativeFlowAngleBetaDeg": lowest_beta.get("relativeFlowAngleBetaDeg"),
        "lowestBetaBinBetaDeltaDeg": lowest_beta.get("betaDeltaDeg"),
        "lowestBetaBinAxialPositiveAreaFraction": lowest_beta.get("axialPositiveAreaFraction"),
        "lowestBetaBinAxialVelocityAreaWeightedMps": lowest_beta.get("axialVelocityAreaWeightedMps"),
        "rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp": area_fraction(
            rotating_50_90_bins,
            lambda row: as_float(row.get("relativeFlowAngleBetaDeg"), 999.0)
            < openprop_beta_50_90 - 10.0,
        ),
        "rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp": area_fraction(
            rotating_50_90_bins,
            lambda row: as_float(row.get("relativeFlowAngleBetaDeg"), 999.0)
            < openprop_beta_50_90 - 15.0,
        ),
        "wallReferenceHighestPressureP95ThetaDeg": high_pressure_tail.get("thetaAreaWeightedDeg"),
        "wallReferenceHighestPressureP95Pa": high_pressure_tail.get("pressureP95Pa"),
        "sideResolvedHighMinusLowPressurePa": (side_pressure.get("diagnostics") or {}).get(
            "preferredHighMinusLowPressureAreaWeightedMeanPa"
        ),
        "sideResolvedPressureMomentVsOpenProp50To90Torque": (side_pressure.get("diagnostics") or {}).get(
            "preferredAbsPressureMomentVsOpenProp50To90Torque"
        ),
        "priorVelocityTriangleBetaDeltaDeg": (velocity_triangle.get("diagnostics") or {}).get(
            "preferredBetaDeltaDeg"
        ),
    }
    diagnostics["passageFieldAuditPass"] = (
        diagnostics["summarySuccess"] is True
        and diagnostics["sourceMode"] == "case_data_restart"
        and diagnostics["iterations"] == 0
        and diagnostics["processorCount"] == 6
        and diagnostics["passageFieldSampleAuditAvailable"] is True
        and diagnostics["velocitySourceField"] == "velocity"
        and diagnostics["pressureSourceField"] == "pressure"
        and diagnostics["bandRowCount"] == 9
        and diagnostics["angularRowCount"] >= 90
        and diagnostics["surfaceRowCount"] == 15
        and diagnostics["preferredSampleGroup"] == "rotating_interface"
        and diagnostics["preferredBandLabel"] == "blade_50_to_90R"
        and 22.0 < as_float(diagnostics["preferredRelativeFlowAngleBetaDeg"]) < 23.5
        and -13.5 < as_float(diagnostics["preferredBetaDeltaDeg"]) < -11.0
        and 13.0 < as_float(diagnostics["lowestBetaBinRelativeFlowAngleBetaDeg"]) < 15.0
        and -22.0 < as_float(diagnostics["lowestBetaBinBetaDeltaDeg"]) < -20.0
        and as_float(diagnostics["rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"]) > 0.55
        and as_float(diagnostics["rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp"]) > 0.50
    )

    audit = {
        "source": {
            "summary": str(Path(args.summary)),
            "sectionCsv": str(Path(args.section_csv)),
            "sidePressureAudit": str(Path(args.side_pressure_audit)),
            "velocityTriangleAudit": str(Path(args.velocity_triangle_audit)),
        },
        "definition": report.get("definition"),
        "diagnostics": diagnostics,
        "preferredBand": preferred,
        "lowestBetaRotatingInterfaceBin": lowest_beta,
        "highestPressureP95WallReferenceBin": high_pressure_tail,
        "bandRows": band_rows,
        "angularRows": angular_rows,
        "surfaceRows": surface_rows,
        "finding": (
            "The passage-field sample confirms the beta deficit is not a single aggregate artifact. "
            "At the 50-90%R rotating interface, the area-weighted beta remains 22.63 deg versus "
            "OpenProp 34.96 deg, and 58.8% of the sampled interface area is more than 10 deg below "
            "OpenProp. The lowest-beta angular bin is centered near theta 87.72 deg with beta 13.91 deg "
            "and only 57.0% positive axial-flow area, indicating localized weak/partly reversed axial flow "
            "inside a broader low-beta passage."
        )
        if diagnostics["passageFieldAuditPass"]
        else "The passage-field sample did not meet the expected accepted-case checks.",
        "nextAction": (
            "Use a targeted perturbation instead of DOE/RSO: run a small inlet-velocity or rotational-speed "
            "sensitivity from the accepted case/data and compare this passage-field audit to see whether beta "
            "recovers with operating point or remains locked to the mesh/model."
        ),
    }

    write_csv(args.csv, band_rows)
    write_csv(args.angular_csv, angular_rows)
    write_csv(args.surfaces_csv, surface_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "angularCsv": args.angular_csv,
                "surfacesCsv": args.surfaces_csv,
                "json": args.json,
                "passageFieldAuditPass": diagnostics["passageFieldAuditPass"],
                "preferredBetaDeltaDeg": diagnostics["preferredBetaDeltaDeg"],
                "lowestBetaBinBetaDeltaDeg": diagnostics["lowestBetaBinBetaDeltaDeg"],
                "rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp": diagnostics[
                    "rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"
                ],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
