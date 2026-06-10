import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

PIPELINE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
ACT_REFRESH = PLANS / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.json"
FIRST_CFD = PLANS / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.json"
READBACK_RUN = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530.json"
DP_TABLE_RUN = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530.json"
POSTGEARCASE_DP_TABLE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json"
STATUS_LATEST = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
SCRIPT = ROOT / "tools" / "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1"
FSC = ROOT / "tools" / "caeses44-current-branch-postgearcase-act-export.fsc"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "command", "nextAction", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    pipeline = read_json(PIPELINE)
    act_refresh = read_json(ACT_REFRESH)
    first_cfd = read_json(FIRST_CFD)
    readback_run = read_json(READBACK_RUN)
    dp_table_run = read_json(DP_TABLE_RUN)
    postgearcase_dp_table = read_json(POSTGEARCASE_DP_TABLE)
    current_status = read_json(STATUS_LATEST)

    source_project = pipeline.get("sourceProject", "")
    timestamp = pipeline.get("sourceProjectLastWriteUtcAtProbe", "")
    validated_bridge = readback_run.get("validatedWorkbenchBridge", "")
    validated_readback = readback_run.get("validatedReadbackProject", "")
    validated_dp = dp_table_run.get("validatedWorkbenchTableProject", "")
    local_fsc = str(FSC)
    installed_geometry_name = "installed_propeller_final.sat"
    remote_fsc = (
        "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001"
        "\\caeses44-current-branch-postgearcase-act-export.fsc"
    )
    run_id = "caeses44_current_branch_postgearcase_act_20260531_001"
    continuation_command = f"{SCRIPT} -RunId {run_id} -PassThru"
    bridge_command = (
        f"{SCRIPT} -RunId {run_id} -RunBridgeRefresh -PassThru"
    )
    readback_command = (
        f"{SCRIPT} -RunId {run_id} -RunReadback -PassThru"
    )
    dp_command = (
        f"{SCRIPT} -RunId {run_id} -RunDpTable -PassThru"
    )
    model_fidelity = first_cfd.get("modelFidelity") or {}
    model_fidelity_class = model_fidelity.get(
        "class", pipeline.get("shapeGateModelFidelityRequired", "axisymmetric_outboard_nose_cap")
    )
    current_source_fresh = current_status.get("currentSourceEvidenceFresh") is True
    shape_evidence_pass = current_status.get("shapeEvidencePass") is True
    smooth_profile_pass = current_status.get("shapeSmoothNoseRadiusProfile") is True
    intended_envelope_pass = current_status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
    gearcase_load_accounting_pass = current_status.get("gearcaseSeparatedForLoadAccounting") is True
    geometry_gate_ready = (
        current_status.get("status") == "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION"
        and current_source_fresh
        and current_status.get("geometryReadyForAct") is True
        and current_status.get("shapeAcceptanceEvidenceAvailable") is True
        and shape_evidence_pass
        and smooth_profile_pass
        and intended_envelope_pass
        and gearcase_load_accounting_pass
    )
    gate_row_status = "pass" if geometry_gate_ready else "required_before_act_refresh"
    source_row_status = "pass" if current_source_fresh else "required_before_act_refresh"
    shape_row_status = "pass" if shape_evidence_pass else "required_before_act_refresh"
    smooth_row_status = "pass" if smooth_profile_pass else "required_before_act_refresh"
    envelope_row_status = "pass" if intended_envelope_pass else "required_before_act_refresh"
    accounting_row_status = "pass" if gearcase_load_accounting_pass else "required_before_act_refresh"

    rows = [
        {
            "rowType": "geometry_gate",
            "name": "postgearcase_domain_gate",
            "status": gate_row_status,
            "evidence": "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION + GEARCASE_HANDOFF_DOMAIN_GATE_PASS + axisymmetric_outboard_nose_cap fidelity evidence",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Run this before any Workbench ACT refresh.",
            "note": "Prevents stale, prop-only, or mismatched installed geometry from entering downstream mesh/solver gates.",
        },
        {
            "rowType": "geometry_gate",
            "name": "source_project_match",
            "status": gate_row_status,
            "evidence": source_project,
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Accept only geometry summaries generated from the same current .fdb source path.",
            "note": "Prevents an older ready summary from a copied or stale branch from unlocking Workbench ACT.",
        },
        {
            "rowType": "geometry_gate",
            "name": "source_timestamp_newer_than_blocked_probe",
            "status": gate_row_status,
            "evidence": timestamp,
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Require the geometry gate fdb timestamp to be newer than the blocked-probe timestamp before ACT refresh.",
            "note": "The manual CAESES save must be visible in the post-save autogate summary.",
        },
        {
            "rowType": "geometry_gate",
            "name": "model_fidelity",
            "status": gate_row_status,
            "evidence": model_fidelity_class,
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Accept only the axisymmetric outboard nose-cap branch for this first CFD continuation.",
            "note": "Full lower-unit/skeg, exhaust-flow, and shaft-leakage branches need their own future gates.",
        },
        {
            "rowType": "geometry_gate",
            "name": "current_source_evidence",
            "status": source_row_status,
            "evidence": f"currentSourceEvidenceFresh={current_source_fresh}",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Reject ACT refresh unless the post-save geometry proof came from the current saved .fdb.",
            "note": "This mirrors the live current-branch status gate.",
        },
        {
            "rowType": "shape_gate",
            "name": "smooth_nose_radius_profile",
            "status": smooth_row_status,
            "evidence": f"smoothNoseRadiusProfile={smooth_profile_pass}",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Reject ACT refresh unless the current shape gate proves a smooth, non-lumpy gearcase nose radius profile.",
            "note": "Prevents Workbench from regenerating a blunt or kinked installed fairing.",
        },
        {
            "rowType": "shape_gate",
            "name": "intended_nose_profile_envelope",
            "status": envelope_row_status,
            "evidence": f"radiusProfileMatchesIntendedEnvelope={intended_envelope_pass}",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Reject ACT refresh unless the exported gearcase nose matches the intended smooth outboard nose-cone envelope.",
            "note": "Prevents Workbench from regenerating a visually smooth but off-profile hub fairing.",
        },
        {
            "rowType": "shape_gate",
            "name": "hub_face_and_center_bore_coverage",
            "status": shape_row_status,
            "evidence": f"shapeEvidencePass={shape_evidence_pass}",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Reject ACT refresh unless the gearcase covers the flat hub face and center bore.",
            "note": "Prevents a water-bypass branch from becoming the optimization baseline.",
        },
        {
            "rowType": "domain_gate",
            "name": "separated_gearcase_load_accounting",
            "status": accounting_row_status,
            "evidence": f"gearcaseSeparatedForLoadAccounting={gearcase_load_accounting_pass}",
            "command": pipeline.get("postShapeDomainWrapperCommand", ""),
            "nextAction": "Reject ACT refresh unless gearcase_wall is separated from prop-only coefficient and shaft-torque surfaces.",
            "note": "Keeps stationary gearcase loads out of prop-only KT/KQ/eta and shaft torque.",
        },
        {
            "rowType": "act_contract",
            "name": "postgearcase_fsc",
            "status": "ready_to_deploy" if geometry_gate_ready else "ready_to_deploy_after_geometry_gate",
            "evidence": local_fsc,
            "command": f"copy local FSC to {remote_fsc}",
            "nextAction": "Deploy beside the current CAESES branch after gearcase_final is accepted.",
            "note": "Exports installed_propeller_final.sat from the combined scope, plus propeller/gearcase SAT and STEP diagnostics.",
        },
        {
            "rowType": "act_gate",
            "name": "installed_extension_refresh",
            "status": "ready_for_bridge_refresh" if geometry_gate_ready else "blocked_until_geometry_gate_pass",
            "evidence": validated_bridge,
            "command": bridge_command,
            "nextAction": "Refresh a copied Workbench project using the installed CAESES extension.",
            "note": "Set the ACT geometry_name to installed_propeller_final.sat. Custom ACT remains fallback only.",
        },
        {
            "rowType": "readback_gate",
            "name": "no_solve_readback",
            "status": "ready_after_bridge_refresh" if geometry_gate_ready else "blocked_until_bridge_refresh_pass",
            "evidence": validated_readback,
            "command": readback_command,
            "nextAction": "Read Workbench parameters and regenerate geometry without mesh/solver.",
            "note": "Uses the post-gearcase P1-P13 expected map and aborts if P11-P13 are missing.",
        },
        {
            "rowType": "dp_gate",
            "name": "no_solve_dp_table",
            "status": "ready_after_readback" if geometry_gate_ready else "blocked_until_readback_pass",
            "evidence": validated_dp,
            "command": dp_command,
            "nextAction": "Replay the no-solve DP table on a copied project only after readback passes.",
            "note": "Uses the post-gearcase P1-P13 table; still no Fluent, DesignXplorer, optiSLang, or RSO.",
        },
    ]

    output = {
        "status": (
            "CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_READY_NO_SOLVE"
            if geometry_gate_ready
            else "CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_READY_BLOCKED_BY_GEOMETRY_GATE"
        ),
        "date": "2026-05-31",
        "sourceProject": source_project,
        "sourceProjectLastWriteUtcAtProbe": timestamp,
        "geometryGateRequiresSourceProject": source_project,
        "geometryGateRequiresFdbNewerThanUtc": timestamp,
        "pipeline": str(PIPELINE),
        "actRefreshGate": str(ACT_REFRESH),
        "firstCfdContract": str(FIRST_CFD),
        "modelFidelityClass": model_fidelity_class,
        "notFullLowerUnit": bool(model_fidelity.get("notFullLowerUnit", True)),
        "geometryGateRequiresModelFidelity": "axisymmetric_outboard_nose_cap",
        "continuationScript": str(SCRIPT),
        "postGearcaseActFsc": local_fsc,
        "postGearcaseActFscRemotePath": remote_fsc,
        "installedActGeometryName": installed_geometry_name,
        "requiredInstalledActExport": "|02_solid|ansys_installed_export.exportSat(\"installed_propeller_final.sat\")",
        "postGearcaseNoSolveDpTable": str(POSTGEARCASE_DP_TABLE),
        "currentBranchStatus": str(STATUS_LATEST),
        "currentSourceEvidenceFresh": current_source_fresh,
        "shapeEvidencePass": shape_evidence_pass,
        "shapeSmoothNoseRadiusProfile": smooth_profile_pass,
        "shapeRadiusProfileMatchesIntendedEnvelope": intended_envelope_pass,
        "gearcaseSeparatedForLoadAccounting": gearcase_load_accounting_pass,
        "postGearcaseNoSolveDpRowCount": postgearcase_dp_table.get("rowCount"),
        "postGearcaseNoSolveDpStatus": postgearcase_dp_table.get("status", ""),
        "postGearcaseReadbackExpectedMap": str(POSTGEARCASE_DP_TABLE),
        "postGearcaseReadbackExpectedParameterCount": len(postgearcase_dp_table.get("workbenchParameterMap", [])),
        "validatedPreGearcaseBridge": validated_bridge,
        "validatedPreGearcaseReadbackProject": validated_readback,
        "validatedPreGearcaseDpProject": validated_dp,
        "installedActPreferred": act_refresh.get("installedActPreferred") is True,
        "customActFallbackOnly": str(act_refresh.get("customActDevelopmentStatus", "")).startswith("hold_"),
        "allowedToRunWorkbenchNow": geometry_gate_ready,
        "readyForMesh": False,
        "readyForSolverDoeRso": False,
        "noSolveOnly": True,
        "continuationCommand": continuation_command,
        "bridgeRefreshCommand": bridge_command,
        "readbackCommand": readback_command,
        "dpTableCommand": dp_command,
        "rows": rows,
        "industryDecision": (
            "The installed CAESES Workbench extension remains the preferred bridge after the gearcase edit, "
            "because it already passed copied-project no-solve readback and DP regeneration. The new gate simply "
            "prevents that bridge from being refreshed until a dedicated stationary gearcase_final/domain proof, current-source evidence, smoothNoseRadiusProfile, separated gearcase_wall load accounting, and axisymmetric_outboard_nose_cap fidelity evidence exist; "
            "the intended profile-envelope gate also blocks visually smooth but off-profile nose cones; "
            "custom ACT/App Builder work stays a fallback, not the default path."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Post-Gearcase ACT Continuation - 2026-05-31",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Source",
        "",
        f"`{source_project}`",
        "",
        "## Gate",
        "",
        "Do not refresh Workbench ACT until the current-branch geometry/domain gate reports `POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION` and `GEARCASE_HANDOFF_DOMAIN_GATE_PASS`.",
        "",
        f"The geometry/domain summary must also report the same source project, `{source_project}`, and an `.fdb` timestamp newer than `{timestamp}`.",
        "",
        f"Required model fidelity: `{model_fidelity_class}`. This first continuation is not a full lower-unit/skeg, exhaust-flow, or shaft-leakage branch.",
        "",
        "Additional ACT blockers inherited from current status:",
        "",
        f"- Current-source evidence fresh: `{current_source_fresh}`",
        f"- Shape evidence pass: `{shape_evidence_pass}`",
        f"- Smooth nose radius profile: `{smooth_profile_pass}`",
        f"- Intended nose profile envelope: `{intended_envelope_pass}`",
        f"- Separated gearcase load accounting: `{gearcase_load_accounting_pass}`",
        "",
        "## Post-Gearcase DP Table",
        "",
        f"- Table: `{POSTGEARCASE_DP_TABLE}`",
        f"- Rows: `{postgearcase_dp_table.get('rowCount', '')}`",
        "- Scope: no-solve Workbench/CAESES ACT regeneration for `P1-P13`, including the three gearcase parameters.",
        f"- ACT geometry target: `{installed_geometry_name}` from `|02_solid|ansys_installed_export`.",
        "",
        "## Readback Expected Map",
        "",
        f"- Map: `{POSTGEARCASE_DP_TABLE}`",
        f"- Expected parameters: `{len(postgearcase_dp_table.get('workbenchParameterMap', []))}`",
        "- The readback wrapper must pass this map to `invoke-caeses44-act-nosolve-readback.ps1` so Workbench proves `P11-P13` before any design-point replay.",
        "",
        "## Short Command",
        "",
        "```powershell",
        continuation_command,
        "```",
        "",
        "## No-Solve Continuation Steps",
        "",
        "| Row | Name | Status | Command |",
        "|---|---|---|---|",
    ]
    for row in rows:
        command = str(row.get("command", "")).replace("|", "\\|")
        lines.append(
            f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{command}` |"
        )
    lines += [
        "",
        "## Industry-Standard Sanity Check",
        "",
        output["industryDecision"],
        "",
        "This keeps the geometry generator, Workbench bridge, and CFD solver/optimizer separated by proof gates: geometry/domain first, no-solve ANSYS parameter mechanics second, mesh/MRF validation third, DOE/RSO last.",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Current Branch Post-Gearcase ACT Continuation"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "The post-gearcase Workbench bridge path is now staged in "
            + f"`{OUT_STEM.with_suffix('.md')}`, `.json`, and `.csv`, with the no-solve wrapper "
            + f"`{SCRIPT}` and FSC contract `{FSC}`. It keeps the installed CAESES ACT extension as preferred, "
            + "blocks Workbench refresh until the gearcase geometry/domain gate passes with current-source evidence, smoothNoseRadiusProfile, intended profile-envelope match, center-bore/hub-face coverage, separated gearcase_wall load accounting, and keeps Fluent/DesignXplorer/optiSLang/RSO blocked until no-solve readback and DP replay pass.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")
    envelope_marker = "## 2026-05-31 - Post-Gearcase ACT Intended Envelope Guard"
    if envelope_marker not in workflow:
        workflow += (
            "\n"
            + envelope_marker
            + "\n\n"
            + "The post-gearcase ACT continuation gate now requires `radiusProfileMatchesIntendedEnvelope` in addition to `smoothNoseRadiusProfile`, center-bore/hub-face coverage, current-source evidence, and separated `gearcase_wall` load-accounting. "
            + "This intended profile-envelope guard blocks Workbench refresh when the hub fairing is smooth but does not match the intended outboard-style nose-cone envelope.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": output["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
