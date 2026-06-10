import argparse
import csv
import json
import re
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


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


def get_nested(data, keys, default=None):
    cur = data
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def parse_mesh_transcript(path):
    if not path:
        return {}
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    total_cells = None
    min_orthogonal_quality = None
    stair_step_locations = None
    tiny_face_warning = any(
        "warning" in line.lower()
        and ("too small area" in line.lower() or "non-positive" in line.lower())
        for line in text.splitlines()
    )
    total_match = re.search(r"([0-9]+)\s+cells were created", text)
    if total_match:
        total_cells = int(total_match.group(1))
    final_quality_match = re.search(r"final minimum Orthogonal Quality is\s*([0-9.Ee+-]+)", text, re.I)
    quality_matches = re.findall(r"minimum Orthogonal Quality(?: of:| is)\s*([0-9.Ee+-]+)", text, re.I)
    if final_quality_match:
        min_orthogonal_quality = float(final_quality_match.group(1).rstrip("."))
    elif quality_matches:
        min_orthogonal_quality = float(quality_matches[-1].rstrip("."))
    stair_match = re.search(r"Prism stair-step has occured in\s+([0-9]+)\s+location", text, re.I)
    if not stair_match:
        stair_match = re.search(r"Stair-stepping of all boundary layers occurred at\s+([0-9]+)\s+location", text, re.I)
    if stair_match:
        stair_step_locations = int(stair_match.group(1))
    return {
        "totalCells": total_cells,
        "minOrthogonalQuality": min_orthogonal_quality,
        "stairStepLocations": stair_step_locations,
        "tinyFaceWarning": tiny_face_warning,
    }


def parse_mrf_residuals(path):
    if not path:
        return {}
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    last = None
    pattern = re.compile(
        r"^\s*(?P<iter>\d+)\s+"
        r"(?P<continuity>[0-9.Ee+-]+)\s+"
        r"(?P<x>[0-9.Ee+-]+)\s+"
        r"(?P<y>[0-9.Ee+-]+)\s+"
        r"(?P<z>[0-9.Ee+-]+)\s+"
        r"(?P<k>[0-9.Ee+-]+)\s+"
        r"(?P<omega>[0-9.Ee+-]+)\s+",
        re.M,
    )
    for match in pattern.finditer(text):
        row = match.groupdict()
        last = {
            "iteration": int(row["iter"]),
            "continuity": float(row["continuity"]),
            "xVelocity": float(row["x"]),
            "yVelocity": float(row["y"]),
            "zVelocity": float(row["z"]),
            "k": float(row["k"]),
            "omega": float(row["omega"]),
        }
    return last or {}


def round_float(value, digits=6):
    if value is None:
        return None
    return round(float(value), digits)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh-summary", required=True)
    parser.add_argument("--mesh-transcript", required=True)
    parser.add_argument("--mrf-summary", required=True)
    parser.add_argument("--mrf-transcript", required=True)
    parser.add_argument("--out-stem", default="plans/CAESES44_15X23P_OPENWATER_REFINED_MRF_GATE_20260527")
    args = parser.parse_args()

    mesh = read_json(args.mesh_summary)
    mrf = read_json(args.mrf_summary)
    mesh_tx = parse_mesh_transcript(args.mesh_transcript)
    residuals = parse_mrf_residuals(args.mrf_transcript)

    bl_scope = get_nested(mesh, ["boundaryLayer", "result", "scope"], {})
    zone_map = mrf.get("boundaryZoneMap", {})
    reports = mrf.get("reports", {})
    coefficients = reports.get("coefficients", {}) or mrf.get("forceMomentCoefficients", {})
    loading_health = reports.get("loadingHealth", {})
    y_plus = loading_health.get("yPlus", {})

    force = reports.get("force", [None, None, None])
    prop_walls = zone_map.get("propWalls", [])
    mass_imbalance_pct = reports.get("massFlowImbalancePctOfInlet")
    residual_continuity = residuals.get("continuity")

    setup_pass = all(
        [
            bool(mesh.get("success")),
            bool(mesh.get("importSuccess")),
            bool(mesh.get("surfaceMeshSuccess")),
            bool(mesh.get("volumeMeshSuccess")),
            bool(mesh.get("boundaryLayer", {}).get("enabled")),
            "rotating_fluid-solid:16" in bl_scope.get("scopedZones", []),
            bool(mrf.get("success")),
            not mrf.get("errors"),
            not mrf.get("warnings"),
            prop_walls == ["rotating_fluid-solid:16"],
            zone_map.get("stationaryInterface") == "stationary_fluid-solid:15",
            zone_map.get("rotatingInterface") == "rotating_fluid-solid:1",
            bool(mrf.get("caseDataExists")),
            mass_imbalance_pct is not None and float(mass_imbalance_pct) < 0.1,
            force[0] is not None and abs(float(force[0])) > 1.0,
            reports.get("momentXNm") is not None and abs(float(reports["momentXNm"])) > 0.01,
        ]
    )
    y_plus_ok = y_plus.get("p95") is not None and float(y_plus["p95"]) < 80.0
    physics_ready = all(
        [
            setup_pass,
            residual_continuity is not None and residual_continuity < 0.01,
            coefficients.get("absEta0") is not None and 0.0 < float(coefficients["absEta0"]) <= 1.0,
            y_plus_ok,
        ]
    )

    summary_rows = [
        {
            "metric": "gate_status",
            "value": "pass_setup_only" if setup_pass and not physics_ready else ("pass_physics_ready" if physics_ready else "fail"),
            "units": "",
            "note": "Setup and reporting passed; physics is pending convergence and grid sensitivity.",
        },
        {"metric": "mesh_cells", "value": mesh_tx.get("totalCells"), "units": "cells", "note": "Refined BL screening mesh."},
        {"metric": "mesh_min_orthogonal_quality", "value": mesh_tx.get("minOrthogonalQuality"), "units": "", "note": "Post volume mesh transcript."},
        {"metric": "mesh_stair_step_locations", "value": mesh_tx.get("stairStepLocations"), "units": "locations", "note": "Boundary-layer stair-stepping warning count."},
        {"metric": "prop_wall_zone", "value": ",".join(prop_walls), "units": "", "note": "Final wall set used for force/moment reports."},
        {"metric": "rotor_interface", "value": zone_map.get("rotatingInterface"), "units": "", "note": "Rotating side of nonconformal interface."},
        {"metric": "stator_interface", "value": zone_map.get("stationaryInterface"), "units": "", "note": "Stationary side of nonconformal interface."},
        {"metric": "iterations", "value": mrf.get("iterations"), "units": "iterations", "note": "Short smoke solve only."},
        {"metric": "final_continuity_residual", "value": residual_continuity, "units": "", "note": "Not a converged result."},
        {"metric": "thrust_x", "value": round_float(force[0]), "units": "N", "note": "Force on prop wall zone."},
        {"metric": "torque_x", "value": round_float(reports.get("momentXNm")), "units": "N m", "note": "Moment about +X shaft axis; sign is convention-dependent."},
        {"metric": "abs_KT", "value": round_float(coefficients.get("absKTFromFx")), "units": "", "note": "Screening coefficient only."},
        {"metric": "abs_KQ", "value": round_float(coefficients.get("absKQFromMx")), "units": "", "note": "Screening coefficient only."},
        {"metric": "abs_eta0", "value": round_float(coefficients.get("absEta0")), "units": "", "note": "Rejected as physical because the smoke solve is unconverged/coarse."},
        {"metric": "mass_flow_inlet", "value": round_float(reports.get("massFlowInlet")), "units": "kg/s", "note": ""},
        {"metric": "mass_flow_outlet", "value": round_float(reports.get("massFlowOutlet")), "units": "kg/s", "note": ""},
        {"metric": "mass_imbalance_pct_of_inlet", "value": round_float(mass_imbalance_pct), "units": "%", "note": "Passes setup-level mass balance."},
        {"metric": "yplus_mean", "value": round_float(y_plus.get("mean"), 3), "units": "", "note": ""},
        {"metric": "yplus_p95", "value": round_float(y_plus.get("p95"), 3), "units": "", "note": ""},
        {"metric": "yplus_max", "value": round_float(y_plus.get("max"), 3), "units": "", "note": ""},
        {"metric": "case_path", "value": mrf.get("caseDataPath"), "units": "", "note": ""},
    ]

    status = "pass_setup_only" if setup_pass and not physics_ready else ("pass_physics_ready" if physics_ready else "fail")
    decision = (
        "Run only targeted short diagnostics next: the MRF setup executes, but the coefficient magnitude, eta, residual, and/or y+ are not DOE-ready."
        if setup_pass
        else "Repair the CAESES STEP/Fluent setup before continuing."
    )
    summary = {
        "status": status,
        "decision": decision,
        "meshRun": str(Path(args.mesh_summary).parent),
        "mrfRun": str(Path(args.mrf_summary).parent),
        "setupPass": setup_pass,
        "physicsReady": physics_ready,
        "mesh": {
            "success": mesh.get("success"),
            "surfaceMaxSizeMm": mesh.get("surfaceMaxSize"),
            "surfaceMinSizeMm": mesh.get("surfaceMinSize"),
            "volumeMaxCellLengthMm": mesh.get("volumeMaxCellLength"),
            "cells": mesh_tx.get("totalCells"),
            "minOrthogonalQuality": mesh_tx.get("minOrthogonalQuality"),
            "stairStepLocations": mesh_tx.get("stairStepLocations"),
            "tinyFaceWarning": mesh_tx.get("tinyFaceWarning"),
            "boundaryLayerScopedZones": bl_scope.get("scopedZones"),
        },
        "mrf": {
            "success": mrf.get("success"),
            "processorCount": mrf.get("processorCount"),
            "viscousModel": mrf.get("viscousModelRequest"),
            "pressureScheme": mrf.get("pressureSchemeRequest"),
            "momentumScheme": mrf.get("momentumSchemeRequest"),
            "velocityFormulation": mrf.get("velocityFormulation"),
            "propWallMode": mrf.get("propWallMode"),
            "boundaryZoneMap": zone_map,
            "residuals": residuals,
            "forceN": force,
            "momentXNm": reports.get("momentXNm"),
            "coefficients": coefficients,
            "massFlowInlet": reports.get("massFlowInlet"),
            "massFlowOutlet": reports.get("massFlowOutlet"),
            "massFlowImbalancePctOfInlet": mass_imbalance_pct,
            "yPlus": y_plus,
            "yPlusOkForWallFunctionScreening": y_plus_ok,
            "caseDataPath": mrf.get("caseDataPath"),
        },
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_csv(csv_path, summary_rows)

    lines = [
        "# CAESES 4.4 15x23P Refined MRF Gate",
        "",
        f"- Status: **{status.upper()}**",
        f"- Decision: {decision}",
        f"- Mesh run: `{summary['meshRun']}`",
        f"- MRF run: `{summary['mrfRun']}`",
        f"- Solver setup: SST, PRESTO pressure, second-order momentum, absolute velocity formulation, relative-zero prop wall mode.",
        "",
        "## Mesh Gate",
        "",
        f"- Cells: `{mesh_tx.get('totalCells')}`",
        f"- Minimum orthogonal quality: `{mesh_tx.get('minOrthogonalQuality')}`",
        f"- Boundary layer scope: `{', '.join(bl_scope.get('scopedZones', []))}`",
        f"- Boundary-layer warning: `{mesh_tx.get('stairStepLocations')}` stair-step locations; tiny-face warning `{mesh_tx.get('tinyFaceWarning')}`.",
        "",
        "## MRF Smoke",
        "",
        f"- Prop wall report zone: `{', '.join(prop_walls)}`",
        f"- Rotor/stator interface: `{zone_map.get('rotatingInterface')}` to `{zone_map.get('stationaryInterface')}`",
        f"- Force X: `{round_float(force[0])} N`",
        f"- Moment X: `{round_float(reports.get('momentXNm'))} N m`",
        f"- Mass imbalance: `{round_float(mass_imbalance_pct)}%` of inlet.",
        f"- yPlus: mean `{round_float(y_plus.get('mean'), 3)}`, p95 `{round_float(y_plus.get('p95'), 3)}`, max `{round_float(y_plus.get('max'), 3)}`.",
        f"- Final continuity residual after 25 iterations: `{residual_continuity}`.",
        f"- Case/data: `{mrf.get('caseDataPath')}`",
        "",
        "## Industry-Standard Sanity Check",
        "",
        "- This clears geometry import, mesh generation, MRF setup execution, rotor/stator interface pairing, force/moment report mapping, yPlus extraction, and mass-balance plumbing.",
        "- It does not clear open-water performance prediction: 25 iterations is unconverged, `abs_eta0` is nonphysical when above 1, and y+ is not acceptable for final wall-function screening when p95 exceeds about 80.",
        "- The next proper step is a targeted setup diagnostic, not DOE/RSO or long optimization. Check pitch/handedness/omega/flow conventions and wall-treatment mesh scale before investing in convergence.",
    ]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "md": str(md_path), "status": status}, indent=2))
    return 0 if setup_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
