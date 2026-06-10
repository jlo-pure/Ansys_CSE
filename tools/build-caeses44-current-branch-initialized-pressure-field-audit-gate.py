import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_AUDIT_GATE_20260604"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest(pattern):
    candidates = sorted(POST_ROOT.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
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


def boundary_rows(summary_path):
    if not summary_path:
        return []
    csv_path = summary_path.parent / "caeses44_pressure_reference_boundary_pressure.csv"
    if not csv_path.exists():
        return []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def pressure_stats(summary_path):
    summary = read_json(summary_path)
    rows = boundary_rows(summary_path)
    valid = [
        row
        for row in rows
        if str(row.get("ok", "")).lower() in ("true", "1", "yes")
        and "interface" not in str(row.get("role", "")).lower()
        and as_float(row.get("areaWeightedPressurePa")) is not None
    ]
    by_role = {row.get("role"): as_float(row.get("areaWeightedPressurePa")) for row in valid}
    max_abs = max((abs(value or 0.0) for value in by_role.values()), default=0.0)
    reductions = summary.get("reductions") or {}
    prop = reductions.get("prop_coefficient") or {}
    gearcase = reductions.get("gearcase") or {}
    return {
        "summaryPath": str(summary_path or ""),
        "success": bool(summary.get("success")),
        "inletPressurePa": by_role.get("inlet"),
        "outletPressurePa": by_role.get("outlet"),
        "farfieldPressurePa": by_role.get("farfield"),
        "maxAbsPhysicalBoundaryPressurePa": max_abs,
        "propPressureForceXN": as_float((prop.get("pressureForceN") or [None])[0]),
        "propPressureFractionAbsFx": as_float(prop.get("pressureFractionAbsFx")),
        "gearcasePressureForceXN": as_float((gearcase.get("pressureForceN") or [None])[0]),
    }


def main():
    zero_path = latest("caeses44_current_branch_pressure_reference_probe_zero_initialized_*/caeses44_pressure_reference_probe_summary.json")
    iter_path = latest("caeses44_current_branch_pressure_reference_probe_full_*/caeses44_pressure_reference_probe_summary.json")
    zero = pressure_stats(zero_path)
    iter100 = pressure_stats(iter_path)

    zero_clean = zero["success"] and zero["maxAbsPhysicalBoundaryPressurePa"] < 1.0
    iter_blowup = iter100["success"] and iter100["maxAbsPhysicalBoundaryPressurePa"] > 1.0e6

    if zero_clean and iter_blowup:
        status = "CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_PASS_INIT_CLEAN_ITERATION_BLOWUP"
        next_gate = "bounded_first_order_growth_trace_or_stabilization_audit"
        next_command = (
            "Do not jump to 100 iterations or second order. Run a bounded first-order growth trace from the "
            "accepted mesh, writing/probing checkpoints at short iteration counts, or first add explicit conservative "
            "solver controls if needed. The goal is to identify when pressure and outlet reverse flow become nonphysical."
        )
        decision = (
            "Initialization is clean: zero-iteration boundary pressures and prop/gearcase pressure forces are near zero. "
            "The multi-MPa pressure field is created during first-order iterations, so the next issue is iteration growth, "
            "outlet behavior, domain/numerics, or solver stabilization rather than geometry, BC type, or initialization."
        )
    elif not zero_clean:
        status = "CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_BLOCKED_AT_INITIALIZATION"
        next_gate = "repair_initialization_reference_frame"
        next_command = "Fix initialization/reference-frame setup and rerun the zero-iteration initialized pressure audit."
        decision = "The zero-iteration initialized pressure field is already nonphysical."
    elif not iter_blowup:
        status = "CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_REVIEW"
        next_gate = "review_initialized_pressure_field_audit"
        next_command = "Review zero and 100-iteration pressure probes before another CFD run."
        decision = "The comparison did not match an automatic blocker pattern."
    else:
        status = "CURRENT_BRANCH_INITIALIZED_PRESSURE_FIELD_MISSING_EVIDENCE"
        next_gate = "fresh_zero_iteration_initialized_pressure_field_audit"
        next_command = "Run both zero-initialized and 100-iteration pressure probes before deciding the next CFD diagnostic."
        decision = "Required pressure probe evidence is missing."

    output = {
        "status": status,
        "zeroInitialized": zero,
        "firstOrder100": iter100,
        "zeroClean": zero_clean,
        "firstOrderPressureBlowup": iter_blowup,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
    }
    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    lines = [
        "# CAESES44 Current Branch Initialized Pressure Field Audit Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        f"- Zero initialized summary: `{zero['summaryPath']}`",
        f"- Zero max boundary pressure magnitude: `{fmt(zero['maxAbsPhysicalBoundaryPressurePa'])} Pa`",
        f"- Zero prop pressure Fx: `{fmt(zero['propPressureForceXN'])} N`",
        f"- 100-iteration summary: `{iter100['summaryPath']}`",
        f"- 100-iteration max boundary pressure magnitude: `{fmt(iter100['maxAbsPhysicalBoundaryPressurePa'])} Pa`",
        f"- 100-iteration prop pressure Fx: `{fmt(iter100['propPressureForceXN'])} N`",
        "",
        "## Next Gate",
        "",
        f"`{next_gate}`",
        "",
        next_command,
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
