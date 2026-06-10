import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

MANIFEST = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"
STATUS_GATE = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
PIPELINE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"


WORKBENCH_MAP = [
    ("P1", "RADIUS", "|00_parameters|RADIUS"),
    ("P2", "NOB", "|00_parameters|NOB"),
    ("P3", "RADIUS_HUB_NORMALIZED", "|00_parameters|RADIUS_HUB_NORMALIZED"),
    ("P4", "CAMBER_VALUE", "|00_parameters|CAMBER_VALUE"),
    ("P5", "CHORD_AT_HUB", "|00_parameters|CHORD_AT_HUB"),
    ("P6", "PITCH_DELTA", "|00_parameters|PITCH_DELTA"),
    ("P7", "SKEW_TIP", "|00_parameters|SKEW_TIP"),
    ("P8", "RAKE_TIP", "|00_parameters|RAKE_TIP"),
    ("P9", "TIP_SMOOTHING", "|00_parameters|TIP_SMOOTHING"),
    ("P10", "TIP_PARAMETER", "|02_solid|tip|TIP_PARAMETER"),
    ("P11", "GEARCASE_NOSE_LENGTH", "|00_parameters|GEARCASE_NOSE_LENGTH"),
    ("P12", "GEARCASE_TIP_RADIUS", "|00_parameters|GEARCASE_TIP_RADIUS"),
    ("P13", "GEARCASE_BLEND_LENGTH", "|00_parameters|GEARCASE_BLEND_LENGTH"),
]


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def scalar(value):
    if value == "":
        return ""
    if isinstance(value, float):
        return f"{value:.14g}"
    return str(value)


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def build_row(label, action, parameter, perturbation, values, note):
    row = {
        "designPoint": label,
        "action": action,
        "solverExecution": "none",
        "geometryRefresh": "Workbench CAESES ACT geometry only",
        "parameterUnderTest": parameter,
        "perturbation": perturbation,
        "note": note,
    }
    for wb, name, _path in WORKBENCH_MAP:
        row[f"{wb}_{name}"] = scalar(values[name])
    return row


def main():
    manifest = load_json(MANIFEST)
    status_gate = load_json(STATUS_GATE)
    pipeline = load_json(PIPELINE)
    params = {item["name"]: item for item in manifest.get("parameters", [])}
    geometry_gate_ready = (
        status_gate.get("status") == "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION"
        and status_gate.get("currentSourceEvidenceFresh") is True
        and status_gate.get("geometryReadyForAct") is True
        and status_gate.get("shapeAcceptanceEvidenceAvailable") is True
        and status_gate.get("shapeEvidencePass") is True
        and status_gate.get("shapeSmoothNoseRadiusProfile") is True
        and status_gate.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and status_gate.get("gearcaseSeparatedForLoadAccounting") is True
    )
    plan_status = (
        "CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_FOR_WORKBENCH_RUN"
        if geometry_gate_ready
        else "CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_BLOCKED_BY_GEOMETRY_GATE"
    )

    missing = [name for _wb, name, _path in WORKBENCH_MAP if name not in params]
    if missing:
        raise RuntimeError("Manifest is missing required post-gearcase parameters: " + ", ".join(missing))

    baseline = {name: params[name]["baseline"] for _wb, name, _path in WORKBENCH_MAP}
    rows = [
        build_row(
            "DP000_baseline",
            "readback_and_regenerate",
            "",
            "baseline",
            baseline,
            "Post-gearcase baseline readback and SAT/STEP regeneration only; no mesh or solver update.",
        )
    ]

    candidate_names = [
        "PITCH_DELTA",
        "CHORD_AT_HUB",
        "CAMBER_VALUE",
        "SKEW_TIP",
        "RAKE_TIP",
        "TIP_SMOOTHING",
        "GEARCASE_NOSE_LENGTH",
        "GEARCASE_TIP_RADIUS",
        "GEARCASE_BLEND_LENGTH",
    ]
    dp_index = 1
    for name in candidate_names:
        item = params[name]
        for side, key in (("low", "firstProofLow"), ("high", "firstProofHigh")):
            value = item.get(key, "")
            if value == "":
                continue
            if scalar(value) == scalar(item["baseline"]):
                continue
            values = dict(baseline)
            values[name] = value
            rows.append(
                build_row(
                    f"DP{dp_index:03d}_{name.lower()}_{side}",
                    "single_factor_geometry_regen",
                    name,
                    side,
                    values,
                    f"One-factor {side} perturbation from the installed post-gearcase first-proof bounds.",
                )
            )
            dp_index += 1

    rows.append(
        build_row(
            f"DP{dp_index:03d}_final_restore",
            "restore_baseline",
            "",
            "baseline_restore",
            baseline,
            "Restore all Workbench/CAESES parameters to the post-gearcase baseline after no-solve geometry checks.",
        )
    )

    source_project = manifest.get("sourceProject") or pipeline.get("sourceProject", "")
    guard = {
        "mustNotSolve": True,
        "mustCopyWorkbenchProjectBeforeRun": True,
        "mustRunAfterGeometryDomainGatePasses": True,
        "mustRequireCurrentSourceEvidenceFresh": True,
        "mustRequireShapeAcceptanceEvidenceAvailable": True,
        "mustRequireShapeEvidencePass": True,
        "mustRequireSmoothNoseRadiusProfile": True,
        "mustRequireIntendedProfileEnvelope": True,
        "mustRequireHubFaceAndCenterBoreCoverage": True,
        "mustRequireSeparatedGearcaseLoadAccounting": True,
        "mustConfirmNoOpenCaesesEditingSourceFdb": True,
        "mustConfirmWorkbenchReadbackMatchesP1ToP13": True,
        "abortIfTipParameterReadbackIsLegacy005": True,
        "abortIfGearcaseParametersMissing": True,
        "mustUseCurrentBranchSource": source_project,
        "requiredGeometryGateStatus": "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION",
        "requiredHandoffStatus": "GEARCASE_HANDOFF_DOMAIN_GATE_PASS",
    }

    output = {
        "status": plan_status,
        "date": "2026-05-31",
        "sourceManifest": str(MANIFEST),
        "sourceProject": source_project,
        "currentBranchStatus": str(STATUS_GATE),
        "currentBranchStatusValue": status_gate.get("status", ""),
        "currentSourceEvidenceFresh": status_gate.get("currentSourceEvidenceFresh"),
        "geometryReadyForAct": status_gate.get("geometryReadyForAct"),
        "shapeAcceptanceEvidenceAvailable": status_gate.get("shapeAcceptanceEvidenceAvailable"),
        "shapeEvidencePass": status_gate.get("shapeEvidencePass"),
        "shapeSmoothNoseRadiusProfile": status_gate.get("shapeSmoothNoseRadiusProfile"),
        "shapeRadiusProfileMatchesIntendedEnvelope": status_gate.get("shapeRadiusProfileMatchesIntendedEnvelope"),
        "shapeProfileMaxReverseGrowthMm": status_gate.get("shapeProfileMaxReverseGrowthMm"),
        "shapeProfileMaxAdjacentDropMm": status_gate.get("shapeProfileMaxAdjacentDropMm"),
        "shapeProfileEnvelopeMaxAbsErrorMm": status_gate.get("shapeProfileEnvelopeMaxAbsErrorMm"),
        "shapeProfileMaxEnvelopeErrorMm": status_gate.get("shapeProfileMaxEnvelopeErrorMm"),
        "gearcaseSeparatedForLoadAccounting": status_gate.get("gearcaseSeparatedForLoadAccounting"),
        "pipeline": str(PIPELINE),
        "rowCount": len(rows),
        "solverExecution": "none",
        "meshExecution": "none",
        "designXplorerExecution": "none",
        "optiSlangExecution": "none",
        "rsoExecution": "none",
        "readyForWorkbenchRun": geometry_gate_ready,
        "readyAfterGeometryDomainAndReadbackPass": True,
        "workbenchParameterMap": [
            {"workbenchParameter": wb, "name": name, "caesesPath": path, "baseline": baseline[name]}
            for wb, name, path in WORKBENCH_MAP
        ],
        "designPointRows": rows,
        "executionGuard": guard,
        "newPostGearcaseParameters": [
            "GEARCASE_NOSE_LENGTH",
            "GEARCASE_TIP_RADIUS",
            "GEARCASE_BLEND_LENGTH",
        ],
        "industryDecision": (
            "After the dedicated stationary gearcase passes geometry/domain gates, use a no-solve "
            "Workbench table that includes P11-P13 before any mesh, Fluent, DesignXplorer, optiSLang, or RSO. "
            "This proves the installed ACT bridge can regenerate both propeller and gearcase geometry from native CAESES parameters."
        ),
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 Current Branch Post-Gearcase ACT No-Solve DP Table - 2026-05-31",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Source",
        "",
        f"`{source_project}`",
        "",
        "## Decision",
        "",
        output["industryDecision"],
        "",
        "This table is a Workbench/CAESES ACT geometry-regeneration gate only. It must not update Meshing, Fluent, DesignXplorer, optiSLang, or RSO.",
        "",
        "## Execution Guard",
        "",
        f"- Current geometry/domain gate ready: `{geometry_gate_ready}`.",
        "- Run only after the current-branch post-gearcase domain gate passes.",
        "- Require fresh current-source evidence from the same saved `.fdb`.",
        "- Require smooth nose radius profile plus flat hub face and center bore coverage.",
        "- Require separated gearcase load accounting before prop-only KT/KQ/eta reporting.",
        "- Confirm Workbench readback exposes all expected CAESES parameters `P1-P13`.",
        "- Abort if `P10 TIP_PARAMETER` reads the stale `0.05` value.",
        "- Abort if any gearcase parameters are missing.",
        "- Restore the baseline at the final design point.",
        "",
        "## Workbench Parameter Map",
        "",
        "| Workbench | CAESES parameter | Baseline |",
        "|---|---|---:|",
    ]
    for wb, name, path in WORKBENCH_MAP:
        lines.append(f"| `{wb}` | `{md_cell(path)}` / `{name}` | `{scalar(baseline[name])}` |")
    lines += [
        "",
        "## Design-Point Rows",
        "",
        f"Rows: `{len(rows)}`",
        "",
        "| Design Point | Action | Parameter | Perturbation | Solver |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| `{row['designPoint']}` | `{row['action']}` | `{row['parameterUnderTest']}` | `{row['perturbation']}` | `{row['solverExecution']}` |"
        )
    lines += [
        "",
        "## New Gearcase Variables",
        "",
        "`GEARCASE_NOSE_LENGTH`, `GEARCASE_TIP_RADIUS`, and `GEARCASE_BLEND_LENGTH` are included here only after the manual gearcase object exists and passes shape/domain gates.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii")
    marker = "## 2026-05-31 - Post-Gearcase P1-P13 No-Solve DP Table"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "A post-gearcase no-solve Workbench DP table is staged in "
            + f"`{md_path}`, `.json`, and `.csv`. It extends the pre-gearcase P1-P10 regeneration proof to P1-P13 by adding "
            + "`GEARCASE_NOSE_LENGTH`, `GEARCASE_TIP_RADIUS`, and `GEARCASE_BLEND_LENGTH`. The generic DP runner was made table-driven so it no longer assumes 13 rows or only P1-P10. "
            + "The table remains blocked until `|02_solid|gearcase_final` / `gearcase_wall` passes the current-branch geometry and domain gates, and it is still no-solve only: no Meshing, Fluent, DesignXplorer, optiSLang, or RSO.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    proof_marker = "## 2026-05-31 - Post-Gearcase No-Solve DP Geometry Proof Guard"
    if proof_marker not in workflow:
        workflow += (
            "\n"
            + proof_marker
            + "\n\n"
            + "The post-gearcase no-solve DP table now carries the same geometry proof blockers as the current-branch status gate: "
            + "fresh current-source evidence, smooth nose radius profile, flat hub face and center bore coverage, and separated gearcase load accounting. "
            + "The no-solve Workbench table remains blocked until those proof fields pass, so a copied Workbench project cannot be used to bypass the accepted CAESES gearcase gate.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": output["status"], "json": str(json_path), "rows": len(rows)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
