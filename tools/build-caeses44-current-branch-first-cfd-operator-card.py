import csv
import json
import ntpath
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
PIPELINE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
NOSECONE_SPEC = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json"
ACT_CARD = PLANS / "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.json"
INSTALLED_PROOF = PLANS / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
MRF_INIT_PHYSICS = PLANS / "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json"
FIRST_CFD = PLANS / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.json"
REPORTING_GATE = PLANS / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.json"
DOE_MANIFEST = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"

STEP_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-step-smoke.ps1"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"
REPORTING_BUILDER = ROOT / "tools" / "build-caeses44-installed-gearcase-mrf-reporting-gate.py"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "command", "passEvidence", "stopIf", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def ps_escape(value):
    return str(value).replace("'", "''")


def fmt(value):
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def main():
    status = read_json(STATUS)
    pipeline = read_json(PIPELINE)
    nose_spec = read_json(NOSECONE_SPEC)
    act_card = read_json(ACT_CARD)
    installed_proof = read_json(INSTALLED_PROOF)
    mesh_preflight = read_json(MESH_PREFLIGHT)
    mrf_init_physics = read_json(MRF_INIT_PHYSICS)
    first_cfd = read_json(FIRST_CFD)
    reporting_gate = read_json(REPORTING_GATE)
    doe_manifest = read_json(DOE_MANIFEST)

    source_project = status.get("sourceProject") or first_cfd.get("sourceProject", "")
    operating_point = first_cfd.get("operatingPoint") or {}
    cpu_rule = first_cfd.get("cpuRule") or {}
    nose_targets = nose_spec.get("targets") or {}
    current_geometry_proof = {
        "shapeAcceptanceEvidenceAvailable": status.get("shapeAcceptanceEvidenceAvailable") is True,
        "shapeEvidencePass": status.get("shapeEvidencePass") is True,
        "shapeSmoothNoseRadiusProfile": status.get("shapeSmoothNoseRadiusProfile") is True,
        "shapeRadiusProfileMatchesIntendedEnvelope": status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True,
        "shapeProfileMaxReverseGrowthMm": status.get("shapeProfileMaxReverseGrowthMm"),
        "shapeProfileMaxAdjacentDropMm": status.get("shapeProfileMaxAdjacentDropMm"),
        "shapeProfileEnvelopeMaxAbsErrorMm": status.get("shapeProfileEnvelopeMaxAbsErrorMm"),
        "shapeProfileMaxEnvelopeErrorMm": status.get("shapeProfileMaxEnvelopeErrorMm"),
        "gearcaseSeparatedForLoadAccounting": status.get("gearcaseSeparatedForLoadAccounting") is True,
        "geometryReadyForAct": status.get("geometryReadyForAct") is True,
        "readyForMesh": status.get("readyForMesh") is True,
        "readyForSolverDoeRso": status.get("readyForSolverDoeRso") is True,
    }
    example_element_count = int(cpu_rule.get("exampleElementCount", 633923))
    example_core_count = int(cpu_rule.get("exampleCoreCount", 10))
    preflight_path = str(MESH_PREFLIGHT)
    installed_act_no_solve_pass = (
        installed_proof.get("status") == "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY"
        and installed_proof.get("combinedInstalledSatExists") is True
        and installed_proof.get("combinedInstalledStepExists") is True
        and installed_proof.get("readbackPass") is True
        and installed_proof.get("dpTablePass") is True
    )
    raw_combined_step = installed_proof.get("combinedInstalledStep") or {}
    raw_combined_step_remote_path = str(raw_combined_step.get("remotePath") or "")
    preflight_mesh_step_remote_path = str(mesh_preflight.get("meshInputStepRemotePath") or "")
    mesh_input_strategy = mesh_preflight.get("meshInputStrategy") or "pending_prepared_openwater_fluid_domain_step"
    mesh_input_step_remote_path = preflight_mesh_step_remote_path or raw_combined_step_remote_path
    mesh_input_step_resolved = bool(mesh_input_step_remote_path) and mesh_input_step_remote_path.lower().endswith(".step")
    if mesh_input_step_resolved:
        mesh_input_candidate_remote_dir = ntpath.dirname(mesh_input_step_remote_path)
        mesh_input_step_file_name = ntpath.basename(mesh_input_step_remote_path)
    else:
        mesh_input_candidate_remote_dir = "<accepted_prepared_fluid_domain_remote_dir>"
        mesh_input_step_file_name = "<accepted_openwater_fluid_domain.step>"
    mesh_boundary_layer_zone_mode = "rotating-noninterface"
    mesh_run_id = "caeses44_current_branch_installed_domain_mesh_bl_20260531_001"
    mesh_run_name = "installed_openwater_domain_volume_mesh"
    mesh_uses_prepared_domain = bool(preflight_mesh_step_remote_path)
    mesh_volume_mesh_path = str(mesh_preflight.get("meshVolumeMeshPath") or "")
    transcript_metrics = mesh_preflight.get("meshTranscriptMetrics") or {}
    mesh_element_count = int(transcript_metrics.get("cellCount") or example_element_count)
    mrf_mesh_remote_path = mesh_volume_mesh_path or "<accepted_installed_mesh.msh.h5>"
    mesh_stop_if = (
        "surface zones fail to preserve stationary_fluid/rotating_fluid/gearcase_solid, volume mesh fails, boundary-layer evidence is missing, or element/core rule is violated"
        if mesh_uses_prepared_domain
        else "prepared open-water fluid-domain STEP has not been copied to the CFD host"
    )
    mesh_note = (
        "Prepared fluid-domain STEP is the production meshing input; raw combined installed STEP remains ACT/geometry handoff proof only."
        if mesh_uses_prepared_domain
        else "Run/copy the prepared open-water fluid-domain STEP before Fluent Meshing; do not use the raw combined installed solids as the production volume-mesh input."
    )
    mesh_preflight_status = mesh_preflight.get("status")
    mesh_preflight_mtime = MESH_PREFLIGHT.stat().st_mtime if MESH_PREFLIGHT.exists() else 0.0
    mrf_init_physics_mtime = MRF_INIT_PHYSICS.stat().st_mtime if MRF_INIT_PHYSICS.exists() else 0.0
    blocked_mrf_prop_wall_labels = mesh_preflight_status == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS"
    ready_for_mesh = mesh_preflight.get("readyForMesh") is True and mesh_preflight_status in {
        "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH",
        "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS",
        "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS",
    }
    ready_for_first_mrf = mesh_preflight.get("readyForFluentMrf") is True and mesh_preflight_status == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
    mesh_run_folder = ntpath.basename(ntpath.dirname(mesh_volume_mesh_path)) if mesh_volume_mesh_path else ""
    mesh_run_id = mesh_run_folder or mesh_run_id
    mesh_run_suffix = mesh_run_id.replace("caeses44_current_branch_installed_domain_mesh_bl_", "")
    mrf_init_run_id = f"caeses44_current_branch_installed_mrf_init_{mesh_run_suffix}"
    mrf_continue_run_id = f"caeses44_current_branch_installed_mrf_continue_{mesh_run_suffix}"
    mrf_initializer_physics_status = mrf_init_physics.get("status", "")
    mrf_initializer_physics_fresh_for_current_mesh = (
        ready_for_first_mrf
        and bool(mrf_init_physics)
        and bool(mesh_preflight_mtime)
        and bool(mrf_init_physics_mtime)
        and mrf_init_physics_mtime > mesh_preflight_mtime
    )
    mrf_initializer_physics_blocked = (
        mrf_initializer_physics_fresh_for_current_mesh
        and
        mrf_initializer_physics_status == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
    )
    mrf_initializer_physics_pass = (
        mrf_initializer_physics_fresh_for_current_mesh
        and
        mrf_initializer_physics_status == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_PASS"
    )
    if mrf_initializer_physics_blocked:
        card_status = "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS"
    elif mrf_initializer_physics_pass:
        card_status = "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_READY_FOR_SECOND_ORDER_CONVERGENCE"
    elif ready_for_first_mrf:
        card_status = "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_READY_FOR_MRF_INITIALIZER"
    elif blocked_mrf_prop_wall_labels:
        card_status = "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_PROP_WALL_LABELS"
    elif ready_for_mesh:
        card_status = "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_READY_FOR_MESH"
    else:
        card_status = "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_READY_BLOCKED_BY_GEOMETRY_AND_ACT"

    step_mesh_command_template = (
        f"{STEP_WRAPPER} "
        f"-CandidateRemoteDir '{ps_escape(mesh_input_candidate_remote_dir)}' "
        f"-StepFileName '{ps_escape(mesh_input_step_file_name)}' "
        "-AttemptVolumeMesh "
        "-AddBoundaryLayers "
        f"-BoundaryLayerZoneMode {mesh_boundary_layer_zone_mode} "
        f"-ElementCount {mesh_element_count} "
        "-MaxProcessorCount 12 "
        f"-InstalledGearcasePreflightJson '{ps_escape(preflight_path)}' "
        f"-RunId {mesh_run_id} "
        "-PassThru"
    )
    mrf_init_command_template = (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mrf_mesh_remote_path)}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 100 "
        "-MomentumScheme first-order-upwind "
        "-PressureScheme presto "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {mesh_element_count} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-TimeoutSec 7200 "
        f"-InstalledGearcasePreflightJson '{ps_escape(preflight_path)}' "
        f"-RunId {mrf_init_run_id} "
        "-PassThru"
    )
    mrf_continue_command_template = (
        f"{MRF_WRAPPER} "
        "-CaseDataRemotePath '<mrf_init_case_data.cas.h5>' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 300 "
        "-ChunkIterations 50 "
        "-MomentumScheme second-order-upwind "
        "-PressureScheme presto "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {mesh_element_count} "
        "-MaxProcessorCount 12 "
        f"-InstalledGearcasePreflightJson '{ps_escape(preflight_path)}' "
        f"-RunId {mrf_continue_run_id} "
        "-PassThru"
    )
    reporting_command_template = (
        f"{REPORTING_BUILDER} --mrf-summary <converged_mrf_summary.json>"
    )
    mrf_diagnostic_command_template = mrf_init_physics.get("diagnosticCommand", "") if mrf_initializer_physics_fresh_for_current_mesh else ""

    rows = [
        {
            "rowType": "source_gate",
            "name": "current_branch_gearcase_save",
            "status": status.get("status", "missing"),
            "command": pipeline.get("waitForSaveCommand", status.get("nextCommand", "")),
            "passEvidence": "fresh current-source post-save evidence and accepted gearcase_final/gearcase_wall",
            "stopIf": "source .fdb unchanged, CAESES still open, or gearcase_final/wall identity missing",
            "note": "Do not run mesh or Fluent from stale geometry.",
        },
        {
            "rowType": "geometry_gate",
            "name": "nosecone_shape_domain",
            "status": "pass" if current_geometry_proof["shapeEvidencePass"] and current_geometry_proof["gearcaseSeparatedForLoadAccounting"] else "blocked_until_postsave_pass",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "passEvidence": "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION + GEARCASE_HANDOFF_DOMAIN_GATE_PASS",
            "stopIf": "shape/domain gate lacks axisymmetric_outboard_nose_cap fidelity, smoothNoseRadiusProfile proof, radiusProfileMatchesIntendedEnvelope proof, center-bore closure, or separated gearcase_wall",
            "note": "First branch is an axisymmetric stationary nose cap, not a full lower unit.",
        },
        {
            "rowType": "geometry_gate",
            "name": "smooth_nose_radius_profile",
            "status": "pass" if current_geometry_proof["shapeSmoothNoseRadiusProfile"] else "blocked_until_shape_gate_pass",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "passEvidence": "smoothNoseRadiusProfile true in the current saved .fdb shape gate",
            "stopIf": "smoothNoseRadiusProfile is false, missing, or from a stale source .fdb",
            "note": "The installed outboard nose must be a smooth stationary fairing, not a flat/bluff hub cap.",
        },
        {
            "rowType": "geometry_gate",
            "name": "intended_profile_envelope",
            "status": "pass" if current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"] else "blocked_until_shape_gate_pass",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "passEvidence": "radiusProfileMatchesIntendedEnvelope true in the current saved .fdb shape gate",
            "stopIf": "radiusProfileMatchesIntendedEnvelope is false, missing, or from a stale source .fdb",
            "note": "The installed outboard nose must match the intended CAESES smooth nose-cone envelope, not merely look smooth.",
        },
        {
            "rowType": "domain_gate",
            "name": "separated_gearcase_load_accounting",
            "status": "pass" if current_geometry_proof["gearcaseSeparatedForLoadAccounting"] else "blocked_until_domain_gate_pass",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "passEvidence": "gearcase_wall is excluded from prop-only coefficients and shaft torque",
            "stopIf": "gearcase_wall overlaps prop coefficient or shaft-torque surfaces",
            "note": "Installed loads may include gearcase_wall separately; prop-only KT/KQ/eta must not.",
        },
        {
            "rowType": "act_gate",
            "name": "p1_p13_no_solve_act",
            "status": "pass" if installed_act_no_solve_pass else act_card.get("status", "missing"),
            "command": act_card.get("continuationCommand", ""),
            "passEvidence": "P1-P13 no-solve readback and DP replay pass on copied Workbench project",
            "stopIf": "any CAESES parameter is missing/stale or mesh/solver starts during ACT proof",
            "note": "Use installed CAESES ACT first; custom ACT is fallback only.",
        },
        {
            "rowType": "mesh_preflight",
            "name": "current_branch_mesh_fluent_preflight",
            "status": mesh_preflight.get("status", "missing"),
            "command": f"{ROOT / 'tools' / 'build-caeses44-current-branch-mesh-fluent-preflight-gate.py'}",
            "passEvidence": "readyForMesh true before STEP/volume mesh, readyForFluentMrf true before MRF",
            "stopIf": "current source evidence, ACT P1-P13 readback, wall separation, model-fidelity evidence, smooth-radius-profile proof, or named prop_solid wall selection is missing",
            "note": "The PyFluent wrappers enforce this gate by default.",
        },
        {
            "rowType": "mesh_run",
            "name": mesh_run_name,
            "status": "ready_for_prop_wall_label_fix" if blocked_mrf_prop_wall_labels else ("ready_next" if ready_for_mesh else "blocked_until_mesh_preflight_pass"),
            "command": step_mesh_command_template,
            "passEvidence": "volume mesh exists, no negative volumes, named prop_solid blade/hub walls and gearcase_wall remain separated, y+ evidence recorded",
            "stopIf": mesh_stop_if,
            "note": f"{mesh_note} Current audit blocks MRF until propeller load walls import as named prop_solid blade/hub surfaces. CPU rule example: {example_element_count} elements -> {example_core_count} cores, capped at 12.",
        },
        {
            "rowType": "mrf_run",
            "name": "first_order_mrf_initializer",
            "status": (
                "blocked_physics_gate"
                if mrf_initializer_physics_blocked
                else "pass"
                if mrf_initializer_physics_pass
                else "ready_next"
                if ready_for_first_mrf
                else "blocked_until_prop_wall_labels"
                if blocked_mrf_prop_wall_labels
                else "blocked_until_mesh_quality_pass"
            ),
            "command": mrf_init_command_template,
            "passEvidence": "100-iteration initializer completes with correct signs, mass balance, and wall selections",
            "stopIf": "propeller coefficient surfaces are wrong, gearcase_wall contaminates prop coefficient/shaft torque surfaces, eta0 is physically impossible, or pressure-outlet reverse flow is large",
            "note": "Initializer is not final performance evidence.",
        },
        {
            "rowType": "mrf_diagnostic",
            "name": "flow_direction_boundary_check",
            "status": "current" if mrf_initializer_physics_blocked else "blocked_until_initializer_physics_block",
            "command": mrf_diagnostic_command_template,
            "passEvidence": "alternative flow-direction diagnostic removes the gross coefficient and pressure-outlet backflow blocker",
            "stopIf": "diagnostic still produces impossible eta0/KT or strong outlet backflow",
            "note": "Use this as a setup diagnostic only; do not rank designs from it.",
        },
        {
            "rowType": "mrf_run",
            "name": "second_order_mrf_convergence",
            "status": "ready_next" if mrf_initializer_physics_pass else "blocked_until_initializer_physics_gate",
            "command": mrf_continue_command_template,
            "passEvidence": "thrust/torque monitors flat, residuals and mass imbalance acceptable, eta physically possible",
            "stopIf": "loads still drift, eta0 is impossible, mass imbalance grows, or report surfaces are wrong",
            "note": "Do not accept 25-iteration startup loads for DOE/RSO.",
        },
        {
            "rowType": "reporting_gate",
            "name": "installed_load_accounting",
            "status": reporting_gate.get("status", "missing"),
            "command": reporting_command_template,
            "passEvidence": "prop KT/KQ/eta and shaft torque exclude gearcase_wall; installed axial force reports gearcase separately",
            "stopIf": "gearcase_wall overlaps prop coefficient or shaft torque surfaces",
            "note": "This is required before optimization ranking.",
        },
        {
            "rowType": "optimization_gate",
            "name": "solver_doe_rso_release",
            "status": "blocked",
            "command": "Release conservative first-proof variables only after validation passes.",
            "passEvidence": "geometry, domain, ACT, mesh, MRF convergence, reporting, and reference validation all pass",
            "stopIf": "any upstream gate is blocked, stale, or physically suspect",
            "note": f"DOE manifest status: {doe_manifest.get('status', '')}",
        },
    ]

    report = {
        "status": card_status,
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "geometryReadyForAct": status.get("geometryReadyForAct"),
        "currentGeometryProof": current_geometry_proof,
        "shapeEvidencePass": current_geometry_proof["shapeEvidencePass"],
        "shapeSmoothNoseRadiusProfile": current_geometry_proof["shapeSmoothNoseRadiusProfile"],
        "shapeRadiusProfileMatchesIntendedEnvelope": current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"],
        "gearcaseSeparatedForLoadAccounting": current_geometry_proof["gearcaseSeparatedForLoadAccounting"],
        "meshPreflightStatus": mesh_preflight.get("status"),
        "meshPreflightBlockedMrfPropWallLabels": blocked_mrf_prop_wall_labels,
        "mrfInitializerPhysicsGate": str(MRF_INIT_PHYSICS),
        "mrfInitializerPhysicsStatus": mrf_initializer_physics_status,
        "mrfInitializerPhysicsFreshForCurrentMesh": mrf_initializer_physics_fresh_for_current_mesh,
        "mrfInitializerPhysicsEvidenceStatus": (
            "current"
            if mrf_initializer_physics_fresh_for_current_mesh
            else "stale_after_latest_mesh_preflight"
            if ready_for_first_mrf and mrf_init_physics
            else "missing_or_not_applicable"
        ),
        "mrfInitializerPhysicsBlocked": mrf_initializer_physics_blocked,
        "mrfInitializerPhysicsPass": mrf_initializer_physics_pass,
        "mrfInitializerPhysicsBlocker": mrf_init_physics.get("blocker", ""),
        "mrfInitializerExpectedDirectionKT": mrf_init_physics.get("expectedDirectionKT"),
        "mrfInitializerAbsKQFromMx": mrf_init_physics.get("absKQFromMx"),
        "mrfInitializerAbsEta0": mrf_init_physics.get("absEta0"),
        "mrfInitializerReverseFlow": mrf_init_physics.get("reverseFlow"),
        "mrfPropWallSelectionNamed": ((mesh_preflight.get("checks") or {}).get("mrfPropWallSelectionNamed")),
        "mrfPropWallSelectionRepaired": ((mesh_preflight.get("checks") or {}).get("mrfPropWallSelectionRepaired")),
        "mrfPropWallReportingClean": ((mesh_preflight.get("checks") or {}).get("mrfPropWallReportingClean")),
        "installedMrfReportingPass": ((mesh_preflight.get("checks") or {}).get("installedMrfReportingPass")),
        "installedActNoSolvePass": installed_act_no_solve_pass,
        "meshInputStrategy": mesh_input_strategy,
        "meshInputStepResolved": mesh_input_step_resolved,
        "meshInputStepRemotePath": mesh_input_step_remote_path,
        "meshInputCandidateRemoteDir": mesh_input_candidate_remote_dir,
        "meshInputStepFileName": mesh_input_step_file_name,
        "meshVolumeMeshPath": mesh_volume_mesh_path,
        "meshElementCount": mesh_element_count,
        "meshBoundaryLayerZoneMode": mesh_boundary_layer_zone_mode,
        "rawCombinedInstalledStepRemotePath": raw_combined_step_remote_path,
        "rawCombinedInstalledStepRole": "act_and_geometry_export_proof_only_not_production_volume_mesh_input",
        "readyForMesh": ready_for_mesh,
        "readyForFirstMrf": ready_for_first_mrf,
        "readyForDoeRso": False,
        "noseconeSpec": str(NOSECONE_SPEC),
        "modelFidelityClass": (nose_spec.get("modelFidelity") or {}).get("class", "axisymmetric_outboard_nose_cap"),
        "requiredObjectPath": status.get("requiredObjectPath"),
        "requiredWallName": status.get("requiredWallName"),
        "operatingPoint": operating_point,
        "cpuRule": cpu_rule,
        "noseconeSmoothnessTargets": {
            "maxProfileReverseGrowthMm": nose_targets.get("maxProfileReverseGrowthMm"),
            "maxProfileAdjacentDropMm": nose_targets.get("maxProfileAdjacentDropMm"),
            "maxProfileEnvelopeErrorMm": nose_targets.get("maxProfileEnvelopeErrorMm"),
        },
        "stepWrapper": str(STEP_WRAPPER),
        "mrfWrapper": str(MRF_WRAPPER),
        "installedGearcasePreflightJson": preflight_path,
        "stepMeshCommandTemplate": step_mesh_command_template,
        "mrfInitializerCommandTemplate": mrf_init_command_template,
        "mrfDiagnosticCommandTemplate": mrf_diagnostic_command_template,
        "mrfContinuationCommandTemplate": mrf_continue_command_template,
        "reportingCommandTemplate": reporting_command_template,
        "rows": rows,
        "industryDecision": (
            "Run the first installed CFD branch as a gated validation sequence, not as DOE. "
            "Use CAESES as geometry master, Workbench ACT for no-solve P1-P13 parameter proof, then PyFluent mesh/MRF only after the current-branch preflight passes. "
            "Read prop-only KT/KQ/eta from clean propeller blade/hub wall reports and report stationary gearcase_wall loads separately before optimization. Source-named prop_solid walls remain preferred; a controlled Fluent hub-axis split is acceptable as a reporting repair gate for this branch. "
            "A first-order initializer is acceptable as a checkpoint only if the gross open-water coefficients are physically possible and pressure-outlet reverse flow is small; otherwise stop for flow-direction/boundary diagnostics before second-order continuation."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch First CFD Operator Card - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Scope",
        "",
        "This is the first installed CFD validation path after the CAESES gearcase and Workbench ACT no-solve gates pass. It is not a solver DOE/RSO release.",
        "",
        f"- Source: `{source_project}`",
        f"- Current status: `{report['currentBranchStatus']}`",
        f"- Current source evidence fresh: `{report['currentSourceEvidenceFresh']}`",
        f"- Shape evidence pass: `{report['shapeEvidencePass']}`",
        f"- Smooth nose radius profile: `{report['shapeSmoothNoseRadiusProfile']}`",
        f"- Intended profile envelope match: `{report['shapeRadiusProfileMatchesIntendedEnvelope']}`",
        f"- Gearcase separated for load accounting: `{report['gearcaseSeparatedForLoadAccounting']}`",
        f"- MRF prop wall labels named: `{report['mrfPropWallSelectionNamed']}`",
        f"- MRF prop wall reporting clean: `{report['mrfPropWallReportingClean']}`",
        f"- MRF initializer physics status: `{report['mrfInitializerPhysicsStatus']}`",
        f"- MRF initializer KT/absKQ/absEta0: `{fmt(report['mrfInitializerExpectedDirectionKT'])}` / `{fmt(report['mrfInitializerAbsKQFromMx'])}` / `{fmt(report['mrfInitializerAbsEta0'])}`",
        f"- MRF initializer max outlet reverse-flow area: `{fmt((report['mrfInitializerReverseFlow'] or {}).get('maxPercent'))} %`",
        f"- Required object: `{report['requiredObjectPath']}`",
        f"- Required wall: `{report['requiredWallName']}`",
        f"- Model fidelity: `{report['modelFidelityClass']}`",
        f"- Max radius-profile reverse growth: `{fmt(report['noseconeSmoothnessTargets']['maxProfileReverseGrowthMm'])} mm`",
        f"- Max adjacent radius-profile drop: `{fmt(report['noseconeSmoothnessTargets']['maxProfileAdjacentDropMm'])} mm`",
        f"- Max intended-envelope error: `{fmt(report['noseconeSmoothnessTargets']['maxProfileEnvelopeErrorMm'])} mm`",
        "",
        "## Operating Point",
        "",
        f"- Name: `{operating_point.get('name', '')}`",
        f"- Diameter: `{operating_point.get('diameterM', '')} m`",
        f"- Pitch: `{operating_point.get('pitchIn', '')} in`",
        f"- Prop rpm: `{operating_point.get('propRpm', '')}`",
        f"- Advance speed: `{operating_point.get('advanceSpeedMph', '')} mph` / `{operating_point.get('advanceSpeedMS', '')} m/s`",
        f"- Volume mesh: `{report['meshVolumeMeshPath']}`",
        f"- Mesh elements: `{report['meshElementCount']}`",
        "",
        "## CPU Rule",
        "",
        f"`{cpu_rule.get('formula', 'min(12, max(1, floor(element_count / 60000)))')}`",
        "",
        f"Example: `{example_element_count}` elements -> `{example_core_count}` cores.",
        "",
        "## Command Templates",
        "",
        "The STEP mesh command uses the Boolean-prepared open-water fluid-domain STEP. The combined installed SAT/STEP remains the Workbench ACT handoff proof, not the volume-mesh input. The first MRF initializer command uses the accepted boundary-layer mesh and repeats the hub-axis wall split before writing the production case/data checkpoint.",
        "",
        "```powershell",
        step_mesh_command_template,
        "",
        mrf_init_command_template,
        "",
        mrf_diagnostic_command_template,
        "",
        mrf_continue_command_template,
        "",
        reporting_command_template,
        "```",
        "",
        "## Gate Rows",
        "",
        "| Row | Name | Status |",
        "|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` |")
    lines += [
        "",
        "## Acceptance Rules",
        "",
        "- Do not launch PyFluent unless the current-branch mesh/Fluent preflight passes the requested stage.",
        "- Do not run MRF convergence while propeller load surfaces are rotating-domain fallback fragments; require clean blade/hub wall reporting.",
        "- Do not continue from a first-order initializer with physically impossible KT/KQ/eta or strong pressure-outlet reverse flow.",
        "- Require the post-save shape gate to prove `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, center-bore closure, root coverage, and a solid BRep body.",
        "- Use the CPU rule from this card; cap shared-host Fluent at 12 cores.",
        "- Treat the first 100-iteration MRF run as initialization only.",
        "- Continue to second-order/PRESTO convergence before reading KT/KQ/eta.",
        "- Keep `gearcase_wall` out of prop-only coefficient and shaft-torque surfaces.",
        "- Keep solver DOE/RSO blocked until installed-load reporting and reference validation pass.",
        "",
        "## Industry Decision",
        "",
        report["industryDecision"],
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch First CFD Operator Card"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "A current-branch first CFD operator card is staged at "
                + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + "It turns the first-CFD contract into an execution sequence: accepted CAESES gearcase geometry, ACT P1-P13 no-solve proof, mesh/Fluent preflight, STEP/volume mesh, first-order MRF initializer, second-order/PRESTO convergence continuation, installed-load accounting, and only then validation/DOE release. "
                + "It now routes to Fluent Meshing once current-source geometry, installed ACT no-solve readback/DP replay, and mesh preflight are green; MRF, DOE, and RSO remain blocked until mesh quality, wall labels, convergence, separated reporting, and validation pass.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
