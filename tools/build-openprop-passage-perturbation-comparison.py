import argparse
import csv
import json
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def delta(perturbed, baseline):
    perturbed = as_float(perturbed)
    baseline = as_float(baseline)
    if perturbed is None or baseline is None:
        return None
    return perturbed - baseline


def pct_delta(perturbed, baseline):
    perturbed = as_float(perturbed)
    baseline = as_float(baseline)
    if perturbed is None or baseline in (None, 0.0):
        return None
    return 100.0 * (perturbed - baseline) / abs(baseline)


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output = Path(path)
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


def metric_row(name, baseline, perturbed, units="", interpretation=""):
    return {
        "metric": name,
        "units": units,
        "baseline": baseline,
        "perturbed": perturbed,
        "delta": delta(perturbed, baseline),
        "deltaPct": pct_delta(perturbed, baseline),
        "interpretation": interpretation,
    }


def final_coefficients(summary):
    reports = summary.get("reports") or {}
    coeffs = reports.get("coefficients") or summary.get("forceMomentCoefficients") or {}
    force = coeffs.get("forceVectorN") or []
    return {
        "forceXN": force[0] if force else None,
        "momentXNm": coeffs.get("momentXNm"),
        "absKT": coeffs.get("absKTFromFx"),
        "absKQ": coeffs.get("absKQFromMx"),
        "massFlowImbalancePct": reports.get("massFlowImbalancePctOfInlet"),
    }


def monitor_rows(summary, case_label):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        coeffs = sample.get("coefficients") or {}
        force = coeffs.get("forceVectorN") or []
        rows.append(
            {
                "case": case_label,
                "iteration": sample.get("iteration"),
                "forceXN": force[0] if force else None,
                "momentXNm": coeffs.get("momentXNm"),
                "absKT": coeffs.get("absKTFromFx"),
                "absKQ": coeffs.get("absKQFromMx"),
                "massFlowImbalancePct": sample.get("massFlowImbalancePctOfInlet"),
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--baseline-audit",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--perturbed-audit",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_VA110_20260525.json",
    )
    parser.add_argument(
        "--baseline-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_passage_it0_20260525_1250/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--perturbed-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_va110_j1375_it25_chunk5_20260525_1301/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_PASSAGE_PERTURBATION_COMPARISON_20260525.csv",
    )
    parser.add_argument(
        "--monitor-csv",
        default="plans/OPENPROP_OP0057_PASSAGE_PERTURBATION_MONITOR_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_PASSAGE_PERTURBATION_COMPARISON_20260525.json",
    )
    parser.add_argument("--case-label", default="va110_j1375")
    parser.add_argument(
        "--finding-mode",
        choices=("va110", "omega90"),
        default="va110",
    )
    args = parser.parse_args()

    baseline_audit = load_json(args.baseline_audit)
    perturbed_audit = load_json(args.perturbed_audit)
    baseline_summary = load_json(args.baseline_summary)
    perturbed_summary = load_json(args.perturbed_summary)
    b = baseline_audit.get("diagnostics") or {}
    p = perturbed_audit.get("diagnostics") or {}
    b_coeffs = final_coefficients(baseline_summary)
    p_coeffs = final_coefficients(perturbed_summary)

    rows = [
        metric_row(
            "preferredRelativeFlowAngleBeta",
            b.get("preferredRelativeFlowAngleBetaDeg"),
            p.get("preferredRelativeFlowAngleBetaDeg"),
            "deg",
            "Negative delta means the main 50-90R interface beta moved farther from OpenProp.",
        ),
        metric_row(
            "preferredBetaDeltaVsOpenProp",
            b.get("preferredBetaDeltaDeg"),
            p.get("preferredBetaDeltaDeg"),
            "deg",
            "Values near zero would indicate recovery toward OpenProp section beta.",
        ),
        metric_row(
            "preferredAxialPositiveAreaFraction",
            b.get("preferredAxialPositiveAreaFraction"),
            p.get("preferredAxialPositiveAreaFraction"),
            "fraction",
            "Higher means less reversed axial flow in the aggregate 50-90R interface sample.",
        ),
        metric_row(
            "lowestBetaBinRelativeFlowAngleBeta",
            b.get("lowestBetaBinRelativeFlowAngleBetaDeg"),
            p.get("lowestBetaBinRelativeFlowAngleBetaDeg"),
            "deg",
            "Higher means the worst local low-beta pocket improved.",
        ),
        metric_row(
            "lowestBetaBinAxialPositiveAreaFraction",
            b.get("lowestBetaBinAxialPositiveAreaFraction"),
            p.get("lowestBetaBinAxialPositiveAreaFraction"),
            "fraction",
            "Higher means the worst local bin no longer has partial axial reversal.",
        ),
        metric_row(
            "areaMoreThan10DegBelowOpenProp",
            b.get("rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"),
            p.get("rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"),
            "fraction",
            "Lower is better; this measures broad beta-deficit area.",
        ),
        metric_row(
            "areaMoreThan15DegBelowOpenProp",
            b.get("rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp"),
            p.get("rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp"),
            "fraction",
            "Lower is better; this measures severe beta-deficit area.",
        ),
        metric_row("forceX", b_coeffs.get("forceXN"), p_coeffs.get("forceXN"), "N"),
        metric_row("momentX", b_coeffs.get("momentXNm"), p_coeffs.get("momentXNm"), "N m"),
        metric_row("absKT", b_coeffs.get("absKT"), p_coeffs.get("absKT"), ""),
        metric_row("absKQ", b_coeffs.get("absKQ"), p_coeffs.get("absKQ"), ""),
        metric_row(
            "massFlowImbalancePct",
            b_coeffs.get("massFlowImbalancePct"),
            p_coeffs.get("massFlowImbalancePct"),
            "%",
        ),
    ]
    monitor = monitor_rows(perturbed_summary, args.case_label)
    diagnostics = {
        "baselineAuditPass": b.get("passageFieldAuditPass"),
        "perturbedAuditGenerated": p.get("passageFieldSampleAuditAvailable") is True,
        "perturbedRunSuccess": perturbed_summary.get("success") is True,
        "perturbedErrors": perturbed_summary.get("errors"),
        "perturbedWarnings": perturbed_summary.get("warnings"),
        "perturbedIterations": perturbed_summary.get("iterations"),
        "perturbedProcessorCount": perturbed_summary.get("processorCount"),
        "perturbedInletVelocityMS": perturbed_summary.get("inletVelocityMS"),
        "perturbedAdvanceRatio": perturbed_summary.get("advanceRatio"),
        "perturbedOmegaRadS": perturbed_summary.get("omegaRadS"),
        "preferredBetaDeltaChangeDeg": delta(
            p.get("preferredBetaDeltaDeg"),
            b.get("preferredBetaDeltaDeg"),
        ),
        "worstBinBetaImprovementDeg": delta(
            p.get("lowestBetaBinRelativeFlowAngleBetaDeg"),
            b.get("lowestBetaBinRelativeFlowAngleBetaDeg"),
        ),
        "areaMoreThan10DegBelowOpenPropDelta": delta(
            p.get("rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"),
            b.get("rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"),
        ),
        "areaMoreThan15DegBelowOpenPropDelta": delta(
            p.get("rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp"),
            b.get("rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp"),
        ),
        "absKQDeltaPct": pct_delta(p_coeffs.get("absKQ"), b_coeffs.get("absKQ")),
        "comparisonPass": (
            perturbed_summary.get("success") is True
            and perturbed_summary.get("errors") == []
            and perturbed_summary.get("warnings") == []
            and perturbed_summary.get("iterations") == 25
            and perturbed_summary.get("processorCount") == 6
            and p.get("passageFieldSampleAuditAvailable") is True
            and as_float(p.get("preferredBetaDeltaDeg")) < -12.0
            and as_float(p.get("lowestBetaBinAxialPositiveAreaFraction")) == 1.0
            and as_float(p.get("rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"))
            > as_float(b.get("rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"))
        ),
    }
    if args.finding_mode == "omega90":
        finding = (
            "The -10% omega perturbation removed the localized partially reversed axial-flow bin "
            "and reached much better mass balance than the +10% inlet-speed perturbation, but it still "
            "did not recover the overall passage beta. Preferred 50-90%R rotating-interface beta changed "
            "from 22.63 deg to 22.52 deg, and the area more than 10 deg below OpenProp increased from "
            "58.8% to 76.0%. Severe deficit area above 15 deg improved from 52.0% to 45.9%, while absKQ "
            "fell about 5.6%. This argues the broad low-beta passage field is not fixed by modest omega "
            "reduction alone."
        )
        next_action = (
            "Do not run DOE/RSO yet. Since both VA +10% and omega -10% fail to recover aggregate beta, "
            "the next useful diagnostic is a mesh/model blockage check: compare passage-field bins against "
            "local cell/face geometry quality and rotor-interface proximity, or run a short lower-y+/finer "
            "interface mesh probe if the geometry audit points to blockage."
        )
    else:
        finding = (
            "The +10% inlet-speed perturbation removed the localized partially reversed axial-flow bin "
            "but did not recover the overall passage beta. Preferred 50-90%R rotating-interface beta "
            "changed from 22.63 deg to 22.43 deg, and the area more than 10 deg below OpenProp increased "
            "from 58.8% to 76.0%. Severe deficit area above 15 deg improved from 52.0% to 40.0%, while "
            "absKQ fell about 6.1%. This argues the low-beta passage field is not fixed by modest added "
            "advance speed alone."
        )
        next_action = (
            "Run the complementary omega -10% perturbation at VA=1.0 m/s and adjusted J, then compare the "
            "same passage-field metrics. If beta only recovers when omega is lowered, the MRF relative "
            "tangential field is the active lever; if it stays low, focus on mesh/model or passage blockage."
        )
    comparison = {
        "source": {
            "baselineAudit": str(Path(args.baseline_audit)),
            "perturbedAudit": str(Path(args.perturbed_audit)),
            "baselineSummary": str(Path(args.baseline_summary)),
            "perturbedSummary": str(Path(args.perturbed_summary)),
        },
        "diagnostics": diagnostics,
        "metricRows": rows,
        "monitorRows": monitor,
        "finding": finding,
        "nextAction": next_action,
    }

    write_csv(args.csv, rows)
    write_csv(args.monitor_csv, monitor)
    Path(args.json).write_text(json.dumps(comparison, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "monitorCsv": args.monitor_csv,
                "json": args.json,
                "comparisonPass": diagnostics["comparisonPass"],
                "preferredBetaDeltaChangeDeg": diagnostics["preferredBetaDeltaChangeDeg"],
                "worstBinBetaImprovementDeg": diagnostics["worstBinBetaImprovementDeg"],
                "areaMoreThan10DegBelowOpenPropDelta": diagnostics[
                    "areaMoreThan10DegBelowOpenPropDelta"
                ],
                "absKQDeltaPct": diagnostics["absKQDeltaPct"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
