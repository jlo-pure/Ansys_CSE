import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_GATE_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

PIPELINE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
ACT_CONTINUATION = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
SHAPE_GATE = PLANS / "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.json"
REGRESSION = PLANS / "OPENPROP_REGRESSION_latest.json"
STATUS_SCRIPT = ROOT / "tools" / "invoke-caeses44-current-branch-status.ps1"
STATUS_LATEST = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
INSTALLED_PROOF = PLANS / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
FIRST_CFD_CARD = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
MRF_INIT_PHYSICS = PLANS / "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json"
PROP_WALL_SELECTION_AREA_AUDIT = PLANS / "CAESES44_CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_20260531.json"
ROTATING_WALL_TOPOLOGY = PLANS / "CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.json"
HUB_BORE_REPAIR_OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json"
HUB_BORE_GUI_CHECKLIST = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "nextAction"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    pipeline = read_json(PIPELINE)
    act = read_json(ACT_CONTINUATION)
    operator = read_json(OPERATOR)
    shape_gate = read_json(SHAPE_GATE)
    regression = read_json(REGRESSION)
    latest = read_json(STATUS_LATEST)
    installed_proof = read_json(INSTALLED_PROOF)
    mesh_preflight = read_json(MESH_PREFLIGHT)
    first_cfd = read_json(FIRST_CFD_CARD)
    mrf_init_physics = read_json(MRF_INIT_PHYSICS)
    prop_wall_selection_area_audit = read_json(PROP_WALL_SELECTION_AREA_AUDIT)
    rotating_wall_topology = read_json(ROTATING_WALL_TOPOLOGY)
    post_save = pipeline.get("postSaveWrapperCommand", "")
    wait_for_save = pipeline.get(
        "waitForSaveCommand",
        str(ROOT / "tools" / "invoke-caeses44-current-branch-wait-for-save.ps1")
        + " -PollIntervalSec 10 -MaxChecks 90 -PassThru",
    )
    domain = pipeline.get("postShapeDomainWrapperCommand", "")
    act_command = act.get("continuationCommand", "")
    mesh_preflight_command = str(ROOT / "tools" / "build-caeses44-current-branch-mesh-fluent-preflight-gate.py")
    step_mesh_command = first_cfd.get(
        "stepMeshCommandTemplate",
        str(ROOT / "tools" / "invoke-openprop-pyfluent-step-smoke.ps1")
        + " -CandidateRemoteDir '<accepted_prepared_fluid_domain_remote_dir>' -StepFileName '<accepted_openwater_fluid_domain.step>' -AttemptVolumeMesh -AddBoundaryLayers -BoundaryLayerZoneMode rotating-noninterface -ElementCount 633923 -MaxProcessorCount 12 -InstalledGearcasePreflightJson '"
        + str(MESH_PREFLIGHT)
        + "' -RunId caeses44_current_branch_installed_domain_mesh_bl_20260531_001 -PassThru",
    )
    mrf_init_command = first_cfd.get(
        "mrfInitializerCommandTemplate",
        str(ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1")
        + " -MeshRemotePath '<accepted_installed_mesh.msh.h5>' -OperatingPoint outboard_15x23_29mph_1520rpm -DomainTopology full -AxialFlowDirection minus-x-to-plus-x -Iterations 100 -MomentumScheme first-order-upwind -PressureScheme presto -GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' -ElementCount 633923 -MaxProcessorCount 12 -InstalledGearcasePreflightJson '"
        + str(MESH_PREFLIGHT)
        + "' -RunId caeses44_current_branch_installed_mrf_init_20260531_001 -PassThru",
    )
    prop_wall_selection_area_audit_status = prop_wall_selection_area_audit.get("status", "")
    prop_wall_selection_area_audit_ready = (
        prop_wall_selection_area_audit_status
        == "CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_PASS_PATCH_READY_FOR_ZERO_ITER_PROOF"
        or prop_wall_selection_area_audit_status
        == "CURRENT_BRANCH_PROP_WALL_SELECTION_AREA_AUDIT_PASS_ZERO_ITER_PROOF_READY_FOR_MRF_RERUN"
    )
    selector_patch_initializer_evidence_ready = (
        mrf_init_physics.get("runId") == "caeses44_current_branch_installed_mrf_init_selector_patch_20260531_001"
        and int(mrf_init_physics.get("iterations") or 0) >= 100
    )
    mrf_diagnostic_command = (
        mrf_init_physics.get("nextCommand")
        or (prop_wall_selection_area_audit.get("nextCommand") if prop_wall_selection_area_audit_ready else "")
        or mrf_init_physics.get("diagnosticCommand")
        or first_cfd.get("mrfDiagnosticCommandTemplate")
        or mrf_init_command
    )
    nose_cone_decision = operator.get(
        "noseConeDecision",
        "Create a smooth stationary gearcase_final nose cone that covers the flat hub face and center bore.",
    )
    required_object_path = operator.get("requiredObjectPath") or operator.get(
        "preferredObjectPath", "|02_solid|gearcase_final"
    )
    required_wall_name = operator.get("requiredWallName") or operator.get(
        "requiredWallIdentity", "gearcase_wall"
    )
    bore_probe_radius = (
        (shape_gate.get("targets") or {}).get("hubBoreProbeRadiusMm")
        or (shape_gate.get("shape") or {}).get("centerBoreClosureProbeRadiusMm")
        or ""
    )
    latest_source_ready = latest.get("currentSourceEvidenceFresh") is True
    latest_geometry_ready = latest.get("geometryReadyForAct") is True
    latest_act_no_solve_ready = latest.get("installedActNoSolvePass") is True
    latest_mesh_ready = latest.get("readyForMesh") is True
    latest_mrf_ready = latest.get("readyForFluentMrf") is True
    latest_mrf_initializer_physics_status = latest.get("mrfInitializerPhysicsStatus") or mrf_init_physics.get("status", "")
    latest_mrf_initializer_next_gate = (
        mrf_init_physics.get("nextGate", "")
        or latest.get("nextGate")
        or (prop_wall_selection_area_audit.get("nextGate") if prop_wall_selection_area_audit_ready else "")
        or mrf_init_physics.get("nextGate", "")
    )
    latest_mrf_initializer_physics_blocked = (
        latest.get("mrfInitializerPhysicsBlocked") is True
        or latest_mrf_initializer_physics_status == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
    )
    latest_hub_bore_topology_blocked = (
        latest.get("hubBoreRepairBlocked") is True
        or latest.get("status") == "CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY"
        or rotating_wall_topology.get("status") == "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR"
    )
    latest_ready_for_second_order_mrf = latest.get("readyForSecondOrderMrf") is True
    latest_prop_wall_label_block = (
        latest.get("meshPreflightBlockedMrfPropWallLabels") is True
        or latest.get("status") == "CURRENT_BRANCH_STATUS_BLOCKED_MRF_PROP_WALL_LABELS"
        or mesh_preflight.get("status") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS"
    )

    rows = [
        {
            "rowType": "status_script",
            "name": "current_branch_status",
            "status": "ready",
            "evidence": str(STATUS_SCRIPT),
            "nextAction": f"{STATUS_SCRIPT} -PassThru",
        },
        {
            "rowType": "status_script",
            "name": "wait_for_save_evidence",
            "status": "included",
            "evidence": "latest current_branch_wait_for_save_summary.json",
            "nextAction": "Use the newest wait-for-save poll as the source timestamp/process authority.",
        },
        {
            "rowType": "status_script",
            "name": "current_source_evidence_gate",
            "status": "included",
            "evidence": "latest postsave_autogate_summary.json source path, fdb timestamp, and probe status",
            "nextAction": "Treat shape/domain/ACT-ready states as usable only if the latest post-save artifact matches the current .fdb path, is newer than the blocked probe timestamp, and the probe actually ran.",
        },
        {
            "rowType": "next_gate",
            "name": "manual_caeses_save",
            "status": "pass" if latest_source_ready else "current",
            "evidence": pipeline.get("currentBlocker", ""),
            "nextAction": (
                "Save the same current branch after creating a separate stationary "
                "|02_solid|gearcase_final/gearcase_wall smooth nose cone that covers "
                "the flat hub face and center bore; run the wait-for-save helper " + wait_for_save
            ),
        },
        {
            "rowType": "geometry_contract",
            "name": "smooth_stationary_nose_cone",
            "status": "required_before_probe",
            "evidence": nose_cone_decision,
            "nextAction": (
                "Reject bare flat hub, open center-bore water bypass, rotating hub cap, "
                "and diagnostic |02_solid|hub or |02_solid|final exports."
            ),
        },
        {
            "rowType": "geometry_contract",
            "name": "required_object_and_wall",
            "status": "required_before_probe",
            "evidence": f"{required_object_path}; {required_wall_name}",
            "nextAction": "Object-path and wall-label gates must find these exact identities before ACT, mesh, Fluent, DOE, or RSO release.",
        },
        {
            "rowType": "geometry_contract",
            "name": "center_bore_closure_probe",
            "status": "required_by_shape_gate",
            "evidence": f"hubBoreProbeRadiusMm={bore_probe_radius}",
            "nextAction": "Shape gate must prove the root-end bore/flat-face closure before domain meshing.",
        },
        {
            "rowType": "shape_evidence",
            "name": "smooth_nose_radius_profile",
            "status": "required_for_ready_state",
            "evidence": "smoothNoseRadiusProfile plus radius-profile reverse-growth and adjacent-drop metrics",
            "nextAction": "A status ready state must come from the current saved .fdb and must prove a smooth, non-lumpy nose profile before domain, ACT, mesh, Fluent, DOE, or RSO release.",
        },
        {
            "rowType": "shape_evidence",
            "name": "intended_profile_envelope",
            "status": "required_for_ready_state",
            "evidence": "radiusProfileMatchesIntendedEnvelope plus max intended-envelope error metrics",
            "nextAction": "A status ready state must prove the exported smooth nose cone matches the intended outboard gearcase envelope before domain, ACT, mesh, Fluent, DOE, or RSO release.",
        },
        {
            "rowType": "domain_evidence",
            "name": "separated_gearcase_load_accounting",
            "status": "required_for_act_ready_state",
            "evidence": "gearcase_wall excluded from prop-only KT/KQ/eta and shaft torque",
            "nextAction": "A domain-ready status must prove gearcase_wall is a stationary installed-load surface, separated from prop-only coefficient and shaft-torque surfaces.",
        },
        {
            "rowType": "next_gate",
            "name": "stationary_domain_gate",
            "status": "pass" if latest_geometry_ready else "after_shape_ready",
            "evidence": "POSTSAVE_AUTOGATE_SHAPE_READY_DOMAIN_NOT_RUN",
            "nextAction": domain,
        },
        {
            "rowType": "next_gate",
            "name": "workbench_act_continuation",
            "status": "pass" if latest_act_no_solve_ready else "after_domain_ready",
            "evidence": "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION",
            "nextAction": act_command,
        },
        {
            "rowType": "next_gate",
            "name": "installed_act_no_solve_readback_dp_replay",
            "status": "pass" if latest_act_no_solve_ready else "after_act_ready",
            "evidence": installed_proof.get("status", ""),
            "nextAction": "Treat P1-P13 readback and no-solve DP replay as the final ANSYS parameter-mechanics proof before meshing.",
        },
        {
            "rowType": "next_gate",
            "name": "mesh_fluent_preflight",
            "status": (
                "blocked_hub_bore_topology"
                if latest_hub_bore_topology_blocked
                else
                "blocked_mrf_prop_wall_labels"
                if latest_prop_wall_label_block
                else
                "ready_for_mrf_initializer"
                if latest_mrf_ready
                else "ready_for_mesh"
                if latest_mesh_ready
                else "after_installed_act_no_solve"
            ),
            "evidence": mesh_preflight.get("status", ""),
            "nextAction": mesh_preflight_command,
        },
        {
            "rowType": "next_gate",
            "name": "fluent_meshing_installed_step",
            "status": (
                "blocked_hub_bore_topology"
                if latest_hub_bore_topology_blocked
                else
                "current_label_fix"
                if latest_prop_wall_label_block
                else
                "pass"
                if latest_mrf_ready
                else "current"
                if latest_mesh_ready
                else "after_mesh_preflight_ready_for_mesh"
            ),
            "evidence": "CURRENT_BRANCH_STATUS_READY_FOR_MESH",
            "nextAction": step_mesh_command,
        },
        {
            "rowType": "next_gate",
            "name": "fluent_mrf_initializer",
            "status": (
                "blocked_hub_bore_topology"
                if latest_hub_bore_topology_blocked
                else "blocked_mrf_initializer_physics"
                if latest_mrf_initializer_physics_blocked
                else "pass_ready_for_second_order"
                if latest_ready_for_second_order_mrf
                else "current"
                if latest_mrf_ready
                else "blocked_mrf_prop_wall_labels"
                if latest_prop_wall_label_block
                else "after_mesh_quality_and_wall_labels"
            ),
            "evidence": "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS",
            "nextAction": mrf_init_command,
        },
        {
            "rowType": "next_gate",
            "name": "manual_caeses_hub_bore_repair",
            "status": "current" if latest_hub_bore_topology_blocked else "pass",
            "evidence": str(HUB_BORE_GUI_CHECKLIST),
            "nextAction": "Follow the GUI checklist to repair the current CAESES .fdb so gearcase_final/gearcase_wall plugs the central hub bore before any more MRF convergence.",
        },
        {
            "rowType": "topology_gate",
            "name": "rotating_wall_hub_bore",
            "status": rotating_wall_topology.get("status", "missing"),
            "evidence": str(ROTATING_WALL_TOPOLOGY),
            "nextAction": "No baseline convergence or DOE/RSO while a large unclassified hub-bore/internal rotating wall remains.",
        },
        {
            "rowType": "next_gate",
            "name": latest_mrf_initializer_next_gate or "mrf_direction_boundary_diagnostic",
            "status": "blocked_hub_bore_topology" if latest_hub_bore_topology_blocked else "current" if latest_mrf_initializer_physics_blocked else "blocked_until_initializer_physics_block",
            "evidence": latest_mrf_initializer_physics_status,
            "nextAction": mrf_diagnostic_command,
        },
        {
            "rowType": "next_gate",
            "name": "prop_wall_selection_area_audit",
            "status": (
                "superseded_by_selector_patch_mrf_initializer"
                if selector_patch_initializer_evidence_ready
                else prop_wall_selection_area_audit_status or "missing"
            ),
            "evidence": str(PROP_WALL_SELECTION_AREA_AUDIT),
            "nextAction": (
                "Use the MRF initializer physics gate; the selector-patched 100-iteration run already consumed this audit."
                if selector_patch_initializer_evidence_ready
                else prop_wall_selection_area_audit.get("nextCommand", "")
                if prop_wall_selection_area_audit_ready
                else "Build the prop-wall selection area audit before another Fluent solve."
            ),
        },
        {
            "rowType": "guard",
            "name": "solver_doe_rso",
            "status": "blocked",
            "evidence": "mesh/mrf/reporting/reference gates missing",
            "nextAction": "Do not run solver DOE/RSO from this status gate.",
        },
    ]

    output = {
        "status": "CURRENT_BRANCH_STATUS_GATE_READY",
        "date": "2026-05-31",
        "sourceProject": pipeline.get("sourceProject", ""),
        "sourceProjectLastWriteUtcAtProbe": pipeline.get("sourceProjectLastWriteUtcAtProbe", ""),
        "statusScript": str(STATUS_SCRIPT),
        "statusCommand": f"{STATUS_SCRIPT} -PassThru",
        "latestStatusOutput": str(PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"),
        "latestStatusAtBuild": latest.get("status", ""),
        "installedSatScopeProofStatus": installed_proof.get("status", ""),
        "meshPreflightStatus": mesh_preflight.get("status", ""),
        "meshPreflightBlockedMrfPropWallLabels": latest_prop_wall_label_block,
        "mrfInitializerPhysicsStatus": latest_mrf_initializer_physics_status,
        "mrfInitializerPhysicsBlocked": latest_mrf_initializer_physics_blocked,
        "hubBoreTopologyBlocked": latest_hub_bore_topology_blocked,
        "rotatingWallTopologyStatus": rotating_wall_topology.get("status", "missing"),
        "hubBoreRepairOperator": str(HUB_BORE_REPAIR_OPERATOR),
        "hubBoreRepairChecklist": str(HUB_BORE_GUI_CHECKLIST),
        "propWallSelectionAreaAuditStatus": prop_wall_selection_area_audit_status,
        "propWallSelectionAreaAuditReadyForZeroIterationProof": prop_wall_selection_area_audit_ready,
        "propWallSelectionAreaAuditGate": str(PROP_WALL_SELECTION_AREA_AUDIT),
        "readyForSecondOrderMrf": latest_ready_for_second_order_mrf,
        "mrfInitializerPhysicsGate": str(MRF_INIT_PHYSICS),
        "mrfPropWallSelectionNamed": ((mesh_preflight.get("checks") or {}).get("mrfPropWallSelectionNamed")),
        "mrfPropWallSelectionRepaired": ((mesh_preflight.get("checks") or {}).get("mrfPropWallSelectionRepaired")),
        "mrfPropWallReportingClean": ((mesh_preflight.get("checks") or {}).get("mrfPropWallReportingClean")),
        "installedMrfReportingPass": ((mesh_preflight.get("checks") or {}).get("installedMrfReportingPass")),
        "latestWaitForSaveEvidence": "latest current_branch_wait_for_save_summary.json",
        "currentSourceEvidenceRequiredForReadyState": True,
        "readyStateRequiresPostsaveProbeActuallyRan": True,
        "readyStateRequiresPostsaveFdbNewerThanBlockedProbe": True,
        "readyStateRequiresSmoothNoseRadiusProfile": True,
        "readyStateRequiresIntendedProfileEnvelope": True,
        "readyStateRequiresSeparatedGearcaseLoadAccounting": True,
        "postSaveWrapperCommand": post_save,
        "waitForSaveCommand": wait_for_save,
        "postShapeDomainWrapperCommand": domain,
        "actContinuationCommand": act_command,
        "requiredObjectPath": required_object_path,
        "requiredWallName": required_wall_name,
        "noseConeDecision": nose_cone_decision,
        "hubBoreProbeRadiusMm": bore_probe_radius,
        "regressionStatusAtBuild": regression.get("status", ""),
        "allowedToLaunchGui": False,
        "allowedToRunWorkbench": False,
        "allowedToRunSolver": False,
        "statusCanRouteToFluentMeshing": latest_mesh_ready and not latest_hub_bore_topology_blocked,
        "statusCanRouteToFluentMrfAfterMeshPass": not latest_prop_wall_label_block and not latest_mrf_initializer_physics_blocked and not latest_hub_bore_topology_blocked,
        "rows": rows,
        "industryDecision": (
            "This is a routing gate only. It preserves the industry-standard split between geometry proof, "
            "no-solve ANSYS parameter regeneration, Fluent Meshing, solver validation, and final DOE/RSO optimization. "
            "The status command never launches CAESES, Workbench, Fluent, or RSO. A hub-bore topology block or failed first-order MRF physics gate routes to repair/diagnostics instead of second-order continuation."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Status Gate - 2026-05-31",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Command",
        "",
        "```powershell",
        output["statusCommand"],
        "```",
        "",
        "Preferred while editing/saving CAESES:",
        "",
        "```powershell",
        wait_for_save,
        "```",
        "",
        "Direct post-save probe after CAESES is already saved and closed:",
        "",
        "```powershell",
        post_save,
        "```",
        "",
        "## Routing",
        "",
        "| Row | Name | Status | Next Action |",
        "|---|---|---|---|",
    ]
    for row in rows:
        next_action = str(row["nextAction"]).replace("|", "\\|")
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{next_action}` |")
    lines += [
        "",
        "## Geometry Contract",
        "",
        nose_cone_decision,
        "",
        f"Required object path: `{required_object_path}`.",
        "",
        f"Required wall identity: `{required_wall_name}`.",
        "",
        f"Center-bore closure probe radius: `{bore_probe_radius} mm`.",
        "",
        "Ready-state evidence also requires `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, and separated `gearcase_wall` load accounting from the current saved `.fdb` before ACT, mesh, Fluent, DOE, or RSO release.",
        "",
        "After installed ACT no-solve readback and DP replay pass, the status command may route to Fluent Meshing or the first MRF initializer. It still does not launch Fluent itself, and MRF remains gated by clean propeller blade/hub wall reporting, mesh quality, and setup-audit evidence.",
        "",
        "",
        "## Industry-Standard Sanity Check",
        "",
        output["industryDecision"],
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Current Branch Status Gate"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "A current-branch next-action status command is staged in "
            + f"`{OUT_STEM.with_suffix('.md')}`, `.json`, and `.csv`, backed by "
            + f"`{STATUS_SCRIPT}`. It reads local gate artifacts only, never launches CAESES/Workbench/Fluent, "
            + "publishes the wait-for-save helper as the live next command while manual CAESES save is pending, "
            + "uses the newest wait-for-save summary as source timestamp/process evidence, "
            + "requires the latest post-save geometry artifact to match the current `.fdb`, be newer than the blocked-probe timestamp, and show that the probe actually ran before routing any ready state, "
            + "and routes the workflow from manual CAESES save to shape/domain proof, installed ACT no-solve continuation, mesh/MRF validation, and eventually DOE/RSO release.\n"
        )
    live_wait_marker = "## 2026-05-31 - Current Branch Status Wait Command Alignment"
    if live_wait_marker not in workflow:
        workflow += (
            "\n"
            + live_wait_marker
            + "\n\n"
            + "The live current-branch status now uses the wait-for-save helper as `nextCommand` while `manual_caeses_save` is the active gate, and keeps the direct post-save wrapper as `directPostSaveCommand`. "
            + "This aligns `CAESES44_CURRENT_BRANCH_STATUS_LATEST.json` with the authoritative index and keeps unattended post-save geometry evidence visible from the first command a user runs.\n"
        )
    source_marker = "## 2026-05-31 - Current Branch Status Source Evidence Guard"
    if source_marker not in workflow:
        workflow += (
            "\n"
            + source_marker
            + "\n\n"
            + "The current-branch status gate now requires the latest post-save geometry artifact to match the current `.fdb`, be newer than the blocked-probe timestamp, and show that the probe actually ran before routing any shape/domain/ACT-ready state. "
            + "This prevents a stale ready-looking artifact from an older or copied branch from unlocking Workbench, mesh, Fluent, DesignXplorer, optiSLang, or RSO.\n"
        )
    smooth_marker = "## 2026-05-31 - Current Branch Smooth Nose And Load Accounting Status Guard"
    if smooth_marker not in workflow:
        workflow += (
            "\n"
            + smooth_marker
            + "\n\n"
            + "The current-branch status wrapper now requires `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, and a separated `gearcase_wall` load-accounting proof from the current saved `.fdb` before any domain/ACT-ready routing can unlock downstream gates. "
            + "This keeps the outboard nose-cone fairing as a stationary installed-load body with the intended streamlined envelope while prop-only KT/KQ/eta and shaft torque stay scoped to rotating propeller surfaces.\n"
        )
    envelope_marker = "## 2026-05-31 - Current Branch Intended Nose Envelope Status Guard"
    if envelope_marker not in workflow:
        workflow += (
            "\n"
            + envelope_marker
            + "\n\n"
            + "The current-branch status wrapper now requires `radiusProfileMatchesIntendedEnvelope` from the current saved `.fdb` before any domain/ACT-ready routing can unlock downstream gates. "
            + "This keeps the smooth outboard nose-cone fairing tied to the intended profile envelope rather than accepting any visually smooth hub cap.\n"
        )
    mesh_marker = "## 2026-05-31 - Current Branch Status Mesh Routing"
    if mesh_marker not in workflow:
        workflow += (
            "\n"
            + mesh_marker
            + "\n\n"
            + "The current-branch status route now recognizes the installed SAT scope proof, P1-P13 readback, no-solve DP replay, and mesh/Fluent preflight gate. "
            + "When those are green it routes the next action to Fluent Meshing for the fixed stationary nose-cone baseline, while keeping MRF, DOE, and RSO blocked until mesh wall labels, mesh quality, convergence, separated reporting, and validation pass.\n"
        )
    prop_wall_marker = "## 2026-05-31 - Current Branch Prop Wall Label Routing"
    if prop_wall_marker not in workflow:
        workflow += (
            "\n"
            + prop_wall_marker
            + "\n\n"
            + "The current-branch status route now recognizes `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS`. "
            + "That state keeps Fluent MRF convergence, DOE, and RSO blocked until the prepared fluid-domain mesh provides clean propeller blade/hub wall reporting instead of rotating-domain fallback fragments.\n"
        )
    WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": output["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
