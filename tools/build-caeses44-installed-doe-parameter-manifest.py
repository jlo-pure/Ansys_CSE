import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530"
CURRENT_STATUS = "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
CURRENT_OPERATOR = "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_status(file_name):
    path = PLANS / file_name
    if not path.exists():
        return "missing", str(path)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return data.get("status", "unknown"), str(path)


def read_json(file_name):
    path = PLANS / file_name
    if not path.exists():
        return {}, str(path)
    return json.loads(path.read_text(encoding="utf-8-sig")), str(path)


def param(name, caeses_path, baseline, low, high, units, role, stage, gate, note):
    return {
        "name": name,
        "caesesPath": caeses_path,
        "baseline": baseline,
        "firstProofLow": low,
        "firstProofHigh": high,
        "units": units,
        "role": role,
        "stage": stage,
        "gate": gate,
        "note": note,
    }


def output(name, source, role, gate, note):
    return {
        "name": name,
        "source": source,
        "role": role,
        "gate": gate,
        "note": note,
    }


def main():
    current_status, current_status_path = read_json(CURRENT_STATUS)
    current_operator, current_operator_path = read_json(CURRENT_OPERATOR)
    readiness_status, readiness_path = read_status("CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530.json")
    accounting_status, accounting_path = read_status("CAESES44_USER_TIP015_INSTALLED_LOAD_ACCOUNTING_CONTRACT_20260530.json")
    reporting_status, reporting_path = read_status("CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.json")
    act_status, act_path = read_status("CAESES44_USER_TIP015_ACT_BRIDGE_READINESS_GATE_20260530.json")

    parameters = [
        param(
            "RADIUS",
            "|00_parameters|RADIUS",
            190.5,
            "",
            "",
            "mm",
            "fixed_baseline",
            "fixed_for_15in_baseline",
            "do_not_vary_first_doe",
            "Controls the 15 inch propeller diameter; keep fixed until a separate diameter family study is defined.",
        ),
        param(
            "NOB",
            "|00_parameters|NOB",
            3,
            "",
            "",
            "count",
            "fixed_baseline",
            "fixed_for_3_blade_baseline",
            "do_not_vary_first_doe",
            "Blade count changes topology and should be a separate family, not a continuous RSO variable.",
        ),
        param(
            "RADIUS_HUB_NORMALIZED",
            "|00_parameters|RADIUS_HUB_NORMALIZED",
            0.30,
            "",
            "",
            "fraction_R",
            "fixed_baseline",
            "fixed_for_4p5in_hub_baseline",
            "do_not_vary_first_doe",
            "Matches the requested 4.5 inch hub on a 15 inch propeller.",
        ),
        param(
            "PITCH_DELTA",
            "|00_parameters|PITCH_DELTA",
            0.47855286751601,
            0.45855,
            0.49855,
            "CAESES_project_units",
            "design_variable",
            "act_regen_then_cfd_screen",
            "source_pitch_anchor_and_mesh_gate",
            "Bounded narrowly around the direct source-curve 23P anchor at 0.70R.",
        ),
        param(
            "CHORD_AT_HUB",
            "|00_parameters|CHORD_AT_HUB",
            0.32,
            0.28,
            0.38,
            "normalized",
            "design_variable",
            "act_regen_then_cfd_screen",
            "hub_blade_intersection_and_mesh_gate",
            "First DOE range should remain conservative because hub/blade intersections drive topology failures.",
        ),
        param(
            "CAMBER_VALUE",
            "|00_parameters|CAMBER_VALUE",
            0.03,
            0.02,
            0.04,
            "normalized",
            "design_variable",
            "act_regen_then_cfd_screen",
            "source_section_and_mesh_gate",
            "Modest hydrofoil loading perturbation for first response-surface proof.",
        ),
        param(
            "SKEW_TIP",
            "|00_parameters|SKEW_TIP",
            0.30,
            0.20,
            0.40,
            "normalized",
            "design_variable",
            "act_regen_then_cfd_screen",
            "planform_visual_and_mesh_gate",
            "Marine props commonly use swept/skewed blades; keep as a first-pass planform variable.",
        ),
        param(
            "RAKE_TIP",
            "|00_parameters|RAKE_TIP",
            0.15,
            0.10,
            0.22,
            "normalized",
            "design_variable",
            "act_regen_then_cfd_screen",
            "rake_regen_proof_and_mesh_gate",
            "Already visually proven through the native Workbench bridge; useful first parameter for ACT refresh checks.",
        ),
        param(
            "TIP_PARAMETER",
            "|02_solid|tip|TIP_PARAMETER",
            0.15,
            "",
            "",
            "normalized",
            "fixed_topology_guard",
            "fixed_until_tip_mesh_sweep_passes",
            "tip_meshability_gate",
            "User-observed clean range is about 0.08-0.17, but automated mesh evidence currently keeps this fixed before DOE.",
        ),
        param(
            "TIP_SMOOTHING",
            "|00_parameters|TIP_SMOOTHING",
            0.15,
            0.10,
            0.15,
            "normalized",
            "guarded_design_variable",
            "act_regen_only_until_tip_topology_gate",
            "tip_topology_and_solver_read_gate",
            "Can be exposed in Workbench, but should not vary in solver DOE until tip topology is robust.",
        ),
        param(
            "GEARCASE_NOSE_LENGTH",
            "|00_parameters|GEARCASE_NOSE_LENGTH",
            142.875,
            114.3,
            171.45,
            "mm",
            "installed_branch_design_variable",
            "blocked_until_gearcase_final_exists",
            "gearcase_shape_gate",
            "Expose as a global CAESES parameter feeding GearcaseNoseConeBrep.noseLength after the feature is created.",
        ),
        param(
            "GEARCASE_TIP_RADIUS",
            "|00_parameters|GEARCASE_TIP_RADIUS",
            5.0,
            3.0,
            8.0,
            "mm",
            "installed_branch_design_variable",
            "blocked_until_gearcase_final_exists",
            "gearcase_shape_gate",
            "Finite nose tip radius prevents a singular centerline bullet and improves CAD/mesh robustness.",
        ),
        param(
            "GEARCASE_BLEND_LENGTH",
            "|00_parameters|GEARCASE_BLEND_LENGTH",
            7.5,
            5.0,
            12.0,
            "mm",
            "installed_branch_design_variable",
            "blocked_until_gearcase_final_exists",
            "gearcase_shape_gate",
            "Controls hub/fairing transition smoothness and should preserve root face/bore coverage.",
        ),
    ]

    outputs = [
        output("KT_prop", "PyFluent propCoefficientSurfaces", "objective_or_constraint", "installed_mrf_reporting_gate", "Prop-only thrust coefficient; must exclude gearcase_wall."),
        output("KQ_prop", "PyFluent shaftTorqueSurfaces", "objective_or_constraint", "installed_mrf_reporting_gate", "Prop-only torque coefficient; must exclude gearcase_wall."),
        output("eta0_prop", "PyFluent propCoefficientSurfaces", "objective", "physics_gate", "Must be signed and physically possible before ranking candidates."),
        output("gearcase_axial_force", "PyFluent installedWallGroupReports.gearcase", "constraint_or_report", "installed_mrf_reporting_gate", "Stationary installed-system contribution, not propeller shaft output."),
        output("full_system_axial_force", "PyFluent installedWallGroupReports.full_system", "report", "installed_mrf_reporting_gate", "Prop plus stationary gearcase axial force for installed comparisons."),
        output("mass_imbalance_percent", "PyFluent inlet/outlet reports", "hard_constraint", "solver_gate", "Reject unconverged or leaking cases."),
        output("yplus_p95", "PyFluent wall y+ report", "mesh_constraint", "mesh_yplus_gate", "Wall-treatment proof before DOE/RSO."),
        output("mesh_cell_count", "Fluent mesh summary", "run_control", "mesh_gate", "CPU cores follow floor(elements/60000), capped at 12."),
        output("domain_gate_status", "gearcase domain summary", "hard_constraint", "stationary_domain_gate", "Must pass before Fluent mesh for installed branch."),
        output("reference_validation_status", "OpenProp/Wageningen-style comparison", "hard_constraint", "validation_gate", "Required before trusting RSO optimum ranking."),
    ]

    rows = []
    for item in parameters:
        row = {"rowType": "parameter"}
        row.update(item)
        rows.append(row)
    for item in outputs:
        row = {"rowType": "output"}
        row.update(item)
        rows.append(row)

    source_project = current_status.get("sourceProject") or current_operator.get("sourceProject", "")
    stale_base_project = current_operator.get("staleBaseProject", r"C:\caeses\propeller.fdb")
    current_source_evidence = {
        "latestPostsaveSourceProject": current_status.get("latestPostsaveSourceProject", ""),
        "latestPostsaveFdbLastWriteUtc": current_status.get("latestPostsaveFdbLastWriteUtc", ""),
        "latestPostsaveSourceMatchesCurrentBranch": current_status.get("latestPostsaveSourceMatchesCurrentBranch") is True,
        "latestPostsaveTimestampNewerThanBlockedProbe": current_status.get("latestPostsaveTimestampNewerThanBlockedProbe") is True,
        "postSaveProbeActuallyRan": current_status.get("postSaveProbeActuallyRan") is True,
        "currentSourceEvidenceFresh": current_status.get("currentSourceEvidenceFresh") is True,
    }
    current_geometry_proof = {
        "shapeAcceptanceEvidenceAvailable": current_status.get("shapeAcceptanceEvidenceAvailable") is True,
        "shapeEvidencePass": current_status.get("shapeEvidencePass") is True,
        "shapeSmoothNoseRadiusProfile": current_status.get("shapeSmoothNoseRadiusProfile") is True,
        "shapeRadiusProfileMatchesIntendedEnvelope": current_status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True,
        "shapeProfileMaxReverseGrowthMm": current_status.get("shapeProfileMaxReverseGrowthMm"),
        "shapeProfileMaxAdjacentDropMm": current_status.get("shapeProfileMaxAdjacentDropMm"),
        "shapeProfileEnvelopeMaxAbsErrorMm": current_status.get("shapeProfileEnvelopeMaxAbsErrorMm"),
        "shapeProfileMaxEnvelopeErrorMm": current_status.get("shapeProfileMaxEnvelopeErrorMm"),
        "gearcaseSeparatedForLoadAccounting": current_status.get("gearcaseSeparatedForLoadAccounting") is True,
        "geometryReadyForAct": current_status.get("geometryReadyForAct") is True,
        "readyForMesh": current_status.get("readyForMesh") is True,
        "readyForSolverDoeRso": current_status.get("readyForSolverDoeRso") is True,
    }
    rows.append(
        {
            "rowType": "guard",
            "name": "current_source_evidence",
            "status": "fresh_current_source" if current_source_evidence["currentSourceEvidenceFresh"] else "not_fresh_current_source",
            "role": "hard_constraint",
            "stage": "blocked_until_current_postsave_probe",
            "gate": "current_branch_status_gate",
            "note": (
                "Accept optimization geometry only when the latest post-save artifact matches the active .fdb, "
                "is newer than the blocked probe, and proves the probe actually ran."
            ),
            "sourceMatchesCurrent": current_source_evidence["latestPostsaveSourceMatchesCurrentBranch"],
            "timestampNewerThanBlockedProbe": current_source_evidence["latestPostsaveTimestampNewerThanBlockedProbe"],
            "probeActuallyRan": current_source_evidence["postSaveProbeActuallyRan"],
            "currentSourceEvidenceFresh": current_source_evidence["currentSourceEvidenceFresh"],
        }
    )
    rows.append(
        {
            "rowType": "guard",
            "name": "smooth_nose_radius_profile",
            "status": "pass" if current_geometry_proof["shapeSmoothNoseRadiusProfile"] else "blocked_until_shape_gate_pass",
            "role": "hard_constraint",
            "stage": "blocked_until_current_shape_gate",
            "gate": "shape_smoothness_gate",
            "note": "Solver DOE/RSO requires a smooth saved gearcase nose radius profile, not just a generic geometry-ready flag.",
            "shapeSmoothNoseRadiusProfile": current_geometry_proof["shapeSmoothNoseRadiusProfile"],
            "shapeProfileMaxReverseGrowthMm": current_geometry_proof["shapeProfileMaxReverseGrowthMm"],
            "shapeProfileMaxAdjacentDropMm": current_geometry_proof["shapeProfileMaxAdjacentDropMm"],
        }
    )
    rows.append(
        {
            "rowType": "guard",
            "name": "intended_profile_envelope",
            "status": "pass" if current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"] else "blocked_until_shape_gate_pass",
            "role": "hard_constraint",
            "stage": "blocked_until_current_shape_gate",
            "gate": "shape_intended_envelope_gate",
            "note": "Solver DOE/RSO requires the saved gearcase nose to match the intended outboard nose-cone envelope, not just be smooth.",
            "shapeRadiusProfileMatchesIntendedEnvelope": current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"],
            "shapeProfileEnvelopeMaxAbsErrorMm": current_geometry_proof["shapeProfileEnvelopeMaxAbsErrorMm"],
            "shapeProfileMaxEnvelopeErrorMm": current_geometry_proof["shapeProfileMaxEnvelopeErrorMm"],
        }
    )
    rows.append(
        {
            "rowType": "guard",
            "name": "separated_gearcase_load_accounting",
            "status": "pass" if current_geometry_proof["gearcaseSeparatedForLoadAccounting"] else "blocked_until_domain_gate_pass",
            "role": "hard_constraint",
            "stage": "blocked_until_current_domain_gate",
            "gate": "installed_load_accounting_gate",
            "note": "Solver DOE/RSO requires gearcase_wall excluded from prop-only KT/KQ/eta and shaft torque.",
            "gearcaseSeparatedForLoadAccounting": current_geometry_proof["gearcaseSeparatedForLoadAccounting"],
        }
    )

    manifest = {
        "status": "INSTALLED_DOE_PARAMETER_MANIFEST_READY_CFD_DOE_BLOCKED",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": stale_base_project,
        "stalePathWarning": current_operator.get("stalePathWarning", ""),
        "currentSourceEvidence": current_source_evidence,
        "currentGeometryProof": current_geometry_proof,
        "currentBranchStatus": current_status_path,
        "currentBranchOperator": current_operator_path,
        "currentWorkbenchBridge": r"C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj",
        "currentReadinessStatus": readiness_status,
        "readyForWorkbenchParameterProof": act_status == "ACT_BRIDGE_READY_GEARCASE_BLOCKED",
        "readyForPostGearcaseParameterProof": False,
        "readyForSolverDoeRso": False,
        "parameters": parameters,
        "outputs": outputs,
        "requiredUpstreamEvidence": {
            "currentBranchStatus": {"status": current_status.get("status", "missing"), "path": current_status_path},
            "currentBranchOperator": {"status": current_operator.get("status", "missing"), "path": current_operator_path},
            "readinessMatrix": {"status": readiness_status, "path": readiness_path},
            "actBridge": {"status": act_status, "path": act_path},
            "installedLoadAccounting": {"status": accounting_status, "path": accounting_path},
            "installedMrfReporting": {"status": reporting_status, "path": reporting_path},
        },
        "firstProofDesignPointPolicy": (
            "Use Workbench/CAESES ACT to regenerate geometry for a small no-solve design table first. "
            "Do not run solver DOE/RSO until the installed branch passes geometry, domain, wall, mesh, signed-MRF, reporting, and validation gates."
        ),
        "industryDecision": (
            "CAESES remains the geometry master. Workbench/DesignXplorer/optiSLang may drive only promoted CAESES parameters with tight first-proof bounds. "
            "Topology-changing controls stay fixed until their own mesh gates pass, and stationary gearcase outputs stay separate from propeller coefficients."
        ),
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(manifest, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 User TIP0.15 Installed DOE Parameter Manifest - 2026-05-30",
        "",
        f"Status: `{manifest['status']}`",
        "",
        "## Source Authority",
        "",
        f"- Active source: `{source_project}`",
        f"- Do not open for this branch: `{stale_base_project}`",
        f"- Current branch status gate: `{current_status_path}`",
        f"- Current-source evidence fresh: `{current_source_evidence['currentSourceEvidenceFresh']}`",
        f"- Shape evidence pass: `{current_geometry_proof['shapeEvidencePass']}`",
        f"- Smooth nose radius profile: `{current_geometry_proof['shapeSmoothNoseRadiusProfile']}`",
        f"- Intended profile envelope match: `{current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}`",
        f"- Gearcase separated for load accounting: `{current_geometry_proof['gearcaseSeparatedForLoadAccounting']}`",
        f"- Latest post-save source matches current branch: `{current_source_evidence['latestPostsaveSourceMatchesCurrentBranch']}`",
        f"- Latest post-save timestamp newer than blocked probe: `{current_source_evidence['latestPostsaveTimestampNewerThanBlockedProbe']}`",
        f"- Post-save probe actually ran: `{current_source_evidence['postSaveProbeActuallyRan']}`",
        "",
        "## Decision",
        "",
        manifest["industryDecision"],
        "",
        "Workbench parameter-regeneration proof can proceed when the CAESES file is closed and the ACT project is available. Solver DOE/RSO remains blocked until the CFD gates pass.",
        "",
        "## Input Parameters",
        "",
        "| Parameter | Role | Stage | Baseline | First Proof Range | Gate |",
        "|---|---|---|---:|---:|---|",
    ]
    for item in parameters:
        if item["firstProofLow"] == "" and item["firstProofHigh"] == "":
            range_text = "fixed"
        else:
            range_text = f"{item['firstProofLow']} to {item['firstProofHigh']}"
        lines.append(
            f"| `{item['name']}` | `{item['role']}` | `{item['stage']}` | `{item['baseline']}` | `{range_text}` | `{item['gate']}` |"
        )
    lines += [
        "",
        "## DOE/RSO Outputs",
        "",
        "| Output | Role | Source | Gate |",
        "|---|---|---|---|",
    ]
    for item in outputs:
        lines.append(
            f"| `{item['name']}` | `{item['role']}` | {item['source']} | `{item['gate']}` |"
        )
    lines += [
        "",
        "## First Proof Policy",
        "",
        manifest["firstProofDesignPointPolicy"],
        "",
        "Post-gearcase Workbench parameter proof, solver DOE, and RSO stay blocked until current-source evidence is fresh, the smooth nose shape gate passes, the intended profile-envelope gate passes, and gearcase_wall load accounting is separated.",
        "",
        "The installed gearcase variables are intentionally present in the manifest but blocked until `|02_solid|gearcase_final` exists and passes the shape/domain gates.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": manifest["status"], "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
