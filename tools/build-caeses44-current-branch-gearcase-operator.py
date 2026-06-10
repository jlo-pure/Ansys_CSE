import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
RUNS = ROOT / "caeses_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531"

SOURCE_FDB = r"C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
STALE_BASE_FDB = r"C:\caeses\propeller.fdb"
STALE_OPERATOR_SHEET = PLANS / "CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.md"
SOURCE_FDB_LAST_WRITE_UTC = "2026-05-30T06:52:00.1368947Z"
PROBE_RUN = RUNS / "caeses44_user_tip014_smooth020_final_probe_detached_20260531_002"
PROBE_SUMMARY = PROBE_RUN / "object_path_probe_summary.json"
SKIP_PROOF_RUN = RUNS / "caeses44_current_branch_postsave_autogate_commandfixed_20260531_001"
SKIP_PROOF_SUMMARY = SKIP_PROOF_RUN / "postsave_autogate_summary.json"
CREATE_FUNCTION = ROOT / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
PIPELINE_WRAPPER = ROOT / "tools" / "invoke-caeses44-current-branch-postgearcase-pipeline.ps1"
MODEL_FIDELITY = {
    "class": "axisymmetric_outboard_nose_cap",
    "description": "Smooth axisymmetric upstream nose cap/bullet that emulates the outboard gearcase nose at the propeller hub.",
    "notFullLowerUnit": True,
    "notModeled": [
        "complete lower-unit/skeg geometry",
        "anti-ventilation plate",
        "exhaust flow through the hub",
        "shaft leakage through an open center bore",
    ],
}

CURRENT_PROPELLER_PARAMETERS = {
    "RADIUS": "190.5",
    "RADIUS_HUB_NORMALIZED": "0.3",
    "NOB": "3",
    "TIP_PARAMETER": "0.15",
    "TIP_SMOOTHING": "0.15",
    "PITCH_DELTA": "0.47855286751601",
    "SKEW_TIP": "0.30",
    "RAKE_TIP": "0.15",
    "CHORD_AT_HUB": "0.32",
    "CAMBER_VALUE": "0.03",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fieldnames = ["rowType", "name", "status", "value", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def main():
    probe = read_json(PROBE_SUMMARY)
    skip_proof = read_json(SKIP_PROOF_SUMMARY)
    create_source = CREATE_FUNCTION.read_text(encoding="ascii") if CREATE_FUNCTION.exists() else ""
    feature_scaffold_audit = {
        "sourcePath": str(CREATE_FUNCTION),
        "status": "ROOT_DISK_SHOULDER_SOLID_SCAFFOLD_READY",
        "rootCloseDiskCoversBore": "line root_close" in create_source
        and "revSurface root_cap_surface" in create_source,
        "hubRadiusShoulderCoversFlatFace": "line root_cyl" in create_source
        and "revSurface root_cyl_surface" in create_source,
        "fourPatchBrepSolid": "fbrepsolidfromintersections gearcase_sfi" in create_source
        and ".setSources([root_cap_brep, root_cyl_brep, nose_brep, tip_cap_brep])" in create_source,
        "wallColorApplied": ".setColor(wallColor)" in create_source,
        "productionResult": "gearcase_final.setOperations([gearcase_sfi])" in create_source,
        "manualCheck": (
            "The root_close disk closes the center bore, root_cyl keeps a hub-radius shoulder over the flat face, "
            "and the final BRep must be exposed as a persistent gearcase_final object."
        ),
    }
    discovered = set(probe.get("discoveredObjectPaths") or [])
    has_dedicated = any(
        path in discovered
        for path in (
            "|02_solid|gearcase_final",
            "|02_solid|gearcase|gearcase_final",
            "|02_solid|gearcase_solid",
            "|02_solid|gearcase|gearcase_solid",
        )
    )
    final_export = next(
        (
            row
            for row in probe.get("candidateResults", [])
            if row.get("objectPath") == "|02_solid|final"
        ),
        {},
    )

    probe_command = (
        r"C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 "
        rf"-PropFdbRemotePath '{SOURCE_FDB}' "
        r"-RunId caeses44_current_branch_gearcase_after_manual_save_20260531_001 "
        r"-RunProbe "
        rf"-SkipProbeIfFdbUnchangedSinceUtc '{SOURCE_FDB_LAST_WRITE_UTC}' "
        r"-PassThru"
    )
    domain_command = (
        r"C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-gearcase-handoff-runner.ps1 "
        rf"-PropFdbRemotePath '{SOURCE_FDB}' "
        r"-RunId caeses44_current_branch_gearcase_after_manual_save_domain_20260531_001 "
        r"-RunProbe "
        r"-RunDomainGate "
        rf"-SkipProbeIfFdbUnchangedSinceUtc '{SOURCE_FDB_LAST_WRITE_UTC}' "
        r"-PassThru"
    )
    wrapper_probe_command = str(PIPELINE_WRAPPER) + " -PassThru"
    wrapper_domain_command = str(PIPELINE_WRAPPER) + " -RunDomainGate -PassThru"

    rows = [
        {
            "rowType": "source",
            "name": "current_branch_fdb",
            "status": "open_this_file",
            "value": SOURCE_FDB,
            "note": "Use this current branch in place; do not make another branch folder for this edit unless a manual backup is needed.",
        },
        {
            "rowType": "source_warning",
            "name": "stale_base_fdb",
            "status": "do_not_open_for_this_branch",
            "value": STALE_BASE_FDB,
            "note": "That older sample/base file is not the current tip014/smooth020 branch and can cause edits to land in the wrong model.",
        },
        {
            "rowType": "probe_evidence",
            "name": "latest_detached_probe",
            "status": "completed",
            "value": str(PROBE_SUMMARY),
            "note": f"Probe completed={probe.get('probeCompleted')} durationSec={probe.get('durationSec')}.",
        },
        {
            "rowType": "probe_evidence",
            "name": "dedicated_gearcase",
            "status": "missing" if not has_dedicated else "present",
            "value": "False" if not has_dedicated else "True",
            "note": "Current saved file still needs a separate stationary gearcase_final object.",
        },
        {
            "rowType": "autogate_evidence",
            "name": "unchanged_guard",
            "status": str(skip_proof.get("status", "")),
            "value": str(SKIP_PROOF_SUMMARY),
            "note": "Latest guard proof skipped before CAESES_crt because the source .fdb has not changed.",
        },
        {
            "rowType": "autogate_evidence",
            "name": "handoff_status",
            "status": str(skip_proof.get("handoffStatus", "")),
            "value": str(skip_proof.get("skipProbeIfFdbUnchangedSinceUtc", "")),
            "note": "This is a waiting/manual-edit state, not a solver or geometry export failure.",
        },
        {
            "rowType": "diagnostic_export",
            "name": "|02_solid|final",
            "status": "diagnostic_only",
            "value": str(final_export.get("geometryBytes", "")),
            "note": "Full propeller STEP export works, but it is not the stationary outboard gearcase body.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_NOSE_LENGTH",
            "status": "create_or_confirm",
            "value": "142.875",
            "note": "Bind feature argument noseLength to this global parameter.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_TIP_RADIUS",
            "status": "create_or_confirm",
            "value": "5.0",
            "note": "Finite nose radius; avoids a singular point.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BLEND_LENGTH",
            "status": "create_or_confirm",
            "value": "7.5",
            "note": "Hub/fairing transition length.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BULLET_RADIUS",
            "status": "derived_from_current_branch",
            "value": "57.15",
            "note": "Use RADIUS * RADIUS_HUB_NORMALIZED; this matches the current 4.5 inch diameter hub radius.",
        },
        {
            "rowType": "object_path",
            "name": "|02_solid|gearcase_final",
            "status": "required",
            "value": "GearcaseNoseConeBrep instance",
            "note": "Preferred separately selectable/exportable stationary BRep solid.",
        },
        {
            "rowType": "wall_identity",
            "name": "gearcase_wall",
            "status": "required",
            "value": "custom CAESES color/name",
            "note": "Required for Fluent/Workbench separated installed-load reporting.",
        },
        {
            "rowType": "feature_definition",
            "name": "GearcaseNoseConeBrep_instance_mode",
            "status": "persistent_required",
            "value": "Create Feature",
            "note": "Use a persistent feature instance so CAESES/Workbench can regenerate it for design points.",
        },
        {
            "rowType": "feature_attribute",
            "name": "gearcase_final_accessible",
            "status": "required",
            "value": "|02_solid|gearcase_final",
            "note": "Keep the final BRep result accessible so object-path probes and export scopes can find it.",
        },
        {
            "rowType": "feature_attribute",
            "name": "gearcase_final_type_provider",
            "status": "required",
            "value": "gearcase_final",
            "note": "Set the final BRep as type provider if CAESES asks which attribute represents the feature.",
        },
        {
            "rowType": "feature_scaffold",
            "name": "root_close_disk",
            "status": "required_present" if feature_scaffold_audit["rootCloseDiskCoversBore"] else "missing",
            "value": "root_close + root_cap_surface",
            "note": "Revolved root disk must close/cover the center bore at the upstream hub face.",
        },
        {
            "rowType": "feature_scaffold",
            "name": "hub_radius_shoulder",
            "status": "required_present" if feature_scaffold_audit["hubRadiusShoulderCoversFlatFace"] else "missing",
            "value": "root_cyl + root_cyl_surface",
            "note": "Short hub-radius cylindrical shoulder keeps the fairing at gearcase scale before the smooth nose starts.",
        },
        {
            "rowType": "feature_scaffold",
            "name": "four_patch_solid",
            "status": "required_present" if feature_scaffold_audit["fourPatchBrepSolid"] else "missing",
            "value": "root_cap_brep; root_cyl_brep; nose_brep; tip_cap_brep",
            "note": "The production object must be a BRep solid from colored patches, not a surface-only diagnostic object.",
        },
        {
            "rowType": "post_save_command",
            "name": "preferred_current_branch_wrapper",
            "status": "run_after_save_and_close",
            "value": wrapper_probe_command,
            "note": "Preferred command because it is bound to the active current branch and preserves the post-save guards.",
        },
        {
            "rowType": "post_save_command",
            "name": "object_path_and_shape_probe",
            "status": "underlying_handoff_command",
            "value": probe_command,
            "note": "Lower-level command retained for audit/debug; prefer the current-branch wrapper above.",
        },
        {
            "rowType": "post_save_command",
            "name": "preferred_domain_wrapper_after_shape_pass",
            "status": "hold_until_shape_passes",
            "value": wrapper_domain_command,
            "note": "Preferred domain continuation after the shape gate proves a real stationary gearcase solid.",
        },
        {
            "rowType": "post_save_command",
            "name": "domain_gate_after_shape_pass",
            "status": "underlying_handoff_command",
            "value": domain_command,
            "note": "Lower-level domain command retained for audit/debug; prefer the current-branch wrapper above.",
        },
    ]

    report = {
        "status": "CURRENT_BRANCH_GEARCASE_OPERATOR_READY_WAITING_FOR_MANUAL_CAESES_EDIT",
        "date": "2026-05-31",
        "sourceProject": SOURCE_FDB,
        "staleBaseProject": STALE_BASE_FDB,
        "staleOperatorSheet": str(STALE_OPERATOR_SHEET),
        "stalePathWarning": f"Do not open {STALE_BASE_FDB} for this branch.",
        "sourceProjectLastWriteUtcAtProbe": SOURCE_FDB_LAST_WRITE_UTC,
        "createFunctionSource": str(CREATE_FUNCTION),
        "latestProbeSummary": str(PROBE_SUMMARY),
        "latestProbeCompleted": probe.get("probeCompleted") is True,
        "latestProbeDurationSec": probe.get("durationSec"),
        "latestProbeHasDedicatedGearcase": has_dedicated,
        "latestDiagnosticFinalStepBytes": final_export.get("geometryBytes", 0),
        "latestAutogateSkipProof": str(SKIP_PROOF_SUMMARY),
        "latestAutogateStatus": skip_proof.get("status", ""),
        "latestAutogateHandoffStatus": skip_proof.get("handoffStatus", ""),
        "currentBlockerClassification": "WAITING_FOR_MANUAL_CAESES_GEARCASE_FINAL_SAVE",
        "preferredObjectPath": "|02_solid|gearcase_final",
        "requiredObjectPath": "|02_solid|gearcase_final",
        "acceptedFallbackObjectPaths": [
            "|02_solid|gearcase|gearcase_final",
            "|02_solid|gearcase_solid",
            "|02_solid|gearcase|gearcase_solid",
        ],
        "rejectedProductionObjectPaths": ["|02_solid|hub", "|02_solid|final"],
        "requiredWallIdentity": "gearcase_wall",
        "requiredWallName": "gearcase_wall",
        "featureDefinitionExposureContract": {
            "instanceMode": "persistent_feature_instance",
            "requiredAccessibleAttribute": "gearcase_final",
            "requiredTypeProvider": "gearcase_final",
            "debugAttributesCanRemainVisibleUntilAccepted": True,
            "productionExportObjectPath": "|02_solid|gearcase_final",
            "localHelpEvidence": [
                "CAESES Help/Features/Creating_a_Feature.html: persistent feature instances update when input values change.",
                "CAESES Help/Features/Creating_a_Feature.html: accessible attributes are visible from outside the feature.",
                "CAESES Help/Features/Creating_a_Feature.html: type provider lets a feature integrate as the specific result object type.",
                "CAESES Help/Integrations/ANSYS_ACT_App.html: exportSat scopes preserve colors as named selections.",
            ],
        },
        "featureScaffoldAudit": feature_scaffold_audit,
        "currentPropellerParameters": CURRENT_PROPELLER_PARAMETERS,
        "noseConeDecision": (
            "Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone "
            "as a separate stationary gearcase_final body that covers the flat hub face and center bore."
        ),
        "modelFidelity": MODEL_FIDELITY,
        "operatorInstructions": [
            "Open the sourceProject in CAESES 4.4.",
            f"Do not open {STALE_BASE_FDB} for this branch.",
            "Work in the same file; do not create another branch folder for this edit unless you intentionally make a manual backup.",
            "Create or confirm GEARCASE_NOSE_LENGTH=142.875, GEARCASE_TIP_RADIUS=5.0, and GEARCASE_BLEND_LENGTH=7.5 under 00_parameters.",
            "Create Feature Definition GearcaseNoseConeBrep using the createFunctionSource scaffold.",
            "Create a persistent GearcaseNoseConeBrep instance under 02_solid; do not use transient Execute Definition for the production object.",
            "Expose the final BRep solid as |02_solid|gearcase_final.",
            "In the Feature Definition Attributes tab, keep gearcase_final accessible and set it as the type provider when available.",
            "Assign gearcase_wall as the wall color/name on the BRep patches/final body.",
            "Keep the hub as propeller geometry; the smooth nose cone is a separate stationary outboard gearcase fairing.",
            "Treat this first body as an axisymmetric outboard nose-cap branch, not as a complete lower-unit/skeg model.",
            "Visually confirm the fairing points upstream, covers the flat hub face/center bore, and is separate from |02_solid|final.",
            "Save the same sourceProject, then close CAESES before Codex runs the post-save probe.",
        ],
        "manualChecklist": [
            "Open the sourceProject in CAESES 4.4, not the stale base sample.",
            "Create or confirm the GEARCASE_* globals under 00_parameters.",
            "Create a persistent GearcaseNoseConeBrep instance under 02_solid.",
            "Expose the final BRep as exactly |02_solid|gearcase_final.",
            "Apply gearcase_wall identity to the stationary fairing body.",
            "Visually confirm the fairing covers the flat hub face and center bore.",
            "Save the same sourceProject and close CAESES before probing.",
        ],
        "postSaveProbeCommand": probe_command,
        "postShapeDomainCommand": domain_command,
        "postSaveWrapperCommand": wrapper_probe_command,
        "postShapeDomainWrapperCommand": wrapper_domain_command,
        "readyForDoeRso": False,
        "externalResearchCheck": {
            "source": "Marine Propulsors 2019 MB1-2",
            "url": "https://www.marinepropulsors.com/proceedings/2019/MB1-2.pdf",
            "supports": [
                "CAESES parametric propeller DOE using rake, skew, and camber variables",
                "rotating/stationary CFD domain split with an interface",
                "propeller blades and hub treated as rotating walls for open-water coefficients",
                "KT, KQ, and open-water efficiency reported from thrust and torque",
            ],
            "localDecision": (
                "The outboard nose cone is an installed stationary fairing, so it should be "
                "separately named as gearcase_wall and excluded from prop-only KT/KQ/eta."
            ),
        },
        "industryDecision": (
            "A smooth outboard-style nose cone is appropriate only as a separate stationary gearcase_wall "
            "body. Prop-only KT/KQ/eta and shaft torque must remain on rotating propeller walls; gearcase "
            "force is an installed-system load report. Do not promote solver DOE/RSO until the object-path, "
            "shape, stationary-domain, wall-label, mesh/y+, signed-MRF convergence, separated-reporting, "
            "and validation gates pass."
        ),
        "rows": rows,
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 Current Branch Gearcase Operator - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Open This File",
        "",
        f"`{SOURCE_FDB}`",
        "",
        f"Do not open `{STALE_BASE_FDB}` for this branch. That older sample/base file is not the current tip014/smooth020 branch.",
        "",
        "Use this current branch in place. Do not create another branch folder for this edit unless you intentionally make a manual backup first.",
        "",
        "## Nose-Cone Decision",
        "",
        "Yes: the hub can remain the propeller hub, and the missing installed geometry is a smooth outboard-style nose cone/gearcase fairing. Model it as a separate stationary `gearcase_final` body with `gearcase_wall`, not as part of the rotating propeller wall set.",
        "",
        f"Model fidelity: `{MODEL_FIDELITY['class']}`. This first branch is an axisymmetric nose cap/bullet at the hub; it is not yet a complete lower-unit/skeg, anti-ventilation-plate, exhaust-flow, or shaft-leakage model.",
        "",
        "Current branch prop parameters to preserve:",
        "",
        "| Parameter | Value |",
        "|---|---:|",
        *[f"| `{name}` | `{value}` |" for name, value in CURRENT_PROPELLER_PARAMETERS.items()],
        "",
        "## Evidence",
        "",
        f"- Latest detached probe: `{PROBE_SUMMARY}`",
        f"- Probe completed: `{report['latestProbeCompleted']}`",
        f"- Probe duration: `{report['latestProbeDurationSec']} s`",
        f"- Dedicated gearcase object found: `{has_dedicated}`",
        f"- Current autogate status: `{report['latestAutogateStatus']}`",
        f"- Current handoff status: `{report['latestAutogateHandoffStatus']}`",
        f"- Diagnostic `|02_solid|final` STEP bytes: `{report['latestDiagnosticFinalStepBytes']}`",
        "",
        "The current file still has `RAKE_TIP`, `TIP_SMOOTHING`, blade, hub, tip, and full-prop objects, but no dedicated `gearcase_final` or `gearcase` object. `|02_solid|final` is diagnostic only.",
        "",
        "## CAESES Edit Steps",
        "",
        "1. Open the file above in CAESES 4.4.",
        "2. Keep editing that same file.",
        "3. Create or confirm these global parameters under `00_parameters`:",
        "",
        "| Parameter | Value |",
        "|---|---:|",
        "| `GEARCASE_NOSE_LENGTH` | `142.875` |",
        "| `GEARCASE_TIP_RADIUS` | `5.0` |",
        "| `GEARCASE_BLEND_LENGTH` | `7.5` |",
        "| `GEARCASE_BULLET_RADIUS` | `57.15` derived from `RADIUS * RADIUS_HUB_NORMALIZED` |",
        "",
        "4. Create Feature Definition `GearcaseNoseConeBrep`.",
        f"5. Paste the create-function scaffold from `{CREATE_FUNCTION}`.",
        "6. Instantiate it under `02_solid` and expose the final BRep as exactly `|02_solid|gearcase_final`.",
        "7. Use **Create Feature** so the instance is persistent; do not use transient **Execute Definition** for the production object.",
        "8. In the Feature Definition Attributes tab, keep `gearcase_final` accessible and set `gearcase_final` as the type provider when available.",
        "9. Assign the custom wall color/name `gearcase_wall` to the BRep patches/final body.",
        "10. Confirm the fairing points upstream, covers the flat hub face and center bore, and stays separate from `|02_solid|final`.",
        "11. Save the same `.fdb`.",
        "12. Close CAESES before asking Codex to probe.",
        "",
        "## Feature Exposure Checklist",
        "",
        "| Item | Required setting | Why it matters |",
        "|---|---|---|",
        "| Instance mode | `persistent feature instance` | Workbench/CAESES design points must regenerate the fairing. |",
        "| Accessible attribute | `gearcase_final` | Object-path probes and export scopes must find the BRep. |",
        "| Type provider | `gearcase_final` | The object tree should expose the BRep body, not just a wrapper feature. |",
        "| Export path | `exportSat` scope for Workbench, STEP diagnostic for PyFluent | CAESES help says SAT preserves colors as named selections for ACT. |",
        "",
        "## Feature Scaffold Geometry Audit",
        "",
        f"Scaffold source: `{CREATE_FUNCTION}`",
        "",
        "| Mechanism | Status | Why it matters |",
        "|---|---|---|",
        f"| Root close disk | `{'PASS' if feature_scaffold_audit['rootCloseDiskCoversBore'] else 'FAIL'}` | Revolves `root_close` into `root_cap_surface` so the center bore is covered. |",
        f"| Hub-radius shoulder | `{'PASS' if feature_scaffold_audit['hubRadiusShoulderCoversFlatFace'] else 'FAIL'}` | Revolves `root_cyl` into `root_cyl_surface` so the flat hub face is not left exposed. |",
        f"| Four-patch BRep solid | `{'PASS' if feature_scaffold_audit['fourPatchBrepSolid'] else 'FAIL'}` | Builds `gearcase_final` from root cap, shoulder, nose, and tip cap patches. |",
        f"| `gearcase_wall` color | `{'PASS' if feature_scaffold_audit['wallColorApplied'] else 'FAIL'}` | Preserves named wall identity for ANSYS/Fluent separated reporting. |",
        "",
        "## Post-Save Probe",
        "",
        "Preferred command after CAESES is saved and closed:",
        "",
        "```powershell",
        wrapper_probe_command,
        "```",
        "",
        "Underlying handoff command, retained for audit/debug:",
        "",
        "```powershell",
        probe_command,
        "```",
        "",
        "Only after the shape gate passes:",
        "",
        "Preferred command:",
        "",
        "```powershell",
        wrapper_domain_command,
        "```",
        "",
        "Underlying handoff command, retained for audit/debug:",
        "",
        "```powershell",
        domain_command,
        "```",
        "",
        "## Industry-Standard Sanity Check",
        "",
        report["industryDecision"],
        "",
        "External check: Marine Propulsors 2019 MB1-2 documents the same general strategy we are following for the prop portion: CAESES parametric variables including rake/skew/camber, rotating/stationary CFD domains, rotating blade/hub walls, and KT/KQ/eta reporting from thrust and torque. Our outboard nose cone is therefore treated as an installed stationary fairing with separate `gearcase_wall` loads rather than part of prop-only shaft torque.",
        "",
        "Reference: https://www.marinepropulsors.com/proceedings/2019/MB1-2.pdf",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Current Branch Gearcase Operator"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "The next manual CAESES edit is now bound to the actual newest saved branch, "
            + f"`{SOURCE_FDB}`, in `C:\\AI_projects\\Ansys_CSE\\plans\\CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.md`, `.json`, and `.csv`. "
            + "A detached probe proved that the current file exports diagnostic `|02_solid|final` but still has no dedicated stationary `gearcase_final`/`gearcase` object. "
            + "The operator package instructs editing the same file, adding the global gearcase parameters, instantiating `GearcaseNoseConeBrep` as `|02_solid|gearcase_final`, assigning `gearcase_wall`, saving, closing CAESES, and then running the guarded post-save handoff with an unchanged-file timestamp guard. "
            + "The feature-definition exposure contract now requires a persistent instance with `gearcase_final` accessible and used as type provider when available, so export scopes and Workbench ACT see the BRep body. "
            + "Industry-standard decision: keep the smooth outboard nose cone as a separately reportable stationary gearcase wall; do not include it in prop-only shaft torque or KT/KQ/eta, and keep solver DOE/RSO blocked until the object-path, shape, domain, wall-label, mesh/y+, signed-MRF, separated-reporting, and validation gates pass.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")
    marker = "## 2026-05-31 - Current Branch Gearcase Scaffold Audit"
    if marker not in workflow:
        workflow = WORKFLOW.read_text(encoding="ascii")
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "The current-branch operator now audits the actual CAESES feature scaffold "
            + f"`{CREATE_FUNCTION}` instead of only describing the intent. The scaffold must contain a `root_close` disk revolved into `root_cap_surface` to cover the center bore, a `root_cyl` shoulder revolved into `root_cyl_surface` to cover the flat hub face at hub radius, and a four-patch `fbrepsolidfromintersections` BRep result exposed as `gearcase_final` with `gearcase_wall` color. "
            + "Industry-standard decision: the installed outboard nose cap must be a solid stationary fairing with explicit wall identity before ANSYS/Fluent can treat it as a separate installed-load component.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")
    marker = "## 2026-05-31 - Current Branch Gearcase Wrapper Alignment"
    if marker not in workflow:
        workflow = WORKFLOW.read_text(encoding="ascii")
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "The current-branch gearcase operator now shows the same preferred post-save command as the status gate: "
            + f"`{wrapper_probe_command}`. The lower-level handoff-runner commands remain recorded in the JSON/CSV and Markdown for audit/debug, "
            + "but the normal operator path after a manual CAESES save is the wrapper because it is fixed to the active current branch and preserves the unchanged-file, object-path, shape, and domain guards.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))


if __name__ == "__main__":
    main()
