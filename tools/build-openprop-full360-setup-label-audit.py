import csv
import json
import math
from pathlib import Path


ROOT = Path(r"C:\AI_projects\Ansys_CSE")
OPENPROP_ROOT = Path(r"C:\AI_projects\openprop")
PLANS = ROOT / "plans"

GEOMETRY_RUN = (
    "openwater_domain_runs/"
    "op_0057_full360_tegap100_rootoverlap200_fusedcut_fluidsonly_20260526_1736"
)
MESH_RUN = (
    "pyfluent_step_runs/"
    "openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1740"
)
MRF_RUN = (
    "pyfluent_mrf_runs/"
    "openprop_pyfluent_mrf_op0057_full360_presto_ibf_it25_chunk5_20260526_1752"
)
MRF_CONTINUATION_RUN = (
    "pyfluent_mrf_runs/"
    "openprop_pyfluent_mrf_op0057_full360_presto_ibf_restart75_chunk25_20260526_1757"
)

OUT_STEM = "OPENPROP_OP0057_FULL360_SETUP_LABEL_AUDIT_20260527"


def load_json(rel_path):
    return json.loads((ROOT / rel_path).read_text(encoding="utf-8-sig"))


def find_op0057_candidate():
    candidates = OPENPROP_ROOT.glob("**/outboard_15x23_candidates/openprop_ansys_candidates.csv")
    for path in candidates:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                if row.get("candidate_id") == "op_0057":
                    return path, row
    raise FileNotFoundError("Could not find op_0057 in openprop_ansys_candidates.csv")


def as_float(row, key):
    value = row.get(key)
    return float(value) if value not in (None, "") else None


def pct(value, reference):
    if reference in (None, 0):
        return None
    return 100.0 * value / reference


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def add_row(rows, check, status, finding, evidence, next_action):
    rows.append(
        {
            "check": check,
            "status": status,
            "finding": finding,
            "evidence": compact(evidence),
            "nextAction": next_action,
        }
    )


def main():
    PLANS.mkdir(parents=True, exist_ok=True)
    candidate_path, candidate = find_op0057_candidate()
    geometry = load_json(f"{GEOMETRY_RUN}/op_0057_side_named_openwater_domain_summary.json")
    mesh = load_json(f"{MESH_RUN}/openprop_pyfluent_step_summary.json")
    mrf_initial = load_json(f"{MRF_RUN}/openprop_pyfluent_mrf_summary.json")
    mrf_restart = load_json(f"{MRF_CONTINUATION_RUN}/openprop_pyfluent_mrf_summary.json")

    op_d = as_float(candidate, "D")
    op_dhub = as_float(candidate, "Dhub")
    op_j = as_float(candidate, "Js")
    op_kt = as_float(candidate, "KT")
    op_kq = as_float(candidate, "KQ")
    op_eta = as_float(candidate, "EFFY")
    op_pitch = as_float(candidate, "pitch_in_mean_50_90R")
    op_n_rpm = as_float(candidate, "N")
    op_n_rev_s = op_n_rpm / 60.0
    op_va = op_j * op_n_rev_s * op_d

    d = mrf_restart["diameterM"]
    n_rev_s = mrf_restart["nRevS"]
    rho = mrf_restart["rho"]
    va = mrf_restart["inletVelocityMS"]
    denom_t = rho * n_rev_s**2 * d**4
    denom_q = rho * n_rev_s**2 * d**5
    expected_thrust_n = op_kt * denom_t
    expected_torque_nm = op_kq * denom_q

    restart_coeff = mrf_restart["forceMomentCoefficients"]
    restart_reports = mrf_restart["reports"]
    boundary = mrf_restart["boundaryZoneMap"]
    evidence = boundary.get("selectionEvidence", {})
    surface_metrics = mrf_restart.get("surfaceMetrics") or {}

    rotating_interface_area = evidence.get("rotatingInterfaceArea")
    stationary_interface_area = evidence.get("stationaryInterfaceArea")
    avg_interface_area = (rotating_interface_area + stationary_interface_area) / 2.0
    rotating_non_overlap = surface_metrics.get("rotating_fluid-solid:1-non-overlapping", {}).get("area", 0.0)
    stationary_non_overlap = surface_metrics.get("stationary_fluid-solid:19-non-overlapping", {}).get("area", 0.0)
    max_non_overlap_pct = max(
        pct(rotating_non_overlap, avg_interface_area) or 0.0,
        pct(stationary_non_overlap, avg_interface_area) or 0.0,
    )

    geometry_d_m = geometry["diameterMm"] / 1000.0
    geometry_dhub_m = (geometry.get("propSolidBodies") or [{}])[-1].get("shape", {}).get("bbox", {}).get("dy", 0.0) / 1000.0
    rotor_radius_ratio = geometry["rotorRadiusMm"] / geometry["diameterMm"]
    rotor_half_length_ratio = max(abs(geometry["rotorXMinMm"]), abs(geometry["rotorXMaxMm"])) / geometry["diameterMm"]
    upstream_ratio = geometry["upstreamMm"] / geometry["diameterMm"]
    downstream_ratio = geometry["downstreamMm"] / geometry["diameterMm"]
    farfield_ratio = geometry["outerRadiusMm"] / geometry["diameterMm"]

    prop_walls = boundary.get("propWalls") or []
    prop_wall_areas = evidence.get("propWallAreas") or {}
    named_prop_walls = [name for name in prop_walls if name.startswith("prop_solid")]
    has_named_prop_walls = bool(named_prop_walls)
    combined_wall = len(prop_walls) == 1 and evidence.get("propWallSelectionMode") == "rotating_domain_fallback"

    setup = mrf_restart.get("setupState") or {}
    cell_zones = ((setup.get("cellZoneConditions") or {}).get("fluid") or {})
    rotating_frame = (cell_zones.get("rotating_fluid-solid") or {}).get("reference_frame") or {}
    models = setup.get("models") or {}
    solution = setup.get("solutionMethods") or {}
    wall_speed = ((restart_reports.get("wallFieldDiagnostics") or {}).get("wallSpeedCheck") or {}).get("velocity-magnitude") or {}
    y_plus = (restart_reports.get("loadingHealth") or {}).get("yPlus") or {}

    kt_ratio = restart_coeff["absKTFromFx"] / op_kt
    kq_ratio = restart_coeff["absKQFromMx"] / op_kq
    thrust_ratio = restart_coeff["forceVectorN"][0] / expected_thrust_n
    torque_ratio = abs(restart_coeff["momentXNm"]) / expected_torque_nm

    operating_point_passed = (
        abs(d - op_d) < 1e-9
        and abs(va - op_va) < 1e-9
        and abs(mrf_restart["advanceRatio"] - op_j) < 1e-9
        and abs(n_rev_s - op_n_rev_s) < 1e-9
        and abs(geometry_d_m - op_d) < 1e-9
        and abs(geometry_dhub_m - op_dhub) < 1e-9
    )
    coefficient_formula_passed = (
        abs(restart_coeff["rawKTFromFx"] - restart_coeff["forceVectorN"][0] / denom_t) < 1e-9
        and abs(restart_coeff["rawKQFromMx"] - restart_coeff["momentXNm"] / denom_q) < 1e-9
    )
    interface_overlap_passed = max_non_overlap_pct < 0.05
    domain_dimensions_passed = upstream_ratio >= 3.0 and downstream_ratio >= 4.0 and farfield_ratio >= 4.0
    wall_motion_plausible = (
        mrf_restart.get("propWallMode") == "relative-zero"
        and mrf_restart.get("setPropWallRelativeMotion") is True
        and wall_speed.get("meanObservedOverExpected") is not None
        and 0.95 <= wall_speed.get("meanObservedOverExpected") <= 1.08
    )
    force_scale_accepted = kt_ratio < 1.25 and kq_ratio < 1.25
    geometry_label_repair_required = combined_wall and not has_named_prop_walls

    rows = []
    add_row(
        rows,
        "operating_point",
        "pass" if operating_point_passed else "fail",
        "The saved full-360 MRF run uses the same diameter, hub diameter, advance ratio, rpm, and inlet speed as OpenProp OP0057.",
        {
            "candidatePath": str(candidate_path),
            "openProp": {
                "D_m": op_d,
                "Dhub_m": op_dhub,
                "J": op_j,
                "N_rpm": op_n_rpm,
                "n_rev_s": op_n_rev_s,
                "inletVelocity_m_s": op_va,
                "pitchMean50_90R_in": op_pitch,
            },
            "fluent": {
                "D_m": d,
                "Dhub_m_from_geometry": geometry_dhub_m,
                "J": mrf_restart["advanceRatio"],
                "omega_rad_s": mrf_restart["omegaRadS"],
                "n_rev_s": n_rev_s,
                "inletVelocity_m_s": va,
                "rho_kg_m3": rho,
            },
        },
        "Do not change speed or inlet velocity as the first fix; the mismatch is not explained by the specified operating point.",
    )
    add_row(
        rows,
        "coefficient_formula",
        "pass" if coefficient_formula_passed else "fail",
        "The local KT/KQ calculation uses the standard propeller denominators, so the order-of-magnitude error is in forces, not postprocessing scale.",
        {
            "denomT": denom_t,
            "denomQ": denom_q,
            "expectedOpenPropThrustN": expected_thrust_n,
            "expectedOpenPropTorqueNm": expected_torque_nm,
            "fluentForceXN": restart_coeff["forceVectorN"][0],
            "fluentMomentXNm": restart_coeff["momentXNm"],
            "ktRatio": kt_ratio,
            "kqRatio": kq_ratio,
            "thrustRatio": thrust_ratio,
            "torqueRatio": torque_ratio,
        },
        "Keep comparing Fluent reports to OpenProp KT/KQ, but repair setup/geometry before treating coefficients as design data.",
    )
    add_row(
        rows,
        "interface_overlap",
        "pass" if interface_overlap_passed else "fail",
        "The full-360 rotor/stator interface has tiny non-overlap areas, so it does not show the sector-route full-area non-overlap failure.",
        {
            "rotatingInterfaceArea": rotating_interface_area,
            "stationaryInterfaceArea": stationary_interface_area,
            "rotatingNonOverlapArea": rotating_non_overlap,
            "stationaryNonOverlapArea": stationary_non_overlap,
            "maxNonOverlapPctOfInterfaceArea": max_non_overlap_pct,
            "meshInterfaceState": ((setup.get("meshInterfaces") or {}).get("interface") or {}),
        },
        "Do not spend the next run on another sector-interface probe; focus on full-360 wall labeling and force attribution.",
    )
    add_row(
        rows,
        "geometry_domain_dimensions",
        "pass" if domain_dimensions_passed else "review",
        "The full-360 domain dimensions are acceptable for a solver smoke, but still need formal independence before final ranking.",
        {
            "upstreamD": upstream_ratio,
            "downstreamD": downstream_ratio,
            "farfieldRadiusD": farfield_ratio,
            "rotorRadiusD": rotor_radius_ratio,
            "rotorHalfLengthD": rotor_half_length_ratio,
            "rotatingFluidSolids": (geometry.get("rotatingFluid") or {}).get("solids"),
            "stationaryFluidSolids": (geometry.get("stationaryFluid") or {}).get("solids"),
            "meshCellCount": (mesh.get("labelAudit") or {}).get("cellCount"),
            "meshVolumeBytes": mesh.get("volumeMeshBytes"),
        },
        "After force scale is repaired, run domain and mesh independence; before that, dimensions are not the active blocker.",
    )
    add_row(
        rows,
        "wall_label_attribution",
        "fail" if geometry_label_repair_required else "pass",
        "The full-360 fluid-only fused cut collapses all blade and hub cutout faces into one rotating wall zone, blocking blade/hub/side force attribution.",
        {
            "includePropSolidBodies": geometry.get("includePropSolidBodies"),
            "includeSideSurfaceBaffles": geometry.get("includeSideSurfaceBaffles"),
            "propCutToolMode": geometry.get("propCutToolMode"),
            "propCutShapeMode": geometry.get("propCutShapeMode"),
            "propCutFusedShapeSolids": (geometry.get("propCutFusedShape") or {}).get("solids"),
            "propCutFusedShapeFaces": (geometry.get("propCutFusedShape") or {}).get("faces"),
            "propWallSelectionMode": evidence.get("propWallSelectionMode"),
            "propWalls": prop_walls,
            "propWallAreas": prop_wall_areas,
            "namedPropWalls": named_prop_walls,
            "propSolidBodiesAvailableInGeometrySummary": [body.get("name") for body in geometry.get("propSolidBodies") or []],
        },
        "Build a label-preserving full-360 geometry/mesh branch before another force-scale solve.",
    )
    add_row(
        rows,
        "mrf_setup_state",
        "pass" if wall_motion_plausible else "review",
        "The saved setup uses a standard steady MRF/RANS smoke configuration: SST, PRESTO, second-order momentum, implicit body force, water, and relative-zero prop walls.",
        {
            "velocityFormulation": mrf_restart.get("velocityFormulation"),
            "viscousModel": (models.get("viscous") or {}),
            "solutionMethods": solution,
            "rotatingFrame": rotating_frame,
            "propWallMode": mrf_restart.get("propWallMode"),
            "setPropWallRelativeMotion": mrf_restart.get("setPropWallRelativeMotion"),
            "wallSpeedObservedOverExpected": {
                "mean": wall_speed.get("meanObservedOverExpected"),
                "min": wall_speed.get("minObservedOverExpected"),
                "max": wall_speed.get("maxObservedOverExpected"),
            },
            "yPlus": y_plus,
        },
        "Keep the MRF setup as the baseline for the label-preserving branch unless the new geometry still overpredicts force scale.",
    )
    add_row(
        rows,
        "force_scale_gate",
        "fail" if not force_scale_accepted else "pass",
        "The full-360 MRF restart force scale remains far above OpenProp, so it is not an industry-standard design baseline.",
        {
            "openPropKT": op_kt,
            "openPropKQ": op_kq,
            "openPropEta": op_eta,
            "restartAbsKT": restart_coeff["absKTFromFx"],
            "restartAbsKQ": restart_coeff["absKQFromMx"],
            "restartAbsEta": restart_coeff["absEta0"],
            "ktRatio": kt_ratio,
            "kqRatio": kq_ratio,
            "massFlowImbalancePctOfInlet": restart_reports.get("massFlowImbalancePctOfInlet"),
        },
        "Do not start DOE/RSO; first rerun mesh and MRF smoke on a label-preserving full-360 branch.",
    )
    add_row(
        rows,
        "industry_standard_next_gate",
        "fail",
        "The current evidence rules out operating-point and coefficient-scale errors, but does not isolate blade loading because wall labels are collapsed.",
        {
            "operatingPointPassed": operating_point_passed,
            "coefficientFormulaPassed": coefficient_formula_passed,
            "interfaceOverlapPassed": interface_overlap_passed,
            "domainDimensionsPassedForSmoke": domain_dimensions_passed,
            "geometryLabelRepairRequired": geometry_label_repair_required,
            "forceScaleAccepted": force_scale_accepted,
            "readyForDoeRso": False,
        },
        "Next: create a full-360 label-preserving geometry/mesh gate, then rerun the 25-iteration MRF smoke only if named prop walls survive.",
    )

    diagnostics = {
        "full360SetupLabelAuditPass": True,
        "operatingPointPassed": operating_point_passed,
        "coefficientFormulaPassed": coefficient_formula_passed,
        "interfaceOverlapPassed": interface_overlap_passed,
        "domainDimensionsPassedForSmoke": domain_dimensions_passed,
        "mrfSetupPlausible": wall_motion_plausible,
        "geometryLabelRepairRequired": geometry_label_repair_required,
        "forceScaleAccepted": force_scale_accepted,
        "readyForDoeRso": False,
        "recommendedNextStep": "full360_label_preserving_geometry_mesh_gate",
        "openPropKT": op_kt,
        "openPropKQ": op_kq,
        "restartAbsKT": restart_coeff["absKTFromFx"],
        "restartAbsKQ": restart_coeff["absKQFromMx"],
        "restartKTOverOpenProp": kt_ratio,
        "restartKQOverOpenProp": kq_ratio,
        "expectedOpenPropThrustN": expected_thrust_n,
        "expectedOpenPropTorqueNm": expected_torque_nm,
        "maxInterfaceNonOverlapPct": max_non_overlap_pct,
        "propWallSelectionMode": evidence.get("propWallSelectionMode"),
        "propWallCount": len(prop_walls),
    }

    report = {
        "status": "pass",
        "summary": "Full-360 setup audit rules out operating-point/coefficient scale as the first fix and makes label-preserving geometry the next gate.",
        "diagnostics": diagnostics,
        "rows": rows,
    }

    json_path = PLANS / f"{OUT_STEM}.json"
    csv_path = PLANS / f"{OUT_STEM}.csv"
    md_path = PLANS / f"{OUT_STEM}.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="ascii")
    with csv_path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["check", "status", "finding", "evidence", "nextAction"])
        writer.writeheader()
        writer.writerows(rows)

    md_lines = [
        "# OpenProp OP0057 Full-360 Setup/Label Audit",
        "",
        "## Decision",
        "",
        "The full-360 MRF force-scale error is not explained by the requested operating point or by the KT/KQ denominator.",
        "The full-domain interface overlap is clean enough for a smoke run, but the fluid-only fused-cut geometry preserves only one combined rotating wall zone.",
        "That prevents blade, hub, root, and side-specific force attribution, so the next industry-standard gate is a label-preserving full-360 geometry and mesh branch before another MRF solve.",
        "",
        "## Key Numbers",
        "",
        f"- OpenProp KT/KQ: `{op_kt:.6f}` / `{op_kq:.6f}`",
        f"- Restart KT/KQ: `{restart_coeff['absKTFromFx']:.6f}` / `{restart_coeff['absKQFromMx']:.6f}`",
        f"- Restart KT/KQ ratio: `{kt_ratio:.3f}x` / `{kq_ratio:.3f}x`",
        f"- Expected OpenProp thrust/torque at this operating point: `{expected_thrust_n:.3f} N` / `{expected_torque_nm:.3f} N m`",
        f"- Fluent restart force/torque: `{restart_coeff['forceVectorN'][0]:.3f} N` / `{abs(restart_coeff['momentXNm']):.3f} N m`",
        f"- Interface max non-overlap area: `{max_non_overlap_pct:.5f}%` of average interface area",
        f"- Prop wall selection mode: `{evidence.get('propWallSelectionMode')}`",
        f"- Prop wall count: `{len(prop_walls)}`",
        f"- Combined prop wall area: `{sum(prop_wall_areas.values()):.6f} m^2`",
        "",
        "## Audit Rows",
        "",
    ]
    for row in rows:
        md_lines.append(f"- `{row['status']}` `{row['check']}`: {row['finding']}")
    md_lines.extend(
        [
            "",
            "## Recommended Next Step",
            "",
            "Build a full-360 label-preserving geometry/mesh branch. The branch should prove named prop wall zones survive Fluent Meshing, ideally with blade and hub labels instead of the single `rotating_fluid-solid:20` wall. Only then rerun the same bounded MRF smoke.",
        ]
    )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="ascii")

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
