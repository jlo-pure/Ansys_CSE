import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_CONFORMAL_INTERFACE_AUDIT_GATE_20260604"

FRESH_AUDIT = (
    POST_ROOT
    / "caeses44_current_branch_conformal_interface_audit_fresh_zero_20260604_002"
    / "caeses44_conformal_interface_audit_summary.json"
)
INVALID_AUDIT = (
    POST_ROOT
    / "caeses44_current_branch_conformal_interface_audit_farfield_pressureoutlet_lowomega010_iter001_20260604_001"
    / "caeses44_conformal_interface_audit_summary.json"
)
PATCHED_CASEDATA_REPLAY = (
    MRF_ROOT
    / "caeses44_current_branch_report_wallonly_patch_replay_farfield_lowomega010_20260604_001"
    / "openprop_pyfluent_mrf_summary.json"
)
PATCHED_MESH_ZERO_REPLAY = (
    MRF_ROOT
    / "caeses44_current_branch_report_wallonly_patch_mesh_zero_20260604_001"
    / "openprop_pyfluent_mrf_summary.json"
)
MRF_RUNNER = ROOT / "tools" / "run-openprop-pyfluent-mrf-smoke.py"
AUDIT_RUNNER = ROOT / "tools" / "run-caeses44-current-branch-conformal-interface-audit.py"
AUDIT_WRAPPER = ROOT / "tools" / "invoke-caeses44-current-branch-conformal-interface-audit.ps1"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def surface_row(summary, surface):
    for row in summary.get("surfaceRows") or []:
        if row.get("surface") == surface:
            return row
    return {}


def accounting(summary):
    return ((summary.get("reports") or {}).get("installedLoadAccounting") or {})


def report_group_surfaces(summary, group):
    return (((summary.get("reports") or {}).get("installedWallGroupReports") or {}).get(group) or {}).get("surfaces") or []


def topology_gate(summary):
    return accounting(summary).get("installedLoadTopologyGate") or {}


def file_contains(path, token):
    return path.exists() and token in path.read_text(encoding="utf-8", errors="replace")


def main():
    fresh = read_json(FRESH_AUDIT)
    invalid = read_json(INVALID_AUDIT)
    patched_case = read_json(PATCHED_CASEDATA_REPLAY)
    patched_mesh = read_json(PATCHED_MESH_ZERO_REPLAY)

    fresh_2 = surface_row(fresh, "rotating_fluid-solid-stationary_fluid-solid_2")
    fresh_3 = surface_row(fresh, "rotating_fluid-solid-stationary_fluid-solid_3")
    invalid_3 = surface_row(invalid, "rotating_fluid-solid-stationary_fluid-solid_3")
    mesh_acc = accounting(patched_mesh)
    case_acc = accounting(patched_case)

    mrf_patch_present = all(
        [
            file_contains(MRF_RUNNER, "filter_report_wall_surfaces"),
            file_contains(MRF_RUNNER, "excludedNonWallGearcaseReportSurfaces"),
            file_contains(MRF_RUNNER, "rawGearcaseWallSurfaces"),
        ]
    )
    audit_tools_present = AUDIT_RUNNER.exists() and AUDIT_WRAPPER.exists()
    fresh_pass = (
        fresh.get("status") == "CONFORMAL_INTERFACE_AUDIT_PASS_CONNECTIVITY_CLASSIFIED"
        and fresh_2.get("boundaryType") == "interior"
        and fresh_3.get("boundaryType") == "interior"
    )
    invalid_classified = (
        invalid.get("status") == "CONFORMAL_INTERFACE_AUDIT_CLASSIFIED_INVALID_INSTALLED_REPORT_SURFACE"
        and invalid_3.get("boundaryType") == "interior"
        and invalid_3.get("surfaceClass") == "invalid_installed_report_surface"
    )
    mesh_replay_pass = (
        patched_mesh.get("success") is True
        and int(patched_mesh.get("iterations") or 0) == 0
        and topology_gate(patched_mesh).get("pass") is True
        and "rotating_fluid-solid-stationary_fluid-solid_3" not in (mesh_acc.get("gearcaseWallSurfaces") or [])
        and "rotating_fluid-solid-stationary_fluid-solid_3" not in (mesh_acc.get("fullSystemAxialForceSurfaces") or [])
        and "rotating_fluid-solid:1-stationary_fluid-solid_336" in (mesh_acc.get("gearcaseWallSurfaces") or [])
    )
    case_replay_non_authoritative = (
        patched_case.get("success") is True
        and int(patched_case.get("iterations") or 0) == 0
        and topology_gate(patched_case).get("mode") == "missing_requested_installed_wall_surfaces"
    )

    if fresh_pass and invalid_classified and mesh_replay_pass and mrf_patch_present:
        status = "CURRENT_BRANCH_CONFORMAL_INTERFACE_AUDIT_PASS_REPORTING_PATCHED"
        next_gate = "bounded_pressure_control_stabilization_ab"
        decision = (
            "The conformal rotor/stator zones are interior surfaces, not walls. The bad `_3` gearcase-load inclusion "
            "was a report-selection artifact, and the MRF runner now filters installed load reports to physical wall "
            "zones. A patched zero-iteration setup from the current mesh recovered only gearcase wall `_336` and passed "
            "installed-load topology. Continue to the next bounded pressure-control stabilization A/B; do not run "
            "unbounded convergence yet."
        )
        next_command = (
            "Expose explicit pressure-control/relaxation/CFL controls in the MRF runner if needed, then run one "
            "bounded zero/one-iteration A/B from the current mesh with wall-only installed reporting. Accept only if "
            "pressure scale, prop-only KT/KQ/eta, mass balance, and wall groups are physically plausible."
        )
    else:
        status = "CURRENT_BRANCH_CONFORMAL_INTERFACE_AUDIT_BLOCKED_REVIEW"
        next_gate = "review_conformal_interface_audit_outputs"
        decision = (
            "The conformal-interface/reporting audit did not satisfy all automatic checks; review the audit summaries "
            "before any more Fluent iterations."
        )
        next_command = "Review the conformal audit summaries and patched replay accounting before any Fluent iterations."

    rows = [
        {
            "rowType": "tooling",
            "name": "audit_tools",
            "status": "pass" if audit_tools_present else "blocked",
            "value": f"runner={AUDIT_RUNNER.exists()}, wrapper={AUDIT_WRAPPER.exists()}",
            "limit": "runner and wrapper exist",
            "note": str(AUDIT_RUNNER),
        },
        {
            "rowType": "audit",
            "name": "fresh_zero_conformal_interiors",
            "status": "pass" if fresh_pass else "blocked",
            "value": (
                f"_2 type={fresh_2.get('boundaryType')}, class={fresh_2.get('surfaceClass')}; "
                f"_3 type={fresh_3.get('boundaryType')}, class={fresh_3.get('surfaceClass')}"
            ),
            "limit": "_2 and _3 must be interior, not wall",
            "note": str(FRESH_AUDIT),
        },
        {
            "rowType": "audit",
            "name": "invalid_report_surface_classification",
            "status": "pass" if invalid_classified else "blocked",
            "value": (
                f"_3 type={invalid_3.get('boundaryType')}, class={invalid_3.get('surfaceClass')}, "
                f"membership={invalid_3.get('sourceMembership')}"
            ),
            "limit": "_3 classified as non-wall installed report artifact",
            "note": str(INVALID_AUDIT),
        },
        {
            "rowType": "patch",
            "name": "wall_only_installed_reporting_patch",
            "status": "pass" if mrf_patch_present else "blocked",
            "value": str(MRF_RUNNER),
            "limit": "MRF runner filters installed reporting surfaces by boundary type",
            "note": "Patch records raw gearcase surfaces and excluded non-wall report surfaces.",
        },
        {
            "rowType": "verification",
            "name": "patched_mesh_zero_replay",
            "status": "pass" if mesh_replay_pass else "blocked",
            "value": (
                f"gearcase={mesh_acc.get('gearcaseWallSurfaces')}, "
                f"fullSystem={mesh_acc.get('fullSystemAxialForceSurfaces')}, "
                f"topologyPass={topology_gate(patched_mesh).get('pass')}"
            ),
            "limit": "mesh-zero replay recovers physical gearcase `_336` only and passes topology",
            "note": str(PATCHED_MESH_ZERO_REPLAY),
        },
        {
            "rowType": "verification",
            "name": "patched_case_data_replay",
            "status": "warning" if case_replay_non_authoritative else "review",
            "value": (
                f"gearcase={case_acc.get('gearcaseWallSurfaces')}, "
                f"mode={topology_gate(patched_case).get('mode')}"
            ),
            "limit": "case-data replay is diagnostic only; production setup starts from mesh",
            "note": str(PATCHED_CASEDATA_REPLAY),
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "before any convergence continuation",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "freshAuditSummaryPath": str(FRESH_AUDIT),
        "invalidAuditSummaryPath": str(INVALID_AUDIT),
        "patchedCaseDataReplaySummaryPath": str(PATCHED_CASEDATA_REPLAY),
        "patchedMeshZeroReplaySummaryPath": str(PATCHED_MESH_ZERO_REPLAY),
        "auditToolsPresent": audit_tools_present,
        "mrfPatchPresent": mrf_patch_present,
        "freshConformalInteriorPass": fresh_pass,
        "invalidReportSurfaceClassified": invalid_classified,
        "patchedMeshZeroReplayPass": mesh_replay_pass,
        "patchedCaseDataReplayNonAuthoritative": case_replay_non_authoritative,
        "patchedMeshGearcaseWallSurfaces": mesh_acc.get("gearcaseWallSurfaces") or [],
        "patchedMeshFullSystemSurfaces": mesh_acc.get("fullSystemAxialForceSurfaces") or [],
        "patchedMeshReportGroups": {
            "prop_coefficient": report_group_surfaces(patched_mesh, "prop_coefficient"),
            "gearcase": report_group_surfaces(patched_mesh, "gearcase"),
            "full_system": report_group_surfaces(patched_mesh, "full_system"),
        },
        "decision": decision,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "rows": rows,
    }
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    md_lines = [
        "# CAESES44 Current Branch Conformal Interface Audit Gate",
        "",
        f"Status: `{status}`",
        "",
        decision,
        "",
        "| Type | Name | Status | Value |",
        "|---|---|---|---|",
    ]
    for row in rows:
        value = str(row.get("value", "")).replace("|", "\\|")
        md_lines.append(f"| {row['rowType']} | {row['name']} | {row['status']} | {value} |")
    md_lines.extend(["", "## Next", "", next_command, ""])
    OUT_STEM.with_suffix(".md").write_text("\n".join(md_lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "path": str(OUT_STEM.with_suffix(".json"))}, indent=2))


if __name__ == "__main__":
    main()
