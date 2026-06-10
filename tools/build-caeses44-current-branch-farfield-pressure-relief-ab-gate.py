import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_FARFIELD_PRESSURE_RELIEF_AB_GATE_20260604"

CASE_DATA_AUDIT_GATE = PLANS / "CAESES44_CURRENT_BRANCH_CASE_DATA_PRESSURE_SOURCE_AUDIT_GATE_20260604.json"
FARFIELD_MRF = (
    MRF_ROOT
    / "caeses44_current_branch_farfield_pressureoutlet_lowomega010_iter001_20260604_001"
    / "openprop_pyfluent_mrf_summary.json"
)
FARFIELD_PRESSURE_PROBE = (
    POST_ROOT
    / "caeses44_current_branch_pressure_reference_probe_farfield_pressureoutlet_lowomega010_iter001_20260604_001"
    / "caeses44_pressure_reference_probe_summary.json"
)
FARFIELD_INTERNAL_PROBE = (
    MRF_ROOT
    / "caeses44_current_branch_farfield_pressureoutlet_lowomega_pressure_internal_passage_probe_20260604_001"
    / "openprop_internal_passage_probe_summary.json"
)
SIMPLE_MRF = (
    MRF_ROOT
    / "caeses44_current_branch_simple_pressurevelocity_lowomega010_iter001_20260604_001"
    / "openprop_pyfluent_mrf_summary.json"
)
SIMPLE_PRESSURE_PROBE = (
    POST_ROOT
    / "caeses44_current_branch_pressure_reference_probe_simple_pressurevelocity_lowomega010_iter001_20260604_001"
    / "caeses44_pressure_reference_probe_summary.json"
)
INTERFACE_OVERLAP_PROBE = (
    MRF_ROOT
    / "caeses44_current_branch_interface_overlap_probe_lowomega010_iter005_20260604_001"
    / "openprop_interface_overlap_probe_summary.json"
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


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


def coeff_pack(summary):
    coeffs = summary.get("forceMomentCoefficients") or summary.get("coefficients") or {}
    return {
        "success": summary.get("success") is True,
        "iterations": int(summary.get("iterations") or 0),
        "omegaRadS": as_float(summary.get("omegaRadS")),
        "advanceRatio": as_float(summary.get("advanceRatio")),
        "inletVelocityMS": as_float(summary.get("inletVelocityMS")),
        "forceX": as_float((coeffs.get("forceVectorN") or [None])[0]),
        "momentX": as_float(coeffs.get("momentXNm")),
        "kt": as_float(coeffs.get("expectedDirectionKT")),
        "kq": as_float(coeffs.get("absKQFromMx")),
        "eta": as_float(coeffs.get("absEta0")),
    }


def physical_boundary_rows(probe):
    return [
        row
        for row in probe.get("boundaryPressure") or []
        if str(row.get("ok", "")).lower() in ("true", "1", "yes")
        and "interface" not in str(row.get("role", "")).lower()
    ]


def boundary_row(probe, role):
    for row in probe.get("boundaryPressure") or []:
        if str(row.get("role")) == role:
            return row
    return {}


def max_abs_boundary_pressure(probe):
    return max(
        (
            abs(as_float(row.get("areaWeightedPressurePa")) or 0.0)
            for row in physical_boundary_rows(probe)
        ),
        default=None,
    )


def pressure_summary(probe):
    return {
        "inlet": as_float(boundary_row(probe, "inlet").get("areaWeightedPressurePa")),
        "outlet": as_float(boundary_row(probe, "outlet").get("areaWeightedPressurePa")),
        "farfield": as_float(boundary_row(probe, "farfield").get("areaWeightedPressurePa")),
        "farfieldP05": as_float(boundary_row(probe, "farfield").get("p05Pa")),
        "farfieldP95": as_float(boundary_row(probe, "farfield").get("p95Pa")),
        "interface": as_float(boundary_row(probe, "rotating_interface").get("areaWeightedPressurePa")),
        "maxAbsPhysical": max_abs_boundary_pressure(probe),
        "massInlet": as_float((probe.get("massFlow") or {}).get("inlet")),
        "massOutlet": as_float((probe.get("massFlow") or {}).get("outlet")),
    }


def internal_summary(probe):
    band = probe.get("preferredBand") or {}
    return {
        "mean": as_float(band.get("pressureAreaWeightedMeanPa")),
        "p05": as_float(band.get("pressureP05Pa")),
        "p95": as_float(band.get("pressureP95Pa")),
        "orthogonalQualityMin": as_float(band.get("orthogonalQualityMin")),
        "axialPositiveAreaFraction": as_float(band.get("axialPositiveAreaFraction")),
    }


def has_invalid_gearcase_report_artifact(summary):
    errors = summary.get("errors") or []
    text = json.dumps(errors) + json.dumps(summary.get("steps") or [])
    return "rotating_fluid-solid-stationary_fluid-solid_3" in text


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    case_data_gate = read_json(CASE_DATA_AUDIT_GATE)
    farfield_mrf = read_json(FARFIELD_MRF)
    farfield_pressure = read_json(FARFIELD_PRESSURE_PROBE)
    farfield_internal = read_json(FARFIELD_INTERNAL_PROBE)
    simple_mrf = read_json(SIMPLE_MRF)
    simple_pressure = read_json(SIMPLE_PRESSURE_PROBE)
    interface_probe = read_json(INTERFACE_OVERLAP_PROBE)

    farfield_coeffs = coeff_pack(farfield_mrf)
    farfield_press = pressure_summary(farfield_pressure)
    farfield_internal_pack = internal_summary(farfield_internal)
    simple_coeffs = coeff_pack(simple_mrf)
    simple_press = pressure_summary(simple_pressure)
    interface_errors = interface_probe.get("errors") or []
    explicit_interface_probe_not_applicable = any(
        "No interface or non-overlap surfaces found" in str(item.get("error", ""))
        for item in interface_errors
        if isinstance(item, dict)
    )
    report_artifact = has_invalid_gearcase_report_artifact(farfield_mrf) or has_invalid_gearcase_report_artifact(simple_mrf)

    farfield_rejected = (
        abs(farfield_coeffs.get("eta") or 0.0) > 1.0
        and (farfield_press.get("maxAbsPhysical") or 0.0) > 1.0e6
        and abs(farfield_internal_pack.get("mean") or 0.0) > 1.0e6
    )
    simple_rejected = (
        abs(simple_coeffs.get("eta") or 0.0) > 1.0
        and (simple_press.get("maxAbsPhysical") or 0.0) > 1.0e6
    )

    if farfield_rejected and simple_rejected:
        status = "CURRENT_BRANCH_FARFIELD_PRESSURE_RELIEF_AB_REJECTED_PRESSURE_FIELD_REMAINS"
        next_gate = "no_iteration_conformal_interface_and_invalid_surface_audit"
        next_command = (
            "Do not run more Fluent iterations. Run a no-iteration case-data audit from the current fresh zero and/or "
            "low-omega bad checkpoint that classifies the conformal rotor/stator interior, adjacent cell-zone "
            "connectivity, pressure at both sides of the interior, and the invalid gearcase/report surface "
            "`rotating_fluid-solid-stationary_fluid-solid_3`. If that audit is clean, the next bounded test is a "
            "pressure-control stabilization A/B with explicit relaxation/CFL controls."
        )
        decision = (
            "Changing the radial farfield from symmetry to pressure-outlet did not relieve the multi-MPa pressure field, "
            "and changing Coupled to SIMPLE did not make the 1-iteration response physically plausible. The older explicit "
            "mesh-interface overlap probe is not applicable because this checkpoint exposes no mesh-interface/non-overlap "
            "objects. The remaining blocker is a conformal-interior/connectivity or invalid-surface classification issue, "
            "or a lower-level pressure-control setting not yet exposed by the runner."
        )
    else:
        status = "CURRENT_BRANCH_FARFIELD_PRESSURE_RELIEF_AB_REVIEW"
        next_gate = "review_farfield_and_simple_ab"
        next_command = "Review the bounded farfield/SIMPLE A/B evidence before any additional Fluent iterations."
        decision = "The automatic rejection rule did not fully trigger; review evidence manually."

    rows = [
        {
            "rowType": "input",
            "name": "case_data_pressure_source_audit",
            "status": "found" if CASE_DATA_AUDIT_GATE.exists() else "missing",
            "value": str(CASE_DATA_AUDIT_GATE),
            "limit": "static case-data setup cleared before one-variable A/B",
            "note": str(case_data_gate.get("decision") or ""),
        },
        {
            "rowType": "ab_test",
            "name": "radial_farfield_pressure_outlet",
            "status": "rejected" if farfield_rejected else "review",
            "value": (
                f"KT={fmt(farfield_coeffs.get('kt'))}, KQ={fmt(farfield_coeffs.get('kq'))}, "
                f"eta={fmt(farfield_coeffs.get('eta'))}, Fx={fmt(farfield_coeffs.get('forceX'))}, "
                f"Mx={fmt(farfield_coeffs.get('momentX'))}"
            ),
            "limit": "1-iteration 10% omega must collapse impossible KT/eta and pressure field",
            "note": str(FARFIELD_MRF),
        },
        {
            "rowType": "pressure",
            "name": "farfield_pressure_outlet_boundary_pressure",
            "status": "blocked" if (farfield_press.get("maxAbsPhysical") or 0.0) > 1.0e6 else "review",
            "value": (
                f"inlet={fmt(farfield_press.get('inlet'))}, outlet={fmt(farfield_press.get('outlet'))}, "
                f"farfield={fmt(farfield_press.get('farfield'))}, farfieldP05={fmt(farfield_press.get('farfieldP05'))}, "
                f"maxAbsPhysical={fmt(farfield_press.get('maxAbsPhysical'))}, "
                f"massIn={fmt(farfield_press.get('massInlet'))}, massOut={fmt(farfield_press.get('massOutlet'))}"
            ),
            "limit": "open-water pressure should be near dynamic-pressure scale, not MPa scale",
            "note": str(FARFIELD_PRESSURE_PROBE),
        },
        {
            "rowType": "pressure",
            "name": "farfield_pressure_outlet_internal_pressure",
            "status": "blocked" if abs(farfield_internal_pack.get("mean") or 0.0) > 1.0e6 else "review",
            "value": (
                f"mean={fmt(farfield_internal_pack.get('mean'))}, p05={fmt(farfield_internal_pack.get('p05'))}, "
                f"p95={fmt(farfield_internal_pack.get('p95'))}, "
                f"orthMin={fmt(farfield_internal_pack.get('orthogonalQualityMin'))}"
            ),
            "limit": "internal passage pressure should not remain MPa-scale at 10% omega",
            "note": str(FARFIELD_INTERNAL_PROBE),
        },
        {
            "rowType": "ab_test",
            "name": "simple_pressure_velocity_coupling",
            "status": "rejected" if simple_rejected else "review",
            "value": (
                f"KT={fmt(simple_coeffs.get('kt'))}, KQ={fmt(simple_coeffs.get('kq'))}, "
                f"eta={fmt(simple_coeffs.get('eta'))}, Fx={fmt(simple_coeffs.get('forceX'))}, "
                f"Mx={fmt(simple_coeffs.get('momentX'))}"
            ),
            "limit": "SIMPLE one-variable A/B must make 1-iteration pressure/load physically plausible",
            "note": str(SIMPLE_MRF),
        },
        {
            "rowType": "pressure",
            "name": "simple_boundary_pressure",
            "status": "blocked" if (simple_press.get("maxAbsPhysical") or 0.0) > 1.0e6 else "review",
            "value": (
                f"inlet={fmt(simple_press.get('inlet'))}, outlet={fmt(simple_press.get('outlet'))}, "
                f"farfield={fmt(simple_press.get('farfield'))}, interface={fmt(simple_press.get('interface'))}, "
                f"maxAbsPhysical={fmt(simple_press.get('maxAbsPhysical'))}, "
                f"massIn={fmt(simple_press.get('massInlet'))}, massOut={fmt(simple_press.get('massOutlet'))}"
            ),
            "limit": "SIMPLE should not leave MPa-scale interface/farfield pressure after one iteration",
            "note": str(SIMPLE_PRESSURE_PROBE),
        },
        {
            "rowType": "interface",
            "name": "explicit_mesh_interface_overlap_probe",
            "status": "not_applicable" if explicit_interface_probe_not_applicable else "review",
            "value": str(interface_errors),
            "limit": "probe only applies when Fluent exposes explicit mesh-interface/non-overlap objects",
            "note": str(INTERFACE_OVERLAP_PROBE),
        },
        {
            "rowType": "surface",
            "name": "invalid_gearcase_report_surface",
            "status": "blocked" if report_artifact else "pass",
            "value": "rotating_fluid-solid-stationary_fluid-solid_3" if report_artifact else "",
            "limit": "installed-load reporting must not include non-reportable interface/cap artifacts",
            "note": "This report artifact does not explain prop-only KT by itself, but it must be classified before convergence.",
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
        "caseDataAuditGatePath": str(CASE_DATA_AUDIT_GATE),
        "farfieldMrfSummaryPath": str(FARFIELD_MRF),
        "farfieldPressureProbeSummaryPath": str(FARFIELD_PRESSURE_PROBE),
        "farfieldInternalProbeSummaryPath": str(FARFIELD_INTERNAL_PROBE),
        "simpleMrfSummaryPath": str(SIMPLE_MRF),
        "simplePressureProbeSummaryPath": str(SIMPLE_PRESSURE_PROBE),
        "interfaceOverlapProbeSummaryPath": str(INTERFACE_OVERLAP_PROBE),
        "farfieldPressureOutletRejected": farfield_rejected,
        "simplePressureVelocityRejected": simple_rejected,
        "explicitInterfaceOverlapProbeNotApplicable": explicit_interface_probe_not_applicable,
        "invalidGearcaseReportSurfacePresent": report_artifact,
        "farfieldPressureOutletCoefficients": farfield_coeffs,
        "farfieldPressureOutletBoundaryPressure": farfield_press,
        "farfieldPressureOutletInternalPressure": farfield_internal_pack,
        "simplePressureVelocityCoefficients": simple_coeffs,
        "simplePressureVelocityBoundaryPressure": simple_press,
        "decision": decision,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    md_lines = [
        "# CAESES 4.4 Current Branch Farfield Pressure Relief A/B Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        decision,
        "",
        "| Row Type | Name | Status | Value | Limit | Note |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        md_lines.append(
            "| "
            + " | ".join(
                str(row.get(field, "")).replace("|", "\\|").replace("\n", " ")
                for field in ("rowType", "name", "status", "value", "limit", "note")
            )
            + " |"
        )
    md_lines.extend(["", f"Next gate: `{next_gate}`", "", next_command, ""])
    OUT_STEM.with_suffix(".md").write_text("\n".join(md_lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "json": str(OUT_STEM.with_suffix('.json'))}, indent=2))


if __name__ == "__main__":
    main()
