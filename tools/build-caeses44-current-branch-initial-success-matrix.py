import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_INITIAL_SUCCESS_MATRIX_20260601"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
HUB_BORE_CHECKLIST = PLANS / "CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md"
MANUAL_CARD = PLANS / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json"
NATIVE_FEATURE_CARD = PLANS / "CAESES44_CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_20260531.json"
ACT_PROOF = PLANS / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json"
STATUS_GATE = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_GATE_20260531.json"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
TOPOLOGY_GATE = PLANS / "CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.json"
MRF_PHYSICS = PLANS / "CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.json"
FIRST_CFD = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
DOE_MANIFEST = PLANS / "CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531.json"
REGRESSION = PLANS / "OPENPROP_REGRESSION_latest.json"

SUCCESS_ITEMS = [
    {
        "item": "1_clean_native_caeses_fdb",
        "objective": "Clean native CAESES 4.4 parametric .fdb for the 15x23p prop that preserves prop parameters and exposes blade, tip, rake/skew, pitch, stationary nosecone, and hub-bore plug parameters.",
    },
    {
        "item": "2_stationary_gearcase_no_bore_wall",
        "objective": "Stationary axisymmetric outboard-style nosecone/bore-plug body modeled as separate gearcase_wall installed geometry, not merged into the rotating propeller, with no exposed hub bore or large unclassified rotating-domain wall.",
    },
    {
        "item": "3_workbench_act_regeneration",
        "objective": "Installed CAESES-to-ANSYS/Workbench path regenerates geometry through the preferred native ACT bridge, with custom ACT only as fallback, and proves parameter readback/no-solve design-point replay before CFD.",
    },
    {
        "item": "4_fluent_mesh_prepared_domain",
        "objective": "Prepared STEP/fluid-domain export meshes in Fluent with boundary layers, acceptable wall labels, separated prop/gearcase surfaces, and the agreed CPU-core rule.",
    },
    {
        "item": "5_mrf_setup_audit",
        "objective": "No-iteration or short MRF setup audit proves rotation axis, torque origin, 1520 rpm / 29 mph operating point, stationary nosecone exclusion from prop coefficients, and clean prop-wall force/moment reporting.",
    },
    {
        "item": "6_converged_baseline_open_water",
        "objective": "First-order initializer and then a converged baseline open-water run produce physically plausible KT/KQ/eta with flat load monitors, acceptable mass balance/reverse-flow behavior, and documented separated prop-only versus installed loads.",
    },
    {
        "item": "7_doe_rso_blocked_until_validated",
        "objective": "DOE/RSO optimization remains blocked until the converged baseline and validation gates pass.",
    },
]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["item", "status", "evidence", "nextAction", "objective"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def status_from(condition, blocked=False):
    if condition:
        return "pass"
    return "blocked" if blocked else "not_proven"


def main():
    status = read_json(STATUS)
    manual = read_json(MANUAL_CARD)
    native = read_json(NATIVE_FEATURE_CARD)
    act = read_json(ACT_PROOF)
    status_gate = read_json(STATUS_GATE)
    mesh = read_json(MESH_PREFLIGHT)
    topology = read_json(TOPOLOGY_GATE)
    mrf = read_json(MRF_PHYSICS)
    first_cfd = read_json(FIRST_CFD)
    doe = read_json(DOE_MANIFEST)
    regression = read_json(REGRESSION)

    source_exists = status.get("actualSourceProjectExists") is True
    source_fresh = status.get("currentSourceEvidenceFresh") is True
    hub_bore_blocked = status.get("hubBoreRepairBlocked") is True
    topology_blocked = (
        topology.get("status")
        == "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR"
    )
    act_nosolve_pass = (
        status.get("installedSatScopeProofPass") is True
        and status.get("actNoSolveReadbackP1P13") is True
        and status.get("actNoSolveDpReplayP1P13") is True
    )
    mesh_wall_labels_pass = (
        mesh.get("status") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and status.get("mrfPropWallReportingClean") is True
        and status.get("mrfPropWallSelectionNamed") is True
    )
    mesh_release_pass = (
        status.get("readyForMesh") is True
        and mesh_wall_labels_pass
        and not hub_bore_blocked
    )
    mrf_setup_pass = (
        status.get("readyForFluentMrf") is True
        and status.get("mrfPropWallReportingClean") is True
        and status.get("mrfInitializerPhysicsPass") is True
        and not hub_bore_blocked
    )
    baseline_pass = status.get("readyForSecondOrderMrf") is True and status.get("readyForSolverDoeRso") is True
    doe_blocked = status.get("readyForSolverDoeRso") is False and doe.get("readyForSolverDoeRso") is False
    regression_pass = regression.get("status") == "pass" and int(regression.get("failedCount") or 0) == 0

    rows = [
        {
            **SUCCESS_ITEMS[0],
            "status": status_from(source_exists and source_fresh and not hub_bore_blocked, blocked=True),
            "evidence": (
                f"{STATUS}; actualSourceProjectExists={source_exists}; "
                f"currentSourceEvidenceFresh={source_fresh}; "
                f"hubBoreRepairBlocked={hub_bore_blocked}; nativeFeature={NATIVE_FEATURE_CARD}"
            ),
            "nextAction": str(HUB_BORE_CHECKLIST) if hub_bore_blocked else status.get("nextCommand", ""),
        },
        {
            **SUCCESS_ITEMS[1],
            "status": status_from(not topology_blocked and status.get("gearcaseSeparatedForLoadAccounting") is True, blocked=True),
            "evidence": (
                f"{TOPOLOGY_GATE}; status={topology.get('status', 'missing')}; "
                f"largeUnclassifiedRotatingWalls={len(topology.get('largeUnclassifiedRotatingWalls') or [])}; "
                f"gearcaseSeparatedForLoadAccounting={status.get('gearcaseSeparatedForLoadAccounting')}"
            ),
            "nextAction": str(HUB_BORE_CHECKLIST) if topology_blocked else status.get("directPostSaveCommand", ""),
        },
        {
            **SUCCESS_ITEMS[2],
            "status": status_from(act_nosolve_pass and not hub_bore_blocked, blocked=hub_bore_blocked),
            "evidence": (
                f"{ACT_PROOF}; installedSatScopeProofPass={status.get('installedSatScopeProofPass')}; "
                f"actNoSolveReadbackP1P13={status.get('actNoSolveReadbackP1P13')}; "
                f"actNoSolveDpReplayP1P13={status.get('actNoSolveDpReplayP1P13')}; "
                f"customActFallbackOnly={(act.get('customActFallbackOnly') or doe.get('customActFallbackOnly') or 'implicit')}"
            ),
            "nextAction": "Refresh/replay ACT no-solve proof after the current .fdb passes the hub-bore topology gate.",
        },
        {
            **SUCCESS_ITEMS[3],
            "status": status_from(mesh_release_pass, blocked=hub_bore_blocked),
            "evidence": (
                f"{MESH_PREFLIGHT}; meshStatus={mesh.get('status', 'missing')}; "
                f"readyForMesh={status.get('readyForMesh')}; "
                f"readyBeforeTopologyGate={status.get('readyForMeshBeforeTopologyGate')}; "
                f"mrfPropWallSelectionNamed={status.get('mrfPropWallSelectionNamed')}; "
                f"cpuRule={(first_cfd.get('cpuRule') or {}).get('formula', '')}"
            ),
            "nextAction": "Re-export/remesh only after the current CAESES bore-plug repair passes post-save and topology gates.",
        },
        {
            **SUCCESS_ITEMS[4],
            "status": status_from(mrf_setup_pass, blocked=hub_bore_blocked or status.get("mrfInitializerPhysicsBlocked") is True),
            "evidence": (
                f"{MRF_PHYSICS}; mrfInitializerPhysicsStatus={status.get('mrfInitializerPhysicsStatus')}; "
                f"readyForFluentMrf={status.get('readyForFluentMrf')}; "
                f"absEta0={status.get('mrfInitializerAbsEta0')}; "
                f"reverseFlowMaxPercent={(status.get('mrfInitializerReverseFlow') or {}).get('maxPercent')}; "
                f"operatingPoint={(first_cfd.get('operatingPoint') or {}).get('name', '')}"
            ),
            "nextAction": "After repaired geometry is remeshed, run zero-iteration/short MRF setup audit before convergence.",
        },
        {
            **SUCCESS_ITEMS[5],
            "status": status_from(baseline_pass, blocked=True),
            "evidence": (
                f"{FIRST_CFD}; readyForSecondOrderMrf={status.get('readyForSecondOrderMrf')}; "
                f"readyForSolverDoeRso={status.get('readyForSolverDoeRso')}; "
                f"mrfInitializerPhysicsPass={status.get('mrfInitializerPhysicsPass')}; "
                f"regressionPass={regression_pass}"
            ),
            "nextAction": "Do not run baseline convergence until geometry topology and short-MRF setup audits pass.",
        },
        {
            **SUCCESS_ITEMS[6],
            "status": "pass" if doe_blocked else "fail_open",
            "evidence": (
                f"{DOE_MANIFEST}; readyForSolverDoeRso={status.get('readyForSolverDoeRso')}; "
                f"manifestReadyForSolverDoeRso={doe.get('readyForSolverDoeRso')}; "
                f"regressionPass={regression_pass}"
            ),
            "nextAction": "Keep DOE/RSO blocked until items 1-6 pass from fresh current-branch evidence.",
        },
    ]

    all_initial_success = all(row["status"] == "pass" for row in rows)
    blockers = [row["item"] for row in rows if row["status"] == "blocked"]

    output = {
        "status": "CURRENT_BRANCH_INITIAL_SUCCESS_BLOCKED" if blockers else "CURRENT_BRANCH_INITIAL_SUCCESS_READY" if all_initial_success else "CURRENT_BRANCH_INITIAL_SUCCESS_NOT_PROVEN",
        "date": "2026-06-01",
        "sourceProject": status.get("sourceProject", ""),
        "nextGate": status.get("nextGate", ""),
        "nextCommand": status.get("nextCommand", ""),
        "blockers": blockers,
        "allInitialSuccessCriteriaPass": all_initial_success,
        "regressionPass": regression_pass,
        "rows": rows,
        "industryDecision": (
            "This matrix preserves the marine propeller CFD release order: native CAESES geometry and wall identity, "
            "then no-solve Workbench/ACT regeneration, then Fluent mesh and short MRF setup proof, then converged "
            "baseline validation, and only then DOE/RSO. The current branch must not optimize around an exposed "
            "hub-bore/internal rotating wall or physically impossible initializer coefficients."
        ),
    }

    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    lines = [
        "# CAESES44 Current Branch Initial Success Matrix - 2026-06-01",
        "",
        f"Status: `{output['status']}`",
        "",
        f"Source project: `{output['sourceProject']}`",
        f"Next gate: `{output['nextGate']}`",
        f"Next command: `{output['nextCommand']}`",
        "",
        "## Objective Matrix",
        "",
        "| # | Status | Evidence | Next Action |",
        "|---:|---|---|---|",
    ]
    for index, row in enumerate(rows, start=1):
        evidence = row["evidence"].replace("|", "\\|")
        next_action = row["nextAction"].replace("|", "\\|")
        lines.append(f"| {index} | `{row['status']}` | {evidence} | {next_action} |")
    lines += [
        "",
        "## Objective Text",
        "",
    ]
    for index, row in enumerate(rows, start=1):
        lines.append(f"{index}. {row['objective']}")
    lines += [
        "",
        "## Industry Decision",
        "",
        output["industryDecision"],
        "",
        "## Files",
        "",
        f"- JSON: `{OUT_STEM.with_suffix('.json')}`",
        f"- CSV: `{OUT_STEM.with_suffix('.csv')}`",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="ascii")

    if WORKFLOW.exists():
        workflow = WORKFLOW.read_text(encoding="ascii")
        marker = "## 2026-06-01 - Current Branch Initial Success Matrix"
        if marker not in workflow:
            workflow += (
                "\n"
                + marker
                + "\n\n"
                + "The revised seven-part initial-success objective is now tracked in "
                + f"`{OUT_STEM.with_suffix('.md')}`, `.json`, and `.csv`. "
                + "The matrix maps each success criterion to the current evidence source, pass/block state, and next action. "
                + "Industry-standard decision: keep DOE/RSO blocked until the fresh current-branch CAESES geometry, ACT no-solve regeneration, Fluent mesh, short-MRF setup audit, and converged baseline validation all pass.\n"
            )
            WORKFLOW.write_text(workflow, encoding="ascii")

    print(json.dumps({"status": output["status"], "json": str(OUT_STEM.with_suffix(".json"))}, indent=2))


if __name__ == "__main__":
    main()
