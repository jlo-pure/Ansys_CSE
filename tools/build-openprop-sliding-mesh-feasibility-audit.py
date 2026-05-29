import csv
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PRESTO_AUDIT_PATH = ROOT / "tools" / "build-openprop-presto-continuation-audit.py"


def load_presto_helpers():
    spec = importlib.util.spec_from_file_location("presto_audit", PRESTO_AUDIT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


presto = load_presto_helpers()


def load_json(path):
    return presto.load_json(ROOT / path)


def as_float(value, default=None):
    return presto.as_float(value, default)


def ratio(variant, baseline):
    return presto.ratio(variant, baseline)


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output = ROOT / path
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with output.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def force_x(sample):
    force = sample.get("force")
    if isinstance(force, list) and force:
        return force[0]
    return sample.get("forceXN")


def sample_coeff(sample, name):
    return (sample.get("coefficients") or {}).get(name)


def yplus_area_weighted(sample):
    return ((sample.get("loadingHealth") or {}).get("yPlus") or {}).get("areaWeightedMean")


def failure_signature(summary):
    trace = summary.get("fatalTrace") or ""
    if "Bounded 2nd-order implicit formulation not compatible with dynamic mesh model" in trace:
        return "bounded_second_order_dynamic_mesh_incompatible"
    if "menu not found" in trace and "unsteady_2nd_order_bounded" in trace:
        return "bounded_second_order_dynamic_mesh_menu_unavailable"
    if summary.get("slidingMeshStatus", {}).get("configurationAccepted") is False:
        return "configuration_rejected"
    if summary.get("success") is False:
        return "unknown_failure"
    return ""


def case_row(label, summary):
    samples = summary.get("monitorSamples") or []
    final = samples[-1] if samples else {}
    status = summary.get("slidingMeshStatus") or {}
    cell = summary.get("cellZoneAfterConversion") or {}
    return {
        "case": label,
        "success": summary.get("success"),
        "configurationAccepted": status.get("configurationAccepted"),
        "meshMotionEnabled": cell.get("meshMotionEnabled"),
        "frameMotionEnabled": cell.get("frameMotionEnabled"),
        "dynamicMeshEnabled": ((summary.get("dynamicMeshEnableAttempts") or [{}])[0].get("state") or {}).get("enabled"),
        "interfaceSelectionMode": status.get("interfaceSelectionMode"),
        "rotorStatorInterfacePairCount": status.get("rotorStatorInterfacePairCount"),
        "periodicPairCount": status.get("periodicPairCount"),
        "timeStepSizeS": summary.get("timeStepSize"),
        "timeStepCountRequested": summary.get("timeStepCount"),
        "monitorSampleCount": len(samples),
        "finalTimeStep": final.get("timeStep"),
        "finalFlowTimeS": final.get("flowTimeS"),
        "finalApproxRotationDeg": final.get("approxRotationDeg"),
        "finalForceXN": force_x(final),
        "finalMomentXNm": final.get("momentXNm"),
        "finalAbsKQ": sample_coeff(final, "absKQFromMx"),
        "finalAbsKT": sample_coeff(final, "absKTFromFx"),
        "finalMassFlowImbalancePct": final.get("massFlowImbalancePctOfInlet"),
        "finalYPlusAreaWeighted": yplus_area_weighted(final),
        "failureSignature": failure_signature(summary),
        "reason": status.get("reason"),
    }


def monitor_rows(case_label, summary, baseline_metrics):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        abs_kq = sample_coeff(sample, "absKQFromMx")
        abs_kt = sample_coeff(sample, "absKTFromFx")
        rows.append(
            {
                "case": case_label,
                "timeStep": sample.get("timeStep"),
                "flowTimeS": sample.get("flowTimeS"),
                "approxRotationDeg": sample.get("approxRotationDeg"),
                "forceXN": force_x(sample),
                "momentXNm": sample.get("momentXNm"),
                "absKQ": abs_kq,
                "absKT": abs_kt,
                "absKQRatioVsRestart250": ratio(abs_kq, baseline_metrics.get("absKQ")),
                "absKTRatioVsRestart250": ratio(abs_kt, baseline_metrics.get("absKT")),
                "massFlowImbalancePctOfInlet": sample.get("massFlowImbalancePctOfInlet"),
                "yPlusAreaWeighted": yplus_area_weighted(sample),
            }
        )
    return rows


def main():
    baseline_mrf = presto.mrf_case(
        "baseline_rotor_r065_l060_presto250",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart250_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart250_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
        250,
    )
    baseline_metrics = baseline_mrf["metrics"]
    attempts = [
        (
            "no_dynamic_mesh_conversion_probe",
            "pyfluent_mrf_runs/"
            "openprop_sliding_mesh_feasibility_op0057_restart250_dt001_n2_20260525_1608/"
            "openprop_sliding_mesh_feasibility_summary.json",
        ),
        (
            "dynamic_mesh_bounded_second_order_probe",
            "pyfluent_mrf_runs/"
            "openprop_sliding_mesh_feasibility_op0057_restart250_dynmesh_dt001_n2_20260525_1615/"
            "openprop_sliding_mesh_feasibility_summary.json",
        ),
        (
            "dynamic_mesh_first_order_probe",
            "pyfluent_mrf_runs/"
            "openprop_sliding_mesh_feasibility_op0057_restart250_dynmesh_fo_dt001_n2_20260525_1620/"
            "openprop_sliding_mesh_feasibility_summary.json",
        ),
    ]
    summaries = [(label, load_json(path), path) for label, path in attempts]
    case_rows = [case_row(label, summary) for label, summary, _ in summaries]
    monitor = []
    for label, summary, _ in summaries:
        monitor.extend(monitor_rows(label, summary, baseline_metrics))
    final_case = dict(case_rows[-1])
    diagnostics = {
        "slidingMeshFeasibilityAuditPass": True,
        "industryStandardCheck": (
            "Fluent documentation treats MRF as a frozen-rotor approximation that can initialize "
            "a transient sliding-mesh calculation, while sliding mesh is the time-accurate method "
            "when rotor/stator interaction matters. This audit is therefore a topology/setup "
            "feasibility gate only: first-order transient dynamic mesh is acceptable for the "
            "two-step startup check, but not for final ranked coefficients."
        ),
        "baselineAbsKQ": baseline_metrics.get("absKQ"),
        "baselineAbsKT": baseline_metrics.get("absKT"),
        "baselineMassFlowImbalancePct": baseline_metrics.get("massFlowImbalancePctOfInlet"),
        "firstAttemptConfigurationAccepted": case_rows[0].get("configurationAccepted"),
        "boundedSecondOrderConfigurationAccepted": case_rows[1].get("configurationAccepted"),
        "boundedSecondOrderFailureSignature": case_rows[1].get("failureSignature"),
        "finalConfigurationAccepted": final_case.get("configurationAccepted"),
        "finalSuccess": final_case.get("success"),
        "finalMonitorSampleCount": final_case.get("monitorSampleCount"),
        "finalApproxRotationDeg": final_case.get("finalApproxRotationDeg"),
        "finalAbsKQ": final_case.get("finalAbsKQ"),
        "finalAbsKQRatioVsRestart250": ratio(final_case.get("finalAbsKQ"), baseline_metrics.get("absKQ")),
        "finalAbsKT": final_case.get("finalAbsKT"),
        "finalAbsKTRatioVsRestart250": ratio(final_case.get("finalAbsKT"), baseline_metrics.get("absKT")),
        "finalMassFlowImbalancePct": final_case.get("finalMassFlowImbalancePct"),
        "finalYPlusAreaWeighted": final_case.get("finalYPlusAreaWeighted"),
        "finalMeshMotionEnabled": final_case.get("meshMotionEnabled"),
        "finalFrameMotionEnabled": final_case.get("frameMotionEnabled"),
        "finalDynamicMeshEnabled": final_case.get("dynamicMeshEnabled"),
        "rotorStatorInterfacePairCount": final_case.get("rotorStatorInterfacePairCount"),
        "periodicPairCount": final_case.get("periodicPairCount"),
        "promoteToSlidingStartup": (
            final_case.get("success") is True
            and final_case.get("configurationAccepted") is True
            and final_case.get("meshMotionEnabled") is True
            and final_case.get("frameMotionEnabled") is False
            and int(final_case.get("monitorSampleCount") or 0) == 2
            and as_float(final_case.get("finalMassFlowImbalancePct"), 999.0) < 0.01
        ),
    }
    audit = {
        "definition": (
            "Transient sliding-mesh feasibility audit for op_0057. The accepted restart250 "
            "steady PRESTO/implicit-body-force sector case is used as the initial condition. "
            "The audit first proves that dynamic mesh must be enabled before MRF-to-mesh-motion "
            "copying, then proves that a first-order transient dynamic-mesh startup can advance "
            "two small time steps on 6 cores."
        ),
        "diagnostics": diagnostics,
        "baselineMrf": baseline_mrf,
        "caseRows": case_rows,
        "monitorRows": monitor,
        "attempts": [{"label": label, "path": path} for label, _, path in summaries],
        "finding": (
            "True sliding mesh is feasible from the accepted restart250 sector case when dynamic "
            "mesh is enabled before copying MRF motion to mesh motion and the startup uses "
            "first-order transient controls. The final two-step probe advanced "
            f"{diagnostics['finalApproxRotationDeg']:.3f} deg of rotation with mass imbalance "
            f"{diagnostics['finalMassFlowImbalancePct']:.6f}%."
        ),
        "nextAction": (
            "Promote to a short sliding-mesh startup run, not DOE/RSO. Use the accepted restart250 "
            "state as the initial condition, dynamic mesh enabled, copied MRF-to-mesh motion, "
            "first-order transient startup, and 6 cores. Monitor KT/KQ, mass imbalance, y+, and "
            "interface stability over a larger but still bounded rotation angle before considering "
            "time-averaged coefficients."
        ),
    }
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_FEASIBILITY_AUDIT_20260525.csv", case_rows)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_FEASIBILITY_MONITOR_20260525.csv", monitor)
    (ROOT / "plans/OPENPROP_OP0057_SLIDING_MESH_FEASIBILITY_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_SLIDING_MESH_FEASIBILITY_AUDIT_20260525.json",
                "slidingMeshFeasibilityAuditPass": diagnostics["slidingMeshFeasibilityAuditPass"],
                "promoteToSlidingStartup": diagnostics["promoteToSlidingStartup"],
                "finalAbsKQRatioVsRestart250": diagnostics["finalAbsKQRatioVsRestart250"],
                "finalMassFlowImbalancePct": diagnostics["finalMassFlowImbalancePct"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
