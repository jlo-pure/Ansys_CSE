import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
WRAPPER = ROOT / "tools" / "invoke-caeses44-current-branch-postgearcase-pipeline.ps1"
WAIT_FOR_SAVE = ROOT / "tools" / "invoke-caeses44-current-branch-wait-for-save.ps1"
STATUS_WRAPPER = ROOT / "tools" / "invoke-caeses44-current-branch-status.ps1"

OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
ACT_REFRESH = PLANS / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.json"
ACT_CONTINUATION = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
MESH_FLUENT_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
FIRST_CFD = PLANS / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.json"
DOE_MANIFEST = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"
REGRESSION = PLANS / "OPENPROP_REGRESSION_latest.json"
STATUS_LATEST = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = [
        "index",
        "phase",
        "name",
        "status",
        "command",
        "passEvidence",
        "stopIf",
        "nextAction",
        "note",
    ]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def main():
    operator = read_json(OPERATOR)
    act_refresh = read_json(ACT_REFRESH)
    act_continuation = read_json(ACT_CONTINUATION)
    first_cfd = read_json(FIRST_CFD)
    manifest = read_json(DOE_MANIFEST)
    regression = read_json(REGRESSION)
    current_status = read_json(STATUS_LATEST)

    source_project = operator.get("sourceProject", "")
    source_timestamp = operator.get("sourceProjectLastWriteUtcAtProbe", "")
    source_changed_since_blocked = current_status.get("sourceChangedSinceBlockedProbe") is True
    caeses_closed_for_probe = current_status.get("caesesClosedForProbe") is True
    current_source_evidence_fresh = current_status.get("currentSourceEvidenceFresh") is True
    shape_evidence_pass = current_status.get("shapeEvidencePass") is True
    shape_smooth_nose_radius_profile = current_status.get("shapeSmoothNoseRadiusProfile") is True
    shape_radius_profile_matches_intended_envelope = (
        current_status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
    )
    gearcase_separated_for_load_accounting = (
        current_status.get("gearcaseSeparatedForLoadAccounting") is True
    )
    allowed_to_run_now = bool(source_changed_since_blocked and caeses_closed_for_probe)
    post_save_probe = operator.get("postSaveProbeCommand", "")
    post_shape_domain = operator.get("postShapeDomainCommand", "")
    wrapper_probe = str(WRAPPER) + " -PassThru"
    wrapper_domain = str(WRAPPER) + " -RunDomainGate -PassThru"
    wait_for_save_command = str(WAIT_FOR_SAVE) + " -PollIntervalSec 10 -MaxChecks 90 -PassThru"
    status_refresh_command = str(STATUS_WRAPPER) + " -PassThru"
    act_continuation_command = act_continuation.get(
        "continuationCommand",
        str(ROOT / "tools" / "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1")
        + " -PassThru",
    )
    act_readback_command = act_continuation.get("readbackCommand", "")
    act_dp_command = act_continuation.get("dpTableCommand", "")
    cpu_rule = first_cfd.get("cpuRule") or {}
    operating_point = first_cfd.get("operatingPoint") or {}
    model_fidelity = first_cfd.get("modelFidelity") or {}
    model_fidelity_class = model_fidelity.get("class", "axisymmetric_outboard_nose_cap")

    steps = [
        {
            "index": 1,
            "phase": "manual_caeses",
            "name": "save_current_branch_gearcase_final",
            "status": "waiting_for_manual_save",
            "command": wait_for_save_command,
            "passEvidence": (
                "sourceChangedSinceBlockedProbe=true and caesesClosedForProbe=true; saved .fdb timestamp newer than "
                + source_timestamp
            ),
            "stopIf": "CAESES is open, propeller.pid exists, or |02_solid|gearcase_final/gearcase_wall is not present.",
            "nextAction": f"Edit and save {source_project}, then close CAESES.",
            "note": "Work in the same current branch file.",
        },
        {
            "index": 2,
            "phase": "geometry_probe",
            "name": "object_path_and_shape_gate",
            "status": "ready_after_manual_save",
            "command": post_save_probe,
            "passEvidence": "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_READY",
            "stopIf": "No dedicated gearcase_final export, shape gate blocked, model fidelity is not axisymmetric_outboard_nose_cap, or object path resolves only to |02_solid|hub or |02_solid|final.",
            "nextAction": "Run the guarded probe after CAESES is saved and closed.",
            "note": "This is the first automated gate after the manual edit.",
            "wrapperCommand": wrapper_probe,
        },
        {
            "index": 3,
            "phase": "domain",
            "name": "stationary_domain_gate",
            "status": "blocked_until_shape_pass",
            "command": post_shape_domain,
            "passEvidence": "GEARCASE_HANDOFF_DOMAIN_GATE_PASS",
            "stopIf": "The installed domain cannot recover separate propeller walls and stationary gearcase_wall.",
            "nextAction": "Run only after the shape gate passes.",
            "note": "The smooth nose cone belongs to the stationary domain.",
            "wrapperCommand": wrapper_domain,
        },
        {
            "index": 4,
            "phase": "workbench_act",
            "name": "refresh_installed_act_bridge",
            "status": "blocked_until_domain_gate_pass",
            "command": act_continuation_command,
            "passEvidence": "Current branch CAESES parameters and exported geometry read back from Workbench.",
            "stopIf": "The installed extension loses gearcase_wall identity, current CAESES parameters, model-fidelity provenance, or geometry regeneration.",
            "nextAction": "Run the post-gearcase ACT continuation after the domain gate passes.",
            "note": act_refresh.get("industryDecision", ""),
        },
        {
            "index": 5,
            "phase": "workbench_act",
            "name": "no_solve_readback_and_dp_replay",
            "status": "blocked_until_act_refresh_pass",
            "command": act_readback_command + " ; " + act_dp_command,
            "passEvidence": "All expected parameters match; baseline SAT/STEP regenerates; no mesh or solver execution.",
            "stopIf": "Any parameter is missing/stale, SAT/STEP does not regenerate, or solver/mesh/RSO starts.",
            "nextAction": "Only after this passes may mesh preparation start.",
            "note": "This preserves ANSYS-native parameter mechanics before solver cost is spent.",
        },
        {
            "index": 6,
            "phase": "mesh",
            "name": "mesh_wall_label_yplus_gate",
            "status": "blocked_until_workbench_readback_pass",
            "command": "Run the current-branch mesh/Fluent preflight gate, then generate installed-domain mesh with prop wall and gearcase_wall labels separated.",
            "passEvidence": "No negative volumes; named walls preserved; y+ and wall-treatment evidence recorded.",
            "stopIf": "Prop walls and gearcase_wall merge, y+ evidence is missing, or boundary-layer/quality gates fail.",
            "nextAction": "Proceed to first signed MRF only after mesh and wall accounting pass.",
            "note": "Do not use mesh-only success as physics validation; PyFluent wrappers require the preflight gate unless an explicit legacy prop-only bypass is used.",
        },
        {
            "index": 7,
            "phase": "fluent_mrf",
            "name": "first_signed_mrf_and_convergence",
            "status": "blocked_until_mesh_gate_pass",
            "command": "Run PyFluent MRF with gearcase wall tokens, prop-only and installed-load reporting, and convergence monitors.",
            "passEvidence": "Flat thrust/torque monitors, acceptable residuals/mass balance, and signed KT/KQ/eta from prop-only walls.",
            "stopIf": "25-iteration startup loads are still changing, eta0 is impossible, mass imbalance drifts, or wall selection is wrong.",
            "nextAction": "Continue the same case to convergence before reading performance.",
            "note": "Use CPU rule from the first CFD contract.",
        },
        {
            "index": 8,
            "phase": "validation",
            "name": "reference_and_doe_release",
            "status": "blocked_until_converged_reporting_pass",
            "command": "Compare against OpenProp/Wageningen-style trends and real operating point sanity checks.",
            "passEvidence": "Converged solution is physically plausible and separated reporting passes.",
            "stopIf": "Reference comparison contradicts the CFD trend or gearcase loads contaminate prop coefficients.",
            "nextAction": "Release only the conservative first-proof DOE variable set.",
            "note": "Solver DOE/RSO remains blocked until this point.",
        },
    ]

    output = {
        "status": "CURRENT_BRANCH_POSTGEARCASE_PIPELINE_READY_WAITING_FOR_MANUAL_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "sourceProjectLastWriteUtcAtProbe": source_timestamp,
        "currentOperator": str(OPERATOR),
        "actRefreshGate": str(ACT_REFRESH),
        "actContinuationGate": str(ACT_CONTINUATION),
        "meshFluentPreflightGate": str(MESH_FLUENT_PREFLIGHT),
        "meshFluentPreflightCommand": str(ROOT / "tools" / "build-caeses44-current-branch-mesh-fluent-preflight-gate.py"),
        "firstCfdContract": str(FIRST_CFD),
        "doeManifest": str(DOE_MANIFEST),
        "currentBranchStatusLatest": str(STATUS_LATEST),
        "currentBranchStatusValue": current_status.get("status", ""),
        "sourceChangedSinceBlockedProbe": source_changed_since_blocked,
        "caesesClosedForProbe": caeses_closed_for_probe,
        "latestProbeStatus": current_status.get("latestProbeStatus", ""),
        "postSaveProbeActuallyRan": current_status.get("postSaveProbeActuallyRan") is True,
        "currentSourceEvidenceFresh": current_source_evidence_fresh,
        "shapeEvidencePass": shape_evidence_pass,
        "shapeSmoothNoseRadiusProfile": shape_smooth_nose_radius_profile,
        "shapeRadiusProfileMatchesIntendedEnvelope": shape_radius_profile_matches_intended_envelope,
        "shapeProfileEnvelopeMaxAbsErrorMm": current_status.get(
            "shapeProfileEnvelopeMaxAbsErrorMm"
        ),
        "shapeProfileMaxEnvelopeErrorMm": current_status.get(
            "shapeProfileMaxEnvelopeErrorMm"
        ),
        "gearcaseSeparatedForLoadAccounting": gearcase_separated_for_load_accounting,
        "currentGeometryEvidence": {
            "shapeEvidencePass": shape_evidence_pass,
            "smoothNoseRadiusProfile": shape_smooth_nose_radius_profile,
            "radiusProfileMatchesIntendedEnvelope": shape_radius_profile_matches_intended_envelope,
            "shapeProfileEnvelopeMaxAbsErrorMm": current_status.get(
                "shapeProfileEnvelopeMaxAbsErrorMm"
            ),
            "shapeProfileMaxEnvelopeErrorMm": current_status.get(
                "shapeProfileMaxEnvelopeErrorMm"
            ),
            "gearcaseSeparatedForLoadAccounting": gearcase_separated_for_load_accounting,
        },
        "latestPostsaveAutogateSummary": current_status.get("latestPostsaveAutogateSummary", ""),
        "preflightGuard": {
            "requiredNewerThanUtc": source_timestamp,
            "latestPreflightUtc": current_status.get("sourceProjectLastWriteUtcLatestPreflight", ""),
            "sourceChangedSinceBlockedProbe": source_changed_since_blocked,
            "caesesClosedForProbe": caeses_closed_for_probe,
            "latestProbeStatus": current_status.get("latestProbeStatus", ""),
            "postSaveProbeActuallyRan": current_status.get("postSaveProbeActuallyRan") is True,
            "currentSourceEvidenceFresh": current_source_evidence_fresh,
            "decision": (
                "run_postsave_wrapper"
                if allowed_to_run_now
                else "wait_for_manual_caeses_save_or_close"
            ),
        },
        "regressionStatus": regression.get("status", ""),
        "allowedToRunNow": allowed_to_run_now,
        "currentBlocker": (
            "Post-save wrapper may run now; source changed and CAESES is closed."
            if allowed_to_run_now
            else "Manual CAESES save of |02_solid|gearcase_final with gearcase_wall is still required."
        ),
        "postSaveWrapperCommand": wrapper_probe,
        "waitForSaveCommand": wait_for_save_command,
        "statusRefreshCommand": status_refresh_command,
        "postSaveProbeCommand": post_save_probe,
        "postShapeDomainWrapperCommand": wrapper_domain,
        "postShapeDomainCommand": post_shape_domain,
        "postDomainActContinuationCommand": act_continuation_command,
        "postGearcaseReadbackCommand": act_readback_command,
        "postGearcaseDpTableCommand": act_dp_command,
        "postGearcaseReadbackExpectedParameterCount": act_continuation.get(
            "postGearcaseReadbackExpectedParameterCount"
        ),
        "modelFidelityClass": model_fidelity_class,
        "notFullLowerUnit": bool(model_fidelity.get("notFullLowerUnit", True)),
        "shapeGateModelFidelityRequired": "axisymmetric_outboard_nose_cap",
        "cpuRule": {
            "formula": cpu_rule.get("formula", "min(12, max(1, floor(element_count / 60000)))"),
            "elementsPerCore": cpu_rule.get("elementsPerCore", 60000),
            "maxCores": cpu_rule.get("maxCores", 12),
            "exampleElementCount": cpu_rule.get("exampleElementCount", 633923),
            "exampleCoreCount": cpu_rule.get("exampleCoreCount", 10),
        },
        "operatingPoint": operating_point,
        "installedActPreferred": act_refresh.get("installedActPreferred") is True,
        "customActFallbackOnly": act_refresh.get("customActDevelopmentStatus", "").startswith("hold_"),
        "firstProofDoeVariables": [
            item.get("name")
            for item in manifest.get("parameters", [])
            if item.get("role") == "design_variable"
        ],
        "readyForWorkbenchRefresh": False,
        "readyForWorkbenchActContinuation": False,
        "readyForMesh": False,
        "readyForFirstMrf": False,
        "readyForDoeRso": False,
        "steps": steps,
        "industryDecision": (
            "The post-gearcase sequence must prove geometry, wall identity, ANSYS parameter readback, "
            "axisymmetric_outboard_nose_cap fidelity, mesh quality, signed MRF convergence, and separated installed-load reporting before any solver DOE/RSO. "
            "This follows the same CAESES geometry-master and ANSYS solver/optimization split already validated by the no-solve ACT gates."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), steps)

    lines = [
        "# CAESES44 Current Branch Post-Gearcase Pipeline - 2026-05-31",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Source",
        "",
        f"`{source_project}`",
        "",
        "## Current Blocker",
        "",
        output["currentBlocker"],
        "",
        "## Current Preflight Evidence",
        "",
        "| Item | Value |",
        "|---|---:|",
        f"| Source changed since blocked probe | `{output['sourceChangedSinceBlockedProbe']}` |",
        f"| CAESES closed for probe | `{output['caesesClosedForProbe']}` |",
        f"| Latest probe status | `{md_cell(output['latestProbeStatus'])}` |",
        f"| Post-save probe actually ran | `{output['postSaveProbeActuallyRan']}` |",
        f"| Shape evidence pass | `{output['shapeEvidencePass']}` |",
        f"| Smooth nose radius profile | `{output['shapeSmoothNoseRadiusProfile']}` |",
        f"| Intended profile envelope match | `{output['shapeRadiusProfileMatchesIntendedEnvelope']}` |",
        f"| Gearcase separated for load accounting | `{output['gearcaseSeparatedForLoadAccounting']}` |",
        f"| Max intended-envelope error | `{output['shapeProfileEnvelopeMaxAbsErrorMm']}` |",
        f"| Intended-envelope error limit | `{output['shapeProfileMaxEnvelopeErrorMm']}` |",
        f"| Latest autogate summary | `{md_cell(output['latestPostsaveAutogateSummary'])}` |",
        f"| Required model fidelity | `{md_cell(output['shapeGateModelFidelityRequired'])}` |",
        f"| Full lower-unit/skeg modeled | `{not output['notFullLowerUnit']}` |",
        "",
        "## Pipeline",
        "",
        "| # | Phase | Gate | Status | Stop If |",
        "|---:|---|---|---|---|",
    ]
    for step in steps:
        lines.append(
            f"| {step['index']} | `{md_cell(step['phase'])}` | `{md_cell(step['name'])}` | `{md_cell(step['status'])}` | {md_cell(step['stopIf'])} |"
        )
    lines += [
        "",
        "## First Automated Commands",
        "",
        "After CAESES is saved and closed:",
        "",
        "Short wrapper:",
        "",
        "```powershell",
        wrapper_probe,
        "```",
        "",
        "Wait-for-save helper:",
        "",
        "```powershell",
        wait_for_save_command,
        "```",
        "",
        "This helper only polls the remote `.fdb` timestamp, CAESES process count, and `.pid` state. It runs the guarded post-save wrapper only after the current branch is newer than the blocked probe and CAESES is closed.",
        "Its summary also preserves the post-save wrapper's next gate plus `shapeEvidencePass`, `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, intended-envelope error, and separated `gearcase_wall` load-accounting evidence.",
        "",
        "Underlying handoff command:",
        "",
        "```powershell",
        post_save_probe,
        "```",
        "",
        "Only after the shape gate passes:",
        "",
        "Short wrapper:",
        "",
        "```powershell",
        wrapper_domain,
        "```",
        "",
        "Underlying handoff command:",
        "",
        "```powershell",
        post_shape_domain,
        "```",
        "",
        "After the domain gate passes, run the no-solve ACT continuation before any mesh work:",
        "",
        "```powershell",
        act_continuation_command,
        "```",
        "",
        "The continuation must prove installed ACT refresh, `P1-P13` readback, and no-solve DP replay.",
        "",
        "Before PyFluent Meshing or MRF:",
        "",
        "```powershell",
        f"python {ROOT / 'tools' / 'build-caeses44-current-branch-mesh-fluent-preflight-gate.py'}",
        "```",
        "",
        "The PyFluent STEP and MRF wrappers read this gate by default. Use `-AllowUngatedLegacyPropRun` only for explicit old prop-only branches, never for this current gearcase branch.",
        "",
        "Status refresh used by the short wrapper after each post-save/domain run:",
        "",
        "```powershell",
        status_refresh_command,
        "```",
        "",
        "The wrapper will not release ACT continuation unless the refreshed `CAESES44_CURRENT_BRANCH_STATUS_LATEST.json` proves current-source evidence is fresh.",
        "",
        "## CPU Rule",
        "",
        f"`{output['cpuRule']['formula']}`; example `{output['cpuRule']['exampleElementCount']}` elements -> `{output['cpuRule']['exampleCoreCount']}` cores.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        output["industryDecision"],
        "",
        "The smooth gearcase is a stationary installed-load body. Prop-only KT/KQ/eta and shaft torque remain scoped to rotating prop walls; full-system axial force may include `gearcase_wall` separately.",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Current Branch Post-Gearcase Pipeline"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "The current branch now has a consolidated post-gearcase sequence in "
            + f"`{OUT_STEM.with_suffix('.md')}`, `.json`, and `.csv`. "
            + "It starts only after the manual CAESES save of `|02_solid|gearcase_final` with `gearcase_wall`, then runs the guarded object-path/shape probe, stationary-domain gate, installed ACT bridge refresh/readback, no-solve DP replay, mesh/wall/y+ gate, signed MRF convergence, installed-load reporting, reference validation, and only then DOE/RSO release. "
            + "The pipeline keeps the installed CAESES ACT extension as the default ANSYS bridge and reserves custom ACT/App Builder work for a proven post-gearcase extension failure.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")
    refresh_marker = "## 2026-05-31 - Current Branch Pipeline Status Refresh Guard"
    if refresh_marker not in workflow:
        workflow += (
            "\n"
            + refresh_marker
            + "\n\n"
            + "The short current-branch post-gearcase wrapper now refreshes "
            + "`C:\\AI_projects\\Ansys_CSE\\plans\\CAESES44_CURRENT_BRANCH_STATUS_LATEST.json` after every post-save or domain run through "
            + f"`{STATUS_WRAPPER}`. "
            + "ACT continuation is released only when that refreshed status proves `currentSourceEvidenceFresh=true` and `geometryReadyForAct=true`. "
            + "Industry-standard decision: the executable path must re-check geometry provenance at the transition from CAESES geometry proof to ANSYS parameter refresh, so stale post-save summaries cannot unlock mesh, Fluent, DOE, or RSO.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")
    evidence_marker = "## 2026-05-31 - Current Branch Pipeline Geometry Evidence Fields"
    if evidence_marker not in workflow:
        workflow += (
            "\n"
            + evidence_marker
            + "\n\n"
            + "The current-branch post-gearcase wrapper and pipeline report now expose the refreshed status proof fields directly: "
            + "`shapeEvidencePass`, `shapeSmoothNoseRadiusProfile`, `shapeRadiusProfileMatchesIntendedEnvelope`, "
            + "`shapeProfileEnvelopeMaxAbsErrorMm`, `shapeProfileMaxEnvelopeErrorMm`, and `gearcaseSeparatedForLoadAccounting`. "
            + "Industry-standard decision: the handoff from CAESES geometry to ANSYS meshing should show the exact fairing-shape and load-accounting blockers, not only a generic geometry blocked state.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")
    wait_evidence_marker = "## 2026-05-31 - Wait-For-Save Geometry Evidence Propagation"
    if wait_evidence_marker not in workflow:
        workflow += (
            "\n"
            + wait_evidence_marker
            + "\n\n"
            + "`invoke-caeses44-current-branch-wait-for-save.ps1` now carries the post-save pipeline result through its own JSON/CSV summary, including next gate/command, "
            + "`shapeEvidencePass`, `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`, intended-envelope error values, and separated `gearcase_wall` load-accounting proof. "
            + "Industry-standard decision: when a manual CAESES save is followed by an unattended probe, the saved evidence must remain traceable in the first summary file the operator reads.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": output["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
