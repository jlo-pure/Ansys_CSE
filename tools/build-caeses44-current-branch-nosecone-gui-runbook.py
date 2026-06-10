import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
MANUAL_CARD = PLANS / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json"
NOSECONE_SPEC = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json"
APPLICATION_AID_MD = PLANS / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530.md"
CREATE_FUNCTION = ROOT / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
WAIT_FOR_SAVE = ROOT / "tools" / "invoke-caeses44-current-branch-wait-for-save.ps1"

STALE_BASE_PROJECT = r"C:\caeses\propeller.fdb"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def main():
    status = read_json(STATUS)
    manual = read_json(MANUAL_CARD)
    spec = read_json(NOSECONE_SPEC)

    source_project = status.get("sourceProject") or manual.get("sourceProject", "")
    required_object = status.get("requiredObjectPath") or manual.get("requiredObjectPath", "|02_solid|gearcase_final")
    required_wall = status.get("requiredWallName") or manual.get("requiredWallName", "gearcase_wall")
    post_save_command = status.get("nextCommand") or manual.get("postSaveCommand", "")
    wait_command = manual.get("waitThenRunCommand") or f"{WAIT_FOR_SAVE} -PollIntervalSec 10 -MaxChecks 90 -PassThru"
    nose_decision = manual.get(
        "noseConeDecision",
        "Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone as a separate stationary gearcase_final body that covers the flat hub face and center bore.",
    )
    visual_acceptance = manual.get("manualVisualAcceptance") or [
        "The root close disk covers the visible center bore.",
        "The smooth nose points upstream and does not merge into |02_solid|final as a rotating prop wall.",
    ]
    prop_params = manual.get("currentPropellerParameters") or {}
    targets = spec.get("targets") or {}

    gui_steps = [
        "Open the active current-branch sourceProject in CAESES 4.4.",
        f"Do not open {STALE_BASE_PROJECT}; it is retained only as a stale sample-path warning.",
        "Keep the existing propeller hub, blade, tip, pitch, rake, and skew geometry unchanged.",
        "Create or reset GEARCASE_NOSE_LENGTH, GEARCASE_TIP_RADIUS, and GEARCASE_BLEND_LENGTH under 00_parameters.",
        "Create a persistent GearcaseNoseConeBrep feature instance under 02_solid.",
        "Expose the final BRep body as exactly |02_solid|gearcase_final.",
        "Assign gearcase_wall identity/color/name to the stationary fairing body.",
        "Verify the root disk covers the center bore and the shoulder covers the flat hub face.",
        "Verify the upstream nose is finite-tip, smooth, and non-lumpy.",
        "Save the same sourceProject, close CAESES, then run the guarded post-save pipeline.",
    ]

    rows = [
        {
            "rowType": "source",
            "name": "active_current_branch_fdb",
            "status": "manual_open",
            "value": source_project,
            "note": "Open this exact file in CAESES for the gearcase nose-cone edit.",
        },
        {
            "rowType": "source_warning",
            "name": STALE_BASE_PROJECT,
            "status": "do_not_open_for_this_branch",
            "value": STALE_BASE_PROJECT,
            "note": "Historical sample path only; do not use it for the current installed outboard branch.",
        },
        {
            "rowType": "geometry_decision",
            "name": "hub_plus_stationary_nose_cone",
            "status": "required",
            "value": nose_decision,
            "note": "The hub remains prop geometry; the new outboard-context fairing is a separate stationary body.",
        },
        {
            "rowType": "identity",
            "name": "production_object",
            "status": "required",
            "value": required_object,
            "note": "Post-save object-path probe must export this dedicated fairing object.",
        },
        {
            "rowType": "identity",
            "name": "stationary_wall",
            "status": "required",
            "value": required_wall,
            "note": "Recovered in ANSYS/Fluent as installed-system load, excluded from prop-only torque/KT/KQ/eta.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_NOSE_LENGTH",
            "status": "create_or_reset",
            "value": str(targets.get("noseLengthMm", 142.875)),
            "note": "Upstream outboard bullet length in mm.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_TIP_RADIUS",
            "status": "create_or_reset",
            "value": str(targets.get("tipRadiusMm", 5.0)),
            "note": "Finite nose tip radius in mm.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BLEND_LENGTH",
            "status": "create_or_reset",
            "value": str(targets.get("blendLengthMm", 7.5)),
            "note": "Hub/fairing transition length in mm.",
        },
        {
            "rowType": "acceptance",
            "name": "flat_face_and_bore_coverage",
            "status": "manual_check_then_shape_gate",
            "value": f"hubBoreProbeRadiusMm={spec.get('hubBoreProbeRadiusMm', manual.get('hubBoreProbeRadiusMm', ''))}; rootCoverageRadiusMm={manual.get('rootCoverageRadiusMm', '')}",
            "note": "Reject exposed center bore or flat hub-face bypass before ACT, mesh, Fluent, DOE, or RSO.",
        },
        {
            "rowType": "acceptance",
            "name": "smooth_radius_profile",
            "status": "manual_check_then_shape_gate",
            "value": "smoothNoseRadiusProfile required",
            "note": "Shape gate must reject a lumpy, reverse-growing, or abrupt-kink profile.",
        },
        {
            "rowType": "post_save",
            "name": "wait_then_run",
            "status": "optional",
            "value": wait_command,
            "note": "Can be started before or after the manual edit; waits for a newer closed .fdb.",
        },
        {
            "rowType": "post_save",
            "name": "guarded_pipeline",
            "status": "run_after_save_and_close",
            "value": post_save_command,
            "note": "Runs object-path, shape, domain, ACT, mesh, and solver-release gates only as allowed.",
        },
    ]

    for item in visual_acceptance:
        rows.append(
            {
                "rowType": "visual_acceptance",
                "name": item[:48],
                "status": "required",
                "value": item,
                "note": "Manual CAESES visual check before save; automated shape/domain gates verify after save.",
            }
        )

    report = {
        "status": "CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_READY_WAITING_FOR_MANUAL_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": STALE_BASE_PROJECT,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "noseConeDecision": nose_decision,
        "geometryMaster": "CAESES 4.4",
        "manualOnly": True,
        "scriptedFdbMutation": False,
        "createFunctionSource": str(CREATE_FUNCTION),
        "applicationAidMarkdown": str(APPLICATION_AID_MD),
        "postSaveCommand": post_save_command,
        "waitThenRunCommand": wait_command,
        "currentPropellerParameters": prop_params,
        "targets": targets,
        "guiSteps": gui_steps,
        "visualAcceptance": visual_acceptance,
        "rows": rows,
        "readyForAct": False,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "industryDecision": (
            "Use CAESES 4.4 as geometry master and add the outboard-context fairing as a native, separately selectable, "
            "stationary gearcase_wall body. Keep prop-only KT/KQ/eta and shaft torque scoped to rotating propeller surfaces."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 Current Branch Nose-Cone GUI Runbook - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Open",
        "",
        f"`{source_project}`",
        "",
        f"Do not open `{STALE_BASE_PROJECT}` for this branch.",
        "",
        "## Decision",
        "",
        nose_decision,
        "",
        "The existing hub remains propeller geometry. The manual CAESES edit adds the missing smooth upstream outboard-style nose/bullet as a separate stationary body.",
        "",
        "## Required Identities",
        "",
        f"- Production object: `{required_object}`",
        f"- Stationary wall identity: `{required_wall}`",
        "- Feature mode: persistent native CAESES BRep, not a transient diagnostic export",
        "",
        "## Target Parameters",
        "",
        "| Name | Value |",
        "|---|---:|",
        f"| `GEARCASE_NOSE_LENGTH` | `{targets.get('noseLengthMm', 142.875)}` |",
        f"| `GEARCASE_TIP_RADIUS` | `{targets.get('tipRadiusMm', 5.0)}` |",
        f"| `GEARCASE_BLEND_LENGTH` | `{targets.get('blendLengthMm', 7.5)}` |",
        "",
        "Preserve current propeller parameters:",
        "",
        "| Name | Value |",
        "|---|---:|",
    ]
    for name, value in prop_params.items():
        md.append(f"| `{name}` | `{value}` |")

    md += [
        "",
        "## GUI Steps",
        "",
    ]
    for index, item in enumerate(gui_steps, start=1):
        md.append(f"{index}. {item}")

    md += [
        "",
        "## Visual Acceptance",
        "",
    ]
    for item in visual_acceptance:
        md.append(f"- {item}")

    md += [
        "",
        "## Post-Save Gate",
        "",
        "After saving and closing CAESES, run:",
        "",
        "```powershell",
        post_save_command,
        "```",
        "",
        "Optional wait-then-run helper:",
        "",
        "```powershell",
        wait_command,
        "```",
        "",
        "## Industry Decision",
        "",
        report["industryDecision"],
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(md), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch Nose-Cone GUI Runbook"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "A current-branch replacement for the older smooth nose-cone GUI runbook was generated at "
                + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + f"It points to the active source `{source_project}`, warns not to open `{STALE_BASE_PROJECT}`, "
                + f"requires `{required_object}` and `{required_wall}`, and keeps Workbench ACT, Meshing, Fluent, DOE, and RSO blocked until the post-save object-path, shape, domain, and reporting gates pass. "
                + "Industry-standard decision: bind manual CAESES geometry editing, ACT refresh, and CFD load accounting to one authoritative geometry master.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))


if __name__ == "__main__":
    main()
