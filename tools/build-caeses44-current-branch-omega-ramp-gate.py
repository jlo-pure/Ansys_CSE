import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_OMEGA_RAMP_GATE_20260604"

MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"

FULL_OMEGA = 159.174027781883
DIAMETER_M = 0.381
INLET_MS = 12.96416


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest(pattern):
    candidates = sorted(MRF_ROOT.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def fraction_from_run_dir(path):
    match = re.search(r"_omega(?P<label>\d{3}(?:p\d+)?)_", path.parent.name)
    if not match:
        match = re.search(r"_lowomega(?P<label>\d{3})_", path.parent.name)
    if not match:
        return None
    label = match.group("label")
    if "p" in label:
        whole, frac = label.split("p", 1)
        percent = float(f"{int(whole)}.{frac}")
    else:
        percent = float(int(label))
    return percent / 100.0


def discover_trace_rows():
    rows = []
    seen = set()
    patterns = [
        "caeses44_current_branch_lowomega*_ibf_iter001_wallonly_meshfresh_*/openprop_pyfluent_mrf_summary.json",
        "caeses44_current_branch_omega*_ibf_iter001_wallonly_meshfresh_*/openprop_pyfluent_mrf_summary.json",
    ]
    for pattern in patterns:
        for path in sorted(MRF_ROOT.glob(pattern)):
            fraction = fraction_from_run_dir(path)
            if fraction is None:
                continue
            key = round(fraction, 10)
            if key in seen:
                continue
            latest_path = latest(f"{path.parent.name}/openprop_pyfluent_mrf_summary.json")
            if latest_path:
                rows.append(compact(latest_path, fraction))
                seen.add(key)
    return sorted(rows, key=lambda row: row["fraction"])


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


def fraction_percent_label(fraction):
    percent = fraction * 100.0
    if abs(percent - round(percent)) < 1.0e-9:
        return f"{int(round(percent)):03d}"
    text = f"{percent:.8f}".rstrip("0").rstrip(".")
    whole, frac = text.split(".")
    return f"{int(whole):03d}p{frac}"


def fraction_display_label(fraction):
    percent = fraction * 100.0
    if abs(percent - round(percent)) < 1.0e-9:
        return f"{int(round(percent))}%"
    return f"{percent:.6f}".rstrip("0").rstrip(".") + "%"


def ps_escape(value):
    return str(value).replace("'", "''")


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def mesh_remote_path(mesh_preflight):
    path = (
        mesh_preflight.get("meshVolumeMeshPath")
        or mesh_preflight.get("meshRemotePath")
        or mesh_preflight.get("remoteMeshPath")
    )
    if path:
        return path
    return (
        r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke"
        r"\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001"
        r"\op_0057_volume_mesh.msh.h5"
    )


def advance_ratio_for_omega(omega_rad_s):
    return INLET_MS / ((omega_rad_s / (2.0 * 3.141592653589793)) * DIAMETER_M)


def run_command(mesh_preflight, fraction):
    element_count = (
        mesh_preflight.get("meshElementCount")
        or ((mesh_preflight.get("meshTranscriptMetrics") or {}).get("cellCount"))
        or 6944356
    )
    omega = FULL_OMEGA * fraction
    advance_ratio = advance_ratio_for_omega(omega)
    fraction_label = fraction_percent_label(fraction)
    return (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mesh_remote_path(mesh_preflight))}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        f"-OmegaRadS {omega:.12g} "
        f"-AdvanceRatio {advance_ratio:.12g} "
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
        f"-RunId caeses44_current_branch_omega{fraction_label}_ibf_iter001_wallonly_meshfresh_20260604_001 "
        "-PassThru"
    )


def compact(summary_path, fraction):
    summary = read_json(summary_path)
    reports = summary.get("reports") or {}
    coeffs = summary.get("forceMomentCoefficients") or {}
    installed = reports.get("installedLoadAccounting") or {}
    topology = installed.get("installedLoadTopologyGate") or {}
    return {
        "fraction": fraction,
        "summaryPath": str(summary_path or ""),
        "success": summary.get("success") is True,
        "errors": list(summary.get("errors") or []),
        "omegaRadS": as_float(summary.get("omegaRadS")),
        "advanceRatio": as_float(summary.get("advanceRatio")),
        "expectedDirectionKT": as_float(coeffs.get("expectedDirectionKT")),
        "absKQFromMx": as_float(coeffs.get("absKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "thrustAlongExpectedDirectionN": as_float(coeffs.get("thrustAlongExpectedDirectionN")),
        "momentXNm": as_float(coeffs.get("momentXNm")),
        "massFlowImbalancePctOfInlet": as_float(reports.get("massFlowImbalancePctOfInlet")),
        "installedLoadTopologyPass": topology.get("pass") is True,
        "installedLoadTopologyDecision": topology.get("decision"),
    }


def pass_screen(row):
    thrust = row.get("thrustAlongExpectedDirectionN")
    positive_thrust_coefficients_ok = True
    if thrust is not None and thrust > 0.0:
        positive_thrust_coefficients_ok = bool(
            row.get("expectedDirectionKT") is not None
            and row.get("absEta0") is not None
            and row["expectedDirectionKT"] <= 1.0
            and row["absEta0"] <= 1.0
        )
    return bool(
        row.get("success")
        and not row.get("errors")
        and row.get("installedLoadTopologyPass")
        and row.get("massFlowImbalancePctOfInlet") is not None
        and row["massFlowImbalancePctOfInlet"] <= 5.0
        and positive_thrust_coefficients_ok
    )


def main():
    mesh = read_json(MESH_PREFLIGHT)
    rows_by_fraction = discover_trace_rows()
    bracket = None
    for lower, upper in zip(rows_by_fraction, rows_by_fraction[1:]):
        if pass_screen(lower) and not pass_screen(upper):
            bracket = (lower, upper)

    if bracket:
        lower, upper = bracket
        next_fraction = (lower["fraction"] + upper["fraction"]) / 2.0
        low_label = fraction_percent_label(lower["fraction"])
        high_label = fraction_percent_label(upper["fraction"])
        next_label = fraction_percent_label(next_fraction)
        status = f"CURRENT_BRANCH_OMEGA_RAMP_BRACKETED_{low_label}_PASS_{high_label}_FAIL"
        next_gate = f"omega{next_label}_source_threshold_trace"
        next_command = run_command(mesh, next_fraction)
        decision = (
            f"The current mesh-start ramp is bounded at {fraction_display_label(lower['fraction'])} omega "
            f"but becomes nonphysical at {fraction_display_label(upper['fraction'])} omega. "
            f"Bracket the source-magnitude threshold with a single {fraction_display_label(next_fraction)} "
            "omega iteration before any longer solve or full-RPM continuation."
        )
    elif rows_by_fraction and not pass_screen(rows_by_fraction[0]):
        status = "CURRENT_BRANCH_OMEGA_RAMP_BLOCKED_BELOW_10"
        next_gate = "pressure_source_setup_audit"
        next_command = "Stop omega ramping; inspect pressure/source setup from the current mesh because even 10% omega failed."
        decision = "The lowest discovered omega trace is not stable enough for ramping."
    elif rows_by_fraction and pass_screen(rows_by_fraction[-1]):
        next_fraction = min(rows_by_fraction[-1]["fraction"] * 2.0, 0.50)
        status = f"CURRENT_BRANCH_OMEGA_RAMP_{fraction_percent_label(rows_by_fraction[-1]['fraction'])}_PASS_READY_FOR_{fraction_percent_label(next_fraction)}"
        next_gate = f"omega{fraction_percent_label(next_fraction)}_source_threshold_trace"
        next_command = run_command(mesh, next_fraction)
        decision = (
            f"The {fraction_display_label(rows_by_fraction[-1]['fraction'])} omega trace passes the setup screen; "
            f"continue the bounded ramp with one {fraction_display_label(next_fraction)} omega iteration."
        )
    else:
        status = "CURRENT_BRANCH_OMEGA_RAMP_REVIEW"
        next_gate = "review_omega_ramp_evidence"
        next_command = "Review omega-ramp summaries before any additional Fluent run."
        decision = "The omega-ramp evidence is missing or inconclusive."

    csv_rows = []
    for row in rows_by_fraction:
        csv_rows.append(
            {
                "rowType": "trace",
                "name": f"omega_{fraction_percent_label(row['fraction'])}pct_iter1",
                "status": "pass" if pass_screen(row) else "blocked",
                "value": (
                    f"J={fmt(row.get('advanceRatio'))}, KT={fmt(row.get('expectedDirectionKT'))}, "
                    f"KQ={fmt(row.get('absKQFromMx'))}, eta={fmt(row.get('absEta0'))}, "
                    f"mass={fmt(row.get('massFlowImbalancePctOfInlet'))}%"
                ),
                "limit": "success, no errors, installed-load topology pass, mass imbalance <= 5%, and if thrust-positive then KT <= 1 and eta <= 1",
                "note": row.get("summaryPath"),
            }
        )
    csv_rows.append(
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "one iteration only; no case/data write",
            "note": decision,
        }
    )

    output = {
        "status": status,
        "date": "2026-06-04",
        "omegaRampTraces": rows_by_fraction,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": csv_rows,
        "industryDecision": (
            "This is a bounded startup-source diagnostic. It does not produce open-water performance coefficients "
            "and does not release convergence, second order, DOE, or RSO."
        ),
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), csv_rows)
    lines = [
        "# CAESES44 Current Branch Omega Ramp Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
    ]
    for row in rows_by_fraction:
        lines.append(
            f"- {fraction_display_label(row['fraction'])} omega: J `{fmt(row.get('advanceRatio'))}`, "
            f"KT `{fmt(row.get('expectedDirectionKT'))}`, KQ `{fmt(row.get('absKQFromMx'))}`, "
            f"eta `{fmt(row.get('absEta0'))}`, mass imbalance `{fmt(row.get('massFlowImbalancePctOfInlet'))}%`, "
            f"installed topology pass `{row.get('installedLoadTopologyPass')}`"
        )
    lines += [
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
