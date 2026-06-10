import argparse
import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531"

FIRST_CFD_CARD = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
STATUS_LATEST = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"
OUTLET_DOMAIN_DIAGNOSTIC = ROOT / "tools" / "build-caeses44-current-branch-outlet-domain-diagnostic.py"
OUTLET_DOMAIN_DIAGNOSTIC_REPORT = PLANS / "CAESES44_CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_20260531.json"
FIELD_AUDIT_GATE = PLANS / "CAESES44_CURRENT_BRANCH_FIELD_AUDIT_GATE_20260601.json"
GEOMETRY_KINEMATICS_AUDIT = PLANS / "CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.json"
SOURCE_SECTION_AUDIT = PLANS / "CAESES44_CURRENT_BRANCH_SOURCE_SECTION_AUDIT_20260603.json"
BLADE_PRESSURE_DIAGNOSTIC = PLANS / "CAESES44_CURRENT_BRANCH_BLADE_SECTION_PRESSURE_FIELD_DIAGNOSTIC_20260603.json"
PRESSURE_REFERENCE_PROBE_GATE = PLANS / "CAESES44_CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_GATE_20260604.json"
BOUNDARY_CONDITION_AUDIT_GATE = PLANS / "CAESES44_CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_GATE_20260604.json"
INITIALIZED_PRESSURE_FIELD_AUDIT_GATE = PLANS / "CAESES44_CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_AUDIT_GATE_20260604.json"
FIRST_ORDER_GROWTH_TRACE_GATE = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_GATE_20260604.json"
SOLVER_STABILIZATION_SETUP_GATE = PLANS / "CAESES44_CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_GATE_20260604.json"
STABILIZED_ITER1_TRACE_GATE = PLANS / "CAESES44_CURRENT_BRANCH_STABILIZED_ITER1_TRACE_GATE_20260604.json"
LOWOMEGA_ISOLATION_GATE = PLANS / "CAESES44_CURRENT_BRANCH_LOWOMEGA_ISOLATION_GATE_20260604.json"
LOWOMEGA_INVENTORY_GATE = PLANS / "CAESES44_CURRENT_BRANCH_LOWOMEGA_INVENTORY_GATE_20260604.json"
LOWOMEGA_GROWTH_GATE = PLANS / "CAESES44_CURRENT_BRANCH_LOWOMEGA_GROWTH_GATE_20260604.json"
OMEGA_RAMP_GATE = PLANS / "CAESES44_CURRENT_BRANCH_OMEGA_RAMP_GATE_20260604.json"
SOURCE_INITIALIZER_AUDIT_GATE = PLANS / "CAESES44_CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_GATE_20260604.json"
WALL_NATIVE_LOAD_INVENTORY_GATE = PLANS / "CAESES44_CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_GATE_20260604.json"
SHADOWPAIR_INTERIOR_TRACE_GATE = PLANS / "CAESES44_CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_GATE_20260604.json"
PRESSURE_DOMAIN_INTERFACE_NUMERICS_GATE = PLANS / "CAESES44_CURRENT_BRANCH_PRESSURE_DOMAIN_INTERFACE_NUMERICS_GATE_20260604.json"
CASE_DATA_PRESSURE_SOURCE_AUDIT_GATE = PLANS / "CAESES44_CURRENT_BRANCH_CASE_DATA_PRESSURE_SOURCE_AUDIT_GATE_20260604.json"
FARFIELD_PRESSURE_RELIEF_AB_GATE = PLANS / "CAESES44_CURRENT_BRANCH_FARFIELD_PRESSURE_RELIEF_AB_GATE_20260604.json"
CONFORMAL_INTERFACE_AUDIT_GATE = PLANS / "CAESES44_CURRENT_BRANCH_CONFORMAL_INTERFACE_AUDIT_GATE_20260604.json"

DEFAULT_RUN_ID = "caeses44_current_branch_installed_mrf_init_selector_patch_20260531_001"
DEFAULT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / DEFAULT_RUN_ID
    / "openprop_pyfluent_mrf_summary.json"
)
DIAGNOSTIC_RUN_ID = "caeses44_current_branch_installed_mrf_revflow_diagnostic_selector_patch_20260531_001"
DIAGNOSTIC_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / DIAGNOSTIC_RUN_ID
    / "openprop_pyfluent_mrf_summary.json"
)
FLIPPED_DIRECTION_INITIALIZER_RUN_ID = (
    "caeses44_current_branch_large_domain_flipped_direction_mrf_init100_fastreports_20260602_001"
)
FLIPPED_DIRECTION_INITIALIZER_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / FLIPPED_DIRECTION_INITIALIZER_RUN_ID
    / "openprop_pyfluent_mrf_summary.json"
)
CORRECTED_FLOW_FIELD_AUDIT_RUN_ID = (
    "caeses44_current_branch_large_domain_flipped_direction_field_audit_from_init100_fastreports_20260602_001"
)
CORRECTED_FLOW_FIELD_AUDIT_CASE_REMOTE = (
    r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
    rf"\{FLIPPED_DIRECTION_INITIALIZER_RUN_ID}"
    r"\op_0057_mrf_smoke.cas.h5"
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def artifact_mtime(path):
    return path.stat().st_mtime if path.exists() else 0.0


def run_id_from_command(command):
    match = re.search(r"(?:^|\s)-RunId\s+([^\s]+)", str(command or ""))
    return match.group(1).strip("'\"") if match else ""


def summary_from_run_id(run_id):
    if not run_id:
        return None
    return ROOT / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_summary.json"


def latest_mrf_summary(patterns):
    candidates = []
    for pattern in patterns:
        candidates.extend(MRF_ROOT.glob(pattern))
    candidates = [item for item in candidates if item.exists()]
    return max(candidates, key=lambda item: item.stat().st_mtime) if candidates else None


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def as_float(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def ps_escape(value):
    return str(value).replace("'", "''")


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def read_run_text(summary_path, summary):
    text_parts = []
    run_dir = summary_path.parent
    stdout_path = run_dir / "openprop_pyfluent_mrf.stdout.txt"
    if stdout_path.exists():
        text_parts.append(stdout_path.read_text(encoding="utf-8", errors="replace"))
    for transcript_path in sorted(run_dir.glob("fluent-*.trn")):
        text_parts.append(transcript_path.read_text(encoding="utf-8", errors="replace"))
    transcript = summary.get("transcripts") or {}
    if isinstance(transcript, dict):
        if transcript.get("textTail"):
            text_parts.append(str(transcript.get("textTail")))
    elif isinstance(transcript, list):
        for item in transcript:
            if isinstance(item, dict) and item.get("textTail"):
                text_parts.append(str(item.get("textTail")))
    return "\n".join(text_parts)


def reverse_flow_stats(text):
    pattern = re.compile(
        r"Reversed flow on\s+(\d+)\s+faces\s+\(([-+0-9.]+)% area\)\s+of\s+([^\r\n.]+)",
        re.IGNORECASE,
    )
    matches = pattern.findall(text or "")
    percents = [float(match[1]) for match in matches]
    return {
        "count": len(matches),
        "maxPercent": max(percents) if percents else 0.0,
        "last": matches[-1] if matches else None,
    }


def limiter_stats(text):
    turb = re.findall(r"turbulent viscosity limited.*?in\s+(\d+)\s+cells", text or "", re.IGNORECASE)
    return {
        "turbulentViscosityLimiterCount": len(turb),
        "maxTurbulentViscosityLimitedCells": max((int(item) for item in turb), default=0),
    }


def build_diagnostic_command(first_cfd, mesh_preflight):
    mesh_path = (
        first_cfd.get("meshVolumeMeshPath")
        or mesh_preflight.get("meshVolumeMeshPath")
        or "<accepted_installed_mesh.msh.h5>"
    )
    element_count = first_cfd.get("meshElementCount")
    if element_count in (None, ""):
        transcript_metrics = mesh_preflight.get("meshTranscriptMetrics") or {}
        element_count = transcript_metrics.get("cellCount", 633923)
    preflight_path = str(MESH_PREFLIGHT)
    init_run_id = run_id_from_command(first_cfd.get("mrfInitializerCommandTemplate"))
    diagnostic_run_id = (
        init_run_id.replace("mrf_init", "mrf_revflow_diagnostic")
        if init_run_id
        else DIAGNOSTIC_RUN_ID
    )
    return (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mesh_path)}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-DomainTopology full "
        "-AxialFlowDirection plus-x-to-minus-x "
        "-Iterations 50 "
        "-MomentumScheme first-order-upwind "
        "-PressureScheme presto "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {int(element_count)} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-TimeoutSec 5400 "
        f"-InstalledGearcasePreflightJson '{ps_escape(preflight_path)}' "
        f"-RunId {diagnostic_run_id} "
        "-PassThru"
    )


def build_corrected_flow_field_audit_command():
    return (
        f"{MRF_WRAPPER} "
        f"-CaseDataRemotePath '{ps_escape(CORRECTED_FLOW_FIELD_AUDIT_CASE_REMOTE)}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-DomainTopology full "
        "-AxialFlowDirection plus-x-to-minus-x "
        "-Iterations 0 "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        "-ElementCount 7041627 "
        "-MaxProcessorCount 12 "
        "-PressureScheme presto "
        "-MomentumScheme first-order-upwind "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        f"-RunId {CORRECTED_FLOW_FIELD_AUDIT_RUN_ID} "
        "-SkipSurfaceMomentDecomposition "
        "-SkipCaseDataWrite "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 7200 "
        "-PassThru"
    )


def surface_area(summary, names):
    metrics = summary.get("surfaceMetricsAfterHubWallSplit") or summary.get("surfaceMetrics") or {}
    total = 0.0
    for name in names or []:
        row = metrics.get(name) or {}
        try:
            total += float(row.get("area") or 0.0)
        except (TypeError, ValueError):
            pass
    return total


def coefficient_pack(summary, summary_path):
    coeffs = summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}
    reports = summary.get("reports") or {}
    text = read_run_text(summary_path, summary)
    reverse_flow = reverse_flow_stats(text)
    limiter = limiter_stats(text)
    boundary = summary.get("boundaryZoneMap") or {}
    prop_area = surface_area(summary, boundary.get("propWalls") or [])
    gearcase_area = surface_area(summary, boundary.get("gearcaseWalls") or [])
    disk_area = None
    diameter = as_float(summary.get("diameterM"))
    if diameter:
        disk_area = 3.141592653589793 * (0.5 * diameter) ** 2
    expected_kt = as_float(coeffs.get("expectedDirectionKT"))
    abs_kq = as_float(coeffs.get("absKQFromMx"))
    abs_eta = as_float(coeffs.get("absEta0"))
    mass_imbalance_pct = as_float(reports.get("massFlowImbalancePctOfInlet"))
    coefficient_reasonable = (
        expected_kt is not None
        and abs_kq is not None
        and abs_eta is not None
        and -1.0 <= expected_kt <= 1.0
        and 0.0 < abs_kq <= 0.5
        and 0.0 < abs_eta <= 1.0
    )
    return {
        "path": str(summary_path),
        "exists": summary_path.exists(),
        "success": summary.get("success") is True,
        "iterations": int(summary.get("iterations") or 0),
        "axialFlowDirection": summary.get("axialFlowDirection"),
        "expectedDirectionKT": expected_kt,
        "absKQFromMx": abs_kq,
        "absEta0": abs_eta,
        "massFlowImbalancePctOfInlet": mass_imbalance_pct,
        "reverseFlow": reverse_flow,
        "limiterWarnings": limiter,
        "propWallCount": len(boundary.get("propWalls") or []),
        "propWallAreaM2": prop_area,
        "gearcaseWallAreaM2": gearcase_area,
        "propWallAreaToDiskArea": (prop_area / disk_area) if disk_area else None,
        "coefficientReasonable": coefficient_reasonable,
        "massBalanceOk": mass_imbalance_pct is not None and mass_imbalance_pct <= 1.0,
        "outletReverseOk": reverse_flow["maxPercent"] <= 5.0,
        "limiterOk": limiter["maxTurbulentViscosityLimitedCells"] <= 1000,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", default="")
    parser.add_argument("--diagnostic-summary", default="")
    args = parser.parse_args()

    first_cfd = read_json(FIRST_CFD_CARD)
    mesh_preflight = read_json(MESH_PREFLIGHT)
    latest = read_json(STATUS_LATEST)
    outlet_diagnostic = read_json(OUTLET_DOMAIN_DIAGNOSTIC_REPORT)
    field_audit_gate = read_json(FIELD_AUDIT_GATE)
    geometry_kinematics_audit = read_json(GEOMETRY_KINEMATICS_AUDIT)
    source_section_audit = read_json(SOURCE_SECTION_AUDIT)
    blade_pressure_diagnostic = read_json(BLADE_PRESSURE_DIAGNOSTIC)
    pressure_reference_probe_gate = read_json(PRESSURE_REFERENCE_PROBE_GATE)
    boundary_condition_audit_gate = read_json(BOUNDARY_CONDITION_AUDIT_GATE)
    initialized_pressure_field_audit_gate = read_json(INITIALIZED_PRESSURE_FIELD_AUDIT_GATE)
    first_order_growth_trace_gate = read_json(FIRST_ORDER_GROWTH_TRACE_GATE)
    solver_stabilization_setup_gate = read_json(SOLVER_STABILIZATION_SETUP_GATE)
    stabilized_iter1_trace_gate = read_json(STABILIZED_ITER1_TRACE_GATE)
    lowomega_isolation_gate = read_json(LOWOMEGA_ISOLATION_GATE)
    lowomega_inventory_gate = read_json(LOWOMEGA_INVENTORY_GATE)
    lowomega_growth_gate = read_json(LOWOMEGA_GROWTH_GATE)
    omega_ramp_gate = read_json(OMEGA_RAMP_GATE)
    source_initializer_audit_gate = read_json(SOURCE_INITIALIZER_AUDIT_GATE)
    wall_native_load_inventory_gate = read_json(WALL_NATIVE_LOAD_INVENTORY_GATE)
    shadowpair_interior_trace_gate = read_json(SHADOWPAIR_INTERIOR_TRACE_GATE)
    pressure_domain_interface_numerics_gate = read_json(PRESSURE_DOMAIN_INTERFACE_NUMERICS_GATE)
    case_data_pressure_source_audit_gate = read_json(CASE_DATA_PRESSURE_SOURCE_AUDIT_GATE)
    farfield_pressure_relief_ab_gate = read_json(FARFIELD_PRESSURE_RELIEF_AB_GATE)
    conformal_interface_audit_gate = read_json(CONFORMAL_INTERFACE_AUDIT_GATE)
    command_run_summary = summary_from_run_id(run_id_from_command(first_cfd.get("mrfInitializerCommandTemplate")))
    latest_current_initializer_summary = latest_mrf_summary(
        [
            "caeses44_current_branch_installed_mrf_init_fluidonly_*/openprop_pyfluent_mrf_summary.json",
            "caeses44_current_branch_installed_mrf_init_caeses44_current_branch_large_domain_mesh_bl_*/openprop_pyfluent_mrf_summary.json",
        ]
    )
    field_audit_command_summary = summary_from_run_id(run_id_from_command(field_audit_gate.get("nextCommand")))
    field_audit_next_already_run = bool(field_audit_command_summary and field_audit_command_summary.exists())
    summary_path = Path(args.summary) if args.summary else latest_current_initializer_summary or command_run_summary or DEFAULT_SUMMARY
    summary = read_json(summary_path)
    if args.diagnostic_summary:
        diagnostic_summary_path = Path(args.diagnostic_summary)
    elif FLIPPED_DIRECTION_INITIALIZER_SUMMARY.exists():
        diagnostic_summary_path = FLIPPED_DIRECTION_INITIALIZER_SUMMARY
    elif DIAGNOSTIC_SUMMARY.exists() and summary_path.exists() and DIAGNOSTIC_SUMMARY.stat().st_mtime > summary_path.stat().st_mtime:
        diagnostic_summary_path = DIAGNOSTIC_SUMMARY
    else:
        diagnostic_summary_path = None
    diagnostic_summary = read_json(diagnostic_summary_path) if diagnostic_summary_path else {}
    coeffs = summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}
    reports = summary.get("reports") or {}
    load_health = reports.get("loadingHealth") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    text = read_run_text(summary_path, summary)
    reverse_flow = reverse_flow_stats(text)
    limiter = limiter_stats(text)
    initializer_pack = coefficient_pack(summary, summary_path)
    diagnostic_pack = (
        coefficient_pack(diagnostic_summary, diagnostic_summary_path)
        if diagnostic_summary_path and diagnostic_summary_path.exists()
        else None
    )

    expected_kt = as_float(coeffs.get("expectedDirectionKT"))
    abs_kq = as_float(coeffs.get("absKQFromMx"))
    abs_eta = as_float(coeffs.get("absEta0"))
    mass_imbalance_pct = as_float(reports.get("massFlowImbalancePctOfInlet"))
    gearcase_in_shaft = accounting.get("gearcaseIncludedInShaftTorque")
    success = summary.get("success") is True
    iterations = int(summary.get("iterations") or 0)
    case_data_exists = summary.get("caseDataExists") is True
    clean_reporting = gearcase_in_shaft is False and bool(accounting.get("propCoefficientSurfaces"))

    coefficient_reasonable = (
        expected_kt is not None
        and abs_kq is not None
        and abs_eta is not None
        and -1.0 <= expected_kt <= 1.0
        and 0.0 < abs_kq <= 0.5
        and 0.0 < abs_eta <= 1.0
    )
    mass_balance_ok = mass_imbalance_pct is not None and mass_imbalance_pct <= 1.0
    outlet_reverse_ok = reverse_flow["maxPercent"] <= 5.0
    limiter_ok = limiter["maxTurbulentViscosityLimitedCells"] <= 1000
    initializer_pass = (
        success
        and iterations >= 100
        and case_data_exists
        and clean_reporting
        and coefficient_reasonable
        and mass_balance_ok
        and outlet_reverse_ok
        and limiter_ok
    )
    if initializer_pass:
        status = "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_PASS"
        next_gate = "second_order_mrf_convergence"
        blocker = ""
    elif diagnostic_pack and not diagnostic_pack["coefficientReasonable"]:
        status = "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
        next_gate = "corrected_flow_case_data_field_audit"
        blocker = (
            "Both axial-flow directions produced physically impossible coefficients; the corrected-flow run wrote case/data, "
            "so the next diagnostic is a no-iteration field audit of that checkpoint before any additional convergence solve."
        )
    else:
        status = "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
        next_gate = "mrf_direction_boundary_diagnostic_after_selector_patch"
        blocker = (
            "Initializer produced physically impossible open-water coefficients and/or strong outlet backflow; "
            "do not continue to second-order from this checkpoint."
        )

    diagnostic_command = build_diagnostic_command(first_cfd, mesh_preflight)
    next_command = diagnostic_command
    if initializer_pass:
        next_command = first_cfd.get("mrfContinuationCommandTemplate", "")
    elif next_gate == "mrf_outlet_domain_diagnostic":
        next_command = str(OUTLET_DOMAIN_DIAGNOSTIC)
    elif next_gate == "corrected_flow_case_data_field_audit":
        next_command = build_corrected_flow_field_audit_command()
    if (
        not initializer_pass
        and field_audit_gate.get("status")
        in (
            "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_PRESSURE_DOMINATED_PROP_LOAD_TRUE_PASSAGE_REVIEW",
            "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_PRESSURE_LOAD_READY_FOR_NEGATIVE_OMEGA_SETUP_AUDIT",
            "CURRENT_BRANCH_FIELD_AUDIT_READY_FOR_NEGATIVE_OMEGA_INITIALIZER",
            "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_NEGATIVE_OMEGA_INITIALIZER_READY_FOR_REMAINING_SIGN_SETUP_AUDIT",
            "CURRENT_BRANCH_FIELD_AUDIT_READY_FOR_MINUS_FLOW_NEGATIVE_OMEGA_INITIALIZER",
            "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_SIGN_MATRIX_READY_FOR_FINAL_SIGN_FIELD_AUDIT",
            "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_SIGN_MATRIX_EXHAUSTED_READY_FOR_GEOMETRY_HANDEDNESS_AUDIT",
        )
        and field_audit_gate.get("nextGate")
        and field_audit_gate.get("nextCommand")
    ):
        next_gate = str(field_audit_gate["nextGate"])
        next_command = str(field_audit_gate["nextCommand"])
        if field_audit_gate.get("status") == "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_SIGN_MATRIX_EXHAUSTED_READY_FOR_GEOMETRY_HANDEDNESS_AUDIT":
            blocker = (
                "The final sign-matrix field audit is complete and all sign combinations remain physically implausible. "
                "Stop CFD solves and follow the field-audit geometry pitch/handedness/incidence gate before any additional convergence run."
            )
        else:
            blocker = (
                "The corrected-flow no-iteration field audit is complete. Its passage-plane sign is consistent, "
                "but the prop load remains pressure dominated with physically impossible coefficients; follow the field-audit "
                "next gate before any additional convergence solve."
            )
    if (
        not initializer_pass
        and next_gate != "corrected_flow_case_data_field_audit"
        and outlet_diagnostic.get("nextGate")
        and outlet_diagnostic.get("nextCommand")
        and outlet_diagnostic.get("status")
    ):
        next_gate = str(outlet_diagnostic["nextGate"])
        next_command = str(outlet_diagnostic["nextCommand"])
        blocker = (
            "Initializer remains blocked, and outlet/domain diagnostics already advanced past the flow-direction A/B. "
            "Follow the current outlet-domain next gate instead of rerunning a rejected diagnostic."
        )
    if (
        not initializer_pass
        and not field_audit_next_already_run
        and next_gate != "corrected_flow_case_data_field_audit"
        and field_audit_gate.get("nextGate")
        and field_audit_gate.get("nextCommand")
        and field_audit_gate.get("status")
    ):
        next_gate = str(field_audit_gate["nextGate"])
        next_command = str(field_audit_gate["nextCommand"])
        blocker = (
            "Initializer remains blocked, and the zero-iteration field audit produced a newer diagnostic gate. "
            "Follow the field-audit next gate before any additional CFD iterations."
        )
    if (
        not initializer_pass
        and blade_pressure_diagnostic.get("status")
        == "CURRENT_BRANCH_BLADE_SECTION_PRESSURE_FIELD_DIAGNOSTIC_BLOCKED_PRESSURE_DOMINATED_OUTLET_FIELD"
    ):
        next_gate = str(blade_pressure_diagnostic.get("nextGate") or "bounded_fluent_surface_pressure_reference_probe")
        next_command = str(
            blade_pressure_diagnostic.get("nextCommand")
            or "Run a bounded Fluent pressure/reference probe from the saved initializer case/data."
        )
        blocker = (
            "The bounded blade/pressure diagnostic confirms the prop-only blade surface is already physically impossible "
            "and the axial load is pressure dominated. Do not run more iterations; audit pressure reference, outlet/backflow, "
            "and per-surface pressure forces from the saved checkpoint."
        )
    if (
        not initializer_pass
        and str(pressure_reference_probe_gate.get("status") or "").startswith("CURRENT_BRANCH_PRESSURE_REFERENCE_PROBE_")
        and pressure_reference_probe_gate.get("nextGate")
        and pressure_reference_probe_gate.get("nextCommand")
    ):
        next_gate = str(pressure_reference_probe_gate["nextGate"])
        next_command = str(pressure_reference_probe_gate["nextCommand"])
        blocker = str(
            pressure_reference_probe_gate.get("decision")
            or "Pressure-reference probe produced newer evidence; follow its next gate before any additional CFD iterations."
        )
    if (
        not initializer_pass
        and str(boundary_condition_audit_gate.get("status") or "").startswith("CURRENT_BRANCH_BOUNDARY_CONDITION_AUDIT_")
        and boundary_condition_audit_gate.get("nextGate")
        and boundary_condition_audit_gate.get("nextCommand")
    ):
        next_gate = str(boundary_condition_audit_gate["nextGate"])
        next_command = str(boundary_condition_audit_gate["nextCommand"])
        blocker = str(
            boundary_condition_audit_gate.get("decision")
            or "Boundary-condition audit produced newer evidence; follow its next gate before any additional CFD iterations."
        )
    if (
        not initializer_pass
        and str(initialized_pressure_field_audit_gate.get("status") or "").startswith("CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_")
        and initialized_pressure_field_audit_gate.get("nextGate")
        and initialized_pressure_field_audit_gate.get("nextCommand")
    ):
        next_gate = str(initialized_pressure_field_audit_gate["nextGate"])
        next_command = str(initialized_pressure_field_audit_gate["nextCommand"])
        blocker = str(
            initialized_pressure_field_audit_gate.get("decision")
            or "Initialized pressure-field audit produced newer evidence; follow its next gate before any additional CFD iterations."
        )
    if (
        not initializer_pass
        and str(first_order_growth_trace_gate.get("status") or "").startswith("CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_")
        and first_order_growth_trace_gate.get("nextGate")
        and first_order_growth_trace_gate.get("nextCommand")
    ):
        next_gate = str(first_order_growth_trace_gate["nextGate"])
        next_command = str(first_order_growth_trace_gate["nextCommand"])
        blocker = str(
            first_order_growth_trace_gate.get("decision")
            or "First-order growth trace produced newer evidence; follow its next gate before any additional CFD iterations."
        )
    if (
        not initializer_pass
        and str(solver_stabilization_setup_gate.get("status") or "").startswith("CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_")
        and solver_stabilization_setup_gate.get("nextGate")
        and solver_stabilization_setup_gate.get("nextCommand")
    ):
        next_gate = str(solver_stabilization_setup_gate["nextGate"])
        next_command = str(solver_stabilization_setup_gate["nextCommand"])
        blocker = str(
            solver_stabilization_setup_gate.get("decision")
            or "Solver stabilization setup produced newer evidence; follow its next gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(stabilized_iter1_trace_gate.get("status") or "").startswith("CURRENT_BRANCH_STABILIZED_ITER1_TRACE_")
        and stabilized_iter1_trace_gate.get("nextGate")
        and stabilized_iter1_trace_gate.get("nextCommand")
    ):
        next_gate = str(stabilized_iter1_trace_gate["nextGate"])
        next_command = str(stabilized_iter1_trace_gate["nextCommand"])
        blocker = str(
            stabilized_iter1_trace_gate.get("decision")
            or "Stabilized one-iteration trace produced newer evidence; follow its next gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(lowomega_isolation_gate.get("status") or "").startswith("CURRENT_BRANCH_LOWOMEGA_ISOLATION_")
        and lowomega_isolation_gate.get("nextGate")
        and lowomega_isolation_gate.get("nextCommand")
    ):
        next_gate = str(lowomega_isolation_gate["nextGate"])
        next_command = str(lowomega_isolation_gate["nextCommand"])
        blocker = str(
            lowomega_isolation_gate.get("decision")
            or "Low-omega isolation produced newer evidence; follow its next gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(lowomega_inventory_gate.get("status") or "").startswith("CURRENT_BRANCH_LOWOMEGA_INVENTORY_")
        and lowomega_inventory_gate.get("nextGate")
        and lowomega_inventory_gate.get("nextCommand")
    ):
        next_gate = str(lowomega_inventory_gate["nextGate"])
        next_command = str(lowomega_inventory_gate["nextCommand"])
        blocker = str(
            lowomega_inventory_gate.get("decision")
            or "Low-omega inventory produced newer evidence; follow its next gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(lowomega_growth_gate.get("status") or "").startswith("CURRENT_BRANCH_LOWOMEGA_GROWTH_")
        and lowomega_growth_gate.get("nextGate")
        and lowomega_growth_gate.get("nextCommand")
    ):
        next_gate = str(lowomega_growth_gate["nextGate"])
        next_command = str(lowomega_growth_gate["nextCommand"])
        blocker = str(
            lowomega_growth_gate.get("decision")
            or "Low-omega growth trace produced newer evidence; follow its no-iteration probe gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(omega_ramp_gate.get("status") or "").startswith("CURRENT_BRANCH_OMEGA_RAMP_")
        and omega_ramp_gate.get("nextGate")
        and omega_ramp_gate.get("nextCommand")
    ):
        next_gate = str(omega_ramp_gate["nextGate"])
        next_command = str(omega_ramp_gate["nextCommand"])
        blocker = str(
            omega_ramp_gate.get("decision")
            or "Omega-ramp source diagnostic produced newer evidence; follow its next gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(source_initializer_audit_gate.get("status") or "").startswith(
            "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_"
        )
        and source_initializer_audit_gate.get("nextGate")
        and source_initializer_audit_gate.get("nextCommand")
    ):
        next_gate = str(source_initializer_audit_gate["nextGate"])
        next_command = str(source_initializer_audit_gate["nextCommand"])
        blocker = str(
            source_initializer_audit_gate.get("blocker")
            or source_initializer_audit_gate.get("decision")
            or "Source/initializer audit produced newer evidence; follow it before any convergence run."
        )
    if (
        not initializer_pass
        and str(wall_native_load_inventory_gate.get("status") or "").startswith("CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_")
        and wall_native_load_inventory_gate.get("nextGate")
        and wall_native_load_inventory_gate.get("nextCommand")
    ):
        next_gate = str(wall_native_load_inventory_gate["nextGate"])
        next_command = str(wall_native_load_inventory_gate["nextCommand"])
        blocker = str(
            wall_native_load_inventory_gate.get("decision")
            or "Native wall-load inventory produced newer evidence; follow its classification gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(shadowpair_interior_trace_gate.get("status") or "").startswith("CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_")
        and shadowpair_interior_trace_gate.get("nextGate")
        and shadowpair_interior_trace_gate.get("nextCommand")
    ):
        next_gate = str(shadowpair_interior_trace_gate["nextGate"])
        next_command = str(shadowpair_interior_trace_gate["nextCommand"])
        blocker = str(
            shadowpair_interior_trace_gate.get("decision")
            or "Post-repair one-iteration trace produced newer evidence; follow its next gate before any convergence run."
        )
    if (
        not initializer_pass
        and str(pressure_domain_interface_numerics_gate.get("status") or "").startswith(
            "CURRENT_BRANCH_PRESSURE_DOMAIN_INTERFACE_NUMERICS_"
        )
        and pressure_domain_interface_numerics_gate.get("nextGate")
        and pressure_domain_interface_numerics_gate.get("nextCommand")
    ):
        next_gate = str(pressure_domain_interface_numerics_gate["nextGate"])
        next_command = str(pressure_domain_interface_numerics_gate["nextCommand"])
        blocker = str(
            pressure_domain_interface_numerics_gate.get("decision")
            or "Pressure/domain/interface/numerics gate produced newer evidence; follow it before any convergence run."
        )
    if (
        not initializer_pass
        and str(case_data_pressure_source_audit_gate.get("status") or "").startswith(
            "CURRENT_BRANCH_CASE_DATA_PRESSURE_SOURCE_AUDIT_"
        )
        and case_data_pressure_source_audit_gate.get("nextGate")
        and case_data_pressure_source_audit_gate.get("nextCommand")
    ):
        next_gate = str(case_data_pressure_source_audit_gate["nextGate"])
        next_command = str(case_data_pressure_source_audit_gate["nextCommand"])
        blocker = str(
            case_data_pressure_source_audit_gate.get("decision")
            or "Case-data pressure/source audit produced newer evidence; follow it before any convergence run."
        )
    if (
        not initializer_pass
        and str(farfield_pressure_relief_ab_gate.get("status") or "").startswith(
            "CURRENT_BRANCH_FARFIELD_PRESSURE_RELIEF_AB_"
        )
        and farfield_pressure_relief_ab_gate.get("nextGate")
        and farfield_pressure_relief_ab_gate.get("nextCommand")
    ):
        next_gate = str(farfield_pressure_relief_ab_gate["nextGate"])
        next_command = str(farfield_pressure_relief_ab_gate["nextCommand"])
        blocker = str(
            farfield_pressure_relief_ab_gate.get("decision")
            or "Farfield pressure-relief A/B produced newer evidence; follow it before any convergence run."
        )
    downstream_stabilization_gate_available = any(
        str(gate.get("status") or "").startswith(prefix)
        and gate.get("nextGate")
        and gate.get("nextCommand")
        for gate, prefix in (
            (solver_stabilization_setup_gate, "CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_"),
            (stabilized_iter1_trace_gate, "CURRENT_BRANCH_STABILIZED_ITER1_TRACE_"),
            (lowomega_isolation_gate, "CURRENT_BRANCH_LOWOMEGA_ISOLATION_"),
            (lowomega_inventory_gate, "CURRENT_BRANCH_LOWOMEGA_INVENTORY_"),
            (lowomega_growth_gate, "CURRENT_BRANCH_LOWOMEGA_GROWTH_"),
        )
    )
    if (
        not initializer_pass
        and str(conformal_interface_audit_gate.get("status") or "").startswith(
            "CURRENT_BRANCH_CONFORMAL_INTERFACE_AUDIT_"
        )
        and conformal_interface_audit_gate.get("nextGate")
        and conformal_interface_audit_gate.get("nextCommand")
        and not downstream_stabilization_gate_available
    ):
        next_gate = str(conformal_interface_audit_gate["nextGate"])
        next_command = str(conformal_interface_audit_gate["nextCommand"])
        blocker = str(
            conformal_interface_audit_gate.get("decision")
            or "Conformal interface/reporting audit produced newer evidence; follow it before any convergence run."
        )
    if (
        not initializer_pass
        and next_gate == "geometry_pitch_handedness_incidence_audit"
        and geometry_kinematics_audit.get("status") == "GEOMETRY_KINEMATICS_AUDIT"
        and source_section_audit.get("status") == "SOURCE_SECTION_AUDIT_DIRECT_CURVE_23P_PASS"
    ):
        next_gate = "narrow_blade_section_pressure_field_diagnostic"
        next_command = (
            "Free one CAESES license and rerun the explicit source-curve probe against the current .fdb; "
            "then run a bounded blade-section/pressure-field diagnostic from the initializer evidence instead of "
            "another broad case-data postprocess or CFD solve."
        )
        blocker = (
            "The fresh STEP kinematics and direct source-section audit do not explain the impossible initializer. "
            "Do not repeat sign or convergence runs; the next diagnostic must narrow blade-section area, pressure "
            "reference, and local pressure-field behavior with bounded extraction."
        )
    downstream_stabilization_candidates = [
        (
            SOLVER_STABILIZATION_SETUP_GATE,
            solver_stabilization_setup_gate,
            "CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_",
            "Solver stabilization setup produced newer evidence; follow its next gate before any convergence run.",
            1,
        ),
        (
            STABILIZED_ITER1_TRACE_GATE,
            stabilized_iter1_trace_gate,
            "CURRENT_BRANCH_STABILIZED_ITER1_TRACE_",
            "Stabilized one-iteration trace produced newer evidence; follow its next gate before any convergence run.",
            2,
        ),
        (
            LOWOMEGA_ISOLATION_GATE,
            lowomega_isolation_gate,
            "CURRENT_BRANCH_LOWOMEGA_ISOLATION_",
            "Low-omega isolation produced newer evidence; follow its next gate before any convergence run.",
            3,
        ),
        (
            LOWOMEGA_INVENTORY_GATE,
            lowomega_inventory_gate,
            "CURRENT_BRANCH_LOWOMEGA_INVENTORY_",
            "Low-omega inventory produced newer evidence; follow its next gate before any convergence run.",
            4,
        ),
        (
            LOWOMEGA_GROWTH_GATE,
            lowomega_growth_gate,
            "CURRENT_BRANCH_LOWOMEGA_GROWTH_",
            "Low-omega growth trace produced newer evidence; follow its no-iteration probe gate before any convergence run.",
            5,
        ),
        (
            OMEGA_RAMP_GATE,
            omega_ramp_gate,
            "CURRENT_BRANCH_OMEGA_RAMP_",
            "Omega-ramp source diagnostic produced newer evidence; follow its next gate before any convergence run.",
            6,
        ),
        (
            SOURCE_INITIALIZER_AUDIT_GATE,
            source_initializer_audit_gate,
            "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_",
            "Source/initializer audit produced newer evidence; follow its next gate before any convergence run.",
            7,
        ),
    ]
    eligible_downstream = [
        (artifact_mtime(path), progress, path, gate, fallback)
        for path, gate, prefix, fallback, progress in downstream_stabilization_candidates
        if str(gate.get("status") or "").startswith(prefix)
        and gate.get("nextGate")
        and gate.get("nextCommand")
    ]
    stale_pressure_chain_mtime = max(
        artifact_mtime(CASE_DATA_PRESSURE_SOURCE_AUDIT_GATE),
        artifact_mtime(FARFIELD_PRESSURE_RELIEF_AB_GATE),
        artifact_mtime(CONFORMAL_INTERFACE_AUDIT_GATE),
    )
    if not initializer_pass and eligible_downstream:
        newest_mtime, _, _, newest_gate, fallback = max(eligible_downstream)
        if newest_mtime >= stale_pressure_chain_mtime:
            next_gate = str(newest_gate["nextGate"])
            next_command = str(newest_gate["nextCommand"])
            blocker = str(newest_gate.get("decision") or fallback)
    rows = [
        {
            "rowType": "input",
            "name": "mrf_initializer_summary",
            "status": "found" if summary_path.exists() else "missing",
            "value": str(summary_path),
            "limit": "required",
            "note": "First-order initializer evidence for the current installed gearcase branch.",
        },
        {
            "rowType": "physics",
            "name": "open_water_coefficients",
            "status": "pass" if coefficient_reasonable else "blocked",
            "value": f"expectedKT={fmt(expected_kt)}, absKQ={fmt(abs_kq)}, absEta0={fmt(abs_eta)}",
            "limit": "-1 <= expectedKT <= 1, 0 < absKQ <= 0.5, 0 < absEta0 <= 1",
            "note": "These are gross sanity bounds, not final validation targets.",
        },
        {
            "rowType": "boundary",
            "name": "pressure_outlet_reverse_flow",
            "status": "pass" if outlet_reverse_ok else "blocked",
            "value": f"maxPercent={fmt(reverse_flow['maxPercent'])}, count={reverse_flow['count']}",
            "limit": "<=5% area during accepted initializer",
            "note": "Large persistent outlet backflow is a setup/domain/flow-direction blocker.",
        },
        {
            "rowType": "numerics",
            "name": "turbulent_viscosity_limiter",
            "status": "pass" if limiter_ok else "blocked",
            "value": f"maxLimitedCells={limiter['maxTurbulentViscosityLimitedCells']}, count={limiter['turbulentViscosityLimiterCount']}",
            "limit": "<=1000 limited cells during accepted initializer",
            "note": "High limiter counts are treated as diagnostic evidence, not hidden warnings.",
        },
        {
            "rowType": "conservation",
            "name": "mass_balance",
            "status": "pass" if mass_balance_ok else "blocked",
            "value": fmt(mass_imbalance_pct),
            "limit": "<=1% inlet mass flow",
            "note": "Mass balance is acceptable here, so the current blocker is not conservation drift.",
        },
        {
            "rowType": "reporting",
            "name": "installed_load_accounting",
            "status": "pass" if clean_reporting else "blocked",
            "value": f"gearcaseIncludedInShaftTorque={gearcase_in_shaft}",
            "limit": "gearcase excluded from prop coefficient and shaft torque",
            "note": "Force reporting is clean enough; the current blocker is physics/setup.",
        },
        {
            "rowType": "wall_scope",
            "name": "prop_wall_area",
            "status": "pass" if initializer_pack["propWallAreaToDiskArea"] and initializer_pack["propWallAreaToDiskArea"] <= 2.7 else "blocked",
            "value": f"areaM2={fmt(initializer_pack['propWallAreaM2'])}, areaToDisk={fmt(initializer_pack['propWallAreaToDiskArea'])}, count={initializer_pack['propWallCount']}",
            "limit": "review if much above a broad 15 inch 3-blade wetted-area envelope",
            "note": "The selector patch removed the internal rotor/stator coupling shadow walls; current prop-wall area is no longer the blocker.",
        },
        {
            "rowType": "diagnostic",
            "name": "reverse_axial_flow_result",
            "status": "blocked" if diagnostic_pack and not diagnostic_pack["coefficientReasonable"] else ("pass" if diagnostic_pack else "not_run"),
            "value": (
                f"expectedKT={fmt(diagnostic_pack['expectedDirectionKT'])}, absKQ={fmt(diagnostic_pack['absKQFromMx'])}, "
                f"absEta0={fmt(diagnostic_pack['absEta0'])}, maxReverseFlow={fmt(diagnostic_pack['reverseFlow']['maxPercent'])}"
                if diagnostic_pack
                else ""
            ),
            "limit": "gross coefficients physically possible and outlet reverse flow small",
            "note": "Reversing axial flow did not remove the physics blocker." if diagnostic_pack else "Run only if the initializer fails first.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current" if not initializer_pass else "ready",
            "value": next_command,
            "limit": "run before DOE/RSO",
            "note": blocker or "Initializer passed gross physics sanity checks.",
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-01",
        "summaryPath": str(summary_path),
        "runId": summary_path.parent.name if summary_path.parent else "",
        "success": success,
        "iterations": iterations,
        "caseDataExists": case_data_exists,
        "currentBranchStatus": latest.get("status"),
        "meshPreflightStatus": mesh_preflight.get("status"),
        "axialFlowDirection": summary.get("axialFlowDirection"),
        "omegaRadS": summary.get("omegaRadS"),
        "inletVelocityMS": summary.get("inletVelocityMS"),
        "expectedDirectionKT": expected_kt,
        "absKQFromMx": abs_kq,
        "absEta0": abs_eta,
        "massFlowImbalancePctOfInlet": mass_imbalance_pct,
        "reverseFlow": reverse_flow,
        "limiterWarnings": limiter,
        "initializerRun": initializer_pack,
        "reverseFlowDiagnosticRun": diagnostic_pack,
        "cleanInstalledLoadAccounting": clean_reporting,
        "gearcaseIncludedInShaftTorque": gearcase_in_shaft,
        "initializerPass": initializer_pass,
        "blocker": blocker,
        "nextGate": next_gate,
        "diagnosticCommand": diagnostic_command,
        "outletDomainDiagnosticCommand": str(OUTLET_DOMAIN_DIAGNOSTIC),
        "outletDomainDiagnosticStatus": outlet_diagnostic.get("status"),
        "outletDomainDiagnosticNextGate": outlet_diagnostic.get("nextGate"),
        "fieldAuditGateStatus": field_audit_gate.get("status"),
        "fieldAuditGateNextGate": field_audit_gate.get("nextGate"),
        "geometryKinematicsAuditStatus": geometry_kinematics_audit.get("status"),
        "sourceSectionAuditStatus": source_section_audit.get("status"),
        "bladePressureDiagnosticStatus": blade_pressure_diagnostic.get("status"),
        "bladePressureDiagnosticNextGate": blade_pressure_diagnostic.get("nextGate"),
        "pressureReferenceProbeGateStatus": pressure_reference_probe_gate.get("status"),
        "pressureReferenceProbeGateNextGate": pressure_reference_probe_gate.get("nextGate"),
        "boundaryConditionAuditGateStatus": boundary_condition_audit_gate.get("status"),
        "boundaryConditionAuditGateNextGate": boundary_condition_audit_gate.get("nextGate"),
        "initializedPressureFieldAuditGateStatus": initialized_pressure_field_audit_gate.get("status"),
        "initializedPressureFieldAuditGateNextGate": initialized_pressure_field_audit_gate.get("nextGate"),
        "firstOrderGrowthTraceGateStatus": first_order_growth_trace_gate.get("status"),
        "firstOrderGrowthTraceGateNextGate": first_order_growth_trace_gate.get("nextGate"),
        "solverStabilizationSetupGateStatus": solver_stabilization_setup_gate.get("status"),
        "solverStabilizationSetupGateNextGate": solver_stabilization_setup_gate.get("nextGate"),
        "stabilizedIter1TraceGateStatus": stabilized_iter1_trace_gate.get("status"),
        "stabilizedIter1TraceGateNextGate": stabilized_iter1_trace_gate.get("nextGate"),
        "lowomegaIsolationGateStatus": lowomega_isolation_gate.get("status"),
        "lowomegaIsolationGateNextGate": lowomega_isolation_gate.get("nextGate"),
        "lowomegaInventoryGateStatus": lowomega_inventory_gate.get("status"),
        "lowomegaInventoryGateNextGate": lowomega_inventory_gate.get("nextGate"),
        "lowomegaGrowthGateStatus": lowomega_growth_gate.get("status"),
        "lowomegaGrowthGateNextGate": lowomega_growth_gate.get("nextGate"),
        "sourceInitializerAuditGateStatus": source_initializer_audit_gate.get("status"),
        "sourceInitializerAuditGateNextGate": source_initializer_audit_gate.get("nextGate"),
        "wallNativeLoadInventoryGateStatus": wall_native_load_inventory_gate.get("status"),
        "wallNativeLoadInventoryGateNextGate": wall_native_load_inventory_gate.get("nextGate"),
        "shadowpairInteriorTraceGateStatus": shadowpair_interior_trace_gate.get("status"),
        "shadowpairInteriorTraceGateNextGate": shadowpair_interior_trace_gate.get("nextGate"),
        "pressureDomainInterfaceNumericsGateStatus": pressure_domain_interface_numerics_gate.get("status"),
        "pressureDomainInterfaceNumericsGateNextGate": pressure_domain_interface_numerics_gate.get("nextGate"),
        "caseDataPressureSourceAuditGateStatus": case_data_pressure_source_audit_gate.get("status"),
        "caseDataPressureSourceAuditGateNextGate": case_data_pressure_source_audit_gate.get("nextGate"),
        "farfieldPressureReliefAbGateStatus": farfield_pressure_relief_ab_gate.get("status"),
        "farfieldPressureReliefAbGateNextGate": farfield_pressure_relief_ab_gate.get("nextGate"),
        "nextCommand": next_command,
        "rows": rows,
        "industryDecision": (
            "Treat direct propeller MRF as an open-water validation run: coefficient sanity, outlet behavior, "
            "mass balance, and separated load accounting must pass before second-order convergence or DOE/RSO. "
            "A 100-iteration first-order checkpoint with eta0 far above 1 or persistent outlet backflow is not "
            "an acceptable continuation seed; once wall selection is clean, persistent pressure-outlet backflow "
            "points to flow-direction, outlet placement, domain extent, or boundary-condition diagnostics."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch MRF Initializer Physics Gate - 2026-05-31",
        "",
        f"Status: `{status}`",
        "",
        "## Evidence",
        "",
        f"- Summary: `{summary_path}`",
        f"- Iterations: `{iterations}`",
        f"- Axial flow direction: `{output['axialFlowDirection']}`",
        f"- Omega: `{fmt(output['omegaRadS'])} rad/s`",
        f"- Inlet speed: `{fmt(output['inletVelocityMS'])} m/s`",
        f"- Expected-direction KT: `{fmt(expected_kt)}`",
        f"- abs(KQ): `{fmt(abs_kq)}`",
        f"- abs(eta0): `{fmt(abs_eta)}`",
        f"- Mass imbalance: `{fmt(mass_imbalance_pct)} % of inlet`",
        f"- Max pressure-outlet reversed-flow area: `{fmt(reverse_flow['maxPercent'])} %`",
        f"- Max turbulent-viscosity limited cells: `{limiter['maxTurbulentViscosityLimitedCells']}`",
        f"- Gearcase included in shaft torque: `{gearcase_in_shaft}`",
        f"- Selected prop wall area: `{fmt(initializer_pack['propWallAreaM2'])} m^2` / `{fmt(initializer_pack['propWallAreaToDiskArea'])}` disk areas",
        "",
        "## Decision",
        "",
        output["industryDecision"],
        "",
        "## Next Gate",
        "",
        f"`{next_gate}`",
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
    for row in rows:
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{row['value']}` |")
    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
