import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601"
TOPOLOGY_GATE = PLANS / "CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.json"
FEATURE_SCAFFOLD = ROOT / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
CURRENT_FDB = r"C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb"
POSTGEARCASE_WRAPPER = ROOT / "tools" / "invoke-caeses44-current-branch-postgearcase-pipeline.ps1"
TOPOLOGY_GATE_BUILDER = ROOT / "tools" / "build-caeses44-current-branch-rotating-wall-topology-gate.py"

TARGETS = {
    "hubDiameterMm": 114.3,
    "hubRadiusMm": 57.15,
    "hubBorePlugRadiusMm": 25.7175,
    "rootZMm": -63.5,
    "boreAftZMm": 50.8,
    "noseLengthMm": 142.875,
    "tipRadiusMm": 5.0,
    "blendLengthMm": 7.5,
}

PROPELLER_PARAMS_TO_PRESERVE = {
    "RADIUS": "190.5",
    "RADIUS_HUB_NORMALIZED": "0.3",
    "NOB": "3",
    "TIP_PARAMETER": "0.15",
    "TIP_SMOOTHING": "0.15",
    "PITCH_DELTA": "0.47855286751601",
    "SKEW_TIP": "0.30",
    "RAKE_TIP": "0.15",
    "CHORD_AT_HUB": "0.32",
    "CAMBER_VALUE": "0.03",
}


def read_json(path):
    path = Path(path)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8-sig"))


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


def scaffold_checks(text):
    return {
        "hasHubBoreRadiusArgument": "hubBoreRadius default" in text,
        "hasBoreAftZArgument": "boreAftZ   default" in text,
        "hasBorePlugPoints": "p_bore_root" in text and "p_bore_aft" in text,
        "hasBorePlugSurfaces": "bore_outer_surface" in text and "bore_aft_cap_surface" in text,
        "hasBorePlugBreps": "bore_cyl_brep" in text and "bore_aft_cap_brep" in text,
        "borePlugIncludedInSolidSources": "bore_cyl_brep, bore_aft_cap_brep" in text,
        "wallColorAppliedToPlug": "bore_cyl_brep([bore_outer_surface]).setColor(wallColor)" in text
        and "bore_aft_cap_brep([bore_aft_cap_surface]).setColor(wallColor)" in text,
    }


def main():
    topology = read_json(TOPOLOGY_GATE)
    scaffold_text = FEATURE_SCAFFOLD.read_text(encoding="ascii") if FEATURE_SCAFFOLD.exists() else ""
    checks = scaffold_checks(scaffold_text)
    large_walls = topology.get("largeUnclassifiedRotatingWalls") or []
    surface_169 = topology.get("surface169UnclassifiedWall") or {}
    all_scaffold_ok = all(checks.values())
    topology_blocked = topology.get("status") == "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR"

    post_save_command = f"{POSTGEARCASE_WRAPPER} -PassThru"
    domain_command = f"{POSTGEARCASE_WRAPPER} -RunDomainGate -PassThru"
    topology_command = f"python {TOPOLOGY_GATE_BUILDER} --mrf-summary <new_zero_iteration_or_short_mrf_summary.json>"

    rows = [
        {
            "rowType": "source",
            "name": "current_fdb",
            "status": "edit_this_file_only_after_closing_caeses",
            "value": CURRENT_FDB,
            "note": "Use the current branch in place; avoid creating another branch folder unless a manual backup is intentionally made.",
        },
        {
            "rowType": "blocker",
            "name": "large_unclassified_rotating_wall",
            "status": "blocked" if large_walls else "not_detected",
            "value": surface_169.get("name", ""),
            "note": f"area={surface_169.get('areaM2', '')}; fractionOfCoeff={surface_169.get('areaFractionOfCoeff', '')}",
        },
        {
            "rowType": "repair_intent",
            "name": "axisymmetric_stationary_nosecone_plus_bore_plug",
            "status": "required",
            "value": "gearcase_wall",
            "note": "Still not a full lower-unit/skeg model; this adds only the smooth nose/fairing and central stationary bore plug needed for water-only CFD.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BORE_PLUG_RADIUS",
            "status": "create_or_confirm",
            "value": TARGETS["hubBorePlugRadiusMm"],
            "note": "Bind feature argument hubBoreRadius to this value; it plugs the center bore region that generated surface _169.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_BORE_AFT_Z",
            "status": "create_or_confirm",
            "value": TARGETS["boreAftZMm"],
            "note": "Bind feature argument boreAftZ to the aft hub face, preferably the native hub Z_PLUS expression if available.",
        },
        {
            "rowType": "parameter",
            "name": "GEARCASE_NOSE_LENGTH",
            "status": "preserve_or_confirm",
            "value": TARGETS["noseLengthMm"],
            "note": "The upstream fairing remains the same axisymmetric outboard nose-cap concept.",
        },
        {
            "rowType": "object_path",
            "name": "|02_solid|gearcase_final",
            "status": "required",
            "value": "persistent GearcaseNoseConeBrep result",
            "note": "The final export object must include both the nose-cap/fairing and the central bore plug.",
        },
        {
            "rowType": "wall_identity",
            "name": "gearcase_wall",
            "status": "required",
            "value": "custom color/name on all stationary fairing and plug BRep patches",
            "note": "This is excluded from prop KT/KQ/eta and shaft torque, and reported separately as installed axial load.",
        },
    ]
    for name, value in checks.items():
        rows.append(
            {
                "rowType": "scaffold_check",
                "name": name,
                "status": "pass" if value else "fail",
                "value": str(value).lower(),
                "note": str(FEATURE_SCAFFOLD),
            }
        )
    for name, value in PROPELLER_PARAMS_TO_PRESERVE.items():
        rows.append(
            {
                "rowType": "preserve_parameter",
                "name": name,
                "status": "preserve",
                "value": value,
                "note": "Do not change propeller blade geometry while repairing the stationary hub-bore topology.",
            }
        )
    rows.extend(
        [
            {
                "rowType": "post_save_gate",
                "name": "object_path_shape_probe",
                "status": "run_after_manual_save_and_close",
                "value": post_save_command,
                "note": "Proves the current .fdb changed, exports the dedicated gearcase object, and checks shape readiness.",
            },
            {
                "rowType": "post_save_gate",
                "name": "domain_gate",
                "status": "run_after_shape_pass",
                "value": domain_command,
                "note": "Builds the prepared fluid domain and verifies prop/gearcase wall separation.",
            },
            {
                "rowType": "post_mesh_gate",
                "name": "rotating_wall_topology_gate",
                "status": "run_after_zero_iteration_mrf_audit",
                "value": topology_command,
                "note": "Must pass with no large unclassified rotating wall before baseline convergence resumes.",
            },
        ]
    )

    output = {
        "status": "CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_READY_MANUAL_CAESES_EDIT_REQUIRED",
        "date": "2026-06-01",
        "sourceProject": CURRENT_FDB,
        "topologyGate": str(TOPOLOGY_GATE),
        "topologyGateStatus": topology.get("status", ""),
        "surface169UnclassifiedWall": surface_169,
        "largeUnclassifiedRotatingWalls": large_walls,
        "featureScaffold": str(FEATURE_SCAFFOLD),
        "featureScaffoldChecks": checks,
        "featureScaffoldReadyForBorePlugEdit": all_scaffold_ok,
        "targetDimensionsMm": TARGETS,
        "propellerParametersToPreserve": PROPELLER_PARAMS_TO_PRESERVE,
        "manualEditRequired": True,
        "manualEditRule": "Ask the user to close CAESES before scripted probes or automation; do not mutate the .fdb while it is open.",
        "requiredObjectPath": "|02_solid|gearcase_final",
        "requiredWallIdentity": "gearcase_wall",
        "domainModeRequired": "CutBoth installed-nose topology with stationary wall treatment for gearcase_wall in Fluent",
        "postSaveCommand": post_save_command,
        "domainCommand": domain_command,
        "topologyGateCommandTemplate": topology_command,
        "passCriteriaBeforeBaseline": [
            "current .fdb opens normally in CAESES 4.4",
            "key prop/nosecone/bore-plug parameters are visible under 00_parameters or the feature instance",
            "dedicated gearcase_final STEP/SAT exports include the stationary nose cap and bore plug",
            "prepared fluid-domain STEP meshes with BLs and separated wall labels",
            "zero-iteration MRF audit reports no large unclassified rotating wall like surface _169",
            "gearcase_wall is excluded from prop coefficients and shaft torque",
        ],
        "readyForBaselineContinuation": False,
        "readyForDoeRso": False,
        "industryDecision": (
            "The repair keeps CAESES as the geometry master and adds only the axisymmetric stationary fairing/shaft plug needed "
            "to remove nonphysical hub-bore wetted walls. This follows propeller open-water CFD practice: intended external wetted "
            "surfaces are modeled explicitly, appendage/fairing loads are separated, and optimization waits for a clean converged baseline."
        ),
    }

    out_stem = OUT_STEM
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 Current Branch Hub-Bore Repair Operator - 2026-06-01",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Decision",
        "",
        "Repair the current CAESES `.fdb` with a native axisymmetric stationary nose-cap plus central bore plug before any more baseline convergence or DOE/RSO work.",
        "",
        "## Why",
        "",
        f"The rotating-wall topology gate is `{topology.get('status', '')}`. The offending wall is `{surface_169.get('name', '')}` with area `{surface_169.get('areaM2', '')}` m2, about `{surface_169.get('areaFractionOfCoeff', '')}` of the intended coefficient surface area.",
        "",
        "## Industry-Standard Check",
        "",
        output["industryDecision"],
        "",
        "## CAESES File",
        "",
        f"Open and edit: `{CURRENT_FDB}`",
        "",
        "Do not run probes or automation while CAESES has the file open. The next scripted step should run only after the manual edit is saved and CAESES is closed.",
        "",
        "## Native Geometry Repair",
        "",
        "- Keep `|02_solid|final` as the rotating propeller object.",
        "- Create or update `|02_solid|gearcase_final` as the stationary installed body.",
        "- Include the smooth nose cap and a central bore plug in that body/export scope.",
        "- Color/name all fairing and bore-plug patches as `gearcase_wall`.",
        "- Bind `hubBoreRadius` to `GEARCASE_BORE_PLUG_RADIUS = 25.7175 mm`.",
        "- Bind `boreAftZ` to `GEARCASE_BORE_AFT_Z = 50.8 mm` or the native hub aft-face expression if available.",
        "",
        "## Updated Scaffold",
        "",
        f"Use: `{FEATURE_SCAFFOLD}`",
        "",
        "Scaffold checks:",
        "",
    ]
    for name, value in checks.items():
        lines.append(f"- `{name}`: `{'PASS' if value else 'FAIL'}`")
    lines += [
        "",
        "## Gates After Manual Save",
        "",
        "```powershell",
        post_save_command,
        "```",
        "",
        "After shape/object proof passes:",
        "",
        "```powershell",
        domain_command,
        "```",
        "",
        "After re-mesh and zero-iteration MRF setup audit:",
        "",
        "```powershell",
        topology_command,
        "```",
        "",
        "## Pass Criteria Before Baseline",
        "",
    ]
    for item in output["passCriteriaBeforeBaseline"]:
        lines.append(f"- {item}")
    lines += [
        "",
        "## Source Artifacts",
        "",
        f"- Topology gate: `{TOPOLOGY_GATE}`",
        f"- Repair operator JSON: `{json_path}`",
        f"- Repair operator CSV: `{csv_path}`",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": output["status"], "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0 if all_scaffold_ok and topology_blocked else 2


if __name__ == "__main__":
    raise SystemExit(main())
