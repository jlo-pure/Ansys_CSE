import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_PRESSURE_DOMAIN_INTERFACE_NUMERICS_GATE_20260604"

SHADOWPAIR_GATE = PLANS / "CAESES44_CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_GATE_20260604.json"
WALL_INVENTORY_GATE = PLANS / "CAESES44_CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_GATE_20260604.json"
LOWOMEGA_PRESSURE_PROBE = (
    POST_ROOT
    / "caeses44_current_branch_pressure_reference_probe_lowomega_growth_20260604_001"
    / "caeses44_pressure_reference_probe_summary.json"
)
LOWOMEGA_INTERNAL_PROBE = (
    MRF_ROOT
    / "caeses44_current_branch_lowomega_pressure_internal_passage_probe_20260604_001"
    / "openprop_internal_passage_probe_summary.json"
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest(pattern):
    candidates = sorted(MRF_ROOT.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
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


def ratio(num, den):
    num = as_float(num)
    den = as_float(den)
    if num is None or den in (None, 0.0):
        return None
    return num / den


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def coeff_pack(summary):
    coeffs = summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}
    reports = summary.get("reports") or {}
    return {
        "success": summary.get("success") is True,
        "omegaRadS": as_float(summary.get("omegaRadS")),
        "iterations": int(summary.get("iterations") or 0),
        "kt": as_float(coeffs.get("expectedDirectionKT")),
        "kq": as_float(coeffs.get("absKQFromMx")),
        "eta": as_float(coeffs.get("absEta0")),
        "forceX": as_float((coeffs.get("forceVectorN") or [None])[0]),
        "momentX": as_float(coeffs.get("momentXNm")),
        "massImbalancePct": as_float(reports.get("massFlowImbalancePctOfInlet")),
    }


def boundary_pressure_rows(summary):
    return [
        row
        for row in summary.get("boundaryPressure") or []
        if str(row.get("ok", "")).lower() in ("true", "1", "yes")
        and as_float(row.get("areaWeightedPressurePa")) is not None
    ]


def max_physical_boundary_pressure(summary):
    physical = [row for row in boundary_pressure_rows(summary) if "interface" not in str(row.get("role", "")).lower()]
    return max((abs(as_float(row.get("areaWeightedPressurePa")) or 0.0) for row in physical), default=None)


def boundary_role_pressure(summary, role):
    for row in boundary_pressure_rows(summary):
        if str(row.get("role")) == role:
            return as_float(row.get("areaWeightedPressurePa"))
    return None


def main():
    positive_path = latest("caeses44_current_branch_fresh_shadowpair_interior_fullomega_iter001_*/openprop_pyfluent_mrf_summary.json")
    negative_path = latest("caeses44_current_branch_fresh_shadowpair_interior_negomega_iter001_*/openprop_pyfluent_mrf_summary.json")
    positive = coeff_pack(read_json(positive_path))
    negative = coeff_pack(read_json(negative_path))
    shadowpair_gate = read_json(SHADOWPAIR_GATE)
    wall_gate = read_json(WALL_INVENTORY_GATE)
    pressure_probe = read_json(LOWOMEGA_PRESSURE_PROBE)
    internal_probe = read_json(LOWOMEGA_INTERNAL_PROBE)
    internal_band = internal_probe.get("preferredBand") or {}

    max_boundary_pressure = max_physical_boundary_pressure(pressure_probe)
    inlet_pressure = boundary_role_pressure(pressure_probe, "inlet")
    outlet_pressure = boundary_role_pressure(pressure_probe, "outlet")
    farfield_pressure = boundary_role_pressure(pressure_probe, "farfield")
    internal_pressure = as_float(internal_band.get("pressureAreaWeightedMeanPa"))
    internal_p05 = as_float(internal_band.get("pressureP05Pa"))
    internal_p95 = as_float(internal_band.get("pressureP95Pa"))
    internal_orth_min = as_float(internal_band.get("orthogonalQualityMin"))
    internal_axial_positive = as_float(internal_band.get("axialPositiveAreaFraction"))

    topology_rejected = str(wall_gate.get("status") or "").endswith("REVIEW_PRESSURE_DOMAIN")
    sign_ratio = ratio(abs((negative.get("kt") or 0.0) - (positive.get("kt") or 0.0)), abs(positive.get("kt")))
    sign_rejected = (
        positive.get("kt") is not None
        and negative.get("kt") is not None
        and positive["kt"] > 1.0
        and negative["kt"] > 1.0
        and (sign_ratio is None or sign_ratio < 0.25)
    )
    multi_mpa_boundary = max_boundary_pressure is not None and max_boundary_pressure > 1.0e6
    multi_mpa_internal = internal_pressure is not None and abs(internal_pressure) > 1.0e6
    full_omega_bad = bool(shadowpair_gate.get("fullOmegaPhysicsBad")) or (
        positive.get("kt") is not None and positive["kt"] > 1.0
    )

    if multi_mpa_boundary and multi_mpa_internal and full_omega_bad:
        status = "CURRENT_BRANCH_PRESSURE_DOMAIN_INTERFACE_NUMERICS_BLOCKED_MULTI_MPA_ITERATION_FIELD"
        next_gate = "case_data_pressure_source_term_and_domain_boundary_audit"
        next_command = (
            "Do not run convergence. Compare the clean zero-initialized checkpoint against the low-omega bad checkpoint "
            "with a no-iteration case-data audit: pressure BC values, operating/reference pressure, cell-zone frame/MRF "
            "source settings, interior/interface zone state, outlet/farfield treatment, and force-report surfaces. Only "
            "after that, run one bounded one-variable A/B setup test if the audit identifies a likely pressure-field lever."
        )
        decision = (
            "Installed-load topology and rotor/stator shadow-pair conversion are no longer the blocker. The remaining "
            "failure is a multi-MPa pressure field that is clean at initialization but develops during iteration; it is "
            "also insensitive to omega sign. Treat this as a pressure/domain/interface/numerics setup blocker."
        )
    else:
        status = "CURRENT_BRANCH_PRESSURE_DOMAIN_INTERFACE_NUMERICS_REVIEW"
        next_gate = "review_pressure_domain_interface_evidence"
        next_command = "Review the pressure/domain/interface evidence before any additional Fluent iterations."
        decision = "The pressure-domain evidence did not match the automatic blocked rule."

    rows = [
        {
            "rowType": "input",
            "name": "shadowpair_interior_trace_gate",
            "status": "found" if SHADOWPAIR_GATE.exists() else "missing",
            "value": str(SHADOWPAIR_GATE),
            "limit": "all rotor/stator shadow pairs converted before iteration",
            "note": str(shadowpair_gate.get("decision") or ""),
        },
        {
            "rowType": "input",
            "name": "wall_native_load_inventory_gate",
            "status": "found" if WALL_INVENTORY_GATE.exists() else "missing",
            "value": str(WALL_INVENTORY_GATE),
            "limit": "unclassified wall loads are not dominant",
            "note": "Topology rejected as current root cause." if topology_rejected else "Review wall-load topology evidence.",
        },
        {
            "rowType": "physics",
            "name": "positive_full_omega_iter1",
            "status": "blocked" if (positive.get("kt") or 0.0) > 1.0 or (positive.get("eta") or 0.0) > 1.0 else "review",
            "value": f"KT={fmt(positive.get('kt'))}, KQ={fmt(positive.get('kq'))}, eta={fmt(positive.get('eta'))}, mass={fmt(positive.get('massImbalancePct'))}",
            "limit": "gross physical KT/KQ/eta bounds before convergence",
            "note": str(positive_path or ""),
        },
        {
            "rowType": "physics",
            "name": "negative_full_omega_iter1",
            "status": "blocked" if sign_rejected else "review",
            "value": f"KT={fmt(negative.get('kt'))}, KQ={fmt(negative.get('kq'))}, eta={fmt(negative.get('eta'))}, ktDeltaRatio={fmt(sign_ratio)}",
            "limit": "omega sign reversal should change sign-sensitive setup failures",
            "note": "Omega-sign reversal did not materially fix the impossible load.",
        },
        {
            "rowType": "pressure",
            "name": "lowomega_boundary_pressure",
            "status": "blocked" if multi_mpa_boundary else "review",
            "value": (
                f"inlet={fmt(inlet_pressure)}, outlet={fmt(outlet_pressure)}, "
                f"farfield={fmt(farfield_pressure)}, maxAbsPhysical={fmt(max_boundary_pressure)}"
            ),
            "limit": "open-water static pressure should be order dynamic pressure, not multi-MPa",
            "note": str(LOWOMEGA_PRESSURE_PROBE),
        },
        {
            "rowType": "pressure",
            "name": "lowomega_internal_passage_pressure",
            "status": "blocked" if multi_mpa_internal else "review",
            "value": (
                f"mean={fmt(internal_pressure)}, p05={fmt(internal_p05)}, p95={fmt(internal_p95)}, "
                f"orthMin={fmt(internal_orth_min)}, axialPositive={fmt(internal_axial_positive)}"
            ),
            "limit": "internal passage pressure should not settle near +/- multi-MPa at 10% omega",
            "note": str(LOWOMEGA_INTERNAL_PROBE),
        },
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
        "positiveFullOmegaSummaryPath": str(positive_path or ""),
        "negativeFullOmegaSummaryPath": str(negative_path or ""),
        "pressureProbeSummaryPath": str(LOWOMEGA_PRESSURE_PROBE),
        "internalPassageProbeSummaryPath": str(LOWOMEGA_INTERNAL_PROBE),
        "topologyRejectedAsRootCause": topology_rejected,
        "signRejectedAsRootCause": sign_rejected,
        "fullOmegaPhysicsBad": full_omega_bad,
        "multiMpaBoundaryPressure": multi_mpa_boundary,
        "multiMpaInternalPassagePressure": multi_mpa_internal,
        "positiveFullOmega": positive,
        "negativeFullOmega": negative,
        "ktDeltaRatioPositiveVsNegativeOmega": sign_ratio,
        "lowOmegaMaxPhysicalBoundaryPressurePa": max_boundary_pressure,
        "lowOmegaInletPressurePa": inlet_pressure,
        "lowOmegaOutletPressurePa": outlet_pressure,
        "lowOmegaFarfieldPressurePa": farfield_pressure,
        "lowOmegaInternalPassagePressureMeanPa": internal_pressure,
        "lowOmegaInternalPassagePressureP05Pa": internal_p05,
        "lowOmegaInternalPassagePressureP95Pa": internal_p95,
        "lowOmegaInternalPassageOrthogonalQualityMin": internal_orth_min,
        "lowOmegaInternalPassageAxialPositiveAreaFraction": internal_axial_positive,
        "decision": decision,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Pressure/Domain/Interface/Numerics Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Key Evidence",
        "",
        f"- Positive full-omega iter1: `KT={fmt(positive.get('kt'))}`, `KQ={fmt(positive.get('kq'))}`, `eta0={fmt(positive.get('eta'))}`, mass imbalance `{fmt(positive.get('massImbalancePct'))}%`",
        f"- Negative full-omega iter1: `KT={fmt(negative.get('kt'))}`, `KQ={fmt(negative.get('kq'))}`, `eta0={fmt(negative.get('eta'))}`, KT delta ratio `{fmt(sign_ratio)}`",
        f"- Low-omega boundary pressure: inlet `{fmt(inlet_pressure)}`, outlet `{fmt(outlet_pressure)}`, farfield `{fmt(farfield_pressure)}`, max physical `{fmt(max_boundary_pressure)} Pa`",
        f"- Low-omega internal passage pressure: mean `{fmt(internal_pressure)}`, p05 `{fmt(internal_p05)}`, p95 `{fmt(internal_p95)} Pa`",
        f"- Internal passage mesh/flow sanity: min orthogonal quality `{fmt(internal_orth_min)}`, axial-positive area fraction `{fmt(internal_axial_positive)}`",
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
