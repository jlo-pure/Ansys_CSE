import base64
import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
TOOLS = ROOT / "tools"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
SPEC = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json"
SOURCE_FSC = TOOLS / "caeses44-gearcase-final-feature-create-function.fsc"
FDF_PATH = TOOLS / "GearcaseNoseConeBrep.fdf"
PROBE_CONTRACT = TOOLS / "caeses44-current-branch-copy-first-fdf-loader-probe.fsc"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_20260531"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "decision"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def append_workflow(marker, text):
    if not WORKFLOW.exists():
        return
    current = WORKFLOW.read_text(encoding="ascii", errors="ignore")
    if marker in current:
        return
    WORKFLOW.write_text(current.rstrip() + "\n\n" + text.strip() + "\n", encoding="ascii")


def feature_attribute(ftype, name, default, label, description, required=True):
    required_token = "true" if required else "false"
    return (
        f'[{ftype}, "{name}", "{default}", "{description}", {required_token}, false, "", '
        f'"{label}", 100, 0, "", false, "", false, "", "", "", "", "", false, true, "", "", "", []]'
    )


def build_fdf(create_function_text):
    payload = base64.b64encode(create_function_text.encode("utf-8")).decode("ascii")
    attributes = [
        feature_attribute(
            "FDouble",
            "hubRadius",
            "57.15",
            "Hub Radius",
            "Stationary gearcase bullet radius in millimeters; baseline equals 4.5 inch hub diameter / 2.",
        ),
        feature_attribute(
            "FDouble",
            "noseLength",
            "142.875",
            "Nose Length",
            "Upstream smooth nose-cone length in millimeters; first baseline is 2.5 hub radii.",
        ),
        feature_attribute(
            "FDouble",
            "tipRadius",
            "5.0",
            "Tip Radius",
            "Finite nose tip radius in millimeters to avoid a singular point.",
        ),
        feature_attribute(
            "FDouble",
            "blendLength",
            "7.5",
            "Blend Length",
            "Short hub-radius shoulder before the smooth nose starts.",
        ),
        feature_attribute(
            "FDouble",
            "rootZ",
            "-63.5",
            "Root Z",
            "CAESES Z location of the upstream flat hub face covered by the gearcase root disk.",
        ),
        feature_attribute(
            "FDouble",
            "hubBoreRadius",
            "25.7175",
            "Hub Bore Radius",
            "Stationary bore-plug radius in millimeters; baseline covers the 4.5 inch hub center bore.",
        ),
        feature_attribute(
            "FDouble",
            "boreAftZ",
            "50.8",
            "Bore Aft Z",
            "Aft CAESES Z location for the stationary bore plug through the hub.",
        ),
        feature_attribute(
            "FColor",
            "wallColor",
            "gearcase_wall",
            "Wall Color",
            "Custom CAESES BRep color/name intended to transfer to ANSYS as gearcase_wall.",
        ),
    ]
    members = [
        '[FBrep, "|gearcase_final", "", false, true, true, ""]',
        '[FBrep, "|gearcase_solid", "", false, true, false, ""]',
        '[FBrepSolidFromIntersections, "|gearcase_sfi", "", false, true, false, ""]',
        '[FBrep, "|root_cap_brep", "", false, true, false, ""]',
        '[FBrep, "|root_cyl_brep", "", false, true, false, ""]',
        '[FBrep, "|bore_cyl_brep", "", false, true, false, ""]',
        '[FBrep, "|bore_aft_cap_brep", "", false, true, false, ""]',
        '[FBrep, "|nose_brep", "", false, true, false, ""]',
        '[FBrep, "|tip_cap_brep", "", false, true, false, ""]',
        '[FLine, "|gearcase_axis", "", false, true, false, ""]',
        '[FLine, "|root_close", "", false, true, false, ""]',
        '[FLine, "|root_cyl", "", false, true, false, ""]',
        '[FLine, "|tip_close", "", false, true, false, ""]',
        '[FLine, "|bore_outer", "", false, true, false, ""]',
        '[FLine, "|bore_aft_close", "", false, true, false, ""]',
        '[FBSplineCurve, "|nose_outer", "", false, true, false, ""]',
        '[F3DPoint, "|p_axis_root", "", false, true, false, ""]',
        '[F3DPoint, "|p_axis_tip", "", false, true, false, ""]',
        '[F3DPoint, "|p_axis_aft", "", false, true, false, ""]',
        '[F3DPoint, "|p_root", "", false, true, false, ""]',
        '[F3DPoint, "|p_blend", "", false, true, false, ""]',
        '[F3DPoint, "|p_tip", "", false, true, false, ""]',
        '[F3DPoint, "|p_bore_root", "", false, true, false, ""]',
        '[F3DPoint, "|p_bore_aft", "", false, true, false, ""]',
        '[FDouble, "zBlend", "", false, true, false, ""]',
        '[FDouble, "zTip", "", false, true, false, ""]',
    ]
    return "\n".join(
        [
            "featureDefinition GearcaseNoseConeBrep() {",
            '   .addDocu("<p class=\\"standardText\\">Creates a smooth stationary outboard gearcase nose-cone BRep for the CAESES 4.4 marine propeller branch. The feature closes the flat hub face with a hub-radius root disk, adds a central stationary bore plug through the hub, uses a short cylindrical shoulder, and revolves a smooth spline to a finite upstream tip.</p>", "DetailedDescription");',
            '   .setDefinitionsAndMembersV3([[], ' + ", ".join(members) + "]);",
            '   .setCreatorByHistory("[B64]' + payload + '");',
            "   .setRecreateOnUpdate(true);",
            "   .setIsDrawable(true);",
            "   .setFunctions([]);",
            "   .setCanCreate(true);",
            "   .setCanExec(true);",
            "   .setDefaultAutomaticUpdate(false);",
            '   .setLabel("Gearcase Nose Cone BRep");',
            "   .release(false);",
            "   .setUpdateOnUserRequest(false);",
            "   .setDefaultPreviewEnabled(false);",
            '   .setTimeStamp("2026-05-31T00:00:00");',
            '   .setVersion("4.4.0");',
            "   .setAttributesV3([" + ", ".join(attributes) + "]);",
            "   .setIconData(NULL);",
            "   .setCustomAttributes(NULL);",
            "   .registerFeature();",
            "}",
            "",
        ]
    )


def build_probe_contract(source_project):
    escaped_source = source_project.replace("\\", "\\\\")
    return "\n".join(
        [
            "// CAESES 4.4 copy-first FDF loader probe contract.",
            "//",
            "// This file is intentionally conservative. It is not a production-source mutator.",
            "// Run only on a copied .fdb after GearcaseNoseConeBrep.fdf load/import command syntax is confirmed.",
            "// The current production source remains unchanged until a copy-only probe proves:",
            "// - a persistent GearcaseNoseConeBrep feature definition can be loaded;",
            "// - the feature instance exposes |02_solid|gearcase_final;",
            "// - gearcase_wall transfers as the stationary wall identity;",
            "// - the central bore plug is included in the exported gearcase BRep;",
            "// - gearcase_final.step or gearcase_final.sat exports as a real BRep body.",
            "",
            'echo("CODEX_FDF_LOADER_CONTRACT|begin")',
            f'echo("CODEX_FDF_LOADER_CONTRACT|source|{escaped_source}")',
            'echo("CODEX_FDF_LOADER_CONTRACT|fdf|C:\\\\AI_projects\\\\Ansys_CSE\\\\tools\\\\GearcaseNoseConeBrep.fdf")',
            'echo("CODEX_FDF_LOADER_CONTRACT|blocked_until_caeses_fdf_load_command_confirmed")',
            "",
            "// Intended post-load readback/export checks on a copied project:",
            "// exists(|02_solid|gearcase_final)",
            "// |02_solid|gearcase_final.exportStep(\"gearcase_final.step\")",
            "// |02_solid|gearcase_final.exportSat(\"gearcase_final.sat\")",
            "// wall/color/name readback contains gearcase_wall",
            "",
        ]
    )


def main():
    status = read_json(STATUS)
    spec = read_json(SPEC)
    create_function_text = SOURCE_FSC.read_text(encoding="ascii")
    source_project = status.get("sourceProject") or spec.get("sourceProject") or ""
    required_object = status.get("requiredObjectPath") or spec.get("requiredObjectPath") or "|02_solid|gearcase_final"
    required_wall = status.get("requiredWallName") or spec.get("requiredWallName") or "gearcase_wall"

    fdf_text = build_fdf(create_function_text)
    probe_text = build_probe_contract(source_project)
    FDF_PATH.write_text(fdf_text, encoding="ascii")
    PROBE_CONTRACT.write_text(probe_text, encoding="ascii")

    fdf_checks = [
        ("feature_definition", "featureDefinition GearcaseNoseConeBrep()", "pass"),
        ("creator_history_b64", '.setCreatorByHistory("[B64]', "pass"),
        ("attribute_hub_radius", '[FDouble, "hubRadius"', "pass"),
        ("attribute_nose_length", '[FDouble, "noseLength"', "pass"),
        ("attribute_hub_bore_radius", '[FDouble, "hubBoreRadius"', "pass"),
        ("attribute_bore_aft_z", '[FDouble, "boreAftZ"', "pass"),
        ("attribute_wall_color", '[FColor, "wallColor"', "pass"),
        ("type_provider", '[FBrep, "|gearcase_final", "", false, true, true, ""]', "pass"),
        ("member_bore_cyl_brep", '[FBrep, "|bore_cyl_brep"', "pass"),
        ("member_bore_aft_cap_brep", '[FBrep, "|bore_aft_cap_brep"', "pass"),
        ("solid_intersections_member", "FBrepSolidFromIntersections", "pass"),
        ("register_feature", ".registerFeature();", "pass"),
    ]
    rows = []
    for name, token, expected_status in fdf_checks:
        rows.append(
            {
                "rowType": "fdf_static_check",
                "name": name,
                "status": "pass" if token in fdf_text else "fail",
                "evidence": token,
                "decision": "Static contract token required before copy-only CAESES load probe.",
            }
        )
    rows.extend(
        [
            {
                "rowType": "guard",
                "name": "copy_first_only",
                "status": "required",
                "evidence": str(PROBE_CONTRACT),
                "decision": "Load/instantiate only on a duplicate .fdb until the load command and exported body are proven.",
            },
            {
                "rowType": "guard",
                "name": "production_source_apply",
                "status": "blocked",
                "evidence": source_project,
                "decision": "Do not mutate the active source from this contract; ask before any source-apply step.",
            },
            {
                "rowType": "probe_gap",
                "name": "caeses_fdf_load_command",
                "status": "not_confirmed",
                "evidence": "Local CAESES help proves GUI load/save FDF workflow, but no CLI load command has been proven in a copied .fdb.",
                "decision": "Next gate is a copy-only CAESES probe, not mesh/ACT/Fluent.",
            },
            {
                "rowType": "industry_check",
                "name": "smooth_stationary_gearcase",
                "status": "aligned",
                "evidence": "Local CAESES and workflow cards treat the fairing as a separate stationary BRep with named wall identity.",
                "decision": "A separate smooth nose-cone/fairing is CFD-friendlier than a blunt/open hub and keeps prop-only torque accounting clean.",
            },
        ]
    )

    report = {
        "status": "CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_CONTRACT_READY_STATIC_ONLY",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "featureDefinitionName": "GearcaseNoseConeBrep",
        "featureDefinitionPath": str(FDF_PATH),
        "createFunctionSource": str(SOURCE_FSC),
        "probeContractPath": str(PROBE_CONTRACT),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "copyFirstOnly": True,
        "productionSourceMutated": False,
        "sourceApplyAllowed": False,
        "loadCommandConfirmed": False,
        "caesesLoadedProbeRun": False,
        "readyForSourceApply": False,
        "readyForAct": False,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "schemaConfidence": "best_effort_static_not_caeses_loaded",
        "nextGate": "copy_only_caeses_fdf_load_instantiate_probe",
        "industryDecision": (
            "Continue with a native CAESES 4.4 persistent feature definition for the smooth stationary gearcase nose cone. "
            "Do not hide the fairing in downstream ANSYS repair; use ANSYS/ACT only after CAESES can regenerate and export "
            "the named BRep object and wall identity."
        ),
        "rows": rows,
    }
    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 Current Branch Copy-First FDF Loader - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Purpose",
        "",
        "Create a static, auditable CAESES `.fdf` feature-definition artifact for `GearcaseNoseConeBrep` without touching the active `.fdb`. "
        "This moves the smooth outboard gearcase/nose-cone route toward a native persistent CAESES feature while keeping the production source locked behind a copy-only proof gate.",
        "",
        "## Artifacts",
        "",
        f"- Feature definition: `{FDF_PATH}`",
        f"- Create-function source: `{SOURCE_FSC}`",
        f"- Copy-first probe contract: `{PROBE_CONTRACT}`",
        f"- Active source, not mutated: `{source_project}`",
        "",
        "## Guards",
        "",
        f"- Copy-first only: `{report['copyFirstOnly']}`",
        f"- Production source mutated: `{report['productionSourceMutated']}`",
        f"- Source apply allowed: `{report['sourceApplyAllowed']}`",
        f"- CAESES load command confirmed: `{report['loadCommandConfirmed']}`",
        f"- Ready for source apply: `{report['readyForSourceApply']}`",
        "",
        "## Static FDF Checks",
        "",
        "| Check | Status | Evidence |",
        "| --- | --- | --- |",
    ]
    for row in rows:
        if row["rowType"] == "fdf_static_check":
            md.append(f"| `{row['name']}` | `{row['status']}` | `{row['evidence']}` |")
    md.extend(
        [
            "",
            "## Decision",
            "",
            report["industryDecision"],
            "",
            "## Next Gate",
            "",
            "Run a CAESES_crt copy-only load/instantiate probe on a duplicate `.fdb`. Passing that gate means the copied project exposes `|02_solid|gearcase_final`, applies `gearcase_wall`, and exports a real STEP/SAT body. Only after that should we ask before applying anything to the active source.",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")

    append_workflow(
        "## 2026-05-31 - Current Branch Copy-First FDF Loader Contract",
        f"""
## 2026-05-31 - Current Branch Copy-First FDF Loader Contract

`plans\\CAESES44_CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_20260531.md` adds a static `.fdf` contract for `GearcaseNoseConeBrep` at `{FDF_PATH}` plus a copy-first loader probe contract at `{PROBE_CONTRACT}`. The active CAESES source remains unmodified. The next release gate is a duplicate-project CAESES load/instantiate/export proof for `{required_object}` and `{required_wall}`; ACT, mesh, Fluent, DOE, and RSO remain blocked until that proof exists.
""",
    )

    print(json.dumps({"status": report["status"], "fdf": str(FDF_PATH), "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
