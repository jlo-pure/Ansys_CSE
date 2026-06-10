import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_CASE_DATA_PRESSURE_SOURCE_AUDIT_GATE_20260604"

FRESH_ZERO_AUDIT = (
    POST_ROOT
    / "caeses44_current_branch_boundary_condition_audit_fresh_shadowpair_zero_20260604_001"
    / "caeses44_boundary_condition_audit_summary.json"
)
LOWOMEGA_BAD_AUDIT = (
    POST_ROOT
    / "caeses44_current_branch_boundary_condition_audit_lowomega_growth_20260604_001"
    / "caeses44_boundary_condition_audit_summary.json"
)
FRESH_ZERO_MRF = (
    MRF_ROOT
    / "caeses44_current_branch_fresh_shadowpair_interior_zero_20260604_001"
    / "openprop_pyfluent_mrf_summary.json"
)
LOWOMEGA_BAD_MRF = (
    MRF_ROOT
    / "caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_20260604_001"
    / "openprop_pyfluent_mrf_summary.json"
)
PRESSURE_DOMAIN_GATE = PLANS / "CAESES44_CURRENT_BRANCH_PRESSURE_DOMAIN_INTERFACE_NUMERICS_GATE_20260604.json"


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


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def role_types(audit):
    return {row.get("role"): row.get("type", "") for row in audit.get("roleBoundaryRows") or []}


def role_zone(audit, role):
    for row in audit.get("roleBoundaryRows") or []:
        if row.get("role") == role:
            return row.get("zone", "")
    return ""


def zone_state(audit, zone_name):
    for zones in (audit.get("cellZoneConditionsState") or {}).values():
        if isinstance(zones, dict) and zone_name in zones:
            return zones[zone_name]
    return {}


def option_value(value):
    if isinstance(value, dict):
        return value.get("value")
    return value


def axis_values(items):
    if not isinstance(items, list):
        return []
    return [option_value(item) for item in items]


def rotating_zone_pack(audit):
    state = zone_state(audit, "rotating_fluid-solid")
    ref = state.get("reference_frame") or {}
    return {
        "material": (state.get("general") or {}).get("material"),
        "frameMotion": ref.get("frame_motion"),
        "omegaRadS": as_float(option_value(ref.get("mrf_omega"))),
        "axisOrigin": axis_values(ref.get("reference_frame_axis_origin")),
        "axisDirection": axis_values(ref.get("reference_frame_axis_direction")),
        "sourcesEnabled": (state.get("sources") or {}).get("enable"),
        "meshMotionEnabled": (state.get("mesh_motion") or {}).get("enable"),
        "mrfRelativeToThread": ref.get("mrf_relative_to_thread"),
    }


def stationary_zone_pack(audit):
    state = zone_state(audit, "stationary_fluid-solid")
    ref = state.get("reference_frame") or {}
    return {
        "material": (state.get("general") or {}).get("material"),
        "frameMotion": ref.get("frame_motion"),
        "axisOrigin": axis_values(ref.get("reference_frame_axis_origin")),
        "axisDirection": axis_values(ref.get("reference_frame_axis_direction")),
        "sourcesEnabled": (state.get("sources") or {}).get("enable"),
        "meshMotionEnabled": (state.get("mesh_motion") or {}).get("enable"),
    }


def method_pack(audit):
    methods = audit.get("methodsState") or {}
    spatial = (methods.get("spatial_discretization") or {}).get("discretization_scheme") or {}
    expert = methods.get("expert") or {}
    return {
        "pressureVelocityCoupling": (methods.get("p_v_coupling") or {}).get("flow_scheme"),
        "pressure": spatial.get("pressure"),
        "momentum": spatial.get("mom"),
        "k": spatial.get("k"),
        "omega": spatial.get("omega"),
        "implicitBodyforce": expert.get("implicit_bodyforce_treatment"),
        "velocityFormulation": expert.get("velocity_formulation"),
    }


def interface_pack(summary):
    setup = summary.get("setupState") or {}
    mesh_interfaces = setup.get("meshInterfaces") or {}
    boundary_map = summary.get("boundaryZoneMap") or {}
    pairs = boundary_map.get("rotorStatorInteriorShadowPairs") or []
    if not pairs:
        # Older summaries keep pair evidence in setup steps, but an empty mesh-interface table
        # plus interior boundary rows is the important no-solve setup state.
        pairs = []
    interface_state = mesh_interfaces.get("interface") if isinstance(mesh_interfaces, dict) else None
    return {
        "meshInterfaceCount": len(interface_state or {}) if isinstance(interface_state, dict) else None,
        "meshInterfaceNames": sorted((interface_state or {}).keys()) if isinstance(interface_state, dict) else [],
        "rotatingInterface": boundary_map.get("rotatingInterface"),
        "stationaryInterface": boundary_map.get("stationaryInterface"),
        "rotorStatorInteriorShadowPairs": pairs,
        "interfaceSelectionMode": (boundary_map.get("selectionEvidence") or {}).get("interfaceSelectionMode"),
    }


def force_surface_pack(summary):
    boundary = summary.get("boundaryZoneMap") or {}
    accounting = ((summary.get("reports") or {}).get("installedLoadAccounting") or {})
    return {
        "propCoefficientSurfaces": accounting.get("propCoefficientSurfaces") or boundary.get("propCoefficientWalls") or [],
        "shaftTorqueSurfaces": accounting.get("shaftTorqueSurfaces") or boundary.get("shaftTorqueWalls") or [],
        "gearcaseWalls": accounting.get("gearcaseWalls") or boundary.get("gearcaseWalls") or [],
        "gearcaseIncludedInShaftTorque": accounting.get("gearcaseIncludedInShaftTorque"),
        "installedTopologyPass": ((accounting.get("installedLoadTopologyGate") or {}).get("pass")),
    }


def coeff_pack(summary):
    coeffs = summary.get("forceMomentCoefficients") or {}
    reports = summary.get("reports") or {}
    return {
        "kt": as_float(coeffs.get("expectedDirectionKT")),
        "kq": as_float(coeffs.get("absKQFromMx")),
        "eta": as_float(coeffs.get("absEta0")),
        "massImbalancePct": as_float(reports.get("massFlowImbalancePctOfInlet")),
    }


def main():
    fresh_audit = read_json(FRESH_ZERO_AUDIT)
    bad_audit = read_json(LOWOMEGA_BAD_AUDIT)
    fresh_mrf = read_json(FRESH_ZERO_MRF)
    bad_mrf = read_json(LOWOMEGA_BAD_MRF)
    pressure_gate = read_json(PRESSURE_DOMAIN_GATE)

    fresh_roles = role_types(fresh_audit)
    bad_roles = role_types(bad_audit)
    stable_roles = {
        role: {"fresh": fresh_roles.get(role), "bad": bad_roles.get(role)}
        for role in sorted(set(fresh_roles) | set(bad_roles))
    }
    main_boundary_roles_match = all(
        fresh_roles.get(role) == bad_roles.get(role)
        for role in ("inlet", "outlet", "farfield", "rotating_interface")
    )
    boundary_blockers = list(fresh_audit.get("blockers") or []) + list(bad_audit.get("blockers") or [])
    operating_match = fresh_audit.get("operatingConditions") == bad_audit.get("operatingConditions")
    rotating_fresh = rotating_zone_pack(fresh_audit)
    rotating_bad = rotating_zone_pack(bad_audit)
    stationary_fresh = stationary_zone_pack(fresh_audit)
    stationary_bad = stationary_zone_pack(bad_audit)
    methods_fresh = method_pack(fresh_audit)
    methods_bad = method_pack(bad_audit)
    fresh_interface = interface_pack(fresh_mrf)
    bad_interface = interface_pack(bad_mrf)
    fresh_surfaces = force_surface_pack(fresh_mrf)
    bad_surfaces = force_surface_pack(bad_mrf)
    bad_coeffs = coeff_pack(bad_mrf)

    rotating_static_ok = (
        rotating_fresh["material"] == rotating_bad["material"] == "water-liquid"
        and rotating_fresh["frameMotion"] is True
        and rotating_bad["frameMotion"] is True
        and rotating_fresh["axisOrigin"] == rotating_bad["axisOrigin"] == [0.0, 0.0, 0.0]
        and rotating_fresh["axisDirection"] == rotating_bad["axisDirection"] == [1.0, 0, 0.0]
        and rotating_fresh["sourcesEnabled"] is False
        and rotating_bad["sourcesEnabled"] is False
        and rotating_fresh["meshMotionEnabled"] is False
        and rotating_bad["meshMotionEnabled"] is False
    )
    stationary_static_ok = (
        stationary_fresh["material"] == stationary_bad["material"] == "water-liquid"
        and stationary_fresh["frameMotion"] is False
        and stationary_bad["frameMotion"] is False
        and stationary_fresh["sourcesEnabled"] is False
        and stationary_bad["sourcesEnabled"] is False
    )
    interface_static_ok = fresh_interface["meshInterfaceCount"] == 0 and bad_interface["meshInterfaceCount"] == 0
    surfaces_static_ok = (
        bool(fresh_surfaces["propCoefficientSurfaces"])
        and bool(bad_surfaces["propCoefficientSurfaces"])
        and bool(fresh_surfaces["gearcaseWalls"])
        and bool(bad_surfaces["gearcaseWalls"])
        and fresh_surfaces["gearcaseIncludedInShaftTorque"] is False
        and bad_surfaces["gearcaseIncludedInShaftTorque"] is False
    )
    pressure_field_bad = bool(pressure_gate.get("multiMpaBoundaryPressure")) and bool(
        pressure_gate.get("multiMpaInternalPassagePressure")
    )
    bad_coeffs_bad = (
        (bad_coeffs["kt"] is not None and abs(bad_coeffs["kt"]) > 1.0)
        or (bad_coeffs["eta"] is not None and abs(bad_coeffs["eta"]) > 1.0)
    )

    static_setup_cleared = (
        not boundary_blockers
        and main_boundary_roles_match
        and operating_match
        and rotating_static_ok
        and stationary_static_ok
        and interface_static_ok
        and surfaces_static_ok
    )

    if static_setup_cleared and pressure_field_bad and bad_coeffs_bad:
        status = "CURRENT_BRANCH_CASE_DATA_PRESSURE_SOURCE_AUDIT_BLOCKED_ITERATION_PRESSURE_FIELD"
        next_gate = "bounded_radial_farfield_pressure_relief_ab"
        next_command = (
            "Run one bounded A/B from the current fresh zero checkpoint: keep geometry, mesh, MRF axis, omega, inlet, "
            "outlet, wall labels, force surfaces, and solver controls fixed, but change only the radial farfield from "
            "`symmetry` to a pressure/open boundary treatment. Use 10% omega and 1 iteration first, write case/data, "
            "then pressure-probe it. Pass only if the multi-MPa boundary/internal pressure and impossible KT/eta collapse."
        )
        decision = (
            "The direct case-data audits do not show a static boundary, material, frame, source, interface, or force-surface "
            "setup mismatch between the clean and bad checkpoints. The remaining likely lever is pressure relief/domain "
            "boundary treatment during iteration, because the radial farfield is symmetry and the pressure field goes "
            "multi-MPa throughout the domain after iteration starts."
        )
    else:
        status = "CURRENT_BRANCH_CASE_DATA_PRESSURE_SOURCE_AUDIT_REVIEW"
        next_gate = "review_case_data_pressure_source_audit"
        next_command = "Review the case-data pressure/source audit before any additional Fluent iteration."
        decision = "The case-data audit did not match the automatic static-setup-cleared blocked rule."

    rows = [
        {
            "rowType": "input",
            "name": "fresh_zero_boundary_case_data_audit",
            "status": "found" if FRESH_ZERO_AUDIT.exists() else "missing",
            "value": str(FRESH_ZERO_AUDIT),
            "limit": "direct read of current all-pairs clean zero case/data",
            "note": fresh_audit.get("caseDataPath", ""),
        },
        {
            "rowType": "input",
            "name": "lowomega_bad_boundary_case_data_audit",
            "status": "found" if LOWOMEGA_BAD_AUDIT.exists() else "missing",
            "value": str(LOWOMEGA_BAD_AUDIT),
            "limit": "direct read of saved bad pressure-field case/data",
            "note": bad_audit.get("caseDataPath", ""),
        },
        {
            "rowType": "boundary",
            "name": "main_boundary_types",
            "status": "pass" if main_boundary_roles_match and not boundary_blockers else "blocked",
            "value": json.dumps(stable_roles, sort_keys=True),
            "limit": "inlet/outlet/farfield/interface types stable and sane",
            "note": f"fresh blockers={boundary_blockers}",
        },
        {
            "rowType": "setup",
            "name": "operating_pressure_reference",
            "status": "pass" if operating_match else "review",
            "value": json.dumps(fresh_audit.get("operatingConditions") or {}, sort_keys=True),
            "limit": "operating/reference pressure should not change between checkpoints",
            "note": "Both direct audits report the same 101325 Pa operating pressure and origin reference.",
        },
        {
            "rowType": "cell_zone",
            "name": "rotating_fluid_frame",
            "status": "pass" if rotating_static_ok else "blocked",
            "value": f"fresh={json.dumps(rotating_fresh, sort_keys=True)}; bad={json.dumps(rotating_bad, sort_keys=True)}",
            "limit": "water, MRF frame on, +X axis, origin zero, no explicit source terms",
            "note": "Omega differs intentionally between full/fresh zero and 10% omega bad checkpoint.",
        },
        {
            "rowType": "cell_zone",
            "name": "stationary_fluid_frame",
            "status": "pass" if stationary_static_ok else "blocked",
            "value": f"fresh={json.dumps(stationary_fresh, sort_keys=True)}; bad={json.dumps(stationary_bad, sort_keys=True)}",
            "limit": "water, stationary frame, no explicit source terms",
            "note": "Stationary installed geometry remains outside the rotating frame.",
        },
        {
            "rowType": "interface",
            "name": "mesh_interface_state",
            "status": "pass" if interface_static_ok else "blocked",
            "value": f"fresh={json.dumps(fresh_interface, sort_keys=True)}; bad={json.dumps(bad_interface, sort_keys=True)}",
            "limit": "no explicit mesh-interface objects after interior conversion",
            "note": "One stale shadow name can remain in source boundary maps, but Fluent boundary rows classify the pair as interior.",
        },
        {
            "rowType": "reporting",
            "name": "force_surface_accounting",
            "status": "pass" if surfaces_static_ok else "blocked",
            "value": f"fresh={json.dumps(fresh_surfaces, sort_keys=True)}; bad={json.dumps(bad_surfaces, sort_keys=True)}",
            "limit": "prop-only surfaces and stationary gearcase remain separated",
            "note": "This keeps installed-load topology rejected as the current root cause.",
        },
        {
            "rowType": "pressure",
            "name": "bad_checkpoint_pressure_field",
            "status": "blocked" if pressure_field_bad else "review",
            "value": (
                f"boundaryMax={fmt(pressure_gate.get('lowOmegaMaxPhysicalBoundaryPressurePa'))}; "
                f"internalMean={fmt(pressure_gate.get('lowOmegaInternalPassagePressureMeanPa'))}; "
                f"KT={fmt(bad_coeffs['kt'])}; eta={fmt(bad_coeffs['eta'])}"
            ),
            "limit": "no multi-MPa pressure field or impossible coefficients",
            "note": "Pressure field develops during iteration; clean zero initialization remains sane.",
        },
        {
            "rowType": "methods",
            "name": "solver_controls_context",
            "status": "evidence",
            "value": f"fresh={json.dumps(methods_fresh, sort_keys=True)}; bad={json.dumps(methods_bad, sort_keys=True)}",
            "limit": "context for next one-variable A/B",
            "note": "The bad checkpoint already used first-order momentum/turbulence and implicit body force.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "one bounded setup A/B before any convergence",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "freshZeroAuditPath": str(FRESH_ZERO_AUDIT),
        "lowOmegaBadAuditPath": str(LOWOMEGA_BAD_AUDIT),
        "freshZeroMrfSummaryPath": str(FRESH_ZERO_MRF),
        "lowOmegaBadMrfSummaryPath": str(LOWOMEGA_BAD_MRF),
        "mainBoundaryRolesMatch": main_boundary_roles_match,
        "boundaryBlockers": boundary_blockers,
        "operatingPressureReferenceMatch": operating_match,
        "rotatingStaticSetupPass": rotating_static_ok,
        "stationaryStaticSetupPass": stationary_static_ok,
        "interfaceStaticSetupPass": interface_static_ok,
        "forceSurfaceAccountingPass": surfaces_static_ok,
        "pressureFieldBad": pressure_field_bad,
        "badCoefficientsBad": bad_coeffs_bad,
        "staticSetupCleared": static_setup_cleared,
        "freshBoundaryRoles": fresh_roles,
        "badBoundaryRoles": bad_roles,
        "freshRotatingZone": rotating_fresh,
        "badRotatingZone": rotating_bad,
        "freshStationaryZone": stationary_fresh,
        "badStationaryZone": stationary_bad,
        "freshMethods": methods_fresh,
        "badMethods": methods_bad,
        "freshInterface": fresh_interface,
        "badInterface": bad_interface,
        "freshForceSurfaces": fresh_surfaces,
        "badForceSurfaces": bad_surfaces,
        "badCoefficients": bad_coeffs,
        "decision": decision,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Case-Data Pressure/Source Audit Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Key Evidence",
        "",
        f"- Fresh zero direct audit: `{FRESH_ZERO_AUDIT}`",
        f"- Low-omega bad direct audit: `{LOWOMEGA_BAD_AUDIT}`",
        f"- Boundary types match for inlet/outlet/farfield/rotating-interface: `{main_boundary_roles_match}`",
        f"- Operating/reference pressure match: `{operating_match}`",
        f"- Rotating/stationary static setup pass: `{rotating_static_ok}` / `{stationary_static_ok}`",
        f"- Mesh interface state pass: `{interface_static_ok}`",
        f"- Force-surface accounting pass: `{surfaces_static_ok}`",
        f"- Bad checkpoint pressure: boundary max `{fmt(pressure_gate.get('lowOmegaMaxPhysicalBoundaryPressurePa'))} Pa`, internal mean `{fmt(pressure_gate.get('lowOmegaInternalPassagePressureMeanPa'))} Pa`",
        f"- Bad checkpoint coefficients: `KT={fmt(bad_coeffs['kt'])}`, `eta0={fmt(bad_coeffs['eta'])}`",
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
