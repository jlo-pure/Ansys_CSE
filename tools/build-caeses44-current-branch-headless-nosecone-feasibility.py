import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
RUNS = ROOT / "caeses_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_20260531"
STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
PROBE = RUNS / "caeses44_current_branch_gearcase_headless_syntax_20260531_001" / "native_command_probe_summary.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "decision"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def append_workflow(marker, text):
    if not WORKFLOW.exists():
        return
    current = WORKFLOW.read_text(encoding="ascii", errors="ignore")
    if marker in current:
        return
    WORKFLOW.write_text(current.rstrip() + "\n\n" + text.strip() + "\n", encoding="ascii")


def main():
    status = read_json(STATUS)
    probe = read_json(PROBE)
    stdout_tail = probe.get("stdoutTail", "")

    caeses_launch_passed = (
        "CAESES 4.4.0" in stdout_tail
        and "open project finished" in stdout_tail
        and not probe.get("timedOut")
    )
    direct_create_function_rejected = (
        probe.get("commandError") is True
        and "Could not resolve creator" in stdout_tail
        and "double hubRadius" in stdout_tail
    )
    license_clear = probe.get("licenseBlocked") is False
    source_unchanged = status.get("sourceChangedSinceBlockedProbe") is False

    rows = [
        {
            "rowType": "status",
            "name": "current_branch",
            "status": status.get("status", "missing"),
            "evidence": status.get("sourceProject", ""),
            "decision": "Do not unlock mesh/ACT/Fluent until the saved current branch proves gearcase_final.",
        },
        {
            "rowType": "copy_probe",
            "name": "caeses_crt_launch",
            "status": "pass" if probe and not probe.get("timedOut") and license_clear else "fail",
            "evidence": str(PROBE),
            "decision": "CAESES_crt can be used for copy-only probes when no GUI source edit is active.",
        },
        {
            "rowType": "copy_probe",
            "name": "production_source_mutation",
            "status": "not_mutated",
            "evidence": "invoke-caeses44-native-command-probe.ps1 copies the .fdb into the remote run directory before opening propeller.fdb.",
            "decision": "Keep production-source changes behind a manual save or a separately approved source-apply gate.",
        },
        {
            "rowType": "copy_probe",
            "name": "direct_create_function_as_batch_commands",
            "status": "rejected" if direct_create_function_rejected else "unknown",
            "evidence": "Could not resolve creator for double/fbrepsolidfromintersections in top-level command script.",
            "decision": "Do not paste Feature Definition create-function syntax into a top-level batch mutator for the production .fdb.",
        },
        {
            "rowType": "native_route",
            "name": "persistent_feature_definition",
            "status": "required",
            "evidence": r"resources\CAESES Help\Features\Creating_a_Feature.html",
            "decision": "Use a persistent GearcaseNoseConeBrep feature instance, not transient execute-definition output.",
        },
        {
            "rowType": "native_route",
            "name": "brep_solid_and_color_identity",
            "status": "required",
            "evidence": r"resources\CAESES Help\Geometry_Modeling\BReps_and_Solids.html",
            "decision": "Build a real BRep/solid with gearcase_wall color/name so ANSYS can preserve stationary wall identity.",
        },
        {
            "rowType": "ansys_route",
            "name": "workbench_act_export_contract",
            "status": "blocked_until_feature_exists",
            "evidence": r"resources\CAESES Help\Integrations\ANSYS_ACT_App.html",
            "decision": "Use exportSat/named colors through the installed ACT extension after the native CAESES feature exists.",
        },
        {
            "rowType": "batch_route",
            "name": "post_feature_design_points",
            "status": "allowed_after_persistent_feature",
            "evidence": r"resources\CAESES Help\Batch_Mode\Introduction.html",
            "decision": "Batch/Workbench updates should drive existing parameters and exports, not create the feature definition from scratch.",
        },
    ]

    report = {
        "status": "CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_REJECT_DIRECT_BATCH_CREATE_FUNCTION",
        "date": "2026-05-31",
        "sourceProject": status.get("sourceProject"),
        "currentBranchStatus": status.get("status"),
        "sourceChangedSinceBlockedProbe": status.get("sourceChangedSinceBlockedProbe"),
        "copyOnlyProbe": True,
        "sourceMutated": False,
        "requiredObjectPath": status.get("requiredObjectPath"),
        "requiredWallName": status.get("requiredWallName"),
        "probeSummaryPath": str(PROBE),
        "probeSuccess": probe.get("success"),
        "probeCommandError": probe.get("commandError"),
        "probeLicenseBlocked": probe.get("licenseBlocked"),
        "probeTimedOut": probe.get("timedOut"),
        "probeRemoteRunDir": probe.get("remoteRunDir"),
        "caesesLaunchPassed": caeses_launch_passed,
        "directCreateFunctionRejected": direct_create_function_rejected,
        "directBatchCreateFunctionRoute": "rejected" if direct_create_function_rejected else "unknown",
        "caesesCrtAvailableForCopyProbes": bool(probe) and not probe.get("timedOut") and license_clear,
        "manualSourceMutationStillRequired": True,
        "recommendedRoute": "persistent Feature Definition instance, then parameter/export batch updates",
        "recommendedNativeRoute": (
            "Create GearcaseNoseConeBrep as a persistent CAESES Feature Definition instance under the active source, "
            "expose it as |02_solid|gearcase_final, apply gearcase_wall, save/close CAESES, then run the wait-for-save helper."
        ),
        "headlessFdfRoute": (
            "Allowed only as a future copy-first engineering route: build/load a real GearcaseNoseConeBrep.fdf feature definition, "
            "instantiate it on a copied .fdb, prove object path, wall identity, and export shape, then ask before source apply."
        ),
        "headlessRouteAllowedOnlyAfter": [
            "A persistent feature definition and instance already exist in the .fdb.",
            "The export scope or FSC only changes existing design variables and runs exportSat/exportStep.",
            "A copy-only bridge refresh proves P1-P13 readback and gearcase_wall identity before meshing.",
        ],
        "rejectedRoute": (
            "Direct top-level batch execution of the Feature Definition create-function body against the production .fdb."
        ),
        "industryDecision": (
            "CAESES should remain the geometry master, but the production fairing must be a persistent parametric native object. "
            "ANSYS/Workbench should drive existing design variables and exports after that object exists; it should not be used "
            "to hide a transient or surface-only nose cone inside downstream geometry repair."
        ),
        "docEvidence": [
            {
                "path": r"resources\CAESES Help\Batch_Mode\Introduction.html",
                "finding": "Batch mode is appropriate for an existing parametric .fdb with design variables and export scopes.",
            },
            {
                "path": r"resources\CAESES Help\Features\Creating_a_Feature.html",
                "finding": "Persistent feature definitions are the reusable native path; execute-definition output is transient.",
            },
            {
                "path": r"resources\CAESES Help\Geometry_Modeling\BReps_and_Solids.html",
                "finding": "BRep solids, colors, and custom names are the right identity handles for downstream ANSYS walls.",
            },
            {
                "path": r"resources\CAESES Help\Integrations\ANSYS_ACT_App.html",
                "finding": "The installed ACT bridge should drive design variables and exportSat/export geometry after the CAESES model exists.",
            },
            {
                "path": r"C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\features\Breps\DomainBoxBrep.fdf",
                "finding": "Installed feature examples wrap FBrepSolidFromIntersections inside a feature definition/history context.",
            },
        ],
        "rows": rows,
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 Current Branch Headless Nose-Cone Feasibility - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Result",
        "",
        "A copy-only CAESES_crt probe launched successfully, but direct top-level batch execution of the "
        "`GearcaseNoseConeBrep` create-function body is rejected. The create-function syntax relies on "
        "Feature Definition context and arguments; it is not a safe production `.fdb` mutator by itself.",
        "",
        "## Source",
        "",
        f"- Active source: `{report['sourceProject']}`",
        f"- Current status: `{report['currentBranchStatus']}`",
        f"- Required object: `{report['requiredObjectPath']}`",
        f"- Required wall: `{report['requiredWallName']}`",
        f"- Copy-only probe: `{report['copyOnlyProbe']}`",
        f"- Production source mutated: `{report['sourceMutated']}`",
        "",
        "## Probe Evidence",
        "",
        f"- Probe summary: `{report['probeSummaryPath']}`",
        f"- CAESES launch passed: `{report['caesesLaunchPassed']}`",
        f"- CAESES license blocked: `{report['probeLicenseBlocked']}`",
        f"- Command error: `{report['probeCommandError']}`",
        f"- Direct create-function rejected: `{report['directCreateFunctionRejected']}`",
        f"- Direct batch create-function route: `{report['directBatchCreateFunctionRoute']}`",
        "",
        "## Decision",
        "",
        report["industryDecision"],
        "",
        "The correct native path remains a persistent CAESES Feature Definition instance. Batch mode and the "
        "installed Workbench ACT bridge become appropriate after the feature exists, because then they only change "
        "design variables and execute configured SAT/STEP exports.",
        "",
        "## Future Headless Route",
        "",
        report["headlessFdfRoute"],
        "",
        "## Documentation Evidence",
        "",
        "| Source | Finding |",
        "| --- | --- |",
    ]
    for item in report["docEvidence"]:
        md.append(f"| `{item['path']}` | {item['finding']} |")
    md.extend(
        [
        "",
        "## Gates",
        "",
        "| Row | Name | Status | Decision |",
        "| --- | --- | --- | --- |",
        ]
    )
    for row in rows:
        md.append(
            f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | {row['decision']} |"
        )
    md.extend(
        [
            "",
            "## Next Command After Manual Save",
            "",
            "```powershell",
            status.get("waitForSaveCommand", ""),
            "```",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")

    append_workflow(
        "## 2026-05-31 - Current Branch Headless Nose-Cone Feasibility",
        """
## 2026-05-31 - Current Branch Headless Nose-Cone Feasibility

`plans\\CAESES44_CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_20260531.md` records a copy-only CAESES_crt probe against the active current branch. The probe confirmed CAESES_crt can launch without a license block, but also confirmed the `GearcaseNoseConeBrep` create-function body is not safe as a direct top-level batch mutator: `double ...` and `fbrepsolidfromintersections ...` creator lines require Feature Definition context. Industry-standard decision: keep CAESES as geometry master through a persistent native Feature Definition instance, then use batch/Workbench ACT only to change existing design variables and run SAT/STEP exports after `|02_solid|gearcase_final` and `gearcase_wall` are proven.
""",
    )


if __name__ == "__main__":
    main()
