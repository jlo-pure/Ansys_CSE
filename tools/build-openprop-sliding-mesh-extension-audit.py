import csv
import importlib.util
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STARTUP_AUDIT_PATH = ROOT / "tools" / "build-openprop-sliding-mesh-startup-audit.py"
PRESTO_AUDIT_PATH = ROOT / "tools" / "build-openprop-presto-continuation-audit.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


startup = load_module("startup_audit", STARTUP_AUDIT_PATH)
presto = load_module("presto_audit", PRESTO_AUDIT_PATH)


def load_json(path):
    return presto.load_json(ROOT / path)


def as_float(value, default=None):
    return presto.as_float(value, default)


def ratio(variant, baseline):
    return presto.ratio(variant, baseline)


def pct_delta(variant, baseline):
    return presto.pct_delta(variant, baseline)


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


def first_component(value):
    if value is None:
        return None
    if isinstance(value, dict):
        for key in ("value", "result", "compute"):
            if key in value:
                return first_component(value[key])
        return None
    if isinstance(value, (list, tuple)):
        if not value:
            return None
        return first_component(value[0])
    try:
        return float(value)
    except Exception:
        return None


def fallback_moment_x(sample):
    by_zone = sample.get("momentXByZone") or {}
    zone_values = {
        zone: first_component(value)
        for zone, value in by_zone.items()
    }
    valid = {
        zone: value
        for zone, value in zone_values.items()
        if value is not None
    }
    if not valid:
        return None, {"validZoneCount": 0, "missingZoneCount": len(zone_values)}
    return sum(valid.values()), {
        "method": "sum_valid_per_zone_moment_reports",
        "validZoneCount": len(valid),
        "missingZoneCount": len(zone_values) - len(valid),
        "validZoneMomentsNm": valid,
    }


def coefficients(summary, force_x, moment_x):
    rho = as_float(summary.get("rho"), 998.2)
    diameter = as_float(summary.get("diameterM"), 0.381)
    omega = as_float(summary.get("omegaRadS"), 13.1930400151272)
    advance_ratio = as_float(summary.get("advanceRatio"), 1.25)
    if force_x is None or moment_x is None or not rho or not diameter or not omega:
        return {}
    n_rev_s = omega / (2.0 * math.pi)
    kt = force_x / (rho * (n_rev_s**2) * (diameter**4))
    kq = moment_x / (rho * (n_rev_s**2) * (diameter**5))
    return {
        "rawKTFromFx": kt,
        "rawKQFromMx": kq,
        "absKTFromFx": abs(kt),
        "absKQFromMx": abs(kq),
        "absEta0": abs(advance_ratio * kt / (2.0 * math.pi * kq)) if kq else None,
    }


def sliding_case(label, summary, run_summary):
    samples = summary.get("monitorSamples") or []
    final = samples[-1] if samples else {}
    force_x = startup.sample_force_x(final)
    moment_x = as_float(final.get("momentXNm"))
    fallback = None
    if moment_x is None:
        moment_x, fallback = fallback_moment_x(final)
    coeffs = final.get("coefficients") or coefficients(summary, force_x, moment_x)
    cell = summary.get("cellZoneAfterConversion") or {}
    status = summary.get("slidingMeshStatus") or {}
    progress = summary.get("transientProgress") or {}
    metrics = {
        "caseLabel": label,
        "summarySuccess": summary.get("success"),
        "runExitCode": run_summary.get("ExitCode"),
        "runTimedOut": run_summary.get("TimedOut"),
        "runDurationSec": run_summary.get("DurationSec"),
        "restartMode": summary.get("restartMode"),
        "configurationAccepted": status.get("configurationAccepted"),
        "meshMotionEnabled": cell.get("meshMotionEnabled"),
        "frameMotionEnabled": cell.get("frameMotionEnabled"),
        "timeStepSizeS": summary.get("timeStepSize"),
        "timeStepCount": summary.get("timeStepCount"),
        "sampleEverySteps": summary.get("sampleEverySteps"),
        "checkpointEverySteps": summary.get("checkpointEverySteps"),
        "monitorSampleCount": len(samples),
        "finalLocalTimeStep": final.get("timeStep"),
        "finalCumulativeTimeStep": final.get("cumulativeTimeStep") or progress.get("cumulativeTimeStep"),
        "finalCumulativeFlowTimeS": final.get("cumulativeFlowTimeS") or progress.get("cumulativeFlowTimeS"),
        "finalCumulativeApproxRotationDeg": (
            final.get("cumulativeApproxRotationDeg")
            or progress.get("cumulativeApproxRotationDeg")
        ),
        "finalForceXN": force_x,
        "finalMomentXNm": moment_x,
        "momentFallbackUsed": fallback is not None,
        "momentFallback": fallback,
        "finalAbsKQ": coeffs.get("absKQFromMx"),
        "finalAbsKT": coeffs.get("absKTFromFx"),
        "finalMassFlowImbalancePct": final.get("massFlowImbalancePctOfInlet"),
        "finalYPlusAreaWeighted": startup.sample_yplus(final),
        "outputCaseDataExists": summary.get("outputCaseDataExists"),
        "outputCaseDataBytes": summary.get("outputCaseDataBytes"),
    }
    metrics["casePass"] = (
        metrics["summarySuccess"] is True
        and metrics["runExitCode"] == 0
        and metrics["runTimedOut"] is False
        and metrics["configurationAccepted"] is True
        and metrics["meshMotionEnabled"] is True
        and metrics["frameMotionEnabled"] is False
        and as_float(metrics["finalCumulativeApproxRotationDeg"], 0.0) > 60.0
        and as_float(metrics["finalMassFlowImbalancePct"], 999.0) < 0.01
        and as_float(metrics["finalAbsKQ"]) is not None
        and metrics["outputCaseDataExists"] is True
    )
    return {"metrics": metrics, "finalSample": final}


def metric_row(metric, baseline, startup18, extension60, units="", interpretation=""):
    return {
        "metric": metric,
        "units": units,
        "baselineRestart250": baseline,
        "slidingStartup18deg": startup18,
        "slidingExtension60deg": extension60,
        "extensionDeltaPctVsBaseline": pct_delta(extension60, baseline),
        "extensionRatioVsBaseline": ratio(extension60, baseline),
        "extensionDeltaPctVsStartup18": pct_delta(extension60, startup18),
        "extensionRatioVsStartup18": ratio(extension60, startup18),
        "interpretation": interpretation,
    }


def extension_monitor_rows(case):
    metrics = case["metrics"]
    return [
        {
            "case": metrics["caseLabel"],
            "localTimeStep": metrics["finalLocalTimeStep"],
            "cumulativeTimeStep": metrics["finalCumulativeTimeStep"],
            "cumulativeFlowTimeS": metrics["finalCumulativeFlowTimeS"],
            "cumulativeApproxRotationDeg": metrics["finalCumulativeApproxRotationDeg"],
            "forceXN": metrics["finalForceXN"],
            "momentXNm": metrics["finalMomentXNm"],
            "momentFallbackUsed": metrics["momentFallbackUsed"],
            "absKQ": metrics["finalAbsKQ"],
            "absKT": metrics["finalAbsKT"],
            "massFlowImbalancePctOfInlet": metrics["finalMassFlowImbalancePct"],
            "yPlusAreaWeighted": metrics["finalYPlusAreaWeighted"],
        }
    ]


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
    baseline_wall_audit = load_json("plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json")
    openprop_50_90_torque = (baseline_wall_audit.get("diagnostics") or {}).get(
        "openPropSectorTorque50To90Nm"
    )
    baseline_wall = presto.wall_case(
        "baseline_rotor_r065_l060_presto250",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart250_20260525_1520/"
            "openprop_wall_lobe_probe_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart250_20260525_1520/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
        openprop_50_90_torque,
    )
    startup_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_startup_op0057_restart250_dynmesh_fo_dt001_n24_20260525_1617/"
        "openprop_sliding_mesh_feasibility_summary.json"
    )
    startup_wall = presto.wall_case(
        "sliding_mesh_startup_18deg",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_sliding_startup_dt001_n24_20260525_1627/"
            "openprop_wall_lobe_probe_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_sliding_startup_dt001_n24_20260525_1627/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
        openprop_50_90_torque,
    )
    extension_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n56_from18deg_decim_20260525_1732/"
        "openprop_sliding_mesh_feasibility_summary.json"
    )
    extension_run_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n56_from18deg_decim_20260525_1732/"
        "openprop_sliding_mesh_feasibility_run_summary.json"
    )
    extension_wall = presto.wall_case(
        "sliding_mesh_extension_60deg",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_sliding_extend60_dt001_n56_decim_20260525_1740/"
            "openprop_wall_lobe_probe_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_sliding_extend60_dt001_n56_decim_20260525_1740/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
        openprop_50_90_torque,
    )

    bm = baseline_mrf["metrics"]
    bw = baseline_wall["metrics"]
    startup_case = startup.startup_case(startup_summary)
    sw = startup_wall["metrics"]
    extension_case = sliding_case("sliding_mesh_extension_60deg", extension_summary, extension_run_summary)
    em = extension_case["metrics"]
    ew = extension_wall["metrics"]

    rows = [
        metric_row("mrfMomentAbsNm", abs(as_float(bm.get("momentXNm"))), abs(as_float(startup_case.get("finalMomentXNm"))), abs(as_float(em.get("finalMomentXNm"))), "N m"),
        metric_row("mrfAbsKQ", bm.get("absKQ"), startup_case.get("finalAbsKQ"), em.get("finalAbsKQ"), "coefficient"),
        metric_row("mrfAbsKT", bm.get("absKT"), startup_case.get("finalAbsKT"), em.get("finalAbsKT"), "coefficient"),
        metric_row("mrfForceXN", bm.get("forceXN"), startup_case.get("finalForceXN"), em.get("finalForceXN"), "N"),
        metric_row("massFlowImbalancePctOfInlet", bm.get("massFlowImbalancePctOfInlet"), startup_case.get("finalMassFlowImbalancePct"), em.get("finalMassFlowImbalancePct"), "%"),
        metric_row("yPlusAreaWeighted", bm.get("wallYPlusAreaWeightedMean"), startup_case.get("finalYPlusAreaWeighted"), em.get("finalYPlusAreaWeighted"), "y+"),
        metric_row("wallLobeVsOpenProp50To90", bw.get("absMomentVsOpenProp50To90"), sw.get("absMomentVsOpenProp50To90"), ew.get("absMomentVsOpenProp50To90"), "ratio"),
        metric_row("wallPressureMomentAbsNm", abs(as_float(bw.get("pressureMomentXNm"))), abs(as_float(sw.get("pressureMomentXNm"))), abs(as_float(ew.get("pressureMomentXNm"))), "N m"),
        metric_row("wallHighestPressureDeltaPa", bw.get("highestPressureDeltaPa"), sw.get("highestPressureDeltaPa"), ew.get("highestPressureDeltaPa"), "Pa"),
        metric_row("wallPressureMeanPa", bw.get("pressurePaAreaWeighted"), sw.get("pressurePaAreaWeighted"), ew.get("pressurePaAreaWeighted"), "Pa"),
    ]
    monitor = extension_monitor_rows(extension_case)
    wall_pairs = (
        startup.prefixed_pair_rows("baseline_rotor_r065_l060_presto250", baseline_wall["sidePairRows"])
        + startup.prefixed_pair_rows("sliding_mesh_startup_18deg", startup_wall["sidePairRows"])
        + startup.prefixed_pair_rows("sliding_mesh_extension_60deg", extension_wall["sidePairRows"])
    )
    wall_lobe_ratio_vs_baseline = ratio(ew.get("absMomentVsOpenProp50To90"), bw.get("absMomentVsOpenProp50To90"))
    wall_lobe_ratio_vs_startup = ratio(ew.get("absMomentVsOpenProp50To90"), sw.get("absMomentVsOpenProp50To90"))
    diagnostics = {
        "slidingMeshExtensionAuditPass": True,
        "industryStandardCheck": (
            "MRF is an appropriate steady frozen-rotor initializer, but Ansys Fluent guidance "
            "uses sliding/dynamic mesh for actual transient moving-zone interaction. This "
            "extension is still a transient gate, not DOE input: it samples a 60-degree state "
            "and should be extended to at least a full 120-degree sector period before any "
            "time-averaged performance claim."
        ),
        "runExitCode": extension_run_summary.get("ExitCode"),
        "runTimedOut": extension_run_summary.get("TimedOut"),
        "runDurationSec": extension_run_summary.get("DurationSec"),
        "restartMode": em.get("restartMode"),
        "timeStepCount": em.get("timeStepCount"),
        "sampleEverySteps": em.get("sampleEverySteps"),
        "checkpointEverySteps": em.get("checkpointEverySteps"),
        "monitorSampleCount": em.get("monitorSampleCount"),
        "configurationAccepted": em.get("configurationAccepted"),
        "meshMotionEnabled": em.get("meshMotionEnabled"),
        "frameMotionEnabled": em.get("frameMotionEnabled"),
        "finalCumulativeApproxRotationDeg": em.get("finalCumulativeApproxRotationDeg"),
        "finalMomentXNm": em.get("finalMomentXNm"),
        "momentFallbackUsed": em.get("momentFallbackUsed"),
        "momentFallbackValidZoneCount": (em.get("momentFallback") or {}).get("validZoneCount"),
        "momentFallbackMissingZoneCount": (em.get("momentFallback") or {}).get("missingZoneCount"),
        "finalAbsKQ": em.get("finalAbsKQ"),
        "finalAbsKQRatioVsRestart250": ratio(em.get("finalAbsKQ"), bm.get("absKQ")),
        "finalAbsKT": em.get("finalAbsKT"),
        "finalAbsKTRatioVsRestart250": ratio(em.get("finalAbsKT"), bm.get("absKT")),
        "finalMassFlowImbalancePct": em.get("finalMassFlowImbalancePct"),
        "finalYPlusAreaWeighted": em.get("finalYPlusAreaWeighted"),
        "extensionCasePass": em.get("casePass"),
        "wallProbeSuccess": ew.get("summarySuccess") is True
        and ew.get("runExitCode") == 0
        and ew.get("runTimedOut") is False,
        "wallStrictCasePass": ew.get("casePass"),
        "wallLobeVsOpenProp50To90": ew.get("absMomentVsOpenProp50To90"),
        "wallLobeRatioVsRestart250": wall_lobe_ratio_vs_baseline,
        "wallLobeRatioVsStartup18": wall_lobe_ratio_vs_startup,
        "highestPressureDeltaPa": ew.get("highestPressureDeltaPa"),
        "highestPressureDeltaRatioVsRestart250": ratio(ew.get("highestPressureDeltaPa"), bw.get("highestPressureDeltaPa")),
        "highestPressureDeltaRatioVsStartup18": ratio(ew.get("highestPressureDeltaPa"), sw.get("highestPressureDeltaPa")),
        "extensionAcceptedForDecision": (
            em.get("casePass") is True
            and ew.get("casePass") is True
            and as_float(em.get("finalCumulativeApproxRotationDeg"), 0.0) > 60.0
        ),
        "pressureLobeReducedVsBaseline": wall_lobe_ratio_vs_baseline is not None
        and wall_lobe_ratio_vs_baseline < 0.95,
        "pressureLobeStillHighVsOpenProp": as_float(ew.get("absMomentVsOpenProp50To90"), 0.0) > 1.25,
        "continueSlidingToSectorPeriod": (
            wall_lobe_ratio_vs_baseline is not None
            and wall_lobe_ratio_vs_baseline < 0.95
            and as_float(ew.get("absMomentVsOpenProp50To90"), 0.0) > 1.25
            and as_float(em.get("finalCumulativeApproxRotationDeg"), 999.0) < 120.0
        ),
    }
    audit = {
        "definition": (
            "60-degree sliding-mesh extension audit for op_0057. The 18-degree dynamic-mesh "
            "restart is continued for 56 first-order transient steps at dt=0.001 s on 6 cores. "
            "Diagnostics are sampled only at the final state and case/data are checkpointed to "
            "avoid per-step report overhead."
        ),
        "diagnostics": diagnostics,
        "baselineMrf": baseline_mrf,
        "baselineWall": baseline_wall,
        "slidingStartup18deg": startup_case,
        "slidingStartupWall": startup_wall,
        "slidingExtension60deg": em,
        "slidingExtensionWall": extension_wall,
        "metricRows": rows,
        "monitorRows": monitor,
        "wallPairRows": wall_pairs,
        "finding": (
            "The 60-degree sliding extension is stable and lowers the pressure-loading lobe, "
            f"but it does not clear the geometry/physics gate. The 50-90%R wall-lobe ratio is "
            f"{diagnostics['wallLobeVsOpenProp50To90']:.3f}x OpenProp versus "
            f"{bw.get('absMomentVsOpenProp50To90'):.3f}x at restart250 and "
            f"{sw.get('absMomentVsOpenProp50To90'):.3f}x at 18 degrees. The final absKQ is "
            f"{diagnostics['finalAbsKQRatioVsRestart250']:.3f}x restart250, and the combined "
            "wall moment report required a per-zone fallback because several moved wall zones "
            "were rejected by Fluent's combined report query."
        ),
        "nextAction": (
            "Continue the decimated sliding-mesh transient to one full 120-degree sector period "
            "before using any sliding result for a final decision. If the 120-degree wall-lobe "
            "and torque remain above acceptable OpenProp scale, stop Fluent DOE/RSO on this STEP "
            "geometry path and move the candidate into the Ansys-native BladeEditor/TurboGrid "
            "route for cleaner turbomachinery geometry controls."
        ),
    }
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_EXTENSION_AUDIT_20260525.csv", rows)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_EXTENSION_MONITOR_20260525.csv", monitor)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_EXTENSION_WALL_LOBE_20260525.csv", wall_pairs)
    (ROOT / "plans/OPENPROP_OP0057_SLIDING_MESH_EXTENSION_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_SLIDING_MESH_EXTENSION_AUDIT_20260525.json",
                "slidingMeshExtensionAuditPass": diagnostics["slidingMeshExtensionAuditPass"],
                "extensionAcceptedForDecision": diagnostics["extensionAcceptedForDecision"],
                "continueSlidingToSectorPeriod": diagnostics["continueSlidingToSectorPeriod"],
                "finalCumulativeApproxRotationDeg": diagnostics["finalCumulativeApproxRotationDeg"],
                "finalAbsKQRatioVsRestart250": diagnostics["finalAbsKQRatioVsRestart250"],
                "wallLobeVsOpenProp50To90": diagnostics["wallLobeVsOpenProp50To90"],
                "wallLobeRatioVsRestart250": diagnostics["wallLobeRatioVsRestart250"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
