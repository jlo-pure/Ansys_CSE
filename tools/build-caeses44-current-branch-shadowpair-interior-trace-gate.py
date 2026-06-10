import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_GATE_20260604"

RUN_IDS = {
    "fresh_zero": "caeses44_current_branch_fresh_shadowpair_interior_zero_20260604_001",
    "lowomega_iter1": "caeses44_current_branch_fresh_shadowpair_interior_lowomega010_iter001_20260604_001",
    "fullomega_iter1": "caeses44_current_branch_fresh_shadowpair_interior_fullomega_iter001_20260604_001",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(value):
    value = as_float(value)
    return "" if value is None else f"{value:.12g}"


def summary_for(run_id):
    path = MRF_ROOT / run_id / "openprop_pyfluent_mrf_summary.json"
    return path, read_json(path)


def coeff(summary, name):
    return (summary.get("forceMomentCoefficients") or {}).get(name)


def report(summary, name):
    return (summary.get("reports") or {}).get(name)


def installed_gate(summary):
    return (((summary.get("reports") or {}).get("installedLoadAccounting") or {}).get("installedLoadTopologyGate") or {})


def pair_count(summary):
    return int(((summary.get("rotorStatorCoupling") or {}).get("pairCount") or 0))


def converted_zones(summary):
    return list((summary.get("rotorStatorCoupling") or {}).get("convertedWallZones") or [])


def row_for(label, path, summary):
    force = report(summary, "force") or [None]
    pressure_force = report(summary, "pressureForce") or [None]
    gearcase = (((summary.get("reports") or {}).get("installedWallGroupReports") or {}).get("gearcase") or {})
    gearcase_force = gearcase.get("force") or [None]
    return {
        "rowType": "run",
        "name": label,
        "status": "found" if summary else "missing",
        "value": (
            f"iter={summary.get('iterations')}; omega={fmt(summary.get('omegaRadS'))}; "
            f"Fx={fmt(force[0])}; pressureFx={fmt(pressure_force[0])}; "
            f"KT={fmt(coeff(summary, 'expectedDirectionKT'))}; KQ={fmt(coeff(summary, 'absKQFromMx'))}; "
            f"eta={fmt(coeff(summary, 'absEta0'))}; massImb={fmt(report(summary, 'massFlowImbalancePctOfInlet'))}; "
            f"gearcaseFx={fmt(gearcase_force[0])}"
        ),
        "limit": str(path),
        "note": f"pairCount={pair_count(summary)}; topologyPass={installed_gate(summary).get('pass')}",
    }


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    loaded = {label: summary_for(run_id) for label, run_id in RUN_IDS.items()}
    zero_path, zero = loaded["fresh_zero"]
    low_path, low = loaded["lowomega_iter1"]
    full_path, full = loaded["fullomega_iter1"]

    zero_ok = (
        bool(zero.get("success"))
        and zero.get("iterations") == 0
        and pair_count(zero) >= 2
        and len(converted_zones(zero)) >= 4
        and installed_gate(zero).get("pass") is True
        and abs(as_float(report(zero, "massFlowImbalancePctOfInlet")) or 999.0) <= 0.1
    )
    low_topology_ok = bool(low.get("success")) and installed_gate(low).get("pass") is True and pair_count(low) >= 2
    full_topology_ok = bool(full.get("success")) and installed_gate(full).get("pass") is True and pair_count(full) >= 2
    full_physics_bad = (
        abs(as_float(coeff(full, "expectedDirectionKT")) or 0.0) > 1.0
        or abs(as_float(coeff(full, "absEta0")) or 0.0) > 1.0
        or abs(as_float(report(full, "massFlowImbalancePctOfInlet")) or 0.0) > 5.0
    )

    if not zero_ok:
        status = "CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_BLOCKED_ZERO_SETUP"
        next_gate = "fresh_shadowpair_interior_zero_setup_repair"
        next_command = "Repair the all-pairs interior conversion and rerun the fresh zero-iteration MRF setup from the accepted mesh."
        decision = "The fresh zero-iteration setup did not prove clean all-pairs interior topology."
    elif not (low_topology_ok and full_topology_ok):
        status = "CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_BLOCKED_TOPOLOGY_RECHECK"
        next_gate = "rerun_shadowpair_interior_trace"
        next_command = "Rerun the low/full one-iteration traces with all rotor/stator wall-shadow pairs converted to interior."
        decision = "The one-iteration traces did not preserve clean installed-load topology."
    elif full_physics_bad:
        status = "CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_BLOCKED_PRESSURE_DOMAIN_NUMERICS"
        next_gate = "pressure_domain_interface_coupling_or_numerics_audit"
        next_command = (
            "Do not continue convergence. With rotor/stator wall-shadow pairs fixed, the full-omega one-iteration trace "
            "still has impossible KT/eta and high mass imbalance, so audit pressure-outlet/farfield treatment, interface "
            "coupling, MRF frame setup, and conservative pressure-velocity controls before another solve."
        )
        decision = (
            "The wall-shadow load topology blocker is fixed, but the actual full-omega physics remains blocked after "
            "one iteration. This is now a pressure/domain/interface/numerics issue, not installed-load accounting."
        )
    else:
        status = "CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_READY_FOR_SHORT_GROWTH"
        next_gate = "short_first_order_growth_trace_from_shadowpair_fixed_setup"
        next_command = "Run a short first-order growth trace from the corrected setup and accept only if loads and mass balance stay controlled."
        decision = "The all-pairs interior conversion removed the immediate one-iteration physics blocker."

    rows = [
        row_for("fresh_zero", zero_path, zero),
        row_for("lowomega_iter1", low_path, low),
        row_for("fullomega_iter1", full_path, full),
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "before any convergence continuation",
            "note": decision,
        },
    ]
    output = {
        "status": status,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "freshZeroPath": str(zero_path),
        "lowomegaIter1Path": str(low_path),
        "fullomegaIter1Path": str(full_path),
        "zeroSetupPass": zero_ok,
        "wallTopologyPass": bool(low_topology_ok and full_topology_ok),
        "fullOmegaPhysicsBad": full_physics_bad,
        "rows": rows,
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Shadow-Pair Interior Trace Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        "| Run | Iter | Omega rad/s | Fx N | KT | KQ | eta | Mass imbalance % | Topology |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for label, (_, summary) in loaded.items():
        force = report(summary, "force") or [None]
        lines.append(
            f"| `{label}` | `{summary.get('iterations')}` | `{fmt(summary.get('omegaRadS'))}` | "
            f"`{fmt(force[0])}` | `{fmt(coeff(summary, 'expectedDirectionKT'))}` | "
            f"`{fmt(coeff(summary, 'absKQFromMx'))}` | `{fmt(coeff(summary, 'absEta0'))}` | "
            f"`{fmt(report(summary, 'massFlowImbalancePctOfInlet'))}` | `{installed_gate(summary).get('pass')}` |"
        )
    lines.extend(["", "## Next Gate", "", f"`{next_gate}`", "", next_command, ""])
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
