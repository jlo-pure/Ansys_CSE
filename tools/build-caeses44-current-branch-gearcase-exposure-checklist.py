import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
MANUAL_CARD = PLANS / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json"
NOSECONE_SPEC = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json"
GUI_RUNBOOK = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_20260531.json"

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
    gui = read_json(GUI_RUNBOOK)

    source_project = status.get("sourceProject") or manual.get("sourceProject") or gui.get("sourceProject", "")
    required_object = status.get("requiredObjectPath") or manual.get("requiredObjectPath", "|02_solid|gearcase_final")
    required_wall = status.get("requiredWallName") or manual.get("requiredWallName", "gearcase_wall")
    post_save_command = status.get("nextCommand") or manual.get("postSaveCommand", "")
    wait_command = manual.get("waitThenRunCommand") or gui.get("waitThenRunCommand", "")
    prop_params = manual.get("currentPropellerParameters") or gui.get("currentPropellerParameters") or {}
    targets = spec.get("targets") or gui.get("targets") or {}

    minimal_exposure_path = [
        "Open the active current-branch sourceProject in CAESES 4.4.",
        "If the smooth fairing already exists, select that body instead of rebuilding it.",
        "Confirm the selected body is not |02_solid|hub and not |02_solid|final.",
        "Expose, reference, or copy the final fairing output so it resolves as |02_solid|gearcase_final.",
        "Set the final fairing custom name/color/identity intended for gearcase_wall recovery.",
        "Confirm |02_solid|final remains the rotating propeller only.",
        "Save the same active sourceProject, close CAESES, then run the guarded post-save pipeline.",
    ]
    readback_commands = [
        "|02_solid|gearcase_final.getTypeName()",
        "|02_solid|gearcase_final.exportStep(\"gearcase_final.step\")",
        "|02_solid|gearcase_final.exportSat(\"gearcase_final.sat\")",
        "|02_solid|final.exportStep(\"propeller_final.step\")",
        "|02_solid|final.exportSat(\"propeller_final.sat\")",
    ]
    rejection_rules = [
        "Do not use |02_solid|hub as the stationary gearcase fairing.",
        "Do not use |02_solid|final as the stationary gearcase fairing.",
        "Do not union gearcase_final into |02_solid|final.",
        "Do not leave the flat hub face or center bore as an accidental open-water bypass.",
        "Do not refresh Workbench ACT, mesh, Fluent, DOE, or RSO until the current-source post-save gates pass.",
    ]
    acceptance_gates = [
        "sourceProject is the active current-branch .fdb and is newer than the blocked probe timestamp",
        "object-path probe exports a non-empty dedicated gearcase_final STEP/SAT",
        "shape gate proves a solid smooth nose profile, hub-face coverage, and center-bore closure",
        "stationary-domain gate and Fluent wall recovery preserve gearcase_wall",
        "gearcase_wall is excluded from prop-only KT/KQ/eta and shaft torque",
    ]

    rows = [
        {
            "rowType": "source",
            "name": "active_current_branch_fdb",
            "status": "manual_open",
            "value": source_project,
            "note": "Open this exact file; it is the authoritative CAESES geometry master for this branch.",
        },
        {
            "rowType": "source_warning",
            "name": STALE_BASE_PROJECT,
            "status": "do_not_open_for_this_branch",
            "value": STALE_BASE_PROJECT,
            "note": "Historical sample path only.",
        },
        {
            "rowType": "identity",
            "name": "production_object",
            "status": "required",
            "value": required_object,
            "note": "Must be separately selectable and exportable.",
        },
        {
            "rowType": "identity",
            "name": "stationary_wall",
            "status": "required",
            "value": required_wall,
            "note": "Must remain separated from rotating propeller torque/coefficient surfaces.",
        },
        {
            "rowType": "geometry",
            "name": "hub_remains_prop_geometry",
            "status": "required",
            "value": "existing hub/blade/tip/pitch/rake/skew unchanged",
            "note": "The new object is only the smooth upstream stationary outboard fairing.",
        },
        {
            "rowType": "target",
            "name": "hub_bore_probe_radius_mm",
            "status": "required",
            "value": spec.get("hubBoreProbeRadiusMm", manual.get("hubBoreProbeRadiusMm", "")),
            "note": "Shape gate uses this root disk probe to reject an exposed center bore.",
        },
        {
            "rowType": "target",
            "name": "root_coverage_radius_mm",
            "status": "required",
            "value": manual.get("rootCoverageRadiusMm", ""),
            "note": "Shape gate uses this to reject an exposed flat hub face.",
        },
        {
            "rowType": "post_save",
            "name": "guarded_pipeline",
            "status": "run_after_save_and_close",
            "value": post_save_command,
            "note": "Must remain blocked until a newer saved .fdb exists and CAESES is closed.",
        },
    ]
    for item in minimal_exposure_path:
        rows.append({"rowType": "minimal_exposure_path", "name": item[:48], "status": "required", "value": item, "note": ""})
    for item in readback_commands:
        rows.append({"rowType": "readback", "name": item.split("(")[0], "status": "required", "value": item, "note": ""})
    for item in rejection_rules:
        rows.append({"rowType": "reject", "name": item[:48], "status": "required", "value": item, "note": ""})
    for item in acceptance_gates:
        rows.append({"rowType": "acceptance_gate", "name": item[:48], "status": "required", "value": item, "note": ""})

    report = {
        "status": "CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_READY_WAITING_FOR_MANUAL_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": STALE_BASE_PROJECT,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "preferredObjectPath": required_object,
        "requiredPropObjectPath": "|02_solid|final",
        "manualGuiEditRequired": True,
        "scriptedFdbMutation": False,
        "minimalExposurePath": minimal_exposure_path,
        "readbackCommands": readback_commands,
        "rejectionRules": rejection_rules,
        "acceptanceGates": acceptance_gates,
        "currentPropellerParameters": prop_params,
        "targets": targets,
        "postSaveCommand": post_save_command,
        "waitThenRunCommand": wait_command,
        "readyForAct": False,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": (
            "For the installed outboard branch, expose the smooth nose cone as a separate stationary gearcase_wall body. "
            "Do not treat a rotating hub cap, the hub scope, or the full propeller final object as the stationary fairing."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 Current Branch Gearcase Exposure Checklist - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Source",
        "",
        f"- Open: `{source_project}`",
        f"- Do not open for this branch: `{STALE_BASE_PROJECT}`",
        "",
        "## Purpose",
        "",
        "This is the focused CAESES 4.4 checklist for exposing the finished smooth outboard nose/bullet as a separate object ANSYS can import and classify.",
        "",
        "## Required Identities",
        "",
        f"- Production object: `{required_object}`",
        f"- Propeller object remains: `|02_solid|final`",
        f"- Stationary wall identity: `{required_wall}`",
        "",
        "## Minimal Exposure Path",
        "",
    ]
    for index, item in enumerate(minimal_exposure_path, start=1):
        md.append(f"{index}. {item}")

    md += [
        "",
        "## Preserve",
        "",
    ]
    for name, value in prop_params.items():
        md.append(f"- `{name}` = `{value}`")

    md += [
        "",
        "## Immediate Readback Commands",
        "",
        "```text",
        *readback_commands,
        "```",
        "",
        "## Reject",
        "",
    ]
    for item in rejection_rules:
        md.append(f"- {item}")

    md += [
        "",
        "## Acceptance Gates",
        "",
    ]
    for item in acceptance_gates:
        md.append(f"- {item}")

    md += [
        "",
        "## Post-Save Command",
        "",
        "```powershell",
        post_save_command,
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
        marker = "## 2026-05-31 - Current Branch Gearcase Exposure Checklist"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "A current-branch replacement for the older `gearcase_final` GUI exposure checklist was generated at "
                + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + f"It binds the exposure task to `{source_project}`, warns against `{STALE_BASE_PROJECT}`, "
                + f"requires `{required_object}` and `{required_wall}`, and rejects `|02_solid|hub` / `|02_solid|final` as stationary fairing substitutes. "
                + "Industry-standard decision: ANSYS/Fluent can only use this branch for installed outboard CFD after a separately named stationary fairing passes object-path, shape, domain, and separated-load gates.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))


if __name__ == "__main__":
    main()
