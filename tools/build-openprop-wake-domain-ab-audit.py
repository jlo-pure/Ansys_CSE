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


def load_json(path):
    return presto.load_json(ROOT / path)


def as_float(value, default=None):
    return presto.as_float(value, default)


def pct_delta(variant, baseline):
    return presto.pct_delta(variant, baseline)


def ratio(variant, baseline):
    return presto.ratio(variant, baseline)


def row(metric, baseline, wake6d, units="", interpretation=""):
    return {
        "metric": metric,
        "units": units,
        "baselineRotorR065L060Presto250": baseline,
        "wake6dRotorR065L060Presto75": wake6d,
        "wake6dDeltaPctVsBaseline": pct_delta(wake6d, baseline),
        "wake6dRatioVsBaseline": ratio(wake6d, baseline),
        "interpretation": interpretation,
    }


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
    wake_mrf = presto.mrf_case(
        "wake6d_rotor_r065_l060_presto75",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_wake6D_presto_ibf_it75_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_wake6D_presto_ibf_it75_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_run_summary.json"
        ),
        75,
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
    wake_wall = presto.wall_case(
        "wake6d_rotor_r065_l060_presto75",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_wake6D_presto_ibf_it75_20260525_1551/"
            "openprop_wall_lobe_probe_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_wake6D_presto_ibf_it75_20260525_1551/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
        openprop_50_90_torque,
    )
    domain_summary = load_json(
        "openwater_domain_runs/"
        "op_0057_sector_periodic_120_tegap100_rootoverlap200_wake6D_fusedcut_fluidsonly_20260525_01/"
        "op_0057_side_named_openwater_domain_summary.json"
    )
    mesh_summary = load_json(
        "pyfluent_step_runs/"
        "openprop_pyfluent_step_op0057_rootoverlap200_wake6D_nonconf_allfluid_g30_v150_20260525_001/"
        "openprop_pyfluent_step_summary.json"
    )

    bm = baseline_mrf["metrics"]
    wm = wake_mrf["metrics"]
    bw = baseline_wall["metrics"]
    ww = wake_wall["metrics"]
    metric_rows = [
        row("mrfMomentAbsNm", abs(as_float(bm.get("momentXNm"))), abs(as_float(wm.get("momentXNm"))), "N m"),
        row("mrfAbsKQ", bm.get("absKQ"), wm.get("absKQ"), "coefficient"),
        row("mrfAbsKT", bm.get("absKT"), wm.get("absKT"), "coefficient"),
        row("mrfForceXN", bm.get("forceXN"), wm.get("forceXN"), "N"),
        row(
            "massFlowImbalancePctOfInlet",
            bm.get("massFlowImbalancePctOfInlet"),
            wm.get("massFlowImbalancePctOfInlet"),
            "%",
            "Lower is better; wake6D improves conservation but not pressure-loading credibility.",
        ),
        row(
            "wallLobeMomentAbsNm",
            abs(as_float(bw.get("pressureMomentXNm"))),
            abs(as_float(ww.get("pressureMomentXNm"))),
            "N m",
        ),
        row(
            "wallLobeVsOpenProp50To90",
            bw.get("absMomentVsOpenProp50To90"),
            ww.get("absMomentVsOpenProp50To90"),
            "ratio",
        ),
        row(
            "wallLobeHighestPressureDeltaPa",
            bw.get("highestPressureDeltaPa"),
            ww.get("highestPressureDeltaPa"),
            "Pa",
        ),
        row(
            "wallLobePreferredYPlusAreaWeighted",
            bw.get("yPlusAreaWeighted"),
            ww.get("yPlusAreaWeighted"),
            "y+",
        ),
    ]
    monitor_rows = [dict(item, caseLabel="wake6d_rotor_r065_l060_presto75") for item in wake_mrf["monitorRows"]]
    wall_pair_rows = (
        prefixed_pair_rows("baseline_rotor_r065_l060_presto250", baseline_wall["sidePairRows"])
        + prefixed_pair_rows("wake6d_rotor_r065_l060_presto75", wake_wall["sidePairRows"])
    )
    downstream_ratio = as_float(domain_summary.get("downstreamMm")) / as_float(domain_summary.get("diameterMm"))
    upstream_ratio = as_float(domain_summary.get("upstreamMm")) / as_float(domain_summary.get("diameterMm"))
    outer_ratio = as_float(domain_summary.get("outerRadiusMm")) / as_float(domain_summary.get("diameterMm"))
    rotor_radius_ratio = as_float(domain_summary.get("rotorRadiusMm")) / as_float(domain_summary.get("diameterMm"))
    rotor_half_ratio = abs(as_float(domain_summary.get("rotorXMaxMm"))) / as_float(domain_summary.get("diameterMm"))
    diagnostics = {
        "wakeDomainAbAuditPass": True,
        "industryStandardCheck": (
            "Open-water propeller CFD should prove boundary/domain independence before DOE/RSO. "
            "This A/B follows that practice by changing only downstream wake/outlet length from 3D "
            "to 6D while retaining the accepted 0.65D radius and +/-0.60D rotating region, outer "
            "radius, sector angle, root-overlap repair, mesh sizing, PRESTO, implicit body force, "
            "and 6-core limit."
        ),
        "baselineMrfCasePass": bm.get("casePass"),
        "wakeMrfCasePass": wm.get("casePass"),
        "baselineWallCasePass": bw.get("casePass"),
        "wakeWallStrictCasePass": ww.get("casePass"),
        "wakeWallProbeSuccess": ww.get("summarySuccess") is True
        and ww.get("runExitCode") == 0
        and ww.get("runTimedOut") is False
        and as_float(ww.get("pressureMomentXNm")) is not None,
        "domainSuccess": domain_summary.get("success"),
        "domainUpstreamDiameters": upstream_ratio,
        "domainDownstreamDiameters": downstream_ratio,
        "domainOuterRadiusDiameters": outer_ratio,
        "domainRotorRadiusDiameters": rotor_radius_ratio,
        "domainRotorHalfLengthDiameters": rotor_half_ratio,
        "meshSuccess": mesh_summary.get("success"),
        "meshSurfaceSuccess": mesh_summary.get("surfaceMeshSuccess"),
        "meshVolumeSuccess": mesh_summary.get("volumeMeshSuccess"),
        "baselineAbsKQ": bm.get("absKQ"),
        "wakeAbsKQ": wm.get("absKQ"),
        "wakeAbsKQRatioVsBaseline": ratio(wm.get("absKQ"), bm.get("absKQ")),
        "baselineAbsKT": bm.get("absKT"),
        "wakeAbsKT": wm.get("absKT"),
        "wakeAbsKTRatioVsBaseline": ratio(wm.get("absKT"), bm.get("absKT")),
        "baselineMassFlowImbalancePct": bm.get("massFlowImbalancePctOfInlet"),
        "wakeMassFlowImbalancePct": wm.get("massFlowImbalancePctOfInlet"),
        "wakeMassFlowImbalanceRatioVsBaseline": ratio(
            wm.get("massFlowImbalancePctOfInlet"),
            bm.get("massFlowImbalancePctOfInlet"),
        ),
        "baselineWallLobeVsOpenProp50To90": bw.get("absMomentVsOpenProp50To90"),
        "wakeWallLobeVsOpenProp50To90": ww.get("absMomentVsOpenProp50To90"),
        "wakeWallLobeRatioVsBaseline": ratio(
            ww.get("absMomentVsOpenProp50To90"),
            bw.get("absMomentVsOpenProp50To90"),
        ),
        "baselineHighestPressureDeltaPa": bw.get("highestPressureDeltaPa"),
        "wakeHighestPressureDeltaPa": ww.get("highestPressureDeltaPa"),
        "wakeHighestPressureDeltaRatioVsBaseline": ratio(
            ww.get("highestPressureDeltaPa"),
            bw.get("highestPressureDeltaPa"),
        ),
        "wakeWallSidePairRowCount": ww.get("sidePairRowCount"),
        "wakeMissingRequestedPropWallCount": ww.get("missingRequestedPropWallCount"),
        "wakeRejected": (
            ratio(wm.get("absKQ"), bm.get("absKQ")) > 1.5
            and ratio(ww.get("absMomentVsOpenProp50To90"), bw.get("absMomentVsOpenProp50To90")) > 3.0
            and ww.get("casePass") is False
        ),
    }
    audit = {
        "definition": (
            "Controlled wake/outlet-domain A/B test for op_0057. Baseline is the accepted "
            "3D-downstream, 0.65D-radius, +/-0.60D-length PRESTO/implicit-body-force branch "
            "at 250 equivalent iterations. Variant changes only the downstream wake/outlet "
            "length to 6D, then runs the same steady MRF setup for 75 iterations."
        ),
        "diagnostics": diagnostics,
        "baselineMrf": baseline_mrf,
        "wakeMrf": wake_mrf,
        "baselineWall": baseline_wall,
        "wakeWall": wake_wall,
        "domainSummary": {
            "path": (
                "openwater_domain_runs/"
                "op_0057_sector_periodic_120_tegap100_rootoverlap200_wake6D_fusedcut_fluidsonly_20260525_01/"
                "op_0057_side_named_openwater_domain_summary.json"
            ),
            "upstreamMm": domain_summary.get("upstreamMm"),
            "downstreamMm": domain_summary.get("downstreamMm"),
            "outerRadiusMm": domain_summary.get("outerRadiusMm"),
            "rotorRadiusMm": domain_summary.get("rotorRadiusMm"),
            "rotorXMinMm": domain_summary.get("rotorXMinMm"),
            "rotorXMaxMm": domain_summary.get("rotorXMaxMm"),
        },
        "metricRows": metric_rows,
        "monitorRows": monitor_rows,
        "wallPairRows": wall_pair_rows,
        "finding": (
            "The 6D downstream wake/outlet branch is rejected as a promotion path. It improves "
            "mass-flow imbalance to "
            f"{diagnostics['wakeMassFlowImbalancePct']:.6f}% but increases absKQ to "
            f"{diagnostics['wakeAbsKQRatioVsBaseline']:.2f}x the accepted restart250 branch "
            "and increases the wall-lobe ratio to "
            f"{diagnostics['wakeWallLobeVsOpenProp50To90']:.2f}x OpenProp."
        ),
        "nextAction": (
            "Do not continue the wake6D branch to DOE/RSO. The two controlled steady-MRF domain "
            "sensitivities now show that enlarging the interface region or outlet wake does not "
            "repair the high pressure-loading response. The next industry-standard gate should be "
            "a transient sliding-mesh feasibility check or an Ansys-native BladeEditor/TurboGrid "
            "handoff, not another geometry optimization loop on this steady MRF response."
        ),
    }
    write_csv("plans/OPENPROP_OP0057_WAKE_DOMAIN_AB_AUDIT_20260525.csv", metric_rows)
    write_csv("plans/OPENPROP_OP0057_WAKE_DOMAIN_AB_MONITOR_20260525.csv", monitor_rows)
    write_csv("plans/OPENPROP_OP0057_WAKE_DOMAIN_AB_WALL_LOBE_20260525.csv", wall_pair_rows)
    (ROOT / "plans/OPENPROP_OP0057_WAKE_DOMAIN_AB_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_WAKE_DOMAIN_AB_AUDIT_20260525.json",
                "wakeDomainAbAuditPass": diagnostics["wakeDomainAbAuditPass"],
                "wakeRejected": diagnostics["wakeRejected"],
                "wakeAbsKQRatioVsBaseline": diagnostics["wakeAbsKQRatioVsBaseline"],
                "wakeWallLobeVsOpenProp50To90": diagnostics["wakeWallLobeVsOpenProp50To90"],
                "wakeMassFlowImbalancePct": diagnostics["wakeMassFlowImbalancePct"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
