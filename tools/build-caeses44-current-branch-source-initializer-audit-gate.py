import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_GATE_20260604"

MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"

ENABLE_RUN_ID = "caeses44_current_branch_omega021p5625_ibf_iter001_wallonly_meshfresh_20260604_001"
DISABLE_RUN_ID = "caeses44_current_branch_omega021p5625_noibf_iter001_wallonly_meshfresh_20260604_001"
ZERO_ITER_RUN_ID = "caeses44_current_branch_omega021p5625_ibf_iter000_wallonly_meshfresh_20260604_001"
COURANT1_RUN_ID = "caeses44_current_branch_omega021p5625_cfl001_iter001_wallonly_meshfresh_20260604_001"
PVRELAX010_RUN_ID = "caeses44_current_branch_omega021p5625_pvrelax010_iter001_wallonly_meshfresh_20260604_001"

OMEGA_RAD_S = 34.3218997405
ADVANCE_RATIO = 6.22913806255
INLET_MS = "12.96416"


def read_json(path):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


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


def summary_path(run_id):
    return MRF_ROOT / run_id / "openprop_pyfluent_mrf_summary.json"


def mesh_remote_path(mesh_preflight):
    return (
        mesh_preflight.get("meshVolumeMeshPath")
        or mesh_preflight.get("meshRemotePath")
        or mesh_preflight.get("remoteMeshPath")
        or (
            r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke"
            r"\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001"
            r"\op_0057_volume_mesh.msh.h5"
        )
    )


def element_count(mesh_preflight):
    return int(
        mesh_preflight.get("meshElementCount")
        or (mesh_preflight.get("meshTranscriptMetrics") or {}).get("cellCount")
        or 6944356
    )


def zero_iter_command(mesh_preflight):
    return (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mesh_remote_path(mesh_preflight))}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        f"-OmegaRadS {OMEGA_RAD_S:.12g} "
        f"-AdvanceRatio {ADVANCE_RATIO:.12g} "
        f"-InletVelocityMS '{INLET_MS}' "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 0 "
        "-ChunkIterations 0 "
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
        f"-ElementCount {element_count(mesh_preflight)} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-SkipPropWallZoneReports "
        "-SkipCaseDataWrite "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 3600 "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        f"-RunId {ZERO_ITER_RUN_ID} "
        "-PassThru"
    )


def courant1_iter_command(mesh_preflight):
    return (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mesh_remote_path(mesh_preflight))}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        f"-OmegaRadS {OMEGA_RAD_S:.12g} "
        f"-AdvanceRatio {ADVANCE_RATIO:.12g} "
        f"-InletVelocityMS '{INLET_MS}' "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 1 "
        "-ChunkIterations 1 "
        "-PressureVelocityCoupling coupled "
        "-PressureScheme presto "
        "-MomentumScheme first-order-upwind "
        "-TurbulenceScheme first-order-upwind "
        "-ImplicitBodyforceTreatment enable "
        "-CourantNumber 1 "
        "-OutletBackflowDirectionMethod normal-to-boundary "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {element_count(mesh_preflight)} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-SkipPropWallZoneReports "
        "-SkipCaseDataWrite "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 3600 "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        f"-RunId {COURANT1_RUN_ID} "
        "-PassThru"
    )


def pvrelax010_iter_command(mesh_preflight):
    return (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mesh_remote_path(mesh_preflight))}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        f"-OmegaRadS {OMEGA_RAD_S:.12g} "
        f"-AdvanceRatio {ADVANCE_RATIO:.12g} "
        f"-InletVelocityMS '{INLET_MS}' "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 1 "
        "-ChunkIterations 1 "
        "-PressureVelocityCoupling coupled "
        "-PressureScheme presto "
        "-MomentumScheme first-order-upwind "
        "-TurbulenceScheme first-order-upwind "
        "-ImplicitBodyforceTreatment enable "
        "-PVExplicitPressureRelaxation 0.1 "
        "-PVExplicitMomentumRelaxation 0.1 "
        "-OutletBackflowDirectionMethod normal-to-boundary "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {element_count(mesh_preflight)} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-SkipPropWallZoneReports "
        "-SkipCaseDataWrite "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 3600 "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        f"-RunId {PVRELAX010_RUN_ID} "
        "-PassThru"
    )


def compact(run_id):
    path = summary_path(run_id)
    summary = read_json(path)
    reports = summary.get("reports") or {}
    coeffs = reports.get("coefficients") or summary.get("forceMomentCoefficients") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    topology = accounting.get("installedLoadTopologyGate") or {}
    group_reports = reports.get("installedWallGroupReports") or {}
    gearcase = group_reports.get("gearcase") or {}
    return {
        "runId": run_id,
        "path": str(path),
        "exists": path.exists(),
        "success": summary.get("success") is True,
        "errors": list(summary.get("errors") or []),
        "iterations": int(summary.get("iterations") or 0) if summary else None,
        "implicitBodyforceTreatmentRequest": summary.get("implicitBodyforceTreatmentRequest"),
        "omegaRadS": as_float(summary.get("omegaRadS")),
        "advanceRatio": as_float(summary.get("advanceRatio")),
        "expectedDirectionKT": as_float(coeffs.get("expectedDirectionKT")),
        "absKQFromMx": as_float(coeffs.get("absKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "thrustAlongExpectedDirectionN": as_float(coeffs.get("thrustAlongExpectedDirectionN")),
        "momentXNm": as_float(coeffs.get("momentXNm")),
        "massFlowImbalancePctOfInlet": as_float(reports.get("massFlowImbalancePctOfInlet")),
        "reverseFlowCount": (reports.get("reverseFlow") or {}).get("count", 0),
        "installedLoadTopologyPass": topology.get("pass") is True,
        "installedLoadTopologyDecision": topology.get("decision"),
        "gearcaseForceXN": as_float((gearcase.get("force") or [None])[0]),
    }


def coefficient_screen(row):
    return bool(
        row.get("exists")
        and row.get("success")
        and not row.get("errors")
        and row.get("installedLoadTopologyPass")
        and row.get("massFlowImbalancePctOfInlet") is not None
        and row["massFlowImbalancePctOfInlet"] <= 5.0
        and row.get("expectedDirectionKT") is not None
        and row.get("absEta0") is not None
        and row["expectedDirectionKT"] <= 1.0
        and row["absEta0"] <= 1.0
    )


def zero_iteration_neutral_screen(row):
    return bool(
        row.get("exists")
        and row.get("success")
        and not row.get("errors")
        and row.get("installedLoadTopologyPass")
        and row.get("massFlowImbalancePctOfInlet") is not None
        and row["massFlowImbalancePctOfInlet"] <= 1.0
        and abs(row.get("thrustAlongExpectedDirectionN") or 0.0) <= 1.0
        and abs(row.get("momentXNm") or 0.0) <= 1.0
    )


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    mesh_preflight = read_json(MESH_PREFLIGHT)
    enable = compact(ENABLE_RUN_ID)
    disable = compact(DISABLE_RUN_ID)
    zero = compact(ZERO_ITER_RUN_ID)
    courant1 = compact(COURANT1_RUN_ID)
    pvrelax010 = compact(PVRELAX010_RUN_ID)

    ibf_ab_available = enable["exists"] and disable["exists"]
    ibf_delta = None
    if ibf_ab_available and enable["expectedDirectionKT"] is not None and disable["expectedDirectionKT"] is not None:
        ibf_delta = {
            "deltaKT": disable["expectedDirectionKT"] - enable["expectedDirectionKT"],
            "deltaKQ": (disable["absKQFromMx"] or 0.0) - (enable["absKQFromMx"] or 0.0),
            "deltaEta0": (disable["absEta0"] or 0.0) - (enable["absEta0"] or 0.0),
            "deltaMassPct": (disable["massFlowImbalancePctOfInlet"] or 0.0)
            - (enable["massFlowImbalancePctOfInlet"] or 0.0),
        }
    ibf_not_causal = bool(
        ibf_delta
        and abs(ibf_delta["deltaKT"]) <= 1.0e-9
        and abs(ibf_delta["deltaKQ"]) <= 1.0e-9
        and abs(ibf_delta["deltaEta0"]) <= 1.0e-9
        and abs(ibf_delta["deltaMassPct"]) <= 1.0e-9
    )

    if zero["exists"]:
        zero_pass = coefficient_screen(zero) or zero_iteration_neutral_screen(zero)
        one_pass = coefficient_screen(enable)
        if zero_pass and not one_pass:
            if pvrelax010["exists"]:
                pv_pass = coefficient_screen(pvrelax010)
                status = (
                    "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_PVRELAX010_PASSES_FIRST_UPDATE"
                    if pv_pass
                    else "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_PVRELAX010_STILL_FAILS_FIRST_UPDATE"
                )
                decision = (
                    "The zero-iteration initialized field is neutral. Fluent 2025 R2 exposes only off/global-time-step "
                    "for this coupled pseudo-time setup, so Courant=1 is not an active control. The active p-v explicit "
                    "relaxation gate at 0.1/0.1 "
                    + ("passes the gross first-update screen; continue with a staged omega ramp using the same bounded controls." if pv_pass else "still fails the gross first-update screen; audit pressure/source update setup before another solve.")
                )
                next_gate = "bounded_pvrelax010_staged_omega_ramp" if pv_pass else "pressure_source_update_setup_audit"
                next_command = (
                    "Build the next one-iteration staged omega ramp step with -PVExplicitPressureRelaxation 0.1 and -PVExplicitMomentumRelaxation 0.1."
                    if pv_pass
                    else "Audit pressure/source update setup before another Fluent iteration."
                )
            elif courant1["exists"]:
                cfl_pass = coefficient_screen(courant1)
                status = (
                    "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_CFL001_PASSES_FIRST_UPDATE"
                    if cfl_pass
                    else "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_CFL001_STILL_FAILS_FIRST_UPDATE"
                )
                decision = (
                    "The zero-iteration initialized field has neutral prop load and clean mass balance, and the "
                    "Courant=1 one-iteration trace "
                    + ("passes the gross screen. Continue with a staged Courant/source ramp before any full-RPM solve." if cfl_pass else "still crosses the KT screen. Audit pressure/source update setup before another solve.")
                )
                next_gate = "staged_courant_source_ramp" if cfl_pass else "pressure_source_update_setup_audit"
                next_command = (
                    "Build the next bounded Courant/source ramp step."
                    if cfl_pass
                    else "Audit pressure/source update setup before another Fluent iteration."
                )
            else:
                status = "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_FIRST_ITERATION_UPDATE_CAUSES_LOAD_JUMP"
                decision = (
                    "The zero-iteration initialized field has neutral prop load and clean mass balance, but the first "
                    "solver update crosses the KT screen. "
                    "Next isolate solver pseudo-time/source update controls before any longer solve."
                )
                next_gate = "solver_update_source_ramp_audit_pvrelax010"
                next_command = pvrelax010_iter_command(mesh_preflight)
        elif not zero_pass:
            status = "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_INITIALIZED_FIELD_ALREADY_NONPHYSICAL"
            decision = (
                "The bad prop load exists before iteration, so this is setup/initial-field/pressure-reference behavior, "
                "not convergence. Audit pressure reference, initialization, and boundary setup before more iterations."
            )
            next_gate = "initialized_field_pressure_reference_audit"
            next_command = "Audit the zero-iteration pressure/velocity field and pressure reference before any iteration run."
        else:
            status = "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_ZERO_AND_ONE_ITERATION_SCREEN_PASS"
            decision = "The threshold trace is plausible at zero and one iteration; continue with a bounded staged ramp, not full-RPM convergence."
            next_gate = "bounded_staged_omega_ramp"
            next_command = "Continue source ramp with one bounded next step only."
    else:
        status = "CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_IBF_NOT_CAUSAL_READY_FOR_ZERO_ITER_SNAPSHOT"
        decision = (
            "At the same 21.5625% omega threshold, enabling versus disabling implicit body-force gives identical "
            "KT/KQ/eta and mass balance. The next diagnostic is a zero-iteration snapshot at the same setup to tell "
            "whether the nonphysical load exists immediately after initialization or appears during the first solver update."
        )
        next_gate = "omega021p5625_zero_iteration_initializer_snapshot"
        next_command = zero_iter_command(mesh_preflight)

    rows = [
        {
            "rowType": "input",
            "name": "ibf_enabled_iter1",
            "status": "blocked" if enable["exists"] and not coefficient_screen(enable) else ("pass" if enable["exists"] else "missing"),
            "value": f"KT={fmt(enable['expectedDirectionKT'])}, KQ={fmt(enable['absKQFromMx'])}, eta={fmt(enable['absEta0'])}, mass={fmt(enable['massFlowImbalancePctOfInlet'])}%",
            "limit": "success, installed-load topology pass, mass <= 5%, KT <= 1, eta <= 1",
            "note": enable["path"],
        },
        {
            "rowType": "input",
            "name": "ibf_disabled_iter1",
            "status": "blocked" if disable["exists"] and not coefficient_screen(disable) else ("pass" if disable["exists"] else "missing"),
            "value": f"KT={fmt(disable['expectedDirectionKT'])}, KQ={fmt(disable['absKQFromMx'])}, eta={fmt(disable['absEta0'])}, mass={fmt(disable['massFlowImbalancePctOfInlet'])}%",
            "limit": "same setup with implicit body-force disabled",
            "note": disable["path"],
        },
        {
            "rowType": "diagnostic",
            "name": "implicit_body_force_ab",
            "status": "not_causal" if ibf_not_causal else ("review" if ibf_ab_available else "missing"),
            "value": json.dumps(ibf_delta, sort_keys=True) if ibf_delta else "",
            "limit": "near-zero coefficient deltas means IBF switch is not the source",
            "note": "Disabling implicit body-force did not change the threshold trace." if ibf_not_causal else "",
        },
        {
            "rowType": "input",
            "name": "zero_iteration_snapshot",
            "status": (
                "neutral_pass"
                if zero["exists"] and zero_iteration_neutral_screen(zero)
                else ("pass" if zero["exists"] and coefficient_screen(zero) else ("blocked" if zero["exists"] else "not_run"))
            ),
            "value": f"KT={fmt(zero['expectedDirectionKT'])}, KQ={fmt(zero['absKQFromMx'])}, eta={fmt(zero['absEta0'])}, mass={fmt(zero['massFlowImbalancePctOfInlet'])}%",
            "limit": "same setup, hybrid initialization, zero Fluent iterations; zero load is neutral/pass",
            "note": zero["path"],
        },
        {
            "rowType": "diagnostic",
            "name": "courant1_iter1",
            "status": "pass" if courant1["exists"] and coefficient_screen(courant1) else ("blocked" if courant1["exists"] else "not_run"),
            "value": f"KT={fmt(courant1['expectedDirectionKT'])}, KQ={fmt(courant1['absKQFromMx'])}, eta={fmt(courant1['absEta0'])}, mass={fmt(courant1['massFlowImbalancePctOfInlet'])}%",
            "limit": "same setup, one iteration, CourantNumber=1; Fluent 2025 R2 reports this control inactive for current coupled global-time-step setup",
            "note": courant1["path"],
        },
        {
            "rowType": "diagnostic",
            "name": "pvrelax010_iter1",
            "status": "pass" if pvrelax010["exists"] and coefficient_screen(pvrelax010) else ("blocked" if pvrelax010["exists"] else "not_run"),
            "value": f"KT={fmt(pvrelax010['expectedDirectionKT'])}, KQ={fmt(pvrelax010['absKQFromMx'])}, eta={fmt(pvrelax010['absEta0'])}, mass={fmt(pvrelax010['massFlowImbalancePctOfInlet'])}%",
            "limit": "same setup, one iteration, p-v explicit pressure/momentum relaxation = 0.1/0.1",
            "note": pvrelax010["path"],
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "bounded diagnostic; no convergence, no case/data checkpoint",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-04",
        "enableRun": enable,
        "disableRun": disable,
        "zeroIterationRun": zero,
        "courant1Run": courant1,
        "pvrelax010Run": pvrelax010,
        "implicitBodyForceDelta": ibf_delta,
        "implicitBodyForceNotCausal": ibf_not_causal,
        "blocker": decision,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
        "industryDecision": (
            "This is an MRF setup/initialization diagnostic only. One-iteration omega-threshold traces are not "
            "open-water performance data and do not release convergence, second order, DOE, or RSO."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    md_lines = [
        "# CAESES 4.4 Current Branch Source/Initializer Audit Gate",
        "",
        f"Status: `{status}`",
        "",
        decision,
        "",
        "## Evidence",
    ]
    for row in rows:
        md_lines.append(
            f"- `{row['name']}`: {row['status']} - {row['value']}"
        )
    md_lines.extend(
        [
            "",
            "## Next Command",
            "",
            "```powershell",
            next_command,
            "```",
            "",
            output["industryDecision"],
            "",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md_lines), encoding="ascii")


if __name__ == "__main__":
    main()
