import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
RUN_DIR = ROOT / "caeses_runs" / "caeses44_goal_postsave_autogate_20260531_001"
AUTOGATE_SUMMARY = RUN_DIR / "postsave_autogate_summary.json"
HANDOFF_SUMMARY = RUN_DIR / "gearcase_handoff_summary.json"
WRAPPER = ROOT / "tools" / "invoke-caeses44-gearcase-postsave-autogate.ps1"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_GEARCASE_POSTSAVE_AUTOGATE_20260531"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fieldnames = ["rowType", "name", "status", "evidence", "nextAction"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def evidence_status(value):
    if value is None:
        return "not_available"
    return "pass" if bool(value) else "fail"


def main():
    autogate = read_json(AUTOGATE_SUMMARY)
    handoff = read_json(HANDOFF_SUMMARY)
    preflight = autogate.get("preflight") or {}
    probe = autogate.get("probe") or {}
    shape_evidence = autogate.get("shapeAcceptanceEvidence") or handoff.get("shapeAcceptanceEvidence") or {}
    status = autogate.get("status", "POSTSAVE_AUTOGATE_REPORT_MISSING_RUN")
    if not shape_evidence:
        unavailable_reason = "shape_acceptance_evidence_missing"
        if autogate.get("handoffStatus") == "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE":
            unavailable_reason = "fdb_unchanged_since_blocked_probe"
        shape_evidence = {
            "status": "not_run",
            "summaryPath": "",
            "evidenceAvailable": False,
            "unavailableReason": unavailable_reason,
            "centerBoreClosedAtRoot": None,
            "rootCenterlineSolid": None,
            "radialEnvelopeCoversHub": None,
            "rootEndCoversHubFace": None,
            "radiusProfileMostlyTapered": None,
            "radiusProfileNoAbruptKink": None,
            "smoothNoseRadiusProfile": None,
            "radiusProfileMatchesIntendedEnvelope": None,
            "modelFidelityClass": "",
            "modelFidelityNotFullLowerUnit": None,
            "radiusProfileMaxReverseGrowthMm": None,
            "radiusProfileMaxAdjacentDropMm": None,
            "radiusProfileEnvelopeMaxAbsErrorMm": None,
            "maxProfileEnvelopeErrorMm": None,
            "radiusProfilePopulatedBinCount": None,
        }
    source_changed = (
        str(preflight.get("fdbLastWriteTimeUtc") or "")
        > str(autogate.get("skipProbeIfFdbUnchangedSinceUtc") or "")
    )

    command = (
        "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-gearcase-postsave-autogate.ps1 "
        "-RunId caeses44_user_tip015_gearcase_postsave_autogate_001 -PassThru"
    )

    rows = [
        {
            "rowType": "wrapper",
            "name": "invoke-caeses44-gearcase-postsave-autogate.ps1",
            "status": "ready",
            "evidence": str(WRAPPER),
            "nextAction": command,
        },
        {
            "rowType": "run",
            "name": "latest_autogate_dry_run",
            "status": status,
            "evidence": str(AUTOGATE_SUMMARY),
            "nextAction": autogate.get("nextAction", ""),
        },
        {
            "rowType": "source",
            "name": "C:\\caeses\\propeller.fdb",
            "status": "changed_since_blocked_probe" if source_changed else "unchanged_since_blocked_probe",
            "evidence": (
                f"fdbLastWriteTimeUtc={preflight.get('fdbLastWriteTimeUtc', '')}; "
                f"skipProbeIfFdbUnchangedSinceUtc={autogate.get('skipProbeIfFdbUnchangedSinceUtc', '')}"
            ),
            "nextAction": "Save CAESES after creating |02_solid|gearcase_final, then rerun autogate.",
        },
        {
            "rowType": "safety",
            "name": "caeses_launch_guard",
            "status": probe.get("status", ""),
            "evidence": str(HANDOFF_SUMMARY),
            "nextAction": "Unchanged files skip before CAESES_crt; changed files proceed through object-path and shape gates.",
        },
        {
            "rowType": "gate",
            "name": "ready_for_workbench_act_continuation",
            "status": "ready" if autogate.get("readyForWorkbenchActContinuation") else "not_ready",
            "evidence": str(AUTOGATE_SUMMARY),
            "nextAction": autogate.get("nextAction", ""),
        },
        {
            "rowType": "gate",
            "name": "ready_for_fluent_mesh",
            "status": "ready" if autogate.get("readyForFluentMeshGate") else "not_ready",
            "evidence": str(AUTOGATE_SUMMARY),
            "nextAction": "Blocked until Workbench ACT no-solve continuation/readback/table gates pass.",
        },
        {
            "rowType": "shape_evidence",
            "name": "center_bore_closed_at_root",
            "status": evidence_status(shape_evidence.get("centerBoreClosedAtRoot")),
            "evidence": shape_evidence.get("summaryPath", ""),
            "nextAction": "Reject the first water-only CFD branch until the hub-center bore is closed or covered by the stationary gearcase.",
        },
        {
            "rowType": "shape_evidence",
            "name": "root_centerline_solid",
            "status": evidence_status(shape_evidence.get("rootCenterlineSolid")),
            "evidence": shape_evidence.get("summaryPath", ""),
            "nextAction": "Require solid material along the hub-root centerline before domain or mesh promotion.",
        },
        {
            "rowType": "shape_evidence",
            "name": "radial_envelope_covers_hub",
            "status": evidence_status(shape_evidence.get("radialEnvelopeCoversHub")),
            "evidence": (
                f"radialMaxMm={shape_evidence.get('radialMaxMm', '')}; "
                f"minRootFaceCoverageRadiusMm={shape_evidence.get('minRootFaceCoverageRadiusMm', '')}"
            ),
            "nextAction": "Require the stationary gearcase root to cover the hub face instead of a skinny shaft bullet.",
        },
        {
            "rowType": "shape_evidence",
            "name": "root_end_covers_hub_face",
            "status": evidence_status(shape_evidence.get("rootEndCoversHubFace")),
            "evidence": (
                f"endRadialMaxMm={shape_evidence.get('endRadialMaxMm', '')}; "
                f"targetCenterBoreClosedAtRoot={shape_evidence.get('targetCenterBoreClosedAtRoot', '')}"
            ),
            "nextAction": "Do not promote geometry that leaves the flat hub face or center bore exposed to water bypass.",
        },
        {
            "rowType": "shape_evidence",
            "name": "radius_profile_mostly_tapered",
            "status": evidence_status(shape_evidence.get("radiusProfileMostlyTapered")),
            "evidence": f"maxReverseGrowthMm={shape_evidence.get('radiusProfileMaxReverseGrowthMm', '')}",
            "nextAction": "Reject a lumpy or reverse-growing nose profile before stationary-domain meshing.",
        },
        {
            "rowType": "shape_evidence",
            "name": "radius_profile_no_abrupt_kink",
            "status": evidence_status(shape_evidence.get("radiusProfileNoAbruptKink")),
            "evidence": f"maxAdjacentDropMm={shape_evidence.get('radiusProfileMaxAdjacentDropMm', '')}",
            "nextAction": "Reject abrupt axial radius drops that would create a non-gearcase-like blunt shoulder.",
        },
        {
            "rowType": "shape_evidence",
            "name": "smooth_nose_radius_profile",
            "status": evidence_status(shape_evidence.get("smoothNoseRadiusProfile")),
            "evidence": f"populatedBins={shape_evidence.get('radiusProfilePopulatedBinCount', '')}",
            "nextAction": "Require smoothNoseRadiusProfile before Workbench ACT refresh, mesh, Fluent, DOE, or RSO.",
        },
        {
            "rowType": "shape_evidence",
            "name": "intended_profile_envelope",
            "status": evidence_status(shape_evidence.get("radiusProfileMatchesIntendedEnvelope")),
            "evidence": (
                f"maxAbsErrorMm={shape_evidence.get('radiusProfileEnvelopeMaxAbsErrorMm', '')}; "
                f"targetMaxErrorMm={shape_evidence.get('maxProfileEnvelopeErrorMm', '')}"
            ),
            "nextAction": "Require the exported gearcase nose to match the intended smooth outboard nose-cone envelope before ACT, mesh, Fluent, DOE, or RSO.",
        },
        {
            "rowType": "shape_evidence",
            "name": "model_fidelity_class",
            "status": "not_available" if not shape_evidence.get("modelFidelityClass") else "available",
            "evidence": shape_evidence.get("modelFidelityClass", ""),
            "nextAction": "Require axisymmetric_outboard_nose_cap evidence before Workbench ACT refresh.",
        },
        {
            "rowType": "shape_evidence",
            "name": "not_full_lower_unit",
            "status": evidence_status(shape_evidence.get("modelFidelityNotFullLowerUnit")),
            "evidence": shape_evidence.get("modelFidelityNotFullLowerUnit"),
            "nextAction": "Do not treat this first branch as a complete lower-unit/skeg/exhaust model.",
        },
        {
            "rowType": "gate",
            "name": "solver_doe_rso",
            "status": "blocked",
            "evidence": str(AUTOGATE_SUMMARY),
            "nextAction": "Require gearcase object, shape, domain, wall labels, mesh/y+, signed MRF, separated reporting, and validation.",
        },
    ]

    report = {
        "status": status,
        "date": "2026-05-31",
        "wrapperPath": str(WRAPPER),
        "latestRunDir": str(RUN_DIR),
        "latestAutogateSummary": str(AUTOGATE_SUMMARY),
        "latestHandoffSummary": str(HANDOFF_SUMMARY),
        "safeDefaultCommand": command,
        "sourceProject": autogate.get("sourceProject", "C:\\caeses\\propeller.fdb"),
        "fdbLastWriteTimeUtc": preflight.get("fdbLastWriteTimeUtc", ""),
        "skipProbeIfFdbUnchangedSinceUtc": autogate.get("skipProbeIfFdbUnchangedSinceUtc", ""),
        "sourceChangedSinceBlockedProbe": source_changed,
        "caesesProcessCount": preflight.get("caesesProcessCount"),
        "pidExists": preflight.get("pidExists"),
        "handoffStatus": autogate.get("handoffStatus", handoff.get("status", "")),
        "probeStatus": probe.get("status", ""),
        "shapeAcceptanceEvidence": shape_evidence,
        "readyForWorkbenchActContinuation": bool(autogate.get("readyForWorkbenchActContinuation")),
        "readyForFluentMeshGate": bool(autogate.get("readyForFluentMeshGate")),
        "workbenchActRequiredBeforeMesh": bool(autogate.get("workbenchActRequiredBeforeMesh", True)),
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": autogate.get(
            "industryDecision",
            "Use the stationary gearcase_wall branch only after object-path, shape, and domain gates pass.",
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 TIP0.15 Gearcase Post-Save Autogate - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Purpose",
        "",
        "This wrapper is the one-command handoff to run after the user saves and closes CAESES with a dedicated stationary gearcase/nose-cone object.",
        "It calls the guarded handoff runner with object-path probing and domain gating enabled, but unchanged `.fdb` files skip before `CAESES_crt.exe` is launched.",
        "",
        "## Command",
        "",
        "```powershell",
        command,
        "```",
        "",
        "## Latest Dry Run",
        "",
        f"- Autogate summary: `{AUTOGATE_SUMMARY}`",
        f"- Handoff summary: `{HANDOFF_SUMMARY}`",
        f"- Source timestamp UTC: `{report['fdbLastWriteTimeUtc']}`",
        f"- Source changed since blocked probe: `{report['sourceChangedSinceBlockedProbe']}`",
        f"- CAESES process count: `{report['caesesProcessCount']}`",
        f"- PID exists: `{report['pidExists']}`",
        "",
        "## Shape Acceptance Evidence",
        "",
        f"- Shape evidence available: `{shape_evidence.get('evidenceAvailable')}`",
        f"- Shape gate status: `{shape_evidence.get('status', '')}`",
        f"- Center bore closed at root: `{shape_evidence.get('centerBoreClosedAtRoot')}`",
        f"- Root centerline solid: `{shape_evidence.get('rootCenterlineSolid')}`",
        f"- Radial envelope covers hub: `{shape_evidence.get('radialEnvelopeCoversHub')}`",
        f"- Root end covers hub face: `{shape_evidence.get('rootEndCoversHubFace')}`",
        f"- Radius profile mostly tapered: `{shape_evidence.get('radiusProfileMostlyTapered')}`",
        f"- Radius profile no abrupt kink: `{shape_evidence.get('radiusProfileNoAbruptKink')}`",
        f"- Smooth nose radius profile: `{shape_evidence.get('smoothNoseRadiusProfile')}`",
        f"- Intended profile envelope match: `{shape_evidence.get('radiusProfileMatchesIntendedEnvelope')}`",
        f"- Max intended-envelope error: `{shape_evidence.get('radiusProfileEnvelopeMaxAbsErrorMm')}` / `{shape_evidence.get('maxProfileEnvelopeErrorMm')}` mm",
        f"- Max radius-profile reverse growth: `{shape_evidence.get('radiusProfileMaxReverseGrowthMm')}`",
        f"- Max adjacent radius-profile drop: `{shape_evidence.get('radiusProfileMaxAdjacentDropMm')}`",
        f"- Model fidelity class: `{shape_evidence.get('modelFidelityClass', '')}`",
        f"- Not full lower-unit/skeg: `{shape_evidence.get('modelFidelityNotFullLowerUnit')}`",
        f"- Evidence unavailable reason: `{shape_evidence.get('unavailableReason', '')}`",
        "",
        "## Gate Summary",
        "",
        "| Row | Name | Status |",
        "|---|---|---|",
    ]
    for row in rows:
        md.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` |")
    md.extend(
        [
            "",
            "## Industry Decision",
            "",
            report["industryDecision"],
            "",
            "Solver DOE/RSO remains blocked until the stationary `gearcase_wall` object, shape, domain, wall-label, mesh/y+, signed-MRF convergence, separated reporting, and validation gates all pass.",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")
    print(json.dumps({"status": report["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))


if __name__ == "__main__":
    main()
