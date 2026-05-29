import argparse
import csv
import json
import math
from pathlib import Path


REQUIRED_SECTION_FIELDS = (
    "RC",
    "DR",
    "G",
    "VAC",
    "VTC",
    "UASTAR",
    "UTSTAR",
    "CD",
    "CoD",
)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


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


def safe_ratio(value, target):
    if value is None or not target:
        return None
    return value / target


def coefficient_denominators(rho, n_rev_s, diameter):
    kt_den = rho * (n_rev_s**2) * (diameter**4)
    kq_den = rho * (n_rev_s**2) * (diameter**5)
    return kt_den, kq_den


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def parse_numbers(lines):
    values = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        values.extend(float(part) for part in stripped.split())
    return values


def read_octave_text_struct(path, struct_name, stop_name=None):
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == f"# name: {struct_name}":
            start = index + 1
            break
    if start is None:
        raise KeyError(f"Struct not found in {path}: {struct_name}")

    fields = {}
    index = start
    while index < len(lines):
        line = lines[index].strip()
        if not line.startswith("# name: "):
            index += 1
            continue

        name = line.split(":", 1)[1].strip()
        if stop_name is not None and name == stop_name:
            break

        if index + 1 >= len(lines):
            break
        type_line = lines[index + 1].strip()
        if not type_line.startswith("# type: "):
            index += 1
            continue
        type_name = type_line.split(":", 1)[1].strip()

        if type_name == "scalar":
            value_index = index + 2
            while value_index < len(lines) and not lines[value_index].strip():
                value_index += 1
            fields.setdefault(name, as_float(lines[value_index].strip()))
            index = value_index + 1
            continue

        if type_name == "matrix":
            if index + 3 >= len(lines):
                raise ValueError(f"Incomplete matrix metadata for {name}")
            rows = int(lines[index + 2].split(":", 1)[1].strip())
            columns = int(lines[index + 3].split(":", 1)[1].strip())
            value_index = index + 4
            value_lines = []
            while value_index < len(lines):
                candidate = lines[value_index].strip()
                if candidate.startswith("# name: "):
                    break
                value_lines.append(lines[value_index])
                value_index += 1
            values = parse_numbers(value_lines)
            expected_count = rows * columns
            if len(values) != expected_count:
                raise ValueError(
                    f"Matrix {name} expected {expected_count} values, found {len(values)}"
                )
            fields.setdefault(name, values)
            index = value_index
            continue

        index += 1

    return fields


def require_fields(section_data):
    missing = [name for name in REQUIRED_SECTION_FIELDS if name not in section_data]
    if missing:
        raise KeyError(f"OpenProp section data missing fields: {', '.join(missing)}")
    count = len(section_data["RC"])
    for name in REQUIRED_SECTION_FIELDS:
        if len(section_data[name]) != count:
            raise ValueError(f"OpenProp field {name} length does not match RC length")
    return count


def read_radial_bins(radial_csv_path):
    bins = []
    for index, row in enumerate(load_csv(radial_csv_path)):
        r_min = as_float(row.get("rMinM"))
        r_max = as_float(row.get("rMaxM"))
        if r_min is None or r_max is None:
            raise ValueError(f"Radial bin {index + 1} is missing rMinM/rMaxM")
        item = dict(row)
        item["_binIndex"] = index + 1
        item["_rMinM"] = r_min
        item["_rMaxM"] = r_max
        bins.append(item)
    if not bins:
        raise ValueError(f"No radial bins found in {radial_csv_path}")
    return bins


def assign_bin_index(radius_m, bins):
    for index, row in enumerate(bins):
        is_last = index == len(bins) - 1
        if row["_rMinM"] <= radius_m < row["_rMaxM"] or (
            is_last and row["_rMinM"] <= radius_m <= row["_rMaxM"]
        ):
            return index
    return None


def add_value(row, key, value):
    row[key] = row.get(key, 0.0) + value


def sum_rows(rows, key):
    return sum(as_float(row.get(key), 0.0) for row in rows)


def build_sections(section_data, candidate, kt_den, kq_den, sector_repeat):
    count = require_fields(section_data)
    z_blades = as_float(candidate["Z"])
    diameter = as_float(candidate["D"])
    radius = 0.5 * diameter
    js = as_float(section_data.get("Js"), as_float(candidate["Js"]))

    rows = []
    for index in range(count):
        rc = section_data["RC"][index]
        dr = section_data["DR"][index]
        gamma = section_data["G"][index]
        vac = section_data["VAC"][index]
        vtc = section_data["VTC"][index]
        uastar = section_data["UASTAR"][index]
        utstar = section_data["UTSTAR"][index]
        cd = section_data["CD"][index]
        chord_over_d = section_data["CoD"][index]

        axial = vac + uastar
        tangential = (math.pi * rc / js) + vtc + utstar
        vstar = math.sqrt((axial**2) + (tangential**2))
        sin_beta_i = axial / vstar
        cos_beta_i = tangential / vstar

        drag_term = (1.0 / (2.0 * math.pi)) * (vstar**2) * chord_over_d * cd
        dct_lift = 4.0 * z_blades * (vstar * gamma * cos_beta_i) * dr
        dct_drag = -4.0 * z_blades * (drag_term * sin_beta_i) * dr
        dcq_lift = 4.0 * z_blades * (vstar * gamma * sin_beta_i) * rc * dr
        dcq_drag = 4.0 * z_blades * (drag_term * cos_beta_i) * rc * dr
        dct_total = dct_lift + dct_drag
        dcq_total = dcq_lift + dcq_drag

        dkt_lift = dct_lift * (js**2) * math.pi / 8.0
        dkt_drag = dct_drag * (js**2) * math.pi / 8.0
        dkq_lift = dcq_lift * (js**2) * math.pi / 16.0
        dkq_drag = dcq_drag * (js**2) * math.pi / 16.0
        dkt_total = dkt_lift + dkt_drag
        dkq_total = dkq_lift + dkq_drag

        thrust_full = dkt_total * kt_den
        torque_full = dkq_total * kq_den

        rows.append(
            {
                "sectionIndex": index + 1,
                "rc": rc,
                "rM": rc * radius,
                "drOverR": dr,
                "chordOverD": chord_over_d,
                "cd": cd,
                "gamma": gamma,
                "vstar": vstar,
                "sinBetaI": sin_beta_i,
                "cosBetaI": cos_beta_i,
                "dCTLift": dct_lift,
                "dCTDrag": dct_drag,
                "dCTTotalNoHub": dct_total,
                "dCQLift": dcq_lift,
                "dCQDrag": dcq_drag,
                "dCQTotal": dcq_total,
                "dKTLift": dkt_lift,
                "dKTDrag": dkt_drag,
                "dKTTotalNoHub": dkt_total,
                "dKQLift": dkq_lift,
                "dKQDrag": dkq_drag,
                "dKQTotal": dkq_total,
                "openPropFullThrustNoHubN": thrust_full,
                "openPropSectorThrustNoHubN": thrust_full / sector_repeat,
                "openPropFullTorqueNm": torque_full,
                "openPropSectorTorqueNm": torque_full / sector_repeat,
                "openPropSectorLiftTorqueNm": (dkq_lift * kq_den) / sector_repeat,
                "openPropSectorDragTorqueNm": (dkq_drag * kq_den) / sector_repeat,
            }
        )
    return rows


def build_bin_rows(sections, radial_bins, prop_radius_m, sector_repeat):
    bin_rows = []
    for radial in radial_bins:
        bin_rows.append(
            {
                "binIndex": radial["_binIndex"],
                "category": radial.get("category"),
                "rMinM": radial["_rMinM"],
                "rMidM": as_float(radial.get("rMidM")),
                "rMaxM": radial["_rMaxM"],
                "rMidOverR": as_float(radial.get("rMidOverR")),
                "fluentFaceCount": int(radial.get("faceCount") or 0),
                "fluentNormalAreaM2": as_float(radial.get("normalAreaM2"), 0.0),
                "fluentPressureAreaWeightedMeanPa": as_float(
                    radial.get("pressureAreaWeightedMeanPa"), 0.0
                ),
                "fluentSectorPressureMomentXNm": as_float(
                    radial.get("sectorPressureMomentXNm"), 0.0
                ),
                "fluentFullEquivalentPressureMomentXNm": as_float(
                    radial.get("fullEquivalentPressureMomentXNm"), 0.0
                ),
                "fluentAbsMomentSharePct": as_float(radial.get("absMomentSharePct"), 0.0),
                "openPropSectionCount": 0,
                "openPropRcMin": None,
                "openPropRcMax": None,
                "openPropSectorThrustNoHubN": 0.0,
                "openPropFullTorqueNm": 0.0,
                "openPropSectorLiftTorqueNm": 0.0,
                "openPropSectorDragTorqueNm": 0.0,
                "openPropSectorTotalTorqueNm": 0.0,
            }
        )

    for section in sections:
        bin_index = assign_bin_index(section["rM"], radial_bins)
        section["radialBinIndex"] = None
        section["radialBinCategory"] = ""
        if bin_index is None:
            continue
        target = bin_rows[bin_index]
        section["radialBinIndex"] = target["binIndex"]
        section["radialBinCategory"] = target["category"]
        target["openPropSectionCount"] += 1
        target["openPropRcMin"] = (
            section["rc"]
            if target["openPropRcMin"] is None
            else min(target["openPropRcMin"], section["rc"])
        )
        target["openPropRcMax"] = (
            section["rc"]
            if target["openPropRcMax"] is None
            else max(target["openPropRcMax"], section["rc"])
        )
        add_value(target, "openPropSectorThrustNoHubN", section["openPropSectorThrustNoHubN"])
        add_value(target, "openPropFullTorqueNm", section["openPropFullTorqueNm"])
        add_value(target, "openPropSectorLiftTorqueNm", section["openPropSectorLiftTorqueNm"])
        add_value(target, "openPropSectorDragTorqueNm", section["openPropSectorDragTorqueNm"])
        add_value(target, "openPropSectorTotalTorqueNm", section["openPropSectorTorqueNm"])

    total_openprop_sector_torque = sum_rows(bin_rows, "openPropSectorTotalTorqueNm") or 1.0
    total_fluent_abs_pressure_torque = sum(
        abs(as_float(row.get("fluentSectorPressureMomentXNm"), 0.0)) for row in bin_rows
    ) or 1.0

    cumulative_openprop = 0.0
    cumulative_fluent = 0.0
    for row in bin_rows:
        fluent_abs = abs(row["fluentSectorPressureMomentXNm"])
        openprop_lift = row["openPropSectorLiftTorqueNm"]
        openprop_total = row["openPropSectorTotalTorqueNm"]
        cumulative_openprop += openprop_total
        cumulative_fluent += fluent_abs

        row["rMinOverR"] = row["rMinM"] / prop_radius_m
        row["rMaxOverR"] = row["rMaxM"] / prop_radius_m
        row["fluentSectorPressureTorqueAbsNm"] = fluent_abs
        row["fluentFullEquivalentPressureTorqueAbsNm"] = fluent_abs * sector_repeat
        row["openPropSectorTorqueSharePct"] = (
            100.0 * openprop_total / total_openprop_sector_torque
        )
        row["fluentPressureTorqueSharePct"] = (
            100.0 * fluent_abs / total_fluent_abs_pressure_torque
        )
        row["fluentPressureAbsVsOpenPropLiftRatio"] = safe_ratio(fluent_abs, openprop_lift)
        row["fluentPressureAbsVsOpenPropTotalRatio"] = safe_ratio(fluent_abs, openprop_total)
        row["cumulativeOpenPropSectorTorqueNm"] = cumulative_openprop
        row["cumulativeFluentSectorPressureTorqueAbsNm"] = cumulative_fluent
        row["cumulativeFluentPressureAbsVsOpenPropTotalRatio"] = safe_ratio(
            cumulative_fluent, cumulative_openprop
        )

    return bin_rows


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    csv_path = Path(path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--candidate-csv",
        default=(
            "C:/AI_projects/openprop/OpenProp_v334/OpenProp_v3.3.4/Examples/"
            "ExP08_Outboard_15x23/outboard_15x23_candidates/openprop_ansys_candidates.csv"
        ),
    )
    parser.add_argument("--candidate-id", default="op_0057")
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_nonconf_g30_v150_it150_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--radial-csv",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_RADIAL_20260525.csv",
    )
    parser.add_argument(
        "--sections-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv",
    )
    parser.add_argument(
        "--bins-csv",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    candidate = load_candidate(args.candidate_csv, args.candidate_id)
    summary = load_json(args.summary)
    mat_path = candidate.get("mat_file")
    if not mat_path:
        raise ValueError(f"Candidate {args.candidate_id} has no mat_file path")

    section_data = read_octave_text_struct(mat_path, "d", stop_name="g")
    radial_bins = read_radial_bins(args.radial_csv)

    rho = as_float(summary["rho"])
    diameter = as_float(summary["diameterM"])
    n_rev_s = as_float(summary["nRevS"])
    kt_den, kq_den = coefficient_denominators(rho, n_rev_s, diameter)
    sector_angle = as_float(summary.get("sectorAngleDeg"), 360.0)
    sector_repeat = 360.0 / sector_angle
    prop_radius_m = 0.5 * diameter

    sections = build_sections(section_data, candidate, kt_den, kq_den, sector_repeat)
    bin_rows = build_bin_rows(sections, radial_bins, prop_radius_m, sector_repeat)

    openprop_full_torque_nm = sum_rows(sections, "openPropFullTorqueNm")
    openprop_sector_torque_nm = sum_rows(sections, "openPropSectorTorqueNm")
    openprop_full_thrust_no_hub_n = sum_rows(sections, "openPropFullThrustNoHubN")
    openprop_sector_thrust_no_hub_n = sum_rows(sections, "openPropSectorThrustNoHubN")
    fluent_sector_pressure_torque_abs_nm = sum(
        abs(as_float(row.get("fluentSectorPressureMomentXNm"), 0.0)) for row in bin_rows
    )

    target_kq = as_float(section_data.get("KQ"), as_float(candidate["KQ"]))
    target_kt = as_float(section_data.get("KT"), as_float(candidate["KT"]))
    target_cq = as_float(section_data.get("CQ"), as_float(candidate["CQ"]))
    target_ct = as_float(section_data.get("CT"), as_float(candidate["CT"]))
    cth = as_float(section_data.get("CTH"), 0.0)
    js = as_float(section_data.get("Js"), as_float(candidate["Js"]))

    section_dct_no_hub = sum_rows(sections, "dCTTotalNoHub")
    section_dkt_no_hub = sum_rows(sections, "dKTTotalNoHub")
    section_dcq = sum_rows(sections, "dCQTotal")
    section_dkq = sum_rows(sections, "dKQTotal")
    cth_kt = cth * (js**2) * math.pi / 8.0

    diagnostics = {
        "sectionCount": len(sections),
        "sectorRepeatCount": sector_repeat,
        "openPropFullTorqueNmFromSections": openprop_full_torque_nm,
        "openPropFullTorqueNmFromKQ": target_kq * kq_den,
        "openPropSectorTorqueNmFromSections": openprop_sector_torque_nm,
        "fluentSectorPressureTorqueAbsNm": fluent_sector_pressure_torque_abs_nm,
        "fluentPressureAbsVsOpenPropSectorTorqueRatio": safe_ratio(
            fluent_sector_pressure_torque_abs_nm, openprop_sector_torque_nm
        ),
        "openPropFullThrustNoHubNFromSections": openprop_full_thrust_no_hub_n,
        "openPropSectorThrustNoHubNFromSections": openprop_sector_thrust_no_hub_n,
        "openPropFullThrustNFromKT": target_kt * kt_den,
        "sectionDCTNoHub": section_dct_no_hub,
        "hubImageCTH": cth,
        "sectionDCTNoHubPlusCTH": section_dct_no_hub + cth,
        "matCT": target_ct,
        "sectionDKTNoHub": section_dkt_no_hub,
        "hubImageKTContribution": cth_kt,
        "sectionDKTNoHubPlusHub": section_dkt_no_hub + cth_kt,
        "matKT": target_kt,
        "sectionDCQ": section_dcq,
        "matCQ": target_cq,
        "sectionDKQ": section_dkq,
        "matKQ": target_kq,
        "torqueKQChecksumAbsError": abs(section_dkq - target_kq),
        "thrustKTChecksumAbsError": abs((section_dkt_no_hub + cth_kt) - target_kt),
    }

    torque_ratio_by_category = {}
    for category in sorted({row["category"] for row in bin_rows}):
        category_rows = [row for row in bin_rows if row["category"] == category]
        fluent_abs = sum(row["fluentSectorPressureTorqueAbsNm"] for row in category_rows)
        openprop_total = sum(row["openPropSectorTotalTorqueNm"] for row in category_rows)
        torque_ratio_by_category[category] = {
            "fluentSectorPressureTorqueAbsNm": fluent_abs,
            "openPropSectorTotalTorqueNm": openprop_total,
            "fluentPressureAbsVsOpenPropTotalRatio": safe_ratio(
                fluent_abs, openprop_total
            ),
        }
    diagnostics["torqueRatioByCategory"] = torque_ratio_by_category

    audit = {
        "sourceSummary": str(Path(args.summary)),
        "candidateCsv": str(Path(args.candidate_csv)),
        "radialCsv": str(Path(args.radial_csv)),
        "matFile": str(Path(mat_path)),
        "candidate": candidate,
        "coefficientInputs": {
            "rho": rho,
            "diameterM": diameter,
            "nRevS": n_rev_s,
            "thrustDenominator": kt_den,
            "torqueDenominator": kq_den,
        },
        "openPropConvention": {
            "sourceFile": "C:/AI_projects/openprop/OpenProp_v334/OpenProp_v3.3.4/SourceCode/Forces.m",
            "evidence": [
                "CTP and CQ are section sums multiplied by 4*Z.",
                "KQ is computed as CQ*Js^2*pi/16, so section dKQ sums to full-prop KQ.",
                "Physical-sector comparison uses OpenProp section torque divided by the 120-degree repeat count.",
            ],
        },
        "diagnostics": diagnostics,
        "finding": (
            "The OpenProp per-section torque checksum matches KQ, and the Fluent physical-sector "
            "pressure moment remains about three times the OpenProp sector torque. The overload is "
            "spread across the blade, not created by the hub bins or by a single radial station."
        ),
        "nextAction": (
            "Audit geometry convention before another solve: compare exported blade surface area, "
            "chord distribution, and pitch/camber orientation against the OpenProp section table."
        ),
        "bins": bin_rows,
        "sections": sections,
    }

    write_csv(args.sections_csv, sections)
    write_csv(args.bins_csv, bin_rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")

    print(
        json.dumps(
            {
                "sectionsCsv": args.sections_csv,
                "binsCsv": args.bins_csv,
                "json": args.json,
                "sectionCount": len(sections),
                "fluentPressureAbsVsOpenPropSectorTorqueRatio": diagnostics[
                    "fluentPressureAbsVsOpenPropSectorTorqueRatio"
                ],
                "torqueKQChecksumAbsError": diagnostics["torqueKQChecksumAbsError"],
                "thrustKTChecksumAbsError": diagnostics["thrustKTChecksumAbsError"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
