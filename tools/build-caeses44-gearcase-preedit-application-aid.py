import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530"
AID_FSC = ROOT / "tools" / "caeses44-gearcase-preedit-application-aid.fsc"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

PREEDIT_PACKAGE = PLANS / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530.json"
CURRENT_STATE = PLANS / "CAESES44_USER_TIP015_GOAL_CURRENT_STATE_20260530.json"
CREATE_FUNCTION = ROOT / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
OPERATOR_STEPS = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.md"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_csv(path, rows):
    fieldnames = [
        "rowType",
        "name",
        "status",
        "commandOrAction",
        "evidence",
        "note",
    ]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def fenced_block(lines):
    return "\n".join(lines)


def comment_block(lines):
    return [f"// {line}" if line else "//" for line in lines]


def md_cell(text):
    return str(text).replace("|", "\\|")


def main():
    package = read_json(PREEDIT_PACKAGE)
    current = read_json(CURRENT_STATE)
    manual = current.get("requiredManualEdit") or {}
    source_project = package.get("sourceProject", current.get("sourceProject", ""))
    stale_base_project = package.get("staleBaseProject", current.get("staleBaseProject", "C:\\caeses\\propeller.fdb"))
    stale_warning = package.get("stalePathWarning", current.get("stalePathWarning", ""))
    create_source = CREATE_FUNCTION.read_text(encoding="ascii") if CREATE_FUNCTION.exists() else ""
    feature_scaffold_audit = {
        "status": "ROOT_DISK_SHOULDER_SOLID_SCAFFOLD_READY",
        "rootCloseDiskCoversBore": "line root_close" in create_source
        and "revSurface root_cap_surface" in create_source,
        "hubRadiusShoulderCoversFlatFace": "line root_cyl" in create_source
        and "revSurface root_cyl_surface" in create_source,
        "fourPatchBrepSolid": "fbrepsolidfromintersections gearcase_sfi" in create_source
        and ".setSources([root_cap_brep, root_cyl_brep, nose_brep, tip_cap_brep])" in create_source,
        "gearcaseWallColorApplied": ".setColor(wallColor)" in create_source,
        "productionResult": "gearcase_final.setOperations([gearcase_sfi])" in create_source,
    }
    geometry_contract = {
        "modelFidelityClass": "axisymmetric_outboard_nose_cap",
        "hubBoreProbeRadiusMm": 25.7175,
        "rootCoverageRadiusMm": 51.435,
        "requiredObjectPath": "|02_solid|gearcase_final",
        "requiredWallIdentity": "gearcase_wall",
        "manualVisualAcceptance": [
            "The root close disk covers the visible center bore.",
            "The short cylindrical shoulder stays near the 57.15 mm hub radius before the nose spline begins.",
            "The smooth nose points upstream and does not merge into |02_solid|final as a rotating prop wall.",
            "The final BRep is a persistent feature instance, not a transient Execute Definition result.",
            "gearcase_wall color/name is applied to the BRep patches/final body.",
        ],
    }
    required_object_path = geometry_contract["requiredObjectPath"]
    required_wall_identity = geometry_contract["requiredWallIdentity"]

    parameter_create_block = [
        "// Paste these only if the three parameters do not already exist.",
        "// Prefer doing this while the 00_parameters scope is selected in CAESES.",
        "parameter GEARCASE_NOSE_LENGTH(142.875)",
        "parameter GEARCASE_TIP_RADIUS(5.0)",
        "parameter GEARCASE_BLEND_LENGTH(7.5)",
    ]

    parameter_reset_block = [
        "// Paste these when the parameters already exist and should be reset to the baseline.",
        "|00_parameters|GEARCASE_NOSE_LENGTH.setValue(142.875)",
        "|00_parameters|GEARCASE_TIP_RADIUS.setValue(5.0)",
        "|00_parameters|GEARCASE_BLEND_LENGTH.setValue(7.5)",
    ]

    readback_block = [
        "// Paste after the feature instance exists and has been updated.",
        'echo("CODEX_GEARCASE_AID|RADIUS")',
        "|00_parameters|RADIUS.getValue()",
        'echo("CODEX_GEARCASE_AID|RADIUS_HUB_NORMALIZED")',
        "|00_parameters|RADIUS_HUB_NORMALIZED.getValue()",
        'echo("CODEX_GEARCASE_AID|TIP_PARAMETER")',
        "|02_solid|tip|TIP_PARAMETER.getValue()",
        'echo("CODEX_GEARCASE_AID|GEARCASE_NOSE_LENGTH")',
        "|00_parameters|GEARCASE_NOSE_LENGTH.getValue()",
        'echo("CODEX_GEARCASE_AID|GEARCASE_TIP_RADIUS")',
        "|00_parameters|GEARCASE_TIP_RADIUS.getValue()",
        'echo("CODEX_GEARCASE_AID|GEARCASE_BLEND_LENGTH")',
        "|00_parameters|GEARCASE_BLEND_LENGTH.getValue()",
        'echo("CODEX_GEARCASE_AID|gearcase_final_type")',
        "|02_solid|gearcase_final.getTypeName()",
        'echo("CODEX_GEARCASE_AID|gearcase_final_suppliers")',
        "|02_solid|gearcase_final.getSuppliers(true)",
    ]

    export_block = [
        "// Paste only after visual/topology acceptance and successful readback.",
        "// STEP is for direct Fluent/PyFluent gates; SAT is for the Workbench ACT named-selection path.",
        "|02_solid|gearcase_final.exportStep(\"gearcase_final.step\")",
        "|02_solid|gearcase_final.exportSat(\"gearcase_final.sat\")",
    ]

    geometry_contract_block = [
        "// Manual geometry contract; no unsupported CAESES introspection commands are used here.",
        "// Visually confirm these before saving the production branch:",
        "// 1. root_close/root_cap_surface covers the center bore at the upstream hub face.",
        "// 2. root_cyl/root_cyl_surface creates a short 57.15 mm hub-radius shoulder over the flat face.",
        "// 3. gearcase_final remains separate from |02_solid|final and carries gearcase_wall identity.",
        'echo("CODEX_GEARCASE_AID|geometry_contract|axisymmetric_outboard_nose_cap")',
        'echo("CODEX_GEARCASE_AID|geometry_contract|hub_bore_probe_radius_mm=25.7175")',
        'echo("CODEX_GEARCASE_AID|geometry_contract|required_root_coverage_radius_mm=51.435")',
    ]

    aid_fsc_lines = [
        "// CAESES 4.4 gearcase pre-edit application aid",
        "// Manual-use only. This file comments every command so an accidental full-file run is inert.",
        "// Copy the specific uncommented block from the matching Markdown plan, or uncomment one block at a time.",
        f"// Open {source_project.replace(chr(92), '/')} in CAESES, apply one block at a time, save, then close CAESES.",
        f"// Do not open {stale_base_project.replace(chr(92), '/')} for this current branch.",
        f"// Required production object path: {required_object_path}",
        f"// Required stationary wall identity: {required_wall_identity}",
        "",
        "// BLOCK A - missing parameter bootstrap",
        *comment_block(parameter_create_block),
        "",
        "// BLOCK B - existing parameter baseline reset",
        *comment_block(parameter_reset_block),
        "",
        "// BLOCK C - readback after GearcaseNoseConeBrep instance creation",
        *comment_block(readback_block),
        "",
        "// BLOCK D - optional export after accepted readback",
        *comment_block(export_block),
        "",
        "// BLOCK E - manual geometry contract reminders",
        *comment_block(geometry_contract_block),
        "",
        "// Feature Definition create-function source to paste in the CAESES Feature Definition editor:",
        f"// {CREATE_FUNCTION}",
        "// Intended persistent instance path: |02_solid|gearcase_final",
        "// Feature Definition Attributes tab: keep gearcase_final accessible and set gearcase_final as type provider when available.",
        "// Production creation mode: Create Feature persistent instance, not transient Execute Definition.",
    ]
    AID_FSC.write_text("\n".join(aid_fsc_lines) + "\n", encoding="ascii")

    syntax_evidence = [
        {
            "source": "CAESES Help/Features/Basic_Types.html",
            "finding": "parameter c(a+b) proves parameter name(expression) feature-script syntax.",
            "use": "safe missing-parameter bootstrap block, with manual duplicate-name guard",
        },
        {
            "source": "existing ACT/no-solve FSC traces",
            "finding": "Workbench-generated and project templates use |path|PARAM.setValue(value).",
            "use": "baseline-reset block for parameters that already exist",
        },
        {
            "source": "CAESES Help/Features/Creating_a_Feature.html",
            "finding": "persistent Feature Definition instances are the common reusable path.",
            "use": "GearcaseNoseConeBrep remains a persistent object under 02_solid",
        },
        {
            "source": "CAESES Help/Features/Creating_a_Feature.html",
            "finding": "feature attributes can remain accessible outside the feature, and a type provider lets the feature integrate as the result object type.",
            "use": "gearcase_final must stay accessible and should be the type provider for the production object",
        },
        {
            "source": "CAESES Help/Integrations/ANSYS_ACT_App.html",
            "finding": "ACT bridge expects design variables plus exportSat scopes; colors transfer as named selections.",
            "use": "SAT remains the Workbench ACT path; STEP remains the direct Fluent diagnostic path",
        },
    ]
    application_blocks = [
        {
            "name": "missing_parameter_bootstrap",
            "status": "manual_only_duplicate_guard_required",
            "lineCount": len(parameter_create_block),
            "use": "Only when GEARCASE_* parameters do not already exist.",
        },
        {
            "name": "existing_parameter_baseline_reset",
            "status": "ready_after_parameters_exist",
            "lineCount": len(parameter_reset_block),
            "use": "Restore GEARCASE_* parameters to the current accepted baseline.",
        },
        {
            "name": "gearcase_final_readback",
            "status": "ready_after_persistent_feature_instance",
            "lineCount": len(readback_block),
            "use": "Confirm parameter values and the exact |02_solid|gearcase_final object path.",
        },
        {
            "name": "gearcase_final_export",
            "status": "ready_after_visual_topology_acceptance",
            "lineCount": len(export_block),
            "use": "Create STEP and SAT diagnostics from the dedicated gearcase_final body.",
        },
        {
            "name": "geometry_contract_reminder",
            "status": "manual_visual_acceptance_required",
            "lineCount": len(geometry_contract_block),
            "use": "Confirm the outboard nose-cap contract before saving the source project.",
        },
    ]
    manual_checklist = [
        "Open the active source project, not the stale base file.",
        "Create or reset the GEARCASE_* parameters.",
        "Create GearcaseNoseConeBrep as a persistent feature instance.",
        f"Expose the production BRep as exactly {required_object_path}.",
        f"Apply {required_wall_identity} to the stationary fairing body.",
        "Confirm the root disk covers the center bore and the hub-radius shoulder covers the flat face.",
        "Save the same source project and close CAESES before running the guarded post-save probe.",
    ]

    rows = [
        {
            "rowType": "copy_block",
            "name": "missing_parameter_bootstrap",
            "status": "manual_only_duplicate_guard_required",
            "commandOrAction": "parameter GEARCASE_NOSE_LENGTH(142.875); parameter GEARCASE_TIP_RADIUS(5.0); parameter GEARCASE_BLEND_LENGTH(7.5)",
            "evidence": "CAESES Help/Features/Basic_Types.html",
            "note": "Use only if the parameters do not already exist.",
        },
        {
            "rowType": "copy_block",
            "name": "existing_parameter_reset",
            "status": "syntax_supported_by_existing_project_fsc",
            "commandOrAction": "|00_parameters|GEARCASE_NOSE_LENGTH.setValue(142.875)",
            "evidence": "tools/caeses44-ansys-act-scope-export-contract.fsc",
            "note": "Use after parameters exist to restore the baseline.",
        },
        {
            "rowType": "copy_block",
            "name": "gearcase_readback",
            "status": "ready_after_manual_feature_instance",
            "commandOrAction": "|02_solid|gearcase_final.getTypeName()",
            "evidence": "Batch mode custom command syntax and existing object-path probes",
            "note": "Confirms values and object path before saving/probing.",
        },
        {
            "rowType": "copy_block",
            "name": "gearcase_exports",
            "status": "ready_after_visual_topology_acceptance",
            "commandOrAction": "exportStep plus exportSat for gearcase_final",
            "evidence": "CAESES Help/Integrations/ANSYS_ACT_App.html and Batch_Mode/Introduction.html",
            "note": "Do not export hub/final as the stationary fairing.",
        },
        {
            "rowType": "copy_block",
            "name": "geometry_contract_reminder",
            "status": "manual_visual_acceptance_required",
            "commandOrAction": "echo geometry_contract hub_bore_probe_radius_mm=25.7175",
            "evidence": str(CREATE_FUNCTION),
            "note": "This is a reminder/readback block only; final proof comes from the post-save STEP/SAT shape gate.",
        },
        {
            "rowType": "guard",
            "name": "source_file_policy",
            "status": "do_not_batch_mutate_fdb",
            "commandOrAction": "Manual CAESES save required before guarded probe.",
            "evidence": str(current.get("currentHandoffRunSummary", "")),
            "note": "Prevents duplicate parameters, license churn, and accidental source edits.",
        },
        {
            "rowType": "feature_contract",
            "name": "persistent_instance",
            "status": "required",
            "commandOrAction": "Create Feature, not Execute Definition",
            "evidence": "CAESES Help/Features/Creating_a_Feature.html",
            "note": "Production object must update with parameters for Workbench design points.",
        },
        {
            "rowType": "feature_contract",
            "name": "gearcase_final_accessible_type_provider",
            "status": "required",
            "commandOrAction": "Attributes tab: gearcase_final accessible; type provider gearcase_final",
            "evidence": "CAESES Help/Features/Creating_a_Feature.html",
            "note": "Export scopes and object-path probes need a visible BRep body.",
        },
        {
            "rowType": "geometry_contract",
            "name": "root_close_disk",
            "status": "scaffold_present" if feature_scaffold_audit["rootCloseDiskCoversBore"] else "missing",
            "commandOrAction": "root_close -> root_cap_surface",
            "evidence": str(CREATE_FUNCTION),
            "note": "This closes the center bore at the upstream hub face.",
        },
        {
            "rowType": "geometry_contract",
            "name": "hub_radius_shoulder",
            "status": "scaffold_present" if feature_scaffold_audit["hubRadiusShoulderCoversFlatFace"] else "missing",
            "commandOrAction": "root_cyl -> root_cyl_surface",
            "evidence": str(CREATE_FUNCTION),
            "note": "This keeps the fairing at gearcase scale over the flat hub face before the nose begins.",
        },
        {
            "rowType": "geometry_contract",
            "name": "postsave_shape_gate",
            "status": "required_after_manual_save",
            "commandOrAction": "hubBoreProbeRadiusMm=25.7175; rootCoverageRadiusMm=51.435",
            "evidence": "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.json",
            "note": "The automated gate, not the manual aid, is the final geometry proof.",
        },
    ]

    aid = {
        "status": "GEARCASE_PREEDIT_APPLICATION_AID_READY_MANUAL_APPLY_ONLY",
        "date": "2026-05-30",
        "sourceProject": package.get("sourceProject", "C:\\caeses\\propeller.fdb"),
        "staleBaseProject": stale_base_project,
        "stalePathWarning": stale_warning,
        "currentBranchStatus": current.get("currentBranchStatus", ""),
        "featureDefinition": package.get("featureDefinition", "GearcaseNoseConeBrep"),
        "createFunctionSource": str(CREATE_FUNCTION),
        "operatorStepsPath": str(OPERATOR_STEPS),
        "aidFscPath": str(AID_FSC),
        "preferredObjectPath": package.get("preferredObjectPath", "|02_solid|gearcase_final"),
        "requiredWallIdentity": package.get("requiredWallIdentity", "gearcase_wall"),
        "requiredObjectPath": required_object_path,
        "requiredWallName": required_wall_identity,
        "featureExposureContract": {
            "instanceMode": "persistent_feature_instance",
            "requiredAccessibleAttribute": "gearcase_final",
            "requiredTypeProvider": "gearcase_final",
            "workbenchExportFormat": "exportSat",
            "diagnosticExportFormat": "exportStep",
        },
        "applicationMode": "manual_safe_aid_not_unattended_fdb_mutation",
        "parameterCreateBlock": parameter_create_block,
        "parameterResetBlock": parameter_reset_block,
        "readbackBlock": readback_block,
        "exportBlock": export_block,
        "geometryContractBlock": geometry_contract_block,
        "applicationBlocks": application_blocks,
        "manualChecklist": manual_checklist,
        "geometryContract": geometry_contract,
        "featureScaffoldAudit": feature_scaffold_audit,
        "syntaxEvidence": syntax_evidence,
        "riskControls": [
            "Do not run the entire aid as a blind batch script.",
            "Create missing parameters only after confirming they are absent.",
            "Keep the final object separate from |02_solid|hub and |02_solid|final.",
            "Create the production object as a persistent feature instance, not a transient Execute Definition result.",
            "Keep gearcase_final accessible and set it as type provider when available.",
            "Visually confirm the root disk covers the hub-center bore and the hub-radius shoulder covers the flat face.",
            "Save and close CAESES before the guarded Codex probe.",
        ],
        "postSaveProbeCommand": current.get("nextCommand") or package.get("postSaveProbeCommand", ""),
        "readyForDoeRso": False,
        "industryDecision": (
            "Keep CAESES 4.4 as the geometry master. Add the outboard nose cone as a native, "
            "separately named stationary gearcase_wall BRep/solid; keep prop coefficients and "
            "shaft torque scoped to rotating propeller walls."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(aid, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 TIP0.15 Gearcase Pre-Edit Application Aid - 2026-05-30",
        "",
        f"Status: `{aid['status']}`",
        "",
        "## Purpose",
        "",
        f"This is a copy/paste aid for the remaining CAESES 4.4 manual edit. It does not automatically mutate `{source_project}`; use one block at a time in CAESES after visually confirming the current model state.",
        "",
        "## Source Authority",
        "",
        f"- Active source: `{source_project}`",
        f"- Do not open for this branch: `{stale_base_project}`",
        f"- Required object path: `{required_object_path}`",
        f"- Required wall identity: `{required_wall_identity}`",
        f"- Current branch operator sheet: `{OPERATOR_STEPS}`",
        "",
        "Aid file:",
        "",
        f"`{AID_FSC}`",
        "",
        "Feature create-function source:",
        "",
        f"`{CREATE_FUNCTION}`",
        "",
        "## Block A - Missing Parameters Only",
        "",
        "Use this only if the three gearcase parameters are absent. If they already exist, skip to Block B.",
        "",
        "```featurescript",
        fenced_block(parameter_create_block),
        "```",
        "",
        "## Block B - Existing Parameter Baseline Reset",
        "",
        "Use this after the parameters exist to restore the current accepted baseline values.",
        "",
        "```featurescript",
        fenced_block(parameter_reset_block),
        "```",
        "",
        "## Block C - Readback After Feature Instance Creation",
        "",
        "Use this after `GearcaseNoseConeBrep` is created as a persistent instance and exposed as `|02_solid|gearcase_final`.",
        "",
        "```featurescript",
        fenced_block(readback_block),
        "```",
        "",
        "## Block D - Export After Visual Acceptance",
        "",
        "Use this only after the geometry looks correct and the object path is valid.",
        "",
        "```featurescript",
        fenced_block(export_block),
        "```",
        "",
        "## Block E - Geometry Contract Reminder",
        "",
        "This block is intentionally limited to echoed reminders and already-supported readback style. Final proof comes from the post-save STEP/SAT shape gate.",
        "",
        "```featurescript",
        fenced_block(geometry_contract_block),
        "```",
        "",
        "## Manual Geometry Acceptance",
        "",
        "| Item | Required evidence |",
        "|---|---|",
        "| Center bore closure | Root disk covers the visible hub-center bore. |",
        "| Flat hub face coverage | Hub-radius shoulder covers the flat face before the smooth nose begins. |",
        "| Object separation | `gearcase_final` remains separate from `|02_solid|final`. |",
        "| Wall identity | `gearcase_wall` is applied to the final BRep patches/body. |",
        f"| Automated post-save gate | Shape gate checks `hubBoreProbeRadiusMm={geometry_contract['hubBoreProbeRadiusMm']}` and root coverage `{geometry_contract['rootCoverageRadiusMm']} mm`. |",
        "",
        "## Scaffold Audit",
        "",
        "| Mechanism | Status |",
        "|---|---:|",
        f"| `root_close` / `root_cap_surface` | `{'PASS' if feature_scaffold_audit['rootCloseDiskCoversBore'] else 'FAIL'}` |",
        f"| `root_cyl` / `root_cyl_surface` | `{'PASS' if feature_scaffold_audit['hubRadiusShoulderCoversFlatFace'] else 'FAIL'}` |",
        f"| four-patch `gearcase_sfi` BRep solid | `{'PASS' if feature_scaffold_audit['fourPatchBrepSolid'] else 'FAIL'}` |",
        f"| `wallColor` applied to BReps | `{'PASS' if feature_scaffold_audit['gearcaseWallColorApplied'] else 'FAIL'}` |",
        "",
        "## Feature Exposure Checklist",
        "",
        "| Item | Required setting | Evidence |",
        "|---|---|---|",
        "| Instance mode | `Create Feature` persistent instance | CAESES feature instances update when inputs change. |",
        "| Accessible result | `gearcase_final` accessible | Object-path probes and export scopes must see the BRep. |",
        "| Type provider | `gearcase_final` | The feature should integrate as the BRep result object. |",
        "| Workbench export | `exportSat` scope | CAESES ACT help says SAT preserves colors as named selections. |",
        "",
        "## Verified Syntax Boundary",
        "",
        "| Item | Evidence | Decision |",
        "|---|---|---|",
    ]
    for item in syntax_evidence:
        md.append(f"| {md_cell(item['source'])} | {md_cell(item['finding'])} | {md_cell(item['use'])} |")

    md.extend(
        [
            "",
            "## Risk Controls",
            "",
            "- Do not run the entire aid as a blind batch script.",
            "- Create missing parameters only after confirming they are absent.",
            "- Keep `|02_solid|gearcase_final` separate from `|02_solid|hub` and `|02_solid|final`.",
            "- Create a persistent feature instance; do not use transient Execute Definition for production.",
            "- Keep `gearcase_final` accessible and use it as type provider when available.",
            "- Save and close CAESES before the guarded Codex probe.",
            "",
            "## Post-Save Probe",
            "",
            "```powershell",
            aid["postSaveProbeCommand"],
            "```",
            "",
            "## Industry Decision",
            "",
            aid["industryDecision"],
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")
    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Gearcase Application Aid Geometry Contract"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "The manual CAESES application aid now includes an explicit geometry-contract reminder and scaffold audit. "
                + "It verifies that the FSC source contains the root close disk, hub-radius shoulder, four-patch `gearcase_sfi` BRep solid, and `wallColor` assignment, while avoiding unsupported CAESES bounding-box commands in paste blocks. "
                + "Final geometry proof remains the guarded post-save shape gate with the `25.7175 mm` center-bore closure probe and `51.435 mm` root coverage requirement.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")
    print(json.dumps({"status": aid["status"], "aidFsc": str(AID_FSC)}, indent=2))


if __name__ == "__main__":
    main()
