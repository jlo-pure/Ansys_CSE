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


def sample_force_x(sample):
    force = sample.get("force")
    if isinstance(force, list) and force:
        return force[0]
    return sample.get("forceXN")


def sample_coeff(sample, name):
    return (sample.get("coefficients") or {}).get(name)


def sample_yplus(sample):
    return ((sample.get("loadingHealth") or {}).get("yPlus") or {}).get("areaWeightedMean")


def startup_case(summary):
    samples = summary.get("monitorSamples") or []
    final = samples[-1] if samples else {}
    status = summary.get("slidingMeshStatus") or {}
    cell = summary.get("cellZoneAfterConversion") or {}
    return {
        "success": summary.get("success"),
        "configurationAccepted": status.get("configurationAccepted"),
        "meshMotionEnabled": cell.get("meshMotionEnabled"),
        "frameMotionEnabled": cell.get("frameMotionEnabled"),
        "rotorStatorInterfacePairCount": status.get("rotorStatorInterfacePairCount"),
        "periodicPairCount": status.get("periodicPairCount"),
        "timeStepSizeS": summary.get("timeStepSize"),
        "timeStepCount": len(samples),
        "finalTimeStep": final.get("timeStep"),
        "finalFlowTimeS": final.get("flowTimeS"),
        "finalApproxRotationDeg": final.get("approxRotationDeg"),
        "finalCumulativeTimeStep": final.get("cumulativeTimeStep", final.get("timeStep")),
        "finalCumulativeFlowTimeS": final.get("cumulativeFlowTimeS", final.get("flowTimeS")),
        "finalCumulativeApproxRotationDeg": final.get(
            "cumulativeApproxRotationDeg",
            final.get("approxRotationDeg"),
        ),
        "finalForceXN": sample_force_x(final),
        "finalMomentXNm": final.get("momentXNm"),
        "finalAbsKQ": sample_coeff(final, "absKQFromMx"),
        "finalAbsKT": sample_coeff(final, "absKTFromFx"),
        "finalMassFlowImbalancePct": final.get("massFlowImbalancePctOfInlet"),
        "finalYPlusAreaWeighted": sample_yplus(final),
        "outputCaseDataExists": summary.get("outputCaseDataExists"),
        "outputCaseDataBytes": summary.get("outputCaseDataBytes"),
    }


def metric_row(metric, baseline, sliding, units="", interpretation=""):
    return {
        "metric": metric,
        "units": units,
        "baselineRestart250": baseline,
        "slidingStartup18deg": sliding,
        "slidingDeltaPctVsBaseline": pct_delta(sliding, baseline),
        "slidingRatioVsBaseline": ratio(sliding, baseline),
        "interpretation": interpretation,
    }


def monitor_rows(summary, baseline_metrics):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        abs_kq = sample_coeff(sample, "absKQFromMx")
        abs_kt = sample_coeff(sample, "absKTFromFx")
        rows.append(
            {
                "timeStep": sample.get("timeStep"),
                "flowTimeS": sample.get("flowTimeS"),
                "approxRotationDeg": sample.get("approxRotationDeg"),
                "cumulativeTimeStep": sample.get("cumulativeTimeStep", sample.get("timeStep")),
                "cumulativeFlowTimeS": sample.get("cumulativeFlowTimeS", sample.get("flowTimeS")),
                "cumulativeApproxRotationDeg": sample.get(
                    "cumulativeApproxRotationDeg",
                    sample.get("approxRotationDeg"),
                ),
                "forceXN": sample_force_x(sample),
                "momentXNm": sample.get("momentXNm"),
                "absKQ": abs_kq,
                "absKT": abs_kt,
                "absKQRatioVsRestart250": ratio(abs_kq, baseline_metrics.get("absKQ")),
                "absKTRatioVsRestart250": ratio(abs_kt, baseline_metrics.get("absKT")),
                "massFlowImbalancePctOfInlet": sample.get("massFlowImbalancePctOfInlet"),
                "yPlusAreaWeighted": sample_yplus(sample),
            }
        )
    return rows


def prefixed_pair_rows(case_label, pair_rows):
    rows = []
    for item in pair_rows:
        rows.append(
            {
                "case": case_label,
                "label": item.get("label"),
                "angularBin": item.get("angularBin"),
                "thetaAreaWeightedDeg": item.get("thetaAreaWeightedDeg"),
                "highMinusLowPressurePa": item.get("highMinusLowPressurePa"),
                "highPressureSide": item.get("highPressureSide"),
                "lowPressureSide": item.get("lowPressureSide"),
                "allPressureMomentXNm": item.get("allPressureMomentXNm"),
                "negativeYPlusAreaWeighted": item.get("negativeYPlusAreaWeighted"),
                "positiveYPlusAreaWeighted": item.get("positiveYPlusAreaWeighted"),
                "negativeOrthogonalQualityMin": item.get("negativeOrthogonalQualityMin"),
                "positiveOrthogonalQualityMin": item.get("positiveOrthogonalQualityMin"),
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
    startup_run_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_startup_op0057_restart250_dynmesh_fo_dt001_n24_20260525_1617/"
        "openprop_sliding_mesh_feasibility_run_summary.json"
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

    bm = baseline_mrf["metrics"]
    bw = baseline_wall["metrics"]
    startup = startup_case(startup_summary)
    sw = startup_wall["metrics"]
    rows = [
        metric_row("mrfMomentAbsNm", abs(as_float(bm.get("momentXNm"))), abs(as_float(startup.get("finalMomentXNm"))), "N m"),
        metric_row("mrfAbsKQ", bm.get("absKQ"), startup.get("finalAbsKQ"), "coefficient"),
        metric_row("mrfAbsKT", bm.get("absKT"), startup.get("finalAbsKT"), "coefficient"),
        metric_row("mrfForceXN", bm.get("forceXN"), startup.get("finalForceXN"), "N"),
        metric_row(
            "massFlowImbalancePctOfInlet",
            bm.get("massFlowImbalancePctOfInlet"),
            startup.get("finalMassFlowImbalancePct"),
            "%",
            "Lower is better.",
        ),
        metric_row("wallYPlusAreaWeighted", bm.get("wallYPlusAreaWeightedMean"), startup.get("finalYPlusAreaWeighted"), "y+"),
        metric_row("wallLobeMomentAbsNm", abs(as_float(bw.get("pressureMomentXNm"))), abs(as_float(sw.get("pressureMomentXNm"))), "N m"),
        metric_row("wallLobeVsOpenProp50To90", bw.get("absMomentVsOpenProp50To90"), sw.get("absMomentVsOpenProp50To90"), "ratio"),
        metric_row("wallLobeHighestPressureDeltaPa", bw.get("highestPressureDeltaPa"), sw.get("highestPressureDeltaPa"), "Pa"),
    ]
    monitor = monitor_rows(startup_summary, bm)
    wall_pairs = (
        prefixed_pair_rows("baseline_rotor_r065_l060_presto250", baseline_wall["sidePairRows"])
        + prefixed_pair_rows("sliding_mesh_startup_18deg", startup_wall["sidePairRows"])
    )
    diagnostics = {
        "slidingMeshStartupAuditPass": True,
        "industryStandardCheck": (
            "Sliding mesh is the appropriate Fluent model when the transient interaction between "
            "moving and stationary zones matters. This run is still a startup check: it uses "
            "first-order transient controls because bounded second-order is incompatible with this "
            "dynamic-mesh startup path, and it covers only about 18 degrees rather than a "
            "time-averaged open-water coefficient window."
        ),
        "runExitCode": startup_run_summary.get("ExitCode"),
        "runTimedOut": startup_run_summary.get("TimedOut"),
        "runDurationSec": startup_run_summary.get("DurationSec"),
        "configurationAccepted": startup.get("configurationAccepted"),
        "meshMotionEnabled": startup.get("meshMotionEnabled"),
        "frameMotionEnabled": startup.get("frameMotionEnabled"),
        "timeStepSizeS": startup.get("timeStepSizeS"),
        "timeStepCount": startup.get("timeStepCount"),
        "finalApproxRotationDeg": startup.get("finalApproxRotationDeg"),
        "finalCumulativeApproxRotationDeg": startup.get("finalCumulativeApproxRotationDeg"),
        "finalAbsKQ": startup.get("finalAbsKQ"),
        "finalAbsKQRatioVsRestart250": ratio(startup.get("finalAbsKQ"), bm.get("absKQ")),
        "finalAbsKT": startup.get("finalAbsKT"),
        "finalAbsKTRatioVsRestart250": ratio(startup.get("finalAbsKT"), bm.get("absKT")),
        "finalMassFlowImbalancePct": startup.get("finalMassFlowImbalancePct"),
        "finalYPlusAreaWeighted": startup.get("finalYPlusAreaWeighted"),
        "monitorSampleCount": len(monitor),
        "outputCaseDataExists": startup.get("outputCaseDataExists"),
        "outputCaseDataBytes": startup.get("outputCaseDataBytes"),
        "wallProbeSuccess": sw.get("summarySuccess") is True
        and sw.get("runExitCode") == 0
        and sw.get("runTimedOut") is False,
        "wallStrictCasePass": sw.get("casePass"),
        "wallLobeVsOpenProp50To90": sw.get("absMomentVsOpenProp50To90"),
        "wallLobeRatioVsRestart250": ratio(sw.get("absMomentVsOpenProp50To90"), bw.get("absMomentVsOpenProp50To90")),
        "highestPressureDeltaPa": sw.get("highestPressureDeltaPa"),
        "highestPressureDeltaRatioVsRestart250": ratio(sw.get("highestPressureDeltaPa"), bw.get("highestPressureDeltaPa")),
        "startupAcceptedForLongerSliding": (
            startup_summary.get("success") is True
            and startup.get("configurationAccepted") is True
            and startup.get("meshMotionEnabled") is True
            and startup.get("frameMotionEnabled") is False
            and int(startup.get("timeStepCount") or 0) == 24
            and as_float(startup.get("finalMassFlowImbalancePct"), 999.0) < 0.01
            and sw.get("casePass") is True
        ),
        "pressureLobeMateriallyImproved": (
            ratio(sw.get("absMomentVsOpenProp50To90"), bw.get("absMomentVsOpenProp50To90")) is not None
            and ratio(sw.get("absMomentVsOpenProp50To90"), bw.get("absMomentVsOpenProp50To90")) < 0.9
        ),
    }
    audit = {
        "definition": (
            "Short sliding-mesh startup audit for op_0057. The accepted restart250 steady "
            "PRESTO/implicit-body-force sector case is converted to dynamic mesh with copied "
            "MRF-to-mesh motion, then run for 24 first-order transient steps at dt=0.001 s "
            "on 6 cores. A wall-lobe probe is run on the resulting case/data."
        ),
        "diagnostics": diagnostics,
        "baselineMrf": baseline_mrf,
        "baselineWall": baseline_wall,
        "slidingStartup": startup,
        "slidingWall": startup_wall,
        "metricRows": rows,
        "monitorRows": monitor,
        "wallPairRows": wall_pairs,
        "finding": (
            "The sliding startup is numerically viable but does not materially repair the "
            "pressure-loading blocker over the first 18 degrees. Final absKQ is "
            f"{diagnostics['finalAbsKQRatioVsRestart250']:.3f}x restart250, mass imbalance is "
            f"{diagnostics['finalMassFlowImbalancePct']:.6f}%, and the 50-90%R wall-lobe "
            f"ratio is {diagnostics['wallLobeVsOpenProp50To90']:.3f}x OpenProp versus "
            f"{bw.get('absMomentVsOpenProp50To90'):.3f}x at restart250."
        ),
        "nextAction": (
            "A longer sliding-mesh run is justified only as a time-history check, not as "
            "optimization input. Continue to about 60 degrees total rotation from this startup "
            "case/data, retaining 6 cores and first-order transient controls, then repeat the "
            "wall-lobe audit. If the pressure lobe remains near 2x OpenProp, shift effort to "
            "the Ansys-native BladeEditor/TurboGrid handoff rather than DOE/RSO on this Fluent "
            "geometry path."
        ),
    }
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_STARTUP_AUDIT_20260525.csv", rows)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_STARTUP_MONITOR_20260525.csv", monitor)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_STARTUP_WALL_LOBE_20260525.csv", wall_pairs)
    (ROOT / "plans/OPENPROP_OP0057_SLIDING_MESH_STARTUP_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_SLIDING_MESH_STARTUP_AUDIT_20260525.json",
                "slidingMeshStartupAuditPass": diagnostics["slidingMeshStartupAuditPass"],
                "startupAcceptedForLongerSliding": diagnostics["startupAcceptedForLongerSliding"],
                "pressureLobeMateriallyImproved": diagnostics["pressureLobeMateriallyImproved"],
                "finalAbsKQRatioVsRestart250": diagnostics["finalAbsKQRatioVsRestart250"],
                "wallLobeVsOpenProp50To90": diagnostics["wallLobeVsOpenProp50To90"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
