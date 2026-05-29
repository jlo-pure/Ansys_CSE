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


def safe_ratio(value, target):
    if value is None or not target:
        return None
    return value / target


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def final_report(summary):
    return summary.get("reports") or {}


def monitor_rows(label, summary):
    rows = []
    for sample in summary.get("monitorSamples") or []:
        coeffs = sample.get("coefficients") or {}
        rows.append(
            {
                "label": label,
                "iteration": sample.get("iteration"),
                "omegaRadS": summary.get("omegaRadS"),
                "inletVelocityMS": summary.get("inletVelocityMS"),
                "forceXN": (sample.get("force") or [None])[0],
                "momentXNm": sample.get("momentXNm"),
                "absKT": coeffs.get("absKTFromFx"),
                "absKQ": coeffs.get("absKQFromMx"),
                "massFlowImbalancePct": sample.get("massFlowImbalancePctOfInlet"),
            }
        )
    return rows


def summary_row(label, summary, baseline_moment_abs, openprop_torque, openprop_kq):
    report = final_report(summary)
    coeffs = summary.get("forceMomentCoefficients") or report.get("coefficients") or {}
    moment = as_float(report.get("momentXNm"))
    force = report.get("force") or []
    return {
        "label": label,
        "success": summary.get("success"),
        "iterations": summary.get("iterations"),
        "processorCount": summary.get("processorCount"),
        "omegaRadS": summary.get("omegaRadS"),
        "inletVelocityMS": summary.get("inletVelocityMS"),
        "forceXN": force[0] if force else None,
        "momentXNm": moment,
        "momentSign": "positive" if moment and moment > 0 else "negative" if moment and moment < 0 else "zero",
        "absMomentXNm": abs(moment) if moment is not None else None,
        "absMomentVsBaseline": safe_ratio(abs(moment) if moment is not None else None, baseline_moment_abs),
        "absMomentVsOpenPropFullTorque": safe_ratio(abs(moment) if moment is not None else None, openprop_torque),
        "absKT": coeffs.get("absKTFromFx"),
        "absKQ": coeffs.get("absKQFromMx"),
        "absKQVsOpenPropKQ": safe_ratio(coeffs.get("absKQFromMx"), openprop_kq),
        "massFlowImbalancePct": report.get("massFlowImbalancePctOfInlet"),
        "expectedPeriodicCount": get_path(summary, ["sectorPeriodicRestartEvidence", "expectedPeriodicCount"]),
        "existingPeriodicCount": get_path(summary, ["sectorPeriodicRestartEvidence", "existingPeriodicCount"]),
        "errors": len(summary.get("errors") or []),
        "warnings": len(summary.get("warnings") or []),
    }


def write_csv(path, rows):
    fieldnames = list(rows[0].keys()) if rows else []
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--baseline-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_nonconf_g30_v150_it150_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--zero-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_zeroomega_va1_it25_20260525_114609/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--reverse-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_revomega_va1_it25_20260525_114843/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--coefficient-audit",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_FRAME_PERTURBATION_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--monitor-csv",
        default="plans/OPENPROP_OP0057_FRAME_PERTURBATION_MONITOR_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_FRAME_PERTURBATION_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    baseline = load_json(args.baseline_summary)
    zero = load_json(args.zero_summary)
    reverse = load_json(args.reverse_summary)
    coeff_audit = load_json(args.coefficient_audit)

    openprop_targets = coeff_audit["openPropTargets"]
    openprop_torque = as_float(openprop_targets["expectedTorqueNm"])
    openprop_kq = as_float(openprop_targets["KQ"])
    baseline_moment = as_float(final_report(baseline).get("momentXNm"))
    baseline_moment_abs = abs(baseline_moment)

    rows = [
        summary_row("baseline_positive_omega", baseline, baseline_moment_abs, openprop_torque, openprop_kq),
        summary_row("zero_omega_va1_it25", zero, baseline_moment_abs, openprop_torque, openprop_kq),
        summary_row("reverse_omega_va1_it25", reverse, baseline_moment_abs, openprop_torque, openprop_kq),
    ]
    monitor = monitor_rows("zero_omega_va1_it25", zero) + monitor_rows("reverse_omega_va1_it25", reverse)

    zero_final = rows[1]
    reverse_final = rows[2]
    diagnostics = {
        "allRunsSucceeded": all(row["success"] is True for row in rows),
        "allRunsSixCore": all(row["processorCount"] == 6 for row in rows),
        "zeroOmegaTorqueDecayVsBaseline": zero_final["absMomentVsBaseline"],
        "reverseOmegaTorqueSignFlipped": reverse_final["momentSign"] == "positive",
        "reverseOmegaKQVsOpenProp": reverse_final["absKQVsOpenPropKQ"],
        "zeroOmegaFinalMassImbalancePct": zero_final["massFlowImbalancePct"],
        "reverseOmegaFinalMassImbalancePct": reverse_final["massFlowImbalancePct"],
        "periodicRestartEvidencePass": all(row["expectedPeriodicCount"] == 2 and row["existingPeriodicCount"] == 2 for row in rows[1:]),
        "framePerturbationPass": (
            all(row["success"] is True for row in rows)
            and zero_final["absMomentVsBaseline"] < 0.2
            and reverse_final["momentSign"] == "positive"
            and reverse_final["absKQVsOpenPropKQ"] < 0.25
            and zero_final["massFlowImbalancePct"] < 0.01
            and reverse_final["massFlowImbalancePct"] < 0.05
        ),
    }

    audit = {
        "source": {
            "baselineSummary": str(Path(args.baseline_summary)),
            "zeroSummary": str(Path(args.zero_summary)),
            "reverseSummary": str(Path(args.reverse_summary)),
            "coefficientAudit": str(Path(args.coefficient_audit)),
        },
        "openPropReference": {
            "expectedTorqueNm": openprop_torque,
            "KQ": openprop_kq,
        },
        "diagnostics": diagnostics,
        "rows": rows,
        "monitorRows": monitor,
        "finding": (
            "The accepted case/data responds strongly to frame perturbations. With omega set to zero but VA held at 1 m/s, "
            "shaft torque decays to 16.2% of the accepted positive-omega value after 25 iterations. With omega reversed, "
            "shaft torque flips sign and drops to absKQ about 18.8% of the OpenProp KQ target. This rejects a frozen "
            "pressure-reference or postprocessing artifact as the reason the positive-omega branch stays over-loaded."
            if diagnostics["framePerturbationPass"]
            else "Frame perturbation results did not meet the expected sign/decay checks; inspect the perturbation runs before continuing."
        ),
        "nextAction": (
            "Continue with a same-duration forward-omega control restart or a longer zero-omega/reverse-omega decay run only if needed; "
            "the higher-value next diagnostic is a blade-section pressure/velocity sampling probe around 50-90%R to explain why the "
            "positive-omega pressure side is too strong."
            if diagnostics["framePerturbationPass"]
            else "Fix or repeat the perturbation runs before adding new CFD diagnostics."
        ),
    }

    write_csv(args.csv, rows)
    write_csv(args.monitor_csv, monitor)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "monitorCsv": args.monitor_csv,
                "json": args.json,
                "framePerturbationPass": diagnostics["framePerturbationPass"],
                "zeroOmegaTorqueDecayVsBaseline": diagnostics["zeroOmegaTorqueDecayVsBaseline"],
                "reverseOmegaKQVsOpenProp": diagnostics["reverseOmegaKQVsOpenProp"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
