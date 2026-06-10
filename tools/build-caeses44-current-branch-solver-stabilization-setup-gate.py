import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_GATE_20260604"

STATUS = PLANS / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
GROWTH_GATE = PLANS / "CAESES44_CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_GATE_20260604.json"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"
PY_RUNNER = ROOT / "tools" / "run-openprop-pyfluent-mrf-smoke.py"
PS_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"

ZERO_CASE_REMOTE = (
    r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
    r"\caeses44_current_branch_zero_initialized_case_data_20260604_001"
    r"\op_0057_mrf_smoke.cas.h5"
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def ps_escape(value):
    return str(value).replace("'", "''")


def contains(path, needle):
    return path.exists() and needle in path.read_text(encoding="utf-8", errors="replace")


def build_command(mesh_preflight):
    element_count = (
        mesh_preflight.get("meshElementCount")
        or ((mesh_preflight.get("meshTranscriptMetrics") or {}).get("cellCount"))
        or 6944356
    )
    mesh_remote_path = (
        mesh_preflight.get("meshVolumeMeshPath")
        or mesh_preflight.get("meshRemotePath")
        or mesh_preflight.get("remoteMeshPath")
    )
    if not mesh_remote_path:
        mesh_remote_path = (
            r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke"
            r"\caeses44_current_branch_large_domain_roundtip_fluidonly_mesh_bl_20260603_001"
            r"\op_0057_volume_mesh.msh.h5"
        )
    return (
        f"{MRF_WRAPPER} "
        f"-MeshRemotePath '{ps_escape(mesh_remote_path)}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 1 "
        "-ChunkIterations 1 "
        "-PressureVelocityCoupling simple "
        "-PressureScheme presto "
        "-MomentumScheme first-order-upwind "
        "-TurbulenceScheme first-order-upwind "
        "-ImplicitBodyforceTreatment enable "
        "-OutletBackflowDirectionMethod from-neighboring-cell "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        f"-ElementCount {int(element_count)} "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-SkipPropWallZoneReports "
        "-SkipCaseDataWrite "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 3600 "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        "-RunId caeses44_current_branch_stabilized_simple_ibf_iter001_wallonly_meshfresh_20260604_001 "
        "-PassThru"
    )


def main():
    status = read_json(STATUS)
    growth = read_json(GROWTH_GATE)
    mesh = read_json(MESH_PREFLIGHT)
    py_supports_coupling = contains(PY_RUNNER, "--pressure-velocity-coupling")
    ps_supports_coupling = contains(PS_WRAPPER, "PressureVelocityCoupling")
    growth_blocks_iter1 = (
        growth.get("status") == "CURRENT_BRANCH_FIRST_ORDER_GROWTH_TRACE_BLOCKED_BLOWUP_BY_ITER1"
    )
    ready_for_mrf = status.get("readyForFluentMrf") is True
    mesh_pass = mesh.get("status") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
    command = build_command(mesh)
    runner_ready = py_supports_coupling and ps_supports_coupling

    if growth_blocks_iter1 and ready_for_mrf and mesh_pass and runner_ready:
        gate_status = "CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_READY_FOR_CONSERVATIVE_ITER1_TRACE"
        next_gate = "stabilized_one_iteration_trace"
        next_command = command
        decision = (
            "The iter-1 blow-up requires a conservative stabilization trace, not another convergence run. "
            "The MRF runner now exposes pressure-velocity coupling, so run one iteration only with SIMPLE, "
            "first-order turbulence/momentum, implicit body-force treatment, neighboring-cell outlet backflow, "
            "and the current mesh-start wall-only installed reporting path."
        )
    elif not runner_ready:
        gate_status = "CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_BLOCKED_RUNNER_CONTROL_PATCH"
        next_gate = "patch_mrf_runner_stabilization_controls"
        next_command = "Patch the PyFluent MRF runner/wrapper to expose conservative solver controls before another solve."
        decision = "The runner does not yet expose the stabilization controls needed for a bounded one-iteration trace."
    else:
        gate_status = "CURRENT_BRANCH_SOLVER_STABILIZATION_SETUP_REVIEW"
        next_gate = "review_stabilization_setup_inputs"
        next_command = "Review mesh/MRF/growth gates before preparing a stabilization trace."
        decision = "The stabilization setup inputs did not match the automatic ready condition."

    rows = [
        {
            "rowType": "input",
            "name": "growth_trace_gate",
            "status": "pass" if growth_blocks_iter1 else "review",
            "value": growth.get("status", ""),
            "limit": "iter-1 blow-up must be proven",
            "note": growth.get("decision", ""),
        },
        {
            "rowType": "input",
            "name": "mesh_mrf_readiness",
            "status": "pass" if ready_for_mrf and mesh_pass else "blocked",
            "value": f"readyForFluentMrf={ready_for_mrf}, meshStatus={mesh.get('status', '')}",
            "limit": "accepted current mesh and MRF setup path",
            "note": "This gate does not release second-order convergence or DOE.",
        },
        {
            "rowType": "runner",
            "name": "pressure_velocity_coupling_control",
            "status": "pass" if runner_ready else "blocked",
            "value": f"python={py_supports_coupling}, powershell={ps_supports_coupling}",
            "limit": "runner supports -PressureVelocityCoupling simple",
            "note": "This is the key new stabilization control for the next one-iteration trace.",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "one iteration only; no convergence continuation",
            "note": decision,
        },
    ]

    output = {
        "status": gate_status,
        "date": "2026-06-04",
        "currentStatus": status.get("status"),
        "growthTraceStatus": growth.get("status"),
        "meshPreflightStatus": mesh.get("status"),
        "readyForFluentMrf": ready_for_mrf,
        "runnerSupportsPressureVelocityCoupling": runner_ready,
        "stabilizationControls": {
            "pressureVelocityCoupling": "simple",
            "pressureScheme": "presto",
            "momentumScheme": "first-order-upwind",
            "turbulenceScheme": "first-order-upwind",
            "implicitBodyforceTreatment": "enable",
            "outletBackflowDirectionMethod": "from-neighboring-cell",
            "iterations": 1,
            "chunkIterations": 1,
        },
        "zeroCaseRemote": ZERO_CASE_REMOTE,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": rows,
        "industryDecision": (
            "For a steady open-water MRF case that blows up in the first iteration, the standard path is to "
            "reduce solver aggressiveness and prove a one-iteration trace before any longer first-order or "
            "second-order continuation. DOE/RSO remains blocked."
        ),
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Solver Stabilization Setup Gate - 2026-06-04",
        "",
        f"Status: `{gate_status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Stabilized One-Iteration Command",
        "",
        "```powershell",
        next_command,
        "```",
        "",
        "## Rows",
        "",
        "| Row | Name | Status | Value |",
        "|---|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{row['value']}` |")
    lines.append("")
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": gate_status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
