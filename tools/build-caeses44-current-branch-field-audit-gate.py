import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_FIELD_AUDIT_GATE_20260601"
FIELD_AUDIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_stationarywall_field_audit_20260601_001"
    / "openprop_pyfluent_mrf_summary.json"
)
FIELD_AUDIT_RERUN_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_stationarywall_field_audit_surface_decomp_20260601_001"
    / "openprop_pyfluent_mrf_summary.json"
)
FIELD_AUDIT_TRUE_PASSAGE_RUN_ID = "caeses44_current_branch_large_domain_stationarywall_field_audit_true_passage_20260602_001"
FIELD_AUDIT_TRUE_PASSAGE_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / FIELD_AUDIT_TRUE_PASSAGE_RUN_ID
    / "openprop_pyfluent_mrf_summary.json"
)
FIELD_AUDIT_PASSAGE_PLANES_RUN_ID = "caeses44_current_branch_large_domain_stationarywall_field_audit_passage_planes_20260602_001"
FIELD_AUDIT_PASSAGE_PLANES_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / FIELD_AUDIT_PASSAGE_PLANES_RUN_ID
    / "openprop_pyfluent_mrf_summary.json"
)
CORRECTED_FLOW_FIELD_AUDIT_RUN_ID = (
    "caeses44_current_branch_large_domain_flipped_direction_field_audit_from_init100_fastreports_20260602_001"
)
CORRECTED_FLOW_FIELD_AUDIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / CORRECTED_FLOW_FIELD_AUDIT_RUN_ID
    / "openprop_pyfluent_mrf_summary.json"
)
FLIPPED_DIRECTION_SETUP_AUDIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_flipped_direction_setup_audit_fast_20260602_001"
    / "openprop_pyfluent_mrf_summary.json"
)
NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_negative_omega_setup_audit_fast_20260602_001"
    / "openprop_pyfluent_mrf_summary.json"
)
NEGATIVE_OMEGA_INITIALIZER_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_negative_omega_mrf_init100_fastreports_20260602_001"
    / "openprop_pyfluent_mrf_summary.json"
)
MINUS_FLOW_NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_minus_flow_negative_omega_setup_audit_fast_20260602_001"
    / "openprop_pyfluent_mrf_summary.json"
)
MINUS_FLOW_NEGATIVE_OMEGA_INITIALIZER_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / "caeses44_current_branch_large_domain_minus_flow_negative_omega_mrf_init100_fastreports_20260602_001"
    / "openprop_pyfluent_mrf_summary.json"
)
FINAL_SIGN_FIELD_AUDIT_RUN_ID = (
    "caeses44_current_branch_large_domain_minus_flow_negative_omega_field_audit_from_init100_fastreports_20260602_001"
)
FINAL_SIGN_FIELD_AUDIT_SUMMARY = (
    ROOT
    / "pyfluent_mrf_runs"
    / FINAL_SIGN_FIELD_AUDIT_RUN_ID
    / "openprop_pyfluent_mrf_summary.json"
)
FINAL_SIGN_FIELD_AUDIT_CASE_REMOTE = (
    r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
    r"\caeses44_current_branch_large_domain_minus_flow_negative_omega_mrf_init100_fastreports_20260602_001"
    r"\op_0057_mrf_smoke.cas.h5"
)
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
LARGE_DOMAIN_MESH_REMOTE = (
    r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke"
    r"\caeses44_current_branch_large_domain_mesh_bl_20260601_001"
    r"\op_0057_volume_mesh.msh.h5"
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def as_float(value):
    if value is None or value == "":
        return None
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


def ps_escape(value):
    return str(value).replace("'", "''")


def vector_component(values, index=0):
    if isinstance(values, (list, tuple)) and len(values) > index:
        return as_float(values[index])
    return None


def sum_surface_moment(native_moments, surfaces, key):
    total = 0.0
    found = False
    for surface in surfaces:
        row = native_moments.get(surface) or {}
        value = as_float(row.get(key))
        if value is not None:
            total += value
            found = True
    return total if found else None


def first_band_row(rows, sample_group, label="blade_50_to_90R"):
    for row in rows or []:
        if row.get("sampleGroup") == sample_group and row.get("label") == label:
            return row
    return {}


def reverse_flow_stats(summary_path):
    text_path = summary_path.parent / "openprop_pyfluent_mrf.stdout.txt"
    text = text_path.read_text(encoding="utf-8", errors="replace") if text_path.exists() else ""
    pattern = re.compile(
        r"Reversed flow on\s+(\d+)\s+faces\s+\(([-+0-9.]+)% area\)\s+of\s+([^\r\n.]+)",
        re.IGNORECASE,
    )
    matches = pattern.findall(text)
    percents = [float(match[1]) for match in matches]
    return {
        "count": len(matches),
        "maxPercent": max(percents) if percents else 0.0,
        "last": matches[-1] if matches else None,
    }


def command_join(parts):
    return " ".join(str(part) for part in parts if str(part).strip())


def choose_summary_path():
    for path in (
        FINAL_SIGN_FIELD_AUDIT_SUMMARY,
        CORRECTED_FLOW_FIELD_AUDIT_SUMMARY,
        FIELD_AUDIT_PASSAGE_PLANES_SUMMARY,
        FIELD_AUDIT_TRUE_PASSAGE_SUMMARY,
        FIELD_AUDIT_RERUN_SUMMARY,
        FIELD_AUDIT_SUMMARY,
    ):
        if path.exists():
            return path
    return FIELD_AUDIT_TRUE_PASSAGE_SUMMARY


def build_rerun_command(run_id=FIELD_AUDIT_PASSAGE_PLANES_RUN_ID):
    case_path = (
        r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
        r"\caeses44_current_branch_large_domain_mrf_stationarywall_init_20260601_001"
        r"\op_0057_mrf_smoke.cas.h5"
    )
    return command_join(
        [
            str(MRF_WRAPPER),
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
            f"-RunId {run_id}",
            "-SkipCaseDataWrite",
            "-SkipLocalCaseDataCopy",
            "-TimeoutSec 5400",
            "-PassThru",
        ]
    )


def build_flipped_direction_setup_audit_command():
    return command_join(
        [
            str(MRF_WRAPPER),
            f"-MeshRemotePath '{ps_escape(LARGE_DOMAIN_MESH_REMOTE)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection plus-x-to-minus-x",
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
            "-RunId caeses44_current_branch_large_domain_flipped_direction_setup_audit_fast_20260602_001",
            "-NoImproveQuality",
            "-FastScreeningReports",
            "-SkipSurfaceMomentDecomposition",
            "-SkipCaseDataWrite",
            "-SkipLocalCaseDataCopy",
            "-TimeoutSec 7200",
            "-PassThru",
        ]
    )


def build_flipped_direction_initializer_command():
    return command_join(
        [
            str(MRF_WRAPPER),
            f"-MeshRemotePath '{ps_escape(LARGE_DOMAIN_MESH_REMOTE)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection plus-x-to-minus-x",
            "-Iterations 100",
            "-ChunkIterations 25",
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
            "-RunId caeses44_current_branch_large_domain_flipped_direction_mrf_init100_fastreports_20260602_001",
            "-NoImproveQuality",
            "-FastScreeningReports",
            "-SkipSurfaceMomentDecomposition",
            "-TimeoutSec 21600",
            "-PassThru",
        ]
    )


def build_negative_omega_setup_audit_command():
    return command_join(
        [
            str(MRF_WRAPPER),
            f"-MeshRemotePath '{ps_escape(LARGE_DOMAIN_MESH_REMOTE)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection plus-x-to-minus-x",
            "-OmegaRadS -159.174027781883",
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
            "-RunId caeses44_current_branch_large_domain_negative_omega_setup_audit_fast_20260602_001",
            "-NoImproveQuality",
            "-FastScreeningReports",
            "-SkipSurfaceMomentDecomposition",
            "-SkipCaseDataWrite",
            "-SkipLocalCaseDataCopy",
            "-TimeoutSec 7200",
            "-PassThru",
        ]
    )


def build_negative_omega_initializer_command():
    return command_join(
        [
            str(MRF_WRAPPER),
            f"-MeshRemotePath '{ps_escape(LARGE_DOMAIN_MESH_REMOTE)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection plus-x-to-minus-x",
            "-OmegaRadS -159.174027781883",
            "-Iterations 100",
            "-ChunkIterations 25",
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
            "-RunId caeses44_current_branch_large_domain_negative_omega_mrf_init100_fastreports_20260602_001",
            "-NoImproveQuality",
            "-FastScreeningReports",
            "-SkipSurfaceMomentDecomposition",
            "-TimeoutSec 21600",
            "-PassThru",
        ]
    )


def build_minus_flow_negative_omega_setup_audit_command():
    return command_join(
        [
            str(MRF_WRAPPER),
            f"-MeshRemotePath '{ps_escape(LARGE_DOMAIN_MESH_REMOTE)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection minus-x-to-plus-x",
            "-OmegaRadS -159.174027781883",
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
            "-RunId caeses44_current_branch_large_domain_minus_flow_negative_omega_setup_audit_fast_20260602_001",
            "-NoImproveQuality",
            "-FastScreeningReports",
            "-SkipSurfaceMomentDecomposition",
            "-SkipCaseDataWrite",
            "-SkipLocalCaseDataCopy",
            "-TimeoutSec 7200",
            "-PassThru",
        ]
    )


def build_minus_flow_negative_omega_initializer_command():
    return command_join(
        [
            str(MRF_WRAPPER),
            f"-MeshRemotePath '{ps_escape(LARGE_DOMAIN_MESH_REMOTE)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection minus-x-to-plus-x",
            "-OmegaRadS -159.174027781883",
            "-Iterations 100",
            "-ChunkIterations 25",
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
            "-RunId caeses44_current_branch_large_domain_minus_flow_negative_omega_mrf_init100_fastreports_20260602_001",
            "-NoImproveQuality",
            "-FastScreeningReports",
            "-SkipSurfaceMomentDecomposition",
            "-TimeoutSec 21600",
            "-PassThru",
        ]
    )


def build_final_sign_field_audit_command():
    return command_join(
        [
            str(MRF_WRAPPER),
            f"-CaseDataRemotePath '{ps_escape(FINAL_SIGN_FIELD_AUDIT_CASE_REMOTE)}'",
            "-OperatingPoint outboard_15x23_29mph_1520rpm",
            "-DomainTopology full",
            "-AxialFlowDirection minus-x-to-plus-x",
            "-OmegaRadS -159.174027781883",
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
            f"-RunId {FINAL_SIGN_FIELD_AUDIT_RUN_ID}",
            "-SkipSurfaceMomentDecomposition",
            "-SkipCaseDataWrite",
            "-SkipLocalCaseDataCopy",
            "-TimeoutSec 7200",
            "-PassThru",
        ]
    )


def build_geometry_handedness_audit_command():
    return command_join(
        [
            r"C:\Users\ohara\AppData\Local\Programs\Python\Python313\python.exe",
            r"C:\AI_projects\Ansys_CSE\tools\build-caeses44-geometry-kinematics-audit.py",
            "--control-map-csv",
            r"C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_GEOMETRY_CONTROL_MAP_20260528.csv",
            "--baseline-sign-csv",
            r"C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_BASELINE_EXPLICIT_AXIS_FLOW_REPRODUCTION_20260528.csv",
            "--step",
            r"C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller_final.step",
            "--prop-axis",
            "Z",
            "--output-json",
            r"C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.json",
            "--output-csv",
            r"C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEOMETRY_KINEMATICS_AUDIT_20260601.csv",
        ]
    )


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    summary_path = choose_summary_path()
    summary = read_json(summary_path)
    flipped_setup_summary = read_json(FLIPPED_DIRECTION_SETUP_AUDIT_SUMMARY)
    negative_omega_setup_summary = read_json(NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY)
    negative_omega_initializer_summary = read_json(NEGATIVE_OMEGA_INITIALIZER_SUMMARY)
    minus_flow_negative_omega_setup_summary = read_json(MINUS_FLOW_NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY)
    minus_flow_negative_omega_initializer_summary = read_json(MINUS_FLOW_NEGATIVE_OMEGA_INITIALIZER_SUMMARY)
    reports = summary.get("reports") or {}
    coeffs = summary.get("forceMomentCoefficients") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    loading = reports.get("loadingHealth") or {}
    decomp = reports.get("surfaceMomentDecomposition") or {}
    wall_diag = reports.get("wallFieldDiagnostics") or {}
    velocity_audit = reports.get("velocityTriangleAudit") or {}
    passage_audit = reports.get("passageFieldSampleAudit") or {}
    native = reports.get("nativeForceMomentQueries") or {}
    native_moments = native.get("moments_x") or {}
    decomp_pressure = (decomp.get("combined") or {}).get("pressure") or {}

    prop_surfaces = list(accounting.get("propCoefficientSurfaces") or [])
    pressure_force_x = vector_component(reports.get("pressureForce"), 0)
    viscous_force_x = vector_component(reports.get("viscousForce"), 0)
    total_force_x = vector_component(reports.get("force"), 0)
    decomp_pressure_force_x = vector_component(decomp_pressure.get("forceN"), 0)
    decomp_pressure_moment_x = vector_component(decomp_pressure.get("momentNm"), 0)
    pressure_moment_x = sum_surface_moment(native_moments, prop_surfaces, "pressure-moment-along-axis")
    viscous_moment_x = sum_surface_moment(native_moments, prop_surfaces, "viscous-moment-along-axis")
    total_moment_x = sum_surface_moment(native_moments, prop_surfaces, "total-moment-along-axis")

    y_plus = loading.get("yPlus") or {}
    pressure_stats = loading.get("pressurePa") or {}
    reverse_flow = reverse_flow_stats(summary_path)
    flipped_setup_pass = (
        flipped_setup_summary.get("success") is True
        and flipped_setup_summary.get("iterations") == 0
        and flipped_setup_summary.get("axialFlowDirection") == "plus-x-to-minus-x"
        and not (flipped_setup_summary.get("errors") or [])
    )
    negative_omega_setup_pass = (
        negative_omega_setup_summary.get("success") is True
        and negative_omega_setup_summary.get("iterations") == 0
        and negative_omega_setup_summary.get("axialFlowDirection") == "plus-x-to-minus-x"
        and as_float(negative_omega_setup_summary.get("omegaRadS")) is not None
        and as_float(negative_omega_setup_summary.get("omegaRadS")) < 0.0
        and not (negative_omega_setup_summary.get("errors") or [])
    )
    negative_omega_coeffs = negative_omega_initializer_summary.get("forceMomentCoefficients") or {}
    negative_omega_kt = as_float(negative_omega_coeffs.get("expectedDirectionKT"))
    negative_omega_abs_kq = as_float(negative_omega_coeffs.get("absKQFromMx"))
    negative_omega_abs_eta = as_float(negative_omega_coeffs.get("absEta0"))
    negative_omega_initializer_exists = NEGATIVE_OMEGA_INITIALIZER_SUMMARY.exists()
    negative_omega_initializer_reasonable = (
        negative_omega_initializer_summary.get("success") is True
        and int(negative_omega_initializer_summary.get("iterations") or 0) >= 100
        and negative_omega_kt is not None
        and -1.0 <= negative_omega_kt <= 1.0
        and negative_omega_abs_kq is not None
        and 0.0 < negative_omega_abs_kq <= 0.5
        and negative_omega_abs_eta is not None
        and 0.0 < negative_omega_abs_eta <= 1.0
    )
    minus_flow_negative_omega_setup_pass = (
        minus_flow_negative_omega_setup_summary.get("success") is True
        and minus_flow_negative_omega_setup_summary.get("iterations") == 0
        and minus_flow_negative_omega_setup_summary.get("axialFlowDirection") == "minus-x-to-plus-x"
        and as_float(minus_flow_negative_omega_setup_summary.get("omegaRadS")) is not None
        and as_float(minus_flow_negative_omega_setup_summary.get("omegaRadS")) < 0.0
        and not (minus_flow_negative_omega_setup_summary.get("errors") or [])
    )
    minus_flow_negative_omega_coeffs = (
        minus_flow_negative_omega_initializer_summary.get("forceMomentCoefficients") or {}
    )
    minus_flow_negative_omega_kt = as_float(minus_flow_negative_omega_coeffs.get("expectedDirectionKT"))
    minus_flow_negative_omega_abs_kq = as_float(minus_flow_negative_omega_coeffs.get("absKQFromMx"))
    minus_flow_negative_omega_abs_eta = as_float(minus_flow_negative_omega_coeffs.get("absEta0"))
    minus_flow_negative_omega_initializer_exists = MINUS_FLOW_NEGATIVE_OMEGA_INITIALIZER_SUMMARY.exists()
    minus_flow_negative_omega_initializer_reasonable = (
        minus_flow_negative_omega_initializer_summary.get("success") is True
        and int(minus_flow_negative_omega_initializer_summary.get("iterations") or 0) >= 100
        and minus_flow_negative_omega_kt is not None
        and -1.0 <= minus_flow_negative_omega_kt <= 1.0
        and minus_flow_negative_omega_abs_kq is not None
        and 0.0 < minus_flow_negative_omega_abs_kq <= 0.5
        and minus_flow_negative_omega_abs_eta is not None
        and 0.0 < minus_flow_negative_omega_abs_eta <= 1.0
    )
    prop_reporting_clean = accounting.get("gearcaseIncludedInShaftTorque") is False and len(prop_surfaces) > 0
    pressure_force_fraction = (
        abs(pressure_force_x) / max(abs(total_force_x), 1.0e-12)
        if pressure_force_x is not None and total_force_x is not None
        else None
    )
    pressure_moment_fraction = (
        abs(pressure_moment_x) / max(abs(total_moment_x), 1.0e-12)
        if pressure_moment_x is not None and total_moment_x is not None
        else None
    )
    pressure_dominated = (
        pressure_force_fraction is not None
        and pressure_moment_fraction is not None
        and pressure_force_fraction >= 0.95
        and pressure_moment_fraction >= 0.95
    )
    decomp_needs_rerun = decomp.get("surfaceSet") != "prop_coefficient_walls"
    decomp_force_mismatch = (
        decomp_pressure_force_x is not None
        and pressure_force_x is not None
        and abs(decomp_pressure_force_x - pressure_force_x) / max(abs(pressure_force_x), 1.0e-12) > 0.1
    )
    decomp_moment_mismatch = (
        decomp_pressure_moment_x is not None
        and pressure_moment_x is not None
        and abs(decomp_pressure_moment_x - pressure_moment_x) / max(abs(pressure_moment_x), 1.0e-12) > 0.1
    )
    velocity_bands = velocity_audit.get("bands") or []
    passage_bands = passage_audit.get("bandRows") or []
    passage_plane_velocity_band = first_band_row(velocity_bands, "passage_yz_planes")
    passage_plane_pressure_band = first_band_row(passage_bands, "passage_yz_planes")
    if not passage_plane_velocity_band:
        passage_plane_velocity_band = first_band_row(passage_bands, "passage_yz_planes")
    axial_flow_direction = coeffs.get("axialFlowDirection") or summary.get("axialFlowDirection")
    passage_plane_axial_velocity = as_float(passage_plane_velocity_band.get("axialVelocityAreaWeightedMps"))
    expected_axial_velocity_sign = (
        1.0
        if axial_flow_direction == "minus-x-to-plus-x"
        else -1.0
        if axial_flow_direction == "plus-x-to-minus-x"
        else None
    )
    axial_velocity_sign_mismatch = (
        passage_plane_axial_velocity is not None
        and expected_axial_velocity_sign is not None
        and passage_plane_axial_velocity * expected_axial_velocity_sign < -1.0e-6
    )
    velocity_sample_groups = sorted(
        {row.get("sampleGroup") for row in velocity_bands if row.get("sampleGroup")}
    )
    passage_sample_groups = sorted(
        {row.get("sampleGroup") for row in passage_bands if row.get("sampleGroup")}
    )
    velocity_surface_groups = sorted((velocity_audit.get("sampleGroups") or {}).keys())
    passage_surface_groups = sorted((passage_audit.get("sampleGroups") or {}).keys())
    true_passage_groups = {"rotating_interface", "stationary_interface", "passage_yz_planes"}
    has_true_passage_surfaces = bool(
        true_passage_groups.intersection(velocity_surface_groups)
        or true_passage_groups.intersection(passage_surface_groups)
    )
    has_true_passage_samples = bool(
        true_passage_groups.intersection(velocity_sample_groups)
        or true_passage_groups.intersection(passage_sample_groups)
    )
    velocity_has_only_wall_bands = (
        velocity_audit.get("available") is True
        and bool(velocity_bands)
        and all((row.get("sampleGroup") == "prop_walls_no_slip_reference") for row in velocity_bands)
    )

    if decomp_needs_rerun and not has_true_passage_samples:
        status = "CURRENT_BRANCH_FIELD_AUDIT_NEEDS_SURFACE_DECOMP_PATCH_RERUN"
        next_gate = "rerun_case_data_field_audit_after_surface_decomp_patch"
        next_command = build_rerun_command("caeses44_current_branch_large_domain_stationarywall_field_audit_surface_decomp_20260601_001")
        decision = (
            "The zero-iteration field audit proves clean prop-only reporting and pressure-dominated loads, but the custom "
            "surfaceMomentDecomposition used the broad prop-wall set rather than the cleaned propCoefficientWalls. "
            "The runner has been patched; rerun the same no-iteration case-data audit before another solve so the pressure/moment "
            "decomposition matches the KT/KQ reporting surfaces."
        )
    elif not has_true_passage_samples:
        if has_true_passage_surfaces:
            if summary_path == FIELD_AUDIT_PASSAGE_PLANES_SUMMARY:
                status = "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_PASSAGE_PLANES_NO_BAND_SAMPLES"
                next_gate = "review_passage_plane_creation_failure"
                next_command = (
                    "Review passageSamplingPlaneCreation and field-data surface rows; do not run more CFD iterations "
                    "until the no-iteration audit produces usable passage_yz_planes band rows."
                )
                decision = (
                    "Clean prop-only reporting is proven and the load is pressure dominated. The passage-plane audit "
                    "ran but still produced no usable 0.5R-0.9R passage band rows, so the next step is to review plane "
                    "creation and field-data access rather than repeat the same run."
                )
            else:
                status = "CURRENT_BRANCH_FIELD_AUDIT_NEEDS_PASSAGE_PLANE_RERUN"
                next_gate = "passage_sampling_planes_case_data_audit"
                next_command = build_rerun_command()
                decision = (
                    "Clean prop-only reporting is proven and the load is pressure dominated. The interface-cylinder audit "
                    "included scalar full-domain interface surfaces but produced no usable 0.5R-0.9R passage band rows. "
                    "The runner now creates disk-normal YZ passage sampling planes; rerun the zero-iteration case-data "
                    "audit before any new solve."
                )
        else:
            status = "CURRENT_BRANCH_FIELD_AUDIT_NEEDS_TRUE_PASSAGE_RERUN"
            next_gate = "true_passage_pressure_velocity_audit"
            next_command = build_rerun_command()
            decision = (
                "Clean prop-only reporting is proven and the load is pressure dominated, so this is not a gearcase inclusion "
                "or y+ primary-cause case. The field-audit runner has been patched to include scalar full-domain interface "
                "surfaces in addition to sector interface lists; rerun the zero-iteration case-data audit to sample true "
                "passage/interface pressure and velocity before any new solve."
            )
    else:
        sign_matrix_exhausted = (
            summary_path == FINAL_SIGN_FIELD_AUDIT_SUMMARY
            and minus_flow_negative_omega_initializer_exists
            and not minus_flow_negative_omega_initializer_reasonable
        )
        if sign_matrix_exhausted:
            status = "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_SIGN_MATRIX_EXHAUSTED_READY_FOR_GEOMETRY_HANDEDNESS_AUDIT"
            next_gate = "geometry_pitch_handedness_incidence_audit"
            next_command = build_geometry_handedness_audit_command()
            decision = (
                "The final no-iteration field audit from the least-bad sign case is complete, and the sign matrix is exhausted. "
                f"The final case still has KT/KQ/eta outside the gross open-water sanity gate, pressure-dominated loading, "
                f"and passage-plane axial velocity `{fmt(passage_plane_axial_velocity)}` m/s for requested `{axial_flow_direction}`. "
                "Do not run more CFD. The next action is a current-source geometry audit: verify blade handedness, pressure-side orientation, "
                "spanwise pitch/incidence, pressure reference, wall-motion assignment, and domain setup against the saved CAESES/STEP before "
                "any further MRF solve."
            )
        elif axial_velocity_sign_mismatch:
            if flipped_setup_pass:
                status = "CURRENT_BRANCH_FIELD_AUDIT_READY_FOR_FLIPPED_DIRECTION_INITIALIZER"
                next_gate = "flipped_direction_first_order_initializer"
                next_command = build_flipped_direction_initializer_command()
                decision = (
                    "Clean prop-only reporting is proven and the load is pressure dominated in the old checkpoint. "
                    f"The true passage-plane audit showed axial velocity `{fmt(passage_plane_axial_velocity)}` m/s "
                    f"opposite the requested `{axial_flow_direction}` convention. A fresh-mesh zero-iteration setup "
                    "audit with `plus-x-to-minus-x` passed, so the next diagnostic is a bounded 100-iteration "
                    "first-order initializer using the corrected axial convention. Pass/fail is whether KT/KQ/eta and "
                    "load monitors move into a physically plausible range without reviving large outlet/backflow errors."
                )
            else:
                status = "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_AXIAL_FLOW_SIGN_MISMATCH"
                next_gate = "flipped_direction_zero_iteration_setup_audit"
                next_command = build_flipped_direction_setup_audit_command()
                decision = (
                    "Clean prop-only reporting is proven and the load is pressure dominated. The true passage-plane audit "
                    f"shows axial velocity `{fmt(passage_plane_axial_velocity)}` m/s for axialFlowDirection "
                    f"`{axial_flow_direction}`, which has the opposite sign from the requested convention. "
                    "Do not continue the current first-order checkpoint; run a fresh-mesh zero-iteration setup audit with "
                    "`plus-x-to-minus-x` before any new convergence solve."
                )
        else:
            if (
                minus_flow_negative_omega_initializer_exists
                and not minus_flow_negative_omega_initializer_reasonable
            ):
                status = "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_SIGN_MATRIX_READY_FOR_FINAL_SIGN_FIELD_AUDIT"
                next_gate = "final_sign_case_data_field_audit"
                next_command = build_final_sign_field_audit_command()
                decision = (
                    "All tested first-order sign combinations remain outside the gross open-water coefficient gate. "
                    "The least-bad final sign case is minus-x-to-plus-x with negative omega, but KT is still above the sanity limit. "
                    "Do not run more iterations; run a no-iteration field audit from that checkpoint to inspect passage pressure/velocity "
                    "before pressure-reference, domain, or geometry-incidence changes."
                )
            elif negative_omega_initializer_exists and not negative_omega_initializer_reasonable:
                if minus_flow_negative_omega_setup_pass:
                    status = "CURRENT_BRANCH_FIELD_AUDIT_READY_FOR_MINUS_FLOW_NEGATIVE_OMEGA_INITIALIZER"
                    next_gate = "minus_flow_negative_omega_first_order_initializer"
                    next_command = build_minus_flow_negative_omega_initializer_command()
                    decision = (
                        "Positive omega and plus-x-to-minus-x/negative-omega initializers both produced physically impossible coefficients. "
                        "The remaining sign-combination setup audit passed for minus-x-to-plus-x with negative omega, so run one bounded "
                        "100-iteration first-order initializer to complete the sign matrix before pressure-reference, domain, or geometry changes."
                    )
                else:
                    status = "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_NEGATIVE_OMEGA_INITIALIZER_READY_FOR_REMAINING_SIGN_SETUP_AUDIT"
                    next_gate = "minus_flow_negative_omega_zero_iteration_setup_audit"
                    next_command = build_minus_flow_negative_omega_setup_audit_command()
                    decision = (
                        "Positive omega and plus-x-to-minus-x/negative-omega initializers both produced physically impossible coefficients. "
                        "Before pressure-reference or geometry changes, complete the sign-convention matrix with a no-iteration setup audit for "
                        "minus-x-to-plus-x and negative omega. If that setup is clean, run only a bounded first-order initializer for that final sign case."
                    )
            elif negative_omega_setup_pass:
                status = "CURRENT_BRANCH_FIELD_AUDIT_READY_FOR_NEGATIVE_OMEGA_INITIALIZER"
                next_gate = "negative_omega_first_order_initializer"
                next_command = build_negative_omega_initializer_command()
                decision = (
                    "Clean prop-only reporting is proven and the corrected-flow passage-plane axial sign is internally consistent, "
                    "but positive omega still produced physically impossible pressure loads and negative expected thrust. The no-iteration "
                    "negative-omega setup audit passed, so the next diagnostic is a bounded 100-iteration first-order initializer with "
                    "the same advance direction and negative omega. Accept it only if KT/KQ/eta and load monitors become physically plausible."
                )
            else:
                status = "CURRENT_BRANCH_FIELD_AUDIT_BLOCKED_PRESSURE_LOAD_READY_FOR_NEGATIVE_OMEGA_SETUP_AUDIT"
                next_gate = "negative_omega_zero_iteration_setup_audit"
                next_command = build_negative_omega_setup_audit_command()
                decision = (
                    "Clean prop-only reporting is proven and the load is pressure dominated, so this is not a gearcase inclusion or y+ primary-cause case. "
                    "Use Fluent native reductions as authoritative because the reconstructed face-normal pressure decomposition still does not match the native pressure force/moment. "
                    "The corrected-flow passage-plane axial sign is now internally consistent, but the prop still produces physically impossible pressure loads and negative expected thrust. "
                    "Before any more convergence solve, run a no-iteration setup audit with the same advance direction and negative omega to verify the rotation/handedness convention."
                )

    rows = [
        {
            "rowType": "run",
            "name": "field_audit_summary",
            "status": "pass" if summary.get("success") is True and summary.get("iterations") == 0 else "blocked",
            "value": str(summary_path),
            "limit": "successful zero-iteration case-data restart",
            "note": f"sourceMode={summary.get('sourceMode')}, caseDataWriteSkipped={summary.get('caseDataWriteSkipped')}",
        },
        {
            "rowType": "reporting",
            "name": "clean_prop_coefficient_surfaces",
            "status": "pass" if prop_reporting_clean else "blocked",
            "value": f"count={len(prop_surfaces)}, gearcaseIncludedInShaftTorque={accounting.get('gearcaseIncludedInShaftTorque')}",
            "limit": "gearcase excluded from prop-only KT/KQ surfaces",
            "note": "This rules out stationary nosecone/gearcase inclusion as the current load source.",
        },
        {
            "rowType": "load",
            "name": "open_water_coefficients",
            "status": "blocked",
            "value": f"KT={fmt(as_float(coeffs.get('expectedDirectionKT')))}, KQ={fmt(as_float(coeffs.get('absKQFromMx')))}, eta0={fmt(as_float(coeffs.get('absEta0')))}",
            "limit": "gross KT/KQ/eta must be physically plausible before continuation",
            "note": "KT remains far above the expected open-water envelope.",
        },
        {
            "rowType": "load",
            "name": "pressure_dominance",
            "status": "blocked_pressure_load" if pressure_dominated else "review",
            "value": (
                f"Fx pressure={fmt(pressure_force_x)} N, viscous={fmt(viscous_force_x)} N, fraction={fmt(pressure_force_fraction)}; "
                f"Mx pressure={fmt(pressure_moment_x)} N-m, viscous={fmt(viscous_moment_x)} N-m, fraction={fmt(pressure_moment_fraction)}"
            ),
            "limit": "pressure dominance means y+ is not the primary current blocker",
            "note": "The cleaned prop coefficient surfaces themselves produce the large pressure load.",
        },
        {
            "rowType": "field",
            "name": "wall_pressure_stats",
            "status": "review",
            "value": (
                f"min={fmt(as_float(pressure_stats.get('min')))} Pa, max={fmt(as_float(pressure_stats.get('max')))} Pa, "
                f"mean={fmt(as_float(pressure_stats.get('mean')))} Pa, range={fmt(as_float(loading.get('pressureRangePa')))} Pa"
            ),
            "limit": "diagnostic only",
            "note": "Large negative gauge pressure persists on the prop wall field.",
        },
        {
            "rowType": "mesh",
            "name": "wall_y_plus",
            "status": "accuracy_blocker_not_primary_cause",
            "value": f"p50={fmt(as_float(y_plus.get('p50')))}, p95={fmt(as_float(y_plus.get('p95')))}, max={fmt(as_float(y_plus.get('max')))}, areaWeightedMean={fmt(as_float(y_plus.get('areaWeightedMean')))}",
            "limit": "fix before final accuracy; not enough to explain pressure-dominated 10x thrust alone",
            "note": "Keep y+ as an accuracy gate, not the current root-cause lead.",
        },
        {
            "rowType": "boundary",
            "name": "outlet_reverse_flow",
            "status": "blocked" if reverse_flow["maxPercent"] > 5.0 else "pass",
            "value": f"maxPercent={fmt(reverse_flow['maxPercent'])}, count={reverse_flow['count']}, last={reverse_flow['last']}",
            "limit": "<=5% area for accepted seed",
            "note": "The saved checkpoint remains an outlet/backflow-blocked field.",
        },
        {
            "rowType": "tooling",
            "name": "surface_moment_decomposition_surface_set",
            "status": "needs_rerun" if decomp_needs_rerun else "pass",
            "value": f"surfaceSet={decomp.get('surfaceSet')}, surfaceCount={decomp.get('surfaceCount')}",
            "limit": "must use prop_coefficient_walls for KT/KQ decomposition",
            "note": "The runner patch changes future audits to decompose the cleaned prop coefficient surfaces.",
        },
        {
            "rowType": "tooling",
            "name": "native_vs_reconstructed_pressure_load",
            "status": "limited" if (decomp_force_mismatch or decomp_moment_mismatch) else "pass",
            "value": (
                f"nativePressureFx={fmt(pressure_force_x)} N, reconstructedPressureFx={fmt(decomp_pressure_force_x)} N; "
                f"nativePressureMx={fmt(pressure_moment_x)} N-m, reconstructedPressureMx={fmt(decomp_pressure_moment_x)} N-m"
            ),
            "limit": "reconstructed field-data force/moment should match native reductions before it is used as proof",
            "note": "Use native Fluent reductions for force/moment conclusions until the reconstruction method is corrected.",
        },
        {
            "rowType": "tooling",
            "name": "velocity_passage_sampling",
            "status": "pass" if has_true_passage_samples else "needs_true_passage_audit",
            "value": (
                f"velocityBands={len(velocity_bands)}, passageBands={len(passage_bands)}, "
                f"velocitySurfaceGroups={velocity_surface_groups}, passageSurfaceGroups={passage_surface_groups}, "
                f"velocityBandGroups={velocity_sample_groups}, passageBandGroups={passage_sample_groups}"
            ),
            "limit": "need true passage/interface samples before inferring inflow angle",
            "note": "Interface groups are required because wall no-slip references cannot prove passage velocity or pressure state.",
        },
        {
            "rowType": "field",
            "name": "passage_yz_planes_50_90r",
            "status": "blocked_axial_sign" if axial_velocity_sign_mismatch else "review" if passage_plane_velocity_band else "missing",
            "value": (
                f"Va={fmt(as_float(passage_plane_velocity_band.get('axialVelocityAreaWeightedMps')))} m/s, "
                f"Vtheta={fmt(as_float(passage_plane_velocity_band.get('tangentialVelocityAreaWeightedMps')))} m/s, "
                f"beta={fmt(as_float(passage_plane_velocity_band.get('relativeFlowAngleBetaDeg')))} deg, "
                f"pressureMean={fmt(as_float(passage_plane_pressure_band.get('pressureAreaWeightedMeanPa')))} Pa, "
                f"faces={passage_plane_velocity_band.get('faceCount')}"
            ),
            "limit": "Use passage_yz_planes, not no-slip wall rows, for flow-state diagnostics.",
            "note": "This is the current best no-solve passage diagnostic before more CFD iterations.",
        },
        {
            "rowType": "field",
            "name": "axial_velocity_sign",
            "status": "blocked" if axial_velocity_sign_mismatch else "pass_or_review",
            "value": (
                f"axialFlowDirection={axial_flow_direction}, "
                f"expectedSign={fmt(expected_axial_velocity_sign)}, "
                f"passageVa={fmt(passage_plane_axial_velocity)} m/s"
            ),
            "limit": "passage-plane Va sign must match requested inlet-to-outlet direction",
            "note": "A sign mismatch points to inlet/outlet or axial-flow convention before pressure-reference or geometry tuning.",
        },
        {
            "rowType": "setup",
            "name": "flipped_direction_zero_iteration_setup",
            "status": "pass" if flipped_setup_pass else "missing_or_blocked",
            "value": (
                f"summary={FLIPPED_DIRECTION_SETUP_AUDIT_SUMMARY}; "
                f"success={flipped_setup_summary.get('success')}; "
                f"iterations={flipped_setup_summary.get('iterations')}; "
                f"axialFlowDirection={flipped_setup_summary.get('axialFlowDirection')}"
            ),
            "limit": "fresh mesh, plus-x-to-minus-x, zero iterations, no errors",
            "note": "This proves the corrected boundary convention can be set before running a corrected initializer.",
        },
        {
            "rowType": "setup",
            "name": "negative_omega_zero_iteration_setup",
            "status": "pass" if negative_omega_setup_pass else "missing_or_blocked",
            "value": (
                f"summary={NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY}; "
                f"success={negative_omega_setup_summary.get('success')}; "
                f"iterations={negative_omega_setup_summary.get('iterations')}; "
                f"axialFlowDirection={negative_omega_setup_summary.get('axialFlowDirection')}; "
                f"omegaRadS={fmt(as_float(negative_omega_setup_summary.get('omegaRadS')))}"
            ),
            "limit": "fresh mesh, plus-x-to-minus-x, negative omega, zero iterations, no errors",
            "note": "This proves the negative-omega handedness convention can be set before running a bounded initializer.",
        },
        {
            "rowType": "diagnostic",
            "name": "negative_omega_first_order_initializer",
            "status": (
                "pass" if negative_omega_initializer_reasonable else "blocked" if negative_omega_initializer_exists else "not_run"
            ),
            "value": (
                f"summary={NEGATIVE_OMEGA_INITIALIZER_SUMMARY}; "
                f"KT={fmt(negative_omega_kt)}, KQ={fmt(negative_omega_abs_kq)}, eta0={fmt(negative_omega_abs_eta)}"
            ),
            "limit": "100-iteration first-order diagnostic must have physically plausible gross KT/KQ/eta",
            "note": "Negative omega with plus-x-to-minus-x did not remove the pressure-load/handedness blocker.",
        },
        {
            "rowType": "setup",
            "name": "minus_flow_negative_omega_zero_iteration_setup",
            "status": "pass" if minus_flow_negative_omega_setup_pass else "missing_or_blocked",
            "value": (
                f"summary={MINUS_FLOW_NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY}; "
                f"success={minus_flow_negative_omega_setup_summary.get('success')}; "
                f"iterations={minus_flow_negative_omega_setup_summary.get('iterations')}; "
                f"axialFlowDirection={minus_flow_negative_omega_setup_summary.get('axialFlowDirection')}; "
                f"omegaRadS={fmt(as_float(minus_flow_negative_omega_setup_summary.get('omegaRadS')))}"
            ),
            "limit": "fresh mesh, minus-x-to-plus-x, negative omega, zero iterations, no errors",
            "note": "This is the remaining sign-combination setup audit before a final bounded initializer.",
        },
        {
            "rowType": "diagnostic",
            "name": "minus_flow_negative_omega_first_order_initializer",
            "status": (
                "pass"
                if minus_flow_negative_omega_initializer_reasonable
                else "blocked"
                if minus_flow_negative_omega_initializer_exists
                else "not_run"
            ),
            "value": (
                f"summary={MINUS_FLOW_NEGATIVE_OMEGA_INITIALIZER_SUMMARY}; "
                f"KT={fmt(minus_flow_negative_omega_kt)}, "
                f"KQ={fmt(minus_flow_negative_omega_abs_kq)}, "
                f"eta0={fmt(minus_flow_negative_omega_abs_eta)}"
            ),
            "limit": "100-iteration first-order diagnostic must have physically plausible gross KT/KQ/eta",
            "note": "This was the final sign-matrix initializer; if blocked, stop sign testing.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "run before more CFD iterations",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-01",
        "fieldAuditSummary": str(summary_path),
        "success": summary.get("success"),
        "sourceMode": summary.get("sourceMode"),
        "iterations": summary.get("iterations"),
        "propReportingClean": prop_reporting_clean,
        "pressureDominated": pressure_dominated,
        "surfaceMomentDecompositionNeedsRerun": decomp_needs_rerun,
        "surfaceMomentDecompositionForceMismatch": decomp_force_mismatch,
        "surfaceMomentDecompositionMomentMismatch": decomp_moment_mismatch,
        "velocityHasOnlyWallBands": velocity_has_only_wall_bands,
        "hasTruePassageSurfaces": has_true_passage_surfaces,
        "hasTruePassageSamples": has_true_passage_samples,
        "velocitySampleGroups": velocity_sample_groups,
        "passageSampleGroups": passage_sample_groups,
        "velocitySurfaceGroups": velocity_surface_groups,
        "passageSurfaceGroups": passage_surface_groups,
        "passagePlaneVelocityBand": passage_plane_velocity_band,
        "passagePlanePressureBand": passage_plane_pressure_band,
        "axialFlowDirection": axial_flow_direction,
        "passagePlaneAxialVelocityMps": passage_plane_axial_velocity,
        "expectedAxialVelocitySign": expected_axial_velocity_sign,
        "axialVelocitySignMismatch": axial_velocity_sign_mismatch,
        "flippedDirectionSetupAuditSummary": str(FLIPPED_DIRECTION_SETUP_AUDIT_SUMMARY),
        "flippedDirectionSetupPass": flipped_setup_pass,
        "negativeOmegaSetupAuditSummary": str(NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY),
        "negativeOmegaSetupPass": negative_omega_setup_pass,
        "negativeOmegaInitializerSummary": str(NEGATIVE_OMEGA_INITIALIZER_SUMMARY),
        "negativeOmegaInitializerExists": negative_omega_initializer_exists,
        "negativeOmegaInitializerReasonable": negative_omega_initializer_reasonable,
        "minusFlowNegativeOmegaSetupAuditSummary": str(MINUS_FLOW_NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY),
        "minusFlowNegativeOmegaSetupPass": minus_flow_negative_omega_setup_pass,
        "minusFlowNegativeOmegaInitializerSummary": str(MINUS_FLOW_NEGATIVE_OMEGA_INITIALIZER_SUMMARY),
        "minusFlowNegativeOmegaInitializerExists": minus_flow_negative_omega_initializer_exists,
        "minusFlowNegativeOmegaInitializerReasonable": minus_flow_negative_omega_initializer_reasonable,
        "coefficients": coeffs,
        "pressureForceX": pressure_force_x,
        "viscousForceX": viscous_force_x,
        "pressureMomentX": pressure_moment_x,
        "viscousMomentX": viscous_moment_x,
        "decompPressureForceX": decomp_pressure_force_x,
        "decompPressureMomentX": decomp_pressure_moment_x,
        "pressureForceFraction": pressure_force_fraction,
        "pressureMomentFraction": pressure_moment_fraction,
        "yPlus": y_plus,
        "pressureStatsPa": pressure_stats,
        "reverseFlow": reverse_flow,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "industryDecision": decision,
        "rows": rows,
    }
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Field Audit Gate - 2026-06-01",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Key Evidence",
        "",
        f"- Field audit: `{summary_path}`",
        f"- Coefficients: KT `{fmt(as_float(coeffs.get('expectedDirectionKT')))}`, KQ `{fmt(as_float(coeffs.get('absKQFromMx')))}`, eta0 `{fmt(as_float(coeffs.get('absEta0')))}`",
        f"- Clean prop coefficient surfaces: `{len(prop_surfaces)}`; gearcase included in shaft torque: `{accounting.get('gearcaseIncludedInShaftTorque')}`",
        f"- Prop force split: pressure `{fmt(pressure_force_x)}` N, viscous `{fmt(viscous_force_x)}` N",
        f"- Prop torque split: pressure `{fmt(pressure_moment_x)}` N-m, viscous `{fmt(viscous_moment_x)}` N-m",
        f"- y+: p50 `{fmt(as_float(y_plus.get('p50')))}`, p95 `{fmt(as_float(y_plus.get('p95')))}`, max `{fmt(as_float(y_plus.get('max')))}`",
        f"- Outlet reverse flow: max `{fmt(reverse_flow['maxPercent'])}%`",
        f"- Velocity surface groups: `{velocity_surface_groups}`; passage surface groups: `{passage_surface_groups}`",
        f"- Velocity band groups: `{velocity_sample_groups}`; passage band groups: `{passage_sample_groups}`",
        f"- Passage 50-90R: Va `{fmt(as_float(passage_plane_velocity_band.get('axialVelocityAreaWeightedMps')))}` m/s, beta `{fmt(as_float(passage_plane_velocity_band.get('relativeFlowAngleBetaDeg')))}` deg, pressure mean `{fmt(as_float(passage_plane_pressure_band.get('pressureAreaWeightedMeanPa')))}` Pa",
        f"- Axial sign check: requested `{axial_flow_direction}`, expected sign `{fmt(expected_axial_velocity_sign)}`, mismatch `{axial_velocity_sign_mismatch}`",
        f"- Flipped-direction setup audit: pass `{flipped_setup_pass}`, summary `{FLIPPED_DIRECTION_SETUP_AUDIT_SUMMARY}`",
        f"- Negative-omega setup audit: pass `{negative_omega_setup_pass}`, summary `{NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY}`",
        f"- Negative-omega initializer: exists `{negative_omega_initializer_exists}`, reasonable `{negative_omega_initializer_reasonable}`, KT `{fmt(negative_omega_kt)}`, KQ `{fmt(negative_omega_abs_kq)}`, eta0 `{fmt(negative_omega_abs_eta)}`",
        f"- Minus-flow negative-omega setup audit: pass `{minus_flow_negative_omega_setup_pass}`, summary `{MINUS_FLOW_NEGATIVE_OMEGA_SETUP_AUDIT_SUMMARY}`",
        f"- Minus-flow negative-omega initializer: exists `{minus_flow_negative_omega_initializer_exists}`, reasonable `{minus_flow_negative_omega_initializer_reasonable}`, KT `{fmt(minus_flow_negative_omega_kt)}`, KQ `{fmt(minus_flow_negative_omega_abs_kq)}`, eta0 `{fmt(minus_flow_negative_omega_abs_eta)}`",
        "",
        "## Next Command",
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
        value = str(row["value"]).replace("|", "\\|")
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{value}` |")
    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    print(json.dumps({"status": status, "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
