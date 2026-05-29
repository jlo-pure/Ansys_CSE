import argparse
import importlib.util
import json
import math
import os
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace


def load_mrf_helpers():
    path = Path(__file__).resolve().with_name("run-openprop-pyfluent-mrf-smoke.py")
    spec = importlib.util.spec_from_file_location("openprop_mrf_helpers", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_summary(summary, path):
    Path(path).write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary.setdefault("steps", []).append({"name": name, "ok": True, "value": value})
        return True, value
    except Exception as exc:
        row = {"name": name, "ok": False, "error": repr(exc)}
        summary.setdefault("steps", []).append(row)
        summary.setdefault("errors", []).append(row)
        if fatal:
            raise
        return False, None


def safe_get(fn):
    try:
        return fn()
    except Exception as exc:
        return {"error": repr(exc)}


def set_transient_controls(session, summary, time_step_size, max_iter_per_step):
    result = {"requestedTimeStepSize": time_step_size, "requestedMaxIterPerStep": max_iter_per_step}
    session.tui.define.models.unsteady_2nd_order_bounded("yes")
    result["solverStateAfterTui"] = session.settings.setup.general.solver.get_state()
    transient_controls = session.settings.solution.run_calculation.transient_controls
    current = transient_controls.get_state()
    result["transientControlsBefore"] = current
    requested = {
        **current,
        "time_step_size": time_step_size,
        "max_iter_per_time_step": max_iter_per_step,
        "time_step_count": 0,
    }
    try:
        transient_controls.set_state(requested)
    except Exception as exc:
        summary.setdefault("warnings", []).append(
            {"step": "transient_controls.set_state", "error": repr(exc), "requested": requested}
        )
        try:
            transient_controls.time_step_size.set_state(time_step_size)
            transient_controls.max_iter_per_time_step.set_state(max_iter_per_step)
        except Exception as nested:
            summary.setdefault("warnings", []).append(
                {"step": "transient_controls.child_set_state", "error": repr(nested)}
            )
    result["transientControlsAfter"] = transient_controls.get_state()
    return result


def dual_time_step(session, step_count, max_iter_per_step):
    command = session.settings.solution.run_calculation.dual_time_iterate
    attempts = [
        {"time_step_count": step_count, "max_iter_per_step": max_iter_per_step},
        {"total_time_step_count": step_count, "max_iter_per_step": max_iter_per_step},
    ]
    errors = []
    for kwargs in attempts:
        try:
            return {"kwargs": kwargs, "result": command(**kwargs)}
        except Exception as exc:
            errors.append({"kwargs": kwargs, "error": repr(exc)})
    raise RuntimeError(f"dual_time_iterate failed for all attempts: {errors}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--summary-name", default="openprop_pyfluent_transient_probe_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--operating-point-name", default="")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--advance-ratio", type=float, default=1.25)
    parser.add_argument("--omega-rad-s", type=float, default=13.1930400151272)
    parser.add_argument("--rho", type=float, default=998.2)
    parser.add_argument("--time-step-size", type=float, default=0.002)
    parser.add_argument("--time-step-count", type=int, default=12)
    parser.add_argument("--chunk-time-steps", type=int, default=2)
    parser.add_argument("--max-iter-per-step", type=int, default=10)
    parser.add_argument("--domain-topology", choices=["auto", "full", "sector"], default="sector")
    parser.add_argument("--prop-wall-mode", choices=["relative-zero", "absolute-zero", "stationary", "skip"], default="relative-zero")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    summary_path = run_dir / args.summary_name
    output_case_data = run_dir / "op_0057_transient_probe.cas.h5"

    helper = load_mrf_helpers()
    n_rev_s = args.omega_rad_s / (2.0 * math.pi)
    inlet_velocity = args.advance_ratio * n_rev_s * args.diameter_m
    helper_args = SimpleNamespace(
        diameter_m=args.diameter_m,
        advance_ratio=args.advance_ratio,
        omega_rad_s=args.omega_rad_s,
        rho=args.rho,
    )

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "sourceMode": "case_data_restart_transient_mrf_probe",
        "caseData": str(case_data),
        "caseDataExists": case_data.exists(),
        "outputCaseData": str(output_case_data),
        "productVersion": args.product_version,
        "operatingPointName": args.operating_point_name,
        "processorCount": args.processor_count,
        "diameterM": args.diameter_m,
        "advanceRatio": args.advance_ratio,
        "omegaRadS": args.omega_rad_s,
        "nRevS": n_rev_s,
        "inletVelocityMS": inlet_velocity,
        "timeStepSize": args.time_step_size,
        "timeStepCount": args.time_step_count,
        "chunkTimeSteps": args.chunk_time_steps,
        "maxIterPerStep": args.max_iter_per_step,
        "domainTopologyRequest": args.domain_topology,
        "propWallMode": args.prop_wall_mode,
        "steps": [],
        "errors": [],
        "warnings": [],
        "monitorSamples": [],
    }

    session = None
    try:
        if not case_data.exists():
            raise FileNotFoundError(str(case_data))
        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")
        import ansys.fluent.core as pyfluent

        _, session = record(
            summary,
            "launch_fluent_solver",
            lambda: pyfluent.launch_fluent(
                product_version=args.product_version,
                mode="solver",
                dimension=3,
                precision="double",
                processor_count=args.processor_count,
                ui_mode="no_gui",
                cleanup_on_exit=True,
                start_transcript=True,
                cwd=str(run_dir),
                start_timeout=240,
            ),
            fatal=True,
        )
        record(summary, "get_fluent_version", lambda: summary.update({"fluentVersion": session.get_fluent_version()}))
        record(summary, "read_case_data", lambda: session.settings.file.read_case_data(file_name=str(case_data)), fatal=True)
        record(summary, "mesh_check_after_read", lambda: session.settings.mesh.check())

        surfaces = helper.get_surfaces(session)
        metrics = helper.surface_metrics(session, surfaces)
        summary["surfaceMetrics"] = metrics
        zones = helper.choose_boundary_zones(metrics, args.domain_topology)
        summary["boundaryZoneMap"] = zones
        summary["slidingMeshStatus"] = {
            "attempted": False,
            "reason": (
                "Accepted solid-label sector case restores rotor/stator as interior_restart; "
                "nonconformal mesh gate failed separately, so this run is a transient fixed-mesh MRF probe."
            ),
            "interfaceSelectionMode": zones.get("selectionEvidence", {}).get("interfaceSelectionMode"),
        }

        record(
            summary,
            "reapply_operating_point",
            lambda: helper.set_operating_point(session, zones, helper_args, inlet_velocity),
            fatal=True,
        )
        record(summary, "set_velocity_formulation_absolute", lambda: helper.set_velocity_formulation(session, "absolute"), fatal=True)
        record(summary, f"set_prop_wall_mode_{args.prop_wall_mode}", lambda: helper.set_prop_wall_mode(session, zones, args.prop_wall_mode), fatal=True)
        record(
            summary,
            "set_unsteady_2nd_order_bounded",
            lambda: set_transient_controls(session, summary, args.time_step_size, args.max_iter_per_step),
            fatal=True,
        )

        completed = 0
        while completed < args.time_step_count:
            step_count = min(args.chunk_time_steps, args.time_step_count - completed)
            completed += step_count
            record(
                summary,
                f"dual_time_iterate_to_step_{completed}",
                lambda step_count=step_count: dual_time_step(session, step_count, args.max_iter_per_step),
                fatal=True,
            )
            sample = helper.compute_solution_reports(
                session,
                summary,
                zones,
                helper_args,
                f"time_step_{completed}",
            )
            sample["timeStep"] = completed
            sample["flowTimeS"] = completed * args.time_step_size
            sample["approxRotationDeg"] = math.degrees(args.omega_rad_s * sample["flowTimeS"])
            summary["monitorSamples"].append(sample)

        summary["reports"] = summary["monitorSamples"][-1] if summary["monitorSamples"] else {}
        summary["setupState"] = {
            "general": safe_get(lambda: session.settings.setup.general.get_state()),
            "cellZoneConditions": safe_get(lambda: session.settings.setup.cell_zone_conditions.get_state()),
            "meshInterfaces": safe_get(lambda: session.settings.setup.mesh_interfaces.get_state()),
            "runCalculation": safe_get(lambda: session.settings.solution.run_calculation.get_state()),
        }
        record(summary, "write_case_data", lambda: session.settings.file.write_case_data(file_name=str(output_case_data)))
        summary["outputCaseDataExists"] = output_case_data.exists()
        summary["outputCaseDataBytes"] = output_case_data.stat().st_size if output_case_data.exists() else 0
        summary["success"] = bool(not summary["errors"] and summary["monitorSamples"])
        return 0 if summary["success"] else 1
    except Exception:
        summary["fatalTrace"] = traceback.format_exc()
        return 1
    finally:
        if session is not None:
            record(summary, "exit_fluent", lambda: session.exit())
        summary["outputCaseDataExists"] = output_case_data.exists()
        summary["outputCaseDataBytes"] = output_case_data.stat().st_size if output_case_data.exists() else 0
        summary["transcripts"] = [
            {"path": str(item), "textTail": helper.read_text(item, 20000)[-12000:]}
            for item in sorted(run_dir.glob("*.trn"))
        ]
        write_summary(summary, summary_path)


if __name__ == "__main__":
    raise SystemExit(main())
