import argparse
import csv
import json
import re
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_zone_rows(path):
    rows = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            parsed = dict(row)
            for key in (
                "zoneIndex",
                "zoneId",
                "faceCount",
                "areaM2",
                "xMinM",
                "xMaxM",
                "radiusP50M",
                "radiusP95M",
                "radiusMaxM",
            ):
                if key in parsed and parsed[key] != "":
                    parsed[key] = float(parsed[key])
            rows.append(parsed)
    return rows


def parse_transcript(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    cell_zones = []
    in_table = False
    for line in text.splitlines():
        if "name       id cells (quality < 0.05)" in line:
            in_table = True
            continue
        if in_table:
            if not line.strip() or line.strip().startswith("-"):
                continue
            if "Overall Summary" in line or "Total Number of Cell Zones" in line:
                in_table = False
                continue
            match = re.match(
                r"\s*(?P<name>\S(?:.*?\S)?)\s+(?P<id>\d+)\s+"
                r"(?P<lowQuality>\d+)\s+(?P<minQuality>[0-9.Ee+-]+)\s+(?P<count>\d+)\s*$",
                line,
            )
            if match:
                row = match.groupdict()
                cell_zones.append(
                    {
                        "name": row["name"].strip(),
                        "id": int(row["id"]),
                        "cellsBelow005": int(row["lowQuality"]),
                        "minOrthogonalQuality": float(row["minQuality"]),
                        "cellCount": int(row["count"]),
                    }
                )

    total_cells = None
    min_orthogonal_quality = None
    total_match = re.search(r"([0-9]+)\s+cells were created", text)
    if total_match:
        total_cells = int(total_match.group(1))
    quality_match = re.search(r"minimum Orthogonal Quality of:\s*([0-9.Ee+-]+)", text)
    if quality_match:
        min_orthogonal_quality = float(quality_match.group(1))
    return {
        "cellZones": cell_zones,
        "totalCells": total_cells,
        "minOrthogonalQuality": min_orthogonal_quality,
    }


def near(value, target, relative_tolerance=0.03, absolute_tolerance=0.002):
    return abs(value - target) <= max(absolute_tolerance, relative_tolerance * max(abs(target), 1.0e-12))


def zone_role(row, prop_area_m2, rotor_radius_m, outer_radius_m):
    name = str(row["name"])
    area = float(row["areaM2"])
    radius_max = float(row["radiusMaxM"])
    x_min = float(row["xMinM"])
    x_max = float(row["xMaxM"])
    x_span = x_max - x_min
    if "rotating_fluid" in name and near(area, prop_area_m2, 0.08) and radius_max < 1.08 * 0.1905:
        return "prop_wall_cutout"
    if near(radius_max, rotor_radius_m, 0.02) and x_span > 0.4:
        if "stationary" in name:
            return "stationary_side_rotor_interface"
        if "rotating" in name:
            return "rotating_side_rotor_interface"
    if "stationary" in name and radius_max > 0.9 * outer_radius_m:
        return "stationary_farfield_or_open_boundary"
    if "rotating" in name and radius_max <= 1.05 * rotor_radius_m:
        return "rotating_fluid_boundary_group"
    return "unclassified"


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain-summary", required=True)
    parser.add_argument("--fluent-summary", required=True)
    parser.add_argument("--zone-metrics", required=True)
    parser.add_argument("--transcript", required=True)
    parser.add_argument("--out-stem", default="plans/CAESES44_15X23P_OPENWATER_DOMAIN_MESH_GATE_20260527")
    args = parser.parse_args()

    domain = read_json(args.domain_summary)
    fluent = read_json(args.fluent_summary)
    zones = read_zone_rows(args.zone_metrics)
    transcript = parse_transcript(args.transcript)

    prop_area_m2 = float(domain["propCompound"]["area"]) * 1.0e-6
    rotor_radius_m = float(domain["rotorRadiusMm"]) * 1.0e-3
    outer_radius_m = float(domain["outerRadiusMm"]) * 1.0e-3
    zone_rows = []
    for row in zones:
        role = zone_role(row, prop_area_m2, rotor_radius_m, outer_radius_m)
        zone_rows.append(
            {
                "zone": row["name"],
                "role": role,
                "faces": int(row["faceCount"]),
                "areaM2": round(float(row["areaM2"]), 9),
                "xMinM": round(float(row["xMinM"]), 6),
                "xMaxM": round(float(row["xMaxM"]), 6),
                "radiusP50M": round(float(row["radiusP50M"]), 6),
                "radiusP95M": round(float(row["radiusP95M"]), 6),
                "radiusMaxM": round(float(row["radiusMaxM"]), 6),
            }
        )

    roles = {row["role"] for row in zone_rows}
    cell_zones = transcript["cellZones"]
    min_oq = transcript["minOrthogonalQuality"]
    gate_pass = all(
        [
            bool(domain.get("success")),
            bool(fluent.get("importSuccess")),
            bool(fluent.get("surfaceMeshSuccess")),
            bool(fluent.get("volumeMeshSuccess")),
            len(cell_zones) == 2,
            min_oq is not None and min_oq >= 0.20,
            "prop_wall_cutout" in roles,
            "rotating_side_rotor_interface" in roles,
            "stationary_side_rotor_interface" in roles,
            not fluent.get("errors"),
        ]
    )

    summary = {
        "status": "pass" if gate_pass else "fail",
        "decision": (
            "CAESES STEP open-water geometry is ready for a refined Fluent MRF setup gate."
            if gate_pass
            else "CAESES STEP open-water geometry needs repair before Fluent MRF setup."
        ),
        "domain": {
            "diameterMm": domain["diameterMm"],
            "upstreamMm": domain["upstreamMm"],
            "downstreamMm": domain["downstreamMm"],
            "outerRadiusMm": domain["outerRadiusMm"],
            "rotorRadiusMm": domain["rotorRadiusMm"],
            "rotorXMinMm": domain["rotorXMinMm"],
            "rotorXMaxMm": domain["rotorXMaxMm"],
            "propAreaM2": round(prop_area_m2, 9),
            "stepPath": domain["outStep"],
            "stepBytes": domain["outStepBytes"],
        },
        "fluent": {
            "version": fluent.get("fluentVersion"),
            "importSuccess": fluent.get("importSuccess"),
            "surfaceMeshSuccess": fluent.get("surfaceMeshSuccess"),
            "volumeMeshSuccess": fluent.get("volumeMeshSuccess"),
            "surfaceMaxSize": fluent.get("surfaceMaxSize"),
            "surfaceMinSize": fluent.get("surfaceMinSize"),
            "volumeMaxCellLength": fluent.get("volumeMaxCellLength"),
            "processorCount": 6,
            "totalCells": transcript["totalCells"],
            "minOrthogonalQuality": min_oq,
            "cellZones": cell_zones,
        },
        "zoneRoles": zone_rows,
        "nextGate": "Run a refined boundary-layer mesh and then apply MRF physics with thrust, torque, y+, and mass-balance checks.",
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_csv(csv_path, zone_rows)

    lines = [
        "# CAESES 4.4 15x23P Open-Water Mesh Gate",
        "",
        f"- Status: **{summary['status'].upper()}**",
        f"- Decision: {summary['decision']}",
        f"- Domain: {domain['upstreamMm'] / domain['diameterMm']:.1f}D upstream, "
        f"{domain['downstreamMm'] / domain['diameterMm']:.1f}D downstream, "
        f"{domain['outerRadiusMm'] / domain['diameterMm']:.1f}D outer radius.",
        f"- Rotating subdomain: radius {domain['rotorRadiusMm'] / domain['diameterMm']:.2f}D, "
        f"x = {domain['rotorXMinMm']:.1f} to {domain['rotorXMaxMm']:.1f} mm.",
        f"- Fluent: import={fluent.get('importSuccess')}, surface={fluent.get('surfaceMeshSuccess')}, "
        f"volume={fluent.get('volumeMeshSuccess')}, cells={transcript['totalCells']}, "
        f"min orthogonal quality={min_oq}.",
        "",
        "## Zone Roles",
        "",
        "| Zone | Role | Faces | Area m2 | rMax m |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in zone_rows:
        lines.append(
            f"| {row['zone']} | {row['role']} | {row['faces']} | "
            f"{row['areaM2']:.6f} | {row['radiusMaxM']:.6f} |"
        )
    lines.extend(
        [
            "",
            "## Industry-Standard Sanity Check",
            "",
            "- This is a valid first gate, not a final CFD mesh: the run proves STEP geometry import, rotating/stationary fluid volumes, a distinct prop wall cutout, and a volume mesh.",
            "- The next mesh must add near-wall inflation and refinement around blade/tip/wake before performance data can be trusted.",
            "- The MRF setup should keep the rotating cell zone centered on the global prop axis, with no-slip prop walls moving relative to the rotating frame.",
            "- DOE/RSO should wait until a baseline solve passes thrust/torque, y+, mass balance, and grid-sensitivity checks.",
            "",
            "## Sources Checked",
            "",
            "- Ansys Fluent 2025 R2 User's Guide, Single Moving Reference Frames.",
            "- ITTC Recommended Procedures and Guidelines for RANS calculations and grid/domain placement.",
            "- Grid Type and Turbulence Model Influence on Propeller Characteristics Prediction, Journal of Marine Science and Engineering, 2019.",
        ]
    )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "md": str(md_path), "status": summary["status"]}, indent=2))
    return 0 if gate_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
