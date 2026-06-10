import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530"
CURRENT_STATUS = "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
CURRENT_OPERATOR = "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
CURRENT_PIPELINE = "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
PREEDIT_PACKAGE = "CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530.json"


def read_json(name):
    path = PLANS / name
    if not path.exists():
        return {}, str(path)
    return json.loads(path.read_text(encoding="utf-8-sig")), str(path)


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


def gate_row(row_type, name, status, source, evidence, next_action):
    return {
        "rowType": row_type,
        "name": name,
        "status": status,
        "source": source,
        "evidence": evidence,
        "nextAction": next_action,
    }


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def main():
    current_status, current_status_path = read_json(CURRENT_STATUS)
    operator, operator_path = read_json(CURRENT_OPERATOR)
    pipeline, pipeline_path = read_json(CURRENT_PIPELINE)
    preedit, preedit_path = read_json(PREEDIT_PACKAGE)
    handoff, handoff_path = read_json("CAESES44_USER_TIP015_GEARCASE_HANDOFF_UNCHANGED_SKIP_RUN_20260530.json")
    shape, shape_path = read_json("CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.json")
    domain, domain_path = read_json("CAESES44_USER_TIP015_GEARCASE_DOMAIN_PIPELINE_20260530.json")
    act, act_path = read_json("CAESES44_USER_TIP015_ACT_BRIDGE_READINESS_GATE_20260530.json")
    accounting, accounting_path = read_json("CAESES44_USER_TIP015_INSTALLED_LOAD_ACCOUNTING_CONTRACT_20260530.json")
    reporting, reporting_path = read_json("CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.json")
    regression, regression_path = read_json("OPENPROP_REGRESSION_latest.json")

    geometry_ready = shape.get("status") == "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE"
    dedicated_object_proven = bool(shape.get("productionGearcaseObjectPath"))
    domain_ready = False
    reporting_ready = reporting.get("status") == "INSTALLED_MRF_REPORTING_GATE_PASS"
    regression_ready = regression.get("status") == "pass"

    source_project = current_status.get("sourceProject") or operator.get("sourceProject", "")
    stale_base_project = operator.get("staleBaseProject", r"C:\caeses\propeller.fdb")
    current_source_evidence = {
        "latestPostsaveSourceProject": current_status.get("latestPostsaveSourceProject", ""),
        "latestPostsaveFdbLastWriteUtc": current_status.get("latestPostsaveFdbLastWriteUtc", ""),
        "latestPostsaveSourceMatchesCurrentBranch": current_status.get("latestPostsaveSourceMatchesCurrentBranch") is True,
        "latestPostsaveTimestampNewerThanBlockedProbe": current_status.get("latestPostsaveTimestampNewerThanBlockedProbe") is True,
        "postSaveProbeActuallyRan": current_status.get("postSaveProbeActuallyRan") is True,
        "currentSourceEvidenceFresh": current_status.get("currentSourceEvidenceFresh") is True,
    }
    current_geometry_proof = {
        "shapeAcceptanceEvidenceAvailable": current_status.get("shapeAcceptanceEvidenceAvailable") is True,
        "shapeEvidencePass": current_status.get("shapeEvidencePass") is True,
        "shapeSmoothNoseRadiusProfile": current_status.get("shapeSmoothNoseRadiusProfile") is True,
        "shapeRadiusProfileMatchesIntendedEnvelope": current_status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True,
        "shapeProfileMaxReverseGrowthMm": current_status.get("shapeProfileMaxReverseGrowthMm"),
        "shapeProfileMaxAdjacentDropMm": current_status.get("shapeProfileMaxAdjacentDropMm"),
        "shapeProfileEnvelopeMaxAbsErrorMm": current_status.get("shapeProfileEnvelopeMaxAbsErrorMm"),
        "shapeProfileMaxEnvelopeErrorMm": current_status.get("shapeProfileMaxEnvelopeErrorMm"),
        "gearcaseSeparatedForLoadAccounting": current_status.get("gearcaseSeparatedForLoadAccounting") is True,
        "geometryReadyForAct": current_status.get("geometryReadyForAct") is True,
        "readyForMesh": current_status.get("readyForMesh") is True,
        "readyForSolverDoeRso": current_status.get("readyForSolverDoeRso") is True,
        "modelFidelityClass": current_status.get("modelFidelityClass", ""),
        "requiredObjectPath": current_status.get("requiredObjectPath", ""),
        "requiredWallName": current_status.get("requiredWallName", ""),
    }
    next_after_save = (
        current_status.get("nextCommand")
        or pipeline.get("postSaveWrapperCommand")
        or operator.get("postSaveProbeCommand")
        or r"C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
    )
    next_domain = pipeline.get(
        "postShapeDomainWrapperCommand",
        r"C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru",
    )

    rows = [
        gate_row(
            "gate",
            "manual_caeses_geometry",
            "blocked_waiting_for_saved_fdb",
            operator_path,
            operator.get("status", "missing"),
            f"Create/save/close a dedicated |02_solid|gearcase_final body in {source_project}.",
        ),
        gate_row(
            "source_warning",
            "stale_base_fdb",
            "do_not_open_for_current_branch",
            operator_path,
            stale_base_project,
            operator.get("stalePathWarning", "Do not use the stale base file for this current branch."),
        ),
        gate_row(
            "gate",
            "object_path_export",
            "blocked_no_dedicated_gearcase_final",
            current_status_path,
            current_status.get("latestHandoffStatus") or handoff.get("status", "missing"),
            next_after_save,
        ),
        gate_row(
            "gate",
            "current_source_evidence",
            "fresh_current_source" if current_source_evidence["currentSourceEvidenceFresh"] else "not_fresh_current_source",
            current_status_path,
            (
                f"sourceMatchesCurrent={current_source_evidence['latestPostsaveSourceMatchesCurrentBranch']}; "
                f"postsaveLastWriteUtc={current_source_evidence['latestPostsaveFdbLastWriteUtc']}; "
                f"timestampNewer={current_source_evidence['latestPostsaveTimestampNewerThanBlockedProbe']}; "
                f"probeActuallyRan={current_source_evidence['postSaveProbeActuallyRan']}"
            ),
            "Do not promote geometry/domain/ACT/mesh readiness from stale post-save artifacts.",
        ),
        gate_row(
            "gate",
            "shape_acceptance",
            "blocked_until_dedicated_step_exists",
            shape_path,
            shape.get("status", "missing"),
            "Run shape gate only after object-path probe exports gearcase_final STEP/SAT.",
        ),
        gate_row(
            "gate",
            "smooth_nose_radius_profile",
            "pass" if current_geometry_proof["shapeSmoothNoseRadiusProfile"] else "blocked_until_shape_gate_pass",
            current_status_path,
            (
                f"smoothNoseRadiusProfile={current_geometry_proof['shapeSmoothNoseRadiusProfile']}; "
                f"maxReverseGrowthMm={current_geometry_proof['shapeProfileMaxReverseGrowthMm']}; "
                f"maxAdjacentDropMm={current_geometry_proof['shapeProfileMaxAdjacentDropMm']}"
            ),
            "Do not release ACT, mesh, Fluent, DOE, or RSO until the saved gearcase nose has a smooth radius profile.",
        ),
        gate_row(
            "gate",
            "intended_profile_envelope",
            "pass" if current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"] else "blocked_until_shape_gate_pass",
            current_status_path,
            (
                f"radiusProfileMatchesIntendedEnvelope={current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}; "
                f"maxAbsErrorMm={current_geometry_proof['shapeProfileEnvelopeMaxAbsErrorMm']}; "
                f"targetMaxErrorMm={current_geometry_proof['shapeProfileMaxEnvelopeErrorMm']}"
            ),
            "Do not release ACT, mesh, Fluent, DOE, or RSO until the saved gearcase nose matches the intended outboard nose-cone envelope.",
        ),
        gate_row(
            "gate",
            "bore_no_bypass_policy",
            "blocked_until_dedicated_gearcase_final",
            preedit_path,
            (preedit.get("firstCfdBorePolicy") or {}).get("status", "missing"),
            "For the first water-only CFD branch, reject a hub-center bore that remains an open water bypass.",
        ),
        gate_row(
            "gate",
            "hub_face_and_center_bore_coverage",
            "pass" if current_geometry_proof["shapeEvidencePass"] else "blocked_until_shape_gate_pass",
            current_status_path,
            f"shapeEvidencePass={current_geometry_proof['shapeEvidencePass']}; hubBoreProbeRadiusMm={current_status.get('hubBoreProbeRadiusMm')}",
            "Reject geometry that leaves the flat hub face or center bore exposed to bypass flow.",
        ),
        gate_row(
            "gate",
            "stationary_domain",
            "static_ready_not_run",
            domain_path,
            domain.get("status", "missing"),
            next_domain,
        ),
        gate_row(
            "gate",
            "separated_gearcase_load_accounting",
            "pass" if current_geometry_proof["gearcaseSeparatedForLoadAccounting"] else "blocked_until_domain_gate_pass",
            current_status_path,
            f"gearcaseSeparatedForLoadAccounting={current_geometry_proof['gearcaseSeparatedForLoadAccounting']}",
            "Keep gearcase_wall out of prop-only KT/KQ/eta and shaft-torque reports before optimization release.",
        ),
        gate_row(
            "gate",
            "ansys_act_bridge",
            "installed_ready_gearcase_blocked",
            act_path,
            act.get("status", "missing"),
            "Refresh ACT/SAT bridge only after gearcase_final exists and named identifiers are stable.",
        ),
        gate_row(
            "gate",
            "fluent_wall_mesh_yplus",
            "blocked_no_domain_mesh",
            shape_path,
            "No accepted installed gearcase domain/mesh exists.",
            "Recover separate prop wall and gearcase_wall zones, then prove mesh quality and y+.",
        ),
        gate_row(
            "gate",
            "signed_mrf_convergence",
            "blocked_no_installed_mesh",
            reporting_path,
            reporting.get("status", "missing"),
            "Run short signed MRF screen, then convergence continuation only after wall/mesh gates pass.",
        ),
        gate_row(
            "gate",
            "installed_load_accounting",
            "implemented_waiting_for_installed_summary",
            accounting_path,
            accounting.get("status", "missing"),
            "Use prop-only KT/KQ/eta0 and separately report gearcase_wall/full-system axial force.",
        ),
        gate_row(
            "gate",
            "installed_mrf_reporting",
            "blocked_missing_pyfluent_summary",
            reporting_path,
            reporting.get("status", "missing"),
            "Run reporting gate on the first installed-gearcase PyFluent summary.",
        ),
        gate_row(
            "gate",
            "reference_validation",
            "blocked_no_valid_installed_solution",
            "",
            "No validated installed outboard solution exists.",
            "Compare against OpenProp/Wageningen-style reference trends and real operating point checks after convergence.",
        ),
        gate_row(
            "gate",
            "doe_rso",
            "blocked",
            regression_path,
            f"regression={regression.get('status', 'missing')}",
            "Start DOE/RSO only after geometry, domain, wall, mesh, signed-MRF, reporting, and validation gates pass.",
        ),
    ]

    output = {
        "status": "INSTALLED_GEARCASE_READINESS_BLOCKED_WAITING_FOR_DEDICATED_GEARCASE_FINAL",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": stale_base_project,
        "stalePathWarning": operator.get("stalePathWarning", ""),
        "currentSourceEvidence": current_source_evidence,
        "currentGeometryProof": current_geometry_proof,
        "currentBranchStatus": current_status_path,
        "currentBranchPipeline": pipeline_path,
        "preeditPackage": preedit_path,
        "preferredObjectPath": operator.get("preferredObjectPath", "|02_solid|gearcase_final"),
        "requiredWallIdentity": operator.get("requiredWallIdentity", "gearcase_wall"),
        "firstCfdBorePolicy": preedit.get("firstCfdBorePolicy", {}),
        "nextExecutableActionAfterCaesesSave": next_after_save,
        "nextDomainActionAfterShapePass": next_domain,
        "currentBlocker": "No current evidence proves a dedicated stationary |02_solid|gearcase_final export.",
        "readyFlags": {
            "dedicatedObjectProven": dedicated_object_proven,
            "shapeReadyForDomain": geometry_ready,
            "domainReady": domain_ready,
            "installedReportingReady": reporting_ready,
            "regressionPass": regression_ready,
            "currentSourceEvidenceFresh": current_source_evidence["currentSourceEvidenceFresh"],
            "shapeEvidencePass": current_geometry_proof["shapeEvidencePass"],
            "shapeSmoothNoseRadiusProfile": current_geometry_proof["shapeSmoothNoseRadiusProfile"],
            "shapeRadiusProfileMatchesIntendedEnvelope": current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"],
            "gearcaseSeparatedForLoadAccounting": current_geometry_proof["gearcaseSeparatedForLoadAccounting"],
            "readyForDoeRso": False,
        },
        "gates": rows,
        "industryDecision": (
            "The outboard nose cone should be modeled as a smooth stationary gearcase_wall body, "
            "not a rotating hub cap. The first water-only installed branch should close or cover the hub-center bore "
            "so it cannot become an artificial bypass. Propeller KT, KQ, eta0, and shaft torque stay scoped to rotating "
            "propeller walls; gearcase_wall is an installed-system force contribution."
        ),
        "researchBasis": [
            "ITTC open-water procedure keeps propeller thrust/torque coefficient reporting distinct from installation appendage effects.",
            "Fluent MRF practice requires explicit separation of rotating and stationary regions and wall-motion/load reports.",
        ],
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 User TIP0.15 Installed Gearcase Readiness Matrix - Current Branch",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Current Blocker",
        "",
        output["currentBlocker"],
        "",
        "## Source Authority",
        "",
        f"- Active source: `{source_project}`",
        f"- Do not open for this branch: `{stale_base_project}`",
        f"- Current status gate: `{current_status_path}`",
        f"- Required wall identity: `{output['requiredWallIdentity']}`",
        f"- Current-source evidence fresh: `{current_source_evidence['currentSourceEvidenceFresh']}`",
        f"- Shape evidence pass: `{current_geometry_proof['shapeEvidencePass']}`",
        f"- Smooth nose radius profile: `{current_geometry_proof['shapeSmoothNoseRadiusProfile']}`",
        f"- Intended profile envelope match: `{current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}`",
        f"- Gearcase separated for load accounting: `{current_geometry_proof['gearcaseSeparatedForLoadAccounting']}`",
        f"- Latest post-save source matches current branch: `{current_source_evidence['latestPostsaveSourceMatchesCurrentBranch']}`",
        f"- Latest post-save timestamp newer than blocked probe: `{current_source_evidence['latestPostsaveTimestampNewerThanBlockedProbe']}`",
        f"- Post-save probe actually ran: `{current_source_evidence['postSaveProbeActuallyRan']}`",
        "- First-CFD bore policy: close/cover the center bore; no open water bypass unless modeled explicitly.",
        "",
        "## Next Executable Action",
        "",
        "After CAESES is saved and closed with a dedicated `|02_solid|gearcase_final`, run:",
        "",
        "```powershell",
        next_after_save,
        "```",
        "",
        "## Readiness Gates",
        "",
        "| Gate | Status | Evidence | Next Action |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| `{md_cell(row['name'])}` | `{md_cell(row['status'])}` | `{md_cell(row['evidence'])}` | {md_cell(row['nextAction'])} |"
        )
    lines += [
        "",
        "## Industry-Standard Sanity Check",
        "",
        output["industryDecision"],
        "",
        "This means the smooth nose cone is valid for the installed-outboard branch only if it matches the intended profile envelope, remains a separate stationary body with stable `gearcase_wall` identity, and does not leave an unmodeled center-bore water bypass. It should not be merged into `|02_solid|final` or counted in shaft torque.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": output["status"], "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
