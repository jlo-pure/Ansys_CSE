import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601"
REPAIR_OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json"
FEATURE_SCAFFOLD = ROOT / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
CURRENT_FDB = r"C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
POSTGEARCASE_WRAPPER = ROOT / "tools" / "invoke-caeses44-current-branch-postgearcase-pipeline.ps1"
TOPOLOGY_GATE_BUILDER = ROOT / "tools" / "build-caeses44-current-branch-rotating-wall-topology-gate.py"


def read_json(path):
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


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


def step(phase, index, action, expected, why, status="manual"):
    return {
        "phase": phase,
        "step": index,
        "status": status,
        "action": action,
        "expected": expected,
        "why": why,
    }


def main():
    repair = read_json(REPAIR_OPERATOR)
    targets = repair.get("targetDimensionsMm") or {}
    preserve = repair.get("propellerParametersToPreserve") or {}
    scaffold_text = FEATURE_SCAFFOLD.read_text(encoding="ascii") if FEATURE_SCAFFOLD.exists() else ""
    scaffold_ready = all((repair.get("featureScaffoldChecks") or {}).values())
    surface_169 = repair.get("surface169UnclassifiedWall") or {}

    checklist = []
    checklist.append(step("preflight", 1, f"Open {CURRENT_FDB} in CAESES 4.4.", "The current 15x23p branch opens normally.", "The objective requires a clean .fdb; do not edit the stale sample file."))
    checklist.append(step("preflight", 2, "Confirm CAESES is editing this same file, not C:\\caeses\\propeller.fdb.", CURRENT_FDB, "Prior branches can look similar; wrong-file edits waste the next probe."))
    checklist.append(step("preflight", 3, "Confirm existing propeller controls and do not change them during this repair.", "; ".join(f"{k}={v}" for k, v in preserve.items()), "This repair is only for stationary hub-bore/nosecone topology."))

    checklist.append(step("parameters", 1, "Create or confirm parameter GEARCASE_BULLET_RADIUS under 00_parameters.", "RADIUS * RADIUS_HUB_NORMALIZED = 57.15 mm", "Matches the 4.5 inch hub radius."))
    checklist.append(step("parameters", 2, "Create or confirm parameter GEARCASE_NOSE_LENGTH.", "142.875 mm", "Maintains the axisymmetric outboard nose-cap length."))
    checklist.append(step("parameters", 3, "Create or confirm parameter GEARCASE_TIP_RADIUS.", "5.0 mm", "Keeps a finite nose radius instead of a singular point."))
    checklist.append(step("parameters", 4, "Create or confirm parameter GEARCASE_BLEND_LENGTH.", "7.5 mm", "Keeps the hub shoulder to nose transition smooth."))
    checklist.append(step("parameters", 5, "Create parameter GEARCASE_BORE_PLUG_RADIUS.", f"{targets.get('hubBorePlugRadiusMm', 25.7175)} mm", "This stationary plug radius covers the central bore responsible for the _169 wall."))
    checklist.append(step("parameters", 6, "Create parameter GEARCASE_BORE_AFT_Z.", f"{targets.get('boreAftZMm', 50.8)} mm, or bind to the native hub aft-face/Z_PLUS expression", "The plug should extend aft through the hub bore so the rotating fluid does not see an internal bore passage."))

    checklist.append(step("feature_definition", 1, "Create or update Feature Definition GearcaseNoseConeBrep.", "Persistent feature definition exists.", "CAESES and Workbench design points need a regenerating geometry feature."))
    checklist.append(step("feature_definition", 2, "Add FDouble arguments hubRadius, noseLength, tipRadius, blendLength, rootZ, hubBoreRadius, boreAftZ.", "All FDouble arguments allow expressions.", "These expose the geometry knobs needed for later ANSYS/CAESES parameter replay."))
    checklist.append(step("feature_definition", 3, "Add FColor argument wallColor.", "wallColor is set to custom color/name gearcase_wall.", "The ANSYS handoff relies on gearcase_wall staying separate from prop walls."))
    checklist.append(step("feature_definition", 4, f"Paste the create-function scaffold from {FEATURE_SCAFFOLD}.", "Create function contains bore_outer_surface, bore_aft_cap_surface, bore_cyl_brep, and bore_aft_cap_brep.", "The updated scaffold makes the stationary bore plug part of the BRep solid."))
    checklist.append(step("feature_definition", 5, "In Attributes, keep gearcase_final accessible and make it the type provider if CAESES asks.", "gearcase_final is visible from outside the feature.", "The object-path probe must find a BRep body, not just a wrapper feature."))

    checklist.append(step("instance", 1, "Instantiate GearcaseNoseConeBrep under 02_solid.", "Preferred object path is |02_solid|gearcase_final; accepted fallback is |02_solid|gearcase|gearcase_final.", "Keeps the stationary installed body separate from |02_solid|final."))
    checklist.append(step("instance", 2, "Bind hubRadius.", "|00_parameters|GEARCASE_BULLET_RADIUS", "Tracks hub radius if the prop hub ratio changes later."))
    checklist.append(step("instance", 3, "Bind noseLength, tipRadius, and blendLength.", "|00_parameters|GEARCASE_NOSE_LENGTH; |00_parameters|GEARCASE_TIP_RADIUS; |00_parameters|GEARCASE_BLEND_LENGTH", "Exposes the main nosecone controls for no-solve DP proof."))
    checklist.append(step("instance", 4, "Bind rootZ.", "Prefer -|02_solid|hub|Z_MINUS; otherwise use -63.5 mm", "Places the fairing root at the upstream hub face in the CAESES Z-axis convention."))
    checklist.append(step("instance", 5, "Bind hubBoreRadius and boreAftZ.", "|00_parameters|GEARCASE_BORE_PLUG_RADIUS; |00_parameters|GEARCASE_BORE_AFT_Z", "Closes the bore path that produced the large unclassified rotating wall."))
    checklist.append(step("instance", 6, "Bind wallColor.", "gearcase_wall", "Stationary installed load accounting depends on this wall identity."))

    checklist.append(step("visual_qa", 1, "Show |02_solid|gearcase_final by itself.", "It is a solid-looking smooth nose cap plus central bore plug, not a surface sheet.", "Shape gate will reject surface-only exports."))
    checklist.append(step("visual_qa", 2, "Show |02_solid|gearcase_final together with |02_solid|final.", "The nose cap covers the flat hub face and the bore plug runs through the center hole without becoming part of the rotating prop object.", "This is the physical water-only outboard baseline geometry."))
    checklist.append(step("visual_qa", 3, "Confirm the blades/hub parameters are unchanged.", "; ".join(f"{k}={v}" for k, v in preserve.items()), "Do not mix blade design changes into the topology repair."))
    checklist.append(step("visual_qa", 4, "Confirm gearcase_wall color/name is applied to all nose and bore-plug patches.", "No plug or cap patch is left with an unnamed/default wall identity.", "Fluent must exclude gearcase_wall from KT/KQ/eta and shaft torque."))

    checklist.append(step("save_close", 1, "Save the same .fdb.", CURRENT_FDB, "The post-save autogate checks the current branch timestamp."))
    checklist.append(step("save_close", 2, "Close CAESES before asking Codex to probe.", "No CAESES process has the .fdb locked.", "The user requested close-before-proceed behavior and it prevents stale/locked probe failures."))

    checklist.append(step("codex_gate", 1, "Run the current-branch post-save wrapper.", f"{POSTGEARCASE_WRAPPER} -PassThru", "Proves the object path, shape, parameter readback, and current-source timestamp."))
    checklist.append(step("codex_gate", 2, "After shape pass, run the domain gate wrapper.", f"{POSTGEARCASE_WRAPPER} -RunDomainGate -PassThru", "Builds the prepared fluid domain and verifies prop/gearcase wall separation."))
    checklist.append(step("codex_gate", 3, "After remesh and zero-iteration MRF audit, rerun topology gate.", f"python {TOPOLOGY_GATE_BUILDER} --mrf-summary <new_zero_iteration_or_short_mrf_summary.json>", "Baseline convergence remains blocked until no large unclassified rotating wall like _169 remains."))

    checks = {
        "repairOperatorPresent": bool(repair),
        "topologyBlockerIdentified": bool(surface_169),
        "featureScaffoldPresent": FEATURE_SCAFFOLD.exists(),
        "featureScaffoldReadyForBorePlugEdit": bool(scaffold_ready),
        "hasBorePlugScaffoldText": all(token in scaffold_text for token in ("hubBoreRadius", "boreAftZ", "bore_outer_surface", "bore_aft_cap_surface", "bore_cyl_brep", "bore_aft_cap_brep")),
        "currentFdbPathFixed": repair.get("sourceProject") == CURRENT_FDB,
    }
    status = "CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_READY" if all(checks.values()) else "CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_BLOCKED_REVIEW"
    quick_sequence = [
        {
            "step": 1,
            "action": f"Open only {CURRENT_FDB} in CAESES 4.4.",
            "pass": "The current 15x23p branch opens; do not use C:\\caeses\\propeller.fdb.",
        },
        {
            "step": 2,
            "action": "Preserve the propeller controls; do not change pitch, blade, skew/rake, tip, or hub parameters during this repair.",
            "pass": "RADIUS=190.5, NOB=3, TIP_PARAMETER=0.15, TIP_SMOOTHING=0.15, RAKE_TIP=0.15, SKEW_TIP=0.30 remain unchanged.",
        },
        {
            "step": 3,
            "action": "Update or recreate GearcaseNoseConeBrep from the scaffold so it includes the stationary central bore plug.",
            "pass": "The feature has hubRadius, noseLength, tipRadius, blendLength, rootZ, hubBoreRadius, boreAftZ, and wallColor arguments.",
        },
        {
            "step": 4,
            "action": "Bind hubBoreRadius to GEARCASE_BORE_PLUG_RADIUS=25.7175 mm and boreAftZ to GEARCASE_BORE_AFT_Z=50.8 mm or the hub aft-face expression.",
            "pass": "The stationary plug extends through the hub bore instead of leaving an internal fluid passage.",
        },
        {
            "step": 5,
            "action": "Expose the result as |02_solid|gearcase_final or |02_solid|gearcase|gearcase_final, with all nose and plug patches colored/named gearcase_wall.",
            "pass": "The object is separate from |02_solid|final and visible as stationary installed geometry.",
        },
        {
            "step": 6,
            "action": "Visually inspect gearcase_final with the propeller shown: the flat hub face and center hole are covered, but the plug is not merged into the rotating propeller.",
            "pass": "No apparent through-hole or unnamed/default wall patch remains at the hub center.",
        },
        {
            "step": 7,
            "action": "Save the same .fdb, then close CAESES before Codex probes it.",
            "pass": "No CAESES process or propeller.pid should hold the project open.",
        },
        {
            "step": 8,
            "action": "Run the post-save/domain/mesh/topology gates; do not run MRF convergence until the topology gate reports no large unclassified rotating wall like _169.",
            "pass": "readyForMesh and readyForFluentMrf stay false until the repaired geometry passes topology.",
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-01",
        "sourceProject": CURRENT_FDB,
        "repairOperator": str(REPAIR_OPERATOR),
        "featureScaffold": str(FEATURE_SCAFFOLD),
        "surface169UnclassifiedWall": surface_169,
        "checks": checks,
        "quickRepairSequence": quick_sequence,
        "stepCount": len(checklist),
        "checklist": checklist,
        "postSaveCommand": f"{POSTGEARCASE_WRAPPER} -PassThru",
        "domainCommand": f"{POSTGEARCASE_WRAPPER} -RunDomainGate -PassThru",
        "topologyGateCommandTemplate": f"python {TOPOLOGY_GATE_BUILDER} --mrf-summary <new_zero_iteration_or_short_mrf_summary.json>",
        "readyForBaselineContinuation": False,
        "readyForDoeRso": False,
        "industryDecision": "Use CAESES as the geometry master, keep the axisymmetric outboard nose/bore plug as stationary gearcase_wall installed geometry, and release Fluent convergence/DOE only after wall labels, MRF setup, and separated load reports are clean.",
    }

    out_stem = OUT_STEM
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, checklist)

    lines = [
        "# CAESES44 Current Branch Hub-Bore GUI Checklist - 2026-06-01",
        "",
        f"Status: `{status}`",
        "",
        "## Purpose",
        "",
        "Use this checklist to edit the current CAESES 4.4 propeller file in place so the stationary outboard nose-cap also plugs the central hub bore. The goal is to remove Fluent's large unclassified rotating wall `_169` before another baseline convergence run.",
        "",
        "## File",
        "",
        f"Open: `{CURRENT_FDB}`",
        "",
        "Do not edit `C:\\caeses\\propeller.fdb` for this branch. Save this same `.fdb`, then close CAESES before Codex runs probes.",
        "",
        "## Industry-Standard Check",
        "",
        output["industryDecision"],
        "",
        "## Current Blocker",
        "",
        f"- Wall: `{surface_169.get('name', '')}`",
        f"- Area: `{surface_169.get('areaM2', '')}` m2",
        f"- Area / coefficient surface area: `{surface_169.get('areaFractionOfCoeff', '')}`",
        "",
        "## Quick Repair Sequence",
        "",
        "| Step | Action | Pass Check |",
        "|---:|---|---|",
    ]
    for row in quick_sequence:
        lines.append(f"| `{row['step']}` | {row['action']} | {row['pass']} |")
    lines += [
        "",
        "## Checklist",
        "",
        "| Phase | Step | Action | Expected | Why |",
        "|---|---:|---|---|---|",
    ]
    for row in checklist:
        lines.append(
            f"| `{row['phase']}` | `{row['step']}` | {row['action']} | {row['expected']} | {row['why']} |"
        )
    lines += [
        "",
        "## Post-Save Commands",
        "",
        "Run only after CAESES is saved and closed:",
        "",
        "```powershell",
        output["postSaveCommand"],
        "```",
        "",
        "After object/shape proof passes:",
        "",
        "```powershell",
        output["domainCommand"],
        "```",
        "",
        "After remesh and zero-iteration MRF setup audit:",
        "",
        "```powershell",
        output["topologyGateCommandTemplate"],
        "```",
        "",
        "## Gate Rules",
        "",
        "- Baseline CFD remains blocked until the topology gate no longer reports a large unclassified rotating wall like `_169`.",
        "- DOE/RSO remains blocked until a clean converged baseline exists.",
        "- `gearcase_wall` stays out of prop-only KT/KQ/eta and shaft torque; report it separately as installed load.",
        "",
        "## Artifacts",
        "",
        f"- Repair operator: `{REPAIR_OPERATOR}`",
        f"- Feature scaffold: `{FEATURE_SCAFFOLD}`",
        f"- JSON: `{json_path}`",
        f"- CSV: `{csv_path}`",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0 if status.endswith("READY") else 2


if __name__ == "__main__":
    raise SystemExit(main())
