import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_GOAL_CURRENT_STATE_20260530"

CURRENT_STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
CURRENT_OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
CURRENT_PIPELINE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
READINESS = PLANS / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530.json"
DOE_MANIFEST = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"
ACT_DP_TABLE_RUN = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530.json"
NOSECONE_SPEC = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json"
FIRST_CFD_OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
REGRESSION = PLANS / "OPENPROP_REGRESSION_latest.json"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"


def read_json(path):
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_csv(path, rows):
    fieldnames = ["rowType", "name", "status", "evidence", "nextAction"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def append_workflow_marker(source_project, status_path):
    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Goal Current State Current Branch Refresh"
    if marker in workflow:
        return
    workflow += (
        "\n"
        + marker
        + "\n\n"
        + "The goal current-state report was refreshed away from the stale base sample path and now treats "
        + f"`{source_project}` as the active CAESES branch. The refreshed report is "
        + f"`{OUT_STEM.with_suffix('.md')}`, `.json`, and `.csv`, and it reads the local status gate "
        + f"`{status_path}` plus the current-branch operator package. The old `C:\\caeses\\propeller.fdb` "
        + "path is retained only as a stale-path warning. Industry-standard decision: keep CAESES 4.4 as "
        + "the geometry master, prove a separate stationary `|02_solid|gearcase_final` / `gearcase_wall` "
        + "object before refreshing the installed ACT bridge, and keep mesh/Fluent/DOE/RSO blocked until "
        + "the object-path, shape, domain, wall-label, mesh/y+, signed-MRF, separated-reporting, and "
        + "validation gates pass.\n"
    )
    WORKFLOW.write_text(workflow, encoding="ascii")


def main():
    current_status = read_json(CURRENT_STATUS)
    operator = read_json(CURRENT_OPERATOR)
    pipeline = read_json(CURRENT_PIPELINE)
    readiness = read_json(READINESS)
    manifest = read_json(DOE_MANIFEST)
    act_table = read_json(ACT_DP_TABLE_RUN)
    nosecone_spec = read_json(NOSECONE_SPEC)
    first_cfd_operator = read_json(FIRST_CFD_OPERATOR)
    regression = read_json(REGRESSION)

    source_project = current_status.get("sourceProject") or operator.get("sourceProject", "")
    stale_base = operator.get("staleBaseProject", "C:\\caeses\\propeller.fdb")
    blocked_time = current_status.get("sourceProjectLastWriteUtcAtBlockedProbe", "")
    latest_time = current_status.get("sourceProjectLastWriteUtcLatestPreflight", "")
    source_changed_since_blocked = bool(latest_time and blocked_time and latest_time > blocked_time)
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
    regression_pass = regression.get("status") == "pass" and int(regression.get("failedCount") or 0) == 0
    act_dp_pass = act_table.get("status") == "ACT_NOSOLVE_DP_TABLE_PASS"
    nosecone_spec_status = nosecone_spec.get("status", "missing")
    first_cfd_operator_status = first_cfd_operator.get("status", "missing")
    hub_bore_repair_blocked = current_status.get("hubBoreRepairBlocked") is True
    report_status = (
        "GOAL_CURRENT_STATE_CURRENT_BRANCH_BLOCKED_HUB_BORE_TOPOLOGY"
        if hub_bore_repair_blocked
        else "GOAL_CURRENT_STATE_CURRENT_BRANCH_WAITING_FOR_GEARCASE_FINAL"
    )

    ready_flags = readiness.get("readyFlags") or {}
    dedicated_object_proven = bool(ready_flags.get("dedicatedObjectProven"))
    shape_ready = bool(ready_flags.get("shapeReadyForDomain"))

    post_save_command = (
        current_status.get("nextCommand")
        or pipeline.get("postSaveWrapperCommand")
        or operator.get("postSaveProbeCommand", "")
    )
    post_domain_command = pipeline.get("postShapeDomainWrapperCommand", "")

    rows = [
        {
            "rowType": "evidence",
            "name": "current_branch_status",
            "status": current_status.get("status", "missing"),
            "evidence": str(CURRENT_STATUS),
            "nextAction": current_status.get("nextAction", ""),
        },
        {
            "rowType": "source",
            "name": "current_branch_fdb",
            "status": (
                "blocked_hub_bore_topology_repair"
                if hub_bore_repair_blocked
                else "waiting_for_saved_gearcase_final"
                if not source_changed_since_blocked
                else "changed_since_blocked_probe"
            ),
            "evidence": source_project,
            "nextAction": (
                "Open/save/close this branch after repairing the exposed hub-bore/internal rotating wall while preserving |02_solid|gearcase_final and gearcase_wall."
                if hub_bore_repair_blocked
                else "Open/save/close this branch after creating |02_solid|gearcase_final with gearcase_wall."
            ),
        },
        {
            "rowType": "source_warning",
            "name": stale_base,
            "status": "do_not_open_for_this_branch",
            "evidence": operator.get("staleOperatorSheet", ""),
            "nextAction": operator.get("stalePathWarning", ""),
        },
        {
            "rowType": "manual_edit",
            "name": "|02_solid|gearcase_final",
            "status": "repair_required_hub_bore_topology" if hub_bore_repair_blocked else "required_not_proven" if not dedicated_object_proven else "proven",
            "evidence": str(CURRENT_OPERATOR),
            "nextAction": post_save_command,
        },
        {
            "rowType": "preflight",
            "name": "current_source_evidence",
            "status": "fresh_current_source" if current_source_evidence["currentSourceEvidenceFresh"] else "not_fresh_current_source",
            "evidence": (
                f"sourceMatchesCurrent={current_source_evidence['latestPostsaveSourceMatchesCurrentBranch']}; "
                f"postsaveLastWriteUtc={current_source_evidence['latestPostsaveFdbLastWriteUtc']}; "
                f"requiredNewerThanUtc={blocked_time}; "
                f"probeActuallyRan={current_source_evidence['postSaveProbeActuallyRan']}"
            ),
            "nextAction": "Do not route domain, ACT, mesh, Fluent, or DOE from stale post-save artifacts.",
        },
        {
            "rowType": "manual_edit",
            "name": "gearcase_wall",
            "status": "required_wall_identity",
            "evidence": operator.get("requiredWallIdentity", ""),
            "nextAction": "Assign the stationary fairing wall identity before export.",
        },
        {
            "rowType": "geometry_spec",
            "name": "smooth_outboard_nose_cone",
            "status": nosecone_spec_status,
            "evidence": str(NOSECONE_SPEC),
            "nextAction": "Use a smooth stationary nose cone/fairing that covers the flat hub face and center bore.",
        },
        {
            "rowType": "shape_proof",
            "name": "smooth_nose_radius_profile",
            "status": "pass" if current_geometry_proof["shapeSmoothNoseRadiusProfile"] else "blocked_until_shape_gate_pass",
            "evidence": (
                f"smoothNoseRadiusProfile={current_geometry_proof['shapeSmoothNoseRadiusProfile']}; "
                f"maxReverseGrowthMm={current_geometry_proof['shapeProfileMaxReverseGrowthMm']}; "
                f"maxAdjacentDropMm={current_geometry_proof['shapeProfileMaxAdjacentDropMm']}"
            ),
            "nextAction": "Require smoothNoseRadiusProfile before ACT, mesh, Fluent, DOE, or RSO release.",
        },
        {
            "rowType": "shape_proof",
            "name": "intended_profile_envelope",
            "status": "pass" if current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"] else "blocked_until_shape_gate_pass",
            "evidence": (
                f"radiusProfileMatchesIntendedEnvelope={current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}; "
                f"maxAbsErrorMm={current_geometry_proof['shapeProfileEnvelopeMaxAbsErrorMm']}; "
                f"targetMaxErrorMm={current_geometry_proof['shapeProfileMaxEnvelopeErrorMm']}"
            ),
            "nextAction": "Require radiusProfileMatchesIntendedEnvelope before ACT, mesh, Fluent, DOE, or RSO release.",
        },
        {
            "rowType": "domain_proof",
            "name": "separated_gearcase_load_accounting",
            "status": "pass" if current_geometry_proof["gearcaseSeparatedForLoadAccounting"] else "blocked_until_domain_gate_pass",
            "evidence": f"gearcaseSeparatedForLoadAccounting={current_geometry_proof['gearcaseSeparatedForLoadAccounting']}",
            "nextAction": "Keep gearcase_wall outside prop-only KT/KQ/eta and shaft-torque surfaces.",
        },
        {
            "rowType": "gate",
            "name": "shape_acceptance",
            "status": "blocked_until_dedicated_export" if not shape_ready else "ready_for_domain",
            "evidence": str(READINESS),
            "nextAction": "Run shape gate after object-path probe exports the dedicated gearcase STEP/SAT.",
        },
        {
            "rowType": "gate",
            "name": "act_no_solve_dp_table",
            "status": "pass" if act_dp_pass else "not_passed",
            "evidence": str(ACT_DP_TABLE_RUN),
            "nextAction": "Keep solver DOE blocked; this only proves geometry parameter regeneration.",
        },
        {
            "rowType": "gate",
            "name": "solver_doe_rso",
            "status": "blocked",
            "evidence": str(DOE_MANIFEST),
            "nextAction": "Require gearcase object, domain, wall labels, mesh/y+, signed-MRF convergence, separated reports, and validation.",
        },
        {
            "rowType": "first_cfd",
            "name": "first_installed_mrf_operator_card",
            "status": first_cfd_operator_status,
            "evidence": str(FIRST_CFD_OPERATOR),
            "nextAction": "Run the first CFD card only after geometry, ACT no-solve, mesh preflight, and reporting gates pass.",
        },
        {
            "rowType": "validation",
            "name": "regression",
            "status": "pass" if regression_pass else "fail_or_missing",
            "evidence": str(REGRESSION),
            "nextAction": "Keep this green after any runner or gate change.",
        },
    ]

    report = {
        "status": report_status,
        "date": "2026-05-31",
        "currentBranchStatus": str(CURRENT_STATUS),
        "currentOperator": str(CURRENT_OPERATOR),
        "currentPipeline": str(CURRENT_PIPELINE),
        "noseconeGeometrySpec": str(NOSECONE_SPEC),
        "firstCfdOperatorCard": str(FIRST_CFD_OPERATOR),
        "sourceProject": source_project,
        "staleBaseProject": stale_base,
        "stalePathWarning": operator.get("stalePathWarning", ""),
        "sourceProjectLastWriteUtcAtBlockedProbe": blocked_time,
        "sourceProjectLastWriteUtcLatestPreflight": latest_time,
        "sourceChangedSinceBlockedProbe": source_changed_since_blocked,
        "latestPostsaveSourceProject": current_source_evidence["latestPostsaveSourceProject"],
        "latestPostsaveFdbLastWriteUtc": current_source_evidence["latestPostsaveFdbLastWriteUtc"],
        "latestPostsaveSourceMatchesCurrentBranch": current_source_evidence["latestPostsaveSourceMatchesCurrentBranch"],
        "latestPostsaveTimestampNewerThanBlockedProbe": current_source_evidence["latestPostsaveTimestampNewerThanBlockedProbe"],
        "postSaveProbeActuallyRan": current_source_evidence["postSaveProbeActuallyRan"],
        "currentSourceEvidenceFresh": current_source_evidence["currentSourceEvidenceFresh"],
        "currentGeometryProof": current_geometry_proof,
        "shapeEvidencePass": current_geometry_proof["shapeEvidencePass"],
        "shapeSmoothNoseRadiusProfile": current_geometry_proof["shapeSmoothNoseRadiusProfile"],
        "shapeRadiusProfileMatchesIntendedEnvelope": current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"],
        "gearcaseSeparatedForLoadAccounting": current_geometry_proof["gearcaseSeparatedForLoadAccounting"],
        "caesesProcessCount": current_status.get("caesesProcessCount"),
        "pidExists": current_status.get("pidExists"),
        "latestGeometryStatus": current_status.get("latestGeometryStatus", ""),
        "latestHandoffStatus": current_status.get("latestHandoffStatus", ""),
        "nextGate": current_status.get("nextGate", ""),
        "nextCommand": post_save_command,
        "nextDomainCommand": post_domain_command,
        "requiredManualEdit": {
            "preferredObjectPath": operator.get("preferredObjectPath", "|02_solid|gearcase_final"),
            "acceptedFallbackObjectPaths": operator.get("acceptedFallbackObjectPaths", []),
            "rejectedObjectPaths": operator.get("rejectedProductionObjectPaths", []),
            "requiredWallIdentity": operator.get("requiredWallIdentity", "gearcase_wall"),
            "operatorStepsPath": str(OUT_STEM.with_suffix(".md")),
            "currentBranchOperatorPath": str(CURRENT_OPERATOR),
            "createFunctionSource": operator.get("createFunctionSource", ""),
            "currentPropellerParameters": operator.get("currentPropellerParameters", {}),
            "noseConeDecision": operator.get("noseConeDecision", ""),
        },
        "installedReadinessStatus": readiness.get("status", ""),
        "installedDoeManifestStatus": manifest.get("status", ""),
        "noseconeGeometrySpecStatus": nosecone_spec_status,
        "firstCfdOperatorCardStatus": first_cfd_operator_status,
        "modelFidelityClass": nosecone_spec.get("modelFidelity", {}).get("class", current_status.get("modelFidelityClass", "")),
        "noseconeTargets": nosecone_spec.get("targets", {}),
        "firstCfdOperatingPoint": first_cfd_operator.get("operatingPoint", {}),
        "firstCfdCpuRule": first_cfd_operator.get("cpuRule", {}),
        "actNoSolveDpTablePass": act_dp_pass,
        "regressionPass": regression_pass,
        "readyForMesh": bool(current_status.get("readyForMesh")),
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": (
            "Use CAESES 4.4 as geometry master. The smooth outboard nose cone must be a dedicated "
            "stationary gearcase_wall object, preferably |02_solid|gearcase_final, and must stay out "
            "of rotating shaft torque and propeller-only KT/KQ/eta reports. Treat the first installed "
            "branch as an axisymmetric outboard nose-cap approximation, not a full lower-unit/skeg/exhaust "
            "model. Refresh the installed ANSYS-to-CAESES ACT bridge only after that object and the "
            "separated wall/domain identity are proven."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 TIP0.15 Goal Current State - Current Branch Refresh",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Current Source State",
        "",
        f"- Active source: `{source_project}`",
        f"- Do not open for this branch: `{stale_base}`",
        f"- Last blocked-probe UTC: `{blocked_time}`",
        f"- Latest preflight UTC: `{latest_time}`",
        f"- Source changed since blocked probe: `{source_changed_since_blocked}`",
        f"- Latest post-save source matches current branch: `{current_source_evidence['latestPostsaveSourceMatchesCurrentBranch']}`",
        f"- Latest post-save timestamp newer than blocked probe: `{current_source_evidence['latestPostsaveTimestampNewerThanBlockedProbe']}`",
        f"- Post-save probe actually ran: `{current_source_evidence['postSaveProbeActuallyRan']}`",
        f"- Current-source evidence fresh: `{current_source_evidence['currentSourceEvidenceFresh']}`",
        f"- Shape evidence pass: `{current_geometry_proof['shapeEvidencePass']}`",
        f"- Smooth nose radius profile: `{current_geometry_proof['shapeSmoothNoseRadiusProfile']}`",
        f"- Intended profile envelope match: `{current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}`",
        f"- Gearcase separated for load accounting: `{current_geometry_proof['gearcaseSeparatedForLoadAccounting']}`",
        f"- CAESES process count: `{current_status.get('caesesProcessCount')}`",
        f"- PID exists: `{current_status.get('pidExists')}`",
        f"- Geometry status: `{current_status.get('latestGeometryStatus', '')}`",
        f"- Handoff status: `{current_status.get('latestHandoffStatus', '')}`",
        "",
        "## Required Manual Edit",
        "",
        f"- Preferred object path: `{operator.get('preferredObjectPath', '|02_solid|gearcase_final')}`",
        f"- Accepted fallback object paths: `{', '.join(operator.get('acceptedFallbackObjectPaths') or [])}`",
        f"- Rejected production objects: `{', '.join(operator.get('rejectedProductionObjectPaths') or [])}`",
        f"- Required wall identity: `{operator.get('requiredWallIdentity', 'gearcase_wall')}`",
        f"- Current branch operator sheet: `{CURRENT_OPERATOR}`",
        f"- Create-function scaffold: `{operator.get('createFunctionSource', '')}`",
        f"- Nose-cone decision: `{operator.get('noseConeDecision', '')}`",
        "",
        "## Nose-Cone Geometry Spec",
        "",
        f"- Status: `{nosecone_spec_status}`",
        f"- Spec: `{NOSECONE_SPEC}`",
        f"- Model fidelity: `{nosecone_spec.get('modelFidelity', {}).get('class', '')}`",
        f"- Required object: `{nosecone_spec.get('requiredObjectPath', '|02_solid|gearcase_final')}`",
        f"- Required wall: `{nosecone_spec.get('requiredWallName', 'gearcase_wall')}`",
        f"- Bore policy: `{nosecone_spec.get('firstCfdBorePolicy', {}).get('status', '')}`",
        f"- Nose length target: `{nosecone_spec.get('targets', {}).get('noseLengthMm', '')}` mm",
        f"- Nose tip radius target: `{nosecone_spec.get('targets', {}).get('tipRadiusMm', '')}` mm",
        f"- Max radius-profile reverse growth: `{nosecone_spec.get('targets', {}).get('maxProfileReverseGrowthMm', '')}` mm",
        f"- Max adjacent radius-profile drop: `{nosecone_spec.get('targets', {}).get('maxProfileAdjacentDropMm', '')}` mm",
        "",
        "## First CFD Operator Card",
        "",
        f"- Status: `{first_cfd_operator_status}`",
        f"- Card: `{FIRST_CFD_OPERATOR}`",
        f"- Operating point: `{first_cfd_operator.get('operatingPoint', {}).get('name', '')}`",
        f"- Prop rpm: `{first_cfd_operator.get('operatingPoint', {}).get('propRpm', '')}`",
        f"- Advance speed: `{first_cfd_operator.get('operatingPoint', {}).get('advanceSpeedMph', '')}` mph",
        f"- CPU rule: `{first_cfd_operator.get('cpuRule', {}).get('formula', '')}`",
        "",
        "Current branch prop parameters to preserve:",
        "",
        "| Parameter | Value |",
        "|---|---:|",
    ]
    for name, value in (operator.get("currentPropellerParameters") or {}).items():
        md.append(f"| `{name}` | `{value}` |")
    md.extend(
        [
            "",
            "## Next Commands",
            "",
            "After CAESES is saved and closed with the hub-bore/internal wall repaired and `|02_solid|gearcase_final` preserved:",
            "",
            "```powershell",
            post_save_command,
            "```",
            "",
            "Only after the shape gate passes:",
            "",
            "```powershell",
            post_domain_command,
            "```",
            "",
            "## Gate Summary",
            "",
            "| Row | Name | Status |",
            "|---|---|---|",
        ]
    )
    for row in rows:
        md.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` |")
    md.extend(
        [
            "",
            "## Industry Decision",
            "",
            report["industryDecision"],
            "",
            "Solver DOE/RSO remains blocked until geometry, object-path export, shape, stationary-domain, wall-label, mesh/y+, signed-MRF convergence, separated-reporting, and reference validation gates all pass.",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")
    append_workflow_marker(source_project, CURRENT_STATUS)
    print(json.dumps({"status": report["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))


if __name__ == "__main__":
    main()
