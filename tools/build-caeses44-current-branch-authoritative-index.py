import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_AUTHORITATIVE_INDEX_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"

SOURCE_PROJECT_FALLBACK = r"C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
STALE_BASE_PROJECT = r"C:\caeses\propeller.fdb"
POSTGEARCASE_COMMAND = (
    r"C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
)
WAIT_FOR_SAVE_COMMAND = (
    r"C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
)


AUTHORITATIVE_ARTIFACTS = [
    (
        "current_branch_status",
        "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json",
        "Current source timestamp/process gate and next-action router.",
    ),
    (
        "manual_operator_card",
        "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json",
        "Manual CAESES card for the smooth stationary gearcase/nose-cone object.",
    ),
    (
        "nosecone_gui_runbook",
        "CAESES44_CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_20260531.json",
        "GUI runbook for opening only the active branch and preserving the current 15x23p prop setup.",
    ),
    (
        "gearcase_exposure_checklist",
        "CAESES44_CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_20260531.json",
        "Checklist for exposing |02_solid|gearcase_final and gearcase_wall separately from the rotating prop.",
    ),
    (
        "nosecone_geometry_spec",
        "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json",
        "Shape contract for smooth nose radius, hub-face coverage, and center-bore closure.",
    ),
    (
        "postgearcase_pipeline",
        "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json",
        "Guarded post-save pipeline that must run before ACT, meshing, or solver release.",
    ),
    (
        "act_refresh_gate",
        "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.json",
        "Installed ACT extension refresh gate after current-source geometry proof.",
    ),
    (
        "act_fallback_decision_gate",
        "CAESES44_CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_20260531.json",
        "Decision gate for installed ACT primary path versus custom ACT fallback.",
    ),
    (
        "postgearcase_act_continuation",
        "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json",
        "No-solve Workbench continuation once geometry and source freshness gates pass.",
    ),
    (
        "postgearcase_act_nosolve_dp_table",
        "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json",
        "Design-point parameter-table readback plan before any solver run.",
    ),
    (
        "act_nosolve_operator_card",
        "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.json",
        "Operator card for refreshing Workbench parameters without solving.",
    ),
    (
        "mesh_fluent_preflight_gate",
        "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json",
        "Mesh/Fluent preflight gate, including core-count policy and load accounting checks.",
    ),
    (
        "first_cfd_operator_card",
        "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json",
        "First CFD run card, blocked until current geometry, ACT, mesh, and MRF gates pass.",
    ),
]


SUPERSEDED_ARTIFACTS = [
    (
        "old_smooth_nosecone_gui_runbook",
        "CAESES44_USER_TIP015_SMOOTH_NOSECONE_GUI_RUNBOOK_20260530.md",
        "Historical sample-path runbook; do not use to open or edit this current branch.",
    ),
    (
        "old_gearcase_final_exposure_checklist",
        "CAESES44_USER_TIP015_GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_20260530.md",
        "Historical checklist that can point operators back to the stale base file.",
    ),
    (
        "old_gearcase_operator_steps",
        "CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.md",
        "Historical operator sequence superseded by the current-branch operator card.",
    ),
    (
        "old_native_gearcase_feature_scaffold",
        "CAESES44_USER_TIP015_NATIVE_GEARCASE_FEATURE_SCAFFOLD_20260530.md",
        "Historical scaffold notes; use only as evidence for feature intent.",
    ),
    (
        "old_gearcase_postsave_autogate",
        "CAESES44_USER_TIP015_GEARCASE_POSTSAVE_AUTOGATE_20260531.md",
        "Historical post-save gate superseded by current-branch status and pipeline gates.",
    ),
]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "key", "status", "path", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def artifact_row(kind, key, filename, note):
    path = PLANS / filename
    data = read_json(path) if path.suffix.lower() == ".json" else {}
    return {
        "rowType": kind,
        "key": key,
        "status": data.get("status", "historical_only" if kind == "superseded_artifact" else "missing"),
        "path": str(path),
        "note": note,
    }


def main():
    status = read_json(STATUS)
    source_project = status.get("sourceProject") or SOURCE_PROJECT_FALLBACK
    current_branch_status = status.get("status") or "CURRENT_BRANCH_STATUS_UNKNOWN"
    next_gate = status.get("nextGate") or "manual_caeses_save"
    next_command = status.get("nextCommand") or POSTGEARCASE_COMMAND
    recommended_wait_command = status.get("waitForSaveCommand") or WAIT_FOR_SAVE_COMMAND
    direct_postsave_command = status.get("directPostSaveCommand") or POSTGEARCASE_COMMAND
    required_object = status.get("requiredObjectPath") or "|02_solid|gearcase_final"
    required_wall = status.get("requiredWallName") or "gearcase_wall"

    artifact_rows = [
        artifact_row("authoritative_artifact", key, filename, note)
        for key, filename, note in AUTHORITATIVE_ARTIFACTS
    ]
    superseded_rows = [
        artifact_row("superseded_artifact", key, filename, note)
        for key, filename, note in SUPERSEDED_ARTIFACTS
    ]

    policy_rows = [
        {
            "rowType": "policy",
            "key": "open_current_branch_only",
            "status": "required",
            "path": source_project,
            "note": f"Open and save only this active CAESES .fdb for the current branch; never use {STALE_BASE_PROJECT} for this handoff.",
        },
        {
            "rowType": "policy",
            "key": "smooth_stationary_outboard_nose",
            "status": "required",
            "path": required_object,
            "note": f"Create/expose a smooth stationary outboard gearcase/nose-cone body as {required_object} with wall identity {required_wall}.",
        },
        {
            "rowType": "policy",
            "key": "separate_load_accounting",
            "status": "required",
            "path": required_wall,
            "note": "Exclude gearcase_wall from prop-only KT/KQ/eta and shaft torque; report installed gearcase loads separately.",
        },
        {
            "rowType": "policy",
            "key": "installed_act_primary",
            "status": "required",
            "path": "Workbench installed CAESES ACT extension",
            "note": "Use the installed ACT extension first; custom ACT remains fallback only after current-source post-save gates fail the primary path.",
        },
        {
            "rowType": "policy",
            "key": "solver_release_block",
            "status": "blocked",
            "path": next_command,
            "note": "No mesh, Fluent, DOE, RSO, or solver release until current-source geometry, domain, ACT, mesh, MRF, and reporting gates pass.",
        },
        {
            "rowType": "operator_command",
            "key": "recommended_wait_for_save",
            "status": "ready_after_caeses_edit_starts",
            "path": recommended_wait_command,
            "note": "Polls for the current .fdb to be saved/closed, then runs the post-save wrapper and records shape/load-accounting evidence in its own summary.",
        },
        {
            "rowType": "operator_command",
            "key": "direct_postsave_probe",
            "status": "ready_after_caeses_save_close",
            "path": direct_postsave_command,
            "note": "Use when the current .fdb is already saved newer than the blocked probe and CAESES is closed.",
        },
        {
            "rowType": "policy",
            "key": "no_gui_or_solver_launched",
            "status": "observed",
            "path": "",
            "note": "This index is a local documentation/gate artifact only; it does not launch CAESES, Workbench, Fluent, or the CFD PC.",
        },
    ]

    rows = [
        {
            "rowType": "status",
            "key": "current_branch_authoritative_index",
            "status": "CURRENT_BRANCH_AUTHORITATIVE_INDEX_READY_WAITING_FOR_MANUAL_SAVE",
            "path": str(OUT_STEM.with_suffix(".md")),
            "note": "Single routing index for current-branch CAESES-to-ANSYS artifacts.",
        },
        {
            "rowType": "status",
            "key": "source_project",
            "status": current_branch_status,
            "path": source_project,
            "note": "Active source evidence is still not fresh until the manual CAESES save occurs.",
        },
        {
            "rowType": "status",
            "key": "stale_base_project",
            "status": "historical_only",
            "path": STALE_BASE_PROJECT,
            "note": "Do not open for this branch.",
        },
        {
            "rowType": "next_gate",
            "key": next_gate,
            "status": "waiting",
            "path": next_command,
            "note": "Run only after the current CAESES file is saved newer than the blocked probe and CAESES is closed.",
        },
    ] + artifact_rows + superseded_rows + policy_rows

    report = {
        "status": "CURRENT_BRANCH_AUTHORITATIVE_INDEX_READY_WAITING_FOR_MANUAL_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": STALE_BASE_PROJECT,
        "currentBranchStatus": current_branch_status,
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "sourceChangedSinceBlockedProbe": status.get("sourceChangedSinceBlockedProbe"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "modelFidelityClass": status.get("modelFidelityClass", "axisymmetric_outboard_nose_cap"),
        "nextGate": next_gate,
        "nextCommand": next_command,
        "recommendedWaitForSaveCommand": recommended_wait_command,
        "directPostsaveProbeCommand": direct_postsave_command,
        "waitHelperGeometryEvidencePropagation": True,
        "readyForAct": False,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "geometryReadyForAct": False,
        "authoritativeArtifacts": artifact_rows,
        "supersededArtifacts": superseded_rows,
        "policies": policy_rows,
        "rows": rows,
        "industryDecision": (
            "The current branch should emulate the outboard gearcase with a smooth stationary nose-cone/bullet body, "
            "not by changing the rotating prop hub into a load-reporting surface. Industry-standard CFD load accounting "
            "keeps prop-only KT/KQ/eta and shaft torque on rotating prop walls, while gearcase_wall is a separate installed-body report."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Authoritative Index - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Active Source",
        "",
        f"- Open/save only: `{source_project}`",
        f"- Historical only, do not open for this branch: `{STALE_BASE_PROJECT}`",
        f"- Current branch status: `{current_branch_status}`",
        f"- Current source evidence fresh: `{report['currentSourceEvidenceFresh']}`",
        f"- Next gate: `{next_gate}`",
        "",
        "## Recommended Commands",
        "",
        "Use the wait helper while the manual CAESES edit/save is in progress:",
        "",
        "```powershell",
        recommended_wait_command,
        "```",
        "",
        "Use the direct post-save wrapper only when the `.fdb` has already been saved newer than the blocked probe and CAESES is closed:",
        "",
        "```powershell",
        direct_postsave_command,
        "```",
        "",
        "The wait helper preserves the post-save wrapper's next gate plus shape/profile-envelope and separated `gearcase_wall` evidence in its own JSON/CSV summary.",
        "",
        "## Geometry Target",
        "",
        f"- Smooth stationary outboard nose/gearcase object: `{required_object}`",
        f"- Stationary wall identity: `{required_wall}`",
        "- Rotating propeller object remains `|02_solid|final`.",
        "- The smooth nose cone covers the flat hub face and center bore, but stays separate from prop-only thrust and torque reports.",
        "",
        "## Authoritative Current-Branch Artifacts",
        "",
        "| Key | Status | Path | Purpose |",
        "|---|---|---|---|",
    ]
    for row in artifact_rows:
        note = row["note"].replace("|", "\\|")
        lines.append(f"| `{row['key']}` | `{row['status']}` | `{row['path']}` | {note} |")

    lines += [
        "",
        "## Superseded Historical Artifacts",
        "",
        "These files are evidence only for this branch; do not use them as operator instructions when they point at the stale base project.",
        "",
        "| Key | Status | Path | Note |",
        "|---|---|---|---|",
    ]
    for row in superseded_rows:
        note = row["note"].replace("|", "\\|")
        lines.append(f"| `{row['key']}` | `{row['status']}` | `{row['path']}` | {note} |")

    lines += [
        "",
        "## Current Policy",
        "",
    ]
    for row in policy_rows:
        lines.append(f"- `{row['key']}`: `{row['status']}` - {row['note']}")

    lines += [
        "",
        "## Next Command",
        "",
        "```powershell",
        next_command,
        "```",
        "",
        "## Industry-Standard Sanity Check",
        "",
        report["industryDecision"],
        "",
        "## 2026-05-31 - Current Branch Authoritative Index",
        "",
        "This index is the current routing source for the CAESES 4.4 outboard-style propeller branch until the manual save refreshes source evidence.",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch Authoritative Index"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + f"The authoritative current-branch index is generated at `{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + f"It binds manual CAESES work to `{source_project}`, quarantines `{STALE_BASE_PROJECT}` and older `CAESES44_USER_TIP015_*` gearcase notes as historical-only, "
                + f"requires `{required_object}` / `{required_wall}`, keeps the installed CAESES ACT extension as the primary ANSYS bridge, "
                + "and blocks mesh/Fluent/DOE/RSO release until current-source geometry/domain/ACT/mesh/MRF/reporting gates pass.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")
        wait_marker = "## 2026-05-31 - Current Branch Authoritative Wait Command"
        if wait_marker not in workflow:
            workflow += (
                "\n"
                + wait_marker
                + "\n\n"
                + f"The authoritative index now lists `{recommended_wait_command}` as the preferred operator command while the CAESES manual edit/save is in progress, "
                + f"and `{direct_postsave_command}` as the direct post-save probe only after the `.fdb` is already saved and CAESES is closed. "
                + "The wait helper carries post-save geometry evidence into its own summary, so shape/profile-envelope and separated `gearcase_wall` proof stay visible at the first handoff point.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
