import argparse
import csv
import json
import math
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def option_value(value, default=None):
    if isinstance(value, dict) and value.get("option") == "value":
        return as_float(value.get("value"), default)
    return as_float(value, default)


def vector_option_values(values):
    if not isinstance(values, list):
        return []
    return [option_value(item) for item in values]


def safe_ratio(value, target):
    if value is None or not target:
        return None
    return value / target


def status(ok):
    return "pass" if ok else "fail"


def add_row(rows, check, ok, observed, expected, evidence, implication):
    rows.append(
        {
            "check": check,
            "status": status(ok),
            "observed": observed,
            "expected": expected,
            "evidence": evidence,
            "implication": implication,
        }
    )


def write_csv(path, rows):
    fieldnames = ["check", "status", "observed", "expected", "evidence", "implication"]
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def abs_close(value, target, tolerance):
    return value is not None and abs(value - target) <= tolerance


def all_prop_walls_relative_zero(boundary_conditions, prop_walls):
    wall_states = []
    for wall in prop_walls:
        momentum = ((boundary_conditions.get("wall") or {}).get(wall) or {}).get("momentum") or {}
        wall_states.append(
            {
                "wall": wall,
                "wall_motion": momentum.get("wall_motion"),
                "relative": momentum.get("relative"),
                "rotating": momentum.get("rotating"),
                "velocity_spec": momentum.get("velocity_spec"),
                "speed": option_value(momentum.get("speed")),
                "shear_condition": momentum.get("shear_condition"),
            }
        )
    ok = bool(wall_states) and all(
        row["wall_motion"] == "Moving Wall"
        and row["relative"] is True
        and row["rotating"] is False
        and row["speed"] == 0
        and row["shear_condition"] == "No Slip"
        for row in wall_states
    )
    return ok, wall_states


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_nonconf_g30_v150_it150_chunk25_cleanwalls_20260525_001/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--coefficient-audit-json",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--section-loading-json",
        default="plans/OPENPROP_OP0057_SECTION_LOADING_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--geometry-audit-json",
        default="plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--domain-delta-json",
        default="plans/OPENPROP_OP0057_ROOTOVERLAP_DOMAIN_DELTA_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--model-sensitivity-json",
        default="plans/OPENPROP_OP0057_MODEL_SETUP_SENSITIVITY_20260525.json",
    )
    parser.add_argument(
        "--model-sensitivity-csv",
        default="plans/OPENPROP_OP0057_MODEL_SETUP_SENSITIVITY_20260525.csv",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_FLUID_SETUP_PHYSICS_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_FLUID_SETUP_PHYSICS_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    summary = load_json(args.summary)
    coefficient_audit = load_json(args.coefficient_audit_json)
    section_loading = load_json(args.section_loading_json)
    geometry_audit = load_json(args.geometry_audit_json)
    domain_delta = load_json(args.domain_delta_json)
    model_sensitivity = load_json(args.model_sensitivity_json)
    model_rows = load_csv(args.model_sensitivity_csv)

    setup = summary["setupState"]
    general = setup["general"]
    solver = general["solver"]
    operating = general["operating_conditions"]
    boundary = setup["boundaryConditions"]
    cell_zones = setup["cellZoneConditions"]
    zone_map = summary["boundaryZoneMap"]
    rotating_frame = cell_zones["fluid"]["rotating_fluid-solid"]["reference_frame"]
    reports = summary["reports"]
    report_coeffs = reports["coefficients"]

    diameter = as_float(summary["diameterM"])
    n_rev_s = as_float(summary["nRevS"])
    omega = as_float(summary["omegaRadS"])
    inlet_velocity = as_float(summary["inletVelocityMS"])
    advance_ratio = as_float(summary["advanceRatio"])
    sector_angle = as_float(summary["sectorAngleDeg"])
    expected_omega = 2.0 * math.pi * n_rev_s
    expected_va = advance_ratio * n_rev_s * diameter
    expected_sector_repeat = 360.0 / sector_angle if sector_angle else None
    prop_walls = zone_map["propWalls"]
    prop_wall_ok, prop_wall_states = all_prop_walls_relative_zero(boundary, prop_walls)

    coefficient_diag = coefficient_audit["diagnostics"]
    section_diag = section_loading["diagnostics"]
    geometry_diag = geometry_audit["diagnostics"]
    domain_diag = domain_delta["diagnostics"]
    baseline = next(row for row in model_rows if row.get("label") == "baseline_sst_it100_from_150")
    low_turb = next(row for row in model_rows if row.get("label") == "sst_low_turbulence_it100")
    realizable = next(row for row in model_rows if row.get("label") == "realizable_ke_it100")

    rows = []
    operating_ok = (
        abs_close(omega, expected_omega, 1.0e-12)
        and abs_close(inlet_velocity, expected_va, 1.0e-9)
        and abs_close(advance_ratio, 1.25, 1.0e-12)
        and abs_close(diameter, 0.381, 1.0e-12)
        and abs_close(n_rev_s * 60.0, 125.98425196900008, 1.0e-9)
    )
    add_row(
        rows,
        "operating_point",
        operating_ok,
        f"J={advance_ratio:.6g}; D={diameter:.6g} m; n={n_rev_s:.12g} rev/s; omega={omega:.12g} rad/s; VA={inlet_velocity:.12g} m/s",
        "15x23 target open-water point: J=1.25, D=0.381 m, n=125.984251969 rpm, VA=1.0 m/s",
        "summary fields nRevS, omegaRadS, inletVelocityMS, advanceRatio, diameterM",
        "The active root-overlap run is at the physical OpenProp design point, not the earlier RPM-as-rad/s diagnostic point.",
    )

    axis_origin = vector_option_values(rotating_frame.get("reference_frame_axis_origin"))
    axis_direction = vector_option_values(rotating_frame.get("reference_frame_axis_direction"))
    mrf_ok = (
        rotating_frame.get("frame_motion") is True
        and rotating_frame.get("mrf_relative_to_thread") == "absolute"
        and abs_close(option_value(rotating_frame.get("mrf_omega")), omega, 1.0e-12)
        and axis_origin == [0.0, 0.0, 0.0]
        and axis_direction == [1.0, 0.0, 0.0]
    )
    add_row(
        rows,
        "mrf_reference_frame",
        mrf_ok,
        f"frame_motion={rotating_frame.get('frame_motion')}; relative_to_thread={rotating_frame.get('mrf_relative_to_thread')}; omega={option_value(rotating_frame.get('mrf_omega'))}; axis={axis_direction}; origin={axis_origin}",
        "Rotating cell zone MRF about +X through origin, with omega supplied as absolute frame speed.",
        "setupState.cellZoneConditions.fluid.rotating_fluid-solid.reference_frame",
        "The rotating zone setup is explicit and matches the shaft coordinate convention used by the force/moment reports.",
    )

    solver_ok = (
        solver.get("type") == "pressure-based"
        and solver.get("time") == "steady"
        and solver.get("velocity_formulation") == "absolute"
        and summary.get("velocityFormulation") == "absolute"
    )
    add_row(
        rows,
        "velocity_formulation",
        solver_ok,
        f"type={solver.get('type')}; time={solver.get('time')}; velocity_formulation={solver.get('velocity_formulation')}",
        "Pressure-based steady solver with absolute velocity formulation for an open-water domain whose far field is stationary in the lab frame.",
        "setupState.general.solver and summary.velocityFormulation",
        "This follows Fluent's moving-reference-frame guidance for cases where most of the domain is not rotating.",
    )

    inlet_zone = zone_map["inlet"]
    inlet_momentum = boundary["velocity_inlet"][inlet_zone]["momentum"]
    inlet_ok = (
        inlet_momentum.get("velocity_specification_method") == "Magnitude, Normal to Boundary"
        and inlet_momentum.get("reference_frame") == "Absolute"
        and abs_close(option_value(inlet_momentum.get("velocity_magnitude")), inlet_velocity, 1.0e-12)
    )
    add_row(
        rows,
        "inlet_velocity_frame",
        inlet_ok,
        f"zone={inlet_zone}; method={inlet_momentum.get('velocity_specification_method')}; frame={inlet_momentum.get('reference_frame')}; velocity={option_value(inlet_momentum.get('velocity_magnitude'))}",
        "Absolute normal inlet velocity equal to VA.",
        "setupState.boundaryConditions.velocity_inlet",
        "The inlet is imposed in the same lab frame used by OpenProp advance speed.",
    )

    outlet_zone = zone_map["outlet"]
    outlet_momentum = boundary["pressure_outlet"][outlet_zone]["momentum"]
    outlet_ok = (
        outlet_momentum.get("backflow_reference_frame") == "Absolute"
        and abs_close(option_value(outlet_momentum.get("gauge_pressure")), 0.0, 0.0)
        and operating.get("operating_pressure") == 101325
    )
    add_row(
        rows,
        "pressure_reference_and_outlet",
        outlet_ok,
        (
            f"zone={outlet_zone}; gauge_pressure={option_value(outlet_momentum.get('gauge_pressure'))}; "
            f"backflow_frame={outlet_momentum.get('backflow_reference_frame')}; operating_pressure={operating.get('operating_pressure')}; "
            f"reference_method={operating.get('reference_pressure_method')}"
        ),
        "Zero-gauge pressure outlet in the stationary-domain lab frame; operating pressure remains the default water case reference.",
        "setupState.general.operating_conditions and pressure_outlet momentum",
        "A static pressure offset is not a credible 3x shaft-torque source for the closed prop-wall force integration; backflow remains a targeted probe item, not an identified defect.",
    )

    add_row(
        rows,
        "prop_wall_relative_zero",
        prop_wall_ok,
        f"{len(prop_wall_states)} prop/hub wall zones; all Moving Wall, relative=True, translational speed 0, No Slip",
        "Blade and hub walls fixed in the rotating frame by using zero relative wall speed.",
        "setupState.boundaryConditions.wall for boundaryZoneMap.propWalls",
        "This is the Fluent-recommended MRF wall treatment for a wall moving with the adjacent rotating cell zone.",
    )

    periodic_pairs = zone_map.get("periodicPairs") or []
    periodic_angles = [as_float(row.get("angleDeltaDeg")) for row in periodic_pairs]
    periodic_ok = (
        len(periodic_pairs) == 2
        and expected_sector_repeat == 3.0
        and all(abs_close(angle, 120.0, 1.0e-5) for angle in periodic_angles)
    )
    add_row(
        rows,
        "sector_periodic_coupling",
        periodic_ok,
        f"pairs={len(periodic_pairs)}; angleDeltaDeg={periodic_angles}; sectorRepeat={expected_sector_repeat}",
        "One stationary and one rotating 120-degree periodic pair for a three-blade sector.",
        "boundaryZoneMap.periodicPairs and sectorAngleDeg",
        "The current setup is a true one-blade periodic sector, not a full-annulus or duplicated-sector solve.",
    )

    interface_pairs = zone_map.get("rotorStatorInterfacePairs") or []
    max_interface_area_delta = max((as_float(row.get("areaDelta"), 0.0) for row in interface_pairs), default=None)
    interface_ok = len(interface_pairs) == 3 and max_interface_area_delta is not None and max_interface_area_delta < 1.0e-3
    add_row(
        rows,
        "rotor_stator_interfaces",
        interface_ok,
        f"pairs={len(interface_pairs)}; maxAreaDelta={max_interface_area_delta}",
        "Three nonconformal rotor/stator interface pairs with closely matched areas.",
        "boundaryZoneMap.rotorStatorInterfacePairs",
        "The accepted branch is not leaking through an unpaired rotor/stator opening.",
    )

    scaling_ok = (
        coefficient_diag.get("nativeReportIsPeriodicFullEquivalent") is True
        and 2.95 < as_float(coefficient_diag.get("nativePressureMomentToManualSectorRatio")) < 3.05
        and 2.9 < as_float(coefficient_diag.get("manualSectorPressureTorqueVsExpectedSector")) < 3.1
    )
    add_row(
        rows,
        "force_moment_scaling",
        scaling_ok,
        (
            "nativePressureMomentToManualSectorRatio="
            f"{coefficient_diag.get('nativePressureMomentToManualSectorRatio')}; "
            "manualSectorPressureTorqueVsExpectedSector="
            f"{coefficient_diag.get('manualSectorPressureTorqueVsExpectedSector')}"
        ),
        "Native Fluent report is full-equivalent; manual physical-sector pressure torque is compared to one-sector OpenProp target.",
        "OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.json",
        "The remaining high load is not a report scaling or coefficient-normalization error.",
    )

    geometry_ok = (
        geometry_diag.get("geometryConventionPass") is True
        and domain_diag.get("domainDeltaPass") is True
        and domain_diag.get("domainContainsOneBladeAndOneThirdHub") is True
    )
    add_row(
        rows,
        "geometry_already_cleared",
        geometry_ok,
        (
            f"cleanGeometryPass={geometry_diag.get('geometryConventionPass')}; "
            f"domainDeltaPass={domain_diag.get('domainDeltaPass')}; "
            f"acceptedAreaRatio={domain_diag.get('acceptedMeanBladeAreaVsCleanRatio')}"
        ),
        "Clean STEP/NDF convention and root-overlap fluid-domain delta are bounded before judging fluid setup.",
        "export geometry and root-overlap domain delta audits",
        "The 3x pressure loading should not be treated as a STEP/NDF scale, blade-count, or full-span surface-area issue.",
    )

    model_ok = (
        abs(as_float(low_turb.get("deltaAbsKTFromBaseline"))) < 0.001
        and abs(as_float(low_turb.get("deltaAbsKQFromBaseline"))) < 0.001
        and abs(as_float(realizable.get("deltaAbsKTFromBaseline"))) < 0.005
        and abs(as_float(realizable.get("deltaAbsKQFromBaseline"))) < 0.001
        and "not the root cause" in model_sensitivity.get("conclusion", "")
    )
    add_row(
        rows,
        "model_setup_sensitivity",
        model_ok,
        (
            f"baseline_absKT={baseline.get('absKT')}; baseline_absKQ={baseline.get('absKQ')}; "
            f"lowTurb_deltaKT={low_turb.get('deltaAbsKTFromBaseline')}; "
            f"realizable_deltaKQ={realizable.get('deltaAbsKQFromBaseline')}"
        ),
        "Low turbulence and realizable k-epsilon variants should not materially change coefficients if turbulence model choice is not the root cause.",
        "OPENPROP_OP0057_MODEL_SETUP_SENSITIVITY_20260525.csv/json",
        "Turbulence inlet level and SST versus realizable k-epsilon are not the main explanation for high loading.",
    )

    loading_high = (
        as_float(section_diag.get("fluentPressureAbsVsOpenPropSectorTorqueRatio")) > 2.8
        and as_float(report_coeffs.get("absKTFromFx")) > 0.75
        and as_float(report_coeffs.get("absKQFromMx")) > 0.17
    )
    add_row(
        rows,
        "remaining_loading_blocker",
        loading_high,
        (
            f"final_absKT={report_coeffs.get('absKTFromFx')}; final_absKQ={report_coeffs.get('absKQFromMx')}; "
            f"fluentPressureAbsVsOpenPropSectorTorqueRatio={section_diag.get('fluentPressureAbsVsOpenPropSectorTorqueRatio')}"
        ),
        "The root-overlap sector still carries about 3x the one-sector OpenProp pressure torque even after setup and geometry checks pass.",
        "reports.coefficients and section-loading audit",
        "Do not promote this branch to DOE/RSO; the next run should be a minimal controlled sanity probe, not another geometry rebuild.",
    )

    diagnostics = {
        "operatingPointPass": operating_ok,
        "mrfReferenceFramePass": mrf_ok,
        "absoluteVelocityFormulationPass": solver_ok,
        "inletVelocityFramePass": inlet_ok,
        "pressureReferencePass": outlet_ok,
        "propWallRelativeZeroPass": prop_wall_ok,
        "sectorPeriodicCouplingPass": periodic_ok,
        "rotorStatorInterfacePass": interface_ok,
        "forceMomentScalingCleared": scaling_ok,
        "geometryCleared": geometry_ok,
        "modelSensitivityCleared": model_ok,
        "remainingLoadingBlocker": loading_high,
        "fluidSetupConventionPass": all(
            [
                operating_ok,
                mrf_ok,
                solver_ok,
                inlet_ok,
                outlet_ok,
                prop_wall_ok,
                periodic_ok,
                interface_ok,
            ]
        ),
        "sectorRepeatCount": expected_sector_repeat,
        "finalAbsKT": report_coeffs.get("absKTFromFx"),
        "finalAbsKQ": report_coeffs.get("absKQFromMx"),
        "manualSectorPressureTorqueVsExpectedSector": coefficient_diag.get(
            "manualSectorPressureTorqueVsExpectedSector"
        ),
        "fluentPressureAbsVsOpenPropSectorTorqueRatio": section_diag.get(
            "fluentPressureAbsVsOpenPropSectorTorqueRatio"
        ),
    }
    audit_pass = (
        diagnostics["fluidSetupConventionPass"]
        and diagnostics["forceMomentScalingCleared"]
        and diagnostics["geometryCleared"]
        and diagnostics["modelSensitivityCleared"]
        and diagnostics["remainingLoadingBlocker"]
    )

    audit = {
        "source": {
            "summary": str(Path(args.summary)),
            "coefficientAuditJson": str(Path(args.coefficient_audit_json)),
            "sectionLoadingJson": str(Path(args.section_loading_json)),
            "geometryAuditJson": str(Path(args.geometry_audit_json)),
            "domainDeltaJson": str(Path(args.domain_delta_json)),
            "modelSensitivityJson": str(Path(args.model_sensitivity_json)),
            "modelSensitivityCsv": str(Path(args.model_sensitivity_csv)),
        },
        "officialGuidanceChecked": [
            {
                "topic": "moving-wall relative zero in moving reference frame",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_bcs_sec_bound_cond.html",
            },
            {
                "topic": "absolute versus relative velocity formulation and pressure outlet frame behavior",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_ug/flu_th_sec_srf_fjk.html",
            },
            {
                "topic": "PyFluent reference_frame settings surface",
                "url": "https://fluent.docs.pyansys.com/version/dev/api/solver/_autosummary/settings/reference_frame_2.html",
            },
            {
                "topic": "PyFluent rotating machinery frozen-rotor example",
                "url": "https://fluent.docs.pyansys.com/version/stable/examples/00-fluent/frozen_rotor_workflow.html",
            },
        ],
        "diagnostics": diagnostics,
        "propWallStates": prop_wall_states,
        "rows": rows,
        "finding": (
            "The accepted root-overlap sector uses a defensible Fluent MRF setup: physical OpenProp operating point, "
            "pressure-based steady absolute formulation, rotating-frame zone motion about +X, absolute inlet, zero-gauge "
            "pressure outlet, relative-zero prop walls, two 120-degree periodic pairs, and three rotor/stator interfaces. "
            "Prior scaling, section-loading, clean-geometry, domain-delta, and model-sensitivity audits still leave the "
            "physical sector at about 3x the expected OpenProp pressure torque, so the branch remains blocked for DOE/RSO."
            if audit_pass
            else "One or more fluid setup convention checks failed; fix those before another solve."
        ),
        "nextAction": (
            "Run a minimal controlled PyFluent sanity probe on 6 cores from the accepted case/data: first a zero-iteration "
            "state/query probe for pressure-outlet backflow, reference values, and wall-frame fields, then only if clean a "
            "short low-iteration perturbation such as zero-omega or reversed-omega to isolate pressure-reference and frame-sign effects."
            if audit_pass
            else "Resolve the failed setup convention checks, then repeat this audit."
        ),
    }

    write_csv(args.csv, rows)
    Path(args.json).write_text(json.dumps(audit, indent=2), encoding="ascii")
    print(
        json.dumps(
            {
                "csv": args.csv,
                "json": args.json,
                "auditPass": audit_pass,
                "fluidSetupConventionPass": diagnostics["fluidSetupConventionPass"],
                "remainingLoadingBlocker": diagnostics["remainingLoadingBlocker"],
                "finalAbsKT": diagnostics["finalAbsKT"],
                "finalAbsKQ": diagnostics["finalAbsKQ"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
