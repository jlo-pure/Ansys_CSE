import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_GATE_20260604"

INITIALIZED_GATE = PLANS / "CAESES44_CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_AUDIT_GATE_20260604.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest(root, pattern):
    candidates = sorted(root.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def force_coefficients(summary):
    return summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}


def compact_sample(sample):
    coeffs = force_coefficients(sample)
    return {
        "label": sample.get("label"),
        "iteration": int(sample.get("iteration") or 0),
        "expectedDirectionKT": as_float(coeffs.get("expectedDirectionKT")),
        "absKQFromMx": as_float(coeffs.get("absKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "thrustAlongExpectedDirectionN": as_float(coeffs.get("thrustAlongExpectedDirectionN")),
        "momentXNm": as_float(coeffs.get("momentXNm")),
        "massFlowImbalancePctOfInlet": as_float(sample.get("massFlowImbalancePctOfInlet")),
    }


def sample_is_nonphysical(sample):
    kt = sample.get("expectedDirectionKT")
    kq = sample.get("absKQFromMx")
    eta = sample.get("absEta0")
    mass = sample.get("massFlowImbalancePctOfInlet")
    return bool(
        (kt is not None and abs(kt) > 1.0)
        or (kq is not None and kq > 0.5)
        or (eta is not None and eta > 1.0)
        or (mass is not None and mass > 5.0)
    )


def pressure_rows(summary_path):
    if not summary_path:
        return []
    summary = read_json(summary_path)
    rows = summary.get("boundaryPressure")
    if isinstance(rows, dict):
        rows = rows.get("rows") or rows.get("boundaryPressure") or []
    if isinstance(rows, list) and rows:
        return rows

    csv_path = summary_path.parent / "caeses44_pressure_reference_boundary_pressure.csv"
    if not csv_path.exists():
        return []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def boundary_pressure_stats(summary_path):
    rows = []
    for row in pressure_rows(summary_path):
        role = str(row.get("role", ""))
        ok = row.get("ok")
        ok_text = str(ok).lower()
        if ok_text not in ("true", "1", "yes"):
            continue
        pressure = as_float(row.get("areaWeightedPressurePa"))
        if pressure is None:
            continue
        rows.append(
            {
                "role": role,
                "surface": row.get("surface"),
                "areaWeightedPressurePa": pressure,
                "physicalBoundary": "interface" not in role.lower(),
            }
        )
    physical_pressures = [
        row["areaWeightedPressurePa"] for row in rows if row.get("physicalBoundary")
    ]
    all_pressures = [row["areaWeightedPressurePa"] for row in rows]
    return {
        "summaryPath": str(summary_path or ""),
        "rows": rows,
        "maxAbsPhysicalBoundaryPressurePa": max(
            (abs(value) for value in physical_pressures), default=0.0
        ),
        "maxAbsAnyBoundaryPressurePa": max((abs(value) for value in all_pressures), default=0.0),
    }


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    initialized_gate = read_json(INITIALIZED_GATE)
    growth_summary_path = latest(
        MRF_ROOT,
        "caeses44_current_branch_growth_trace_from_zero_iter*/openprop_pyfluent_mrf_summary.json",
    )
    growth_pressure_path = latest(
        POST_ROOT,
        "caeses44_current_branch_pressure_reference_probe_growth_iter*/caeses44_pressure_reference_probe_summary.json",
    )
    growth_summary = read_json(growth_summary_path)
    coeffs = force_coefficients(growth_summary)
    samples = [compact_sample(row) for row in (growth_summary.get("monitorSamples") or [])]
    samples = sorted(samples, key=lambda row: row.get("iteration") or 0)
    first_sample = samples[0] if samples else {}
    final_sample = samples[-1] if samples else {
        "iteration": int(growth_summary.get("iterations") or 0),
        "expectedDirectionKT": as_float(coeffs.get("expectedDirectionKT")),
        "absKQFromMx": as_float(coeffs.get("absKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "thrustAlongExpectedDirectionN": as_float(coeffs.get("thrustAlongExpectedDirectionN")),
        "momentXNm": as_float(coeffs.get("momentXNm")),
        "massFlowImbalancePctOfInlet": as_float(
            (growth_summary.get("reports") or {}).get("massFlowImbalancePctOfInlet")
        ),
    }
    pressure = boundary_pressure_stats(growth_pressure_path)
    accounting = (growth_summary.get("reports") or {}).get("installedLoadAccounting") or {}
    topology_gate = accounting.get("installedLoadTopologyGate") or {}
    topology_clear = bool(topology_gate.get("pass")) and accounting.get("gearcaseIncludedInShaftTorque") is False
    zero_clean = bool(initialized_gate.get("zeroClean"))
    iter1_nonphysical = sample_is_nonphysical(first_sample)
    final_nonphysical = sample_is_nonphysical(final_sample)
    pressure_blowup = pressure["maxAbsPhysicalBoundaryPressurePa"] > 1.0e6

    if zero_clean and iter1_nonphysical:
        status = "CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_BLOCKED_BLOWUP_BY_ITER1"
        next_gate = "solver_stabilization_setup_audit"
        next_command = (
            "Do not run another convergence case with the current controls. Patch or use a bounded "
            "stabilization/setup audit first: verify MRF interface/frame/wall-motion settings, pressure "
            "reference and outlet/backflow handling, then expose conservative solver controls "
            "(pseudo-transient/CFL or reduced URFs) before rerunning only a 1-iteration trace from the "
            "clean zero-iteration checkpoint."
        )
        decision = (
            "The zero-iteration initialized field is clean, but the first monitored first-order iteration is "
            "already physically impossible. This is not a convergence-length problem; it is a solver setup, "
            "interface/frame, outlet/backflow, pressure-reference, or stabilization blocker."
        )
    elif zero_clean and final_nonphysical:
        status = "CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_BLOCKED_BLOWUP_BY_ITER5"
        next_gate = "iteration1_pressure_probe_or_stabilization_setup_audit"
        next_command = (
            "Run a one-iteration pressure probe only if iteration-1 load samples are missing; otherwise move "
            "directly to solver stabilization/setup audit before another solve."
        )
        decision = "The short first-order trace becomes nonphysical before convergence can be evaluated."
    elif not zero_clean:
        status = "CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_BLOCKED_STALE_OR_DIRTY_INIT"
        next_gate = "fresh_zero_iteration_initialized_pressure_field_audit"
        next_command = "Refresh the zero-iteration initialized pressure-field audit before more iteration diagnostics."
        decision = "The growth trace cannot be trusted until the zero-iteration initialized field is proven clean."
    else:
        status = "CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_REVIEW"
        next_gate = "review_first_order_growth_trace"
        next_command = "Review the first-order growth trace before deciding whether to continue or stabilize."
        decision = "The available growth trace did not match an automatic blocker rule."

    rows = [
        {
            "rowType": "input",
            "name": "zero_initialized_gate",
            "status": "pass" if zero_clean else "blocked",
            "value": str(INITIALIZED_GATE),
            "limit": "required clean initialization",
            "note": initialized_gate.get("decision", ""),
        },
        {
            "rowType": "trace",
            "name": "first_monitor_sample",
            "status": "blocked" if iter1_nonphysical else "pass",
            "value": (
                f"iter={first_sample.get('iteration')}, KT={fmt(first_sample.get('expectedDirectionKT'))}, "
                f"KQ={fmt(first_sample.get('absKQFromMx'))}, eta={fmt(first_sample.get('absEta0'))}, "
                f"massImbalance={fmt(first_sample.get('massFlowImbalancePctOfInlet'))}"
            ),
            "limit": "KT <= 1, KQ <= 0.5, eta <= 1, mass imbalance <= 5%",
            "note": "A failed iteration-1 sample means more iterations cannot be used as a remedy.",
        },
        {
            "rowType": "trace",
            "name": "final_monitor_sample",
            "status": "blocked" if final_nonphysical else "pass",
            "value": (
                f"iter={final_sample.get('iteration')}, KT={fmt(final_sample.get('expectedDirectionKT'))}, "
                f"KQ={fmt(final_sample.get('absKQFromMx'))}, eta={fmt(final_sample.get('absEta0'))}, "
                f"massImbalance={fmt(final_sample.get('massFlowImbalancePctOfInlet'))}"
            ),
            "limit": "physically plausible first-order growth",
            "note": "The 5-iteration trace remains far outside open-water plausibility.",
        },
        {
            "rowType": "pressure",
            "name": "five_iteration_boundary_pressure",
            "status": "blocked" if pressure_blowup else "pass",
            "value": f"maxPhysical={fmt(pressure['maxAbsPhysicalBoundaryPressurePa'])} Pa, maxAny={fmt(pressure['maxAbsAnyBoundaryPressurePa'])} Pa",
            "limit": "<= 1e6 Pa gross setup screen",
            "note": "Multi-MPa physical boundary pressure by iteration 5 confirms pressure-field blow-up.",
        },
        {
            "rowType": "reporting",
            "name": "installed_load_topology",
            "status": "pass" if topology_clear else "blocked",
            "value": f"pass={topology_gate.get('pass')}, gearcaseIncludedInShaftTorque={accounting.get('gearcaseIncludedInShaftTorque')}",
            "limit": "gearcase excluded from prop-only coefficients and shaft torque",
            "note": topology_gate.get("decision", ""),
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "required before another convergence solve",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-04",
        "initializedGate": str(INITIALIZED_GATE),
        "growthSummaryPath": str(growth_summary_path or ""),
        "growthPressureProbePath": str(growth_pressure_path or ""),
        "zeroClean": zero_clean,
        "monitorSamples": samples,
        "firstSample": first_sample,
        "finalSample": final_sample,
        "iter1Nonphysical": iter1_nonphysical,
        "finalNonphysical": final_nonphysical,
        "growthPressure": pressure,
        "pressureBlowup": pressure_blowup,
        "installedLoadTopologyClear": topology_clear,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": rows,
        "industryDecision": (
            "Open-water propeller MRF results cannot be accepted from a trace where KT, eta, and mass imbalance "
            "are unphysical at the first monitored iteration. The industry-standard path is to stop convergence "
            "runs and audit setup/stabilization before spending more solver time."
        ),
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch First-Order Growth Trace Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        f"- Growth summary: `{growth_summary_path}`",
        f"- Growth pressure probe: `{growth_pressure_path}`",
        f"- Iteration 1: KT `{fmt(first_sample.get('expectedDirectionKT'))}`, KQ `{fmt(first_sample.get('absKQFromMx'))}`, eta `{fmt(first_sample.get('absEta0'))}`, mass imbalance `{fmt(first_sample.get('massFlowImbalancePctOfInlet'))}%`",
        f"- Final sample: iteration `{final_sample.get('iteration')}`, KT `{fmt(final_sample.get('expectedDirectionKT'))}`, KQ `{fmt(final_sample.get('absKQFromMx'))}`, eta `{fmt(final_sample.get('absEta0'))}`, mass imbalance `{fmt(final_sample.get('massFlowImbalancePctOfInlet'))}%`",
        f"- Max physical boundary pressure by 5 iterations: `{fmt(pressure['maxAbsPhysicalBoundaryPressurePa'])} Pa`",
        f"- Installed load topology clear: `{topology_clear}`",
        "",
        "## Next Gate",
        "",
        f"`{next_gate}`",
        "",
        next_command,
        "",
        "## Rows",
        "",
        "| Row | Name | Status | Value |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{row['value']}` |")
    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
