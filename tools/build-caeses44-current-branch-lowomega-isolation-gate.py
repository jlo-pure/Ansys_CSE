import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_LOWOMEGA_ISOLATION_GATE_20260604"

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


def ps_escape(value):
    return str(value).replace("'", "''")


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def coeffs(summary):
    return summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}


def compact(summary_path):
    summary = read_json(summary_path)
    c = coeffs(summary)
    reports = summary.get("reports") or {}
    setup_methods = ((summary.get("setupState") or {}).get("solutionMethods") or {})
    return {
        "summaryPath": str(summary_path or ""),
        "success": summary.get("success") is True,
        "iterations": int(summary.get("iterations") or 0),
        "caseDataPath": summary.get("caseDataPath"),
        "omegaRadS": as_float(summary.get("omegaRadS")),
        "nRevS": as_float(summary.get("nRevS")),
        "advanceRatio": as_float(summary.get("advanceRatio")),
        "inletVelocityMS": as_float(summary.get("inletVelocityMS")),
        "pressureVelocityCouplingRequest": summary.get("pressureVelocityCouplingRequest"),
        "pressureVelocityCouplingApplied": (setup_methods.get("p_v_coupling") or {}).get("flow_scheme"),
        "implicitBodyforceTreatmentApplied": (setup_methods.get("expert") or {}).get("implicit_bodyforce_treatment"),
        "outletBackflowDirectionMethod": summary.get("outletBackflowDirectionMethod"),
        "thrustAlongExpectedDirectionN": as_float(c.get("thrustAlongExpectedDirectionN")),
        "momentXNm": as_float(c.get("momentXNm")),
        "expectedDirectionKT": as_float(c.get("expectedDirectionKT")),
        "absKQFromMx": as_float(c.get("absKQFromMx")),
        "absEta0": as_float(c.get("absEta0")),
        "massFlowInlet": as_float(reports.get("massFlowInlet")),
        "massFlowOutlet": as_float(reports.get("massFlowOutlet")),
        "massFlowImbalanceAbs": as_float(reports.get("massFlowImbalanceAbs")),
        "massFlowImbalancePctOfInlet": as_float(reports.get("massFlowImbalancePctOfInlet")),
        "pressureForceX": (reports.get("pressureForce") or [None])[0],
        "viscousForceX": (reports.get("viscousForce") or [None])[0],
        "installedLoadTopologyPass": (
            ((reports.get("installedLoadAccounting") or {}).get("installedLoadTopologyGate") or {}).get("pass")
        ),
        "installedLoadTopologyDecision": (
            ((reports.get("installedLoadAccounting") or {}).get("installedLoadTopologyGate") or {}).get("decision")
        ),
        "propCoefficientSurfaceMode": (reports.get("installedLoadAccounting") or {}).get("propCoefficientSurfaceMode"),
    }


def nonphysical(row, use_coefficients=True):
    coefficient_bad = bool(
        use_coefficients
        and (
            (row.get("expectedDirectionKT") is not None and abs(row["expectedDirectionKT"]) > 1.0)
            or (row.get("absEta0") is not None and row["absEta0"] > 1.0)
        )
    )
    return bool(
        coefficient_bad
        or (
            row.get("massFlowImbalancePctOfInlet") is not None
            and row["massFlowImbalancePctOfInlet"] > 5.0
        )
    )


def ratio(numerator, denominator):
    if numerator is None or denominator in (None, 0.0):
        return None
    return numerator / denominator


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
    n_rev_s = omega_rad_s / (2.0 * 3.141592653589793)
    return INLET_MS / (n_rev_s * DIAMETER_M)


def build_omega_ramp_command(mesh_preflight, fraction=0.25):
    element_count = (
        mesh_preflight.get("meshElementCount")
        or ((mesh_preflight.get("meshTranscriptMetrics") or {}).get("cellCount"))
        or 6944356
    )
    omega = FULL_OMEGA * fraction
    advance_ratio = advance_ratio_for_omega(omega)
    fraction_label = f"{int(round(fraction * 100)):03d}"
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


def build_inventory_command(low):
    case_data = low.get("caseDataPath") or (
        r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
        r"\caeses44_current_branch_lowomega010_ibf_iter001_20260604_001"
        r"\op_0057_mrf_smoke.cas.h5"
    )
    return (
        f"{MRF_WRAPPER} "
        f"-CaseDataRemotePath '{ps_escape(case_data)}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-OmegaRadS 15.9174027782 "
        "-AdvanceRatio 13.4315789474 "
        "-InletVelocityMS '12.96416' "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 0 "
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
        "-ElementCount 6944356 "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipMeshCheckAfterReadCaseData "
        "-SkipCaseDataWrite "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 3600 "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        "-RunId caeses44_current_branch_lowomega010_case_data_inventory_20260604_001 "
        "-PassThru"
    )


def main():
    full_path = latest(
        "caeses44_current_branch_stabilized_simple_ibf_iter001_*/openprop_pyfluent_mrf_summary.json"
    )
    low_path = latest(
        "caeses44_current_branch_lowomega010_ibf_iter001_*/openprop_pyfluent_mrf_summary.json"
    )
    full = compact(full_path)
    low = compact(low_path)
    mesh = read_json(MESH_PREFLIGHT)
    full_bad = nonphysical(full)
    low_bad = nonphysical(low, use_coefficients=False)
    thrust_ratio = ratio(low.get("thrustAlongExpectedDirectionN"), full.get("thrustAlongExpectedDirectionN"))
    mass_ratio = ratio(low.get("massFlowImbalancePctOfInlet"), full.get("massFlowImbalancePctOfInlet"))
    omega_ratio = ratio(low.get("omegaRadS"), full.get("omegaRadS"))
    next_command = build_inventory_command(low)

    if full_bad and low_bad:
        status = "CURRENT_BRANCH_LOWOMEGA_ISOLATION_PARTIAL_SOURCE_SENSITIVITY_STILL_BLOCKED"
        next_gate = "lowomega_case_data_boundary_interface_inventory"
        decision = (
            "Reducing omega to 10% greatly reduces the one-iteration load and mass imbalance, so MRF source magnitude "
            "is involved, but the low-omega case is still not acceptable. Do a no-iteration case-data inventory of "
            "the low-omega checkpoint before any more iterations."
        )
    elif full_bad and not low_bad:
        status = "CURRENT_BRANCH_LOWOMEGA_ISOLATION_PASS_READY_FOR_OMEGA_RAMP"
        next_gate = "bounded_omega_ramp_trace"
        next_command = build_omega_ramp_command(mesh, fraction=0.25)
        decision = (
            "The 10% omega trace has acceptable one-iteration mass balance, so run a bounded 25% omega ramp step "
            "from the current mesh. Low-RPM KT/eta are not physical open-water acceptance metrics here because the "
            "advance ratio is very high."
        )
    else:
        status = "CURRENT_BRANCH_LOWOMEGA_ISOLATION_INCONCLUSIVE_REVIEW"
        next_gate = "review_lowomega_isolation_evidence"
        next_command = "Review full-omega and low-omega summaries before running another Fluent diagnostic."
        decision = "The low-omega isolation evidence is missing or does not match expected gate inputs."

    rows = [
        {
            "rowType": "trace",
            "name": "full_omega_iter1",
            "status": "blocked" if full_bad else "pass",
            "value": (
                f"omega={fmt(full.get('omegaRadS'))}, thrust={fmt(full.get('thrustAlongExpectedDirectionN'))} N, "
                f"KT={fmt(full.get('expectedDirectionKT'))}, eta={fmt(full.get('absEta0'))}, "
                f"mass={fmt(full.get('massFlowImbalancePctOfInlet'))}%"
            ),
            "limit": "one-iteration setup screen, not convergence",
            "note": full.get("summaryPath"),
        },
        {
            "rowType": "trace",
            "name": "low_omega_iter1",
            "status": "blocked" if low_bad else "pass",
            "value": (
                f"omega={fmt(low.get('omegaRadS'))}, thrust={fmt(low.get('thrustAlongExpectedDirectionN'))} N, "
                f"KT={fmt(low.get('expectedDirectionKT'))}, eta={fmt(low.get('absEta0'))}, "
                f"mass={fmt(low.get('massFlowImbalancePctOfInlet'))}%"
            ),
            "limit": "mass imbalance <= 5%; KT/eta not used as a physical low-RPM acceptance metric",
            "note": low.get("summaryPath"),
        },
        {
            "rowType": "comparison",
            "name": "low_vs_full_omega",
            "status": "partial_sensitivity",
            "value": (
                f"omegaRatio={fmt(omega_ratio)}, thrustRatio={fmt(thrust_ratio)}, massImbalanceRatio={fmt(mass_ratio)}"
            ),
            "limit": "diagnostic trend only",
            "note": "Dimensional load and mass imbalance respond strongly to omega reduction, but do not pass.",
        },
        {
            "rowType": "accounting",
            "name": "installed_load_topology",
            "status": "pass" if low.get("installedLoadTopologyPass") else "review",
            "value": str(low.get("installedLoadTopologyDecision") or ""),
            "limit": "prop coefficients exclude stationary installed body",
            "note": f"mode={low.get('propCoefficientSurfaceMode')}",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "zero iterations",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-04",
        "fullOmegaTrace": full,
        "lowOmegaTrace": low,
        "fullTraceNonphysical": full_bad,
        "lowTraceNonphysical": low_bad,
        "omegaRatio": omega_ratio,
        "thrustRatio": thrust_ratio,
        "massImbalanceRatio": mass_ratio,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": rows,
        "industryDecision": (
            "For open-water propeller CFD, do not accept KT/KQ/eta from an unsteady startup or artificial low-RPM "
            "diagnostic. Use low-omega only to isolate source-term sensitivity, then audit setup before continuing."
        ),
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Low-Omega Isolation Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        f"- Full-omega trace: `{full.get('summaryPath')}`",
        f"- Low-omega trace: `{low.get('summaryPath')}`",
        f"- Full omega iteration 1: thrust `{fmt(full.get('thrustAlongExpectedDirectionN'))} N`, KT `{fmt(full.get('expectedDirectionKT'))}`, eta `{fmt(full.get('absEta0'))}`, mass imbalance `{fmt(full.get('massFlowImbalancePctOfInlet'))}%`",
        f"- 10% omega iteration 1: thrust `{fmt(low.get('thrustAlongExpectedDirectionN'))} N`, KT `{fmt(low.get('expectedDirectionKT'))}`, eta `{fmt(low.get('absEta0'))}`, mass imbalance `{fmt(low.get('massFlowImbalancePctOfInlet'))}%`",
        f"- Ratios: omega `{fmt(omega_ratio)}`, thrust `{fmt(thrust_ratio)}`, mass imbalance `{fmt(mass_ratio)}`",
        f"- Installed load topology: `{low.get('installedLoadTopologyDecision')}`",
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
