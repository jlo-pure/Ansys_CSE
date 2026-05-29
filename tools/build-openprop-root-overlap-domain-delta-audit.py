import argparse
import csv
import json
import subprocess
import tempfile
from pathlib import Path


DEFAULT_CLEAN_AUDIT_JSON = "plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.json"
DEFAULT_DOMAIN_SUMMARY = (
    "openwater_domain_runs/"
    "op_0057_sector_periodic_120_tegap100_rootoverlap200_fusedcut_fluidsonly_20260524_01/"
    "op_0057_side_named_openwater_domain_summary.json"
)
DEFAULT_BUILDER = "tools/build-openprop-openwater-domain-freecad.py"
DEFAULT_FREECAD = "C:/Users/ohara/AppData/Local/Programs/FreeCAD 1.1/bin/freecadcmd.exe"


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def safe_ratio(value, target):
    if value is None or not target:
        return None
    return value / target


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def run_freecad_delta(freecadcmd, clean_step, domain_step, section_dir, builder_path):
    freecad_path = Path(freecadcmd)
    if not freecad_path.exists():
        return {"success": False, "error": f"FreeCADCmd not found: {freecad_path}"}

    with tempfile.TemporaryDirectory(prefix="openprop_domain_delta_") as tmp:
        tmp_path = Path(tmp)
        script_path = tmp_path / "domain_delta.py"
        output_path = tmp_path / "domain_delta.json"
        script_path.write_text(
            f"""
import json
import math
from pathlib import Path

import FreeCAD as App
import Import

builder_path = Path(r'''{Path(builder_path).resolve()}''')
clean_step = r'''{Path(clean_step).resolve()}'''
domain_step = r'''{Path(domain_step).resolve()}'''
section_dir = r'''{Path(section_dir).resolve()}'''
output_path = Path(r'''{output_path.as_posix()}''')

source = builder_path.read_text(encoding="utf-8")
source = source.rsplit("raise SystemExit(main())", 1)[0]
ns = {{}}
exec(compile(source, str(builder_path), "exec"), ns)

def metric(label, name, shape):
    box = shape.BoundBox
    radii = [
        math.sqrt(v.Point.y * v.Point.y + v.Point.z * v.Point.z)
        for v in shape.Vertexes
    ]
    return {{
        "label": label,
        "name": name,
        "valid": bool(shape.isValid()),
        "closed": bool(shape.isClosed()),
        "solidCount": len(shape.Solids),
        "faceCount": len(shape.Faces),
        "edgeCount": len(shape.Edges),
        "areaM2": shape.Area / 1.0e6,
        "volumeM3": shape.Volume / 1.0e9,
        "bboxXMinM": box.XMin / 1000.0,
        "bboxXMaxM": box.XMax / 1000.0,
        "bboxYMinM": box.YMin / 1000.0,
        "bboxYMaxM": box.YMax / 1000.0,
        "bboxZMinM": box.ZMin / 1000.0,
        "bboxZMaxM": box.ZMax / 1000.0,
        "bboxDxM": box.XLength / 1000.0,
        "bboxDyM": box.YLength / 1000.0,
        "bboxDzM": box.ZLength / 1000.0,
        "vertexRadiusMinM": min(radii) / 1000.0 if radii else None,
        "vertexRadiusMaxM": max(radii) / 1000.0 if radii else None,
    }}

clean_doc = App.newDocument("clean_step")
Import.insert(clean_step, clean_doc.Name)
clean_objects = [
    metric(obj.Label, obj.Name, obj.Shape)
    for obj in clean_doc.Objects
    if getattr(obj, "TypeId", "") == "Part::Feature"
]

domain_doc = App.newDocument("domain_step")
Import.insert(domain_step, domain_doc.Name)
domain_objects = [
    metric(obj.Label, obj.Name, obj.Shape)
    for obj in domain_doc.Objects
    if getattr(obj, "TypeId", "") == "Part::Feature"
]

variants = []
for label, edge_gap, root_overlap in (
    ("side_split_raw", 0.0, 0.0),
    ("side_split_tegap100", 1.0, 0.0),
    ("side_split_tegap100_rootoverlap200", 1.0, 2.0),
):
    summary = {{}}
    records = ns["side_split_blade_records"](
        section_dir,
        3,
        1000.0,
        summary,
        edge_gap,
        root_overlap,
    )
    for record in records:
        item = metric(label + "_" + record["label"], record["name"], record["shape"])
        item["variant"] = label
        item["bladeEdgeChamferMm"] = edge_gap
        item["bladeRootOverlapMm"] = root_overlap
        variants.append(item)

output_path.write_text(
    json.dumps(
        {{
            "success": True,
            "cleanObjects": clean_objects,
            "domainObjects": domain_objects,
            "cutToolVariants": variants,
        }},
        indent=2,
    ),
    encoding="ascii",
)
""",
            encoding="ascii",
        )
        completed = subprocess.run(
            [str(freecad_path), str(script_path)],
            check=False,
            capture_output=True,
            text=True,
            timeout=180,
        )
        if completed.returncode != 0:
            return {
                "success": False,
                "returnCode": completed.returncode,
                "stdout": completed.stdout[-4000:],
                "stderr": completed.stderr[-4000:],
            }
        return json.loads(output_path.read_text(encoding="ascii"))


def blade_rows(rows):
    return [row for row in rows if str(row.get("label", "")).startswith("blade_")]


def hub_rows(rows):
    return [row for row in rows if row.get("label") == "hub"]


def group_by_variant(rows):
    grouped = {}
    for row in rows:
        grouped.setdefault(row.get("variant", ""), []).append(row)
    return grouped


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--clean-audit-json", default=DEFAULT_CLEAN_AUDIT_JSON)
    parser.add_argument("--domain-summary", default=DEFAULT_DOMAIN_SUMMARY)
    parser.add_argument("--builder", default=DEFAULT_BUILDER)
    parser.add_argument("--freecadcmd", default=DEFAULT_FREECAD)
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_DOMAIN_DELTA_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_DOMAIN_DELTA_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    clean_audit = load_json(args.clean_audit_json)
    domain_summary = load_json(args.domain_summary)
    source = clean_audit["source"]
    freecad = run_freecad_delta(
        args.freecadcmd,
        source["step"],
        domain_summary["outStep"],
        domain_summary["sectionDir"],
        args.builder,
    )
    if not freecad.get("success"):
        raise RuntimeError(json.dumps(freecad, indent=2))

    clean_blades = blade_rows(freecad["cleanObjects"])
    clean_hubs = hub_rows(freecad["cleanObjects"])
    domain_objects = freecad["domainObjects"]
    rotating_fluid = next(row for row in domain_objects if row.get("label") == "rotating_fluid")
    stationary_fluid = next(row for row in domain_objects if row.get("label") == "stationary_fluid")
    variants = group_by_variant(freecad["cutToolVariants"])

    clean_mean_area = mean(row["areaM2"] for row in clean_blades)
    clean_mean_volume = mean(row["volumeM3"] for row in clean_blades)
    clean_mean_min_radius = mean(row["vertexRadiusMinM"] for row in clean_blades)
    clean_mean_max_radius = mean(row["vertexRadiusMaxM"] for row in clean_blades)
    clean_hub_volume = clean_hubs[0]["volumeM3"] if clean_hubs else None

    rows = []
    for variant, items in variants.items():
        for row in items:
            item = {
                "variant": variant,
                "blade": row["name"],
                "areaM2": row["areaM2"],
                "areaVsCleanMeanRatio": safe_ratio(row["areaM2"], clean_mean_area),
                "volumeM3": row["volumeM3"],
                "volumeVsCleanMeanRatio": safe_ratio(row["volumeM3"], clean_mean_volume),
                "faceCount": row["faceCount"],
                "edgeCount": row["edgeCount"],
                "vertexRadiusMinM": row["vertexRadiusMinM"],
                "vertexRadiusMinDeltaVsCleanMeanM": (
                    row["vertexRadiusMinM"] - clean_mean_min_radius
                    if row["vertexRadiusMinM"] is not None and clean_mean_min_radius is not None
                    else None
                ),
                "vertexRadiusMaxM": row["vertexRadiusMaxM"],
                "vertexRadiusMaxDeltaVsCleanMeanM": (
                    row["vertexRadiusMaxM"] - clean_mean_max_radius
                    if row["vertexRadiusMaxM"] is not None and clean_mean_max_radius is not None
                    else None
                ),
                "bboxDxM": row["bboxDxM"],
                "bboxDyM": row["bboxDyM"],
                "bboxDzM": row["bboxDzM"],
                "bladeEdgeChamferMm": row["bladeEdgeChamferMm"],
                "bladeRootOverlapMm": row["bladeRootOverlapMm"],
            }
            rows.append(item)

    accepted_items = variants["side_split_tegap100_rootoverlap200"]
    accepted_area_mean = mean(row["areaM2"] for row in accepted_items)
    accepted_volume_mean = mean(row["volumeM3"] for row in accepted_items)
    accepted_min_radius_mean = mean(row["vertexRadiusMinM"] for row in accepted_items)
    accepted_max_radius_mean = mean(row["vertexRadiusMaxM"] for row in accepted_items)

    raw_items = variants["side_split_raw"]
    raw_area_mean = mean(row["areaM2"] for row in raw_items)
    tegap_items = variants["side_split_tegap100"]
    tegap_area_mean = mean(row["areaM2"] for row in tegap_items)

    rotor_base_volume_m3 = as_float(domain_summary["rotorBase"]["volume"]) / 1.0e9
    rotating_fluid_summary_volume_m3 = as_float(domain_summary["rotatingFluid"]["volume"]) / 1.0e9
    fused_cut_volume_m3 = as_float(domain_summary["propCutFusedShape"]["volume"]) / 1.0e9
    cut_volume_from_domain_m3 = rotor_base_volume_m3 - rotating_fluid_summary_volume_m3
    hub_sector_volume_m3 = clean_hub_volume / 3.0 if clean_hub_volume else None
    selected_labels = domain_summary.get("sector", {}).get("keptCutLabels") or []

    diagnostics = {
        "cleanBladeCount": len(clean_blades),
        "cleanHubCount": len(clean_hubs),
        "domainStepObjectLabels": [row["label"] for row in domain_objects],
        "domainRotatingFluidFaceCount": rotating_fluid["faceCount"],
        "domainStationaryFluidFaceCount": stationary_fluid["faceCount"],
        "selectedSectorObjects": domain_summary.get("selectedSectorObjects"),
        "keptCutLabels": selected_labels,
        "cleanMeanBladeAreaM2": clean_mean_area,
        "cleanMeanBladeVolumeM3": clean_mean_volume,
        "cleanMeanBladeRadiusMinM": clean_mean_min_radius,
        "cleanMeanBladeRadiusMaxM": clean_mean_max_radius,
        "acceptedMeanBladeAreaM2": accepted_area_mean,
        "acceptedMeanBladeAreaVsCleanRatio": safe_ratio(accepted_area_mean, clean_mean_area),
        "acceptedMeanBladeVolumeM3": accepted_volume_mean,
        "acceptedMeanBladeVolumeVsCleanRatio": safe_ratio(accepted_volume_mean, clean_mean_volume),
        "acceptedMeanBladeRadiusMinM": accepted_min_radius_mean,
        "acceptedMeanBladeRadiusMaxM": accepted_max_radius_mean,
        "acceptedMeanBladeRadiusMinDeltaM": accepted_min_radius_mean - clean_mean_min_radius,
        "acceptedMeanBladeRadiusMaxDeltaM": accepted_max_radius_mean - clean_mean_max_radius,
        "rawSideSplitAreaVsCleanRatio": safe_ratio(raw_area_mean, clean_mean_area),
        "tegapSideSplitAreaVsCleanRatio": safe_ratio(tegap_area_mean, clean_mean_area),
        "acceptedRootOverlapAreaVsTegapRatio": safe_ratio(accepted_area_mean, tegap_area_mean),
        "cleanHubVolumeM3": clean_hub_volume,
        "expectedOneThirdHubVolumeM3": hub_sector_volume_m3,
        "domainHubCutVolumeM3": as_float(
            next(
                item["shape"]["volume"]
                for item in domain_summary["propSolidBodies"]
                if item["label"] == "hub"
            )
        )
        / 1.0e9,
        "rotorBaseVolumeM3": rotor_base_volume_m3,
        "rotatingFluidVolumeM3": rotating_fluid_summary_volume_m3,
        "cutVolumeFromDomainM3": cut_volume_from_domain_m3,
        "fusedCutShapeVolumeM3": fused_cut_volume_m3,
        "cutVolumeVsFusedCutRatio": safe_ratio(cut_volume_from_domain_m3, fused_cut_volume_m3),
        "fusedCutMinusOneThirdHubVolumeM3": (
            fused_cut_volume_m3 - hub_sector_volume_m3 if hub_sector_volume_m3 is not None else None
        ),
        "fusedBladeContributionVsCleanBladeVolumeRatio": safe_ratio(
            fused_cut_volume_m3 - hub_sector_volume_m3 if hub_sector_volume_m3 is not None else None,
            clean_mean_volume,
        ),
        "domainContainsOneBladeAndOneThirdHub": (
            selected_labels == ["blade_01_side_split", "hub"]
            and len(domain_summary.get("selectedSectorObjects") or []) == 2
        ),
    }
    diagnostics["domainDeltaPass"] = (
        diagnostics["cleanBladeCount"] == 3
        and diagnostics["cleanHubCount"] == 1
        and diagnostics["domainContainsOneBladeAndOneThirdHub"]
        and 0.98 < diagnostics["acceptedMeanBladeAreaVsCleanRatio"] < 1.05
        and 0.99 < diagnostics["acceptedRootOverlapAreaVsTegapRatio"] < 1.03
        and abs(diagnostics["acceptedMeanBladeRadiusMinDeltaM"] + 0.002) < 0.0005
        and abs(diagnostics["acceptedMeanBladeRadiusMaxDeltaM"]) < 0.0002
        and 0.999 < diagnostics["cutVolumeVsFusedCutRatio"] < 1.001
        and 0.6 < diagnostics["fusedBladeContributionVsCleanBladeVolumeRatio"] < 0.8
    )

    audit = {
        "source": {
            "cleanAuditJson": str(Path(args.clean_audit_json)),
            "domainSummary": str(Path(args.domain_summary)),
            "domainStep": domain_summary["outStep"],
            "sectionDir": domain_summary["sectionDir"],
            "builder": str(Path(args.builder)),
            "freecadcmd": str(Path(args.freecadcmd)),
        },
        "diagnostics": diagnostics,
        "cleanObjects": freecad["cleanObjects"],
        "domainObjects": domain_objects,
        "cutToolVariants": freecad["cutToolVariants"],
        "rows": rows,
        "finding": (
            "The meshable root-overlap/fused-cut domain contains one blade and one-third hub, and its "
            "blade cut-tool area stays close to the clean STEP blade. The 2 mm synthetic root overlap "
            "extends only into the hub/root; it does not create a full-blade geometry scale or blade-count "
            "error large enough to explain the 3x Fluent pressure loading."
            if diagnostics["domainDeltaPass"]
            else "The repaired-domain geometry delta exceeded the expected bounds; inspect this before another solve."
        ),
        "nextAction": (
            "Move from geometry-scale checks to the fluid setup itself: audit MRF frame/relative velocity "
            "and pressure-reference handling against a simpler clean geometry or an independent open-water sanity case."
            if diagnostics["domainDeltaPass"]
            else "Fix or isolate the repaired-domain geometry delta before continuing CFD."
        ),
    }

    write_csv(args.csv, rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")

    print(
        json.dumps(
            {
                "csv": args.csv,
                "json": args.json,
                "domainDeltaPass": diagnostics["domainDeltaPass"],
                "acceptedMeanBladeAreaVsCleanRatio": diagnostics[
                    "acceptedMeanBladeAreaVsCleanRatio"
                ],
                "acceptedMeanBladeRadiusMinDeltaM": diagnostics[
                    "acceptedMeanBladeRadiusMinDeltaM"
                ],
                "cutVolumeVsFusedCutRatio": diagnostics["cutVolumeVsFusedCutRatio"],
                "domainContainsOneBladeAndOneThirdHub": diagnostics[
                    "domainContainsOneBladeAndOneThirdHub"
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
