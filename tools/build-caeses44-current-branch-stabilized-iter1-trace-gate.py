import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_STABILIZED_ITER1_TRACE_GATE_20260604"

MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"
ZERO_CASE_REMOTE = (
    r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
    r"\caeses44_current_branch_zero_initialized_case_data_20260604_001"
    r"\op_0057_mrf_smoke.cas.h5"
)

FULL_OMEGA = 159.174027781883
LOW_OMEGA = FULL_OMEGA * 0.10
DIAMETER_M = 0.381
INLET_MS = 12.96416
LOW_ADVANCE_RATIO = INLET_MS / ((LOW_OMEGA / (2.0 * 3.141592653589793)) * DIAMETER_M)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest(pattern):
    candidates = sorted(MRF_ROOT.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def ps_escape(value):
    return str(value).replace("'", "''")


def force_coefficients(summary):
    return summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}


def compact(summary):
    coeffs = force_coefficients(summary)
    reports = summary.get("reports") or {}
    return {
        "success": summary.get("success") is True,
        "summaryPath": "",
        "iterations": int(summary.get("iterations") or 0),
        "pressureVelocityCouplingRequest": summary.get("pressureVelocityCouplingRequest"),
        "pressureVelocityCouplingApplied": (
            ((summary.get("setupState") or {}).get("solutionMethods") or {})
            .get("p_v_coupling", {})
            .get("flow_scheme")
        ),
        "implicitBodyforceTreatmentApplied": (
            ((summary.get("setupState") or {}).get("solutionMethods") or {})
            .get("expert", {})
            .get("implicit_bodyforce_treatment")
        ),
        "outletBackflowDirectionMethod": summary.get("outletBackflowDirectionMethod"),
        "omegaRadS": as_float(summary.get("omegaRadS")),
        "inletVelocityMS": as_float(summary.get("inletVelocityMS")),
        "expectedDirectionKT": as_float(coeffs.get("expectedDirectionKT")),
        "absKQFromMx": as_float(coeffs.get("absKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "thrustAlongExpectedDirectionN": as_float(coeffs.get("thrustAlongExpectedDirectionN")),
        "momentXNm": as_float(coeffs.get("momentXNm")),
        "massFlowImbalancePctOfInlet": as_float(reports.get("massFlowImbalancePctOfInlet")),
        "caseDataPath": summary.get("caseDataPath"),
    }


def nonphysical(row):
    return bool(
        (row.get("expectedDirectionKT") is not None and abs(row["expectedDirectionKT"]) > 1.0)
        or (row.get("absEta0") is not None and row["absEta0"] > 1.0)
        or (
            row.get("massFlowImbalancePctOfInlet") is not None
            and row["massFlowImbalancePctOfInlet"] > 5.0
        )
    )


def build_low_omega_command(mesh_preflight):
    element_count = (
        mesh_preflight.get("meshElementCount")
        or ((mesh_preflight.get("meshTranscriptMetrics") or {}).get("cellCount"))
        or 6944356
    )
    mesh_remote_path = (
        mesh_preflight.get("meshVolumeMeshPath")
        or mesh_preflight.get("meshRemotePath")
        or mesh_preflight.get("remoteMeshPath")
    )
    if not mesh_remote_path:
        mesh_remote_path = (
            r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke"
            r"\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001"
            r"\op_0057_volume_mesh.msh.h5"
        )
    return (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mesh_remote_path)}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        f"-OmegaRadS {LOW_OMEGA:.12g} "
        f"-AdvanceRatio {LOW_ADVANCE_RATIO:.12g} "
        "-InletVelocityMS '12.96416' "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 1 "
        "-ChunkIterations 1 "
        "-PressureVelocityCoupling coupled "
        "-PressureScheme presto "
        "-MomentumScheme first-order-upwind "
        "-TurbulenceScheme first-order-upwind "
        "-ImplicitBodyforceTreatment enable "
        "-OutletBackflowDirectionMethod normal-to-boundary "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {int(element_count)} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-SkipPropWallZoneReports "
        "-SkipCaseDataWrite "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 3600 "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        "-RunId caeses44_current_branch_lowomega010_ibf_iter001_wallonly_meshfresh_20260604_001 "
        "-PassThru"
    )


def main():
    summary_path = latest(
        "caeses44_current_branch_stabilized_simple_ibf_iter001_*/openprop_pyfluent_mrf_summary.json"
    )
    summary = read_json(summary_path)
    mesh = read_json(MESH_PREFLIGHT)
    trace = compact(summary)
    trace["summaryPath"] = str(summary_path or "")
    trace_bad = nonphysical(trace)
    controls_applied = (
        trace.get("pressureVelocityCouplingApplied") == "SIMPLE"
        and trace.get("implicitBodyforceTreatmentApplied") is True
    )
    next_command = build_low_omega_command(mesh)

    if trace_bad and controls_applied:
        status = "CURRENT_BRANCH_STABILIZED_ITER1_TRACE_REJECTED_FULL_OMEGA_STILL_BLOWS_UP"
        next_gate = "low_omega_bodyforce_isolation_trace"
        decision = (
            "The conservative SIMPLE/implicit-body-force trace applied correctly but full omega is still "
            "nonphysical after one iteration. Next isolate MRF body-force magnitude with a 10% omega, one-iteration "
            "trace from the current mesh at the same 29 mph inlet; do not run convergence."
        )
    elif not controls_applied:
        status = "CURRENT_BRANCH_STABILIZED_ITER1_TRACE_BLOCKED_CONTROLS_NOT_APPLIED"
        next_gate = "repair_stabilization_control_application"
        next_command = "Repair the runner control application before any more Fluent iterations."
        decision = "The stabilization trace cannot be interpreted because the requested controls were not applied."
    elif not trace_bad:
        status = "CURRENT_BRANCH_STABILIZED_ITER1_TRACE_PASS_READY_FOR_SHORT_STABILIZED_GROWTH"
        next_gate = "short_stabilized_growth_trace"
        next_command = "Run a short 5-iteration stabilized growth trace and pressure probe before any longer run."
        decision = "The conservative one-iteration trace is physically plausible enough for a short bounded growth trace."
    else:
        status = "CURRENT_BRANCH_STABILIZED_ITER1_TRACE_MISSING_OR_REVIEW"
        next_gate = "run_stabilized_one_iteration_trace"
        decision = "The stabilized one-iteration trace evidence is missing or inconclusive."

    rows = [
        {
            "rowType": "trace",
            "name": "stabilized_full_omega_iter1",
            "status": "blocked" if trace_bad else "pass",
            "value": (
                f"KT={fmt(trace.get('expectedDirectionKT'))}, KQ={fmt(trace.get('absKQFromMx'))}, "
                f"eta={fmt(trace.get('absEta0'))}, massImbalance={fmt(trace.get('massFlowImbalancePctOfInlet'))}"
            ),
            "limit": "KT <= 1, eta <= 1, mass imbalance <= 5%",
            "note": "One iteration only; this is a diagnostic setup screen, not a converged result.",
        },
        {
            "rowType": "controls",
            "name": "stabilization_controls_applied",
            "status": "pass" if controls_applied else "blocked",
            "value": (
                f"pvc={trace.get('pressureVelocityCouplingApplied')}, "
                f"ibf={trace.get('implicitBodyforceTreatmentApplied')}, "
                f"backflow={trace.get('outletBackflowDirectionMethod')}"
            ),
            "limit": "SIMPLE and implicit body-force applied",
            "note": "This rejects pressure-velocity coupling alone as the fix.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "one iteration only",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-04",
        "trace": trace,
        "traceNonphysical": trace_bad,
        "controlsApplied": controls_applied,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": rows,
        "industryDecision": (
            "After a conservative full-omega one-iteration rejection, isolate source-term magnitude with an "
            "omega ramp before changing geometry, running second order, or starting DOE/RSO."
        ),
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Stabilized Iteration-1 Trace Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        f"- Trace summary: `{trace['summaryPath']}`",
        f"- Controls: pressure-velocity coupling `{trace.get('pressureVelocityCouplingApplied')}`, implicit body-force `{trace.get('implicitBodyforceTreatmentApplied')}`",
        f"- Iteration 1: KT `{fmt(trace.get('expectedDirectionKT'))}`, KQ `{fmt(trace.get('absKQFromMx'))}`, eta `{fmt(trace.get('absEta0'))}`, mass imbalance `{fmt(trace.get('massFlowImbalancePctOfInlet'))}%`",
        "",
        "## Next Gate",
        "",
        f"`{next_gate}`",
        "",
        "```powershell",
        next_command,
        "```",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
