import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
ACT_REFRESH = PLANS / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.json"
ACT_CONTINUATION = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
ACT_SCOPE_CONTRACT = PLANS / "CAESES44_USER_TIP015_ACT_SCOPE_EXPORT_CONTRACT_20260530.json"
ACT_READBACK_RUN = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530.json"
ACT_DP_RUN = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "requiredBeforeCustomAct", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def main():
    status = read_json(STATUS)
    act_refresh = read_json(ACT_REFRESH)
    act_continuation = read_json(ACT_CONTINUATION)
    scope_contract = read_json(ACT_SCOPE_CONTRACT)
    readback_run = read_json(ACT_READBACK_RUN)
    dp_run = read_json(ACT_DP_RUN)

    source_project = status.get("sourceProject", act_refresh.get("sourceProject", ""))
    validated_bridge = (
        act_continuation.get("validatedPreGearcaseBridge")
        or act_refresh.get("validatedPreGearcaseWorkbenchBridge")
        or readback_run.get("validatedWorkbenchBridge", "")
    )
    current_geometry_proof = {
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh") is True,
        "shapeEvidencePass": status.get("shapeEvidencePass") is True,
        "shapeSmoothNoseRadiusProfile": status.get("shapeSmoothNoseRadiusProfile") is True,
        "shapeRadiusProfileMatchesIntendedEnvelope": status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True,
        "gearcaseSeparatedForLoadAccounting": status.get("gearcaseSeparatedForLoadAccounting") is True,
        "geometryReadyForAct": status.get("geometryReadyForAct") is True,
    }

    rows = [
        {
            "rowType": "decision",
            "name": "installed_caeses_act_extension",
            "status": "preferred_path",
            "evidence": readback_run.get("status", ""),
            "requiredBeforeCustomAct": "refresh_again_after_current_gearcase_geometry_passes",
            "note": "The installed extension already passed copied-project no-solve readback and DP replay before the gearcase edit.",
        },
        {
            "rowType": "geometry_gate",
            "name": "current_gearcase_geometry_proof",
            "status": "blocked_until_geometry_domain_gate_pass",
            "evidence": (
                f"currentSourceEvidenceFresh={current_geometry_proof['currentSourceEvidenceFresh']}; "
                f"shapeSmoothNoseRadiusProfile={current_geometry_proof['shapeSmoothNoseRadiusProfile']}; "
                f"radiusProfileMatchesIntendedEnvelope={current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}; "
                f"gearcaseSeparatedForLoadAccounting={current_geometry_proof['gearcaseSeparatedForLoadAccounting']}"
            ),
            "requiredBeforeCustomAct": "true",
            "note": "Do not diagnose the installed ACT bridge against stale or missing gearcase geometry.",
        },
        {
            "rowType": "failure_evidence",
            "name": "postgearcase_p1_p13_readback_failure",
            "status": "not_observed",
            "evidence": act_continuation.get("readbackCommand", ""),
            "requiredBeforeCustomAct": "required_if_parameters_missing_or_stale_after_refresh",
            "note": "A custom ACT fallback is justified only if the refreshed installed bridge loses P1-P13 or reads stale values from the accepted current source.",
        },
        {
            "rowType": "failure_evidence",
            "name": "postgearcase_geometry_regeneration_failure",
            "status": "not_observed",
            "evidence": act_continuation.get("dpTableCommand", ""),
            "requiredBeforeCustomAct": "required_if_sat_step_missing_empty_or_stale",
            "note": "The installed bridge must be allowed one copied-project no-solve DP replay after gearcase geometry is accepted.",
        },
        {
            "rowType": "failure_evidence",
            "name": "gearcase_wall_identity_loss",
            "status": "not_observed",
            "evidence": "gearcase_wall must survive Workbench geometry refresh as a separate stationary wall identity",
            "requiredBeforeCustomAct": "required_if_named_wall_is_missing_or_merged",
            "note": "This is the key ANSYS handoff failure that would justify a custom export bridge.",
        },
        {
            "rowType": "failure_evidence",
            "name": "source_or_model_fidelity_loss",
            "status": "not_observed",
            "evidence": "accepted current .fdb path, save timestamp, and axisymmetric_outboard_nose_cap provenance",
            "requiredBeforeCustomAct": "required_if_installed_extension_cannot_preserve_provenance",
            "note": "A bridge that regenerates geometry but loses source provenance is not acceptable for DOE/RSO.",
        },
        {
            "rowType": "custom_act_scope",
            "name": "minimum_custom_act_bridge",
            "status": "hold",
            "evidence": scope_contract.get("status", ""),
            "requiredBeforeCustomAct": "only_after_confirmed_installed_extension_failure",
            "note": "Fallback scope is thin: expose P1-P13, run CAESES export scripts, preserve gearcase_wall, regenerate SAT/STEP, and never launch mesh/Fluent/RSO.",
        },
        {
            "rowType": "environment",
            "name": "left_cfd_pc_offline_policy",
            "status": "required",
            "evidence": "no internet installs or auth workflows on cfd host",
            "requiredBeforeCustomAct": "offline_bundle_or_existing_install_only",
            "note": "Custom ACT work must use installed ANSYS/ACT tooling and locally transferred artifacts only.",
        },
        {
            "rowType": "solver_gate",
            "name": "mesh_fluent_doe_rso",
            "status": "blocked",
            "evidence": "custom ACT is a Workbench geometry bridge decision only",
            "requiredBeforeCustomAct": "not_applicable",
            "note": "Neither installed ACT nor custom ACT can release CFD/DOE without geometry, domain, mesh, MRF, reporting, and validation gates.",
        },
    ]

    fallback_triggers = [
        "The accepted current .fdb has fresh geometry/domain proof, including smoothNoseRadiusProfile, radiusProfileMatchesIntendedEnvelope, and separated gearcase_wall accounting.",
        "The installed CAESES ACT extension is refreshed on a copied Workbench project from that accepted current source.",
        "A no-solve P1-P13 readback after refresh is missing, stale, or inconsistent with the CAESES manifest.",
        "A no-solve DP replay after refresh fails to regenerate non-empty SAT/STEP geometry.",
        "The refreshed Workbench geometry loses or merges gearcase_wall so Fluent cannot separate installed loads from prop-only KT/KQ/eta.",
        "The failure is recorded in local artifacts without launching Meshing, Fluent, DesignXplorer, optiSLang, or RSO.",
    ]
    fallback_scope = [
        "Expose only the accepted P1-P13 CAESES parameters needed for the installed outboard branch.",
        "Drive CAESES 4.4 as geometry master through FSC/CAESES_crt exports rather than editing the source .fdb from Workbench.",
        "Export SAT/STEP with stable prop wall and gearcase_wall identity for downstream ANSYS geometry/meshing.",
        "Run only on copied Workbench projects until readback and no-solve DP replay are proven.",
        "Remain offline-compatible for the left CFD PC; use existing ANSYS/ACT installs or locally transferred bundles.",
    ]

    report = {
        "status": "CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_READY_HOLD_INSTALLED_ACT_FIRST",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status", ""),
        "currentGeometryProof": current_geometry_proof,
        "installedActPreferred": True,
        "customActAllowedNow": False,
        "customActTriggerStatus": "hold_until_confirmed_installed_extension_failure_after_accepted_gearcase",
        "validatedInstalledBridge": validated_bridge,
        "actRefreshGate": str(ACT_REFRESH),
        "actContinuationGate": str(ACT_CONTINUATION),
        "actScopeContract": str(ACT_SCOPE_CONTRACT),
        "validatedPreGearcaseReadbackStatus": readback_run.get("status", ""),
        "validatedPreGearcaseDpStatus": dp_run.get("status", ""),
        "fallbackTriggers": fallback_triggers,
        "fallbackScope": fallback_scope,
        "rows": rows,
        "industryDecision": (
            "Use the installed CAESES-to-ANSYS ACT extension first because it has already proven no-solve mechanics on copied projects. "
            "A custom ACT/App Builder bridge is an engineering fallback only after accepted post-gearcase geometry proves the installed extension cannot preserve P1-P13, geometry regeneration, gearcase_wall identity, or source/model provenance."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch ACT Fallback Decision Gate - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Decision",
        "",
        report["industryDecision"],
        "",
        "## Current Geometry Proof",
        "",
        f"- Current source evidence fresh: `{current_geometry_proof['currentSourceEvidenceFresh']}`",
        f"- Shape evidence pass: `{current_geometry_proof['shapeEvidencePass']}`",
        f"- Smooth nose radius profile: `{current_geometry_proof['shapeSmoothNoseRadiusProfile']}`",
        f"- Intended profile envelope match: `{current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}`",
        f"- Gearcase separated for load accounting: `{current_geometry_proof['gearcaseSeparatedForLoadAccounting']}`",
        f"- Geometry ready for ACT: `{current_geometry_proof['geometryReadyForAct']}`",
        "",
        "## Custom ACT Trigger Criteria",
        "",
    ]
    lines.extend(f"- {item}" for item in fallback_triggers)
    lines += [
        "",
        "## Minimum Custom ACT Scope",
        "",
    ]
    lines.extend(f"- {item}" for item in fallback_scope)
    lines += [
        "",
        "## Gate Rows",
        "",
        "| Row | Name | Status | Required Before Custom ACT |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| `{md_cell(row['rowType'])}` | `{md_cell(row['name'])}` | `{md_cell(row['status'])}` | `{md_cell(row['requiredBeforeCustomAct'])}` |"
        )
    lines += [
        "",
        "## Industry-Standard Sanity Check",
        "",
        "Keep CAESES 4.4 as geometry master and keep ANSYS/Workbench as the parameter refresh, meshing, solver, and optimization environment. A custom ACT bridge should not replace working native CAESES geometry controls; it should only preserve the same controls and wall identities when the installed extension cannot.",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Current Branch ACT Fallback Decision Gate"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "A generated ACT fallback decision gate now lives at "
            + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
            + "It keeps the installed CAESES ACT extension as the primary bridge and defines custom ACT/App Builder work as a fallback only after accepted post-gearcase geometry proves the installed extension cannot preserve P1-P13 readback, geometry regeneration, `gearcase_wall`, or source/model provenance. "
            + "The gate is no-solve only and keeps Meshing, Fluent, DesignXplorer, optiSLang, and RSO blocked.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
