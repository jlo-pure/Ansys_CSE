import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

CURRENT_OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
ACT_READBACK_RUN = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530.json"
ACT_DP_TABLE_RUN = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530.json"
ACT_SCOPE_CONTRACT = PLANS / "CAESES44_USER_TIP015_ACT_SCOPE_EXPORT_CONTRACT_20260530.json"
REGRESSION = PLANS / "OPENPROP_REGRESSION_latest.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "nextAction", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def main():
    operator = read_json(CURRENT_OPERATOR)
    readback = read_json(ACT_READBACK_RUN)
    dp_run = read_json(ACT_DP_TABLE_RUN)
    scope = read_json(ACT_SCOPE_CONTRACT)
    regression = read_json(REGRESSION)

    source_project = operator.get("sourceProject", "")
    post_save_probe = operator.get("postSaveProbeCommand", "")
    post_shape_domain = operator.get("postShapeDomainCommand", "")
    source_timestamp = operator.get("sourceProjectLastWriteUtcAtProbe", "")
    validated_bridge = readback.get("validatedWorkbenchBridge", "")
    validated_readback_project = readback.get("validatedReadbackProject", "")
    dp_table_project = dp_run.get("validatedWorkbenchTableProject", "")

    rows = [
        {
            "rowType": "source",
            "name": "current_branch_fdb",
            "status": "waiting_for_manual_gearcase_save",
            "evidence": source_project,
            "nextAction": "Open/save/close the same CAESES file after creating |02_solid|gearcase_final.",
            "note": f"Guard timestamp is {source_timestamp}.",
        },
        {
            "rowType": "geometry_gate",
            "name": "object_path_probe",
            "status": "blocked_until_source_fdb_changes",
            "evidence": operator.get("latestAutogateHandoffStatus", ""),
            "nextAction": post_save_probe,
            "note": "Must prove a dedicated stationary gearcase_final export before Workbench refresh.",
        },
        {
            "rowType": "geometry_gate",
            "name": "stationary_domain",
            "status": "blocked_until_shape_gate_passes",
            "evidence": "No current gearcase_final shape pass exists.",
            "nextAction": post_shape_domain,
            "note": "Domain and wall-label gates need stable prop and gearcase bodies.",
        },
        {
            "rowType": "shape_gate",
            "name": "intended_profile_envelope",
            "status": "required_before_workbench_refresh",
            "evidence": "radiusProfileMatchesIntendedEnvelope from the current saved gearcase STEP",
            "nextAction": "Reject Workbench refresh unless the smooth nose cone matches the intended smooth nose-cone envelope for the outboard gearcase.",
            "note": "Prevents a smooth-looking but undersized, oversized, or off-profile hub fairing from entering the ACT bridge.",
        },
        {
            "rowType": "geometry_gate",
            "name": "source_project_match",
            "status": "required_before_workbench_refresh",
            "evidence": source_project,
            "nextAction": "Accept only post-gearcase summaries from the same current branch .fdb.",
            "note": "Prevents a stale copied-branch summary from unlocking the installed ACT bridge.",
        },
        {
            "rowType": "geometry_gate",
            "name": "source_timestamp_newer_than_blocked_probe",
            "status": "required_before_workbench_refresh",
            "evidence": source_timestamp,
            "nextAction": "Require the post-gearcase summary to show an .fdb timestamp newer than this guard.",
            "note": "The manual CAESES save must be visible before Workbench ACT refresh.",
        },
        {
            "rowType": "act_gate",
            "name": "installed_extension_preferred",
            "status": "preferred_path",
            "evidence": readback.get("status", ""),
            "nextAction": "Refresh the copied Workbench ACT bridge from the accepted gearcase source after shape/domain gates pass.",
            "note": "The installed CAESES ACT path already passed no-solve readback for TIP_PARAMETER/TIP_SMOOTHING 0.15.",
        },
        {
            "rowType": "act_gate",
            "name": "custom_act_trigger",
            "status": "hold",
            "evidence": scope.get("status", ""),
            "nextAction": "Develop a custom ACT/App Builder bridge only if the installed extension cannot preserve gearcase_wall or current parameter readback after refresh.",
            "note": "Do not replace the installed extension before a post-gearcase refresh proves it is insufficient.",
        },
        {
            "rowType": "readback_gate",
            "name": "post_gearcase_no_solve_readback",
            "status": "required_after_bridge_refresh",
            "evidence": validated_readback_project,
            "nextAction": "Run no-solve Workbench readback on a copied project; abort if parameters or SAT/STEP regeneration do not match.",
            "note": "No meshing, Fluent, DesignXplorer, optiSLang, or RSO in this gate.",
        },
        {
            "rowType": "dp_gate",
            "name": "no_solve_dp_table",
            "status": "allowed_only_after_readback_pass",
            "evidence": dp_table_project,
            "nextAction": "Repeat the no-solve DP table only after the refreshed bridge passes readback with gearcase_final present.",
            "note": "This proves geometry regeneration mechanics before solver DOE.",
        },
        {
            "rowType": "solver_gate",
            "name": "mesh_fluent_rso",
            "status": "blocked",
            "evidence": f"regression={regression.get('status', 'missing')}",
            "nextAction": "Proceed only after object-path, shape, domain, wall-label, mesh/y+, signed-MRF, convergence, separated-reporting, and validation gates pass.",
            "note": "Solver DOE/RSO remains blocked.",
        },
    ]

    output = {
        "status": "CURRENT_BRANCH_ACT_REFRESH_GATE_READY_WAITING_FOR_GEARCASE_FINAL",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "sourceProjectLastWriteUtcAtProbe": source_timestamp,
        "geometryGateRequiresSourceProject": source_project,
        "geometryGateRequiresFdbNewerThanUtc": source_timestamp,
        "currentOperator": str(CURRENT_OPERATOR),
        "postSaveProbeCommand": post_save_probe,
        "postShapeDomainCommand": post_shape_domain,
        "installedActPreferred": True,
        "customActDevelopmentStatus": "hold_until_installed_extension_fails_post_gearcase_refresh",
        "validatedPreGearcaseWorkbenchBridge": validated_bridge,
        "validatedPreGearcaseReadbackProject": validated_readback_project,
        "validatedPreGearcaseNoSolveDpProject": dp_table_project,
        "requiredPostGearcaseGates": [
            "object_path_probe_exports_dedicated_gearcase_final",
            "shape_gate_accepts_stationary_gearcase_solid",
            "shape_gate_matches_intended_smooth_nose_envelope",
            "stationary_domain_recovers_separate_wall_zones",
            "workbench_act_bridge_refresh_from_current_branch",
            "no_solve_parameter_readback_and_geometry_regeneration",
            "no_solve_dp_table_replay",
            "mesh_yplus_signed_mrf_convergence_reporting_validation",
        ],
        "readyForMesh": False,
        "readyForSolverDoeRso": False,
        "industryDecision": (
            "Use the installed CAESES-to-ANSYS ACT extension first because it already proved no-solve "
            "parameter readback and geometry regeneration on copied Workbench projects. After the outboard "
            "gearcase exists, refresh and re-read that bridge before meshing. Build a custom ACT extension "
            "only if the installed extension cannot keep the current CAESES parameters, exported geometry, "
            "and gearcase_wall identity stable."
        ),
        "rows": rows,
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch ACT Refresh Gate - 2026-05-31",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Source",
        "",
        f"`{source_project}`",
        "",
        "## Purpose",
        "",
        output["industryDecision"],
        "",
        "## Required Sequence",
        "",
        "1. Save/close CAESES after creating `|02_solid|gearcase_final` with `gearcase_wall`.",
        "2. Run the current-branch object-path and shape probe.",
        "2a. Confirm the shape probe reports `radiusProfileMatchesIntendedEnvelope` for the intended outboard gearcase nose cone.",
        "3. Run the stationary-domain gate only after shape acceptance passes.",
        "4. Confirm the geometry/domain summary source path matches this current `.fdb` and its save timestamp is newer than the blocked-probe guard.",
        "5. Refresh the copied Workbench ACT bridge from the accepted current branch.",
        "6. Run no-solve parameter readback and SAT/STEP regeneration.",
        "7. Replay the no-solve DP table only after readback passes.",
        "8. Keep mesh, Fluent, DesignXplorer, optiSLang, and RSO blocked until the installed geometry gates pass.",
        "",
        "## Gate Table",
        "",
        "| Gate | Status | Evidence | Next Action |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| `{md_cell(row['name'])}` | `{md_cell(row['status'])}` | `{md_cell(row['evidence'])}` | {md_cell(row['nextAction'])} |"
        )
    lines += [
        "",
        "## Current Commands",
        "",
        "After manual CAESES save/close:",
        "",
        "```powershell",
        post_save_probe,
        "```",
        "",
        "Only after shape pass:",
        "",
        "```powershell",
        post_shape_domain,
        "```",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Current Branch ACT Refresh Gate"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "The current branch now has a Workbench transition gate in "
            + f"`{OUT_STEM.with_suffix('.md')}`, `.json`, and `.csv`. "
            + "It keeps the installed CAESES ACT extension as the preferred path because the existing copied-project no-solve readback and DP-table evidence passed, "
            + "but it blocks any post-gearcase mesh/Fluent/DOE/RSO until the current branch exports a dedicated `|02_solid|gearcase_final`, the shape/domain gates pass, "
            + "the exported gearcase matches the intended smooth nose-cone envelope, and the Workbench bridge is refreshed/read back again with stable `gearcase_wall` identity. "
            + "Custom ACT/App Builder work is held as a fallback only if the installed extension cannot preserve the current parameter map, exported geometry, or wall labels after the gearcase refresh.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": output["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
