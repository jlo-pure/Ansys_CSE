import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530"

OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
CURRENT_STATE = PLANS / "CAESES44_USER_TIP015_GOAL_CURRENT_STATE_20260530.json"
DOE_MANIFEST = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"
CREATE_FUNCTION = ROOT / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_csv(path, rows):
    fieldnames = [
        "rowType",
        "name",
        "caesesPath",
        "baseline",
        "expression",
        "status",
        "gate",
        "note",
    ]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def manifest_parameter_map(manifest):
    return {item.get("name"): item for item in manifest.get("parameters", [])}


def main():
    operator = read_json(OPERATOR)
    current = read_json(CURRENT_STATE)
    manifest = read_json(DOE_MANIFEST)
    parameters = manifest_parameter_map(manifest)
    manual = current.get("requiredManualEdit") or {}
    source_project = current.get("sourceProject") or operator.get("sourceProject", "")
    stale_base_project = current.get("staleBaseProject") or operator.get("staleBaseProject", "C:\\caeses\\propeller.fdb")
    guard_time = (
        current.get("sourceProjectLastWriteUtcAtBlockedProbe")
        or operator.get("sourceProjectLastWriteUtcAtProbe")
        or "2026-05-30T06:52:00.1368947Z"
    )
    post_save_command = current.get("nextCommand") or operator.get("postSaveProbeCommand", "")
    post_domain_command = current.get("nextDomainCommand") or operator.get("postShapeDomainCommand", "")

    gearcase_globals = [
        {
            "rowType": "global_parameter",
            "name": "GEARCASE_NOSE_LENGTH",
            "caesesPath": "|00_parameters|GEARCASE_NOSE_LENGTH",
            "baseline": parameters.get("GEARCASE_NOSE_LENGTH", {}).get("baseline", 142.875),
            "expression": "142.875",
            "status": "required_before_save",
            "gate": "gearcase_shape_gate",
            "note": "Native CAESES parameter for future Workbench/DesignXplorer/optiSLang installed-branch DOE.",
        },
        {
            "rowType": "global_parameter",
            "name": "GEARCASE_TIP_RADIUS",
            "caesesPath": "|00_parameters|GEARCASE_TIP_RADIUS",
            "baseline": parameters.get("GEARCASE_TIP_RADIUS", {}).get("baseline", 5.0),
            "expression": "5.0",
            "status": "required_before_save",
            "gate": "gearcase_shape_gate",
            "note": "Finite nose tip radius; avoids a singular centerline tip.",
        },
        {
            "rowType": "global_parameter",
            "name": "GEARCASE_BLEND_LENGTH",
            "caesesPath": "|00_parameters|GEARCASE_BLEND_LENGTH",
            "baseline": parameters.get("GEARCASE_BLEND_LENGTH", {}).get("baseline", 7.5),
            "expression": "7.5",
            "status": "required_before_save",
            "gate": "gearcase_shape_gate",
            "note": "Hub/fairing transition length while preserving root face and bore coverage.",
        },
    ]

    feature_argument_bindings = [
        {
            "rowType": "feature_argument",
            "name": "hubRadius",
            "caesesPath": "|02_solid|gearcase_final.hubRadius",
            "baseline": 57.15,
            "expression": "RADIUS * RADIUS_HUB_NORMALIZED",
            "status": "required_binding",
            "gate": "shape_acceptance",
            "note": "Keeps the fairing tied to the 4.5 inch hub on the 15 inch propeller.",
        },
        {
            "rowType": "feature_argument",
            "name": "noseLength",
            "caesesPath": "|02_solid|gearcase_final.noseLength",
            "baseline": 142.875,
            "expression": "GEARCASE_NOSE_LENGTH",
            "status": "required_binding",
            "gate": "future_installed_doe",
            "note": "Bind to global parameter instead of hard-coded 2.5 * hubRadius so ANSYS can vary it later.",
        },
        {
            "rowType": "feature_argument",
            "name": "tipRadius",
            "caesesPath": "|02_solid|gearcase_final.tipRadius",
            "baseline": 5.0,
            "expression": "GEARCASE_TIP_RADIUS",
            "status": "required_binding",
            "gate": "future_installed_doe",
            "note": "Bind to global parameter for a meshable finite nose radius.",
        },
        {
            "rowType": "feature_argument",
            "name": "blendLength",
            "caesesPath": "|02_solid|gearcase_final.blendLength",
            "baseline": 7.5,
            "expression": "GEARCASE_BLEND_LENGTH",
            "status": "required_binding",
            "gate": "future_installed_doe",
            "note": "Bind to global parameter for future installed-branch fairing sweeps.",
        },
        {
            "rowType": "feature_argument",
            "name": "rootZ",
            "caesesPath": "|02_solid|gearcase_final.rootZ",
            "baseline": -63.5,
            "expression": "-63.5",
            "status": "required_binding",
            "gate": "shape_acceptance",
            "note": "Current upstream hub-face station; keep fixed until the shaft/hub reference is formalized.",
        },
        {
            "rowType": "feature_argument",
            "name": "wallColor",
            "caesesPath": "|02_solid|gearcase_final.wallColor",
            "baseline": "gearcase_wall",
            "expression": "gearcase_wall",
            "status": "required_binding",
            "gate": "wall_label_gate",
            "note": "Required named wall identity for ANSYS/Fluent separated installed-load reports.",
        },
    ]

    shape_requirements = [
        {
            "rowType": "shape_requirement",
            "name": "outboard_gearcase_emulation",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": "stationary smooth upstream fairing",
            "expression": "axis-aligned gearcase_wall body upstream of prop hub",
            "status": "required_before_save",
            "gate": "installed_outboard_geometry",
            "note": "Emulates the outboard lower-unit bullet/nose-cone ahead of the propeller instead of testing a bare flat hub face.",
        },
        {
            "rowType": "shape_requirement",
            "name": "flat_hub_face_and_bore_coverage",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": ">= 51.435 mm radial envelope",
            "expression": "hubRadius = RADIUS * RADIUS_HUB_NORMALIZED",
            "status": "required_before_save",
            "gate": "shape_acceptance",
            "note": "The stationary fairing must cover the flat upstream hub face and center bore, not just create a narrow shaft bullet.",
        },
        {
            "rowType": "shape_requirement",
            "name": "first_cfd_bore_flow_path_policy",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": "closed/covered upstream bore",
            "expression": "no open hub-center through-flow path in the water-only first CFD branch",
            "status": "required_before_save",
            "gate": "water_only_cfd_assumption",
            "note": "Do not let the hub hole become an unphysical water bypass. Model exhaust or shaft leakage only as a later explicit installed-system feature.",
        },
        {
            "rowType": "shape_requirement",
            "name": "minimum_lower_unit_body_radius",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": ">= 0.90 * hubRadius",
            "expression": "radial envelope >= 51.435 mm for the 4.5 inch hub",
            "status": "required_before_save",
            "gate": "shape_acceptance",
            "note": "The fairing must be a gearcase-scale body, not a thin shaft bullet that leaves most of the flat hub face exposed.",
        },
        {
            "rowType": "shape_requirement",
            "name": "smooth_finite_nose",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": "GEARCASE_TIP_RADIUS = 5.0",
            "expression": "tipRadius = GEARCASE_TIP_RADIUS",
            "status": "required_before_save",
            "gate": "mesh_readiness",
            "note": "Use a finite rounded nose tip instead of a singular point so Fluent meshing does not inherit a needle vertex.",
        },
        {
            "rowType": "shape_requirement",
            "name": "smooth_gap_free_hub_blend",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": "GEARCASE_BLEND_LENGTH = 7.5",
            "expression": "blendLength = GEARCASE_BLEND_LENGTH",
            "status": "required_before_save",
            "gate": "shape_acceptance",
            "note": "The fairing-to-hub transition must be smooth and gap-free before any stationary-domain mesh is released.",
        },
        {
            "rowType": "shape_requirement",
            "name": "separate_stationary_appendage",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": "gearcase_wall",
            "expression": "wallColor = gearcase_wall",
            "status": "required_before_save",
            "gate": "load_accounting",
            "note": "Keep the nose cone as stationary gearcase_wall and exclude it from prop-only shaft torque, KT, KQ, and eta0.",
        },
    ]

    object_rows = [
        {
            "rowType": "object_path",
            "name": "|02_solid|gearcase_final",
            "caesesPath": "|02_solid|gearcase_final",
            "baseline": "",
            "expression": "GearcaseNoseConeBrep instance",
            "status": "preferred_required",
            "gate": "object_path_probe",
            "note": "Dedicated stationary BRep/solid export for the installed outboard fairing.",
        },
        {
            "rowType": "object_path",
            "name": "|02_solid|hub",
            "caesesPath": "|02_solid|hub",
            "baseline": "",
            "expression": "",
            "status": "rejected_production_fairing",
            "gate": "object_path_probe",
            "note": "Diagnostic rotating hub scope only; not the installed stationary fairing.",
        },
        {
            "rowType": "object_path",
            "name": "|02_solid|final",
            "caesesPath": "|02_solid|final",
            "baseline": "",
            "expression": "",
            "status": "rejected_production_fairing",
            "gate": "object_path_probe",
            "note": "Diagnostic full propeller object only; do not use for stationary gearcase loads.",
        },
    ]

    rows = gearcase_globals + feature_argument_bindings + shape_requirements + object_rows
    package = {
        "status": "GEARCASE_PREEDIT_PACKAGE_READY_WAITING_FOR_MANUAL_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": stale_base_project,
        "stalePathWarning": current.get("stalePathWarning", operator.get("stalePathWarning", "")),
        "currentBranchStatus": current.get("currentBranchStatus", ""),
        "currentBranchOperator": str(OPERATOR),
        "fdbMustBeNewerThanUtc": guard_time,
        "featureDefinition": operator.get("featureDefinition", "GearcaseNoseConeBrep"),
        "createFunctionSource": str(CREATE_FUNCTION),
        "preferredObjectPath": manual.get("preferredObjectPath", "|02_solid|gearcase_final"),
        "requiredWallIdentity": manual.get("requiredWallIdentity", "gearcase_wall"),
        "globalParameters": gearcase_globals,
        "featureArgumentBindings": feature_argument_bindings,
        "shapeRequirements": shape_requirements,
        "firstCfdBorePolicy": {
            "status": "closed_or_covered_for_water_only_branch",
            "reason": "A visible hub hole is a real geometry detail, but leaving it open in a water-only propeller CFD setup creates an artificial bypass unless exhaust or shaft leakage is intentionally modeled.",
            "futureFeatureTrigger": "Only open or parameterize the bore after the baseline installed-water solution is validated and exhaust/shaft leakage is part of the study objective.",
        },
        "standardBasis": [
            {
                "source": "ITTC Recommended Procedure 7.5-02-03-02.1 Open Water Test",
                "url": "https://ittc.info/media/11808/75-02-03-021.pdf",
                "appliesTo": "streamlined upstream cap/fairing, smooth hub connection, recorded cap geometry, and separated appendage force accounting",
            },
            {
                "source": "Kongsberg Maritime Propeller Open Water Test",
                "url": "https://www.kongsbergmaritime.com/services/hydrodynamic-research-centre/cavitation-tunnel-testing/propeller-open-water-test/",
                "appliesTo": "non-rotating smooth transition between upstream shaft and propeller hub",
            },
            {
                "source": "Ansys Fluent User's Guide, Moving/Multiple Reference Frames",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_mzrrf.html",
                "appliesTo": "separate rotating/stationary cell zones and interface treatment before steady MRF reporting",
            },
        ],
        "objectPathPolicy": object_rows,
        "postSaveProbeCommand": post_save_command,
        "postShapeDomainCommand": post_domain_command,
        "readyForDoeRso": False,
        "industryDecision": (
            "Create the smooth outboard nose cone as a native CAESES stationary BRep/solid with global "
            "gearcase parameters. Keep gearcase_wall separate from rotating propeller walls, shaft torque, "
            "and prop-only KT/KQ/eta."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(package, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 TIP0.15 Gearcase Pre-Edit Package - 2026-05-30",
        "",
        f"Status: `{package['status']}`",
        "",
        "## Purpose",
        "",
        "This package turns the manual CAESES nose-cone edit into optimization-ready native parameter requirements.",
        "The feature can still be created manually, but these global parameters should exist before saving so the installed branch can later be driven from Workbench/DesignXplorer/optiSLang.",
        "",
        "## Source Authority",
        "",
        f"- Active source: `{source_project}`",
        f"- Do not open for this branch: `{stale_base_project}`",
        f"- Guard timestamp: `{guard_time}`",
        f"- Current branch operator: `{OPERATOR}`",
        "",
        "## Required Global Parameters",
        "",
        "| Name | CAESES Path | Baseline |",
        "|---|---|---:|",
    ]
    for row in gearcase_globals:
        md.append(f"| `{row['name']}` | `{row['caesesPath']}` | `{row['baseline']}` |")
    md.extend(
        [
            "",
            "## Feature Argument Bindings",
            "",
            "| Argument | Expression | Gate |",
            "|---|---|---|",
        ]
    )
    for row in feature_argument_bindings:
        md.append(f"| `{row['name']}` | `{row['expression']}` | `{row['gate']}` |")
    md.extend(
        [
            "",
            "## Shape Requirements",
            "",
            "| Requirement | Baseline | Gate |",
            "|---|---|---|",
        ]
    )
    for row in shape_requirements:
        md.append(f"| `{row['name']}` | `{row['baseline']}` | `{row['gate']}` |")
    md.extend(
        [
            "",
            "## Bore Policy For First CFD",
            "",
            "The center hub hole should be closed or covered by the stationary fairing for the first water-only installed branch. Leave a through-hub bore open only when exhaust flow or shaft leakage is explicitly modeled as a separate installed-system feature.",
            "",
            "",
            "## Object Policy",
            "",
            "- Preferred production object: `|02_solid|gearcase_final`.",
            "- Rejected production fairing objects: `|02_solid|hub`, `|02_solid|final`.",
            "- Required wall identity: `gearcase_wall`.",
            f"- The source `.fdb` must be newer than `{package['fdbMustBeNewerThanUtc']}` before running the probe.",
            "",
            "## Standard Basis",
            "",
            "- ITTC open-water practice supports a streamlined upstream cap/fairing, smooth hub connection, recorded cap geometry, and separate appendage force accounting.",
            "- Kongsberg open-water practice describes a non-rotating smooth transition between the upstream shaft and propeller hub, matching the stationary `gearcase_wall` split.",
            "- Fluent MRF setup keeps rotating propeller walls and stationary installed appendage walls separated before torque/thrust reporting.",
            "",
            "## Post-Save Probe",
            "",
            "```powershell",
            package["postSaveProbeCommand"],
            "```",
            "",
            "## Industry Decision",
            "",
            package["industryDecision"],
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")
    print(json.dumps({"status": package["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))


if __name__ == "__main__":
    main()
