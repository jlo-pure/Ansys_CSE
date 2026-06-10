import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
MANUAL_CARD = PLANS / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json"
ACT_REFRESH = PLANS / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.json"
ACT_CONTINUATION = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
ACT_DP_TABLE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "command", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def main():
    status = read_json(STATUS)
    manual_card = read_json(MANUAL_CARD)
    act_refresh = read_json(ACT_REFRESH)
    act_continuation = read_json(ACT_CONTINUATION)
    dp_table = read_json(ACT_DP_TABLE)
    mesh_preflight = read_json(MESH_PREFLIGHT)

    source_project = status.get("sourceProject") or act_continuation.get("sourceProject", "")
    required_object = status.get("requiredObjectPath") or manual_card.get("requiredObjectPath")
    required_wall = status.get("requiredWallName") or manual_card.get("requiredWallName")
    continuation_command = act_continuation.get("continuationCommand", "")
    bridge_refresh_command = act_continuation.get("bridgeRefreshCommand", "")
    readback_command = act_continuation.get("readbackCommand", "")
    dp_table_command = act_continuation.get("dpTableCommand", "")
    parameter_map = dp_table.get("workbenchParameterMap") or []
    row_count = dp_table.get("rowCount", 0)
    geometry_gate_ready = (
        status.get("status") == "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION"
        and status.get("currentSourceEvidenceFresh") is True
        and status.get("geometryReadyForAct") is True
        and status.get("shapeAcceptanceEvidenceAvailable") is True
        and status.get("shapeEvidencePass") is True
        and status.get("shapeSmoothNoseRadiusProfile") is True
        and status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and status.get("gearcaseSeparatedForLoadAccounting") is True
    )
    source_row_status = "pass" if status.get("currentSourceEvidenceFresh") is True else "blocked_until_manual_save"
    geometry_row_status = "pass" if geometry_gate_ready else "blocked_until_fresh_postsave_pass"
    shape_row_status = "pass" if status.get("shapeEvidencePass") is True else "blocked_until_shape_gate_pass"
    smooth_row_status = "pass" if status.get("shapeSmoothNoseRadiusProfile") is True else "blocked_until_shape_gate_pass"
    envelope_row_status = (
        "pass" if status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True else "blocked_until_shape_gate_pass"
    )
    accounting_row_status = (
        "pass" if status.get("gearcaseSeparatedForLoadAccounting") is True else "blocked_until_domain_gate_pass"
    )

    rows = [
        {
            "rowType": "manual_gate",
            "name": "current_geometry_source",
            "status": source_row_status,
            "value": source_project,
            "command": manual_card.get("waitThenRunCommand", status.get("nextCommand", "")),
            "note": f"Save the same .fdb with {required_object} and {required_wall}; stale source evidence must not unlock Workbench.",
        },
        {
            "rowType": "geometry_gate",
            "name": "postsave_domain_gate",
            "status": geometry_row_status,
            "value": "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION + GEARCASE_HANDOFF_DOMAIN_GATE_PASS",
            "command": status.get("nextCommand", ""),
            "note": "Requires same source path, newer .fdb timestamp, and axisymmetric_outboard_nose_cap fidelity evidence.",
        },
        {
            "rowType": "shape_gate",
            "name": "smooth_nose_radius_profile",
            "status": smooth_row_status,
            "value": (
                f"smoothNoseRadiusProfile={status.get('shapeSmoothNoseRadiusProfile')}; "
                f"maxReverseGrowthMm={status.get('shapeProfileMaxReverseGrowthMm')}; "
                f"maxAdjacentDropMm={status.get('shapeProfileMaxAdjacentDropMm')}"
            ),
            "command": status.get("nextCommand", ""),
            "note": "Reject a flat/bluff hub cap; require a smooth axisymmetric outboard-style nose profile before Workbench refresh.",
        },
        {
            "rowType": "shape_gate",
            "name": "intended_profile_envelope",
            "status": envelope_row_status,
            "value": (
                f"radiusProfileMatchesIntendedEnvelope={status.get('shapeRadiusProfileMatchesIntendedEnvelope')}; "
                f"maxAbsErrorMm={status.get('shapeProfileEnvelopeMaxAbsErrorMm')}; "
                f"targetMaxErrorMm={status.get('shapeProfileMaxEnvelopeErrorMm')}"
            ),
            "command": status.get("nextCommand", ""),
            "note": "Reject a visually smooth but off-profile hub fairing; require the intended outboard nose-cone envelope before Workbench refresh.",
        },
        {
            "rowType": "shape_gate",
            "name": "hub_face_and_center_bore_coverage",
            "status": shape_row_status,
            "value": f"shapeEvidencePass={status.get('shapeEvidencePass')}; hubBoreProbeRadiusMm={status.get('hubBoreProbeRadiusMm')}",
            "command": status.get("nextCommand", ""),
            "note": "Reject geometry that leaves the flat hub face or center bore exposed to bypass flow.",
        },
        {
            "rowType": "domain_gate",
            "name": "separated_gearcase_load_accounting",
            "status": accounting_row_status,
            "value": f"gearcaseSeparatedForLoadAccounting={status.get('gearcaseSeparatedForLoadAccounting')}",
            "command": status.get("nextCommand", ""),
            "note": "Keep stationary gearcase_wall out of prop-only KT/KQ/eta and shaft-torque reports.",
        },
        {
            "rowType": "act_gate",
            "name": "installed_extension_bridge_refresh",
            "status": "ready_for_bridge_refresh" if geometry_gate_ready else "blocked_until_geometry_gate_pass",
            "value": act_refresh.get("validatedPreGearcaseWorkbenchBridge", ""),
            "command": bridge_refresh_command,
            "note": "Use the installed CAESES Workbench extension on a copied project; custom ACT remains fallback only.",
        },
        {
            "rowType": "readback_gate",
            "name": "p1_p13_no_solve_readback",
            "status": "ready_after_bridge_refresh" if geometry_gate_ready else "blocked_until_bridge_refresh_pass",
            "value": f"expectedParameterCount={len(parameter_map)}",
            "command": readback_command,
            "note": "Abort if P11-P13 gearcase parameters or regenerated geometry outputs are missing.",
        },
        {
            "rowType": "dp_gate",
            "name": "p1_p13_no_solve_dp_replay",
            "status": "ready_after_readback" if geometry_gate_ready else "blocked_until_readback_pass",
            "value": f"rowCount={row_count}",
            "command": dp_table_command,
            "note": "Replay copied-project geometry regeneration only; restore baseline at the final design point.",
        },
        {
            "rowType": "solver_gate",
            "name": "mesh_fluent_doe_rso",
            "status": "blocked",
            "value": mesh_preflight.get("status", ""),
            "command": "",
            "note": "No Meshing, Fluent, DesignXplorer, optiSLang, or RSO until geometry/domain and ACT no-solve gates pass.",
        },
    ]

    no_solve_guard = {
        "mustNotEditSourceFdb": True,
        "mustCopyWorkbenchProjectBeforeRun": True,
        "mustNotRunMeshing": True,
        "mustNotRunFluent": True,
        "mustNotRunDesignXplorer": True,
        "mustNotRunOptiSlang": True,
        "mustNotRunRso": True,
        "mustUseInstalledActFirst": True,
        "customActFallbackOnly": True,
        "mustRequireCurrentSourceEvidenceFresh": True,
        "mustRequireShapeAcceptanceEvidenceAvailable": True,
        "mustRequireShapeEvidencePass": True,
        "mustRequireSmoothNoseRadiusProfile": True,
        "mustRequireIntendedProfileEnvelope": True,
        "mustRequireHubFaceAndCenterBoreCoverage": True,
        "mustRequireSeparatedGearcaseLoadAccounting": True,
        "mustConfirmWorkbenchReadbackMatchesP1ToP13": True,
        "mustRestoreBaselineAtFinalDesignPoint": True,
    }

    report = {
        "status": (
            "CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_READY_FOR_NO_SOLVE_ACT"
            if geometry_gate_ready
            else "CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_READY_BLOCKED_BY_GEOMETRY_GATE"
        ),
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "geometryReadyForAct": status.get("geometryReadyForAct"),
        "shapeAcceptanceEvidenceAvailable": status.get("shapeAcceptanceEvidenceAvailable"),
        "shapeEvidencePass": status.get("shapeEvidencePass"),
        "shapeSmoothNoseRadiusProfile": status.get("shapeSmoothNoseRadiusProfile"),
        "shapeRadiusProfileMatchesIntendedEnvelope": status.get("shapeRadiusProfileMatchesIntendedEnvelope"),
        "shapeProfileMaxReverseGrowthMm": status.get("shapeProfileMaxReverseGrowthMm"),
        "shapeProfileMaxAdjacentDropMm": status.get("shapeProfileMaxAdjacentDropMm"),
        "shapeProfileEnvelopeMaxAbsErrorMm": status.get("shapeProfileEnvelopeMaxAbsErrorMm"),
        "shapeProfileMaxEnvelopeErrorMm": status.get("shapeProfileMaxEnvelopeErrorMm"),
        "gearcaseSeparatedForLoadAccounting": status.get("gearcaseSeparatedForLoadAccounting"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "modelFidelityClass": act_continuation.get("modelFidelityClass"),
        "manualOperatorCard": str(MANUAL_CARD),
        "actRefreshGate": str(ACT_REFRESH),
        "actContinuationGate": str(ACT_CONTINUATION),
        "actContinuationStatus": act_continuation.get("status"),
        "actNoSolveDpTable": str(ACT_DP_TABLE),
        "actNoSolveDpTableStatus": dp_table.get("status"),
        "postGearcaseNoSolveDpRowCount": row_count,
        "expectedWorkbenchParameterCount": len(parameter_map),
        "workbenchParameterMap": parameter_map,
        "installedActPreferred": act_continuation.get("installedActPreferred") is True,
        "customActFallbackOnly": act_continuation.get("customActFallbackOnly") is True,
        "allowedToRunWorkbenchNow": geometry_gate_ready,
        "noSolveOnly": True,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "continuationCommand": continuation_command,
        "bridgeRefreshCommand": bridge_refresh_command,
        "readbackCommand": readback_command,
        "dpTableCommand": dp_table_command,
        "noSolveGuard": no_solve_guard,
        "rows": rows,
        "industryDecision": (
            "Keep CAESES 4.4 as the geometry master and use the installed CAESES Workbench ACT extension first. "
            "Only after the dedicated stationary gearcase_final/gearcase_wall body passes geometry and domain gates should Workbench be refreshed, "
            "including proof of a smooth nose radius profile, covered hub face/center bore, and separated gearcase load accounting, "
            "and that refresh must be proven by P1-P13 no-solve readback plus no-solve DP replay before any mesh, Fluent, DOE, or RSO release."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch ACT No-Solve Operator Card - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Current Blocker",
        "",
        f"- Source: `{source_project}`",
        f"- Current status: `{report['currentBranchStatus']}`",
        f"- Current source evidence fresh: `{report['currentSourceEvidenceFresh']}`",
        f"- Shape evidence pass: `{report['shapeEvidencePass']}`",
        f"- Smooth nose radius profile: `{report['shapeSmoothNoseRadiusProfile']}`",
        f"- Intended profile envelope match: `{report['shapeRadiusProfileMatchesIntendedEnvelope']}`",
        f"- Gearcase separated for load accounting: `{report['gearcaseSeparatedForLoadAccounting']}`",
        f"- Required object: `{required_object}`",
        f"- Required wall: `{required_wall}`",
        f"- Model fidelity: `{report['modelFidelityClass']}`",
        "",
        "Do not run Workbench ACT until the fresh post-save geometry/domain gate proves the same source `.fdb`, a newer save timestamp, `gearcase_final`, `gearcase_wall`, `axisymmetric_outboard_nose_cap` fidelity, smooth nose radius profile, intended profile-envelope match, flat hub face and center bore coverage, and separated gearcase load accounting.",
        "",
        "## No-Solve Command Order",
        "",
        "```powershell",
        continuation_command,
        bridge_refresh_command,
        readback_command,
        dp_table_command,
        "```",
        "",
        "## Workbench Parameter Map",
        "",
        f"Expected parameters: `{len(parameter_map)}`",
        "",
        "| Workbench | CAESES parameter | Baseline |",
        "|---|---|---:|",
    ]
    for item in parameter_map:
        lines.append(
            "| `{}` | `{}` / `{}` | `{}` |".format(
                item.get("workbenchParameter", ""),
                md_cell(item.get("caesesPath", "")),
                item.get("name", ""),
                item.get("baseline", ""),
            )
        )

    lines += [
        "",
        "## Gate Rows",
        "",
        "| Row | Name | Status |",
        "|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` |")

    lines += [
        "",
        "## No-Solve Guard",
        "",
        "- Work on copied Workbench projects only.",
        "- Do not edit the source `.fdb` from Workbench.",
        "- Require fresh current-source evidence from the same saved `.fdb`.",
        "- Require smooth nose radius profile plus flat hub face and center bore coverage.",
        "- Require separated gearcase load accounting before prop-only KT/KQ/eta reporting.",
        "- Do not run Meshing, Fluent, DesignXplorer, optiSLang, or RSO in this step.",
        "- Abort if Workbench does not expose all `P1-P13` parameters.",
        "- Restore baseline on the final no-solve design point.",
        "",
        "## Industry Decision",
        "",
        report["industryDecision"],
        "",
        "This card is not a solver DOE/RSO release. It is a Workbench/CAESES mechanics proof between accepted CAESES geometry and the later mesh/Fluent preflight gate.",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch ACT No-Solve Operator Card"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "A generated Workbench handoff card now lives at "
                + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + "It stages the installed CAESES ACT bridge refresh, P1-P13 no-solve readback, and P1-P13 no-solve DP replay after the current branch geometry/domain gate passes. "
                + "It keeps Workbench work on copied projects and blocks Meshing, Fluent, DesignXplorer, optiSLang, and RSO until the no-solve mechanics are proven.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
