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


def augment_row(row, openprop, row_type):
    output = dict(row)
    beta = as_float(output.get("relativeFlowAngleBetaDeg"))
    openprop_beta = as_float(openprop.get("openPropBetaDegTorqueWeighted"))
    output["rowType"] = row_type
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


def min_metric(rows, key):
    values = [as_float(row.get(key)) for row in rows]
    values = [value for value in values if value is not None]
    return min(values) if values else None


def find_band(rows, sample_group, label):
    return next(
        (
            row
            for row in rows
            if row.get("sampleGroup") == sample_group and row.get("label") == label
        ),
        {},
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_internal_passage_probe_op0057_xm040_x000_xp040_20260525_1345/"
            "openprop_internal_passage_probe_summary.json"
        ),
    )
    parser.add_argument(
        "--section-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv",
    )
    parser.add_argument(
        "--prior-passage-audit",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--angular-csv",
        default="plans/OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_ANGULAR_20260525.csv",
    )
    parser.add_argument(
        "--surfaces-csv",
        default="plans/OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_SURFACES_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    section_rows = load_csv(args.section_csv)
    prior = load_json(args.prior_passage_audit)
    prior_diagnostics = prior.get("diagnostics") or {}
    op_by_label = openprop_by_label(section_rows)

    band_rows = [
        augment_row(row, op_by_label.get(row.get("label"), {}), "internal_band")
        for row in summary.get("bandRows") or []
    ]
    angular_rows = [
        augment_row(row, op_by_label.get(row.get("label"), {}), "internal_angular_bin")
        for row in summary.get("angularRows") or []
    ]
    surface_rows = [
        augment_row(row, op_by_label.get(row.get("label"), {}), "internal_surface_band")
        for row in summary.get("surfaceRows") or []
    ]

    preferred = augment_row(
        summary.get("preferredBand") or find_band(
            band_rows,
            "internal_passage_planes_aggregate",
            "blade_50_to_90R",
        ),
        op_by_label.get("blade_50_to_90R", {}),
        "internal_preferred_band",
    )
    lowest = augment_row(
        summary.get("lowestBetaAggregateBin") or {},
        op_by_label.get("blade_50_to_90R", {}),
        "internal_lowest_beta_aggregate_bin",
    )
    aggregate_50_90_angular = [
        row
        for row in angular_rows
        if row.get("sampleGroup") == "internal_passage_planes_aggregate"
        and row.get("label") == "blade_50_to_90R"
    ]
    openprop_beta_50_90 = as_float(op_by_label["blade_50_to_90R"].get("openPropBetaDegTorqueWeighted"))
    prior_interface_beta = as_float(prior_diagnostics.get("preferredRelativeFlowAngleBetaDeg"))
    internal_beta = as_float(preferred.get("relativeFlowAngleBetaDeg"))
    lowest_beta = as_float(lowest.get("relativeFlowAngleBetaDeg"))

    plane_names = [
        row.get("surface") for row in summary.get("createdSurfaces") or [] if row.get("surface")
    ]
    diagnostics = {
        "summarySuccess": summary.get("success"),
        "sourceMode": summary.get("sourceMode"),
        "caseDataExists": summary.get("caseDataExists"),
        "processorCount": summary.get("processorCount"),
        "errorCount": len(summary.get("errors") or []),
        "warningCount": len(summary.get("warnings") or []),
        "planeCount": len(plane_names),
        "planeSurfaces": plane_names,
        "planeXM": summary.get("planeXM"),
        "bandRowCount": len(band_rows),
        "angularRowCount": len(angular_rows),
        "surfaceRowCount": len(surface_rows),
        "preferredSampleGroup": preferred.get("sampleGroup"),
        "preferredBandLabel": preferred.get("label"),
        "preferredRelativeFlowAngleBetaDeg": internal_beta,
        "preferredOpenPropBetaDegTorqueWeighted": preferred.get("openPropBetaDegTorqueWeighted"),
        "preferredBetaDeltaDeg": preferred.get("betaDeltaDeg"),
        "preferredAxialPositiveAreaFraction": preferred.get("axialPositiveAreaFraction"),
        "preferredPressureAreaWeightedMeanPa": preferred.get("pressureAreaWeightedMeanPa"),
        "preferredCellVolumeMinM3": preferred.get("cellVolumeMinM3"),
        "preferredCellVolumeP05M3": preferred.get("cellVolumeP05M3"),
        "preferredOrthogonalQualityMin": preferred.get("orthogonalQualityMin"),
        "preferredOrthogonalQualityP05": preferred.get("orthogonalQualityP05"),
        "globalCellVolumeMinM3": min_metric(band_rows + angular_rows + surface_rows, "cellVolumeMinM3"),
        "globalOrthogonalQualityMin": min_metric(
            band_rows + angular_rows + surface_rows,
            "orthogonalQualityMin",
        ),
        "lowestBetaBinThetaAreaWeightedDeg": lowest.get("thetaAreaWeightedDeg"),
        "lowestBetaBinRelativeFlowAngleBetaDeg": lowest_beta,
        "lowestBetaBinBetaDeltaDeg": lowest.get("betaDeltaDeg"),
        "lowestBetaBinAxialPositiveAreaFraction": lowest.get("axialPositiveAreaFraction"),
        "lowestBetaBinOrthogonalQualityMin": lowest.get("orthogonalQualityMin"),
        "lowestBetaBinCellVolumeMinM3": lowest.get("cellVolumeMinM3"),
        "internalAreaFractionMoreThan10DegBelowOpenProp": area_fraction(
            aggregate_50_90_angular,
            lambda row: as_float(row.get("relativeFlowAngleBetaDeg"), 999.0)
            < openprop_beta_50_90 - 10.0,
        ),
        "internalAreaFractionMoreThan15DegBelowOpenProp": area_fraction(
            aggregate_50_90_angular,
            lambda row: as_float(row.get("relativeFlowAngleBetaDeg"), 999.0)
            < openprop_beta_50_90 - 15.0,
        ),
        "priorInterfaceBetaDeg": prior_interface_beta,
        "priorInterfaceBetaDeltaDeg": prior_diagnostics.get("preferredBetaDeltaDeg"),
        "priorInterfaceAreaFractionMoreThan10DegBelowOpenProp": prior_diagnostics.get(
            "rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"
        ),
        "priorInterfaceAreaFractionMoreThan15DegBelowOpenProp": prior_diagnostics.get(
            "rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp"
        ),
        "internalMinusPriorInterfaceBetaDeg": (
            internal_beta - prior_interface_beta
            if internal_beta is not None and prior_interface_beta is not None
            else None
        ),
    }
    diagnostics["internalPassagePlaneAuditPass"] = (
        diagnostics["summarySuccess"] is True
        and diagnostics["sourceMode"] == "case_data_restart"
        and diagnostics["caseDataExists"] is True
        and diagnostics["processorCount"] == 6
        and diagnostics["errorCount"] == 0
        and diagnostics["warningCount"] == 0
        and diagnostics["planeCount"] == 3
        and diagnostics["bandRowCount"] == 12
        and diagnostics["angularRowCount"] == 144
        and diagnostics["surfaceRowCount"] == 9
        and diagnostics["preferredSampleGroup"] == "internal_passage_planes_aggregate"
        and diagnostics["preferredBandLabel"] == "blade_50_to_90R"
        and 45.0 < as_float(diagnostics["preferredRelativeFlowAngleBetaDeg"]) < 48.0
        and 10.0 < as_float(diagnostics["preferredBetaDeltaDeg"]) < 13.0
        and 23.0 < as_float(diagnostics["internalMinusPriorInterfaceBetaDeg"]) < 25.0
        and -6.0 < as_float(diagnostics["lowestBetaBinBetaDeltaDeg"]) < -3.0
        and as_float(diagnostics["internalAreaFractionMoreThan10DegBelowOpenProp"]) == 0.0
        and as_float(diagnostics["priorInterfaceAreaFractionMoreThan10DegBelowOpenProp"]) > 0.55
        and as_float(diagnostics["preferredOrthogonalQualityMin"]) > 0.5
        and as_float(diagnostics["lowestBetaBinOrthogonalQualityMin"]) > 0.7
        and as_float(diagnostics["globalCellVolumeMinM3"]) is not None
    )

    audit = {
        "source": {
            "summary": args.summary,
            "sectionCsv": args.section_csv,
            "priorPassageAudit": args.prior_passage_audit,
        },
        "definition": (
            "Compares true internal x-coordinate iso-plane samples inside the rotating fluid "
            "against OpenProp section beta and the earlier rotor-stator cap/interface passage audit."
        ),
        "diagnostics": diagnostics,
        "preferredBand": preferred,
        "lowestBetaAggregateBin": lowest,
        "bandRows": band_rows,
        "angularRows": angular_rows,
        "surfaceRows": surface_rows,
        "finding": (
            "The internal passage-plane sample rejects the broad low-beta interpretation from the "
            "rotor-stator cap/interface probe. The true 50-90%R internal aggregate beta is "
            f"{internal_beta:.2f} deg versus OpenProp {openprop_beta_50_90:.2f} deg, while the "
            f"prior cap/interface beta was {prior_interface_beta:.2f} deg. No internal aggregate "
            "angular area is more than 10 deg below OpenProp, and the lowest internal beta bin "
            f"is only {as_float(lowest.get('betaDeltaDeg')):.2f} deg below OpenProp with local "
            "orthogonal quality above the acceptance floor."
        )
        if diagnostics["internalPassagePlaneAuditPass"]
        else "The internal passage-plane audit did not meet the expected accepted-case checks.",
        "nextAction": (
            "Do not start DOE/RSO yet. Shift the blocker from interface-incidence/blockage to "
            "pressure-loading and near-wall/model fidelity: run a focused blade-wall pressure and "
            "near-wall mesh/model probe on the high-load lobe before promoting parameters."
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
                "internalPassagePlaneAuditPass": diagnostics["internalPassagePlaneAuditPass"],
                "preferredBetaDeltaDeg": diagnostics["preferredBetaDeltaDeg"],
                "internalMinusPriorInterfaceBetaDeg": diagnostics[
                    "internalMinusPriorInterfaceBetaDeg"
                ],
                "internalAreaFractionMoreThan10DegBelowOpenProp": diagnostics[
                    "internalAreaFractionMoreThan10DegBelowOpenProp"
                ],
                "lowestBetaBinBetaDeltaDeg": diagnostics["lowestBetaBinBetaDeltaDeg"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
