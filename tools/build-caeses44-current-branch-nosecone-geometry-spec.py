import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
OPERATOR = PLANS / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
MANUAL_CARD = PLANS / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json"
SHAPE_GATE = PLANS / "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.json"
FIRST_CFD = PLANS / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.json"
ACT_CARD = PLANS / "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "unit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def scalar(value):
    if isinstance(value, float):
        return f"{value:.14g}"
    return str(value)


def main():
    status = read_json(STATUS)
    operator = read_json(OPERATOR)
    manual_card = read_json(MANUAL_CARD)
    shape_gate = read_json(SHAPE_GATE)
    first_cfd = read_json(FIRST_CFD)
    act_card = read_json(ACT_CARD)

    targets = shape_gate.get("targets") or {}
    required_geometry = first_cfd.get("requiredGeometry") or {}
    model_fidelity = first_cfd.get("modelFidelity") or operator.get("modelFidelity") or {}
    standard_check = shape_gate.get("standardCheck") or {}
    prop_params = operator.get("currentPropellerParameters") or manual_card.get("currentPropellerParameters") or {}

    source_project = status.get("sourceProject") or operator.get("sourceProject")
    required_object = status.get("requiredObjectPath") or operator.get("requiredObjectPath")
    required_wall = status.get("requiredWallName") or operator.get("requiredWallName")

    dimensions = [
        ("DIAMETER", targets.get("diameterMm"), "mm", "Current 15 inch propeller diameter."),
        ("HUB_DIAMETER", targets.get("hubDiameterMm"), "mm", "Current 4.5 inch hub diameter."),
        ("GEARCASE_BULLET_RADIUS", targets.get("bulletRadiusMm"), "mm", "Derived from RADIUS * RADIUS_HUB_NORMALIZED; this is not a rotating prop-wall load surface."),
        ("GEARCASE_NOSE_LENGTH", targets.get("noseLengthMm"), "mm", "Baseline upstream bullet/nose length for the first installed branch."),
        ("GEARCASE_TIP_RADIUS", targets.get("tipRadiusMm"), "mm", "Finite nose radius; prevents a singular sharp point."),
        ("GEARCASE_BLEND_LENGTH", targets.get("blendLengthMm"), "mm", "Short smooth hub/fairing transition length."),
        ("MIN_AXIAL_SPAN", targets.get("minAxialSpanMm"), "mm", "Shape gate lower bound for a real fairing instead of a flat cap."),
        ("MIN_GEARCASE_RADIUS", targets.get("minGearcaseRadiusMm"), "mm", "Rejects undersized nose cones that do not cover the hub face."),
        ("MIN_ROOT_FACE_COVERAGE_RADIUS", targets.get("minRootFaceCoverageRadiusMm"), "mm", "Coverage requirement for the flat hub face."),
        ("HUB_BORE_PROBE_RADIUS", targets.get("hubBoreProbeRadiusMm"), "mm", "Probe radius used to reject an open water bypass through the center bore."),
        ("MIN_NOSE_TIP_RADIUS", targets.get("minNoseTipRadiusMm"), "mm", "Lower acceptable tip radius bound."),
        ("MAX_NOSE_TIP_RADIUS", targets.get("maxNoseTipRadiusMm"), "mm", "Upper acceptable tip radius bound for this first branch."),
        ("MAX_PROFILE_REVERSE_GROWTH", targets.get("maxProfileReverseGrowthMm"), "mm", "Rejects reverse-growing/lumpy radius profiles after the root shoulder peak."),
        ("MAX_PROFILE_ADJACENT_DROP", targets.get("maxProfileAdjacentDropMm"), "mm", "Rejects abrupt nose radius kinks that can pass a bounding-box-only check."),
        ("MAX_GEARCASE_RADIUS", targets.get("maxGearcaseRadiusMm"), "mm", "Rejects geometry that grows well beyond the hub scale."),
        ("MAX_CENTER_OFFSET", targets.get("maxCenterOffsetMm"), "mm", "Axisymmetry/centering tolerance for the accepted shape."),
    ]

    rows = [
        {
            "rowType": "source",
            "name": "current_branch_fdb",
            "status": "manual_save_required",
            "value": source_project,
            "unit": "",
            "note": "Do not use the stale C:\\caeses\\propeller.fdb sample for this branch.",
        },
        {
            "rowType": "identity",
            "name": "production_object",
            "status": "required",
            "value": required_object,
            "unit": "",
            "note": "Persistent stationary CAESES BRep object under 02_solid.",
        },
        {
            "rowType": "identity",
            "name": "wall_name",
            "status": "required",
            "value": required_wall,
            "unit": "",
            "note": "Named stationary gearcase wall for installed-load reporting.",
        },
        {
            "rowType": "model_fidelity",
            "name": "axisymmetric_outboard_nose_cap",
            "status": "first_branch_scope",
            "value": model_fidelity.get("class", "axisymmetric_outboard_nose_cap"),
            "unit": "",
            "note": "Smooth outboard gearcase-emulating bullet, not a full lower-unit/skeg/exhaust model.",
        },
        {
            "rowType": "axis",
            "name": "source_axis",
            "status": "current_shape_gate_convention",
            "value": targets.get("sourceAxis", ""),
            "unit": "",
            "note": "Keep this convention synchronized with the existing CAESES/export probes.",
        },
    ]
    for name, value, unit, note in dimensions:
        rows.append(
            {
                "rowType": "dimension",
                "name": name,
                "status": "target" if value not in ("", None) else "missing",
                "value": scalar(value),
                "unit": unit,
                "note": note,
            }
        )
    rows.extend(
        [
            {
                "rowType": "acceptance",
                "name": "closed_or_covered_center_bore",
                "status": "required",
                "value": required_geometry.get("boreFlowPathPolicy", "closed_or_covered_for_water_only_branch"),
                "unit": "",
                "note": "First water-only CFD branch rejects an open bore bypass unless exhaust/shaft leakage is intentionally modeled.",
            },
            {
                "rowType": "acceptance",
                "name": "smooth_radius_profile",
                "status": "required",
                "value": (
                    f"maxReverseGrowthMm={scalar(targets.get('maxProfileReverseGrowthMm'))}; "
                    f"maxAdjacentDropMm={scalar(targets.get('maxProfileAdjacentDropMm'))}"
                ),
                "unit": "",
                "note": "A fairing with a lumpy, reverse-growing, or abrupt radius profile is rejected even if its bounding box is acceptable.",
            },
            {
                "rowType": "acceptance",
                "name": "prop_load_accounting",
                "status": "required",
                "value": required_geometry.get("propellerWallPolicy", ""),
                "unit": "",
                "note": "Prop-only KT/KQ/eta and shaft torque stay on rotating propeller walls only.",
            },
            {
                "rowType": "acceptance",
                "name": "installed_load_accounting",
                "status": "required",
                "value": "gearcase_wall axial force reported separately",
                "unit": "",
                "note": "Installed-system load can include gearcase_wall, but prop-only efficiency cannot.",
            },
            {
                "rowType": "downstream_gate",
                "name": "act_no_solve",
                "status": act_card.get("status", "blocked"),
                "value": f"P1-P13; rowCount={act_card.get('postGearcaseNoSolveDpRowCount', '')}",
                "unit": "",
                "note": "Workbench ACT refresh/readback/DP replay starts only after the geometry/domain gate passes.",
            },
        ]
    )

    spec = {
        "status": "CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "geometryReadyForAct": status.get("geometryReadyForAct"),
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "modelFidelity": model_fidelity,
        "notFullLowerUnit": model_fidelity.get("notFullLowerUnit", True),
        "notModeled": model_fidelity.get("notModeled", []),
        "currentPropellerParameters": prop_params,
        "targets": targets,
        "standardCheck": standard_check,
        "firstCfdBorePolicy": first_cfd.get("firstCfdBorePolicy", {}),
        "propellerLoadPolicy": required_geometry.get("propellerWallPolicy", ""),
        "gearcaseLoadPolicy": "gearcase_wall loads are stationary installed-system reports and are excluded from prop-only KT/KQ/eta and shaft torque.",
        "readyForAct": False,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": (
            "Use a smooth stationary outboard-style nose cone/bullet to remove the flat hub-face/open-bore flow artifact, "
            "but keep it as a separate gearcase_wall body. This follows open-water test practice of a smooth non-rotating upstream hub transition "
            "and keeps appendage/fairing loads separate from prop-only KT/KQ/eta and shaft torque."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(spec, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Nose-Cone Geometry Spec - 2026-05-31",
        "",
        f"Status: `{spec['status']}`",
        "",
        "## Current Branch",
        "",
        f"- Source: `{source_project}`",
        f"- Current status: `{spec['currentBranchStatus']}`",
        f"- Current source evidence fresh: `{spec['currentSourceEvidenceFresh']}`",
        f"- Required object: `{required_object}`",
        f"- Required wall: `{required_wall}`",
        "",
        "## Geometry Intent",
        "",
        "Create a smooth stationary outboard gearcase-emulating nose cone/bullet at the hub. It should cover the flat hub face and center bore for the first water-only CFD branch. It is not a rotating hub cap and not a complete lower-unit/skeg/exhaust model.",
        "",
        "## Target Dimensions",
        "",
        "| Name | Value | Unit |",
        "|---|---:|---|",
    ]
    for name, value, unit, _note in dimensions:
        lines.append(f"| `{name}` | `{scalar(value)}` | `{unit}` |")

    lines.extend(
        [
            "",
            "## CAESES Parameters To Preserve",
            "",
            "| Name | Value |",
            "|---|---:|",
        ]
    )
    for name, value in prop_params.items():
        lines.append(f"| `{name}` | `{value}` |")

    lines.extend(
        [
            "",
            "## Acceptance Rules",
            "",
            "- Expose the production object as exactly `|02_solid|gearcase_final`.",
            "- Assign the stationary wall identity `gearcase_wall`.",
            "- Cover or close the hub center bore for this first water-only branch.",
            "- Pass the radius-profile smoothness gate: no lumpy/reverse-growing profile after the shoulder and no abrupt radius kink.",
            "- Keep `gearcase_wall` out of prop-only KT/KQ/eta and shaft torque.",
            "- Report `gearcase_wall` axial force separately as installed-system load.",
            "- Do not run Workbench ACT, Meshing, Fluent, DOE, or RSO until the fresh current-source geometry/domain gate passes.",
            "",
            "## Industry Decision",
            "",
            spec["industryDecision"],
            "",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch Nose-Cone Geometry Spec"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "A current-branch nose-cone geometry spec is now generated at "
                + f"`{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + "It consolidates the target dimensions from the shape gate, the active `.fdb`, the required `|02_solid|gearcase_final` / `gearcase_wall` identities, "
                + "the closed-bore/flat-face coverage rule, and the prop-only versus installed-load accounting split. "
                + "It remains waiting for the manual CAESES save and does not release Workbench ACT, Meshing, Fluent, DOE, or RSO.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": spec["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
