import argparse
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601"
DEFAULT_MRF_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_radialeq_off_restart125_to150_checkpoint_20260601_001"
    / "openprop_pyfluent_mrf_summary.json"
)
DEFAULT_ISOLATION_GATE = PLANS / "CAESES44_CURRENT_BRANCH_BLADEWALL_ISOLATION_GATE_20260601.json"


def read_json(path):
    path = Path(path)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def listify(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def surface_area(metrics, name):
    try:
        return float((metrics.get(name) or {}).get("area") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def surface_centroid(metrics, name):
    centroid = (metrics.get(name) or {}).get("centroid")
    if not isinstance(centroid, list) or len(centroid) < 3:
        return None
    try:
        return [float(centroid[0]), float(centroid[1]), float(centroid[2])]
    except (TypeError, ValueError):
        return None


def centroid_radius_yz(metrics, name):
    centroid = surface_centroid(metrics, name)
    if not centroid:
        return None
    return math.hypot(centroid[1], centroid[2])


def unique_existing(names, metrics):
    seen = set()
    result = []
    for name in listify(names):
        text = str(name)
        if text in seen:
            continue
        seen.add(text)
        if text in metrics or not metrics:
            result.append(text)
    return result


def accounting_surfaces(mrf):
    metrics = mrf.get("surfaceMetrics") or {}
    boundary = mrf.get("boundaryZoneMap") or {}
    reports = mrf.get("reports") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    prop_walls = unique_existing(boundary.get("propWalls") or accounting.get("broadPropWallSurfaces") or [], metrics)
    coefficient_walls = unique_existing(accounting.get("propCoefficientSurfaces") or [], metrics)
    if not coefficient_walls:
        coefficient_walls = unique_existing(listify(boundary.get("propBladeWalls")) + listify(boundary.get("propHubWalls")), metrics)
    if not coefficient_walls:
        coefficient_walls = list(prop_walls)
    gearcase_walls = unique_existing(boundary.get("gearcaseWalls") or accounting.get("gearcaseWallSurfaces") or [], metrics)
    return metrics, prop_walls, coefficient_walls, gearcase_walls


def isolation_row(isolation, group, metric):
    for row in isolation.get("rows") or []:
        if row.get("group") == group and row.get("metric") == metric:
            return row
    return {}


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mrf-summary", default=str(DEFAULT_MRF_SUMMARY))
    parser.add_argument("--isolation-gate", default=str(DEFAULT_ISOLATION_GATE))
    parser.add_argument("--out-stem", default=str(OUT_STEM))
    parser.add_argument("--max-coefficient-surface-count", type=int, default=12)
    parser.add_argument("--large-unclassified-area-m2", type=float, default=0.002)
    parser.add_argument("--large-unclassified-area-fraction", type=float, default=0.02)
    args = parser.parse_args()

    mrf_path = Path(args.mrf_summary)
    isolation_path = Path(args.isolation_gate)
    mrf = read_json(mrf_path)
    isolation = read_json(isolation_path)
    metrics, broad_walls, coefficient_walls, gearcase_walls = accounting_surfaces(mrf)

    coefficient_area = sum(surface_area(metrics, name) for name in coefficient_walls)
    broad_area = sum(surface_area(metrics, name) for name in broad_walls)
    gearcase_area = sum(surface_area(metrics, name) for name in gearcase_walls)
    coefficient_set = set(coefficient_walls)
    gearcase_set = set(gearcase_walls)
    area_limit = max(args.large_unclassified_area_m2, args.large_unclassified_area_fraction * max(coefficient_area, 1.0e-12))
    unclassified = []
    for name in broad_walls:
        if name in coefficient_set or name in gearcase_set:
            continue
        area = surface_area(metrics, name)
        if area <= 0.0:
            continue
        unclassified.append(
            {
                "name": name,
                "areaM2": area,
                "areaFractionOfCoeff": area / coefficient_area if coefficient_area > 0.0 else None,
                "centroidX": (surface_centroid(metrics, name) or [None, None, None])[0],
                "centroidRadiusYZ": centroid_radius_yz(metrics, name),
                "large": area >= area_limit,
            }
        )
    unclassified = sorted(unclassified, key=lambda row: row["areaM2"], reverse=True)
    large_unclassified = [row for row in unclassified if row["large"]]
    surface_169 = next((row for row in unclassified if row["name"].endswith("_169")), None)
    blade_row = isolation_row(isolation, "surface_168_blade", "pressureFxDemeanedLocalN")
    surface_169_row = isolation_row(isolation, "surface_169_inner_hub_bore_candidate", "pressureFxScaledN")
    gearcase_row = isolation_row(isolation, "gearcase_wall", "pressureFxScaledN")

    checks = {
        "mrfSummaryExists": bool(mrf),
        "coefficientSurfacesPresent": bool(coefficient_walls),
        "coefficientSurfaceCountBounded": 0 < len(coefficient_walls) <= args.max_coefficient_surface_count,
        "noLargeUnclassifiedRotatingWall": len(large_unclassified) == 0,
        "surface169AbsentOrBelowLargeWallThreshold": surface_169 is None or not surface_169["large"],
    }
    historical_checks = {
        "legacyBladeWallIsolationGateBlocksBaseline": str(isolation.get("decision") or "").lower().startswith("block"),
        "legacySurface169IsolationEvidencePresent": bool(surface_169_row),
        "legacyGearcaseOpposingLoadEvidencePresent": bool(gearcase_row),
    }
    pass_all = all(checks.values())
    status = "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_PASS" if pass_all else "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR"
    decision = (
        "Topology gate passes for the current MRF summary: no sizable rotating-domain wetted wall remains outside the intended prop coefficient surfaces."
        if pass_all
        else "Block baseline/DOE: a sizable non-coefficient rotating-domain wall remains in the wetted prop-wall candidate set, consistent with the exposed hub-bore/internal wall found by the blade-wall isolation audit."
    )

    rows = []
    for name, value in checks.items():
        rows.append({"rowType": "check", "name": name, "status": "pass" if value else "fail", "value": str(value).lower()})
    for name, value in historical_checks.items():
        rows.append({"rowType": "historical_evidence", "name": name, "status": "recorded", "value": str(value).lower()})
    rows.extend(
        [
            {"rowType": "metric", "name": "broad_prop_wall_count", "status": "recorded", "value": len(broad_walls)},
            {"rowType": "metric", "name": "coefficient_surface_count", "status": "pass" if checks["coefficientSurfaceCountBounded"] else "fail", "value": len(coefficient_walls), "limit": args.max_coefficient_surface_count},
            {"rowType": "metric", "name": "coefficient_area_m2", "status": "recorded", "value": fmt(coefficient_area)},
            {"rowType": "metric", "name": "broad_wall_area_m2", "status": "recorded", "value": fmt(broad_area)},
            {"rowType": "metric", "name": "gearcase_area_m2", "status": "recorded", "value": fmt(gearcase_area)},
            {"rowType": "metric", "name": "large_unclassified_area_limit_m2", "status": "recorded", "value": fmt(area_limit)},
        ]
    )
    for row in large_unclassified[:12]:
        rows.append(
            {
                "rowType": "large_unclassified_wall",
                "name": row["name"],
                "status": "fail",
                "value": fmt(row["areaM2"]),
                "limit": fmt(area_limit),
                "centroidX": fmt(row["centroidX"]),
                "centroidRadiusYZ": fmt(row["centroidRadiusYZ"]),
            }
        )

    output = {
        "status": status,
        "date": "2026-06-01",
        "decision": decision,
        "mrfSummary": str(mrf_path),
        "isolationGate": str(isolation_path),
        "broadPropWallCount": len(broad_walls),
        "coefficientSurfaceCount": len(coefficient_walls),
        "gearcaseWallCount": len(gearcase_walls),
        "broadPropWallAreaM2": broad_area,
        "coefficientSurfaceAreaM2": coefficient_area,
        "gearcaseWallAreaM2": gearcase_area,
        "largeUnclassifiedAreaLimitM2": area_limit,
        "largeUnclassifiedRotatingWalls": large_unclassified,
        "surface169UnclassifiedWall": surface_169,
        "coefficientSurfaces": coefficient_walls,
        "gearcaseWalls": gearcase_walls,
        "bladeHighLoadEvidence": blade_row,
        "surface169IsolationEvidence": surface_169_row,
        "gearcaseOpposingLoadEvidence": gearcase_row,
        "checks": checks,
        "historicalChecks": historical_checks,
        "readyForBaselineContinuation": pass_all,
        "readyForDoeRso": False,
        "nextGate": "fluent_mrf_first_order_initializer" if pass_all else "repair_caeses_hub_bore_nosecone_topology_then_reexport_step_remesh_and_rerun_zero_iteration_mrf_topology_gate",
        "industryDecision": (
            "For open-water propeller CFD, wetted boundaries and load reports should contain only the intended external propeller and installed appendage surfaces. "
            "A large extra rotating-domain wall outside the prop coefficient set is a geometry/domain topology defect, not a solver result to optimize around."
        ),
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 Current Branch Rotating Wall Topology Gate - 2026-06-01",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Industry-Standard Check",
        "",
        output["industryDecision"],
        "",
        "## Surface Scope",
        "",
        f"- Broad rotating prop-wall candidate count: `{len(broad_walls)}` / area `{fmt(broad_area)} m2`",
        f"- Prop coefficient surface count: `{len(coefficient_walls)}` / area `{fmt(coefficient_area)} m2`",
        f"- Stationary gearcase wall count: `{len(gearcase_walls)}` / area `{fmt(gearcase_area)} m2`",
        f"- Large unclassified wall threshold: `{fmt(area_limit)} m2`",
        "",
        "## Large Unclassified Walls",
        "",
        "| Wall | Area m2 | Area / coeff area | Centroid X | Centroid radius YZ |",
        "|---|---:|---:|---:|---:|",
    ]
    if large_unclassified:
        for row in large_unclassified[:12]:
            lines.append(
                f"| `{row['name']}` | `{fmt(row['areaM2'])}` | `{fmt(row['areaFractionOfCoeff'])}` | `{fmt(row['centroidX'])}` | `{fmt(row['centroidRadiusYZ'])}` |"
            )
    else:
        lines.append("| none |  |  |  |  |")
    lines += [
        "",
        "## Isolation Evidence",
        "",
        f"- Blade 168 local-demeaned pressure Fx at it150: `{blade_row.get('it150', '')}` N",
        f"- Surface 169 pressure Fx at it125/it150: `{surface_169_row.get('it125', '')}` / `{surface_169_row.get('it150', '')}` N",
        f"- Gearcase wall pressure Fx at it125/it150: `{gearcase_row.get('it125', '')}` / `{gearcase_row.get('it150', '')}` N",
        "",
        "## Next Gate",
        "",
        (
            "Topology is clean for the current MRF setup audit. Proceed to the bounded first-order MRF initializer; DOE/RSO remains blocked."
            if pass_all
            else "Repair the CAESES/fluid-domain topology around the hub bore and stationary nosecone, re-export STEP, remesh, and rerun the zero-iteration MRF topology audit. Do not continue baseline convergence or DOE/RSO until this gate passes."
        ),
        "",
        "## Source Artifacts",
        "",
        f"- MRF summary: `{mrf_path}`",
        f"- Isolation gate: `{isolation_path}`",
        f"- Detail CSV: `{csv_path}`",
        f"- Machine-readable summary: `{json_path}`",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0 if pass_all else 2


if __name__ == "__main__":
    raise SystemExit(main())
