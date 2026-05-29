import argparse
import inspect
import json
import os
import traceback
from pathlib import Path


def safe_call(fn):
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=6)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    summary_path = run_dir / "openprop_transient_controls_probe.json"

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseData": str(case_data),
        "caseDataExists": case_data.exists(),
        "processorCount": args.processor_count,
        "productVersion": args.product_version,
        "probes": {},
        "errors": [],
    }

    session = None
    try:
        if not case_data.exists():
            raise FileNotFoundError(str(case_data))

        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")
        import ansys.fluent.core as pyfluent

        session = pyfluent.launch_fluent(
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
        )
        summary["fluentVersion"] = session.get_fluent_version()
        session.settings.file.read_case_data(file_name=str(case_data))

        summary["probes"]["generalSolverState"] = safe_call(
            lambda: session.settings.setup.general.solver.get_state()
        )
        summary["probes"]["runCalculationState"] = safe_call(
            lambda: session.settings.solution.run_calculation.get_state()
        )
        summary["probes"]["runCalculationDir"] = safe_call(
            lambda: [name for name in dir(session.settings.solution.run_calculation) if "time" in name.lower() or "iterate" in name.lower()]
        )
        summary["probes"]["solutionDir"] = safe_call(
            lambda: [name for name in dir(session.settings.solution) if "time" in name.lower() or "calculation" in name.lower()]
        )
        summary["probes"]["rotatingFluidState"] = safe_call(
            lambda: session.settings.setup.cell_zone_conditions.fluid["rotating_fluid-solid"].get_state()
        )
        summary["probes"]["rotatingFluidDir"] = safe_call(
            lambda: [name for name in dir(session.settings.setup.cell_zone_conditions.fluid["rotating_fluid-solid"]) if "motion" in name.lower() or "mesh" in name.lower() or "frame" in name.lower()]
        )
        summary["probes"]["meshInterfaceState"] = safe_call(
            lambda: session.settings.setup.mesh_interfaces.get_state()
        )
        summary["probes"]["tuiSolveDir"] = safe_call(
            lambda: [name for name in dir(session.tui.solve) if "time" in name.lower() or "iterate" in name.lower() or "dual" in name.lower()]
        )
        summary["probes"]["tuiDefineModelsDir"] = safe_call(
            lambda: [name for name in dir(session.tui.define.models) if "steady" in name.lower() or "unsteady" in name.lower() or "time" in name.lower()]
        )
        summary["probes"]["solverTimeDir"] = safe_call(
            lambda: dir(session.settings.setup.general.solver.time)
        )
        summary["probes"]["dualTimeIterateDir"] = safe_call(
            lambda: dir(session.settings.solution.run_calculation.dual_time_iterate)
        )
        summary["probes"]["dualTimeIterateSignature"] = safe_call(
            lambda: str(inspect.signature(session.settings.solution.run_calculation.dual_time_iterate))
        )
        summary["probes"]["timeStepCountDir"] = safe_call(
            lambda: dir(session.settings.solution.run_calculation.time_step_count)
        )
        summary["probes"]["setTransientTuiBounded"] = safe_call(
            lambda: session.tui.define.models.unsteady_2nd_order_bounded("yes")
        )
        summary["probes"]["generalSolverAfterTuiBounded"] = safe_call(
            lambda: session.settings.setup.general.solver.get_state()
        )
        summary["probes"]["runCalculationAfterTuiBounded"] = safe_call(
            lambda: session.settings.solution.run_calculation.get_state()
        )
        summary["success"] = True
        return 0
    except Exception:
        summary["fatalTrace"] = traceback.format_exc()
        return 1
    finally:
        if session is not None:
            safe_call(lambda: session.exit())
        for key, probe in list(summary["probes"].items()):
            if probe.get("ok"):
                probe["value"] = serializable(probe.get("value"))
        summary_path.write_text(json.dumps(summary, indent=2, default=str), encoding="ascii")


if __name__ == "__main__":
    raise SystemExit(main())
