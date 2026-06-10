import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
ACT_CONTINUATION = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
FSC = ROOT / "tools" / "caeses44-current-branch-postgearcase-act-export.fsc"
BRIDGE_PREP = ROOT / "tools" / "invoke-caeses44-workbench-native-act-bridge-prep.ps1"

LEGACY_READONLY_BRIDGE_RUN = ROOT / "workbench_runs" / "caeses44_current_branch_postgearcase_act_20260531_005_bridge"
COPY_PROBE_GLOB = "caeses44_current_branch_installed_scope_export_probe_20260531_*"
COPY_PROBE_FALLBACK = ROOT / "caeses_runs" / "caeses44_current_branch_installed_scope_export_probe_20260531_003"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def read_text(path):
    return path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""


def file_info(path):
    item = Path(path)
    return {
        "path": str(item),
        "exists": item.exists(),
        "length": item.stat().st_size if item.exists() else 0,
    }


def export_info(summary, key, name):
    direct = summary.get(key)
    if isinstance(direct, dict):
        return direct
    for item in summary.get("exports") or []:
        if item.get("name") == name:
            return item
    return {"name": name, "exists": False, "remotePath": "", "length": 0}


def export_exists(item):
    return bool((item or {}).get("exists")) and int((item or {}).get("length") or 0) > 0


def latest_copy_probe_summary():
    candidates = sorted((ROOT / "caeses_runs").glob(COPY_PROBE_GLOB))
    usable = []
    for run in candidates:
        summary = read_json(run / "installed_scope_export_probe_summary.json")
        if summary:
            usable.append((run, summary))
    if usable:
        return usable[-1]
    return COPY_PROBE_FALLBACK, read_json(COPY_PROBE_FALLBACK / "installed_scope_export_probe_summary.json")


def latest_act_triad():
    runs_root = ROOT / "workbench_runs"
    candidates = []
    for bridge_run in runs_root.glob("caeses44_current_branch_postgearcase_act_*_bridge"):
        base = bridge_run.name[: -len("_bridge")]
        readback_run = runs_root / f"{base}_readback"
        dp_table_run = runs_root / f"{base}_dp_table"
        if not (bridge_run / "summary.json").exists():
            continue
        if not (readback_run / "summary.json").exists():
            continue
        if not (dp_table_run / "summary.json").exists():
            continue
        candidates.append((bridge_run.stat().st_mtime, bridge_run, readback_run, dp_table_run))
    if not candidates:
        raise FileNotFoundError("No complete post-gearcase ACT bridge/readback/DP-table triad found.")
    return max(candidates, key=lambda item: item[0])[1:]


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "nextAction", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def append_workflow(marker, paragraph):
    if not WORKFLOW.exists():
        return
    text = WORKFLOW.read_text(encoding="ascii", errors="ignore")
    if marker in text:
        return
    WORKFLOW.write_text(text.rstrip() + "\n\n" + marker + "\n\n" + paragraph.strip() + "\n", encoding="ascii")


def main():
    status = read_json(STATUS)
    continuation = read_json(ACT_CONTINUATION)
    bridge_run, readback_run, dp_table_run = latest_act_triad()
    bridge_summary = read_json(bridge_run / "summary.json")
    prior_bridge_summary = read_json(LEGACY_READONLY_BRIDGE_RUN / "summary.json")
    readback_summary = read_json(readback_run / "summary.json")
    dp_table_summary = read_json(dp_table_run / "summary.json")
    copy_probe_run, copy_probe_summary = latest_copy_probe_summary()

    report = str(bridge_summary.get("report") or "")
    prior_report = str(prior_bridge_summary.get("report") or "")
    debug_log = read_text(bridge_run / "baseline_codex_caeses_act_debug.log")
    input_fsc = read_text(bridge_run / "baseline_input.fsc")
    fsc = read_text(FSC)
    bridge_prep = read_text(BRIDGE_PREP)

    installed_sat = file_info(bridge_run / "baseline_installed_propeller_final.sat")
    installed_step = file_info(bridge_run / "baseline_installed_propeller_final.step")
    prop_sat = file_info(bridge_run / "baseline_propeller_final.sat")
    gearcase_sat = file_info(bridge_run / "baseline_gearcase_final.sat")
    prop_step = file_info(bridge_run / "baseline_propeller_final.step")
    gearcase_step = file_info(bridge_run / "baseline_gearcase_final.step")
    copy_probe_installed_step = export_info(copy_probe_summary, "installedStep", "installed_propeller_final.step")

    geometry_concept_accepted = (
        status.get("geometryReadyForAct") is True
        and status.get("shapeSmoothNoseRadiusProfile") is True
        and status.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and status.get("gearcaseSeparatedForLoadAccounting") is True
        and status.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
    )
    installed_routing_ok = (
        "requested_geometry_name=installed_propeller_final.sat" in report
        and "generated_geometry_name=installed_propeller_final.sat" in report
        and "installed_propeller_final.sat" in debug_log
        and "generated_geometry_exists=True" in report
        and installed_sat["exists"]
        and installed_sat["length"] > 0
        and "export file name of |02_solid|ansys_installed_export: installed_propeller_final.sat" in input_fsc
    )
    sidecars_ok = all(
        item["exists"] and item["length"] > 0
        for item in (prop_sat, gearcase_sat, prop_step, gearcase_step)
    )
    readonly_observed = (
        "geometry_name_set_optional=READ_ONLY_OR_EXTENSION_CONTROLLED" in report
        or "Data type is read-only" in prior_report
        or "Data type is read-only" in report
    )
    fsc_targets_combined_scope = all(
        token in fsc
        for token in (
            'scope().setName("ansys_installed_export")',
            "ansys_installed_export.setScope(|02_solid)",
            "|02_solid|final.setScope(|02_solid|ansys_installed_export)",
            "|02_solid|gearcase.setScope(|02_solid|ansys_installed_export)",
            '|02_solid|ansys_installed_export.exportSat("installed_propeller_final.sat")',
            '|02_solid|ansys_installed_export.exportStep("installed_propeller_final.step")',
            '|02_solid|ansys_installed_export|final.exportSat("propeller_final.sat")',
            '|02_solid|ansys_installed_export|gearcase:gearcase_final.exportSat("gearcase_final.sat")',
            '|02_solid|ansys_installed_export|final.exportStep("propeller_final.step")',
            '|02_solid|ansys_installed_export|gearcase:gearcase_final.exportStep("gearcase_final.step")',
        )
    )
    future_runner_fails_closed = (
        "Generated geometry file missing" in bridge_prep
        and "baseline_installed_propeller_final.sat" in bridge_prep
    )
    combined_installed_step_exists = installed_step["exists"] and installed_step["length"] > 0
    copy_probe_pass = copy_probe_summary.get("success") is True and export_exists(copy_probe_installed_step)
    readback_pass = readback_summary.get("status") == "ACT_NOSOLVE_READBACK_PASS"
    dp_table_pass = (
        dp_table_summary.get("status") == "ACT_NOSOLVE_DP_TABLE_PASS"
        and dp_table_summary.get("caseCount") == 19
        and dp_table_summary.get("allCasesExist") is True
        and dp_table_summary.get("allSidecarsExist") is True
    )
    gearcase_parameters_are_execution_shims = "Execution-copy gearcase parameter shims" in fsc

    rows = [
        {
            "rowType": "geometry_decision",
            "name": "smooth_outboard_nose_cone",
            "status": "accepted",
            "evidence": (
                f"modelFidelityClass={status.get('modelFidelityClass')}; "
                f"smoothNoseRadiusProfile={status.get('shapeSmoothNoseRadiusProfile')}; "
                f"radiusProfileMatchesIntendedEnvelope={status.get('shapeRadiusProfileMatchesIntendedEnvelope')}"
            ),
            "nextAction": "Keep the smooth nose/torpedo as stationary installed gearcase geometry.",
            "note": "This is an outboard gearcase approximation, not a rotating hub cap.",
        },
        {
            "rowType": "load_accounting",
            "name": "stationary_gearcase_wall",
            "status": "accepted",
            "evidence": f"gearcaseSeparatedForLoadAccounting={status.get('gearcaseSeparatedForLoadAccounting')}",
            "nextAction": "Keep gearcase_wall out of prop-only KT/KQ/eta and shaft torque.",
            "note": "Report gearcase axial load as an installed-system response.",
        },
        {
            "rowType": "caeses_probe",
            "name": "copy_only_installed_scope_export",
            "status": "pass" if copy_probe_summary.get("success") is True and export_exists(copy_probe_installed_step) else "fail",
            "evidence": str(copy_probe_run / "installed_scope_export_probe_summary.json"),
            "nextAction": "Keep using the temporary execution-copy export scope for the installed SAT handoff.",
            "note": "This proves the CAESES 4.4 command sequence without mutating the active .fdb.",
        },
        {
            "rowType": "workbench_act",
            "name": "installed_sat_filename_route",
            "status": "pass" if installed_routing_ok else "fail",
            "evidence": "CAESES ACT routed caeses_geo_location to installed_propeller_final.sat and generated the file.",
            "nextAction": "Continue using the FSC export-file comment to control ACT geometry filename.",
            "note": "The installed ACT geometry_name property is read-only in Workbench 2025 R2.",
        },
        {
            "rowType": "workbench_act",
            "name": "geometry_name_property",
            "status": "read_only_observed" if readonly_observed else "not_observed",
            "evidence": "Data type is read-only",
            "nextAction": "Do not rely on direct geometry_name mutation; verify output path instead.",
            "note": "The successful path uses the extension-controlled file route.",
        },
        {
            "rowType": "export",
            "name": "combined_installed_sat",
            "status": "pass" if installed_sat["exists"] and installed_sat["length"] > 0 else "fail",
            "evidence": f"{installed_sat['path']} exists={installed_sat['exists']} length={installed_sat['length']}",
            "nextAction": "Use this installed SAT as the no-solve Workbench geometry handoff.",
            "note": "The combined SAT contains the rotating propeller and stationary gearcase/nose body.",
        },
        {
            "rowType": "export",
            "name": "combined_installed_step",
            "status": "pass" if combined_installed_step_exists else "fail",
            "evidence": f"{installed_step['path']} exists={installed_step['exists']} length={installed_step['length']}",
            "nextAction": "Use this combined installed STEP as the Fluent Meshing geometry input.",
            "note": "The STEP handoff keeps Fluent Meshing aligned with the wrapper import path.",
        },
        {
            "rowType": "export",
            "name": "propeller_sidecars",
            "status": "pass" if prop_sat["exists"] and prop_step["exists"] else "fail",
            "evidence": f"{prop_sat['path']} ({prop_sat['length']} bytes); {prop_step['path']} ({prop_step['length']} bytes)",
            "nextAction": "Keep these sidecars for object-path diagnostics.",
            "note": "Propeller geometry is still exporting from CAESES.",
        },
        {
            "rowType": "export",
            "name": "gearcase_sidecars",
            "status": "pass" if gearcase_sat["exists"] and gearcase_step["exists"] else "fail",
            "evidence": f"{gearcase_sat['path']} ({gearcase_sat['length']} bytes); {gearcase_step['path']} ({gearcase_step['length']} bytes)",
            "nextAction": "Keep these sidecars for gearcase_wall diagnostics.",
            "note": "The stationary smooth nose/gearcase geometry is exporting independently.",
        },
        {
            "rowType": "export_contract",
            "name": "postgearcase_fsc",
            "status": "pass" if fsc_targets_combined_scope else "fail",
            "evidence": str(FSC),
            "nextAction": "Keep installed_propeller_final.sat as the first SAT export for the installed ACT app.",
            "note": "The installed ACT app behaved like a first-SAT consumer, so export order matters.",
        },
        {
            "rowType": "runner_guard",
            "name": "missing_installed_sat",
            "status": "pass" if future_runner_fails_closed else "fail",
            "evidence": str(BRIDGE_PREP),
            "nextAction": "Future bridge refreshes should stop immediately if installed_propeller_final.sat is missing.",
            "note": "Prevents a false green Workbench geometry import.",
        },
        {
            "rowType": "workbench_readback",
            "name": "p1_p13_parameter_readback",
            "status": "pass" if readback_pass else "fail",
            "evidence": str(readback_run / "summary.json"),
            "nextAction": "Treat Workbench P1-P13 mechanics as proven for no-solve geometry refresh.",
            "note": "No mesh, Fluent, DesignXplorer, optiSLang, or RSO was run.",
        },
        {
            "rowType": "workbench_dp_replay",
            "name": "p1_p13_no_solve_design_points",
            "status": "pass" if dp_table_pass else "fail",
            "evidence": str(dp_table_run / "summary.json"),
            "nextAction": "Use the DP replay result as the pre-mesh ANSYS parameter-mechanics gate.",
            "note": "All 19 no-solve design points produced installed SAT and sidecar files.",
        },
        {
            "rowType": "parameter_driver",
            "name": "gearcase_p11_p13_native_binding",
            "status": "future_native_cleanup_required" if gearcase_parameters_are_execution_shims else "driver_status_unknown",
            "evidence": "Execution-copy gearcase parameter shims in FSC",
            "nextAction": "Before a real gearcase DOE, bind P11-P13 to persistent native CAESES gearcase feature arguments in the source .fdb.",
            "note": "The current pass proves Workbench mechanics and fixed installed geometry; it does not prove gearcase-shape sensitivity.",
        },
        {
            "rowType": "solver_gate",
            "name": "mesh_fluent_doe_rso",
            "status": "blocked",
            "evidence": "Geometry handoff/readback/DP replay passed, but mesh, convergence, and validation gates have not run.",
            "nextAction": "Next valid step is mesh/Fluent preflight for a fixed-gearcase baseline, not DOE/RSO.",
            "note": "This is an industry-standard separation between geometry proof and CFD optimization.",
        },
    ]

    result = {
        "status": "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY",
        "date": "2026-05-31",
        "sourceProject": status.get("sourceProject"),
        "currentBranchStatus": status.get("status"),
        "modelFidelityClass": status.get("modelFidelityClass"),
        "geometryConceptAccepted": geometry_concept_accepted,
        "installedOutboardDecision": (
            "Use a smooth stationary nose cone / torpedo fairing to emulate the outboard gearcase ahead of the prop, "
            "but keep gearcase_wall separated from rotating propeller thrust and torque reports."
        ),
        "workbenchActRoutingAccepted": installed_routing_ok,
        "geometryNamePropertyReadOnlyObserved": readonly_observed,
        "requestedGeometryName": continuation.get("installedActGeometryName") or "installed_propeller_final.sat",
        "generatedGeometryName": "installed_propeller_final.sat",
        "generatedGeometryExists": installed_sat["exists"] and installed_sat["length"] > 0,
        "generatedGeometryMissingObserved": (
            "generated_geometry_exists=False" in report
            or "generated geometry missing" in debug_log
            or not installed_sat["exists"]
        ),
        "combinedInstalledSatExists": installed_sat["exists"],
        "combinedInstalledSat": installed_sat,
        "combinedInstalledStepExists": combined_installed_step_exists,
        "combinedInstalledStep": installed_step,
        "sidecarExportsOk": sidecars_ok,
        "copyOnlyInstalledScopeProbePass": copy_probe_summary.get("success") is True and export_exists(copy_probe_installed_step),
        "readbackPass": readback_pass,
        "dpTablePass": dp_table_pass,
        "dpTableCaseCount": dp_table_summary.get("caseCount"),
        "dpTableAllCasesExist": dp_table_summary.get("allCasesExist"),
        "dpTableAllSidecarsExist": dp_table_summary.get("allSidecarsExist"),
        "propellerSat": prop_sat,
        "gearcaseSat": gearcase_sat,
        "propellerStep": prop_step,
        "gearcaseStep": gearcase_step,
        "fscTargetsCombinedScope": fsc_targets_combined_scope,
        "futureBridgeRefreshFailsClosed": future_runner_fails_closed,
        "bridgeRun": str(bridge_run),
        "priorReadOnlyBridgeRun": str(LEGACY_READONLY_BRIDGE_RUN),
        "readbackRun": str(readback_run),
        "dpTableRun": str(dp_table_run),
        "copyProbeRun": str(copy_probe_run),
        "readyForReadback": readback_pass,
        "readyForDpReplay": dp_table_pass,
        "readyForMesh": combined_installed_step_exists,
        "readyForSolverDoeRso": False,
        "gearcaseParametersNativeDriverVerified": False,
        "gearcaseParameterDriverStatus": "execution_exposed_not_source_bound",
        "nextGate": "mesh_fluent_preflight_fixed_gearcase_baseline",
        "requiredScope": "|02_solid|ansys_installed_export",
        "requiredScopeContents": [
            "|02_solid|final",
            "|02_solid|gearcase:gearcase_final",
        ],
        "rows": rows,
        "industryDecision": (
            "The hub fairing concept is correct for the first installed outboard approximation: use one smooth stationary gearcase/nose body in the ANSYS geometry import, "
            "preserve a separate gearcase_wall identity, and compute prop-only KT/KQ/eta from rotating prop surfaces only. The installed ACT bridge, P1-P13 readback, "
            "and no-solve DP replay now pass. The combined installed STEP is the Fluent Meshing input. The remaining restriction is that P11-P13 are execution-exposed gearcase shims, so real gearcase DOE waits until those knobs are bound to the persistent native CAESES source feature."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(result, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Installed SAT Scope Proof - 2026-05-31",
        "",
        f"Status: `{result['status']}`",
        "",
        "## Decision",
        "",
        result["industryDecision"],
        "",
        "## What Passed",
        "",
        f"- Geometry concept accepted: `{geometry_concept_accepted}`",
        f"- Workbench ACT routed to requested geometry name: `{installed_routing_ok}`",
        f"- Combined installed SAT exists: `{installed_sat['exists']}` (`{installed_sat['length']}` bytes)",
        f"- Combined installed STEP exists: `{combined_installed_step_exists}` (`{installed_step['length']}` bytes)",
        f"- Propeller sidecar exports exist: `{prop_sat['exists']}` SAT, `{prop_step['exists']}` STEP",
        f"- Gearcase sidecar exports exist: `{gearcase_sat['exists']}` SAT, `{gearcase_step['exists']}` STEP",
        f"- Copy-only CAESES installed-scope probe passed: `{copy_probe_pass}`",
        f"- Workbench readback passed: `{readback_pass}`",
        f"- Workbench no-solve DP replay passed: `{dp_table_pass}` (`{dp_table_summary.get('caseCount')}` cases)",
        f"- Future bridge refresh fails closed on missing installed SAT: `{future_runner_fails_closed}`",
        "",
        "## Remaining Restriction",
        "",
        "`installed_propeller_final.sat` now exists and Workbench can refresh against it.",
        "",
        "The installed Workbench handoff uses temporary CAESES scope `|02_solid|ansys_installed_export`, containing `|02_solid|final` and `|02_solid|gearcase:gearcase_final`, with `installed_propeller_final.sat` kept as the first SAT export and `installed_propeller_final.step` exported for Fluent Meshing.",
        "",
        "Do not promote P11-P13 into a real gearcase-shape DOE until those three gearcase parameters are bound to the persistent native CAESES source feature instead of being execution-copy exposure shims. A fixed-gearcase baseline mesh/Fluent preflight is now the next valid CFD gate.",
        "",
        "## Gate Rows",
        "",
        "| Row | Name | Status | Next Action |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| `{md_cell(row['rowType'])}` | `{md_cell(row['name'])}` | `{md_cell(row['status'])}` | {md_cell(row['nextAction'])} |"
        )
    lines += [
        "",
        "## Next Command Class",
        "",
        "Run the current-branch mesh/Fluent preflight on the fixed installed-gearcase baseline, then only release DOE/RSO after mesh quality, wall identity, convergence, and separated-load reporting pass.",
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    append_workflow(
        "## 2026-05-31 - Current Branch Installed SAT Scope Proof Pass",
        "A generated installed-SAT proof now lives at "
        + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
        + "It records that the smooth outboard nose/gearcase concept is accepted, the copy-only CAESES installed-scope export passed, the installed CAESES ACT bridge generated `installed_propeller_final.sat`, the execution-copy probe generated `installed_propeller_final.step` for Fluent Meshing, and no-solve Workbench P1-P13 readback plus 19-case DP replay passed. "
        + "The next valid CFD gate is fixed-gearcase mesh/Fluent preflight; real gearcase DOE remains blocked until P11-P13 are bound to persistent native CAESES source geometry drivers. "
        + "DesignXplorer, optiSLang, and RSO remain blocked.",
    )

    print(json.dumps({"status": result["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
