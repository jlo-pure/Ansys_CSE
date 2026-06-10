import csv
import json
import math
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531"
CURRENT_STATUS = "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
CURRENT_PIPELINE = "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
CURRENT_OPERATOR = "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
PREEDIT_PACKAGE = "CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530.json"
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
    "upgradeGate": "full_lower_unit_geometry_after_axisymmetric_installed_branch_validation",
}


def read_status(file_name):
    path = PLANS / file_name
    if not path.exists():
        return {"status": "missing", "path": str(path)}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return {"status": data.get("status", "unknown"), "path": str(path)}


def read_json(file_name):
    path = PLANS / file_name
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


def recommended_core_count(element_count, elements_per_core=60000, max_cores=12):
    if element_count <= 0:
        return 1
    return max(1, min(max_cores, math.floor(element_count / elements_per_core)))


def gate(name, status, evidence, next_action, note, detail=""):
    return {
        "rowType": "gate",
        "name": name,
        "status": status,
        "evidence": evidence,
        "nextAction": next_action,
        "note": note,
        "detail": detail,
    }


def md_cell(value):
    return str(value).replace("|", r"\|")


def main():
    current_status, current_status_path = read_json(CURRENT_STATUS)
    pipeline, pipeline_path = read_json(CURRENT_PIPELINE)
    operator, operator_path = read_json(CURRENT_OPERATOR)
    preedit, preedit_path = read_json(PREEDIT_PACKAGE)
    postsave = read_status("CAESES44_USER_TIP015_GEARCASE_POSTSAVE_AUTOGATE_20260531.json")
    readiness = read_status("CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530.json")
    domain = read_status("CAESES44_USER_TIP015_GEARCASE_DOMAIN_PIPELINE_20260530.json")
    reporting = read_status("CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.json")
    doe_manifest = read_status("CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json")

    example_elements = 633923
    example_cores = recommended_core_count(example_elements)
    source_project = current_status.get("sourceProject") or pipeline.get("sourceProject") or operator.get("sourceProject", "")
    stale_base_project = operator.get("staleBaseProject", r"C:\caeses\propeller.fdb")
    current_source_evidence = {
        "sourceProjectLastWriteUtcAtBlockedProbe": current_status.get("sourceProjectLastWriteUtcAtBlockedProbe", ""),
        "sourceProjectLastWriteUtcLatestPreflight": current_status.get("sourceProjectLastWriteUtcLatestPreflight", ""),
        "sourceChangedSinceBlockedProbe": current_status.get("sourceChangedSinceBlockedProbe") is True,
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
    }
    post_save_command = (
        current_status.get("nextCommand")
        or pipeline.get("postSaveWrapperCommand")
        or r"C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
    )

    rows = [
        {
            "rowType": "model_fidelity",
            "name": "axisymmetric_outboard_nose_cap",
            "status": "required_for_first_cfd",
            "evidence": "CAESES gearcase_final shape gate",
            "nextAction": "Model a smooth axisymmetric nose cap/bullet first; do not claim a full lower-unit/skeg simulation yet.",
            "note": MODEL_FIDELITY["description"],
            "detail": "; ".join(MODEL_FIDELITY["notModeled"]),
        },
        gate(
            "manual_caeses_save",
            "blocked_waiting_for_user_save",
            source_project,
            "Save and close CAESES only after a dedicated |02_solid|gearcase_final solid exists with gearcase_wall identity.",
            "Do not spend CAESES/ANSYS license time on an unchanged .fdb.",
        ),
        gate(
            "stale_base_fdb",
            "do_not_open_for_current_branch",
            operator_path,
            operator.get("stalePathWarning", "Do not use the stale base file for this current branch."),
            "Current CFD gates must use the active tip014/smooth020 branch.",
            stale_base_project,
        ),
        gate(
            "postsave_autogate",
            current_status.get("status", postsave["status"]),
            current_status_path,
            post_save_command,
            "Runs object-path probe, shape gate, and stationary-domain gate only after the .fdb timestamp changes.",
        ),
        gate(
            "current_source_evidence",
            "pass" if current_source_evidence["currentSourceEvidenceFresh"] else "blocked_until_current_postsave_probe",
            current_status_path,
            "Accept downstream geometry only when the latest post-save artifact matches the active .fdb, is newer than the blocked probe, and proves the probe actually ran.",
            "Prevents stale ready-looking artifacts from copied branches from unlocking mesh, Fluent, DOE, or RSO.",
            (
                f"sourceMatchesCurrent={current_source_evidence['latestPostsaveSourceMatchesCurrentBranch']}; "
                f"postsaveTimestampNewer={current_source_evidence['latestPostsaveTimestampNewerThanBlockedProbe']}; "
                f"probeActuallyRan={current_source_evidence['postSaveProbeActuallyRan']}"
            ),
        ),
        gate(
            "accepted_gearcase_domain",
            "blocked_until_postsave_autogate_passes",
            domain["path"],
            "Promote only a domain summary with propeller walls and stationary gearcase_wall labels recovered.",
            "The smooth nose cone belongs in the stationary domain; propeller walls remain the rotating MRF body.",
        ),
        gate(
            "smooth_nose_radius_profile",
            "pass" if current_geometry_proof["shapeSmoothNoseRadiusProfile"] else "blocked_until_shape_gate_pass",
            current_status_path,
            "Require smoothNoseRadiusProfile from the accepted current-branch shape gate before meshing.",
            "Do not accept a flat/bluff hub cap as the installed outboard nose.",
            (
                f"smoothNoseRadiusProfile={current_geometry_proof['shapeSmoothNoseRadiusProfile']}; "
                f"maxReverseGrowthMm={current_geometry_proof['shapeProfileMaxReverseGrowthMm']}; "
                f"maxAdjacentDropMm={current_geometry_proof['shapeProfileMaxAdjacentDropMm']}"
            ),
        ),
        gate(
            "intended_profile_envelope",
            "pass" if current_geometry_proof["shapeRadiusProfileMatchesIntendedEnvelope"] else "blocked_until_shape_gate_pass",
            current_status_path,
            "Require radiusProfileMatchesIntendedEnvelope from the accepted current-branch shape gate before meshing.",
            "Do not accept a visually smooth gearcase nose that misses the intended outboard nose-cone envelope.",
            (
                f"radiusProfileMatchesIntendedEnvelope={current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}; "
                f"maxAbsErrorMm={current_geometry_proof['shapeProfileEnvelopeMaxAbsErrorMm']}; "
                f"targetMaxErrorMm={current_geometry_proof['shapeProfileMaxEnvelopeErrorMm']}"
            ),
        ),
        gate(
            "bore_no_bypass_gate",
            "blocked_until_shape_and_domain_pass",
            preedit_path,
            "Reject the installed geometry if the hub-center bore is an open water bypass in the first water-only CFD branch.",
            "Open bore/exhaust/shaft leakage can be added later only as an explicit installed-system physics feature.",
        ),
        gate(
            "separated_gearcase_load_accounting",
            "pass" if current_geometry_proof["gearcaseSeparatedForLoadAccounting"] else "blocked_until_domain_gate_pass",
            current_status_path,
            "Require gearcase_wall to be separated from prop coefficient and shaft-torque reports before optimization.",
            "Installed-system loads can include gearcase_wall, but prop-only KT/KQ/eta must not.",
            f"gearcaseSeparatedForLoadAccounting={current_geometry_proof['gearcaseSeparatedForLoadAccounting']}",
        ),
        gate(
            "mesh_wall_label_gate",
            "blocked_until_accepted_domain",
            r"C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-step-smoke.ps1",
            "Run the current-branch mesh/Fluent preflight gate, then generate the installed mesh from the accepted domain and reject missing or merged prop/gearcase wall labels.",
            "No Fluent Meshing or MRF solve should start without accepted geometry/domain, ACT P1-P13 readback, no-solve DP replay, model-fidelity provenance, and separated gearcase_wall evidence.",
        ),
        gate(
            "mesh_quality_yplus_gate",
            "blocked_until_mesh_exists",
            r"C:\AI_projects\Ansys_CSE\tools\build-caeses44-blade-full-prop-acceptance-gate.py",
            "Require no negative volumes, valid boundary-layer/wall-treatment evidence, and y+ reporting before reading loads.",
            "For high-Re wall-function screening, keep y+ in the documented wall-function range; reserve near-wall SST for final validation.",
        ),
        gate(
            "first_signed_mrf_smoke",
            "blocked_until_mesh_quality_yplus_passes",
            r"C:\AI_projects\Ansys_CSE\tools\invoke-openprop-pyfluent-mrf-smoke.ps1",
            "Run a guarded installed MRF smoke with gearcase wall tokens enabled, signed coefficients, and load monitors recorded.",
            "Use the 15x23P operating point and the element-count CPU rule; do not use 25-iteration transient startup values as acceptance data.",
        ),
        gate(
            "convergence_gate",
            "blocked_until_first_smoke_runs",
            r"C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs",
            "Continue the same case until thrust, torque, residuals, and mass imbalance are flat enough to read KT/KQ/eta.",
            "The earlier eta>1 failure mode must be treated as unconverged until monitors prove a plateau.",
        ),
        gate(
            "installed_reporting_gate",
            reporting["status"],
            reporting["path"],
            r"C:\AI_projects\Ansys_CSE\tools\build-caeses44-installed-gearcase-mrf-reporting-gate.py --mrf-summary <summary.json>",
            "Verify prop-only KT/KQ/eta and shaft torque exclude gearcase_wall while full-system axial force reports include it separately.",
            "This is the installed outboard accounting split required before any optimization ranking.",
        ),
        gate(
            "reference_validation_gate",
            "blocked_until_converged_mrf_and_reporting_pass",
            "OpenProp/Wageningen-style reference comparison",
            "Compare the converged 15x23P installed/open-water branch against a plausible reference band before DOE/RSO.",
            "Converged does not automatically mean physically correct.",
        ),
        gate(
            "doe_rso_release",
            "blocked",
            doe_manifest["path"],
            "Release only tight first-proof CAESES parameters after geometry, domain, mesh, y+, signed MRF, reporting, and validation gates pass.",
            "Workbench/DesignXplorer/optiSLang can prove geometry regeneration now; solver DOE stays blocked.",
        ),
    ]

    contract = {
        "status": "GEARCASE_FIRST_CFD_RUN_CONTRACT_READY_WAITING_FOR_ACCEPTED_GEOMETRY",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": stale_base_project,
        "stalePathWarning": operator.get("stalePathWarning", ""),
        "currentSourceEvidence": current_source_evidence,
        "currentGeometryProof": current_geometry_proof,
        "requiredGeometry": {
            "objectPath": r"|02_solid|gearcase_final",
            "wallIdentity": "gearcase_wall",
            "role": "stationary outboard nose-cone/gearcase fairing",
            "modelFidelityClass": MODEL_FIDELITY["class"],
            "notFullLowerUnit": True,
            "boreFlowPathPolicy": (preedit.get("firstCfdBorePolicy") or {}).get(
                "status", "closed_or_covered_for_water_only_branch"
            ),
            "rejectOpenBoreWaterBypass": True,
            "requiresSmoothNoseRadiusProfile": True,
            "requiresIntendedProfileEnvelope": True,
            "requiresSeparatedGearcaseLoadAccounting": True,
            "gearcaseScaleRadiusPolicy": "radial envelope >= 0.90 * hubRadius for first installed branch",
            "propellerWallPolicy": "Propeller KT, KQ, eta0, and shaft torque stay on rotating propeller walls only.",
        },
        "modelFidelity": MODEL_FIDELITY,
        "prerequisiteStatus": {
            "currentBranchStatus": {"status": current_status.get("status", "missing"), "path": current_status_path},
            "currentBranchPipeline": {"status": pipeline.get("status", "missing"), "path": pipeline_path},
            "preeditPackage": {"status": preedit.get("status", "missing"), "path": preedit_path},
            "postsaveAutogate": postsave,
            "readinessMatrix": readiness,
            "domainPipeline": domain,
            "installedReporting": reporting,
            "doeManifest": doe_manifest,
        },
        "cpuRule": {
            "formula": "min(12, max(1, floor(element_count / 60000)))",
            "elementsPerCore": 60000,
            "maxCores": 12,
            "exampleElementCount": example_elements,
            "exampleCoreCount": example_cores,
        },
        "operatingPoint": {
            "name": "outboard_15x23_29mph_1520rpm",
            "diameterM": 0.381,
            "pitchIn": 23,
            "propRpm": 1520,
            "advanceSpeedMph": 29,
            "advanceSpeedMS": 12.96376,
            "gearRatio": 2.5,
            "engineRpm": 3800,
        },
        "firstCfdBorePolicy": preedit.get("firstCfdBorePolicy", {}),
        "standardBasis": preedit.get("standardBasis", []),
        "gates": rows,
        "readyForFluentMeshGate": False,
        "readyForFirstMrfRun": False,
        "readyForDoeRso": False,
        "industryDecision": (
            "A smooth outboard-style nose cone is the right geometry direction, but it must be modeled as a separate stationary "
            "gearcase_wall body. For the first water-only CFD branch this is an axisymmetric gearcase-emulating nose cap, not a full lower-unit/skeg, and the center bore must be covered/closed so it cannot create "
            "an artificial water bypass. Prop-only KT/KQ/eta and shaft torque remain scoped to the rotating propeller walls; "
            "the gearcase is reported separately as an installed-system contribution."
        ),
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(contract, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 TIP0.15 Gearcase First CFD Run Contract - 2026-05-31",
        "",
        f"Status: `{contract['status']}`",
        "",
        "## Decision",
        "",
        contract["industryDecision"],
        "",
        "The hub can keep its flat-face/outboard-style geometry for the propeller body, but the upstream fairing/nose cone must be a dedicated stationary BRep/solid exported as `gearcase_wall`. This prevents the fairing from contaminating propeller shaft torque while still letting the installed-system force be reported.",
        "",
        "## Model Fidelity",
        "",
        f"Fidelity class: `{MODEL_FIDELITY['class']}`.",
        "",
        "This first CFD branch is a smooth axisymmetric outboard gearcase-emulating nose cap at the propeller hub. It is not yet a complete lower-unit/skeg, anti-ventilation-plate, exhaust-flow, or shaft-leakage model.",
        "",
        "## CPU Rule",
        "",
        "`cores = min(12, max(1, floor(element_count / 60000)))`",
        "",
        f"Example: `{example_elements} / 60000 = {example_elements / 60000:.3f}`, so use `{example_cores}` cores.",
        "",
        "## Required Geometry",
        "",
        f"- CAESES source: `{contract['sourceProject']}`",
        f"- Do not open for this branch: `{stale_base_project}`",
        f"- Current-source evidence fresh: `{current_source_evidence['currentSourceEvidenceFresh']}`",
        f"- Shape evidence pass: `{current_geometry_proof['shapeEvidencePass']}`",
        f"- Smooth nose radius profile: `{current_geometry_proof['shapeSmoothNoseRadiusProfile']}`",
        f"- Intended profile envelope match: `{current_geometry_proof['shapeRadiusProfileMatchesIntendedEnvelope']}`",
        f"- Gearcase separated for load accounting: `{current_geometry_proof['gearcaseSeparatedForLoadAccounting']}`",
        f"- Latest post-save source matches current branch: `{current_source_evidence['latestPostsaveSourceMatchesCurrentBranch']}`",
        f"- Latest post-save timestamp newer than blocked probe: `{current_source_evidence['latestPostsaveTimestampNewerThanBlockedProbe']}`",
        f"- Post-save probe actually ran: `{current_source_evidence['postSaveProbeActuallyRan']}`",
        "- Gearcase object path: `|02_solid|gearcase_final`",
        "- Required wall identity: `gearcase_wall`",
        "- Model fidelity: `axisymmetric_outboard_nose_cap`; not a complete lower-unit/skeg model.",
        "- First-CFD bore policy: close or cover the hub-center bore; no open water bypass unless exhaust/shaft leakage is explicitly modeled.",
        "- Gearcase body scale: radial envelope at least `0.90 * hubRadius` for the baseline installed branch.",
        "- Prop-only load policy: KT/KQ/eta and shaft torque exclude `gearcase_wall`.",
        "",
        "## Execution Sequence",
        "",
        "| Gate | Status | Next Action |",
        "|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| `{row['name']}` | `{row['status']}` | {md_cell(row['nextAction'])} |")
    lines.extend(
        [
            "",
            "## Rejection Rules",
            "",
            "- Reject an unchanged `.fdb` before launching CAESES.",
            "- Reject stale geometry evidence unless the post-save artifact matches the active `.fdb`, is newer than the blocked probe, and proves the probe actually ran.",
            "- Reject surface-only or diagnostic exports; `gearcase_final` must import as a real solid/body.",
            "- Reject an open through-hub water bypass for the first water-only installed branch.",
            "- Reject a saved gearcase nose that lacks `smoothNoseRadiusProfile` proof.",
            "- Reject a saved gearcase nose that lacks `radiusProfileMatchesIntendedEnvelope` proof.",
            "- Reject optimization release unless `gearcase_wall` is separated from prop-only KT/KQ/eta and shaft torque.",
            "- Reject PyFluent launch unless the current-branch mesh/Fluent preflight gate passes the requested stage.",
            "- Reject any mesh where `gearcase_wall` is merged into rotating propeller wall sets.",
            "- Reject 25-iteration startup loads as physics evidence; read KT/KQ/eta only after load monitors flatten.",
            "- Keep solver DOE/RSO blocked until geometry, domain, wall-label, mesh/y+, signed-MRF, separated-reporting, and validation gates pass.",
            "",
            "## Command Anchor",
            "",
        "```powershell",
            post_save_command,
        "```",
        ]
    )
    md_path.write_text("\n".join(lines) + "\n", encoding="ascii")
    print(json.dumps({"status": contract["status"], "json": str(json_path)}, indent=2))


if __name__ == "__main__":
    main()
