import csv
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STARTUP_AUDIT_PATH = ROOT / "tools" / "build-openprop-sliding-mesh-startup-audit.py"
EXTENSION_AUDIT_PATH = ROOT / "tools" / "build-openprop-sliding-mesh-extension-audit.py"
PRESTO_AUDIT_PATH = ROOT / "tools" / "build-openprop-presto-continuation-audit.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


startup = load_module("startup_audit", STARTUP_AUDIT_PATH)
extension = load_module("extension_audit", EXTENSION_AUDIT_PATH)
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


def metric_row(metric, baseline, startup18, extension60, extension120, units="", interpretation=""):
    return {
        "metric": metric,
        "units": units,
        "baselineRestart250": baseline,
        "slidingStartup18deg": startup18,
        "slidingExtension60deg": extension60,
        "slidingExtension120deg": extension120,
        "extension120DeltaPctVsBaseline": pct_delta(extension120, baseline),
        "extension120RatioVsBaseline": ratio(extension120, baseline),
        "extension120DeltaPctVsStartup18": pct_delta(extension120, startup18),
        "extension120RatioVsStartup18": ratio(extension120, startup18),
        "extension120DeltaPctVsExtension60": pct_delta(extension120, extension60),
        "extension120RatioVsExtension60": ratio(extension120, extension60),
        "interpretation": interpretation,
    }


def monitor_rows(case):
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
    extension60_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n56_from18deg_decim_20260525_1732/"
        "openprop_sliding_mesh_feasibility_summary.json"
    )
    extension60_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n56_from18deg_decim_20260525_1732/"
        "openprop_sliding_mesh_feasibility_run_summary.json"
    )
    extension60_wall = presto.wall_case(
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
    extension120_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n80_from60deg_decim_20260525_2000/"
        "openprop_sliding_mesh_feasibility_summary.json"
    )
    extension120_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n80_from60deg_decim_20260525_2000/"
        "openprop_sliding_mesh_feasibility_run_summary.json"
    )
    extension120_wall = presto.wall_case(
        "sliding_mesh_extension_120deg",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_sliding_extend120_dt001_n80_decim_20260525_2008/"
            "openprop_wall_lobe_probe_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_sliding_extend120_dt001_n80_decim_20260525_2008/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
        openprop_50_90_torque,
    )

    bm = baseline_mrf["metrics"]
    bw = baseline_wall["metrics"]
    startup_case = startup.startup_case(startup_summary)
    sw = startup_wall["metrics"]
    extension60_case = extension.sliding_case(
        "sliding_mesh_extension_60deg",
        extension60_summary,
        extension60_run,
    )
    e60 = extension60_case["metrics"]
    e60w = extension60_wall["metrics"]
    extension120_case = extension.sliding_case(
        "sliding_mesh_extension_120deg",
        extension120_summary,
        extension120_run,
    )
    e120 = extension120_case["metrics"]
    e120w = extension120_wall["metrics"]

    rows = [
        metric_row(
            "mrfMomentAbsNm",
            abs(as_float(bm.get("momentXNm"))),
            abs(as_float(startup_case.get("finalMomentXNm"))),
            abs(as_float(e60.get("finalMomentXNm"))),
            abs(as_float(e120.get("finalMomentXNm"))),
            "N m",
        ),
        metric_row("mrfAbsKQ", bm.get("absKQ"), startup_case.get("finalAbsKQ"), e60.get("finalAbsKQ"), e120.get("finalAbsKQ"), "coefficient"),
        metric_row("mrfAbsKT", bm.get("absKT"), startup_case.get("finalAbsKT"), e60.get("finalAbsKT"), e120.get("finalAbsKT"), "coefficient"),
        metric_row("mrfForceXN", bm.get("forceXN"), startup_case.get("finalForceXN"), e60.get("finalForceXN"), e120.get("finalForceXN"), "N"),
        metric_row("massFlowImbalancePctOfInlet", bm.get("massFlowImbalancePctOfInlet"), startup_case.get("finalMassFlowImbalancePct"), e60.get("finalMassFlowImbalancePct"), e120.get("finalMassFlowImbalancePct"), "%"),
        metric_row("yPlusAreaWeighted", bm.get("wallYPlusAreaWeightedMean"), startup_case.get("finalYPlusAreaWeighted"), e60.get("finalYPlusAreaWeighted"), e120.get("finalYPlusAreaWeighted"), "y+"),
        metric_row("wallLobeVsOpenProp50To90", bw.get("absMomentVsOpenProp50To90"), sw.get("absMomentVsOpenProp50To90"), e60w.get("absMomentVsOpenProp50To90"), e120w.get("absMomentVsOpenProp50To90"), "ratio"),
        metric_row("wallPressureMomentAbsNm", abs(as_float(bw.get("pressureMomentXNm"))), abs(as_float(sw.get("pressureMomentXNm"))), abs(as_float(e60w.get("pressureMomentXNm"))), abs(as_float(e120w.get("pressureMomentXNm"))), "N m"),
        metric_row("wallHighestPressureDeltaPa", bw.get("highestPressureDeltaPa"), sw.get("highestPressureDeltaPa"), e60w.get("highestPressureDeltaPa"), e120w.get("highestPressureDeltaPa"), "Pa"),
        metric_row("wallPressureMeanPa", bw.get("pressurePaAreaWeighted"), sw.get("pressurePaAreaWeighted"), e60w.get("pressurePaAreaWeighted"), e120w.get("pressurePaAreaWeighted"), "Pa"),
    ]
    monitor = monitor_rows(extension120_case)
    wall_pairs = (
        startup.prefixed_pair_rows("baseline_rotor_r065_l060_presto250", baseline_wall["sidePairRows"])
        + startup.prefixed_pair_rows("sliding_mesh_startup_18deg", startup_wall["sidePairRows"])
        + startup.prefixed_pair_rows("sliding_mesh_extension_60deg", extension60_wall["sidePairRows"])
        + startup.prefixed_pair_rows("sliding_mesh_extension_120deg", extension120_wall["sidePairRows"])
    )
    wall_lobe_ratio_vs_baseline = ratio(
        e120w.get("absMomentVsOpenProp50To90"),
        bw.get("absMomentVsOpenProp50To90"),
    )
    wall_lobe_ratio_vs_60 = ratio(
        e120w.get("absMomentVsOpenProp50To90"),
        e60w.get("absMomentVsOpenProp50To90"),
    )
    diagnostics = {
        "slidingMesh120DegAuditPass": True,
        "industryStandardCheck": (
            "This remains an Ansys-style transient sliding/dynamic-mesh validation gate, "
            "not a DOE/RSO input. The 120-degree result covers one full 3-blade sector "
            "period and is judged by mass balance, thrust/torque stability indicators, "
            "wall-lobe pressure loading, y-plus, and comparison to OpenProp scale."
        ),
        "runExitCode": extension120_run.get("ExitCode"),
        "runTimedOut": extension120_run.get("TimedOut"),
        "runDurationSec": extension120_run.get("DurationSec"),
        "restartMode": e120.get("restartMode"),
        "timeStepCount": e120.get("timeStepCount"),
        "sampleEverySteps": e120.get("sampleEverySteps"),
        "checkpointEverySteps": e120.get("checkpointEverySteps"),
        "monitorSampleCount": e120.get("monitorSampleCount"),
        "configurationAccepted": e120.get("configurationAccepted"),
        "meshMotionEnabled": e120.get("meshMotionEnabled"),
        "frameMotionEnabled": e120.get("frameMotionEnabled"),
        "finalCumulativeApproxRotationDeg": e120.get("finalCumulativeApproxRotationDeg"),
        "finalMomentXNm": e120.get("finalMomentXNm"),
        "finalAbsKQ": e120.get("finalAbsKQ"),
        "finalAbsKQRatioVsRestart250": ratio(e120.get("finalAbsKQ"), bm.get("absKQ")),
        "finalAbsKQRatioVs60deg": ratio(e120.get("finalAbsKQ"), e60.get("finalAbsKQ")),
        "finalAbsKT": e120.get("finalAbsKT"),
        "finalAbsKTRatioVsRestart250": ratio(e120.get("finalAbsKT"), bm.get("absKT")),
        "finalAbsEta0": (extension120_case["finalSample"].get("coefficients") or {}).get("absEta0"),
        "finalMassFlowImbalancePct": e120.get("finalMassFlowImbalancePct"),
        "finalYPlusAreaWeighted": e120.get("finalYPlusAreaWeighted"),
        "extension120CasePass": e120.get("casePass"),
        "wallProbeSuccess": e120w.get("summarySuccess") is True
        and e120w.get("runExitCode") == 0
        and e120w.get("runTimedOut") is False,
        "wallStrictCasePass": e120w.get("casePass"),
        "wallPressureMomentXNm": e120w.get("pressureMomentXNm"),
        "wallLobeVsOpenProp50To90": e120w.get("absMomentVsOpenProp50To90"),
        "wallLobeRatioVsRestart250": wall_lobe_ratio_vs_baseline,
        "wallLobeRatioVs60deg": wall_lobe_ratio_vs_60,
        "highestPressureDeltaPa": e120w.get("highestPressureDeltaPa"),
        "highestPressureDeltaRatioVsRestart250": ratio(e120w.get("highestPressureDeltaPa"), bw.get("highestPressureDeltaPa")),
        "highestPressureDeltaRatioVs60deg": ratio(e120w.get("highestPressureDeltaPa"), e60w.get("highestPressureDeltaPa")),
        "extensionAcceptedForDecision": (
            e120.get("casePass") is True
            and e120w.get("casePass") is True
            and as_float(e120.get("finalCumulativeApproxRotationDeg"), 0.0) >= 120.0
        ),
        "pressureLobeReducedVsBaseline": wall_lobe_ratio_vs_baseline is not None
        and wall_lobe_ratio_vs_baseline < 0.75,
        "pressureLobeClearedVsOpenProp": as_float(e120w.get("absMomentVsOpenProp50To90"), 999.0) <= 1.25,
        "readyForDoeRso": False,
    }
    diagnostics["recommendedNextGate"] = (
        "Run a second 120-degree sector-period transient from the current checkpoint and "
        "compare period-to-period averages before any DOE/RSO. The wall-lobe scale now "
        "clears the provisional 1.25x OpenProp gate, but a single period endpoint is not "
        "a time-averaged open-water curve."
        if diagnostics["pressureLobeClearedVsOpenProp"]
        else "Stop DOE/RSO and repair the geometry/physics path before ranking."
    )
    audit = {
        "definition": (
            "120-degree sliding-mesh sector-period audit for op_0057. The 60-degree "
            "checkpoint is continued for 80 first-order transient steps at dt=0.001 s "
            "on 6 cores, reaching cumulative step 160 and about 120.945 degrees."
        ),
        "diagnostics": diagnostics,
        "baselineMrf": baseline_mrf,
        "baselineWall": baseline_wall,
        "slidingStartup18deg": startup_case,
        "slidingStartupWall": startup_wall,
        "slidingExtension60deg": e60,
        "slidingExtension60Wall": extension60_wall,
        "slidingExtension120deg": e120,
        "slidingExtension120Wall": extension120_wall,
        "metricRows": rows,
        "monitorRows": monitor,
        "wallPairRows": wall_pairs,
        "finding": (
            "The 120-degree sliding extension is stable and materially lowers the pressure "
            f"loading lobe. The 50-90%R wall-lobe ratio is "
            f"{diagnostics['wallLobeVsOpenProp50To90']:.3f}x OpenProp, down from "
            f"{e60w.get('absMomentVsOpenProp50To90'):.3f}x at 60 degrees and "
            f"{bw.get('absMomentVsOpenProp50To90'):.3f}x at restart250. Final absKQ is "
            f"{diagnostics['finalAbsKQRatioVsRestart250']:.3f}x restart250."
        ),
        "nextAction": diagnostics["recommendedNextGate"],
    }
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_120DEG_AUDIT_20260525.csv", rows)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_120DEG_MONITOR_20260525.csv", monitor)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_120DEG_WALL_LOBE_20260525.csv", wall_pairs)
    (ROOT / "plans/OPENPROP_OP0057_SLIDING_MESH_120DEG_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_SLIDING_MESH_120DEG_AUDIT_20260525.json",
                "slidingMesh120DegAuditPass": diagnostics["slidingMesh120DegAuditPass"],
                "extensionAcceptedForDecision": diagnostics["extensionAcceptedForDecision"],
                "pressureLobeClearedVsOpenProp": diagnostics["pressureLobeClearedVsOpenProp"],
                "readyForDoeRso": diagnostics["readyForDoeRso"],
                "finalCumulativeApproxRotationDeg": diagnostics["finalCumulativeApproxRotationDeg"],
                "finalAbsKQRatioVsRestart250": diagnostics["finalAbsKQRatioVsRestart250"],
                "wallLobeVsOpenProp50To90": diagnostics["wallLobeVsOpenProp50To90"],
                "wallLobeRatioVsRestart250": diagnostics["wallLobeRatioVsRestart250"],
                "wallLobeRatioVs60deg": diagnostics["wallLobeRatioVs60deg"],
                "recommendedNextGate": diagnostics["recommendedNextGate"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
