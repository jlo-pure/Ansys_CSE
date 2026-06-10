import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
TOOLS = ROOT / "tools"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
SPEC = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json"
AUTHORITATIVE_INDEX = PLANS / "CAESES44_CURRENT_BRANCH_AUTHORITATIVE_INDEX_20260531.json"
HUB_BORE_REPAIR = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json"
FSC_SCAFFOLD = TOOLS / "caeses44-gearcase-final-feature-create-function.fsc"

STALE_BASE_PROJECT = r"C:\caeses\propeller.fdb"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def bool_status(value):
    return "pass" if value else "fail"


def as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def smoothstep(t):
    return t * t * (3.0 - 2.0 * t)


def build_profile_preview(targets, root_z=-63.5):
    hub_radius = as_float(targets.get("bulletRadiusMm"), 57.15)
    nose_length = as_float(targets.get("noseLengthMm"), 142.875)
    tip_radius = as_float(targets.get("tipRadiusMm"), 5.0)
    blend_length = as_float(targets.get("blendLengthMm"), 7.5)
    z_blend = root_z - blend_length
    active_span = max(nose_length - blend_length, 1.0e-9)
    stations = [0.0, 0.125, 0.25, 0.5, 0.75, 0.875, 1.0]
    rows = [
        {
            "station": "root_face",
            "normalized": 0.0,
            "zMm": root_z,
            "radiusMm": hub_radius,
            "role": "closed disk over flat hub face and center bore",
        },
        {
            "station": "shoulder_end",
            "normalized": 0.0,
            "zMm": z_blend,
            "radiusMm": hub_radius,
            "role": "short hub-radius shoulder before the smooth nose starts",
        },
    ]
    for station in stations[1:]:
        radius = tip_radius + (hub_radius - tip_radius) * (1.0 - smoothstep(station))
        rows.append(
            {
                "station": f"nose_{station:.3f}".rstrip("0").rstrip("."),
                "normalized": station,
                "zMm": z_blend - station * active_span,
                "radiusMm": radius,
                "role": "smooth monotone radius envelope preview",
            }
        )
    radii = [row["radiusMm"] for row in rows[1:]]
    reverse_growth = max([0.0] + [radii[index] - radii[index - 1] for index in range(1, len(radii))])
    adjacent_drop = max([0.0] + [radii[index - 1] - radii[index] for index in range(1, len(radii))])
    metrics = {
        "status": "preview_pass_not_fdb_proof" if reverse_growth <= 1.0e-9 else "preview_fail",
        "method": "smoothstep_radius_envelope_preview",
        "note": "This previews the intended monotone fairing profile; the post-save CAESES shape gate remains authoritative.",
        "rootZMm": root_z,
        "zBlendMm": z_blend,
        "zTipMm": root_z - nose_length,
        "axialSpanMm": nose_length,
        "activeNoseSpanMm": active_span,
        "previewMaxReverseGrowthMm": reverse_growth,
        "previewMaxAdjacentDropMm": adjacent_drop,
        "previewRootCoversHubRadiusMm": hub_radius,
        "previewTipRadiusMm": tip_radius,
    }
    return rows, metrics


def main():
    status = read_json(STATUS)
    spec = read_json(SPEC)
    index = read_json(AUTHORITATIVE_INDEX)
    repair = read_json(HUB_BORE_REPAIR)
    targets = spec.get("targets") or {}
    repair_targets = repair.get("targetDimensionsMm") or {}
    prop_params = spec.get("currentPropellerParameters") or {}
    fsc_text = FSC_SCAFFOLD.read_text(encoding="ascii") if FSC_SCAFFOLD.exists() else ""
    profile_preview, profile_metrics = build_profile_preview(targets)

    source_project = status.get("sourceProject") or spec.get("sourceProject") or index.get("sourceProject", "")
    required_object = status.get("requiredObjectPath") or spec.get("requiredObjectPath") or "|02_solid|gearcase_final"
    required_wall = status.get("requiredWallName") or spec.get("requiredWallName") or "gearcase_wall"
    post_save_command = status.get("nextCommand") or index.get("nextCommand", "")

    fsc_checks = [
        ("wall_color_argument", "wallColor", "Color/custom-name argument needed for gearcase_wall transfer."),
        ("root_close_disk", "root_close", "Root cap covers the flat hub face and center bore."),
        ("root_cyl_shoulder", "root_cyl", "Short hub-radius shoulder avoids an abrupt knuckle at the hub."),
        ("bore_plug_outer_surface", "bore_outer_surface", "Stationary plug side wall closes the central hub bore."),
        ("bore_plug_aft_cap", "bore_aft_cap_surface", "Aft cap prevents an internal bore through-flow path."),
        ("bore_plug_colored_brep", "bore_cyl_brep([bore_outer_surface]).setColor(wallColor)", "Bore plug side wall keeps gearcase_wall identity."),
        ("smooth_outer_spline", "nose_outer", "Smooth outer profile from hub shoulder to finite nose tip."),
        ("tip_cap", "tip_cap", "Finite nose cap closes the upstream end."),
        ("solid_from_intersections", "fbrepsolidfromintersections", "Native CAESES solid body route."),
        ("gearcase_final_brep", "brep gearcase_final", "Exportable production BRep object."),
        ("source_marker", "CODEX_GEARCASE_FEATURE|created|gearcase_final", "Console marker for manual readback."),
    ]
    fsc_audit = [
        {
            "name": name,
            "status": bool_status(token in fsc_text),
            "value": token,
            "note": note,
        }
        for name, token, note in fsc_checks
    ]
    fsc_pass = all(row["status"] == "pass" for row in fsc_audit)

    argument_map = [
        {
            "name": "hubRadius",
            "status": "set_from_current_prop",
            "value": str(targets.get("bulletRadiusMm", 57.15)),
            "note": "Use RADIUS * RADIUS_HUB_NORMALIZED, currently the 4.5 inch hub radius.",
        },
        {
            "name": "noseLength",
            "status": "set_baseline",
            "value": str(targets.get("noseLengthMm", 142.875)),
            "note": "Baseline upstream bullet length for the first installed branch.",
        },
        {
            "name": "tipRadius",
            "status": "set_baseline",
            "value": str(targets.get("tipRadiusMm", 5.0)),
            "note": "Finite radius avoids a singular sharp point.",
        },
        {
            "name": "blendLength",
            "status": "set_baseline",
            "value": str(targets.get("blendLengthMm", 7.5)),
            "note": "Short cylindrical/smooth shoulder to suppress a hub knuckle.",
        },
        {
            "name": "rootZ",
            "status": "set_from_current_hub",
            "value": "-63.5",
            "note": "Current negative-Z hub front reference used by existing current-branch gates.",
        },
        {
            "name": "hubBoreRadius",
            "status": "set_bore_plug",
            "value": str(repair_targets.get("hubBorePlugRadiusMm", status.get("hubBoreProbeRadiusMm", 25.7175))),
            "note": "Bind to GEARCASE_BORE_PLUG_RADIUS; closes the central bore wall that produced Fluent surface _169.",
        },
        {
            "name": "boreAftZ",
            "status": "set_bore_plug",
            "value": str(repair_targets.get("boreAftZMm", 50.8)),
            "note": "Bind to GEARCASE_BORE_AFT_Z or the native aft hub-face expression so the plug extends through the hub bore.",
        },
        {
            "name": "wallColor",
            "status": "set_required",
            "value": required_wall,
            "note": "Custom CAESES color/name must transfer as the stationary wall selection.",
        },
    ]

    implementation_steps = [
        f"Open only the active current branch: {source_project}.",
        f"Do not open or save {STALE_BASE_PROJECT} for this branch.",
        "Create/confirm the CAESES Feature Definition named GearcaseNoseConeBrep.",
        f"Paste the create function from {FSC_SCAFFOLD}.",
        "Add arguments hubRadius, noseLength, tipRadius, blendLength, rootZ, hubBoreRadius, boreAftZ, and wallColor using the values in the argument map.",
        f"Create a persistent feature instance under 02_solid and expose it as {required_object}.",
        f"Assign the custom wall/color identity {required_wall}; keep the body stationary and separate from |02_solid|final.",
        "Verify the root disk covers the hub face and the bore plug closes the center hole through the hub.",
        "Save the same .fdb, close CAESES, then run the guarded post-save pipeline.",
    ]

    rejection_rules = [
        "Do not union the nose cone into |02_solid|final.",
        "Do not use |02_solid|hub or |02_solid|final as the stationary gearcase body.",
        "Do not leave the center bore open in the water-only baseline branch.",
        "Do not model the full lower unit/skeg/exhaust path until the axisymmetric installed branch is validated.",
        "Do not run ACT, mesh, Fluent, DOE, or RSO from this card alone; use it only to create the CAESES body.",
    ]

    acceptance_gates = [
        f"{required_object} exists as an exportable BRep body.",
        f"{required_wall} exists as a stationary wall identity on the nose-cone body.",
        "Shape gate reports smoothNoseRadiusProfile=True and radiusProfileMatchesIntendedEnvelope=True from the current saved .fdb.",
        "Shape gate reports centerBoreClosedAtRoot=True and rootEndCoversHubFace=True.",
        "Load-accounting gate proves gearcase_wall is excluded from prop-only KT/KQ/eta and shaft torque.",
        "Zero-iteration or short MRF topology gate reports no large unclassified rotating wall like surface _169.",
    ]

    standards = [
        {
            "name": "caeses_generic_blade",
            "url": "https://docs.caeses.com/tutorials/propeller/generic-blade/",
            "note": "CAESES generic propeller modeling uses radial functions for rake, skew, pitch, chord, thickness, and camber.",
        },
        {
            "name": "caeses_propeller_design",
            "url": "https://www.caeses.com/applications/turbomachinery/propeller-design/",
            "note": "CAESES documents parametric propeller workflows with tip/hub geometry and external CFD interfacing.",
        },
        {
            "name": "ittc_podded_propulsion_2021",
            "url": "https://www.ittc.info/media/11794/75-02-03-013.pdf",
            "note": "ITTC podded-propulsor guidance distinguishes fairing/hub effects and supports smooth fairing geometry to avoid knuckles/separation.",
        },
        {
            "name": "kongsberg_open_water_test",
            "url": "https://www.kongsbergmaritime.com/services/hydrodynamic-research-centre/cavitation-tunnel-testing/propeller-open-water-test/",
            "note": "Open-water testing practice uses a smooth non-rotating transition between the upstream shaft and propeller hub.",
        },
        {
            "name": "ittc_open_water_test",
            "url": "https://ittc.info/media/11808/75-02-03-021.pdf",
            "note": "ITTC open-water procedure context supports recording hub/fairing geometry and keeping propeller performance coefficients comparable.",
        },
    ]

    rows = [
        {
            "rowType": "source",
            "name": "active_current_branch_fdb",
            "status": "manual_open",
            "value": source_project,
            "note": "Open and save this exact file only.",
        },
        {
            "rowType": "source_warning",
            "name": "stale_base_project",
            "status": "do_not_open",
            "value": STALE_BASE_PROJECT,
            "note": "Historical sample path only.",
        },
        {
            "rowType": "feature",
            "name": "GearcaseNoseConeBrep",
            "status": "native_caeses_feature_definition",
            "value": str(FSC_SCAFFOLD),
            "note": "Feature create function is the source for the smooth stationary nose cone.",
        },
        {
            "rowType": "object",
            "name": "production_object",
            "status": "required",
            "value": required_object,
            "note": "Dedicated stationary BRep body for ANSYS import and wall selection.",
        },
        {
            "rowType": "wall",
            "name": "stationary_wall_identity",
            "status": "required",
            "value": required_wall,
            "note": "Separated installed-load wall; not a prop-only torque wall.",
        },
    ]
    rows.extend({"rowType": "argument", **row} for row in argument_map)
    rows.extend({"rowType": "fsc_audit", **row} for row in fsc_audit)
    rows.append(
        {
            "rowType": "profile_metric",
            "name": "smoothstep_radius_preview",
            "status": profile_metrics["status"],
            "value": (
                f"reverseGrowth={profile_metrics['previewMaxReverseGrowthMm']:.6g}; "
                f"adjacentDrop={profile_metrics['previewMaxAdjacentDropMm']:.6g}"
            ),
            "note": profile_metrics["note"],
        }
    )
    for row in profile_preview:
        rows.append(
            {
                "rowType": "profile_preview",
                "name": row["station"],
                "status": "intended_shape",
                "value": f"zMm={row['zMm']:.6g}; radiusMm={row['radiusMm']:.6g}",
                "note": row["role"],
            }
        )
    for item in implementation_steps:
        rows.append({"rowType": "step", "name": item[:48], "status": "required", "value": item, "note": ""})
    for item in rejection_rules:
        rows.append({"rowType": "reject", "name": item[:48], "status": "required", "value": item, "note": ""})
    for item in acceptance_gates:
        rows.append({"rowType": "acceptance_gate", "name": item[:48], "status": "required", "value": item, "note": ""})
    for item in standards:
        rows.append({"rowType": "standard_reference", "name": item["name"], "status": "referenced", "value": item["url"], "note": item["note"]})

    report = {
        "status": "CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_READY_WAITING_FOR_MANUAL_SAVE",
        "date": "2026-05-31",
        "sourceProject": source_project,
        "staleBaseProject": STALE_BASE_PROJECT,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "featureDefinitionName": "GearcaseNoseConeBrep",
        "featureInstancePath": required_object,
        "requiredObjectPath": required_object,
        "requiredWallName": required_wall,
        "fscScaffoldPath": str(FSC_SCAFFOLD),
        "fscScaffoldAuditStatus": "pass" if fsc_pass else "fail",
        "fscScaffoldAudit": fsc_audit,
        "profilePreview": profile_preview,
        "profilePreviewMetrics": profile_metrics,
        "argumentMap": argument_map,
        "implementationSteps": implementation_steps,
        "rejectionRules": rejection_rules,
        "acceptanceGates": acceptance_gates,
        "currentPropellerParameters": prop_params,
        "targets": targets,
        "standardReferences": standards,
        "postSaveCommand": post_save_command,
        "readyForAct": False,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "rows": rows,
        "industryDecision": (
            "Use a native CAESES 4.4 parametric smooth stationary nose-cone feature as the first installed outboard approximation. "
            "This follows propeller/fairing practice better than leaving a blunt flat hub face or open bore, while keeping gearcase_wall "
            "load accounting separate from prop-only KT/KQ/eta and shaft torque."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Nosecone Native Feature Card - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Active Source",
        "",
        f"- Open/save only: `{source_project}`",
        f"- Do not open: `{STALE_BASE_PROJECT}`",
        "",
        "## Native CAESES Feature",
        "",
        "- Feature definition: `GearcaseNoseConeBrep`",
        f"- Create function scaffold: `{FSC_SCAFFOLD}`",
        f"- Production object: `{required_object}`",
        f"- Wall identity: `{required_wall}`",
        f"- Scaffold audit: `{report['fscScaffoldAuditStatus']}`",
        "",
        "## Argument Map",
        "",
        "| Argument | Status | Value | Note |",
        "|---|---|---|---|",
    ]
    for row in argument_map:
        note = row["note"].replace("|", "\\|")
        lines.append(f"| `{row['name']}` | `{row['status']}` | `{row['value']}` | {note} |")

    lines += [
        "",
        "## FSC Scaffold Audit",
        "",
        "| Check | Status | Token | Purpose |",
        "|---|---|---|---|",
    ]
    for row in fsc_audit:
        note = row["note"].replace("|", "\\|")
        lines.append(f"| `{row['name']}` | `{row['status']}` | `{row['value']}` | {note} |")

    lines += [
        "",
        "## Manual Implementation Steps",
        "",
    ]
    for index, item in enumerate(implementation_steps, start=1):
        lines.append(f"{index}. {item}")

    lines += [
        "",
        "## Reject",
        "",
    ]
    for item in rejection_rules:
        lines.append(f"- {item}")

    lines += [
        "",
        "## Acceptance Gates",
        "",
    ]
    for item in acceptance_gates:
        lines.append(f"- {item}")

    lines += [
        "",
        "## Nose Profile Preview",
        "",
        f"Preview status: `{profile_metrics['status']}`. This is a numeric intent check; the post-save CAESES shape gate is still authoritative.",
        "",
        "| Station | z mm | Radius mm | Role |",
        "|---|---:|---:|---|",
    ]
    for row in profile_preview:
        role = row["role"].replace("|", "\\|")
        lines.append(f"| `{row['station']}` | `{row['zMm']:.6g}` | `{row['radiusMm']:.6g}` | {role} |")
    lines += [
        "",
        f"- Preview reverse growth: `{profile_metrics['previewMaxReverseGrowthMm']:.6g} mm`",
        f"- Preview max adjacent radius drop: `{profile_metrics['previewMaxAdjacentDropMm']:.6g} mm`",
        "- Authoritative release gate remains the exported current `.fdb` shape gate with `smoothNoseRadiusProfile=True` and `radiusProfileMatchesIntendedEnvelope=True`.",
    ]

    lines += [
        "",
        "## Standards / Research Check",
        "",
    ]
    for item in standards:
        lines.append(f"- `{item['name']}`: {item['url']} - {item['note']}")

    lines += [
        "",
        "## Post-Save Command",
        "",
        "```powershell",
        post_save_command,
        "```",
        "",
        "## Industry Decision",
        "",
        report["industryDecision"],
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch Nosecone Native Feature Card"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + f"A current-branch native CAESES feature card was generated at `{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + f"It binds `GearcaseNoseConeBrep` to `{source_project}`, maps the smooth outboard nose-cone arguments, audits `{FSC_SCAFFOLD}`, "
                + f"requires `{required_object}` / `{required_wall}`, and keeps ACT/mesh/Fluent/DOE/RSO blocked until post-save geometry and separated-load gates pass.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
