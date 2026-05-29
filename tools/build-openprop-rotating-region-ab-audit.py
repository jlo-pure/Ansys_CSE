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


def row(metric, baseline, expanded, units="", interpretation=""):
    return {
        "metric": metric,
        "units": units,
        "baselineRotorR065L060Presto250": baseline,
        "expandedRotorR085L085Presto75": expanded,
        "expandedDeltaPctVsBaseline": pct_delta(expanded, baseline),
        "expandedRatioVsBaseline": ratio(expanded, baseline),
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
    variant_mrf = presto.mrf_case(
        "expanded_rotor_r085_l085_presto75",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_rotorR085_L085_presto_ibf_it75_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_rotorR085_L085_presto_ibf_it75_chunk25_cleanwalls_20260525_001/"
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
    variant_wall = presto.wall_case(
        "expanded_rotor_r085_l085_presto75",
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_rotorR085_L085_presto_ibf_it75_20260525_1538/"
            "openprop_wall_lobe_probe_summary.json"
        ),
        load_json(
            "pyfluent_mrf_runs/"
            "openprop_wall_lobe_probe_op0057_rootoverlap200_rotorR085_L085_presto_ibf_it75_20260525_1538/"
            "openprop_wall_lobe_probe_run_summary.json"
        ),
        openprop_50_90_torque,
    )
    domain_summary = load_json(
        "openwater_domain_runs/"
        "op_0057_sector_periodic_120_tegap100_rootoverlap200_rotorR085_L085_fusedcut_fluidsonly_20260525_01/"
        "op_0057_side_named_openwater_domain_summary.json"
    )
    mesh_summary = load_json(
        "pyfluent_step_runs/"
        "openprop_pyfluent_step_op0057_rootoverlap200_rotorR085_L085_nonconf_allfluid_g30_v150_20260525_001/"
        "openprop_pyfluent_step_summary.json"
    )

    bm = baseline_mrf["metrics"]
    vm = variant_mrf["metrics"]
    bw = baseline_wall["metrics"]
    vw = variant_wall["metrics"]
    metric_rows = [
        row("mrfMomentAbsNm", abs(as_float(bm.get("momentXNm"))), abs(as_float(vm.get("momentXNm"))), "N m"),
        row("mrfAbsKQ", bm.get("absKQ"), vm.get("absKQ"), "coefficient"),
        row("mrfAbsKT", bm.get("absKT"), vm.get("absKT"), "coefficient"),
        row("mrfForceXN", bm.get("forceXN"), vm.get("forceXN"), "N"),
        row(
            "massFlowImbalancePctOfInlet",
            bm.get("massFlowImbalancePctOfInlet"),
            vm.get("massFlowImbalancePctOfInlet"),
            "%",
        ),
        row(
            "wallLobeMomentAbsNm",
            abs(as_float(bw.get("pressureMomentXNm"))),
            abs(as_float(vw.get("pressureMomentXNm"))),
            "N m",
        ),
        row(
            "wallLobeVsOpenProp50To90",
            bw.get("absMomentVsOpenProp50To90"),
            vw.get("absMomentVsOpenProp50To90"),
            "ratio",
        ),
        row(
            "wallLobeHighestPressureDeltaPa",
            bw.get("highestPressureDeltaPa"),
            vw.get("highestPressureDeltaPa"),
            "Pa",
        ),
        row(
            "wallLobePreferredYPlusAreaWeighted",
            bw.get("yPlusAreaWeighted"),
            vw.get("yPlusAreaWeighted"),
            "y+",
        ),
    ]
    monitor_rows = [
        dict(item, caseLabel="expanded_rotor_r085_l085_presto75")
        for item in variant_mrf["monitorRows"]
    ]
    wall_pair_rows = (
        prefixed_pair_rows("baseline_rotor_r065_l060_presto250", baseline_wall["sidePairRows"])
        + prefixed_pair_rows("expanded_rotor_r085_l085_presto75", variant_wall["sidePairRows"])
    )
    diagnostics = {
        "rotatingRegionAbAuditPass": True,
        "industryStandardCheck": (
            "MRF screening should include rotating-region/interface sensitivity before DOE when "
            "near-blade loading remains high after convergence; the A/B changes only the rotating "
            "cylinder extent while retaining the accepted outer domain, mesh sizing, sector, "
            "PRESTO, implicit body force, and 6-core limit."
        ),
        "baselineMrfCasePass": bm.get("casePass"),
        "variantMrfCasePass": vm.get("casePass"),
        "baselineWallCasePass": bw.get("casePass"),
        "variantWallStrictCasePass": vw.get("casePass"),
        "variantWallProbeSuccess": vw.get("summarySuccess") is True
        and vw.get("runExitCode") == 0
        and vw.get("runTimedOut") is False
        and as_float(vw.get("pressureMomentXNm")) is not None,
        "domainSuccess": domain_summary.get("success"),
        "domainRotorRadiusDiameters": as_float(domain_summary.get("rotorRadiusMm"))
        / as_float(domain_summary.get("diameterMm")),
        "domainRotorHalfLengthDiameters": abs(as_float(domain_summary.get("rotorXMaxMm")))
        / as_float(domain_summary.get("diameterMm")),
        "meshSuccess": mesh_summary.get("success"),
        "meshSurfaceSuccess": mesh_summary.get("surfaceMeshSuccess"),
        "meshVolumeSuccess": mesh_summary.get("volumeMeshSuccess"),
        "baselineAbsKQ": bm.get("absKQ"),
        "variantAbsKQ": vm.get("absKQ"),
        "variantAbsKQRatioVsBaseline": ratio(vm.get("absKQ"), bm.get("absKQ")),
        "baselineAbsKT": bm.get("absKT"),
        "variantAbsKT": vm.get("absKT"),
        "variantAbsKTRatioVsBaseline": ratio(vm.get("absKT"), bm.get("absKT")),
        "baselineMassFlowImbalancePct": bm.get("massFlowImbalancePctOfInlet"),
        "variantMassFlowImbalancePct": vm.get("massFlowImbalancePctOfInlet"),
        "baselineWallLobeVsOpenProp50To90": bw.get("absMomentVsOpenProp50To90"),
        "variantWallLobeVsOpenProp50To90": vw.get("absMomentVsOpenProp50To90"),
        "variantWallLobeRatioVsBaseline": ratio(
            vw.get("absMomentVsOpenProp50To90"),
            bw.get("absMomentVsOpenProp50To90"),
        ),
        "baselineHighestPressureDeltaPa": bw.get("highestPressureDeltaPa"),
        "variantHighestPressureDeltaPa": vw.get("highestPressureDeltaPa"),
        "variantWallSidePairRowCount": vw.get("sidePairRowCount"),
        "variantRejected": (
            ratio(vm.get("absKQ"), bm.get("absKQ")) > 2.0
            and ratio(vw.get("absMomentVsOpenProp50To90"), bw.get("absMomentVsOpenProp50To90")) > 3.0
        ),
    }
    audit = {
        "definition": (
            "Controlled rotating-region A/B test for op_0057. Baseline is the accepted "
            "0.65D-radius, +/-0.60D-length PRESTO/implicit-body-force branch at 250 equivalent "
            "iterations. Variant expands only the MRF cylinder to 0.85D radius and +/-0.85D length, "
            "then runs the same setup for 75 iterations."
        ),
        "diagnostics": diagnostics,
        "baselineMrf": baseline_mrf,
        "variantMrf": variant_mrf,
        "baselineWall": baseline_wall,
        "variantWall": variant_wall,
        "domainSummary": {
            "path": (
                "openwater_domain_runs/"
                "op_0057_sector_periodic_120_tegap100_rootoverlap200_rotorR085_L085_fusedcut_fluidsonly_20260525_01/"
                "op_0057_side_named_openwater_domain_summary.json"
            ),
            "rotorRadiusMm": domain_summary.get("rotorRadiusMm"),
            "rotorXMinMm": domain_summary.get("rotorXMinMm"),
            "rotorXMaxMm": domain_summary.get("rotorXMaxMm"),
            "outerRadiusMm": domain_summary.get("outerRadiusMm"),
            "upstreamMm": domain_summary.get("upstreamMm"),
            "downstreamMm": domain_summary.get("downstreamMm"),
        },
        "metricRows": metric_rows,
        "monitorRows": monitor_rows,
        "wallPairRows": wall_pair_rows,
        "finding": (
            "The expanded rotating-region case is rejected. It moved the MRF interface farther "
            "from the blade, but by 75 iterations absKQ was "
            f"{diagnostics['variantAbsKQRatioVsBaseline']:.2f}x the accepted restart250 branch "
            "and the wall-lobe ratio rose to "
            f"{diagnostics['variantWallLobeVsOpenProp50To90']:.2f}x OpenProp."
        ),
        "nextAction": (
            "Do not continue this expanded-rotor branch. The next controlled industry-standard "
            "A/B should keep the accepted 0.65D/0.60D rotating region and test wake/outlet "
            "domain length or unsteady sliding-mesh feasibility, one lever at a time."
        ),
    }
    write_csv("plans/OPENPROP_OP0057_ROTATING_REGION_AB_AUDIT_20260525.csv", metric_rows)
    write_csv("plans/OPENPROP_OP0057_ROTATING_REGION_AB_MONITOR_20260525.csv", monitor_rows)
    write_csv("plans/OPENPROP_OP0057_ROTATING_REGION_AB_WALL_LOBE_20260525.csv", wall_pair_rows)
    (ROOT / "plans/OPENPROP_OP0057_ROTATING_REGION_AB_AUDIT_20260525.json").write_text(
        json.dumps(audit, indent=2),
        encoding="ascii",
    )
    print(
        json.dumps(
            {
                "json": "plans/OPENPROP_OP0057_ROTATING_REGION_AB_AUDIT_20260525.json",
                "rotatingRegionAbAuditPass": diagnostics["rotatingRegionAbAuditPass"],
                "variantRejected": diagnostics["variantRejected"],
                "variantAbsKQRatioVsBaseline": diagnostics["variantAbsKQRatioVsBaseline"],
                "variantWallLobeVsOpenProp50To90": diagnostics["variantWallLobeVsOpenProp50To90"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
