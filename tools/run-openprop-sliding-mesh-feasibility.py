import argparse
import importlib.util
import inspect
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


def safe_get(fn):
    try:
        return {"ok": True, "value": fn()}
    except Exception as exc:
        return {"ok": False, "error": repr(exc)}


def serializable(value):
    try:
        json.dumps(value)
        return value
    except Exception:
        return repr(value)


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary.setdefault("steps", []).append({"name": name, "ok": True, "value": serializable(value)})
        return True, value
    except Exception as exc:
        row = {"name": name, "ok": False, "error": repr(exc)}
        summary.setdefault("steps", []).append(row)
        summary.setdefault("errors", []).append(row)
        if fatal:
            raise
        return False, None


def option(value):
    return {"option": "value", "value": value}


def vector_state(x, y, z):
    return [option(x), option(y), option(z)]


def call_variants(summary, name, method, rotating_zone):
    try:
        signature = str(inspect.signature(method))
    except Exception as exc:
        signature = f"unavailable: {exc!r}"
    row = {"method": name, "signature": signature, "attempts": []}
    variants = [
        ("cell_zone_names", (), {"cell_zone_names": [rotating_zone]}),
        ("zone_names", (), {"zone_names": [rotating_zone]}),
        ("zones", (), {"zones": [rotating_zone]}),
        ("zone_list", (), {"zone_list": [rotating_zone]}),
        ("zone_name", (), {"zone_name": rotating_zone}),
        ("positional_list", ([rotating_zone],), {}),
        ("positional_name", (rotating_zone,), {}),
        ("no_args", (), {}),
    ]
    for label, args, kwargs in variants:
        try:
            value = method(*args, **kwargs)
            row["attempts"].append(
                {"variant": label, "ok": True, "value": serializable(value)}
            )
            summary.setdefault("conversionAttempts", []).append(row)
            return True, row
        except Exception as exc:
            row["attempts"].append({"variant": label, "ok": False, "error": repr(exc)})
    summary.setdefault("conversionAttempts", []).append(row)
    return False, row


def mesh_motion_enabled_state(session, rotating_zone):
    zone = session.settings.setup.cell_zone_conditions.fluid[rotating_zone]
    reference_frame = zone.reference_frame.get_state()
    mesh_motion = zone.mesh_motion.get_state()
    return {
        "referenceFrame": reference_frame,
        "meshMotion": mesh_motion,
        "meshMotionEnabled": mesh_motion.get("enable") is True,
        "frameMotionEnabled": reference_frame.get("frame_motion") is True,
    }


def direct_set_mesh_motion(session, rotating_zone, omega):
    zone = session.settings.setup.cell_zone_conditions.fluid[rotating_zone]
    attempts = []
    states = [
        {
            "enable": True,
            "mgrid_relative_to_thread": "absolute",
            "mgrid_omega": option(omega),
            "moving_mesh_velocity": vector_state(0.0, 0.0, 0.0),
            "moving_mesh_axis_origin": vector_state(0.0, 0.0, 0.0),
            "moving_mesh_axis_direction": vector_state(1.0, 0.0, 0.0),
        },
        {
            "enable": True,
            "mgrid_omega": option(omega),
            "moving_mesh_axis_origin": vector_state(0.0, 0.0, 0.0),
            "moving_mesh_axis_direction": vector_state(1.0, 0.0, 0.0),
        },
        {
            "enable": True,
        },
    ]
    for state in states:
        try:
            current = zone.mesh_motion.get_state()
            requested = dict(current)
            requested.update(state)
            value = zone.mesh_motion.set_state(requested)
            attempts.append({"kind": "mesh_motion.set_state", "ok": True, "requested": state, "value": serializable(value)})
            break
        except Exception as exc:
            attempts.append({"kind": "mesh_motion.set_state", "ok": False, "requested": state, "error": repr(exc)})
    for label, setter, value in [
        ("enable", lambda: zone.mesh_motion.enable.set_state(True), True),
        ("mgrid_omega", lambda: zone.mesh_motion.mgrid_omega.set_state(option(omega)), option(omega)),
        ("moving_mesh_axis_origin", lambda: zone.mesh_motion.moving_mesh_axis_origin.set_state(vector_state(0.0, 0.0, 0.0)), vector_state(0.0, 0.0, 0.0)),
        ("moving_mesh_axis_direction", lambda: zone.mesh_motion.moving_mesh_axis_direction.set_state(vector_state(1.0, 0.0, 0.0)), vector_state(1.0, 0.0, 0.0)),
    ]:
        try:
            result = setter()
            attempts.append({"kind": label, "ok": True, "requested": value, "value": serializable(result)})
        except Exception as exc:
            attempts.append({"kind": label, "ok": False, "requested": value, "error": repr(exc)})
    try:
        value = zone.reference_frame.frame_motion.set_state(False)
        attempts.append({"kind": "reference_frame.frame_motion", "ok": True, "requested": False, "value": serializable(value)})
    except Exception as exc:
        attempts.append({"kind": "reference_frame.frame_motion", "ok": False, "requested": False, "error": repr(exc)})
    return attempts


def set_transient_controls(session, time_step_size, max_iter_per_step, scheme="first-order"):
    if scheme == "first-order":
        session.settings.setup.general.solver.time.set_state("unsteady-1st-order")
    elif scheme == "second-order":
        session.settings.setup.general.solver.time.set_state("unsteady-2nd-order")
    elif scheme == "bounded-second-order":
        session.settings.setup.general.solver.time.set_state("unsteady-2nd-order-bounded")
    else:
        raise ValueError(f"Unsupported transient scheme: {scheme}")
    transient_controls = session.settings.solution.run_calculation.transient_controls
    current = transient_controls.get_state()
    requested = {
        **current,
        "time_step_size": time_step_size,
        "max_iter_per_time_step": max_iter_per_step,
        "time_step_count": 0,
    }
    try:
        transient_controls.set_state(requested)
    except Exception:
        transient_controls.time_step_size.set_state(time_step_size)
        transient_controls.max_iter_per_time_step.set_state(max_iter_per_step)
    return {
        "solver": session.settings.setup.general.solver.get_state(),
        "transientControls": transient_controls.get_state(),
    }


def enable_dynamic_mesh(session):
    attempts = []
    dynamic_mesh = getattr(session.settings.setup, "dynamic_mesh", None)
    if dynamic_mesh is not None:
        for requested in ({"enabled": True}, {"enable": True}):
            try:
                value = dynamic_mesh.set_state(requested)
                attempts.append(
                    {
                        "kind": "settings.setup.dynamic_mesh.set_state",
                        "ok": True,
                        "requested": requested,
                        "value": serializable(value),
                        "state": serializable(dynamic_mesh.get_state()),
                    }
                )
                return attempts
            except Exception as exc:
                attempts.append(
                    {
                        "kind": "settings.setup.dynamic_mesh.set_state",
                        "ok": False,
                        "requested": requested,
                        "error": repr(exc),
                    }
                )
    try:
        value = session.tui.define.dynamic_mesh.dynamic_mesh("yes")
        attempts.append(
            {
                "kind": "tui.define.dynamic_mesh.dynamic_mesh",
                "ok": True,
                "requested": "yes",
                "value": serializable(value),
            }
        )
    except Exception as exc:
        attempts.append(
            {
                "kind": "tui.define.dynamic_mesh.dynamic_mesh",
                "ok": False,
                "requested": "yes",
                "error": repr(exc),
            }
        )
    if dynamic_mesh is not None:
        attempts.append(
            {
                "kind": "settings.setup.dynamic_mesh.get_state",
                "ok": True,
                "value": serializable(safe_get(lambda: dynamic_mesh.get_state())),
            }
        )
    return attempts


def dual_time_step(session, step_count, max_iter_per_step):
    command = session.settings.solution.run_calculation.dual_time_iterate
    errors = []
    for kwargs in (
        {"time_step_count": step_count, "max_iter_per_step": max_iter_per_step},
        {"total_time_step_count": step_count, "max_iter_per_step": max_iter_per_step},
    ):
        try:
            return {"kwargs": kwargs, "result": command(**kwargs)}
        except Exception as exc:
            errors.append({"kwargs": kwargs, "error": repr(exc)})
    raise RuntimeError(f"dual_time_iterate failed for all attempts: {errors}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--summary-name", default="openprop_sliding_mesh_feasibility_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--operating-point-name", default="")
    parser.add_argument("--processor-count", type=int, default=6)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--advance-ratio", type=float, default=1.25)
    parser.add_argument("--omega-rad-s", type=float, default=13.1930400151272)
    parser.add_argument("--rho", type=float, default=998.2)
    parser.add_argument("--time-step-size", type=float, default=0.001)
    parser.add_argument("--time-step-count", type=int, default=2)
    parser.add_argument("--max-iter-per-step", type=int, default=5)
    parser.add_argument("--initial-flow-time-s", type=float, default=0.0)
    parser.add_argument("--initial-time-step-count", type=int, default=0)
    parser.add_argument("--sample-every-steps", type=int, default=1)
    parser.add_argument("--checkpoint-every-steps", type=int, default=0)
    parser.add_argument(
        "--transient-scheme",
        choices=["first-order", "second-order", "bounded-second-order"],
        default="first-order",
    )
    parser.add_argument("--domain-topology", choices=["auto", "full", "sector"], default="sector")
    parser.add_argument("--skip-iterate", action="store_true")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    summary_path = run_dir / args.summary_name
    output_case_data = run_dir / "op_0057_sliding_mesh_feasibility.cas.h5"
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
        "sourceMode": "case_data_restart_sliding_mesh_feasibility",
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
        "initialFlowTimeS": args.initial_flow_time_s,
        "initialTimeStepCount": args.initial_time_step_count,
        "initialApproxRotationDeg": math.degrees(args.omega_rad_s * args.initial_flow_time_s),
        "sampleEverySteps": args.sample_every_steps,
        "checkpointEverySteps": args.checkpoint_every_steps,
        "maxIterPerStep": args.max_iter_per_step,
        "transientScheme": args.transient_scheme,
        "domainTopologyRequest": args.domain_topology,
        "steps": [],
        "errors": [],
        "warnings": [],
        "conversionAttempts": [],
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
        rotating_zone = "rotating_fluid-solid"
        summary["meshInterfacesBefore"] = session.settings.setup.mesh_interfaces.get_state()
        summary["cellZoneBefore"] = mesh_motion_enabled_state(session, rotating_zone)
        already_sliding_mesh = (
            summary["cellZoneBefore"]["meshMotionEnabled"]
            and not summary["cellZoneBefore"]["frameMotionEnabled"]
        )
        summary["restartMode"] = (
            "sliding_mesh_continuation" if already_sliding_mesh else "mrf_to_sliding_mesh_conversion"
        )

        if already_sliding_mesh:
            record(
                summary,
                "preserve_existing_sliding_mesh_setup",
                lambda: {
                    "cellZone": mesh_motion_enabled_state(session, rotating_zone),
                    "note": "Restart already has mesh motion enabled and frame motion disabled.",
                },
                fatal=True,
            )
            summary["cellZoneAfterMrfReapply"] = summary["cellZoneBefore"]
        else:
            record(
                summary,
                "reapply_operating_point",
                lambda: helper.set_operating_point(session, zones, helper_args, inlet_velocity),
                fatal=True,
            )
            record(summary, "set_velocity_formulation_absolute", lambda: helper.set_velocity_formulation(session, "absolute"), fatal=True)
            record(summary, "set_prop_wall_mode_relative_zero", lambda: helper.set_prop_wall_mode(session, zones, "relative-zero"), fatal=True)
            summary["cellZoneAfterMrfReapply"] = mesh_motion_enabled_state(session, rotating_zone)
        record(
            summary,
            "set_unsteady_controls_pre_conversion",
            lambda: set_transient_controls(
                session,
                args.time_step_size,
                args.max_iter_per_step,
                args.transient_scheme,
            ),
            fatal=True,
        )
        if already_sliding_mesh:
            summary["dynamicMeshEnableAttempts"] = []
            summary["cellZoneAfterDynamicMeshEnable"] = mesh_motion_enabled_state(session, rotating_zone)
        else:
            summary["dynamicMeshEnableAttempts"] = enable_dynamic_mesh(session)
            summary["cellZoneAfterDynamicMeshEnable"] = mesh_motion_enabled_state(session, rotating_zone)

            ccz = session.settings.setup.cell_zone_conditions
            for method_name in ("copy_mrf_to_mesh_motion", "mrf_to_sliding_mesh"):
                method = getattr(ccz, method_name, None)
                if method is None:
                    summary["conversionAttempts"].append({"method": method_name, "missing": True})
                    continue
                ok, _ = call_variants(summary, method_name, method, rotating_zone)
                state = mesh_motion_enabled_state(session, rotating_zone)
                summary[f"cellZoneAfter_{method_name}"] = state
                if ok and state["meshMotionEnabled"] and not state["frameMotionEnabled"]:
                    break

            if not (
                mesh_motion_enabled_state(session, rotating_zone)["meshMotionEnabled"]
                and not mesh_motion_enabled_state(session, rotating_zone)["frameMotionEnabled"]
            ):
                summary["directMeshMotionAttempts"] = direct_set_mesh_motion(
                    session,
                    rotating_zone,
                    args.omega_rad_s,
                )

        summary["cellZoneAfterConversion"] = mesh_motion_enabled_state(session, rotating_zone)
        summary["meshInterfacesAfterConversion"] = session.settings.setup.mesh_interfaces.get_state()
        summary["slidingMeshStatus"] = {
            "attempted": True,
            "configurationAccepted": (
                summary["cellZoneAfterConversion"]["meshMotionEnabled"]
                and not summary["cellZoneAfterConversion"]["frameMotionEnabled"]
            ),
            "interfaceSelectionMode": zones.get("selectionEvidence", {}).get("interfaceSelectionMode"),
            "rotorStatorInterfacePairCount": len(zones.get("rotorStatorInterfacePairs") or []),
            "periodicPairCount": len(zones.get("periodicPairs") or []),
        }

        if not summary["slidingMeshStatus"]["configurationAccepted"]:
            summary["success"] = True
            summary["slidingMeshStatus"]["reason"] = "Fluent/PyFluent did not accept conversion from MRF frame motion to rotating mesh motion on this case."
            return 0

        record(
            summary,
            "set_unsteady_controls_after_conversion",
            lambda: set_transient_controls(
                session,
                args.time_step_size,
                args.max_iter_per_step,
                args.transient_scheme,
            ),
            fatal=True,
        )
        if args.skip_iterate:
            summary["success"] = True
            summary["slidingMeshStatus"]["reason"] = "Sliding mesh configuration was accepted; iteration skipped by request."
            return 0

        sample_every = max(1, args.sample_every_steps)
        checkpoint_every = max(0, args.checkpoint_every_steps)
        completed = 0
        while completed < args.time_step_count:
            completed += 1
            record(
                summary,
                f"dual_time_iterate_to_step_{completed}",
                lambda: dual_time_step(session, 1, args.max_iter_per_step),
                fatal=True,
            )
            local_flow_time = completed * args.time_step_size
            cumulative_flow_time = args.initial_flow_time_s + local_flow_time
            progress = {
                "localTimeStep": completed,
                "localFlowTimeS": local_flow_time,
                "localApproxRotationDeg": math.degrees(args.omega_rad_s * local_flow_time),
                "cumulativeTimeStep": args.initial_time_step_count + completed,
                "cumulativeFlowTimeS": cumulative_flow_time,
                "cumulativeApproxRotationDeg": math.degrees(args.omega_rad_s * cumulative_flow_time),
            }
            summary["transientProgress"] = progress
            if checkpoint_every and (completed % checkpoint_every == 0 or completed == args.time_step_count):
                record(
                    summary,
                    f"checkpoint_case_data_step_{completed}",
                    lambda: session.settings.file.write_case_data(file_name=str(output_case_data)),
                )
                summary["outputCaseDataExists"] = output_case_data.exists()
                summary["outputCaseDataBytes"] = output_case_data.stat().st_size if output_case_data.exists() else 0
            should_sample = completed == args.time_step_count or completed % sample_every == 0
            if should_sample:
                sample = helper.compute_solution_reports(
                    session,
                    summary,
                    zones,
                    helper_args,
                    f"time_step_{completed}",
                )
                sample["timeStep"] = completed
                sample["flowTimeS"] = local_flow_time
                sample["approxRotationDeg"] = progress["localApproxRotationDeg"]
                sample["cumulativeTimeStep"] = progress["cumulativeTimeStep"]
                sample["cumulativeFlowTimeS"] = progress["cumulativeFlowTimeS"]
                sample["cumulativeApproxRotationDeg"] = progress["cumulativeApproxRotationDeg"]
                summary["monitorSamples"].append(sample)
                summary["reports"] = sample
            write_summary(summary, summary_path)

        summary["reports"] = summary["monitorSamples"][-1] if summary["monitorSamples"] else {}
        record(summary, "write_case_data", lambda: session.settings.file.write_case_data(file_name=str(output_case_data)))
        summary["success"] = True
        summary["slidingMeshStatus"]["reason"] = "Sliding mesh configuration and short transient execution completed."
        return 0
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
        for probe in summary.get("steps", []):
            if probe.get("ok"):
                probe["value"] = serializable(probe.get("value"))
        write_summary(summary, summary_path)


if __name__ == "__main__":
    raise SystemExit(main())
