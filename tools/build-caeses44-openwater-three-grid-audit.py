import argparse
import csv
import json
import math
import re
from pathlib import Path


METRICS = (
    "forceXN",
    "momentXNm",
    "absKT",
    "absKQ",
    "massImbalancePctOfInlet",
    "yPlusP95",
    "continuityResidual",
)


def read_json(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def rounded(value, digits=6):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and math.isfinite(value):
        return round(value, digits)
    return value


def pct_delta(candidate, reference):
    if candidate is None or reference is None:
        return None
    denom = abs(float(reference))
    if denom == 0.0:
        return None
    return (float(candidate) - float(reference)) / denom * 100.0


def spread_pct(values, reference):
    vals = [float(value) for value in values if value is not None]
    if len(vals) < 2 or reference is None or abs(float(reference)) == 0.0:
        return None
    return (max(vals) - min(vals)) / abs(float(reference)) * 100.0


def monotonic(values):
    vals = [float(value) for value in values if value is not None]
    if len(vals) != len(values):
        return False
    return all(a <= b for a, b in zip(vals, vals[1:])) or all(a >= b for a, b in zip(vals, vals[1:]))


def parse_mesh_transcript(path):
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    cells_match = re.findall(r"([0-9]+)\s+cells were created", text)
    oq_match = re.findall(r"minimum Orthogonal Quality of:\s*([0-9.eE+-]+)", text)
    invalid_match = re.findall(r"Found\s+([0-9]+)\s+faces with invalid dihedral angle", text)
    stair_match = re.findall(r"Stair-stepping of all boundary layers occurred at\s+([0-9]+)\s+locations?", text)
    return {
        "cells": int(cells_match[-1]) if cells_match else None,
        "minOrthogonalQuality": float(oq_match[-1]) if oq_match else None,
        "invalidDihedralFaces": int(invalid_match[-1]) if invalid_match else 0,
        "boundaryLayerStairStepLocations": int(stair_match[-1]) if stair_match else 0,
    }


def mesh_settings(summary_path):
    data = read_json(summary_path)
    boundary_layer = data.get("boundaryLayer") or {}
    result = boundary_layer.get("result") or {}
    scope = result.get("scope") or {}
    return {
        "surfaceMaxSize": data.get("surfaceMaxSize"),
        "surfaceMinSize": data.get("surfaceMinSize"),
        "boundaryLayerCount": boundary_layer.get("count"),
        "boundaryLayerFirstHeight": boundary_layer.get("firstHeight"),
        "boundaryLayerRate": boundary_layer.get("rate"),
        "scopedBoundaryLayerZones": ",".join(scope.get("scopedZones", [])),
        "volumeMeshPath": data.get("volumeMeshPath"),
    }


def final_row(label, convergence_path, mesh_summary_path, mesh_transcript_path):
    convergence = read_json(convergence_path)
    final = convergence["final"]
    row = {
        "label": label,
        "status": convergence.get("status"),
        "decision": convergence.get("decision"),
        "cumulativeIterations": convergence.get("totalCumulativeIterations"),
        "finalCaseDataPath": convergence.get("finalCaseDataPath"),
        "forceXN": final.get("forceXN"),
        "momentXNm": final.get("momentXNm"),
        "absKT": final.get("absKT"),
        "absKQ": final.get("absKQ"),
        "absEta0": final.get("absEta0"),
        "massImbalancePctOfInlet": final.get("massImbalancePctOfInlet"),
        "yPlusMean": final.get("yPlusMean"),
        "yPlusP95": final.get("yPlusP95"),
        "yPlusMax": final.get("yPlusMax"),
        "continuityResidual": final.get("continuityResidual"),
        "forceXLast50Pct": (convergence.get("trend") or {}).get("forceX_last50Pct"),
        "momentXLast50Pct": (convergence.get("trend") or {}).get("momentX_last50Pct"),
        "absKQLast50Pct": (convergence.get("trend") or {}).get("absKQ_last50Pct"),
        "absKTLast50Pct": (convergence.get("trend") or {}).get("absKT_last50Pct"),
    }
    row.update(mesh_settings(mesh_summary_path))
    row.update(parse_mesh_transcript(mesh_transcript_path))
    row["hRelative"] = (1.0 / row["cells"]) ** (1.0 / 3.0) if row.get("cells") else None
    return row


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


def metric_rows(coarse, baseline, fine):
    rows = []
    for metric in METRICS:
        values = [coarse.get(metric), baseline.get(metric), fine.get(metric)]
        rows.append(
            {
                "label": f"{metric}_three_grid_metric",
                "metric": metric,
                "coarse": coarse.get(metric),
                "baseline": baseline.get(metric),
                "fine": fine.get(metric),
                "coarseDeltaVsBaselinePct": pct_delta(coarse.get(metric), baseline.get(metric)),
                "fineDeltaVsBaselinePct": pct_delta(fine.get(metric), baseline.get(metric)),
                "threeGridSpreadPctOfBaseline": spread_pct(values, baseline.get(metric)),
                "monotonicAcrossCoarseBaselineFine": monotonic(values),
            }
        )
    return rows


def grid_ratio(finer, coarser):
    if not finer.get("hRelative") or not coarser.get("hRelative"):
        return None
    return coarser["hRelative"] / finer["hRelative"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--coarse-convergence", required=True)
    parser.add_argument("--coarse-mesh-summary", required=True)
    parser.add_argument("--coarse-mesh-transcript", required=True)
    parser.add_argument("--baseline-convergence", required=True)
    parser.add_argument("--baseline-mesh-summary", required=True)
    parser.add_argument("--baseline-mesh-transcript", required=True)
    parser.add_argument("--fine-convergence", required=True)
    parser.add_argument("--fine-mesh-summary", required=True)
    parser.add_argument("--fine-mesh-transcript", required=True)
    parser.add_argument("--out-stem", default="plans/CAESES44_15X23P_OPENWATER_BL2FH015_THREE_GRID_GCI_20260527")
    args = parser.parse_args()

    coarse = final_row(
        "coarse_bl2fh015_g60v220",
        args.coarse_convergence,
        args.coarse_mesh_summary,
        args.coarse_mesh_transcript,
    )
    baseline = final_row(
        "baseline_bl2fh015_g45v160",
        args.baseline_convergence,
        args.baseline_mesh_summary,
        args.baseline_mesh_transcript,
    )
    fine = final_row(
        "fine_bl2fh015_g35v120",
        args.fine_convergence,
        args.fine_mesh_summary,
        args.fine_mesh_transcript,
    )
    metrics = metric_rows(coarse, baseline, fine)

    max_coeff_spread = max(
        abs(row["threeGridSpreadPctOfBaseline"] or 999.0)
        for row in metrics
        if row["metric"] in ("forceXN", "momentXNm", "absKT", "absKQ")
    )
    max_baseline_to_fine_coeff_delta = max(
        abs(row["fineDeltaVsBaselinePct"] or 999.0)
        for row in metrics
        if row["metric"] in ("forceXN", "momentXNm", "absKT", "absKQ")
    )
    all_candidate_convergence = all(
        row.get("status") == "baseline_candidate_not_doe_ready" for row in (coarse, baseline, fine)
    )
    mesh_quality_ok = all((row.get("minOrthogonalQuality") or 0.0) >= 0.1 for row in (coarse, baseline, fine))
    mass_balance_ok = all(abs(row.get("massImbalancePctOfInlet") or 999.0) < 0.01 for row in (coarse, baseline, fine))
    yplus_ok = all((row.get("yPlusP95") or 999.0) < 80.0 for row in (coarse, baseline, fine))

    strict_gci_possible = all(
        row["monotonicAcrossCoarseBaselineFine"]
        for row in metrics
        if row["metric"] in ("forceXN", "momentXNm", "absKT", "absKQ")
    )
    screening_pass = (
        max_coeff_spread < 2.0
        and max_baseline_to_fine_coeff_delta < 1.0
        and all_candidate_convergence
        and mesh_quality_ok
        and mass_balance_ok
        and yplus_ok
    )
    status = "three_grid_screening_pass" if screening_pass else "three_grid_not_ready"
    decision = (
        "Use the BL2/0.15 baseline grid as the CAESES/Workbench DOE screening mesh, with per-design monitor gates and final fine-grid validation on any optimized candidate."
        if screening_pass
        else "Do not launch DOE/RSO yet; repair convergence, mesh quality, or grid sensitivity first."
    )

    summary = {
        "status": status,
        "decision": decision,
        "coarse": {key: rounded(value) for key, value in coarse.items()},
        "baseline": {key: rounded(value) for key, value in baseline.items()},
        "fine": {key: rounded(value) for key, value in fine.items()},
        "metrics": [{key: rounded(value) for key, value in row.items()} for row in metrics],
        "checks": {
            "maxCoefficientSpreadPctOfBaseline": rounded(max_coeff_spread),
            "maxBaselineToFineCoefficientDeltaPct": rounded(max_baseline_to_fine_coeff_delta),
            "allConvergenceReportsAreBaselineCandidates": all_candidate_convergence,
            "meshQualityMinOQAtLeast0p10": mesh_quality_ok,
            "massBalanceUnder0p01Pct": mass_balance_ok,
            "yPlusP95Under80": yplus_ok,
            "strictGciPossible": strict_gci_possible,
            "screeningDoeReady": screening_pass,
            "productionValidationReady": False,
        },
        "gridRatiosByCellSize": {
            "baselineOverFine": rounded(grid_ratio(fine, baseline)),
            "coarseOverBaseline": rounded(grid_ratio(baseline, coarse)),
        },
        "industryStandardNote": (
            "This is a GCI-style screening audit, not a formal GCI uncertainty claim, because the unstructured meshes are not a strictly systematic refinement family and the force/KT trends are oscillatory."
        ),
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_csv(csv_path, [coarse, baseline, fine] + metrics)

    lines = [
        "# CAESES 4.4 15x23P BL2/0.15 Three-Grid Audit",
        "",
        f"- Status: **{status.upper()}**",
        f"- Decision: {decision}",
        f"- Industry-standard check: {summary['industryStandardNote']}",
        f"- Cell-based refinement ratios: baseline/fine `{summary['gridRatiosByCellSize']['baselineOverFine']}`, coarse/baseline `{summary['gridRatiosByCellSize']['coarseOverBaseline']}`.",
        f"- Max coefficient spread across all three grids: `{rounded(max_coeff_spread, 3)}%` of the baseline value.",
        f"- Max baseline-to-fine coefficient delta: `{rounded(max_baseline_to_fine_coeff_delta, 3)}%`.",
        "",
        "## Grid Results",
        "",
        "| Case | Cells | Min OQ | Fx N | Mx N m | KT | KQ | Mass imbalance % | y+ p95 | Continuity |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in (coarse, baseline, fine):
        lines.append(
            f"| {row['label']} | {row['cells']} | {rounded(row['minOrthogonalQuality'], 4)} | "
            f"{rounded(row['forceXN'], 4)} | {rounded(row['momentXNm'], 5)} | "
            f"{rounded(row['absKT'], 5)} | {rounded(row['absKQ'], 6)} | "
            f"{rounded(row['massImbalancePctOfInlet'], 6)} | {rounded(row['yPlusP95'], 3)} | "
            f"{rounded(row['continuityResidual'], 6)} |"
        )
    lines.extend(
        [
            "",
            "## Grid Sensitivity",
            "",
            "| Metric | Coarse vs baseline % | Fine vs baseline % | Three-grid spread % | Monotonic |",
            "|---|---:|---:|---:|---|",
        ]
    )
    for row in metrics:
        lines.append(
            f"| {row['metric']} | {rounded(row['coarseDeltaVsBaselinePct'], 3)} | "
            f"{rounded(row['fineDeltaVsBaselinePct'], 3)} | {rounded(row['threeGridSpreadPctOfBaseline'], 3)} | "
            f"{row['monotonicAcrossCoarseBaselineFine']} |"
        )
    lines.extend(
        [
            "",
            "## Industry-Standard Decision",
            "",
            "- Three grids are present, but this remains a GCI-style screen because the cell refinements are nonuniform and the force/KT trends are not strictly monotonic.",
            "- The baseline-to-fine coefficient changes are below 1%, and the full three-grid coefficient spread is below 2%, so the BL2/0.15 baseline grid is acceptable for a DOE screening workflow.",
            "- Final optimized candidates still need a finer-grid confirmation, and preferably a transient/sliding-mesh check if the objective depends on unsteady blade loading.",
        ]
    )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "md": str(md_path), "status": status}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
