import argparse
import csv
import json
import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS_LATEST = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
PIPELINE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
ACT_CONTINUATION = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
INSTALLED_SAT_SCOPE_PROOF = PLANS / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json"
FIRST_CFD = PLANS / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.json"
SHAPE_GATE = PLANS / "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.json"
REPORTING_GATE = PLANS / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.json"
EXPECTED_SOURCE_PROJECT = r"C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"


def read_json(path):
    if not path or not Path(path).exists():
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def listify(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def status_in(value, *choices):
    return str(value or "") in set(choices)


def nested(data, *keys, default=None):
    cur = data
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def same_path(a, b):
    return os.path.normcase(os.path.normpath(str(a or ""))) == os.path.normcase(os.path.normpath(str(b or "")))


def parse_utc(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        from datetime import datetime

        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def newer_than(value, threshold):
    value_dt = parse_utc(value)
    threshold_dt = parse_utc(threshold)
    if value_dt and threshold_dt:
        return value_dt > threshold_dt
    return bool(value and threshold and str(value) > str(threshold))


def mesh_label_audit_pass(mesh_summary):
    if not mesh_summary:
        return False
    label_audit = mesh_summary.get("labelAudit") or {}
    expected = set(label_audit.get("expectedLabels") or [])
    label_checks = label_audit.get("checks") or {}
    gearcase_expected = "gearcase_wall" in expected or any("gearcase" in label for label in expected)
    if gearcase_expected:
        return all(bool((label_checks.get(label) or {}).get("matched")) for label in expected)
    return False


def mesh_wall_label_pass(mesh_summary):
    return mesh_label_audit_pass(mesh_summary) or mesh_installed_zone_separation_pass(mesh_summary)


def mesh_boundary_layer_scope(mesh_summary):
    scope = nested(mesh_summary, "boundaryLayer", "result", "scope", default={}) or {}
    scope_state = scope.get("state") if isinstance(scope.get("state"), dict) else {}
    return {
        "zoneMode": scope.get("zoneMode", ""),
        "BLRegionList": [str(item) for item in listify(scope.get("BLRegionList") or scope_state.get("BLRegionList"))],
        "CompleteRegionScope": [
            str(item)
            for item in listify(scope.get("CompleteRegionScope") or scope_state.get("CompleteRegionScope"))
        ],
    }


def mesh_boundary_layer_scope_pass(mesh_summary):
    if not mesh_summary:
        return False
    if nested(mesh_summary, "boundaryLayer", "enabled", default=False) is not True:
        return False
    scope = mesh_boundary_layer_scope(mesh_summary)
    scoped = set(scope["BLRegionList"] + scope["CompleteRegionScope"])
    if "rotating_fluid-solid" not in scoped:
        return False
    return not any("gearcase" in zone.lower() or "stationary" in zone.lower() for zone in scoped)


def mesh_surface_original_zones(mesh_summary):
    zones = nested(
        mesh_summary,
        "taskEvidence",
        "Generate the Surface Mesh",
        "Arguments",
        "OriginalZones",
        default=[],
    )
    return [str(zone) for zone in listify(zones)]


def prepared_openwater_domain_mesh(mesh_summary):
    zones = set(mesh_surface_original_zones(mesh_summary))
    required = {"stationary_fluid-solid", "rotating_fluid-solid"}
    return required.issubset(zones)


def mesh_contains_gearcase_solid_zone(mesh_summary):
    return any(zone.startswith("gearcase_solid") for zone in mesh_surface_original_zones(mesh_summary))


def mesh_installed_zone_separation_pass(mesh_summary):
    return prepared_openwater_domain_mesh(mesh_summary) and not mesh_contains_gearcase_solid_zone(mesh_summary)


def mesh_fluid_only_domain_pass(mesh_summary):
    return prepared_openwater_domain_mesh(mesh_summary) and not mesh_contains_gearcase_solid_zone(mesh_summary)


def raw_combined_solid_mesh_attempt(mesh_summary):
    zones = mesh_surface_original_zones(mesh_summary)
    return any(zone.startswith("s02_solid_ansys_installed_export") for zone in zones)


def mesh_transcript_metrics(mesh_summary_path):
    path = Path(mesh_summary_path) if mesh_summary_path else None
    if not path or not path.exists():
        return {
            "transcriptPath": "",
            "cellCount": 0,
            "minOrthogonalQuality": 0.0,
            "cellZoneCount": 0,
            "stairStepLocations": 0,
        }
    transcript_paths = sorted(path.parent.glob("fluent-*.trn"))
    if not transcript_paths:
        return {
            "transcriptPath": "",
            "cellCount": 0,
            "minOrthogonalQuality": 0.0,
            "cellZoneCount": 0,
            "stairStepLocations": 0,
        }
    transcript_path = max(transcript_paths, key=lambda p: p.stat().st_mtime)
    text = transcript_path.read_text(encoding="utf-8", errors="ignore")
    cells_match = re.search(r"(?m)^-+\s+(\d+) cells were created", text)
    quality_match = re.search(r"minimum Orthogonal Quality of:\s+([0-9.]+)", text)
    zones_match = re.search(r"Total Number of Cell Zones\s+:\s+(\d+)", text)
    stair_match = re.search(r"Stair-stepping of all boundary layers occurred at\s+(\d+) locations", text)
    return {
        "transcriptPath": str(transcript_path),
        "cellCount": int(cells_match.group(1)) if cells_match else 0,
        "minOrthogonalQuality": float(quality_match.group(1)) if quality_match else 0.0,
        "cellZoneCount": int(zones_match.group(1)) if zones_match else 0,
        "stairStepLocations": int(stair_match.group(1)) if stair_match else 0,
    }


def mrf_wall_accounting_pass(mrf_summary, reporting_gate):
    if reporting_gate.get("status") == "INSTALLED_MRF_REPORTING_GATE_PASS":
        return True
    boundary = mrf_summary.get("boundaryZoneMap") or {}
    selection = boundary.get("selectionEvidence") or {}
    clean_modes = {"prop_solid_named_walls", "fluent_hub_axis_register_split"}
    if selection and selection.get("propWallSelectionMode") not in clean_modes:
        return False
    reports = mrf_summary.get("reports") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    prop_walls = set(boundary.get("propWalls") or [])
    gearcase_walls = set(boundary.get("gearcaseWalls") or [])
    shaft = set(accounting.get("shaftTorqueSurfaces") or [])
    return bool(gearcase_walls) and gearcase_walls.isdisjoint(prop_walls) and gearcase_walls.isdisjoint(shaft)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh-summary", default=os.environ.get("CAESES_CURRENT_BRANCH_MESH_SUMMARY", ""))
    parser.add_argument("--mrf-summary", default=os.environ.get("CAESES_CURRENT_BRANCH_MRF_SUMMARY", ""))
    parser.add_argument("--out-stem", default=str(OUT_STEM))
    args = parser.parse_args()

    current = read_json(STATUS_LATEST)
    pipeline = read_json(PIPELINE)
    act = read_json(ACT_CONTINUATION)
    installed_proof = read_json(INSTALLED_SAT_SCOPE_PROOF)
    first_cfd = read_json(FIRST_CFD)
    shape_gate = read_json(SHAPE_GATE)
    reporting = read_json(REPORTING_GATE)
    mesh_summary = read_json(args.mesh_summary) if args.mesh_summary else {}
    mrf_summary = read_json(args.mrf_summary) if args.mrf_summary else {}

    model_fidelity = first_cfd.get("modelFidelity") or {}
    source_project = current.get("sourceProject") or pipeline.get("sourceProject") or first_cfd.get("sourceProject", "")
    expected_source_project = (
        act.get("geometryGateRequiresSourceProject")
        or pipeline.get("sourceProject")
        or first_cfd.get("sourceProject")
        or EXPECTED_SOURCE_PROJECT
    )
    required_newer_than_utc = (
        act.get("geometryGateRequiresFdbNewerThanUtc")
        or current.get("sourceProjectLastWriteUtcAtBlockedProbe")
        or pipeline.get("sourceProjectLastWriteUtcAtProbe")
        or ""
    )
    latest_source_utc = (
        current.get("latestPostsaveFdbLastWriteUtc")
        or current.get("sourceProjectLastWriteUtcLatestPreflight")
        or current.get("sourceProjectLastWriteUtcAtProbe")
        or pipeline.get("sourceProjectLastWriteUtcAtProbe")
        or ""
    )
    source_project_match = same_path(source_project, expected_source_project)
    source_timestamp_ready = bool(current.get("latestPostsaveTimestampNewerThanBlockedProbe")) or bool(
        current.get("sourceChangedSinceBlockedProbe")
    ) or newer_than(latest_source_utc, required_newer_than_utc)
    post_save_probe_ran = bool(current.get("postSaveProbeActuallyRan"))
    current_source_evidence_fresh = bool(current.get("currentSourceEvidenceFresh")) or (
        source_project_match and source_timestamp_ready and post_save_probe_ran
    )
    latest_geometry = current.get("latestGeometryStatus") or current.get("latestPostsaveAutogateStatus", "")
    latest_handoff = current.get("latestHandoffStatus") or current.get("handoffStatus", "")
    geometry_domain_ready_raw = current_source_evidence_fresh and (
        current.get("geometryReadyForAct") is True
        or (
            status_in(
                latest_geometry,
                "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION",
                "POSTSAVE_AUTOGATE_READY_FOR_FLUENT_MESH_GATE",
            )
            and latest_handoff == "GEARCASE_HANDOFF_DOMAIN_GATE_PASS"
        )
        or current.get("status") in {
            "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION",
            "CURRENT_BRANCH_STATUS_READY_FOR_MESH",
            "CURRENT_BRANCH_STATUS_READY_FOR_FLUENT_MRF",
        }
    )
    shape_checks = shape_gate.get("checks") or {}
    shape_gate_ready = current_source_evidence_fresh and (
        current.get("shapeEvidencePass") is True
        or shape_gate.get("status") == "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE"
    )
    shape_center_bore_pass = shape_gate_ready and (
        current.get("shapeEvidencePass") is True or shape_checks.get("centerBoreClosedAtRoot") is True
    )
    shape_root_coverage_pass = shape_gate_ready and (
        current.get("shapeEvidencePass") is True or shape_checks.get("rootEndCoversHubFace") is True
    )
    shape_smooth_profile_pass = shape_gate_ready and (
        current.get("shapeSmoothNoseRadiusProfile") is True or shape_checks.get("smoothNoseRadiusProfile") is True
    )
    shape_intended_envelope_pass = shape_gate_ready and (
        current.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        or shape_checks.get("radiusProfileMatchesIntendedEnvelope") is True
    )
    shape_solid_body_pass = shape_gate_ready and (
        current.get("shapeEvidencePass") is True or shape_checks.get("isSolidBody") is True
    )
    geometry_domain_ready = all(
        [
            geometry_domain_ready_raw,
            shape_gate_ready,
            shape_center_bore_pass,
            shape_root_coverage_pass,
            shape_smooth_profile_pass,
            shape_intended_envelope_pass,
            shape_solid_body_pass,
        ]
    )

    domain_wall_groups_separated = geometry_domain_ready and (
        current.get("gearcaseSeparatedForLoadAccounting") is True
        or latest_handoff == "GEARCASE_HANDOFF_DOMAIN_GATE_PASS"
    )
    postgearcase_act_pass = (
        installed_proof.get("status") == "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY"
        and installed_proof.get("combinedInstalledSatExists") is True
        and installed_proof.get("combinedInstalledStepExists") is True
    ) or status_in(
        act.get("status"),
        "CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_PASS",
        "POSTGEARCASE_ACT_CONTINUATION_PASS",
    )
    combined_installed_step_exists = installed_proof.get("combinedInstalledStepExists") is True
    readback_pass = (
        installed_proof.get("readbackPass") is True
        or (postgearcase_act_pass and act.get("postGearcaseReadbackExpectedParameterCount") == 13)
    )
    dp_replay_pass = (
        installed_proof.get("dpTablePass") is True
        or (postgearcase_act_pass and act.get("postGearcaseNoSolveDpRowCount", 0) >= 13)
    )
    model_class_ok = model_fidelity.get("class") == "axisymmetric_outboard_nose_cap" or (
        pipeline.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
    )
    model_not_full = model_fidelity.get("notFullLowerUnit") is True or pipeline.get("notFullLowerUnit") is True
    mesh_exists = bool(mesh_summary.get("volumeMeshExists") or mesh_summary.get("success"))
    prepared_domain_step_imported = prepared_openwater_domain_mesh(mesh_summary)
    mesh_has_gearcase_solid_zone = mesh_contains_gearcase_solid_zone(mesh_summary)
    mesh_fluid_only_domain = mesh_fluid_only_domain_pass(mesh_summary)
    raw_combined_step_attempted = raw_combined_solid_mesh_attempt(mesh_summary)
    transcript_metrics = mesh_transcript_metrics(args.mesh_summary)
    mesh_step_remote_path = str(mesh_summary.get("stepPath") or "")
    mesh_input_strategy = (
        "prepared_openwater_fluid_domain_step"
        if prepared_domain_step_imported
        else "raw_combined_installed_solid_step"
        if raw_combined_step_attempted
        else "pending_prepared_openwater_fluid_domain_step"
    )
    mesh_labels_pass = mesh_wall_label_pass(mesh_summary)
    mesh_bl_scope_pass = mesh_boundary_layer_scope_pass(mesh_summary)
    mesh_orthogonal_quality_pass = (
        transcript_metrics["minOrthogonalQuality"] >= 0.05 if transcript_metrics["minOrthogonalQuality"] else False
    )
    mesh_cell_zone_count_pass = transcript_metrics["cellZoneCount"] == 2 if transcript_metrics["cellZoneCount"] else False
    mesh_stair_step_review_pass = transcript_metrics["stairStepLocations"] <= 10
    mesh_quality_pass = (
        mesh_exists
        and mesh_summary.get("success") is True
        and (not mesh_summary or prepared_domain_step_imported)
        and mesh_orthogonal_quality_pass
        and mesh_cell_zone_count_pass
    )
    mrf_reporting_pass = mrf_wall_accounting_pass(mrf_summary, reporting)
    mrf_summary_provided = bool(mrf_summary)
    mrf_prop_wall_selection_mode = ""
    mrf_prop_wall_selection_named = True
    mrf_prop_wall_selection_repaired = False
    mrf_prop_wall_reporting_clean = True
    if mrf_summary_provided:
        mrf_prop_wall_selection_mode = (
            ((mrf_summary.get("boundaryZoneMap") or {}).get("selectionEvidence") or {}).get("propWallSelectionMode")
            or ""
        )
        mrf_prop_wall_selection_named = mrf_prop_wall_selection_mode == "prop_solid_named_walls"
        mrf_prop_wall_selection_repaired = mrf_prop_wall_selection_mode == "fluent_hub_axis_register_split"
        mrf_prop_wall_reporting_clean = mrf_prop_wall_selection_named or mrf_prop_wall_selection_repaired

    checks = {
        "sourceBranchCurrent": same_path(source_project, EXPECTED_SOURCE_PROJECT),
        "sourceProjectMatchesExpected": source_project_match,
        "sourceTimestampNewerThanBlockedProbe": source_timestamp_ready,
        "postSaveProbeActuallyRan": post_save_probe_ran,
        "currentSourceEvidenceFresh": current_source_evidence_fresh,
        "geometryDomainStatusRaw": geometry_domain_ready_raw,
        "shapeGateReadyForDomain": shape_gate_ready,
        "shapeCenterBoreClosurePass": shape_center_bore_pass,
        "shapeRootCoveragePass": shape_root_coverage_pass,
        "shapeSmoothRadiusProfilePass": shape_smooth_profile_pass,
        "shapeIntendedProfileEnvelopePass": shape_intended_envelope_pass,
        "shapeSolidBodyPass": shape_solid_body_pass,
        "acceptedGeometryDomain": geometry_domain_ready,
        "modelFidelityAxisymmetricNoseCap": model_class_ok,
        "modelFidelityNotFullLowerUnit": model_not_full,
        "domainWallGroupsSeparated": domain_wall_groups_separated,
        "gearcaseWallSeparatedFromPropWalls": domain_wall_groups_separated,
        "workbenchActContinuationPass": postgearcase_act_pass,
        "combinedInstalledStepExists": combined_installed_step_exists,
        "actNoSolveReadbackP1P13": readback_pass,
        "actNoSolveDpReplayP1P13": dp_replay_pass,
        "preparedOpenwaterFluidDomainStepImported": prepared_domain_step_imported,
        "meshFluidOnlyDomainPass": mesh_fluid_only_domain,
        "meshGearcaseSolidZoneAbsent": not mesh_has_gearcase_solid_zone,
        "rawCombinedInstalledSolidStepAttempted": raw_combined_step_attempted,
        "meshBoundaryLayerScopePass": mesh_bl_scope_pass,
        "meshOrthogonalQualityPass": mesh_orthogonal_quality_pass,
        "meshCellZoneCountPass": mesh_cell_zone_count_pass,
        "meshStairStepReviewPass": mesh_stair_step_review_pass,
        "readyForMesh": all(
            [
                geometry_domain_ready,
                domain_wall_groups_separated,
                model_class_ok,
                model_not_full,
                postgearcase_act_pass,
                combined_installed_step_exists,
                readback_pass,
                dp_replay_pass,
            ]
        ),
        "meshGatePass": mesh_quality_pass,
        "meshWallLabelSeparationPass": mesh_labels_pass,
        "readyForFluentMrf": False,
        "mrfPropWallSelectionNamed": mrf_prop_wall_selection_named,
        "mrfPropWallSelectionRepaired": mrf_prop_wall_selection_repaired,
        "mrfPropWallReportingClean": mrf_prop_wall_reporting_clean,
        "installedMrfReportingPass": mrf_reporting_pass,
    }
    checks["readyForFluentMrf"] = all(
        [
            checks["readyForMesh"],
            checks["meshGatePass"],
            checks["meshFluidOnlyDomainPass"],
            checks["meshBoundaryLayerScopePass"],
            checks["meshWallLabelSeparationPass"],
            checks["mrfPropWallReportingClean"],
        ]
    )

    if mesh_has_gearcase_solid_zone and prepared_domain_step_imported:
        status = "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_INSTALLED_SOLID_ZONE"
        decision = (
            "The production open-water mesh contains a meshed gearcase_solid cell zone. "
            "Use the gearcase STEP as a Boolean cutter only, rebuild the prepared domain with "
            "includeGearcaseSolid=false, then remesh before MRF continuation."
        )
    elif (
        checks["meshGatePass"]
        and checks["meshBoundaryLayerScopePass"]
        and checks["meshWallLabelSeparationPass"]
        and mrf_summary_provided
        and not checks["mrfPropWallReportingClean"]
    ):
        status = "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS"
        decision = "The MRF setup audit used rotating-domain fallback for propeller walls; run the controlled Fluent hub-axis label-repair audit or regenerate the mesh with clean named prop_solid blade/hub wall labels before convergence."
    elif checks["readyForFluentMrf"]:
        status = "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        decision = "Mesh and Fluent MRF launch preflight passes for the current installed nose-cap branch; prop-wall reporting is clean for the next converged baseline gate."
    elif checks["readyForMesh"]:
        status = "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH"
        decision = "Geometry/domain and no-solve ACT gates pass; Fluent Meshing may run, but MRF remains blocked until mesh wall labels and quality pass."
    elif not checks["acceptedGeometryDomain"]:
        status = "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_GEOMETRY_DOMAIN"
        decision = "Manual CAESES save plus object-path/shape/domain gate still have not proven gearcase_final and separated gearcase_wall."
    elif not checks["workbenchActContinuationPass"]:
        status = "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_ACT_NOSOLVE"
        decision = "Workbench ACT continuation, P1-P13 readback, and no-solve DP replay must pass before any mesh launch."
    else:
        status = "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_REVIEW"
        decision = "At least one current-branch mesh/Fluent prerequisite is still false."

    rows = []
    for name, value in checks.items():
        rows.append(
            {
                "rowType": "check",
                "name": name,
                "status": "pass" if value else "fail",
                "value": str(value).lower(),
            }
        )
    rows.extend(
        [
            {
                "rowType": "source",
                "name": "current_branch_fdb",
                "status": "recorded",
                "value": source_project,
            },
            {
                "rowType": "wrapper_guard",
                "name": "step_wrapper",
                "status": "requires_preflight",
                "value": r"tools\invoke-openprop-pyfluent-step-smoke.ps1",
            },
            {
                "rowType": "wrapper_guard",
                "name": "mrf_wrapper",
                "status": "requires_preflight",
                "value": r"tools\invoke-openprop-pyfluent-mrf-smoke.ps1",
            },
            {
                "rowType": "legacy_escape",
                "name": "AllowUngatedLegacyPropRun",
                "status": "explicit_only",
                "value": "Use only for old prop-only branches, never for the current gearcase branch.",
            },
        ]
    )

    output = {
        "status": status,
        "date": "2026-05-31",
        "decision": decision,
        "sourceProject": source_project,
        "expectedSourceProject": expected_source_project,
        "sourceProjectLastWriteUtcLatestPreflight": latest_source_utc,
        "sourceProjectLastWriteUtcRequiredAfter": required_newer_than_utc,
        "postSaveProbeActuallyRan": post_save_probe_ran,
        "latestPostsaveAutogateSummary": current.get("latestPostsaveAutogateSummary", ""),
        "currentBranchStatus": str(current.get("status", "")),
        "latestGeometryStatus": latest_geometry,
        "latestHandoffStatus": latest_handoff,
        "shapeGatePath": str(SHAPE_GATE),
        "shapeGateStatus": (
            "CURRENT_STATUS_SHAPE_EVIDENCE_PASS"
            if current.get("shapeEvidencePass") is True
            else shape_gate.get("status", "")
        ),
        "installedSatScopeProof": str(INSTALLED_SAT_SCOPE_PROOF),
        "installedSatScopeProofStatus": installed_proof.get("status", ""),
        "meshSummary": str(args.mesh_summary or ""),
        "mrfSummary": str(args.mrf_summary or ""),
        "meshInputStrategy": mesh_input_strategy,
        "meshInputStepRemotePath": mesh_step_remote_path if prepared_domain_step_imported else "",
        "meshInputStepFileName": Path(mesh_step_remote_path).name if prepared_domain_step_imported else "",
        "meshSurfaceOriginalZones": mesh_surface_original_zones(mesh_summary),
        "meshContainsGearcaseSolidZone": mesh_has_gearcase_solid_zone,
        "meshBoundaryLayerEnabled": nested(mesh_summary, "boundaryLayer", "enabled", default=None),
        "meshBoundaryLayerScope": mesh_boundary_layer_scope(mesh_summary),
        "meshTranscriptMetrics": transcript_metrics,
        "meshVolumeMeshSuccess": mesh_summary.get("volumeMeshSuccess"),
        "meshVolumeMeshPath": mesh_summary.get("volumeMeshPath", ""),
        "rawCombinedInstalledStepRole": (
            "act_and_geometry_export_proof_only_not_production_volume_mesh_input"
        ),
        "modelFidelityClass": "axisymmetric_outboard_nose_cap",
        "notFullLowerUnit": True,
        "checks": checks,
        "requiredWrapperBehavior": {
            "invoke-openprop-pyfluent-step-smoke.ps1": "requires current-source evidence, accepted shape gate including smoothNoseRadiusProfile and radiusProfileMatchesIntendedEnvelope, and readyForMesh unless -AllowUngatedLegacyPropRun is explicit",
            "invoke-openprop-pyfluent-mrf-smoke.ps1": "requires current-source evidence, accepted shape gate including smoothNoseRadiusProfile and radiusProfileMatchesIntendedEnvelope, and CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS unless -AllowUngatedLegacyPropRun is explicit",
        },
        "readyForMesh": checks["readyForMesh"],
        "readyForFluentMrf": checks["readyForFluentMrf"],
        "mrfPropWallSelectionMode": mrf_prop_wall_selection_mode,
        "readyForDoeRso": False,
        "industryDecision": (
            "For the first installed branch, the smooth hub nose cone is a stationary axisymmetric outboard nose-cap body, "
            "not a full lower unit. Industry-standard CFD staging meshes the Boolean-prepared fluid domains only, using the installed solids as cutters rather than meshed load-report solids; "
            "geometry/domain acceptance, no-solve parameter readback, mesh wall-label/y+ evidence, clean prop-wall reporting, converged MRF reporting, and optimization release remain separate gates."
        ),
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 Current Branch Mesh/Fluent Preflight Gate - 2026-05-31",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Scope",
        "",
        "This gate protects the current CAESES 4.4 installed nose-cap branch before any PyFluent Meshing or MRF launch. It requires accepted geometry evidence from the current `.fdb` path with a timestamp newer than the blocked probe, plus a passed shape gate proving a solid body, root coverage, center-bore closure, smooth radius profile, and intended profile-envelope match. It does not run CAESES, Workbench, Fluent, DesignXplorer, optiSLang, or RSO.",
        "",
        "## Checks",
        "",
        "| Check | Result |",
        "|---|---:|",
    ]
    for name, value in checks.items():
        lines.append(f"| `{name}` | `{'PASS' if value else 'FAIL'}` |")
    lines += [
        "",
        "## Wrapper Behavior",
        "",
        "- `tools\\invoke-openprop-pyfluent-step-smoke.ps1` now requires this gate to report current-source evidence, `radiusProfileMatchesIntendedEnvelope`, and `readyForMesh=true`.",
        "- `tools\\invoke-openprop-pyfluent-mrf-smoke.ps1` requires this gate to report current-source evidence, `radiusProfileMatchesIntendedEnvelope`, and `CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS` for convergence runs.",
        "- `tools\\invoke-openprop-pyfluent-mrf-smoke.ps1 -AllowMrfLabelRepairAudit` is limited to zero-iteration setup audits with `-SplitPropWallHubRegister`, `-FastScreeningReports`, and `-SkipCaseDataWrite`.",
        "- `-AllowUngatedLegacyPropRun` is an explicit escape hatch for old prop-only branches only.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        output["industryDecision"],
        "",
        "## Mesh Input Decision",
        "",
        f"- Mesh input strategy: `{mesh_input_strategy}`",
        f"- Prepared fluid-domain STEP: `{output['meshInputStepRemotePath']}`",
        f"- Surface original zones: `{', '.join(output['meshSurfaceOriginalZones'])}`",
        f"- Raw combined installed STEP role: `{output['rawCombinedInstalledStepRole']}`",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")

    workflow = WORKFLOW.read_text(encoding="ascii") if WORKFLOW.exists() else ""
    marker = "## 2026-05-31 - Current Branch Mesh/Fluent Preflight Gate"
    if marker not in workflow:
        workflow += (
            "\n"
            + marker
            + "\n\n"
            + "The current CAESES installed nose-cap branch now has a mesh/Fluent preflight gate in "
            + f"`{md_path}`, `.json`, and `.csv`. The PyFluent STEP and MRF launch wrappers read this gate by default and block unless geometry/domain, ACT P1-P13 no-solve readback, no-solve DP replay, model-fidelity provenance, and wall separation are proven. "
            + "`-AllowUngatedLegacyPropRun` is reserved for old prop-only branches and is not acceptable for the current gearcase/nose-cap branch.\n"
        )
        WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": status, "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
