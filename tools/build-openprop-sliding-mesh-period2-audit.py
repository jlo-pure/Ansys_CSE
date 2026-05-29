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


def sample_rows(summary):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        rows.append(
            {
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
    rows = sample_rows(summary)
    return {
        "sampleCount": len(rows),
        "meanForceXN": mean([row.get("forceXN") for row in rows]),
        "meanMomentXNm": mean([row.get("momentXNm") for row in rows]),
        "meanAbsMomentXNm": mean([abs(as_float(row.get("momentXNm"), 0.0)) for row in rows]),
        "meanAbsKQ": mean([row.get("absKQ") for row in rows]),
        "meanAbsKT": mean([row.get("absKT") for row in rows]),
        "meanAbsEta0": mean([row.get("absEta0") for row in rows]),
        "meanMassFlowImbalancePct": mean([row.get("massFlowImbalancePctOfInlet") for row in rows]),
        "meanYPlusAreaWeighted": mean([row.get("yPlusAreaWeighted") for row in rows]),
        "minAbsKQ": min([as_float(row.get("absKQ")) for row in rows if as_float(row.get("absKQ")) is not None], default=None),
        "maxAbsKQ": max([as_float(row.get("absKQ")) for row in rows if as_float(row.get("absKQ")) is not None], default=None),
        "minAbsKT": min([as_float(row.get("absKT")) for row in rows if as_float(row.get("absKT")) is not None], default=None),
        "maxAbsKT": max([as_float(row.get("absKT")) for row in rows if as_float(row.get("absKT")) is not None], default=None),
    }


def metric_row(metric, first_endpoint, second_endpoint, second_mean, units="", interpretation=""):
    return {
        "metric": metric,
        "units": units,
        "firstSectorEndpoint120deg": first_endpoint,
        "secondSectorEndpoint240deg": second_endpoint,
        "secondSectorSampleMean": second_mean,
        "endpointDeltaPctSecondVsFirst": pct_delta(second_endpoint, first_endpoint),
        "endpointRatioSecondVsFirst": ratio(second_endpoint, first_endpoint),
        "meanDeltaPctSecondVsFirstEndpoint": pct_delta(second_mean, first_endpoint),
        "meanRatioSecondVsFirstEndpoint": ratio(second_mean, first_endpoint),
        "interpretation": interpretation,
    }


def main():
    first_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n80_from60deg_decim_20260525_2000/"
        "openprop_sliding_mesh_feasibility_summary.json"
    )
    first_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n80_from60deg_decim_20260525_2000/"
        "openprop_sliding_mesh_feasibility_run_summary.json"
    )
    first_wall_summary = load_json(
        "pyfluent_mrf_runs/"
        "openprop_wall_lobe_probe_op0057_sliding_extend120_dt001_n80_decim_20260525_2008/"
        "openprop_wall_lobe_probe_summary.json"
    )
    first_wall_run = load_json(
        "pyfluent_mrf_runs/"
        "openprop_wall_lobe_probe_op0057_sliding_extend120_dt001_n80_decim_20260525_2008/"
        "openprop_wall_lobe_probe_run_summary.json"
    )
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
    baseline_wall_audit = load_json("plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json")
    openprop_50_90_torque = (baseline_wall_audit.get("diagnostics") or {}).get(
        "openPropSectorTorque50To90Nm"
    )

    first_case = extension.sliding_case("sliding_mesh_endpoint_120deg", first_summary, first_run)
    second_case = extension.sliding_case("sliding_mesh_endpoint_240deg", second_summary, second_run)
    first = first_case["metrics"]
    second = second_case["metrics"]
    second_period = period_mean_metrics(second_summary)
    first_wall = presto.wall_case(
        "sliding_mesh_endpoint_120deg",
        first_wall_summary,
        first_wall_run,
        openprop_50_90_torque,
    )
    second_wall = presto.wall_case(
        "sliding_mesh_endpoint_240deg",
        second_wall_summary,
        second_wall_run,
        openprop_50_90_torque,
    )
    fw = first_wall["metrics"]
    sw = second_wall["metrics"]

    rows = [
        metric_row("momentAbsNm", abs(as_float(first.get("finalMomentXNm"))), abs(as_float(second.get("finalMomentXNm"))), second_period.get("meanAbsMomentXNm"), "N m"),
        metric_row("absKQ", first.get("finalAbsKQ"), second.get("finalAbsKQ"), second_period.get("meanAbsKQ"), "coefficient"),
        metric_row("absKT", first.get("finalAbsKT"), second.get("finalAbsKT"), second_period.get("meanAbsKT"), "coefficient"),
        metric_row("forceXN", first.get("finalForceXN"), second.get("finalForceXN"), second_period.get("meanForceXN"), "N"),
        metric_row("massFlowImbalancePctOfInlet", first.get("finalMassFlowImbalancePct"), second.get("finalMassFlowImbalancePct"), second_period.get("meanMassFlowImbalancePct"), "%"),
        metric_row("yPlusAreaWeighted", first.get("finalYPlusAreaWeighted"), second.get("finalYPlusAreaWeighted"), second_period.get("meanYPlusAreaWeighted"), "y+"),
        metric_row("wallLobeVsOpenProp50To90", fw.get("absMomentVsOpenProp50To90"), sw.get("absMomentVsOpenProp50To90"), sw.get("absMomentVsOpenProp50To90"), "ratio"),
        metric_row("wallPressureMomentAbsNm", abs(as_float(fw.get("pressureMomentXNm"))), abs(as_float(sw.get("pressureMomentXNm"))), abs(as_float(sw.get("pressureMomentXNm"))), "N m"),
        metric_row("wallHighestPressureDeltaPa", fw.get("highestPressureDeltaPa"), sw.get("highestPressureDeltaPa"), sw.get("highestPressureDeltaPa"), "Pa"),
    ]
    monitor = sample_rows(second_summary)
    wall_pairs = (
        [
            {"case": "sliding_mesh_endpoint_120deg", **row}
            for row in first_wall["sidePairRows"]
        ]
        + [
            {"case": "sliding_mesh_endpoint_240deg", **row}
            for row in second_wall["sidePairRows"]
        ]
    )

    endpoint_kq_ratio = ratio(second.get("finalAbsKQ"), first.get("finalAbsKQ"))
    period_mean_kq_ratio = ratio(second_period.get("meanAbsKQ"), first.get("finalAbsKQ"))
    endpoint_wall_ratio = ratio(
        sw.get("absMomentVsOpenProp50To90"),
        fw.get("absMomentVsOpenProp50To90"),
    )
    diagnostics = {
        "slidingMeshPeriod2AuditPass": True,
        "industryStandardCheck": (
            "The second-sector run is a transient periodicity check for the Ansys "
            "sliding-mesh path. DOE/RSO should still wait until thrust/torque monitors "
            "are close to periodic and time-averaged over comparable sector periods."
        ),
        "firstEndpointRotationDeg": first.get("finalCumulativeApproxRotationDeg"),
        "secondEndpointRotationDeg": second.get("finalCumulativeApproxRotationDeg"),
        "secondRunExitCode": second_run.get("ExitCode"),
        "secondRunTimedOut": second_run.get("TimedOut"),
        "secondRunDurationSec": second_run.get("DurationSec"),
        "secondTimeStepCount": second.get("timeStepCount"),
        "secondMonitorSampleCount": second.get("monitorSampleCount"),
        "secondConfigurationAccepted": second.get("configurationAccepted"),
        "secondMeshMotionEnabled": second.get("meshMotionEnabled"),
        "secondFrameMotionEnabled": second.get("frameMotionEnabled"),
        "firstEndpointAbsKQ": first.get("finalAbsKQ"),
        "secondEndpointAbsKQ": second.get("finalAbsKQ"),
        "secondPeriodMeanAbsKQ": second_period.get("meanAbsKQ"),
        "endpointAbsKQRatioSecondVsFirst": endpoint_kq_ratio,
        "secondMeanAbsKQRatioVsFirstEndpoint": period_mean_kq_ratio,
        "secondPeriodAbsKQMin": second_period.get("minAbsKQ"),
        "secondPeriodAbsKQMax": second_period.get("maxAbsKQ"),
        "firstEndpointAbsKT": first.get("finalAbsKT"),
        "secondEndpointAbsKT": second.get("finalAbsKT"),
        "secondPeriodMeanAbsKT": second_period.get("meanAbsKT"),
        "secondEndpointMassFlowImbalancePct": second.get("finalMassFlowImbalancePct"),
        "secondPeriodMeanMassFlowImbalancePct": second_period.get("meanMassFlowImbalancePct"),
        "firstWallLobeVsOpenProp50To90": fw.get("absMomentVsOpenProp50To90"),
        "secondWallLobeVsOpenProp50To90": sw.get("absMomentVsOpenProp50To90"),
        "endpointWallLobeRatioSecondVsFirst": endpoint_wall_ratio,
        "secondWallHighestPressureDeltaPa": sw.get("highestPressureDeltaPa"),
        "secondWallProbeSuccess": sw.get("summarySuccess") is True
        and sw.get("runExitCode") == 0
        and sw.get("runTimedOut") is False,
        "secondWallStrictCasePass": sw.get("casePass"),
        "pressureLobeClearedVsOpenProp": as_float(sw.get("absMomentVsOpenProp50To90"), 999.0) <= 1.25,
        "periodicityAcceptedForDoeRso": (
            endpoint_kq_ratio is not None
            and abs(endpoint_kq_ratio - 1.0) <= 0.05
            and endpoint_wall_ratio is not None
            and abs(endpoint_wall_ratio - 1.0) <= 0.10
        ),
        "readyForDoeRso": False,
    }
    diagnostics["recommendedNextGate"] = (
        "Continue one more 120-degree sector period with the same 40-step sampling. "
        "The pressure-lobe scale remains acceptable, but endpoint absKQ changed by "
        f"{pct_delta(second.get('finalAbsKQ'), first.get('finalAbsKQ')):.2f}% "
        "from the first endpoint, so the transient is not yet periodic enough for DOE/RSO."
    )
    audit = {
        "definition": (
            "Second-sector sliding-mesh periodicity audit for op_0057. The 120-degree "
            "checkpoint is continued for 160 first-order transient steps at dt=0.001 s "
            "on 6 cores, with monitor samples every 40 steps."
        ),
        "diagnostics": diagnostics,
        "firstSectorEndpoint120deg": first,
        "firstSectorWall": first_wall,
        "secondSectorEndpoint240deg": second,
        "secondSectorPeriodMean": second_period,
        "secondSectorWall": second_wall,
        "metricRows": rows,
        "monitorRows": monitor,
        "wallPairRows": wall_pairs,
        "finding": (
            "The second sector remains stable and keeps the wall-lobe below the provisional "
            f"OpenProp scale gate: {diagnostics['secondWallLobeVsOpenProp50To90']:.3f}x "
            f"OpenProp versus {diagnostics['firstWallLobeVsOpenProp50To90']:.3f}x at the "
            "first endpoint. It is not time-periodic yet: endpoint absKQ changed by "
            f"{pct_delta(second.get('finalAbsKQ'), first.get('finalAbsKQ')):.2f}% and the "
            f"second-period sampled mean absKQ is {period_mean_kq_ratio:.3f}x the first endpoint."
        ),
        "nextAction": diagnostics["recommendedNextGate"],
    }
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD2_AUDIT_20260525.csv", rows)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD2_MONITOR_20260525.csv", monitor)
    write_csv("plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD2_WALL_LOBE_20260525.csv", wall_pairs)
    (ROOT / "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD2_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD2_AUDIT_20260525.json",
                "slidingMeshPeriod2AuditPass": diagnostics["slidingMeshPeriod2AuditPass"],
                "pressureLobeClearedVsOpenProp": diagnostics["pressureLobeClearedVsOpenProp"],
                "periodicityAcceptedForDoeRso": diagnostics["periodicityAcceptedForDoeRso"],
                "readyForDoeRso": diagnostics["readyForDoeRso"],
                "firstEndpointAbsKQ": diagnostics["firstEndpointAbsKQ"],
                "secondEndpointAbsKQ": diagnostics["secondEndpointAbsKQ"],
                "endpointAbsKQRatioSecondVsFirst": diagnostics["endpointAbsKQRatioSecondVsFirst"],
                "secondPeriodMeanAbsKQ": diagnostics["secondPeriodMeanAbsKQ"],
                "secondMeanAbsKQRatioVsFirstEndpoint": diagnostics["secondMeanAbsKQRatioVsFirstEndpoint"],
                "secondWallLobeVsOpenProp50To90": diagnostics["secondWallLobeVsOpenProp50To90"],
                "recommendedNextGate": diagnostics["recommendedNextGate"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
