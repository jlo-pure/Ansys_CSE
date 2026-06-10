import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
REPAIR_OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json"
HUB_BORE_CHECKLIST = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md"
APPLICATION_AID = PLANS / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530.json"
APPLICATION_AID_MD = PLANS / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530.md"
CREATE_FUNCTION = ROOT / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
AID_FSC = ROOT / "tools" / "caeses44-gearcase-preedit-application-aid.fsc"
WAIT_FOR_SAVE = ROOT / "tools" / "invoke-caeses44-current-branch-wait-for-save.ps1"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def table_escape(value):
    return str(value).replace("|", "\\|")


def main():
    status = read_json(STATUS)
    operator = read_json(OPERATOR)
    repair = read_json(REPAIR_OPERATOR)
    aid = read_json(APPLICATION_AID)
    prop_params = operator.get("currentPropellerParameters") or {}
    geometry = aid.get("geometryContract") or {}
    repair_targets = repair.get("targetDimensionsMm") or {}
    surface_169 = repair.get("surface169UnclassifiedWall") or {}
    scaffold = operator.get("featureScaffoldAudit") or aid.get("featureScaffoldAudit") or {}
    visual_acceptance = geometry.get("manualVisualAcceptance") or []

    source_project = status.get("sourceProject") or operator.get("sourceProject")
    required_object = status.get("requiredObjectPath") or operator.get("requiredObjectPath") or aid.get("requiredObjectPath")
    required_wall = status.get("requiredWallName") or operator.get("requiredWallName") or aid.get("requiredWallName")
    nose_cone_decision = operator.get(
        "noseConeDecision",
        "Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone as a separate stationary gearcase_final body that covers the flat hub face and center bore.",
    )
    post_save_command = status.get("directPostSaveCommand") or operator.get("postSaveWrapperCommand")
    wait_then_run_command = f"{WAIT_FOR_SAVE} -PollIntervalSec 10 -MaxChecks 90 -PassThru"
    hub_bore_probe = status.get("hubBoreProbeRadiusMm") or geometry.get("hubBoreProbeRadiusMm")
    root_coverage = geometry.get("rootCoverageRadiusMm")

    rows = [
        {
            "rowType": "open",
            "name": "source_project",
            "status": "manual_open",
            "value": source_project,
            "note": "Open this exact CAESES file. Do not edit the stale C:\\caeses\\propeller.fdb sample for this branch.",
        },
        {
            "rowType": "create",
            "name": "production_object",
            "status": "required",
            "value": required_object,
            "note": "Persistent GearcaseNoseConeBrep instance under 02_solid.",
        },
        {
            "rowType": "create",
            "name": "stationary_wall_identity",
            "status": "required",
            "value": required_wall,
            "note": "Named wall identity for separated installed-load reporting in ANSYS/Fluent.",
        },
        {
            "rowType": "geometry_decision",
            "name": "hub_plus_stationary_nose_cone",
            "status": "required",
            "value": nose_cone_decision,
            "note": "Do not remodel the hub as a full lower unit; add a smooth upstream stationary nose/bullet and keep load accounting separate.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_NOSE_LENGTH",
            "status": "create_or_reset",
            "value": "142.875",
            "note": "Global CAESES parameter for future installed-branch DOE.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_TIP_RADIUS",
            "status": "create_or_reset",
            "value": "5.0",
            "note": "Finite nose tip radius to avoid a singular point.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BLEND_LENGTH",
            "status": "create_or_reset",
            "value": "7.5",
            "note": "Hub/fairing transition length.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BORE_PLUG_RADIUS",
            "status": "create_or_reset",
            "value": str(repair_targets.get("hubBorePlugRadiusMm", hub_bore_probe or 25.7175)),
            "note": "Bind feature argument hubBoreRadius to this value; closes the central bore that produced surface _169.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BORE_AFT_Z",
            "status": "create_or_reset",
            "value": str(repair_targets.get("boreAftZMm", 50.8)),
            "note": "Bind feature argument boreAftZ to this value or the native aft hub-face expression.",
        },
        {
            "rowType": "acceptance",
            "name": "flat_hub_face_and_bore",
            "status": "manual_visual_check_then_shape_gate",
            "value": f"hubBoreProbeRadiusMm={hub_bore_probe}; rootCoverageRadiusMm={root_coverage}",
            "note": "Root disk covers center bore; hub-radius shoulder covers flat hub face.",
        },
        {
            "rowType": "acceptance",
            "name": "smooth_outboard_nose_profile",
            "status": "manual_visual_check_then_shape_gate",
            "value": "; ".join(visual_acceptance),
            "note": "Nose points upstream, has a finite tip, stays smooth at the hub shoulder, and remains separate from |02_solid|final.",
        },
        {
            "rowType": "acceptance",
            "name": "separated_reporting",
            "status": "required",
            "value": "gearcase_wall excluded from prop-only KT/KQ/eta and shaft torque",
            "note": "Installed-system load is reported separately from rotating prop loads.",
        },
        {
            "rowType": "reference",
            "name": "create_function_scaffold",
            "status": scaffold.get("status", ""),
            "value": str(CREATE_FUNCTION),
            "note": "Paste into the CAESES Feature Definition create function.",
        },
        {
            "rowType": "reference",
            "name": "copy_paste_aid",
            "status": aid.get("status", ""),
            "value": str(APPLICATION_AID_MD),
            "note": "Use one block at a time; the FSC aid remains commented/inert if run whole.",
        },
        {
            "rowType": "post_save",
            "name": "guarded_pipeline",
            "status": "run_after_save_and_close",
            "value": post_save_command,
            "note": "Runs object-path, shape, and later gates only when source evidence is fresh.",
        },
        {
            "rowType": "post_save",
            "name": "wait_then_run_guarded_pipeline",
            "status": "optional_run_before_or_after_save",
            "value": wait_then_run_command,
            "note": "Polls the CAESES file timestamp/process/PID state and then invokes the guarded pipeline once the saved file is newer and closed.",
        },
    ]

    manual_checklist = [
        "Open the exact source project above in CAESES 4.4.",
        "Create or reset GEARCASE_NOSE_LENGTH, GEARCASE_TIP_RADIUS, GEARCASE_BLEND_LENGTH, GEARCASE_BORE_PLUG_RADIUS, and GEARCASE_BORE_AFT_Z.",
        "Create GearcaseNoseConeBrep as a persistent feature instance, not a transient Execute Definition result.",
        f"Expose the BRep as exactly {required_object}.",
        f"Apply {required_wall} to the stationary fairing body.",
        "Visually confirm the root disk covers the flat hub face and the bore plug closes the central hole through the hub.",
        "Save the same source project, close CAESES, then run the guarded post-save command.",
    ]

    report = {
        "status": "CURRENT_BRANCH_MANUAL_OPERATOR_CARD_READY_WAITING_FOR_CAESES_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "noseConeDecision": nose_cone_decision,
        "postSaveCommand": post_save_command,
        "waitThenRunCommand": wait_then_run_command,
        "createFunctionSource": str(CREATE_FUNCTION),
        "applicationAidMarkdown": str(APPLICATION_AID_MD),
        "applicationAidFsc": str(AID_FSC),
        "hubBoreChecklist": str(HUB_BORE_CHECKLIST),
        "hubBoreRepairOperator": str(REPAIR_OPERATOR),
        "surface169UnclassifiedWall": surface_169,
        "hubBoreProbeRadiusMm": hub_bore_probe,
        "rootCoverageRadiusMm": root_coverage,
        "manualVisualAcceptance": visual_acceptance,
        "currentPropellerParameters": prop_params,
        "featureScaffoldAudit": scaffold,
        "manualChecklist": manual_checklist,
        "rows": rows,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "industryDecision": (
            "The manual CAESES edit creates a separate stationary outboard nose-cone fairing. "
            "It is not a rotating hub cap and not a complete lower-unit/skeg model. "
            "Prop-only KT/KQ/eta and shaft torque stay scoped to rotating propeller walls; gearcase_wall loads are installed-system reports."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 Current Branch Manual Operator Card - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Open",
        "",
        f"`{source_project}`",
        "",
        "Do not use `C:\\caeses\\propeller.fdb` for this branch.",
        "",
        "## Required Result",
        "",
        f"- Object path: `{required_object}`",
        f"- Wall identity: `{required_wall}`",
        "- Feature mode: persistent `GearcaseNoseConeBrep` instance",
        "- Reporting: stationary installed gearcase load, separate from prop-only thrust/torque",
        "",
        "## Hub Nose-Cone Decision",
        "",
        nose_cone_decision,
        "",
        "This means the existing prop hub stays part of the propeller branch. The missing outboard-context geometry is the smooth upstream nose/bullet that covers the flat hub face and center bore while remaining selectable as a stationary `gearcase_wall` body.",
        "",
        "## Parameters",
        "",
        "| Name | Value |",
        "|---|---:|",
        "| `GEARCASE_NOSE_LENGTH` | `142.875` |",
        "| `GEARCASE_TIP_RADIUS` | `5.0` |",
        "| `GEARCASE_BLEND_LENGTH` | `7.5` |",
        f"| `GEARCASE_BORE_PLUG_RADIUS` | `{repair_targets.get('hubBorePlugRadiusMm', hub_bore_probe or 25.7175)}` |",
        f"| `GEARCASE_BORE_AFT_Z` | `{repair_targets.get('boreAftZMm', 50.8)}` |",
        "",
        "Current topology blocker:",
        "",
        f"- Large unclassified rotating wall: `{surface_169.get('name', '')}`",
        f"- Wall area: `{surface_169.get('areaM2', '')}` m2",
        f"- Fraction of coefficient wall area: `{surface_169.get('areaFractionOfCoeff', '')}`",
        "",
        "Current prop baseline to preserve:",
        "",
        "| Name | Value |",
        "|---|---:|",
    ]
    for name, value in prop_params.items():
        md.append(f"| `{name}` | `{value}` |")

    md += [
        "",
        "## Manual Checklist",
        "",
    ]
    for index, item in enumerate(manual_checklist, start=1):
        md.append(f"{index}. {item}")

    md += [
        "",
        "## Acceptance Gates",
        "",
        "| Gate | Requirement |",
        "|---|---|",
        f"| Flat hub face / bore | Shape gate probes center-bore closure at `{hub_bore_probe} mm` and root coverage at `{root_coverage} mm`. |",
        "| Object path | Post-save object-path probe must find the dedicated stationary `gearcase_final`, not `hub` or `final`. |",
        "| Wall label | ANSYS/Fluent wall selection must preserve `gearcase_wall`. |",
        "| Smooth nose profile | Shape gate must prove a finite-tip, non-lumpy, upstream fairing profile with no exposed flat hub face or bore bypass. |",
        "| Downstream release | ACT, mesh, Fluent, DOE, and RSO stay blocked until fresh current-source geometry/domain evidence passes. |",
        "",
        "## Visual Acceptance",
        "",
    ]
    for item in visual_acceptance:
        md.append(f"- {item}")

    md += [
        "",
        "## Reference Files",
        "",
        f"- Create-function scaffold: `{CREATE_FUNCTION}`",
        f"- Hub-bore GUI checklist: `{HUB_BORE_CHECKLIST}`",
        f"- Hub-bore repair operator: `{REPAIR_OPERATOR}`",
        f"- Copy/paste aid: `{APPLICATION_AID_MD}`",
        f"- Inert commented FSC aid: `{AID_FSC}`",
        "",
        "## Optional Wait-Then-Run Command",
        "",
        "This can be started while you are doing the CAESES edit. It waits for the source `.fdb` to become newer than the last blocked probe, waits for CAESES/PID to close, then runs the guarded post-save pipeline.",
        "",
        "```powershell",
        wait_then_run_command,
        "```",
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
        marker = "## 2026-05-31 - Current Branch Manual Operator Card"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "A one-page generated manual CAESES operator card was added at "
                + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + "It is generated from the current status/operator/application-aid artifacts and lists the exact source `.fdb`, "
                + f"`{required_object}`, `{required_wall}`, gearcase parameter baselines, visual acceptance checks, and the guarded post-save command. "
                + f"It also surfaces the existing wait-then-run helper `{WAIT_FOR_SAVE}`, which polls for a newer closed `.fdb` before invoking the guarded pipeline. "
                + "Industry-standard decision: keep this as a stationary installed nose-cone fairing with separated gearcase loads, not a rotating hub cap or full lower-unit model.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))


if __name__ == "__main__":
    main()
