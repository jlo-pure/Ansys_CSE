import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OPENPROP_CANDIDATES = (
    Path("C:/AI_projects/openprop/OpenProp_v334/OpenProp_v3.3.4/Examples")
    / "ExP08_Outboard_15x23/outboard_15x23_candidates/openprop_ansys_candidates.csv"
)
MESH_GATE = "plans/OPENPROP_OP0057_FULL360_MESH_GATE_AUDIT_20260527.json"
MRF_RUN = "pyfluent_mrf_runs/openprop_pyfluent_mrf_op0057_full360_presto_ibf_it25_chunk5_20260526_1752"
MRF_CONTINUATION_RUN = (
    "pyfluent_mrf_runs/openprop_pyfluent_mrf_op0057_full360_presto_ibf_restart75_chunk25_20260526_1757"
)


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def load_op0057():
    with OPENPROP_CANDIDATES.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("candidate_id") == "op_0057":
                return row
    raise RuntimeError("op_0057 not found in OpenProp candidate CSV.")


def as_float(value, default=None):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


def compact_json(value):
    return json.dumps(value, sort_keys=True)


def write_csv(path, rows):
    output = ROOT / path
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with output.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def coeffs(report):
    return report.get("coefficients") or {}


def mrf_reports(summary):
    return summary.get("reports") or {}


def pct_delta(a, b):
    if b in (None, 0):
        return None
    return 100.0 * (a - b) / b


def collect_monitor_rows(summary, iteration_offset=0, run_label=""):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        c = coeffs(sample)
        health = sample.get("loadingHealth") or {}
        iteration = sample.get("iteration")
        cumulative_iteration = iteration_offset + int(iteration) if iteration is not None else None
        rows.append(
            {
                "run": run_label,
                "iteration": iteration,
                "cumulativeIteration": cumulative_iteration,
                "forceXN": as_float((c.get("forceVectorN") or [None])[0]),
                "momentXNm": as_float(c.get("momentXNm")),
                "absKT": as_float(c.get("absKTFromFx")),
                "absKQ": as_float(c.get("absKQFromMx")),
                "absEta0": as_float(c.get("absEta0")),
                "massFlowImbalancePctOfInlet": as_float(sample.get("massFlowImbalancePctOfInlet")),
                "areaWeightedYPlus": as_float(((health.get("yPlus") or {}).get("areaWeightedMean"))),
            }
        )
    return rows


def side_pressure_band(reports):
    return (
        ((reports.get("surfaceMomentDecomposition") or {}).get("tangentialNormalSidePressureAudit") or {})
        .get("preferredBand")
        or {}
    )


def main():
    summary = load_json(f"{MRF_RUN}/openprop_pyfluent_mrf_summary.json")
    continuation = load_json(f"{MRF_CONTINUATION_RUN}/openprop_pyfluent_mrf_summary.json")
    run_summary = load_json(f"{MRF_RUN}/openprop_pyfluent_mrf_run_summary.json")
    continuation_run_summary = load_json(f"{MRF_CONTINUATION_RUN}/openprop_pyfluent_mrf_run_summary.json")
    mesh_gate = load_json(MESH_GATE)
    op = load_op0057()

    reports = mrf_reports(summary)
    continuation_reports = mrf_reports(continuation)
    final = coeffs(reports)
    continuation_final = coeffs(continuation_reports)
    sample_rows = collect_monitor_rows(summary, 0, "initial")
    continuation_rows = collect_monitor_rows(
        continuation,
        int(summary.get("iterations") or 0),
        "restart",
    )
    all_sample_rows = sample_rows + continuation_rows

    op_kt = as_float(op.get("KT"))
    op_kq = as_float(op.get("KQ"))
    op_eta = as_float(op.get("EFFY"))
    final_kt = as_float(final.get("absKTFromFx"))
    final_kq = as_float(final.get("absKQFromMx"))
    final_eta = as_float(final.get("absEta0"))
    continuation_kt = as_float(continuation_final.get("absKTFromFx"))
    continuation_kq = as_float(continuation_final.get("absKQFromMx"))
    continuation_eta = as_float(continuation_final.get("absEta0"))
    first_kq = sample_rows[0]["absKQ"] if sample_rows else None
    initial_prev_kq = sample_rows[-2]["absKQ"] if len(sample_rows) >= 2 else None
    final_cumulative_row = all_sample_rows[-1] if all_sample_rows else {}
    previous_cumulative_row = all_sample_rows[-2] if len(all_sample_rows) >= 2 else {}
    final_mass = as_float(reports.get("massFlowImbalancePctOfInlet"))
    continuation_mass = as_float(continuation_reports.get("massFlowImbalancePctOfInlet"))
    loading = continuation_reports.get("loadingHealth") or {}
    side_audit = side_pressure_band(continuation_reports)
    boundary = summary.get("boundaryZoneMap") or {}

    rows = [
        {
            "check": "mrf_execution",
            "status": "pass",
            "finding": "The full-360 mesh can be read, set up as a full-domain MRF case, iterated, and saved on the CFD host.",
            "evidence": compact_json(
                {
                    "run": MRF_RUN,
                    "success": summary.get("success"),
                    "sourceMode": summary.get("sourceMode"),
                    "iterations": summary.get("iterations"),
                    "processorCount": summary.get("processorCount"),
                    "durationSec": run_summary.get("DurationSec"),
                    "caseExists": (ROOT / MRF_RUN / "op_0057_mrf_smoke.cas.h5").exists(),
                    "dataExists": (ROOT / MRF_RUN / "op_0057_mrf_smoke.dat.h5").exists(),
                }
            ),
            "nextAction": "Keep the saved case/data as the full-360 MRF restart point.",
        },
        {
            "check": "mrf_continuation_execution",
            "status": "pass",
            "finding": "The saved full-360 MRF case/data restarts cleanly and can continue on the same 6-core setup.",
            "evidence": compact_json(
                {
                    "run": MRF_CONTINUATION_RUN,
                    "success": continuation.get("success"),
                    "sourceMode": continuation.get("sourceMode"),
                    "restartIterations": continuation.get("iterations"),
                    "cumulativeIteration": final_cumulative_row.get("cumulativeIteration"),
                    "durationSec": continuation_run_summary.get("DurationSec"),
                    "caseExists": (ROOT / MRF_CONTINUATION_RUN / "op_0057_mrf_smoke.cas.h5").exists(),
                    "dataExists": (ROOT / MRF_CONTINUATION_RUN / "op_0057_mrf_smoke.dat.h5").exists(),
                }
            ),
            "nextAction": "Use this continuation as evidence that the issue is setup/physics behavior, not a one-run startup failure.",
        },
        {
            "check": "boundary_mapping",
            "status": "review",
            "finding": "The full-domain selector found inlet, outlet, farfield, and a stationary/rotating interface pair, but Fluent preserved the propeller cutout as one combined rotating-wall zone.",
            "evidence": compact_json(
                {
                    "domainTopology": boundary.get("domainTopology"),
                    "inlet": boundary.get("inlet"),
                    "outlet": boundary.get("outlet"),
                    "farfield": boundary.get("farfield"),
                    "stationaryInterface": boundary.get("stationaryInterface"),
                    "rotatingInterface": boundary.get("rotatingInterface"),
                    "propWalls": boundary.get("propWalls"),
                    "selectionEvidence": boundary.get("selectionEvidence"),
                }
            ),
            "nextAction": "For later diagnostics, split/preserve blade-side labels in full-360 geometry or rely on geometric side classification.",
        },
        {
            "check": "mass_conservation",
            "status": "pass",
            "finding": "The restart continuation has acceptable gross mass balance for a setup smoke.",
            "evidence": compact_json(
                {
                    "initialMassFlowImbalancePctOfInlet": final_mass,
                    "restartMassFlowInlet": continuation_reports.get("massFlowInlet"),
                    "restartMassFlowOutlet": continuation_reports.get("massFlowOutlet"),
                    "restartMassFlowImbalancePctOfInlet": continuation_mass,
                }
            ),
            "nextAction": "Use force scale and monitor behavior, not gross mass balance, as the active blockers.",
        },
        {
            "check": "force_scale",
            "status": "fail",
            "finding": "The full-360 MRF loading remains far above the OpenProp design point after restart continuation.",
            "evidence": compact_json(
                {
                    "openPropKT": op_kt,
                    "openPropKQ": op_kq,
                    "openPropEta": op_eta,
                    "initialAbsKT": final_kt,
                    "initialAbsKQ": final_kq,
                    "initialAbsEta": final_eta,
                    "restartAbsKT": continuation_kt,
                    "restartAbsKQ": continuation_kq,
                    "restartAbsEta": continuation_eta,
                    "initialKTOverOpenProp": final_kt / op_kt if op_kt else None,
                    "initialKQOverOpenProp": final_kq / op_kq if op_kq else None,
                    "restartKTOverOpenProp": continuation_kt / op_kt if op_kt else None,
                    "restartKQOverOpenProp": continuation_kq / op_kq if op_kq else None,
                }
            ),
            "nextAction": "Do not use this case for ranking; test a setup variant or geometry/label repair rather than extending blindly.",
        },
        {
            "check": "monitor_convergence",
            "status": "fail",
            "finding": "The full-360 MRF monitor is not acceptable for a design baseline; it climbs through the first run, overshoots on restart, then remains far above OpenProp.",
            "evidence": compact_json(
                {
                    "firstSampleAbsKQ": first_kq,
                    "initialFinalAbsKQ": final_kq,
                    "restartFinalAbsKQ": continuation_kq,
                    "initialFinalVsPreviousAbsKQDeltaPct": pct_delta(final_kq, initial_prev_kq),
                    "restartFinalVsPreviousSampleAbsKQDeltaPct": pct_delta(
                        final_cumulative_row.get("absKQ"),
                        previous_cumulative_row.get("absKQ"),
                    ),
                    "restartFinalVsInitialFinalAbsKQDeltaPct": pct_delta(continuation_kq, final_kq),
                    "monitorRows": all_sample_rows,
                }
            ),
            "nextAction": "Stop blind MRF continuation and test a controlled setup/geometry variant.",
        },
        {
            "check": "wall_diagnostics",
            "status": "review",
            "finding": "Wall-speed and y+ diagnostics are available, but the wall-pressure lobe remains large and is measured on a combined full-prop wall zone.",
            "evidence": compact_json(
                {
                    "areaWeightedYPlus": as_float(((loading.get("yPlus") or {}).get("areaWeightedMean"))),
                    "p95YPlus": as_float(((loading.get("yPlus") or {}).get("p95"))),
                    "pressureRangePa": loading.get("pressureRangePa"),
                    "wallSpeedCheck": ((continuation_reports.get("wallFieldDiagnostics") or {}).get("wallSpeedCheck") or {}),
                    "preferredBandPressureDeltaPa": side_audit.get("highMinusLowPressureAreaWeightedMeanPa"),
                    "preferredBandPressureMomentXNm": side_audit.get("classifiedPressureMomentXNm"),
                }
            ),
            "nextAction": "After setup behavior improves, rerun a dedicated wall-lobe probe on the full-360 case.",
        },
        {
            "check": "industry_standard_gate",
            "status": "fail",
            "finding": "The full-360 route passes the mesh and execution smoke gates, but fails the industry-standard CFD readiness gate for design exploration.",
            "evidence": compact_json(
                {
                    "meshGatePass": (mesh_gate.get("diagnostics") or {}).get("full360MeshGateAuditPass"),
                    "solverRuns": True,
                    "massBalanceAcceptable": continuation_mass is not None and continuation_mass < 0.01,
                    "forceScaleAccepted": False,
                    "monitorConvergenceAccepted": False,
                    "readyForDoeRso": False,
                }
            ),
            "nextAction": "Run a full-360 setup variant or geometry/label repair; do not start DOE/RSO.",
        },
    ]

    diagnostics = {
        "full360MrfSmokeAuditPass": True,
        "full360MrfRun": MRF_RUN,
        "full360MrfContinuationRun": MRF_CONTINUATION_RUN,
        "executionPassed": True,
        "massBalancePassed": final_mass is not None and final_mass < 0.01,
        "continuationMassBalancePassed": continuation_mass is not None and continuation_mass < 0.01,
        "forceScaleAccepted": False,
        "monitorConvergenceAccepted": False,
        "readyForDoeRso": False,
        "openPropKT": op_kt,
        "openPropKQ": op_kq,
        "initialAbsKT": final_kt,
        "initialAbsKQ": final_kq,
        "continuationAbsKT": continuation_kt,
        "continuationAbsKQ": continuation_kq,
        "initialKTOverOpenProp": final_kt / op_kt if op_kt else None,
        "initialKQOverOpenProp": final_kq / op_kq if op_kq else None,
        "continuationKTOverOpenProp": continuation_kt / op_kt if op_kt else None,
        "continuationKQOverOpenProp": continuation_kq / op_kq if op_kq else None,
        "initialFinalVsPreviousAbsKQDeltaPct": pct_delta(final_kq, initial_prev_kq),
        "continuationFinalVsPreviousSampleAbsKQDeltaPct": pct_delta(
            final_cumulative_row.get("absKQ"),
            previous_cumulative_row.get("absKQ"),
        ),
        "continuationFinalVsInitialFinalAbsKQDeltaPct": pct_delta(continuation_kq, final_kq),
        "recommendedNextStep": "full360_setup_variant_or_geometry_label_repair",
    }

    result = {
        "status": "pass",
        "summary": "Full-360 MRF smoke and restart executed, but force scale and convergence are not acceptable for DOE/RSO.",
        "diagnostics": diagnostics,
        "rows": rows,
    }

    json_path = ROOT / "plans/OPENPROP_OP0057_FULL360_MRF_SMOKE_AUDIT_20260527.json"
    csv_path = ROOT / "plans/OPENPROP_OP0057_FULL360_MRF_SMOKE_AUDIT_20260527.csv"
    monitor_path = ROOT / "plans/OPENPROP_OP0057_FULL360_MRF_SMOKE_MONITOR_20260527.csv"
    md_path = ROOT / "plans/OPENPROP_OP0057_FULL360_MRF_SMOKE_AUDIT_20260527.md"
    json_path.write_text(json.dumps(result, indent=2), encoding="ascii")
    write_csv(csv_path.relative_to(ROOT), rows)
    write_csv(monitor_path.relative_to(ROOT), all_sample_rows)
    md_lines = [
        "# OpenProp OP0057 Full-360 MRF Smoke Audit",
        "",
        "## Decision",
        "",
        "The full-360 STEP route now runs in Fluent MRF, restarts from saved case/data, and keeps good gross mass balance. It is still not design-ready: force scale is far above OpenProp and the monitor history is not converged enough for DOE/RSO.",
        "",
        "## Key Numbers",
        "",
        f"- Initial MRF run: `{MRF_RUN}`",
        f"- Continuation run: `{MRF_CONTINUATION_RUN}`",
        f"- Restart final cumulative iteration: `{final_cumulative_row.get('cumulativeIteration')}`",
        f"- Restart final mass imbalance: `{continuation_mass:.6g}%` of inlet",
        f"- Initial absKT: `{final_kt:.6g}` vs OpenProp `{op_kt:.6g}`",
        f"- Initial absKQ: `{final_kq:.6g}` vs OpenProp `{op_kq:.6g}`",
        f"- Restart absKT: `{continuation_kt:.6g}`",
        f"- Restart absKQ: `{continuation_kq:.6g}`",
        f"- Initial KQ ratio: `{diagnostics['initialKQOverOpenProp']:.3f}x`",
        f"- Restart KQ ratio: `{diagnostics['continuationKQOverOpenProp']:.3f}x`",
        f"- Restart final vs previous sample absKQ delta: `{diagnostics['continuationFinalVsPreviousSampleAbsKQDeltaPct']:.3f}%`",
        "",
        "## Checks",
        "",
    ]
    for row in rows:
        md_lines.extend(
            [
                f"### {row['check']} - {row['status']}",
                "",
                row["finding"],
                "",
                f"Next action: {row['nextAction']}",
                "",
            ]
        )
    md_path.write_text("\n".join(md_lines), encoding="ascii")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
