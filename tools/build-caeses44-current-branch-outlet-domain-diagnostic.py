import csv
import json
import math
import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

MRF_PHYSICS = PLANS / "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
OUTLET8D_MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_OUTLET8D_MESH_PREFLIGHT_GATE_20260531.json"
FIRST_CFD = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
DOMAIN_GATE = ROOT / "tools" / "invoke-caeses44-gearcase-domain-gate.ps1"
OUTLET8D_MRF_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_outlet8d_mrf_init_20260531_001"
    / "openprop_pyfluent_mrf_summary.json"
)
NEG_OMEGA_MRF_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_outlet8d_mrf_negomega_diag_20260531_001"
    / "openprop_pyfluent_mrf_summary.json"
)
NEIGHBOR_BACKFLOW_MRF_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_outlet8d_mrf_outlet_neighbor_backflow_diag_20260531_001"
    / "openprop_pyfluent_mrf_summary.json"
)
RADIAL_EQUILIBRIUM_MRF_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_outlet8d_mrf_radial_equilibrium_diag_20260531_001"
    / "openprop_pyfluent_mrf_summary.json"
)
RADIAL_EQUILIBRIUM_INIT100_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_outlet8d_mrf_radial_equilibrium_init100_20260531_001"
    / "openprop_pyfluent_mrf_summary.json"
)
LARGE_DOMAIN_RADIAL_EQUILIBRIUM_MRF_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_mrf_radial_equilibrium_diag_20260601_001"
    / "openprop_pyfluent_mrf_summary.json"
)
LARGE_DOMAIN_STATIONARY_WALL_INIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_mrf_stationarywall_init_20260601_001"
    / "openprop_pyfluent_mrf_summary.json"
)

SOURCE_REFERENCES = [
    {
        "label": "Marine Propulsors 2022 open-water CFD example",
        "url": "https://upcommons.upc.edu/bitstreams/46e6c772-1367-4f3c-9289-1f5dc81dd9fd/download",
        "note": "single-passage open-water domain with inlet 5D upstream, outlet 10D downstream, radial size 5D; velocity inlet/far boundary and pressure outlet",
    },
    {
        "label": "GridPro open-water propeller meshing guidance",
        "url": "https://blog.gridpro.com/meshing-aspects-for-open-water-marine-propeller-cfd/",
        "note": "typical cylindrical open-water domain: inlet about 3D-5D upstream, outlet about 7D-10D downstream",
    },
    {
        "label": "Ansys Fluent pressure outlet documentation",
        "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_bcs_sec_bound_cond.html",
        "note": "pressure outlets need realistic backflow quantities; reverse flow at an outlet is a boundary/setup condition to diagnose, not a valid optimization seed",
    },
]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def read_run_text(summary_path, summary):
    text_parts = []
    run_dir = summary_path.parent
    stdout_path = run_dir / "openprop_pyfluent_mrf.stdout.txt"
    if stdout_path.exists():
        text_parts.append(stdout_path.read_text(encoding="utf-8", errors="replace"))
    transcripts = summary.get("transcripts") or []
    for item in transcripts if isinstance(transcripts, list) else []:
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
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def ps_escape(value):
    return str(value).replace("'", "''")


def normpath(value):
    return os.path.normcase(os.path.normpath(str(value or "")))


def find_domain_summary(mesh_preflight):
    mesh_step = normpath(mesh_preflight.get("meshInputStepRemotePath"))
    candidates = sorted((ROOT / "openwater_domain_runs").rglob("caeses44_15x23p_openwater_domain_summary.json"))
    best = {}
    best_path = None
    for path in candidates:
        summary = read_json(path)
        if mesh_step and normpath(summary.get("outStep")) == mesh_step:
            return path, summary
        if not best_path or path.stat().st_mtime > best_path.stat().st_mtime:
            best_path = path
            best = summary
    return best_path, best


def ratio(value_mm, diameter_mm):
    value = as_float(value_mm)
    diameter = as_float(diameter_mm)
    if value is None or not diameter:
        return None
    return value / diameter


def run_pack(mrf_gate, key):
    pack = mrf_gate.get(key) or {}
    reverse = pack.get("reverseFlow") or {}
    return {
        "axialFlowDirection": pack.get("axialFlowDirection", ""),
        "iterations": pack.get("iterations"),
        "expectedDirectionKT": as_float(pack.get("expectedDirectionKT")),
        "absKQFromMx": as_float(pack.get("absKQFromMx")),
        "absEta0": as_float(pack.get("absEta0")),
        "massFlowImbalancePctOfInlet": as_float(pack.get("massFlowImbalancePctOfInlet")),
        "maxOutletReverseFlowPercent": as_float(reverse.get("maxPercent")),
        "coefficientReasonable": bool(pack.get("coefficientReasonable")),
        "outletReverseOk": bool(pack.get("outletReverseOk")),
        "path": pack.get("path", ""),
    }


def summary_pack(path):
    summary = read_json(path)
    coeffs = summary.get("forceMomentCoefficients") or {}
    reports = summary.get("reports") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    reverse = reverse_flow_stats(read_run_text(path, summary)) if path.exists() else {"count": 0, "maxPercent": 0.0, "last": None}
    return {
        "exists": path.exists(),
        "path": str(path),
        "success": summary.get("success") is True,
        "iterations": summary.get("iterations"),
        "caseDataExists": summary.get("caseDataExists"),
        "omegaRadS": as_float(summary.get("omegaRadS")),
        "axialFlowDirection": summary.get("axialFlowDirection", ""),
        "expectedDirectionKT": as_float(coeffs.get("expectedDirectionKT")),
        "absKQFromMx": as_float(coeffs.get("absKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "massFlowImbalancePctOfInlet": as_float(reports.get("massFlowImbalancePctOfInlet")),
        "maxOutletReverseFlowPercent": as_float(reverse.get("maxPercent")),
        "reverseFlow": reverse,
        "gearcaseIncludedInShaftTorque": accounting.get("gearcaseIncludedInShaftTorque"),
    }


def command_join(parts):
    return " ".join(str(part) for part in parts if str(part).strip())


def build_domain_command(domain_summary):
    prop_step = domain_summary.get("propStep", "<accepted_prop_step>")
    gearcase_step = domain_summary.get("gearcaseStep", "<accepted_gearcase_step>")
    return command_join(
        [
            str(DOMAIN_GATE),
            f"-PropStep '{ps_escape(prop_step)}'",
            f"-GearcaseStep '{ps_escape(gearcase_step)}'",
            "-RunId caeses44_current_branch_outlet8d_domain_ab_20260531_001",
            "-UpstreamDiameters 3.0",
            "-DownstreamDiameters 8.0",
            "-OuterRadiusDiameters 4.0",
            "-RotorRadiusDiameters 0.65",
            "-RotorHalfLengthDiameters 0.60",
            "-PropAxis Z",
            "-GearcaseAxis Same",
            "-GearcaseRegionMode CutBoth",
            "-PassThru",
        ]
    )


def build_large_domain_command(domain_summary):
    prop_step = domain_summary.get("propStep", "<accepted_prop_step>")
    gearcase_step = domain_summary.get("gearcaseStep", "<accepted_gearcase_step>")
    return command_join(
        [
            str(DOMAIN_GATE),
            f"-PropStep '{ps_escape(prop_step)}'",
            f"-GearcaseStep '{ps_escape(gearcase_step)}'",
            "-RunId caeses44_current_branch_large_domain_ab_20260531_001",
            "-UpstreamDiameters 5.0",
            "-DownstreamDiameters 10.0",
            "-OuterRadiusDiameters 5.0",
            "-RotorRadiusDiameters 0.65",
            "-RotorHalfLengthDiameters 0.60",
            "-PropAxis Z",
            "-GearcaseAxis Same",
            "-GearcaseRegionMode CutBoth",
            "-PassThru",
        ]
    )


def build_large_domain_pressure_outlet_command(mesh_preflight):
    mesh_path = mesh_preflight.get("meshVolumeMeshPath", "<accepted_large_domain_volume_mesh.msh.h5>")
    metrics = mesh_preflight.get("meshTranscriptMetrics") or {}
    element_count = int(metrics.get("cellCount") or 7041627)
    return command_join(
        [
            r"C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1",
            f"-MeshRemotePath '{ps_escape(mesh_path)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection minus-x-to-plus-x",
            "-Iterations 50",
            "-MomentumScheme first-order-upwind",
            "-PressureScheme presto",
            "-OutletBackflowDirectionMethod from-neighboring-cell",
            "-OutletRadialEquilibrium",
            "-SplitPropWallHubRegister",
            "-HubWallRegisterRadiusM 0.060",
            "-HubWallRegisterAxisMinXM -0.12",
            "-HubWallRegisterAxisMaxXM 0.12",
            "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone'",
            f"-ElementCount {element_count}",
            "-MaxProcessorCount 12",
            "-FastScreeningReports",
            "-SkipSurfaceMomentDecomposition",
            "-TimeoutSec 5400",
            f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}'",
            "-RunId caeses44_current_branch_large_domain_mrf_radial_equilibrium_diag_20260601_001",
            "-PassThru",
        ]
    )


def build_stationarywall_field_audit_command():
    case_path = (
        r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
        r"\caeses44_current_branch_large_domain_mrf_stationarywall_init_20260601_001"
        r"\op_0057_mrf_smoke.cas.h5"
    )
    return command_join(
        [
            r"C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1",
            f"-CaseDataRemotePath '{ps_escape(case_path)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection minus-x-to-plus-x",
            "-Iterations 0",
            "-SplitPropWallHubRegister",
            "-HubWallRegisterRadiusM 0.060",
            "-HubWallRegisterAxisMinXM -0.12",
            "-HubWallRegisterAxisMaxXM 0.12",
            "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone'",
            "-ElementCount 7041627",
            "-MaxProcessorCount 12",
            "-PressureScheme presto",
            "-MomentumScheme first-order-upwind",
            f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}'",
            "-RunId caeses44_current_branch_large_domain_stationarywall_field_audit_20260601_001",
            "-SkipCaseDataWrite",
            "-SkipLocalCaseDataCopy",
            "-TimeoutSec 5400",
            "-PassThru",
        ]
    )


def main():
    mrf_gate = read_json(MRF_PHYSICS)
    mesh_preflight = read_json(MESH_PREFLIGHT)
    first_cfd = read_json(FIRST_CFD)
    domain_path, domain_summary = find_domain_summary(mesh_preflight)

    diameter = as_float(domain_summary.get("diameterMm"))
    upstream_d = ratio(domain_summary.get("upstreamMm"), diameter)
    downstream_d = ratio(domain_summary.get("downstreamMm"), diameter)
    outer_radius_d = ratio(domain_summary.get("outerRadiusMm"), diameter)
    rotor_radius_d = ratio(domain_summary.get("rotorRadiusMm"), diameter)
    rotor_half_d = ratio(abs(as_float(domain_summary.get("rotorXMaxMm")) or 0.0), diameter)

    baseline = run_pack(mrf_gate, "initializerRun")
    reversed_flow = run_pack(mrf_gate, "reverseFlowDiagnosticRun")
    outlet8d = summary_pack(OUTLET8D_MRF_SUMMARY)
    negative_omega = summary_pack(NEG_OMEGA_MRF_SUMMARY)
    neighbor_backflow = summary_pack(NEIGHBOR_BACKFLOW_MRF_SUMMARY)
    radial_equilibrium = summary_pack(RADIAL_EQUILIBRIUM_MRF_SUMMARY)
    radial_init100 = summary_pack(RADIAL_EQUILIBRIUM_INIT100_SUMMARY)
    large_radial_equilibrium = summary_pack(LARGE_DOMAIN_RADIAL_EQUILIBRIUM_MRF_SUMMARY)
    large_stationarywall_init = summary_pack(LARGE_DOMAIN_STATIONARY_WALL_INIT_SUMMARY)
    both_directions_bad = (
        baseline["coefficientReasonable"] is False
        and reversed_flow["coefficientReasonable"] is False
        and (baseline["maxOutletReverseFlowPercent"] or 0.0) > 50.0
        and (reversed_flow["maxOutletReverseFlowPercent"] or 0.0) > 50.0
    )
    downstream_short = downstream_d is not None and downstream_d < 7.0
    upstream_ok = upstream_d is not None and 3.0 <= upstream_d <= 5.0
    outer_ok = outer_radius_d is not None and outer_radius_d >= 4.0
    large_domain_current = (
        upstream_d is not None
        and downstream_d is not None
        and outer_radius_d is not None
        and upstream_d >= 5.0
        and downstream_d >= 10.0
        and outer_radius_d >= 5.0
    )
    outlet8d_still_backflow_blocked = outlet8d["exists"] and (outlet8d["maxOutletReverseFlowPercent"] or 0.0) > 50.0
    negative_omega_rejected = negative_omega["exists"] and (
        (negative_omega["absEta0"] or 0.0) > 1.0
        or (negative_omega["massFlowImbalancePctOfInlet"] or 0.0) > 1.0
        or (negative_omega["maxOutletReverseFlowPercent"] or 0.0) > 50.0
    )
    neighbor_backflow_rejected = neighbor_backflow["exists"] and (
        (neighbor_backflow["absEta0"] or 0.0) > 1.0
        or (neighbor_backflow["expectedDirectionKT"] or 0.0) < 0.0
        or (neighbor_backflow["maxOutletReverseFlowPercent"] or 0.0) > 50.0
    )
    radial_equilibrium_improved_not_passed = radial_equilibrium["exists"] and (
        (radial_equilibrium["maxOutletReverseFlowPercent"] or 0.0) < (outlet8d["maxOutletReverseFlowPercent"] or 999.0)
        and (
            (radial_equilibrium["absEta0"] or 0.0) > 1.0
            or (radial_equilibrium["maxOutletReverseFlowPercent"] or 0.0) > 5.0
        )
    )
    radial_init100_rejected = radial_init100["exists"] and (
        (radial_init100["absEta0"] or 0.0) > 1.0
        or (radial_init100["massFlowImbalancePctOfInlet"] or 0.0) > 1.0
        or (radial_init100["maxOutletReverseFlowPercent"] or 0.0) > 5.0
        or (radial_init100["expectedDirectionKT"] or 0.0) > 1.0
    )
    large_radial_equilibrium_rejected = large_radial_equilibrium["exists"] and (
        (large_radial_equilibrium["absEta0"] or 0.0) > 1.0
        or (large_radial_equilibrium["massFlowImbalancePctOfInlet"] or 0.0) > 1.0
        or (large_radial_equilibrium["maxOutletReverseFlowPercent"] or 0.0) > 5.0
        or (large_radial_equilibrium["expectedDirectionKT"] or 0.0) > 1.0
    )
    large_stationarywall_init_blocked = large_stationarywall_init["exists"] and (
        (large_stationarywall_init["expectedDirectionKT"] or 0.0) > 1.0
        or (large_stationarywall_init["massFlowImbalancePctOfInlet"] or 0.0) > 1.0
        or (large_stationarywall_init["maxOutletReverseFlowPercent"] or 0.0) > 5.0
    )
    if large_radial_equilibrium_rejected and large_stationarywall_init_blocked:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_READY_FIELD_AUDIT_FROM_CHECKPOINT"
    elif both_directions_bad and large_domain_current:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_LARGE_DOMAIN_BLOCKED_PRESSURE_OUTLET_BC"
    elif radial_init100_rejected:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_RADIAL_EQ_BLOCKED_LARGER_DOMAIN"
    elif radial_equilibrium_improved_not_passed:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_RADIAL_EQ_NEEDS_INIT100"
    elif neighbor_backflow_rejected:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_NEIGHBOR_BACKFLOW_REJECTED_TRY_RADIAL_EQ"
    elif outlet8d_still_backflow_blocked and negative_omega_rejected:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_8D_AB_BLOCKED_PRESSURE_OUTLET_BC"
    elif both_directions_bad and downstream_short:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_READY_EXTEND_DOWNSTREAM_AB"
    else:
        status = "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_REVIEW"
    domain_command = build_domain_command(domain_summary)
    large_domain_command = build_large_domain_command(domain_summary)
    large_domain_pressure_outlet_command = build_large_domain_pressure_outlet_command(mesh_preflight)
    stationarywall_field_audit_command = build_stationarywall_field_audit_command()
    if status == "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_READY_FIELD_AUDIT_FROM_CHECKPOINT":
        next_gate = "large_domain_stationarywall_case_data_field_audit"
        next_command = stationarywall_field_audit_command
    elif status == "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_LARGE_DOMAIN_BLOCKED_PRESSURE_OUTLET_BC":
        next_gate = "large_domain_pressure_outlet_radial_equilibrium_diagnostic"
        next_command = large_domain_pressure_outlet_command
    elif status == "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_RADIAL_EQ_BLOCKED_LARGER_DOMAIN":
        next_gate = "larger_openwater_domain_5d10d5d_ab"
        next_command = large_domain_command
    elif status == "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_RADIAL_EQ_NEEDS_INIT100":
        next_gate = "radial_equilibrium_init100"
        next_command = (
            "Run a 100-iteration first-order MRF initializer on the 8D mesh with "
            "-OutletBackflowDirectionMethod from-neighboring-cell and -OutletRadialEquilibrium."
        )
    elif status == "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_NEIGHBOR_BACKFLOW_REJECTED_TRY_RADIAL_EQ":
        next_gate = "pressure_outlet_radial_equilibrium_diagnostic"
        next_command = (
            "Run a 50-iteration A/B on the 8D mesh with "
            "-OutletBackflowDirectionMethod from-neighboring-cell and -OutletRadialEquilibrium."
        )
    elif status == "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_8D_AB_BLOCKED_PRESSURE_OUTLET_BC":
        next_gate = "pressure_outlet_backflow_bc_diagnostic"
        next_command = (
            "Add a bounded MRF diagnostic option for pressure-outlet backflow direction "
            "From Neighboring Cell and Fluent radial-equilibrium pressure outlet behavior, then run a 50-iteration A/B on the 8D mesh."
        )
    else:
        next_gate = "outlet8d_domain_ab"
        next_command = domain_command
    rows = [
        {
            "rowType": "mrf_evidence",
            "name": "baseline_minus_x_to_plus_x",
            "status": "blocked",
            "value": (
                f"KT={fmt(baseline['expectedDirectionKT'])}, KQ={fmt(baseline['absKQFromMx'])}, "
                f"eta0={fmt(baseline['absEta0'])}, outletReverse={fmt(baseline['maxOutletReverseFlowPercent'])}%"
            ),
            "limit": "eta0 <= 1 and outlet reverse flow <= 5%",
            "note": "Wall selection and load accounting are clean, so this is now setup/domain evidence.",
        },
        {
            "rowType": "mrf_evidence",
            "name": "reversed_axial_direction",
            "status": "blocked",
            "value": (
                f"KT={fmt(reversed_flow['expectedDirectionKT'])}, KQ={fmt(reversed_flow['absKQFromMx'])}, "
                f"eta0={fmt(reversed_flow['absEta0'])}, outletReverse={fmt(reversed_flow['maxOutletReverseFlowPercent'])}%"
            ),
            "limit": "direction diagnostic should remove impossible loads if sign convention was the root cause",
            "note": "Reversing axial flow made the loading worse and kept outlet reverse flow near 60%.",
        },
        {
            "rowType": "domain",
            "name": "current_domain_size",
            "status": "blocked_downstream_short" if downstream_short else "review",
            "value": f"upstream={fmt(upstream_d)}D, downstream={fmt(downstream_d)}D, outerRadius={fmt(outer_radius_d)}D",
            "limit": "common open-water starting point: upstream 3D-5D, downstream 7D-10D",
            "note": "The current 5D/10D/5D large-domain target is in the common open-water envelope; persistent outlet backflow is now a boundary/setup issue." if large_domain_current else "Current upstream/radius are acceptable first-pass values; downstream outlet is below common open-water practice.",
        },
        {
            "rowType": "domain",
            "name": "rotating_region",
            "status": "pass",
            "value": f"rotorRadius={fmt(rotor_radius_d)}D, rotorHalfLength={fmt(rotor_half_d)}D",
            "limit": "keep unchanged for first A/B unless wall/interface diagnostics fail",
            "note": "Do not change rotor size during the first outlet-only A/B; isolate the pressure-outlet effect.",
        },
        {
            "rowType": "boundary",
            "name": "pressure_outlet_backflow",
            "status": "blocked",
            "value": "both tested flow directions reported about 60% pressure-outlet reverse-flow area",
            "limit": "not acceptable as DOE seed",
            "note": "Do not mask this with Fluent Prevent Reverse Flow as a pass criterion; first move the outlet.",
        },
        {
            "rowType": "ab_result",
            "name": "outlet8d_mrf_initializer",
            "status": "blocked_backflow" if outlet8d_still_backflow_blocked else ("not_run" if not outlet8d["exists"] else "review"),
            "value": (
                f"KT={fmt(outlet8d['expectedDirectionKT'])}, KQ={fmt(outlet8d['absKQFromMx'])}, "
                f"eta0={fmt(outlet8d['absEta0'])}, outletReverse={fmt(outlet8d['maxOutletReverseFlowPercent'])}%"
                if outlet8d["exists"]
                else ""
            ),
            "limit": "outlet reverse flow <= 5% before DOE seed",
            "note": "Extending the downstream outlet to 8D did not remove the pressure-outlet backflow blocker." if outlet8d["exists"] else "Run after creating the 8D domain and mesh.",
        },
        {
            "rowType": "ab_result",
            "name": "negative_omega_diagnostic",
            "status": "rejected" if negative_omega_rejected else ("not_run" if not negative_omega["exists"] else "review"),
            "value": (
                f"KT={fmt(negative_omega['expectedDirectionKT'])}, KQ={fmt(negative_omega['absKQFromMx'])}, "
                f"eta0={fmt(negative_omega['absEta0'])}, outletReverse={fmt(negative_omega['maxOutletReverseFlowPercent'])}%, "
                f"massImbalance={fmt(negative_omega['massFlowImbalancePctOfInlet'])}%"
                if negative_omega["exists"]
                else ""
            ),
            "limit": "rotation-sign A/B should improve coefficients and mass balance",
            "note": "Negative omega is rejected for this geometry/coordinate convention." if negative_omega["exists"] else "Run only if the 8D outlet A/B remains blocked.",
        },
        {
            "rowType": "ab_result",
            "name": "neighbor_backflow_direction",
            "status": "rejected" if neighbor_backflow_rejected else ("not_run" if not neighbor_backflow["exists"] else "review"),
            "value": (
                f"KT={fmt(neighbor_backflow['expectedDirectionKT'])}, KQ={fmt(neighbor_backflow['absKQFromMx'])}, "
                f"eta0={fmt(neighbor_backflow['absEta0'])}, outletReverse={fmt(neighbor_backflow['maxOutletReverseFlowPercent'])}%, "
                f"massImbalance={fmt(neighbor_backflow['massFlowImbalancePctOfInlet'])}%"
                if neighbor_backflow["exists"]
                else ""
            ),
            "limit": "must make eta0 physical and reduce outlet reverse flow below about 5%",
            "note": "Backflow direction From Neighboring Cell alone reduced reverse flow but made the coefficients unphysical." if neighbor_backflow["exists"] else "Run before radial-equilibrium A/B.",
        },
        {
            "rowType": "ab_result",
            "name": "radial_equilibrium_50iter",
            "status": "improved_not_seed" if radial_equilibrium_improved_not_passed else ("not_run" if not radial_equilibrium["exists"] else "review"),
            "value": (
                f"KT={fmt(radial_equilibrium['expectedDirectionKT'])}, KQ={fmt(radial_equilibrium['absKQFromMx'])}, "
                f"eta0={fmt(radial_equilibrium['absEta0'])}, outletReverse={fmt(radial_equilibrium['maxOutletReverseFlowPercent'])}%, "
                f"massImbalance={fmt(radial_equilibrium['massFlowImbalancePctOfInlet'])}%"
                if radial_equilibrium["exists"]
                else ""
            ),
            "limit": "50-iteration diagnostic must reduce outlet reverse flow without impossible eta0",
            "note": "Radial equilibrium is directionally helpful for the swirling outlet but still not a valid seed." if radial_equilibrium["exists"] else "Use Fluent radial-equilibrium pressure outlet for the swirling wake diagnostic.",
        },
        {
            "rowType": "ab_result",
            "name": "radial_equilibrium_init100",
            "status": "rejected" if radial_init100_rejected else ("not_run" if not radial_init100["exists"] else "review"),
            "value": (
                f"KT={fmt(radial_init100['expectedDirectionKT'])}, KQ={fmt(radial_init100['absKQFromMx'])}, "
                f"eta0={fmt(radial_init100['absEta0'])}, outletReverse={fmt(radial_init100['maxOutletReverseFlowPercent'])}%, "
                f"massImbalance={fmt(radial_init100['massFlowImbalancePctOfInlet'])}%"
                if radial_init100["exists"]
                else ""
            ),
            "limit": "eta0 <= 1, mass imbalance <= 1%, outlet reverse flow <= 5%, and gross KT must be plausible before continuation",
            "note": "The 100-iteration radial-equilibrium initializer remains blocked, so do not continue to second-order or DOE." if radial_init100["exists"] else "Run after the 50-iteration radial-equilibrium diagnostic improves the outlet.",
        },
        {
            "rowType": "ab_result",
            "name": "large_domain_radial_equilibrium_50iter",
            "status": "rejected" if large_radial_equilibrium_rejected else ("not_run" if not large_radial_equilibrium["exists"] else "review"),
            "value": (
                f"KT={fmt(large_radial_equilibrium['expectedDirectionKT'])}, KQ={fmt(large_radial_equilibrium['absKQFromMx'])}, "
                f"eta0={fmt(large_radial_equilibrium['absEta0'])}, outletReverse={fmt(large_radial_equilibrium['maxOutletReverseFlowPercent'])}%, "
                f"massImbalance={fmt(large_radial_equilibrium['massFlowImbalancePctOfInlet'])}%"
                if large_radial_equilibrium["exists"]
                else ""
            ),
            "limit": "eta0 <= 1, mass imbalance <= 1%, outlet reverse flow <= 5%, and gross KT must be plausible",
            "note": "Large-domain radial equilibrium/backflow-direction diagnostic is rejected; it made loads much worse and did not remove outlet backflow." if large_radial_equilibrium["exists"] else "Run only if the large-domain baseline still lacks a pressure-outlet diagnostic.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "resolve before second-order convergence or DOE/RSO",
            "note": "Use the saved corrected case/data to collect pressure, wall-field, velocity-triangle, and surface moment diagnostics without another solve." if next_gate == "large_domain_stationarywall_case_data_field_audit" else ("Pressure-outlet treatment improved the outlet but did not make a valid seed; broaden the open-water domain before solver continuation." if next_gate == "larger_openwater_domain_5d10d5d_ab" else ("Domain length and rotation sign have now been isolated; pressure-outlet/backflow handling is the next setup variable." if next_gate != "outlet8d_domain_ab" else "Use the same CAESES prop/gearcase geometry and extend only the downstream outlet to isolate the cause.")),
        },
        {
            "rowType": "fallback_gate",
            "name": "larger_5d_10d_5d_domain",
            "status": "after_outlet8d_if_needed",
            "value": "upstream=5D, downstream=10D, outerRadius=5D",
            "limit": "use only if 3D/8D/4D still shows strong outlet reverse flow",
            "note": "This is the broader literature-style domain, but it changes two extra variables and costs more.",
        },
    ]

    output = {
        "status": status,
        "date": "2026-05-31",
        "mrfPhysicsGate": str(MRF_PHYSICS),
        "meshPreflight": str(MESH_PREFLIGHT),
        "firstCfdOperatorCard": str(FIRST_CFD),
        "domainSummary": str(domain_path or ""),
        "domainStep": domain_summary.get("outStep", ""),
        "meshInputStepRemotePath": mesh_preflight.get("meshInputStepRemotePath", ""),
        "meshVolumeMeshPath": mesh_preflight.get("meshVolumeMeshPath") or first_cfd.get("meshVolumeMeshPath", ""),
        "currentDomain": {
            "diameterMm": diameter,
            "upstreamDiameters": upstream_d,
            "downstreamDiameters": downstream_d,
            "outerRadiusDiameters": outer_radius_d,
            "rotorRadiusDiameters": rotor_radius_d,
            "rotorHalfLengthDiameters": rotor_half_d,
        },
        "baselineRun": baseline,
        "reverseAxialRun": reversed_flow,
        "outlet8dRun": outlet8d,
        "negativeOmegaRun": negative_omega,
        "neighborBackflowRun": neighbor_backflow,
        "radialEquilibriumRun": radial_equilibrium,
        "radialEquilibriumInit100Run": radial_init100,
        "largeDomainRadialEquilibriumRun": large_radial_equilibrium,
        "largeDomainStationaryWallInitRun": large_stationarywall_init,
        "checks": {
            "bothAxialDirectionsPhysicallyBlocked": both_directions_bad,
            "currentDownstreamBelowCommonOpenWaterRange": downstream_short,
            "currentUpstreamInCommonOpenWaterRange": upstream_ok,
            "currentOuterRadiusAdequateForFirstAb": outer_ok,
            "currentDomainMeetsLargeOpenwaterTarget": large_domain_current,
            "outlet8dStillBackflowBlocked": outlet8d_still_backflow_blocked,
            "negativeOmegaRejected": negative_omega_rejected,
            "neighborBackflowRejected": neighbor_backflow_rejected,
            "radialEquilibriumImprovedNotPassed": radial_equilibrium_improved_not_passed,
            "radialEquilibriumInit100Rejected": radial_init100_rejected,
            "largeDomainRadialEquilibriumRejected": large_radial_equilibrium_rejected,
            "largeDomainStationaryWallInitBlocked": large_stationarywall_init_blocked,
            "propWallSelectionClean": bool(mrf_gate.get("cleanInstalledLoadAccounting")),
            "readyForDoeRso": False,
        },
        "recommendedFirstAb": {
            "upstreamDiameters": 3.0,
            "downstreamDiameters": 8.0,
            "outerRadiusDiameters": 4.0,
            "rationale": "change downstream outlet placement only; current 4D outlet is below common 7D-10D open-water guidance and both directions show about 60% pressure-outlet reverse flow",
        },
        "fallbackAb": {
            "upstreamDiameters": 5.0,
            "downstreamDiameters": 10.0,
            "outerRadiusDiameters": 5.0,
            "rationale": "broader literature-style domain if the isolated downstream extension still leaves strong outlet backflow",
        },
        "localFluentGuideEvidence": {
            "source": str(ROOT / "resources" / "Ansys_Fluent_Users_Guide.pdf"),
            "pressureOutletPages": [1394, 1395, 1396, 1506],
            "finding": "Fluent documents radial-equilibrium pressure distribution for turbomachinery outlet swirl and recommends From Neighboring Cell or Direction Vector when pressure-outlet backflow is tangential to the boundary.",
        },
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
        "sourceReferences": SOURCE_REFERENCES,
        "industryDecision": (
            "The current 5D upstream, 10D downstream, and 5D radial domain already meets the common open-water starting envelope. "
            "Because both axial directions still give blocked coefficients and about 60% pressure-outlet reverse flow while load accounting is clean, "
            "do not build another larger domain or continue to second-order. The next industry-standard setup check is a bounded pressure-outlet/backflow treatment A/B on the same large mesh using From Neighboring Cell plus Fluent radial-equilibrium pressure distribution for the swirling wake."
            if large_domain_current and both_directions_bad
            else (
                "The current CFD blocker is no longer CAESES geometry, prop-wall selection, or axial sign. "
                "With clean load accounting and both axial directions giving impossible efficiency plus about 60% pressure-outlet backflow, "
                "the industry-standard next step is a controlled open-water domain/boundary A/B. "
                "Because the current 3D upstream and 4D outer radius are usable first-pass values but the 4D downstream outlet is short versus common 7D-10D practice, "
                "extend only the downstream outlet to 8D first, then remesh and rerun the first-order MRF initializer before any second-order convergence or DOE/RSO."
                if not outlet8d["exists"]
                else (
                    "Fluent radial-equilibrium outlet treatment is directionally useful for the swirling propeller wake, reducing outlet reverse flow far below the 8D baseline, but the 100-iteration initializer still has eta0 > 1, mass imbalance above 1%, strong limiter activity, and implausibly high KT. Do not continue this case or release DOE/RSO; broaden the open-water domain to 5D upstream, 10D downstream, and 5D outer radius before another MRF seed attempt."
                    if radial_init100["exists"]
                    else "the 8D outlet A/B did not remove the pressure-outlet backflow, and the negative-omega A/B made the physics worse. The next setup variable is Fluent pressure-outlet/backflow treatment for a swirling propeller wake, not another geometry edit."
                )
            )
        ),
    }
    if status == "CURRENT_BRANCH_OUTLET_DOMAIN_DIAGNOSTIC_READY_FIELD_AUDIT_FROM_CHECKPOINT":
        output["industryDecision"] = (
            "The current 5D upstream, 10D downstream, and 5D radial domain is already in the common open-water envelope. "
            "The corrected stationary-wall initializer and the large-domain radial-equilibrium/backflow diagnostic are both rejected, "
            "while prop-wall/load accounting is clean. Do not build another domain or continue to second-order yet. "
            "The next diagnostic-driven step is a zero-iteration case-data field audit from the saved corrected checkpoint to inspect pressure loading, wall-field diagnostics, velocity triangles, and surface moment decomposition before spending another solve."
        )

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Outlet/Domain Diagnostic - 2026-05-31",
        "",
        f"Status: `{status}`",
        "",
        "## Current Evidence",
        "",
        f"- MRF physics gate: `{MRF_PHYSICS}`",
        f"- Domain summary: `{domain_path}`",
        f"- Current domain: upstream `{fmt(upstream_d)}D`, downstream `{fmt(downstream_d)}D`, outer radius `{fmt(outer_radius_d)}D`",
        f"- Baseline direction `{baseline['axialFlowDirection']}`: KT `{fmt(baseline['expectedDirectionKT'])}`, KQ `{fmt(baseline['absKQFromMx'])}`, eta0 `{fmt(baseline['absEta0'])}`, outlet reverse flow `{fmt(baseline['maxOutletReverseFlowPercent'])}%`",
        f"- Reversed axial direction `{reversed_flow['axialFlowDirection']}`: KT `{fmt(reversed_flow['expectedDirectionKT'])}`, KQ `{fmt(reversed_flow['absKQFromMx'])}`, eta0 `{fmt(reversed_flow['absEta0'])}`, outlet reverse flow `{fmt(reversed_flow['maxOutletReverseFlowPercent'])}%`",
        f"- 8D downstream initializer: KT `{fmt(outlet8d['expectedDirectionKT'])}`, KQ `{fmt(outlet8d['absKQFromMx'])}`, eta0 `{fmt(outlet8d['absEta0'])}`, outlet reverse flow `{fmt(outlet8d['maxOutletReverseFlowPercent'])}%`",
        f"- Negative omega diagnostic: KT `{fmt(negative_omega['expectedDirectionKT'])}`, KQ `{fmt(negative_omega['absKQFromMx'])}`, eta0 `{fmt(negative_omega['absEta0'])}`, outlet reverse flow `{fmt(negative_omega['maxOutletReverseFlowPercent'])}%`",
        f"- From Neighboring Cell backflow diagnostic: KT `{fmt(neighbor_backflow['expectedDirectionKT'])}`, KQ `{fmt(neighbor_backflow['absKQFromMx'])}`, eta0 `{fmt(neighbor_backflow['absEta0'])}`, outlet reverse flow `{fmt(neighbor_backflow['maxOutletReverseFlowPercent'])}%`",
        f"- Radial-equilibrium 50-iteration diagnostic: KT `{fmt(radial_equilibrium['expectedDirectionKT'])}`, KQ `{fmt(radial_equilibrium['absKQFromMx'])}`, eta0 `{fmt(radial_equilibrium['absEta0'])}`, outlet reverse flow `{fmt(radial_equilibrium['maxOutletReverseFlowPercent'])}%`",
        f"- Radial-equilibrium 100-iteration initializer: KT `{fmt(radial_init100['expectedDirectionKT'])}`, KQ `{fmt(radial_init100['absKQFromMx'])}`, eta0 `{fmt(radial_init100['absEta0'])}`, outlet reverse flow `{fmt(radial_init100['maxOutletReverseFlowPercent'])}%`, mass imbalance `{fmt(radial_init100['massFlowImbalancePctOfInlet'])}%`",
        f"- Large-domain radial-equilibrium 50-iteration diagnostic: KT `{fmt(large_radial_equilibrium['expectedDirectionKT'])}`, KQ `{fmt(large_radial_equilibrium['absKQFromMx'])}`, eta0 `{fmt(large_radial_equilibrium['absEta0'])}`, outlet reverse flow `{fmt(large_radial_equilibrium['maxOutletReverseFlowPercent'])}%`, mass imbalance `{fmt(large_radial_equilibrium['massFlowImbalancePctOfInlet'])}%`",
        "",
        "## Decision",
        "",
        output["industryDecision"],
        "",
        "## Next Command",
        "",
        "```powershell",
        next_command,
        "```",
        "",
        "Run only the listed bounded diagnostic next. Do not continue to second-order convergence or DOE/RSO until the pressure-outlet reverse-flow and coefficient sanity gates pass. Use `floor(elements / 60000)`, capped at 12 cores.",
        "",
        "## References Checked",
        "",
    ]
    for ref in SOURCE_REFERENCES:
        lines.append(f"- [{ref['label']}]({ref['url']}): {ref['note']}")
    lines += [
        "",
        "## Rows",
        "",
        "| Row | Name | Status | Value |",
        "|---|---|---|---|",
    ]
    for row in rows:
        value = str(row["value"]).replace("|", "\\|")
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{value}` |")
    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Outlet/Domain A/B Gate"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "The current CAESES44 installed branch now routes failed first-order MRF physics to "
                + f"`{OUT_STEM.with_suffix('.md')}`. Both axial-flow directions still show impossible eta0 and about 60% pressure-outlet backflow after prop-wall/load accounting cleanup, so the next gated experiment is a controlled open-water outlet/domain A/B: keep the accepted CAESES prop and gearcase geometry, keep the rotor region unchanged, extend the downstream outlet from 4D to 8D, remesh, rebuild preflight, and rerun the first-order MRF initializer before any second-order convergence or DOE/RSO.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": status, "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
