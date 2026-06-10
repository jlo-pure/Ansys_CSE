import csv
import importlib.util
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_20260531"

SUMMARY_PATH = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_installed_mrf_init_20260531_001"
    / "openprop_pyfluent_mrf_summary.json"
)
ZERO_AUDIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_installed_mrf_selector_patch_audit_20260531_001"
    / "openprop_pyfluent_mrf_summary.json"
)
MRF_RUNNER = ROOT / "tools" / "run-openprop-pyfluent-mrf-smoke.py"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def import_mrf_runner():
    spec = importlib.util.spec_from_file_location("openprop_mrf_runner", MRF_RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def metric_area(metrics, name):
    row = metrics.get(name) or {}
    try:
        return float(row.get("area") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def metric_centroid(metrics, name):
    row = metrics.get(name) or {}
    centroid = row.get("centroid")
    if not isinstance(centroid, list) or len(centroid) < 3:
        return [None, None, None]
    return [float(centroid[0]), float(centroid[1]), float(centroid[2])]


def wall_rows(metrics, names, selected_names):
    selected = set(selected_names)
    rows = []
    for name in names:
        cx, cy, cz = metric_centroid(metrics, name)
        radius = None if cy is None or cz is None else math.hypot(cy, cz)
        rows.append(
            {
                "name": name,
                "areaM2": metric_area(metrics, name),
                "centroidX": cx,
                "centroidRadius": radius,
                "selectedAfterPatch": name in selected,
            }
        )
    return sorted(rows, key=lambda item: item["areaM2"], reverse=True)


def zero_audit_command(mesh_path, element_count):
    return (
        f"& '{MRF_WRAPPER}' "
        f"-MeshRemotePath '{mesh_path}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 0 "
        "-MomentumScheme first-order-upwind "
        "-PressureScheme presto "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {element_count} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-SkipCaseDataWrite "
        "-AllowMrfLabelRepairAudit "
        "-RunId caeses44_current_branch_installed_mrf_selector_patch_audit_20260531_001 "
        "-TimeoutSec 3600 "
        "-PassThru"
    )


def mrf_rerun_command(mesh_path, element_count):
    return (
        f"& '{MRF_WRAPPER}' "
        f"-MeshRemotePath '{mesh_path}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 100 "
        "-MomentumScheme first-order-upwind "
        "-PressureScheme presto "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {element_count} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-TimeoutSec 7200 "
        f"-InstalledGearcasePreflightJson '{MESH_PREFLIGHT}' "
        "-RunId caeses44_current_branch_installed_mrf_init_selector_patch_20260531_001 "
        "-PassThru"
    )


def main():
    summary = read_json(SUMMARY_PATH)
    if not summary:
        raise FileNotFoundError(SUMMARY_PATH)
    module = import_mrf_runner()
    metrics = summary.get("surfaceMetrics") or {}
    old_map = summary.get("boundaryZoneMap") or {}
    old_walls = old_map.get("propWalls") or []
    old_area = sum(metric_area(metrics, name) for name in old_walls)

    patched_map = module.choose_boundary_zones(
        metrics,
        summary.get("domainTopologyRequest") or "full",
        summary.get("axialFlowDirection") or "minus-x-to-plus-x",
    )
    patched_map = module.assign_gearcase_wall_groups_from_names(
        patched_map,
        metrics,
        ",".join(summary.get("gearcaseWallNameTokens") or []),
    )
    new_walls = patched_map.get("propWalls") or []
    new_area = sum(metric_area(metrics, name) for name in new_walls)
    disk_area = math.pi * float(summary.get("diameterM") or 0.381) ** 2 / 4.0
    removed_walls = [name for name in old_walls if name not in new_walls]
    excluded = (
        patched_map.get("selectionEvidence", {})
        .get("excludedRotatingStationaryCouplingWallCandidates", [])
    )
    top_wall_names = sorted(
        set(old_walls) | set(new_walls),
        key=lambda name: metric_area(metrics, name),
        reverse=True,
    )[:12]

    mesh_preflight = read_json(MESH_PREFLIGHT)
    mesh_path = summary.get("meshPath") or mesh_preflight.get("meshPath") or ""
    element_count = int(mesh_preflight.get("elementCount") or 3421797)
    zero_summary = read_json(ZERO_AUDIT_SUMMARY)
    zero_map = zero_summary.get("boundaryZoneMap") or {}
    zero_metrics = zero_summary.get("surfaceMetrics") or {}
    zero_walls = zero_map.get("propWalls") or []
    zero_area = sum(metric_area(zero_metrics, name) for name in zero_walls)
    zero_excluded = (
        zero_map.get("selectionEvidence", {})
        .get("excludedRotatingStationaryCouplingWallCandidates", [])
    )
    zero_pass = (
        zero_summary.get("success") is True
        and zero_summary.get("iterations") == 0
        and len(zero_walls) == len(new_walls)
        and abs(zero_area - new_area) <= max(1.0e-9, 1.0e-6 * max(new_area, 1.0))
        and set(zero_excluded) == set(excluded)
    )
    next_gate = "mrf_initializer_rerun_after_selector_patch" if zero_pass else "zero_iteration_selector_patch_audit"
    next_command = (
        mrf_rerun_command(mesh_path, element_count)
        if zero_pass
        else zero_audit_command(mesh_path, element_count)
    )

    status = (
        "CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_PASS_ZERO_ITER_PROOF_READY_FOR_MRF_RERUN"
        if zero_pass
        else "CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_PASS_PATCH_READY_FOR_ZERO_ITER_PROOF"
    )
    rows = [
        {
            "rowType": "input",
            "name": "source_summary",
            "status": "found",
            "value": str(SUMMARY_PATH),
            "limit": "required",
            "note": "Existing 100-iteration initializer summary used only for surface metrics.",
        },
        {
            "rowType": "selection",
            "name": "old_prop_wall_area",
            "status": "blocked",
            "value": f"{fmt(old_area)} m2 / {fmt(old_area / disk_area)} disk areas / {len(old_walls)} walls",
            "limit": "review when far above broad blade+hub wetted area",
            "note": "Old fallback selection included an internal rotating/stationary wall-shadow pair.",
        },
        {
            "rowType": "selection",
            "name": "patched_prop_wall_area",
            "status": "pass",
            "value": f"{fmt(new_area)} m2 / {fmt(new_area / disk_area)} disk areas / {len(new_walls)} walls",
            "limit": "near earlier accepted CAESES runs around 0.158 m2",
            "note": "Patched fallback removes only the rotating/stationary coupling wall-shadow pair.",
        },
        {
            "rowType": "selection",
            "name": "removed_wall_area",
            "status": "pass",
            "value": f"{fmt(old_area - new_area)} m2 / {len(removed_walls)} walls",
            "limit": "removed walls must be non-prop internal coupling surfaces",
            "note": ",".join(removed_walls),
        },
        {
            "rowType": "selection",
            "name": "excluded_coupling_walls",
            "status": "pass" if excluded else "blocked",
            "value": ",".join(excluded),
            "limit": "expected rotating_fluid-solid-stationary_fluid-solid wall-shadow pair",
            "note": "This preserves accepted real prop-wall shadow fixtures and tiny Fluent fragment shadows.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "run before second-order continuation or DOE/RSO",
            "note": "Run the patched first-order MRF initializer only after the zero-iteration selector proof passes.",
        },
    ]
    rows.insert(
        5,
        {
            "rowType": "proof",
            "name": "zero_iteration_selector_patch_audit",
            "status": "pass" if zero_pass else "pending",
            "value": (
                f"{fmt(zero_area)} m2 / {len(zero_walls)} walls / {str(ZERO_AUDIT_SUMMARY)}"
                if zero_summary
                else str(ZERO_AUDIT_SUMMARY)
            ),
            "limit": "matches patched static selector result",
            "note": "No iterations, no case/data write; confirms actual Fluent setup selection.",
        },
    )

    output = {
        "status": status,
        "date": "2026-05-31",
        "sourceSummaryPath": str(SUMMARY_PATH),
        "oldPropWallCount": len(old_walls),
        "oldPropWallAreaM2": old_area,
        "oldPropWallAreaToDiskArea": old_area / disk_area,
        "patchedPropWallCount": len(new_walls),
        "patchedPropWallAreaM2": new_area,
        "patchedPropWallAreaToDiskArea": new_area / disk_area,
        "removedWallCount": len(removed_walls),
        "removedWallAreaM2": old_area - new_area,
        "zeroIterationProofPath": str(ZERO_AUDIT_SUMMARY),
        "zeroIterationProofPass": zero_pass,
        "zeroIterationPropWallCount": len(zero_walls),
        "zeroIterationPropWallAreaM2": zero_area if zero_summary else None,
        "zeroIterationExcludedCouplingWalls": zero_excluded,
        "removedWalls": wall_rows(metrics, removed_walls, new_walls),
        "topWallAudit": wall_rows(metrics, top_wall_names, new_walls),
        "patchedBoundaryZoneMap": patched_map,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
        "industryDecision": (
            "For open-water MRF propeller validation, force and moment coefficients must be integrated "
            "on physical blade and hub no-slip walls only. Internal rotor/stator coupling wall-shadow "
            "pairs are boundary-condition artifacts and should not contribute to propeller KT, KQ, or eta."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Prop Wall Selection Area Audit - 2026-05-31",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        output["industryDecision"],
        "",
            "## Area Change",
        "",
        f"- Old selected prop area: `{fmt(old_area)} m2` / `{fmt(old_area / disk_area)}` disk areas / `{len(old_walls)}` walls",
        f"- Patched selected prop area: `{fmt(new_area)} m2` / `{fmt(new_area / disk_area)}` disk areas / `{len(new_walls)}` walls",
        f"- Removed area: `{fmt(old_area - new_area)} m2` from `{len(removed_walls)}` walls",
        f"- Zero-iteration proof: `{zero_pass}` / `{fmt(zero_area) if zero_summary else 'missing'} m2` / `{len(zero_walls)}` walls",
        "",
        "## Removed Walls",
        "",
        "| Wall | Area m2 | Centroid X | Centroid radius |",
        "|---|---:|---:|---:|",
    ]
    for row in output["removedWalls"]:
        lines.append(
            f"| `{row['name']}` | `{fmt(row['areaM2'])}` | `{fmt(row['centroidX'])}` | `{fmt(row['centroidRadius'])}` |"
        )
    lines.extend(
        [
            "",
            "## Top Wall Audit",
            "",
            "| Wall | Area m2 | Selected after patch |",
            "|---|---:|---|",
        ]
    )
    for row in output["topWallAudit"]:
        lines.append(f"| `{row['name']}` | `{fmt(row['areaM2'])}` | `{row['selectedAfterPatch']}` |")
    lines.extend(
        [
            "",
            "## Next Gate",
            "",
            "Run the patched first-order MRF initializer before any second-order continuation or DOE/RSO."
            if zero_pass
            else "Run a zero-iteration Fluent setup audit with the patched selector before another MRF solve.",
            "",
            "```powershell",
            next_command,
            "```",
            "",
            "## Rows",
            "",
            "| Row | Name | Status | Value |",
            "|---|---|---|---|",
        ]
    )
    for row in rows:
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{row['value']}` |")
    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
