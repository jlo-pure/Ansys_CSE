import csv
import json
import math
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_BASE = ROOT / "plans" / "CAESES44_15X23P_PITCH23_PRISM_REALIZATION_DIAGNOSTIC_20260529"


CASES = [
    {
        "variant": "fh0100_baseline",
        "label": "Uniform FH 0.10 mm baseline",
        "step_summary": ROOT
        / "pyfluent_step_runs"
        / "caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001"
        / "openprop_pyfluent_step_summary.json",
        "mrf_summary": ROOT
        / "pyfluent_mrf_runs"
        / "caeses44_pitch23_ztox_mrf_it25_20260529_001"
        / "openprop_pyfluent_mrf_summary.json",
    },
    {
        "variant": "fh0050_controlled",
        "label": "Uniform FH 0.05 mm controlled",
        "step_summary": ROOT
        / "pyfluent_step_runs"
        / "caeses44_pitch23_ztox_uniform_fh0050_g60v128_mesh_20260529_001"
        / "openprop_pyfluent_step_summary.json",
        "mrf_summary": ROOT
        / "pyfluent_mrf_runs"
        / "caeses44_pitch23_ztox_fh0050_wall_diag_from_it5_20260529_001"
        / "openprop_pyfluent_mrf_summary.json",
    },
    {
        "variant": "fh0030_controlled",
        "label": "Uniform FH 0.03 mm controlled",
        "step_summary": ROOT
        / "pyfluent_step_runs"
        / "caeses44_pitch23_ztox_uniform_fh0030_g60v128_mesh_20260529_001"
        / "openprop_pyfluent_step_summary.json",
        "mrf_summary": ROOT
        / "pyfluent_mrf_runs"
        / "caeses44_pitch23_ztox_fh0030_mrf_it5_wall_diag_20260529_001"
        / "openprop_pyfluent_mrf_summary.json",
    },
    {
        "variant": "fh0050_fine_failed",
        "label": "Uniform FH 0.05 mm fine surface mesh",
        "step_summary": ROOT
        / "pyfluent_step_runs"
        / "caeses44_pitch23_ztox_uniform_fh0050_fine_g30v90_mesh_20260529_001"
        / "openprop_pyfluent_step_summary.json",
        "mrf_summary": None,
    },
]


def load_json(path):
    if not path or not Path(path).exists():
        return None
    return json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))


def read_text(path):
    if not path or not Path(path).exists():
        return ""
    return Path(path).read_text(encoding="utf-8", errors="replace")


def trn_text(summary_path):
    if not summary_path:
        return ""
    run_dir = summary_path.parent
    return "\n".join(read_text(path) for path in sorted(run_dir.glob("fluent-*.trn")))


def stdout_text(summary_path, stem):
    if not summary_path:
        return ""
    path = summary_path.parent / stem
    return read_text(path)


def get_path(row, path, default=None):
    cur = row
    for key in path:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def first_match_float(text, pattern):
    match = re.search(pattern, text, re.I | re.S)
    return float(match.group(1)) if match else None


def first_match_int(text, pattern):
    match = re.search(pattern, text, re.I | re.S)
    return int(match.group(1)) if match else None


def all_match_ints(text, pattern):
    return [int(item) for item in re.findall(pattern, text, re.I | re.S)]


def safe_ratio(value, denom):
    if value is None or denom in (None, 0):
        return None
    return value / denom


def stats_for_field(mrf, field):
    return get_path(mrf, ["reports", "wallFieldDiagnostics", "fields", field, "combined", "stats"], {}) or {}


def mesh_cell_count(step_summary_path):
    text = ""
    if step_summary_path:
        text += trn_text(step_summary_path)
    return first_match_int(text, r"\b([0-9]+)\s+cells,\s+[0-9]+\s+cell zones")


def row_from_case(case):
    step = load_json(case["step_summary"])
    mrf = load_json(case["mrf_summary"])
    step_trn = trn_text(case["step_summary"])
    mrf_trn = trn_text(case["mrf_summary"]) if case["mrf_summary"] else ""
    mrf_stdout = stdout_text(case["mrf_summary"], "openprop_pyfluent_mrf.stdout.txt") if case["mrf_summary"] else ""

    bl = step.get("boundaryLayer", {}) if step else {}
    bl_result = bl.get("result", {}) if isinstance(bl, dict) else {}
    bl_scope = get_path(bl_result, ["scope"], {}) or {}
    growth = bl.get("growthOptions", {}) if isinstance(bl, dict) else {}

    fh_mm = bl.get("firstHeight")
    fh_m = fh_mm / 1000.0 if isinstance(fh_mm, (int, float)) else None
    expected_center_m = fh_m / 2.0 if fh_m is not None else None

    yplus = stats_for_field(mrf, "y-plus") if mrf else {}
    wall_distance = stats_for_field(mrf, "cell-wall-distance") if mrf else {}

    requested_cells = mesh_cell_count(case["step_summary"])
    if requested_cells is None and mrf_stdout:
        requested_cells = first_match_int(mrf_stdout, r"\b([0-9]+)\s+cells,\s+[0-9]+\s+cell zones")

    transcript_stair_steps = all_match_ints(
        step_trn,
        r"(?:Prism stair-step has occured in|Stair-stepping of all boundary layers occurred at)\s+([0-9]+)\s+location",
    )
    created_scoped_prism = "Created Scoped Prism" in step_trn
    wrote_bl_flags = "writing boundary layer flags" in step_trn.lower()
    read_bl_flags = "Reading boundary layer flags" in mrf_stdout or "Reading boundary layer flags" in mrf_trn

    volume_warnings = get_path(step or {}, ["taskEvidence", "Generate the Volume Mesh", "Warnings"], []) or []
    volume_error = ""
    for item in step.get("steps", []) if step else []:
        if item.get("name") == "volume_mesh_execute" and not item.get("ok", False):
            volume_error = item.get("error", "")

    cell_wall_p95 = wall_distance.get("p95")
    yplus_p95 = yplus.get("p95")
    realized_ratio_to_fh = safe_ratio(cell_wall_p95, fh_m)
    realized_ratio_to_half_fh = safe_ratio(cell_wall_p95, expected_center_m)

    if not step or not step.get("volumeMeshSuccess"):
        status = "REJECT_MESH"
        decision = "Volume mesh did not complete; do not solve."
    elif mrf is None:
        status = "NO_SOLVER_DIAG"
        decision = "Missing solver wall-field diagnostic."
    elif (
        yplus_p95 is not None
        and yplus_p95 > 100.0
        and realized_ratio_to_fh is not None
        and realized_ratio_to_fh > 5.0
    ):
        status = "FAIL_REALIZATION"
        decision = "Requested first height is not realized closely enough for wall-resolved SST."
    else:
        status = "CHECK"
        decision = "Needs engineer review."

    return {
        "variant": case["variant"],
        "label": case["label"],
        "status": status,
        "decision": decision,
        "stepRunDir": step.get("runDir") if step else None,
        "mrfRunDir": mrf.get("runDir") if mrf else None,
        "stepSuccess": step.get("success") if step else None,
        "volumeMeshSuccess": step.get("volumeMeshSuccess") if step else None,
        "surfaceMaxSizeMm": step.get("surfaceMaxSize") if step else None,
        "surfaceMinSizeMm": step.get("surfaceMinSize") if step else None,
        "volumeMaxCellLengthMm": get_path(step or {}, ["taskEvidence", "Generate the Volume Mesh", "Arguments", "VolumeFillControls", "HexMaxSize"]),
        "cellCount": requested_cells,
        "boundaryLayerMethod": bl.get("method") if isinstance(bl, dict) else None,
        "boundaryLayerCount": bl.get("count") if isinstance(bl, dict) else None,
        "requestedFirstHeightMm": fh_mm,
        "requestedFirstHeightM": fh_m,
        "expectedWallCellCenterDistanceM": expected_center_m,
        "growthFixFirstHeight": get_path(growth, ["fixFirstHeight"]),
        "growthGapFactor": get_path(growth, ["gapFactor"]),
        "growthMaxAspectRatio": get_path(growth, ["maxAspectRatio"]),
        "growthQualityMethod": get_path(growth, ["prismQualityMethod"]),
        "growthStairstepQualityThreshold": get_path(growth, ["stairstepQualityThreshold"]),
        "scopedZones": ",".join(bl_scope.get("scopedZones", []) or []),
        "createdScopedPrism": created_scoped_prism,
        "wroteBoundaryLayerFlags": wrote_bl_flags,
        "readBoundaryLayerFlags": read_bl_flags,
        "stairStepLocationsMax": max(transcript_stair_steps) if transcript_stair_steps else None,
        "stairStepLocationsAll": ",".join(str(item) for item in transcript_stair_steps),
        "volumeWarnings": " | ".join(str(item) for item in volume_warnings),
        "volumeError": volume_error,
        "solverIterations": mrf.get("iterations") if mrf else None,
        "wallFieldIteration": get_path(mrf or {}, ["reports", "iteration"]),
        "absKT": get_path(mrf or {}, ["forceMomentCoefficients", "absKTFromFx"]),
        "absKQ": get_path(mrf or {}, ["forceMomentCoefficients", "absKQFromMx"]),
        "absEta0": get_path(mrf or {}, ["forceMomentCoefficients", "absEta0"]),
        "massImbalancePct": get_path(mrf or {}, ["reports", "massFlowImbalancePctOfInlet"]),
        "yPlusCount": yplus.get("count"),
        "yPlusP95": yplus_p95,
        "yPlusAreaWeightedMean": yplus.get("areaWeightedMean"),
        "cellWallDistanceP95M": cell_wall_p95,
        "cellWallDistanceAreaWeightedMeanM": wall_distance.get("areaWeightedMean"),
        "cellWallDistanceMeanM": wall_distance.get("mean"),
        "cellWallDistanceMinM": wall_distance.get("min"),
        "cellWallDistanceMaxM": wall_distance.get("max"),
        "cellWallP95OverRequestedFirstHeight": realized_ratio_to_fh,
        "cellWallP95OverExpectedCenterDistance": realized_ratio_to_half_fh,
    }


def fmt(value, digits=4):
    if value is None:
        return ""
    if isinstance(value, float):
        if math.isfinite(value):
            return f"{value:.{digits}g}"
    return str(value)


def write_csv(rows, path):
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_md(rows, path):
    accepted = [row for row in rows if row["status"] == "FAIL_REALIZATION"]
    failed = [row for row in rows if row["status"] == "REJECT_MESH"]

    lines = [
        "# CAESES 15x23p Pitch23 Prism Realization Diagnostic - 2026-05-29",
        "",
        "## Decision",
        "",
        "Reject the current repaired pitch23 Fluent meshes for DOE/RSO and for long MRF convergence attempts. Fluent is creating scoped prism controls and writing boundary-layer flags, but the solver-side wall-distance and y+ evidence does not show first-height realization on the prop wall.",
        "",
        "Industry-standard reason: a wall-resolved SST propeller study needs proof that the wall-adjacent mesh actually matches the requested near-wall treatment. The current data proves the opposite: reducing requested `FirstHeight` from `0.10 mm` to `0.05 mm` to `0.03 mm` does not monotonically reduce the solver wall-distance or y+.",
        "",
        "## Evidence Table",
        "",
        "| Variant | Mesh status | FH request (mm) | BL layers | Stair-step max | y+ p95 | y+ area mean | wall-distance p95 (mm) | p95/FH | absKT | eta0 | Decision |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        lines.append(
            "| "
            + " | ".join(
                [
                    row["label"],
                    row["status"],
                    fmt(row["requestedFirstHeightMm"]),
                    fmt(row["boundaryLayerCount"]),
                    fmt(row["stairStepLocationsMax"]),
                    fmt(row["yPlusP95"]),
                    fmt(row["yPlusAreaWeightedMean"]),
                    fmt((row["cellWallDistanceP95M"] or 0.0) * 1000.0 if row["cellWallDistanceP95M"] is not None else None),
                    fmt(row["cellWallP95OverRequestedFirstHeight"]),
                    fmt(row["absKT"]),
                    fmt(row["absEta0"]),
                    row["decision"],
                ]
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## What Fluent Proved",
            "",
            "- The meshing workflow did create scoped prism controls on the prop-wall zone and accepted `mesh/scoped-prisms/growth-options` with `Fix First Height=yes`, gap factor `0.5`, max aspect ratio `80`, quality method `skewness`, and stair-step threshold `0.05` for the controlled 0.05/0.03 mm meshes.",
            "- The mesh files include boundary-layer flags, and the solver reads those flags back. This means the failure is not simply that the BL task was skipped.",
            "- Both controlled meshes report `Stair-stepping of all boundary layers occurred at 49 locations` in the volume-mesh task evidence. The detailed transcript also records prism stair-step passes before and during volume meshing.",
            "- The failed fine attempt (`SurfaceMaxSize=30 mm`, `SurfaceMinSize=0.5 mm`, `3` layers at `0.05 mm`) is not a valid escape path: volume meshing stopped on `39` non-manifold point contacts.",
            "",
            "## Why This Fails The Gate",
            "",
            "The solver field `cell-wall-distance` on wall faces is a wall-adjacent distance proxy, not a CAD-measured prism thickness. Even with that caveat, it must move in the right direction when first height is changed. It does not. The 0.03 mm mesh has p95 wall distance `0.926 mm`, effectively the same as the 0.10 mm baseline and worse than the 0.05 mm mesh. That is about `31x` the requested first height, or about `62x` the expected half-height-to-cell-center scale.",
            "",
            "The y+ trend agrees: p95 y+ remains in the `430-610` range across these variants. This is not acceptable for wall-resolved SST, and it is not a stable basis for DOE response surfaces.",
            "",
            "## Primary-Source Cross-Check",
            "",
            "- PyFluent documents boundary-layer controls as prism/inflation elements with `first_height`, `prism_layers`, and growth rate inputs: https://fluent.docs.pyansys.com/version/stable/api/meshing/datamodel/meshing_workflow/application/define_boundary_layer_controls/define_boundary_layer_controls_contents.html",
            "- PyFluent/Fluent TUI documents `mesh/scoped-prisms/growth-options` as the control for Fix First Height, gap factor, max aspect ratio, prism quality method, and stair-step threshold: https://fluent.docs.pyansys.com/version/stable/api/meshing/tui/mesh/scoped_prisms/scoped_prisms_contents.html",
            "- Fluent 2025 R2 Text Command List documents the same `mesh/scoped-prisms/list`, `growth-options`, and `set-advanced-controls` commands and notes automatic stair-stepping based on proximity/quality limits.",
            "",
            "## Next Gate",
            "",
            "Stop shrinking first height in the same branch. The next defensible branch is one of:",
            "",
            "1. Rerun the mesh with explicit scoped-prism advanced controls that reduce/diagnose stair-stepping, then rerun the wall-distance/y+ diagnostic before any MRF convergence.",
            "2. Switch intentionally to a wall-function mesh setup and document the turbulence model/near-wall treatment target, then validate coefficients by grid sensitivity instead of pretending this is wall-resolved.",
            "3. Repair the CAESES/source STEP local tip/root topology so a finer surface mesh and stable prism layers can survive volume meshing.",
            "",
            "## Artifact Paths",
            "",
            f"- CSV: `{OUT_BASE.name}.csv`",
            f"- JSON: `{OUT_BASE.name}.json`",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    rows = [row_from_case(case) for case in CASES]
    write_csv(rows, OUT_BASE.with_suffix(".csv"))
    OUT_BASE.with_suffix(".json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    write_md(rows, OUT_BASE.with_suffix(".md"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
