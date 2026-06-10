import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
MRF_ROOT = ROOT / "pyfluent_mrf_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_LOWOMEGA_INVENTORY_GATE_20260604"
MRF_WRAPPER = ROOT / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"
MESH_PREFLIGHT = PLANS / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
ZERO_CASE_REMOTE = (
    r"C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke"
    r"\caeses44_current_branch_zero_initialized_case_data_20260604_001"
    r"\op_0057_mrf_smoke.cas.h5"
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest(pattern):
    candidates = sorted(MRF_ROOT.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def ps_escape(value):
    return str(value).replace("'", "''")


def build_patched_lowomega_growth_command():
    return (
        f"{MRF_WRAPPER} "
        f"-CaseDataRemotePath '{ps_escape(ZERO_CASE_REMOTE)}' "
        "-OperatingPoint outboard_15x23_29mph_1520rpm "
        "-OmegaRadS 15.9174027782 "
        "-AdvanceRatio 13.4315789474 "
        "-InletVelocityMS '12.96416' "
        "-DomainTopology full "
        "-AxialFlowDirection minus-x-to-plus-x "
        "-Iterations 5 "
        "-ChunkIterations 1 "
        "-PressureVelocityCoupling coupled "
        "-PressureScheme presto "
        "-MomentumScheme first-order-upwind "
        "-TurbulenceScheme first-order-upwind "
        "-ImplicitBodyforceTreatment enable "
        "-OutletBackflowDirectionMethod normal-to-boundary "
        "-SplitPropWallHubRegister "
        "-HubWallRegisterRadiusM 0.060 "
        "-HubWallRegisterAxisMinXM -0.12 "
        "-HubWallRegisterAxisMaxXM 0.12 "
        "-GearcaseWallNameTokens 'gearcase_wall,gearcase,nosecone,nose_cone' "
        "-ElementCount 6944356 "
        "-MaxProcessorCount 12 "
        "-FastScreeningReports "
        "-SkipSurfaceMomentDecomposition "
        "-SkipMeshCheckAfterReadCaseData "
        "-SkipLocalCaseDataCopy "
        "-TimeoutSec 3600 "
        f"-InstalledGearcasePreflightJson '{ps_escape(MESH_PREFLIGHT)}' "
        "-RunId caeses44_current_branch_lowomega010_growth_trace_restartfix_iter005_20260604_001 "
        "-PassThru"
    )


def main():
    summary_path = latest(
        "caeses44_current_branch_lowomega010_case_data_inventory_*/openprop_pyfluent_mrf_summary.json"
    )
    summary = read_json(summary_path)
    reports = summary.get("reports") or {}
    accounting = reports.get("installedLoadAccounting") or {}
    topology = accounting.get("installedLoadTopologyGate") or {}
    zone_map = summary.get("boundaryZoneMap") or {}
    setup_state = summary.get("setupState") or {}
    solution_methods = setup_state.get("solutionMethods") or {}
    rotor_stator = summary.get("rotorStatorCoupling") or {}

    gearcase_walls = as_list(zone_map.get("gearcaseWalls"))
    prop_surfaces = as_list(accounting.get("propCoefficientSurfaces"))
    full_system_surfaces = as_list(accounting.get("fullSystemAxialForceSurfaces"))
    stationary_step = next(
        (
            item
            for item in as_list(summary.get("steps"))
            if isinstance(item, dict) and item.get("name") == "set_stationary_installed_wall_mode_absolute-zero"
        ),
        {},
    )

    mass_imbalance = as_float(reports.get("massFlowImbalancePctOfInlet"))
    force_x = None
    force_report = reports.get("forceXReport") or {}
    if isinstance(force_report.get("value"), list) and force_report["value"]:
        force_x = as_float(force_report["value"][0])

    missing_gearcase = len(gearcase_walls) == 0
    full_system_equals_prop = sorted(full_system_surfaces) == sorted(prop_surfaces)
    stationary_wall_count_zero = "wallCount': 0" in str(stationary_step.get("value"))

    if missing_gearcase:
        status = "CURRENT_BRANCH_LOWOMEGA_INVENTORY_BLOCKED_MISSING_GEARCASE_WALLS"
        next_gate = "repair_installed_wall_identity_before_mrf"
        next_command = (
            "Repair the ACT/STEP/Fluent Meshing path so the current saved CAESES gearcase_final exports into the "
            "fluid-domain mesh as a recoverable stationary gearcase_wall/nosecone wall, then rerun mesh preflight and "
            "zero-iteration MRF setup before any more iterations."
        )
        decision = (
            "The low-omega case-data inventory found no stationary gearcase/nosecone wall surfaces in the MRF "
            "case/data. Installed-load topology cannot be accepted when full-system axial force equals prop-only "
            "surfaces."
        )
    elif full_system_equals_prop:
        status = "CURRENT_BRANCH_LOWOMEGA_INVENTORY_BLOCKED_INSTALLED_LOAD_ACCOUNTING_COLLAPSED"
        next_gate = "repair_installed_load_surface_accounting"
        next_command = (
            "Patch the MRF wall selection/accounting so gearcase_wall is reported separately from prop-only surfaces, "
            "then rerun the zero-iteration MRF setup audit."
        )
        decision = "Gearcase surfaces exist but installed-load accounting still collapses to prop-only surfaces."
    else:
        status = "CURRENT_BRANCH_LOWOMEGA_INVENTORY_PASS_READY_FOR_PATCHED_LOWOMEGA_GROWTH_TRACE"
        next_gate = "patched_lowomega_growth_trace"
        next_command = build_patched_lowomega_growth_command()
        decision = (
            "The low-omega inventory found separated installed surfaces and no accounting collapse. The previous "
            "low-omega force numbers did not change after restoring stationary gearcase wall motion, so run only a "
            "bounded 5-iteration low-omega growth trace to see whether the low-source case settles or diverges."
        )

    rows = [
        {
            "rowType": "input",
            "name": "lowomega_case_data_inventory",
            "status": "found" if summary_path else "missing",
            "value": str(summary_path or ""),
            "limit": "required",
            "note": "Zero-iteration inventory from the low-omega checkpoint.",
        },
        {
            "rowType": "topology",
            "name": "stationary_gearcase_walls",
            "status": "blocked" if missing_gearcase else "pass",
            "value": ",".join(gearcase_walls),
            "limit": "at least one physical gearcase_wall/nosecone wall",
            "note": "Prop-only KT/KQ/eta can exclude gearcase only if the gearcase is present and separately recoverable.",
        },
        {
            "rowType": "accounting",
            "name": "full_system_vs_prop_surfaces",
            "status": "blocked" if full_system_equals_prop else "pass",
            "value": f"prop={len(prop_surfaces)}; fullSystem={len(full_system_surfaces)}",
            "limit": "full-system installed loads include gearcase surfaces separately",
            "note": "Current full-system surfaces are identical to prop-only surfaces when gearcase is missing.",
        },
        {
            "rowType": "setup",
            "name": "stationary_wall_mode_step",
            "status": "blocked" if stationary_wall_count_zero else "pass",
            "value": str(stationary_step.get("value") or ""),
            "limit": "stationary installed wall count > 0",
            "note": "The runner applied no stationary installed wall mode because it found no requested walls.",
        },
        {
            "rowType": "solver_trace",
            "name": "lowomega_inventory_state",
            "status": "diagnostic_only",
            "value": f"forceX={fmt(force_x)} N; massImbalance={fmt(mass_imbalance)}%",
            "limit": "not a converged result",
            "note": "This records the saved one-iteration low-omega state without advancing iterations.",
        },
        {
            "rowType": "interface",
            "name": "rotor_stator_coupling",
            "status": "inventory",
            "value": f"mode={rotor_stator.get('mode')}; zones={','.join(as_list(rotor_stator.get('zones')))}",
            "limit": "documented before next solve",
            "note": f"p-v={((solution_methods.get('p_v_coupling') or {}).get('flow_scheme'))}",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "no additional solver iterations",
            "note": decision,
        },
    ]

    output = {
        "status": status,
        "date": "2026-06-04",
        "summaryPath": str(summary_path or ""),
        "gearcaseWalls": gearcase_walls,
        "propCoefficientSurfaces": prop_surfaces,
        "fullSystemAxialForceSurfaces": full_system_surfaces,
        "installedLoadTopologyGate": topology,
        "missingGearcaseWalls": missing_gearcase,
        "fullSystemEqualsPropSurfaces": full_system_equals_prop,
        "stationaryWallCountZero": stationary_wall_count_zero,
        "massFlowImbalancePctOfInlet": mass_imbalance,
        "forceXReportN": force_x,
        "rotorStatorCoupling": rotor_stator,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": rows,
        "industryDecision": (
            "Installed propeller CFD can only compare prop-only and installed loads if the stationary fairing is a "
            "separate wetted wall in the solver model. A pass-by-empty accounting gate is not acceptable."
        ),
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)
    lines = [
        "# CAESES44 Current Branch Low-Omega Inventory Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Evidence",
        "",
        f"- Inventory summary: `{summary_path}`",
        f"- `boundaryZoneMap.gearcaseWalls`: `{','.join(gearcase_walls)}`",
        f"- Prop coefficient surfaces: `{','.join(prop_surfaces)}`",
        f"- Full-system axial-force surfaces: `{','.join(full_system_surfaces)}`",
        f"- Stationary wall mode step: `{stationary_step.get('value')}`",
        f"- Low-omega saved state: force X `{fmt(force_x)} N`, mass imbalance `{fmt(mass_imbalance)}%`",
        "",
        "## Next Gate",
        "",
        f"`{next_gate}`",
        "",
        next_command,
        "",
    ]
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
