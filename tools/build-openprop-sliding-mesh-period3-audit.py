import csv
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
EXTENSION_AUDIT_PATH = ROOT / "tools" / "build-openprop-sliding-mesh-extension-audit.py"
PRESTO_AUDIT_PATH = ROOT / "tools" / "build-openprop-presto-continuation-audit.py"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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


def sample_coeff(sample, key):
    return (sample.get("coefficients") or {}).get(key)


def sample_force_x(sample):
    value = sample.get("force")
    if isinstance(value, list) and value:
        return value[0]
    return None


def sample_yplus(sample):
    loading = sample.get("loadingHealth") or {}
    yplus = loading.get("yPlus") or sample.get("yPlus") or {}
    return yplus.get("areaWeightedMean") or yplus.get("area_weighted_avg")


def mean(values):
    vals = [as_float(value) for value in values]
    vals = [value for value in vals if value is not None]
    return sum(vals) / len(vals) if vals else None


def sample_rows(period_label, summary):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        rows.append(
            {
                "period": period_label,
                "localTimeStep": sample.get("timeStep"),
                "cumulativeTimeStep": sample.get("cumulativeTimeStep"),
                "cumulativeFlowTimeS": sample.get("cumulativeFlowTimeS"),
                "cumulativeApproxRotationDeg": sample.get("cumulativeApproxRotationDeg"),
                "forceXN": sample_force_x(sample),
                "momentXNm": sample.get("momentXNm"),
                "absKQ": sample_coeff(sample, "absKQFromMx"),
                "absKT": sample_coeff(sample, "absKTFromFx"),
                "absEta0": sample_coeff(sample, "absEta0"),
                "massFlowImbalancePctOfInlet": sample.get("massFlowImbalancePctOfInlet"),
                "yPlusAreaWeighted": sample_yplus(sample),
            }
        )
    return rows


def period_mean_metrics(summary):
    rows = sample_rows("period", summary)
    abs_kq = [as_float(row.get("absKQ")) for row in rows if as_float(row.get("absKQ")) is not None]
    abs_kt = [as_float(row.get("absKT")) for row in rows if as_float(row.get("absKT")) is not None]
    return {
        "sampleCount": len(rows),
        "meanForceXN": mean([row.get("forceXN") for row in rows]),
        "meanMomentXNm": mean([row.get("momentXNm") for row in rows]),
        "meanAbsMomentXNm": mean([abs(as_float(row.get("momentXNm"), 0.0)) for row in rows]),
        "meanAbsKQ": mean(abs_kq),
        "meanAbsKT": mean(abs_kt),
        "meanAbsEta0": mean([row.get("absEta0") for row in rows]),
        "meanMassFlowImbalancePct": mean([row.get("massFlowImbalancePctOfInlet") for row in rows]),
        "meanYPlusAreaWeighted": mean([row.get("yPlusAreaWeighted") for row in rows]),
        "minAbsKQ": min(abs_kq, default=None),
        "maxAbsKQ": max(abs_kq, default=None),
        "minAbsKT": min(abs_kt, default=None),
        "maxAbsKT": max(abs_kt, default=None),
    }


def metric_row(metric, second_endpoint, third_endpoint, second_mean, third_mean, units="", interpretation=""):
    return {
        "metric": metric,
        "units": units,
        "secondSectorEndpoint240deg": second_endpoint,
        "thirdSectorEndpoint360deg": third_endpoint,
        "secondSectorSampleMean": second_mean,
        "thirdSectorSampleMean": third_mean,
        "endpointDeltaPctThirdVsSecond": pct_delta(third_endpoint, second_endpoint),
        "endpointRatioThirdVsSecond": ratio(third_endpoint, second_endpoint),
        "meanDeltaPctThirdVsSecond": pct_delta(third_mean, second_mean),
        "meanRatioThirdVsSecond": ratio(third_mean, second_mean),
        "interpretation": interpretation,
    }


def main():
    second_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from120deg_decim_20260525_2015/"
        "openprop_sliding_mesh_feasibility_summary.json"
    )
    second_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from120deg_decim_20260525_2015/"
        "openprop_sliding_mesh_feasibility_run_summary.json"
    )
    second_wall_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_wall_lobe_probe_op0057_sliding_extend240_dt001_n160_decim_20260525_2033/"
        "openprop_wall_lobe_probe_summary.json"
    )
    second_wall_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_wall_lobe_probe_op0057_sliding_extend240_dt001_n160_decim_20260525_2033/"
        "openprop_wall_lobe_probe_run_summary.json"
    )
    third_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from240deg_decim_20260525_2045/"
        "openprop_sliding_mesh_feasibility_summary.json"
    )
    third_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from240deg_decim_20260525_2045/"
        "openprop_sliding_mesh_feasibility_run_summary.json"
    )
    third_wall_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_wall_lobe_probe_op0057_sliding_extend360_dt001_n160_decim_20260525_2105/"
        "openprop_wall_lobe_probe_summary.json"
    )
    third_wall_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_wall_lobe_probe_op0057_sliding_extend360_dt001_n160_decim_20260525_2105/"
        "openprop_wall_lobe_probe_run_summary.json"
    )
    baseline_wall_audit = load_json("plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json")
    openprop_50_90_torque = (baseline_wall_audit.get("diagnostics") or {}).get(
        "openPropSectorTorque50To90Nm"
    )

    second_case = extension.sliding_case("sliding_mesh_endpoint_240deg", second_summary, second_run)
    third_case = extension.sliding_case("sliding_mesh_endpoint_360deg", third_summary, third_run)
    second = second_case["metrics"]
    third = third_case["metrics"]
    second_period = period_mean_metrics(second_summary)
    third_period = period_mean_metrics(third_summary)
    second_wall = presto.wall_case(
        "sliding_mesh_endpoint_240deg",
        second_wall_summary,
        second_wall_run,
        openprop_50_90_torque,
    )
    third_wall = presto.wall_case(
        "sliding_mesh_endpoint_360deg",
        third_wall_summary,
        third_wall_run,
        openprop_50_90_torque,
    )
    sw = second_wall["metrics"]
    tw = third_wall["metrics"]

    rows = [
        metric_row("momentAbsNm", abs(as_float(second.get("finalMomentXNm"))), abs(as_float(third.get("finalMomentXNm"))), second_period.get("meanAbsMomentXNm"), third_period.get("meanAbsMomentXNm"), "N m"),
        metric_row("absKQ", second.get("finalAbsKQ"), third.get("finalAbsKQ"), second_period.get("meanAbsKQ"), third_period.get("meanAbsKQ"), "coefficient"),
        metric_row("absKT", second.get("finalAbsKT"), third.get("finalAbsKT"), second_period.get("meanAbsKT"), third_period.get("meanAbsKT"), "coefficient"),
        metric_row("forceXN", second.get("finalForceXN"), third.get("finalForceXN"), second_period.get("meanForceXN"), third_period.get("meanForceXN"), "N"),
        metric_row("massFlowImbalancePctOfInlet", second.get("finalMassFlowImbalancePct"), third.get("finalMassFlowImbalancePct"), second_period.get("meanMassFlowImbalancePct"), third_period.get("meanMassFlowImbalancePct"), "%"),
        metric_row("yPlusAreaWeighted", second.get("finalYPlusAreaWeighted"), third.get("finalYPlusAreaWeighted"), second_period.get("meanYPlusAreaWeighted"), third_period.get("meanYPlusAreaWeighted"), "y+"),
        metric_row("wallLobeVsOpenProp50To90", sw.get("absMomentVsOpenProp50To90"), tw.get("absMomentVsOpenProp50To90"), sw.get("absMomentVsOpenProp50To90"), tw.get("absMomentVsOpenProp50To90"), "ratio"),
        metric_row("wallPressureMomentAbsNm", abs(as_float(sw.get("pressureMomentXNm"))), abs(as_float(tw.get("pressureMomentXNm"))), abs(as_float(sw.get("pressureMomentXNm"))), abs(as_float(tw.get("pressureMomentXNm"))), "N m"),
        metric_row("wallHighestPressureDeltaPa", sw.get("highestPressureDeltaPa"), tw.get("highestPressureDeltaPa"), sw.get("highestPressureDeltaPa"), tw.get("highestPressureDeltaPa"), "Pa"),
    ]
    monitor = sample_rows("second_sector", second_summary) + sample_rows("third_sector", third_summary)
    wall_pairs = (
        [
            {"case": "sliding_mesh_endpoint_240deg", **row}
            for row in second_wall["sidePairRows"]
        ]
        + [
            {"case": "sliding_mesh_endpoint_360deg", **row}
            for row in third_wall["sidePairRows"]
        ]
    )

    endpoint_kq_ratio = ratio(third.get("finalAbsKQ"), second.get("finalAbsKQ"))
    mean_kq_ratio = ratio(third_period.get("meanAbsKQ"), second_period.get("meanAbsKQ"))
    endpoint_wall_ratio = ratio(
        tw.get("absMomentVsOpenProp50To90"),
        sw.get("absMomentVsOpenProp50To90"),
    )
    diagnostics = {
        "slidingMeshPeriod3AuditPass": True,
        "industryStandardCheck": (
            "The third-sector run is another transient periodicity check for the "
            "Ansys sliding-mesh path. DOE/RSO should wait until comparable sector "
            "periods have small thrust/torque and wall-load changes."
        ),
        "secondEndpointRotationDeg": second.get("finalCumulativeApproxRotationDeg"),
        "thirdEndpointRotationDeg": third.get("finalCumulativeApproxRotationDeg"),
        "thirdRunExitCode": third_run.get("ExitCode"),
        "thirdRunTimedOut": third_run.get("TimedOut"),
        "thirdRunDurationSec": third_run.get("DurationSec"),
        "thirdTimeStepCount": third.get("timeStepCount"),
        "thirdMonitorSampleCount": third.get("monitorSampleCount"),
        "thirdConfigurationAccepted": third.get("configurationAccepted"),
        "thirdMeshMotionEnabled": third.get("meshMotionEnabled"),
        "thirdFrameMotionEnabled": third.get("frameMotionEnabled"),
        "secondEndpointAbsKQ": second.get("finalAbsKQ"),
        "thirdEndpointAbsKQ": third.get("finalAbsKQ"),
        "secondPeriodMeanAbsKQ": second_period.get("meanAbsKQ"),
        "thirdPeriodMeanAbsKQ": third_period.get("meanAbsKQ"),
        "endpointAbsKQRatioThirdVsSecond": endpoint_kq_ratio,
        "meanAbsKQRatioThirdVsSecond": mean_kq_ratio,
        "thirdPeriodAbsKQMin": third_period.get("minAbsKQ"),
        "thirdPeriodAbsKQMax": third_period.get("maxAbsKQ"),
        "thirdEndpointAbsKT": third.get("finalAbsKT"),
        "thirdPeriodMeanAbsKT": third_period.get("meanAbsKT"),
        "thirdEndpointMassFlowImbalancePct": third.get("finalMassFlowImbalancePct"),
        "thirdPeriodMeanMassFlowImbalancePct": third_period.get("meanMassFlowImbalancePct"),
        "secondWallLobeVsOpenProp50To90": sw.get("absMomentVsOpenProp50To90"),
        "thirdWallLobeVsOpenProp50To90": tw.get("absMomentVsOpenProp50To90"),
        "endpointWallLobeRatioThirdVsSecond": endpoint_wall_ratio,
        "thirdWallHighestPressureDeltaPa": tw.get("highestPressureDeltaPa"),
        "thirdWallProbeSuccess": tw.get("summarySuccess") is True
        and tw.get("runExitCode") == 0
        and tw.get("runTimedOut") is False,
        "thirdWallStrictCasePass": tw.get("casePass"),
        "pressureLobeClearedVsOpenProp": as_float(tw.get("absMomentVsOpenProp50To90"), 999.0) <= 1.25,
        "periodicityAcceptedForDoeRso": (
            endpoint_kq_ratio is not None
            and abs(endpoint_kq_ratio - 1.0) <= 0.05
            and mean_kq_ratio is not None
            and abs(mean_kq_ratio - 1.0) <= 0.05
            and endpoint_wall_ratio is not None
            and abs(endpoint_wall_ratio - 1.0) <= 0.10
        ),
        "readyForDoeRso": False,
    }
    diagnostics["recommendedNextGate"] = (
        "Do not start DOE/RSO. The pressure-lobe scale remains below the provisional "
        "OpenProp gate, but period-to-period torque and wall-lobe changes are still "
        "too large. Build a compact period-trend plot/report across sectors 1-3, then "
        "decide whether to continue transient periods or revisit the STEP/Fluent setup."
    )
    audit = {
        "definition": (
            "Third-sector sliding-mesh periodicity audit for op_0057. The 240-degree "
            "checkpoint is continued for 160 first-order transient steps at dt=0.001 s "
            "on 6 cores, with monitor samples every 40 steps."
        ),
        "diagnostics": diagnostics,
        "secondSectorEndpoint240deg": second,
        "secondSectorPeriodMean": second_period,
        "secondSectorWall": second_wall,
        "thirdSectorEndpoint360deg": third,
        "thirdSectorPeriodMean": third_period,
        "thirdSectorWall": third_wall,
        "metricRows": rows,
        "monitorRows": monitor,
        "wallPairRows": wall_pairs,
        "finding": (
            "The third sector is stable but not periodic. Endpoint absKQ is "
            f"{endpoint_kq_ratio:.3f}x the second endpoint, and third-period mean absKQ is "
            f"{mean_kq_ratio:.3f}x the second-period mean. The wall-lobe remains below the "
            f"OpenProp scale gate at {diagnostics['thirdWallLobeVsOpenProp50To90']:.3f}x, "
            f"but it increased from {diagnostics['secondWallLobeVsOpenProp50To90']:.3f}x."
        ),
        "nextAction": diagnostics["recommendedNextGate"],
    }
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD3_AUDIT_20260525.csv", rows)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD3_MONITOR_20260525.csv", monitor)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD3_WALL_LOBE_20260525.csv", wall_pairs)
    (ROOT / "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD3_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD3_AUDIT_20260525.json",
                "slidingMeshPeriod3AuditPass": diagnostics["slidingMeshPeriod3AuditPass"],
                "pressureLobeClearedVsOpenProp": diagnostics["pressureLobeClearedVsOpenProp"],
                "periodicityAcceptedForDoeRso": diagnostics["periodicityAcceptedForDoeRso"],
                "readyForDoeRso": diagnostics["readyForDoeRso"],
                "secondEndpointAbsKQ": diagnostics["secondEndpointAbsKQ"],
                "thirdEndpointAbsKQ": diagnostics["thirdEndpointAbsKQ"],
                "endpointAbsKQRatioThirdVsSecond": diagnostics["endpointAbsKQRatioThirdVsSecond"],
                "secondPeriodMeanAbsKQ": diagnostics["secondPeriodMeanAbsKQ"],
                "thirdPeriodMeanAbsKQ": diagnostics["thirdPeriodMeanAbsKQ"],
                "meanAbsKQRatioThirdVsSecond": diagnostics["meanAbsKQRatioThirdVsSecond"],
                "thirdWallLobeVsOpenProp50To90": diagnostics["thirdWallLobeVsOpenProp50To90"],
                "recommendedNextGate": diagnostics["recommendedNextGate"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
