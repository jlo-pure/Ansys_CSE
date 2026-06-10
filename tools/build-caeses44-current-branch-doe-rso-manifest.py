import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
DP_TABLE = PLANS / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json"
ACT_CARD = PLANS / "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.json"
NOSECONE_CARD = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_20260531.json"
MESH_GATE = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
FIRST_CFD_CARD = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
MRF_INIT_PHYSICS = PLANS / "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json"
INSTALLED_PROOF = PLANS / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "role", "baseline", "lower", "upper", "status", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def parameter_row(param_map, name, role, lower, upper, status, note):
    source = next((item for item in param_map if item.get("name") == name), {})
    return {
        "rowType": "parameter",
        "name": name,
        "role": role,
        "workbenchParameter": source.get("workbenchParameter", ""),
        "caesesPath": source.get("caesesPath", ""),
        "baseline": source.get("baseline", ""),
        "lower": lower,
        "upper": upper,
        "status": status,
        "note": note,
    }


def main():
    status = read_json(STATUS)
    dp_table = read_json(DP_TABLE)
    act_card = read_json(ACT_CARD)
    nosecone = read_json(NOSECONE_CARD)
    mesh_gate = read_json(MESH_GATE)
    first_cfd = read_json(FIRST_CFD_CARD)
    mrf_init_physics = read_json(MRF_INIT_PHYSICS)
    installed_proof = read_json(INSTALLED_PROOF)

    source_project = status.get("sourceProject") or dp_table.get("sourceProject", "")
    parameter_map = dp_table.get("workbenchParameterMap") or act_card.get("workbenchParameterMap") or []
    parameter_names = {item.get("name") for item in parameter_map}
    gearcase_params = set(dp_table.get("newPostGearcaseParameters") or [])
    mesh_gate_status = mesh_gate.get("status")
    mrf_prop_wall_label_blocked = mesh_gate_status == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS"
    mesh_ready = mesh_gate.get("readyForMesh") is True and mesh_gate_status in {
        "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH",
        "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS",
        "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS",
    }
    fluent_mrf_ready = mesh_gate.get("readyForFluentMrf") is True and mesh_gate_status == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
    mrf_initializer_physics_status = mrf_init_physics.get("status", "")
    mrf_initializer_physics_blocked = (
        mrf_initializer_physics_status == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
    )
    mrf_initializer_physics_pass = mrf_initializer_physics_status == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_PASS"
    installed_act_no_solve_pass = (
        installed_proof.get("status") == "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY"
        and installed_proof.get("readbackPass") is True
        and installed_proof.get("dpTablePass") is True
    )

    variables = [
        parameter_row(
            parameter_map,
            "RADIUS",
            "fixed_first_branch",
            190.5,
            190.5,
            "fixed",
            "Keep the 15 inch diameter fixed for the first installed 15x23p baseline and DOE.",
        ),
        parameter_row(
            parameter_map,
            "NOB",
            "fixed_first_branch",
            3,
            3,
            "fixed",
            "Keep blade count fixed at 3 for this outboard propeller family.",
        ),
        parameter_row(
            parameter_map,
            "RADIUS_HUB_NORMALIZED",
            "fixed_first_branch",
            0.3,
            0.3,
            "fixed",
            "Keep 4.5 inch hub scale fixed until the installed gearcase baseline is validated.",
        ),
        parameter_row(
            parameter_map,
            "TIP_PARAMETER",
            "geometry_cleanup_no_solve_only",
            0.10,
            0.17,
            "hold_for_first_cfd",
            "Use no-solve checks only; broad tip changes can destabilize blade-tip topology before the baseline CFD is trusted.",
        ),
        parameter_row(
            parameter_map,
            "CAMBER_VALUE",
            "first_cfd_screening",
            0.02,
            0.04,
            "candidate_input",
            "Low-risk blade loading variable after geometry readback passes.",
        ),
        parameter_row(
            parameter_map,
            "CHORD_AT_HUB",
            "first_cfd_screening",
            0.28,
            0.38,
            "candidate_input",
            "Hub/root chord screening variable; requires mesh-quality and root-clearance checks.",
        ),
        parameter_row(
            parameter_map,
            "PITCH_DELTA",
            "first_cfd_screening",
            0.45855,
            0.49855,
            "candidate_input",
            "Primary thrust/loading variable; keep within the proven no-solve envelope before RSO.",
        ),
        parameter_row(
            parameter_map,
            "SKEW_TIP",
            "first_cfd_screening",
            0.20,
            0.40,
            "candidate_input",
            "Swept-back blade planform variable; verify no self-intersection and tip clearance at every DP.",
        ),
        parameter_row(
            parameter_map,
            "RAKE_TIP",
            "first_cfd_screening",
            0.10,
            0.22,
            "candidate_input",
            "Blade axial/rake variable; include because user visually confirmed rake is important for the marine shape.",
        ),
        parameter_row(
            parameter_map,
            "TIP_SMOOTHING",
            "geometry_cleanup_no_solve_only",
            0.08,
            0.15,
            "hold_for_first_cfd",
            "Use to maintain clean tip geometry; do not include in the first solver DOE until topology remains stable.",
        ),
        parameter_row(
            parameter_map,
            "GEARCASE_NOSE_LENGTH",
            "installed_geometry_screening_after_baseline",
            114.3,
            171.45,
            "no_solve_then_second_stage",
            "Promoted gearcase variable; hold during first prop-only baseline, then screen installed sensitivity.",
        ),
        parameter_row(
            parameter_map,
            "GEARCASE_TIP_RADIUS",
            "installed_geometry_screening_after_baseline",
            3.0,
            8.0,
            "no_solve_then_second_stage",
            "Promoted gearcase variable; smooth finite tip radius must pass shape metrics.",
        ),
        parameter_row(
            parameter_map,
            "GEARCASE_BLEND_LENGTH",
            "installed_geometry_screening_after_baseline",
            5.0,
            12.0,
            "no_solve_then_second_stage",
            "Promoted gearcase variable; suppresses hub/fairing knuckle and separation risk.",
        ),
    ]

    release_gates = [
        {
            "name": "manual_caeses_save",
            "status": "pass" if status.get("currentSourceEvidenceFresh") is True else status.get("nextGate", "manual_caeses_save"),
            "note": "Current .fdb must be saved newer than the blocked probe after gearcase_final is created.",
        },
        {
            "name": "geometry_shape_gate",
            "status": "pass" if status.get("shapeEvidencePass") is True else "blocked",
            "note": "Require exportable gearcase_final, smoothNoseRadiusProfile, radiusProfileMatchesIntendedEnvelope, hub-face coverage, and center-bore closure.",
        },
        {
            "name": "domain_load_accounting_gate",
            "status": "pass" if status.get("gearcaseSeparatedForLoadAccounting") is True else "blocked",
            "note": "Require gearcase_wall as stationary installed-load surface excluded from prop-only KT/KQ/eta and shaft torque.",
        },
        {
            "name": "installed_act_no_solve_gate",
            "status": "pass" if installed_act_no_solve_pass else act_card.get("status", ""),
            "note": "Installed CAESES ACT bridge must read back P1-P13 and regenerate geometry without solving.",
        },
        {
            "name": "mesh_fluent_preflight_gate",
            "status": mesh_gate.get("status", ""),
            "note": "Fluent Meshing is allowed when this gate is READY_FOR_MESH; MRF stays blocked until mesh quality and wall-label checks pass.",
        },
        {
            "name": "first_cfd_gate",
            "status": first_cfd.get("status", ""),
            "note": "First CFD must converge loads before any DOE/RSO release.",
        },
        {
            "name": "mrf_initializer_physics_gate",
            "status": mrf_initializer_physics_status,
            "note": "First-order initializer must have physically possible KT/KQ/eta and small outlet reverse flow before second-order continuation.",
        },
    ]

    output_responses = [
        "prop_only_thrust_N",
        "prop_only_torque_Nm",
        "KT",
        "KQ",
        "eta0",
        "gearcase_wall_axial_force_N",
        "installed_total_axial_force_N",
        "mass_imbalance_percent",
        "load_monitor_flatness_percent",
        "mesh_cell_count",
        "wall_yplus_summary",
        "min_pressure_or_cavitation_margin",
    ]

    doe_sequence = [
        {
            "stage": "S0_no_solve_geometry_envelope",
            "status": "pass_no_solve_dp_replay" if installed_act_no_solve_pass else dp_table.get("status", ""),
            "scope": "Use the 19-row P1-P13 Workbench table to prove parameter transfer and geometry regeneration only.",
        },
        {
            "stage": "S1_single_converged_baseline",
            "status": (
                "blocked_mrf_initializer_physics"
                if mrf_initializer_physics_blocked
                else "ready_for_second_order_convergence"
                if mrf_initializer_physics_pass
                else "ready_for_mrf_initializer"
                if fluent_mrf_ready
                else "blocked_until_prop_wall_labels"
                if mrf_prop_wall_label_blocked
                else "ready_for_mesh"
                if mesh_ready
                else "blocked_until_geometry_act_mesh"
            ),
            "scope": "One accepted mesh and converged MRF baseline at 1520 rpm / 29 mph before reading performance.",
        },
        {
            "stage": "S2_small_screening_doe",
            "status": "blocked_until_converged_baseline_pass",
            "scope": "Screen P5-P9 only at first; keep diameter, blade count, hub ratio, tip cleanup, and gearcase variables fixed.",
        },
        {
            "stage": "S3_installed_geometry_sensitivity",
            "status": "blocked_until_s2_pass",
            "scope": "Add P11-P13 gearcase variables after prop baseline and load accounting are stable.",
        },
        {
            "stage": "S4_response_surface_optimization",
            "status": "blocked_until_doe_quality_pass",
            "scope": "Use DesignXplorer/RSO or optiSLang only after DOE quality, feasibility, and convergence filters are proven.",
        },
    ]

    rows = []
    for item in variables:
        rows.append(
            {
                "rowType": "parameter",
                "name": item["name"],
                "role": item["role"],
                "baseline": item["baseline"],
                "lower": item["lower"],
                "upper": item["upper"],
                "status": item["status"],
                "note": item["note"],
            }
        )
    for gate in release_gates:
        rows.append(
            {
                "rowType": "release_gate",
                "name": gate["name"],
                "role": "required_before_downstream",
                "baseline": "",
                "lower": "",
                "upper": "",
                "status": gate["status"],
                "note": gate["note"],
            }
        )
    for stage in doe_sequence:
        rows.append(
            {
                "rowType": "doe_stage",
                "name": stage["stage"],
                "role": "sequence",
                "baseline": "",
                "lower": "",
                "upper": "",
                "status": stage["status"],
                "note": stage["scope"],
            }
        )

    if mrf_initializer_physics_blocked:
        report_status = "CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_MRF_INITIALIZER_PHYSICS"
    elif mrf_prop_wall_label_blocked:
        report_status = "CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_MRF_PROP_WALL_LABELS"
    elif mesh_ready:
        report_status = "CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_CFD_VALIDATION"
    else:
        report_status = "CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_GEOMETRY_GATE"

    report = {
        "status": report_status,
        "date": "2026-05-31",
        "sourceProject": source_project,
        "currentBranchStatus": status.get("status"),
        "currentSourceEvidenceFresh": status.get("currentSourceEvidenceFresh"),
        "geometryReadyForAct": status.get("geometryReadyForAct"),
        "installedActNoSolvePass": installed_act_no_solve_pass,
        "readyForMesh": mesh_ready,
        "readyForFluentMrf": fluent_mrf_ready,
        "mrfInitializerPhysicsStatus": mrf_initializer_physics_status,
        "mrfInitializerPhysicsBlocked": mrf_initializer_physics_blocked,
        "mrfInitializerPhysicsPass": mrf_initializer_physics_pass,
        "mrfInitializerExpectedDirectionKT": mrf_init_physics.get("expectedDirectionKT"),
        "mrfInitializerAbsKQFromMx": mrf_init_physics.get("absKQFromMx"),
        "mrfInitializerAbsEta0": mrf_init_physics.get("absEta0"),
        "mrfInitializerReverseFlow": mrf_init_physics.get("reverseFlow"),
        "blockedByMrfPropWallLabels": mrf_prop_wall_label_blocked,
        "mrfPropWallSelectionNamed": ((mesh_gate.get("checks") or {}).get("mrfPropWallSelectionNamed")),
        "mrfPropWallSelectionRepaired": ((mesh_gate.get("checks") or {}).get("mrfPropWallSelectionRepaired")),
        "mrfPropWallReportingClean": ((mesh_gate.get("checks") or {}).get("mrfPropWallReportingClean")),
        "installedMrfReportingPass": ((mesh_gate.get("checks") or {}).get("installedMrfReportingPass")),
        "readyForSolverDoeRso": False,
        "readyForWorkbenchDoe": False,
        "sourceParameterMap": str(DP_TABLE),
        "expectedWorkbenchParameterCount": len(parameter_map),
        "parameterMapIncludesP1ToP13": len(parameter_map) == 13,
        "parameterNames": sorted(parameter_names),
        "gearcaseParameters": sorted(gearcase_params),
        "variables": variables,
        "releaseGates": release_gates,
        "doeSequence": doe_sequence,
        "outputResponses": output_responses,
        "nativeNoseconeCard": str(NOSECONE_CARD),
        "noseconeFeatureDefinition": nosecone.get("featureDefinitionName"),
        "requiredObjectPath": status.get("requiredObjectPath"),
        "requiredWallName": status.get("requiredWallName"),
        "solverCorePolicy": "floor(elements / 60000), max 12 cores",
        "solverReleasePolicy": "Do not run Fluent MRF continuation, DesignXplorer, optiSLang, or RSO until mesh quality, wall labels, first-order initializer physics, convergence, separated reporting, and validation gates pass.",
        "rows": rows,
        "industryDecision": (
            "Use the installed CAESES ACT bridge to prove P1-P13 geometry regeneration before any solver update. "
            "Run DOE in stages: no-solve geometry envelope, one converged baseline, small blade-variable screening DOE, "
            "then installed gearcase sensitivity, and only then DesignXplorer/RSO or optiSLang response-surface optimization. "
            "MRF convergence is not released until propeller load reports use clean blade/hub wall accounting rather than rotating-domain fallback fragments and the first-order initializer has physically possible coefficients with small pressure-outlet reverse flow; source-named prop_solid walls remain preferred, with Fluent hub-axis split accepted only as a controlled reporting repair."
        ),
        "references": [
            {
                "name": "ANSYS Design Exploration",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/wb2_help/wb2h_desexplore.html",
                "note": "Design exploration uses parameters with DOE and optimization methods; licensing/install must be available.",
            },
            {
                "name": "ANSYS optiSLang",
                "url": "https://www.ansys.com/products/connect/ansys-optislang",
                "note": "optiSLang supports process integration, DOE, sensitivity, optimization, and robustness workflows.",
            },
            {
                "name": "CAESES Propeller Design",
                "url": "https://www.caeses.com/applications/turbomachinery/propeller-design/",
                "note": "CAESES supports parametric propeller geometry and interfacing to CFD or structural analysis.",
            },
        ],
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch DOE/RSO Manifest - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Source",
        "",
        f"- Source project: `{source_project}`",
        f"- Current branch status: `{report['currentBranchStatus']}`",
        f"- Expected Workbench parameters: `{report['expectedWorkbenchParameterCount']}`",
        f"- Gearcase parameters: `{', '.join(report['gearcaseParameters'])}`",
        "",
        "## Parameter Roles",
        "",
        "| Name | WB | Role | Baseline | Lower | Upper | Status |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for item in variables:
        lines.append(
            f"| `{item['name']}` | `{item['workbenchParameter']}` | `{item['role']}` | `{item['baseline']}` | `{item['lower']}` | `{item['upper']}` | `{item['status']}` |"
        )

    lines += [
        "",
        "## DOE / RSO Sequence",
        "",
    ]
    for index, stage in enumerate(doe_sequence, start=1):
        lines.append(f"{index}. `{stage['stage']}` - `{stage['status']}` - {stage['scope']}")

    lines += [
        "",
        "## Release Gates",
        "",
    ]
    for gate in release_gates:
        lines.append(f"- `{gate['name']}`: `{gate['status']}` - {gate['note']}")

    lines += [
        "",
        "## Output Responses",
        "",
    ]
    for response in output_responses:
        lines.append(f"- `{response}`")

    lines += [
        "",
        "## Solver Release Policy",
        "",
        report["solverReleasePolicy"],
        "",
        f"Core policy: `{report['solverCorePolicy']}`.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        report["industryDecision"],
        "",
        "## References",
        "",
    ]
    for ref in report["references"]:
        lines.append(f"- `{ref['name']}`: {ref['url']} - {ref['note']}")

    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-05-31 - Current Branch DOE/RSO Manifest"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + f"A current-branch DOE/RSO manifest was generated at `{OUT_STEM.with_suffix('.md')}`, with matching `.json` and `.csv`. "
                + "It stages P1-P13 from no-solve geometry regeneration through converged CFD baseline, small blade-variable screening DOE, installed gearcase sensitivity, and final response-surface optimization. "
                + "It explicitly keeps DesignXplorer, optiSLang, RSO, mesh, and Fluent blocked until the current-source geometry, domain, ACT readback, mesh, MRF convergence, and reporting gates pass.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
