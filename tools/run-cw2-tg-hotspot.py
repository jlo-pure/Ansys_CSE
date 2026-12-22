"""Generate the saved cw2 TurboGrid state headlessly and dump the raw mesh (nodes + elements) so
worst-element locations can be computed offline. Reuses run-cw2-tg-sweep.py (state build) and the
CW1 transport shim. The source project and the live GUI session are not touched."""
import argparse
import importlib.util
import json
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def load(name, fname):
    spec = importlib.util.spec_from_file_location(name, HERE / fname)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wbdp", required=True)
    ap.add_argument("--cad", required=True)
    ap.add_argument("--cfxtg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--variant-json", default="{}")
    args = ap.parse_args()
    sweep = load("cw2sweep", "run-cw2-tg-sweep.py")
    cw1 = sweep.cw1
    from ansys.turbogrid.api import cueengine_read_messenger
    from ansys.turbogrid.api.pyturbogrid_core import PyTurboGrid
    from ansys.turbogrid.core import launch_turbogrid

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    state = sweep.build_state(Path(args.wbdp), Path(args.cad), json.loads(args.variant_json))
    sp = out / "hotspot_input.tst"
    sp.write_text(state, encoding="utf-8", newline="\n")
    import os
    os.chdir(out)
    T = dict(cw1.TIMEOUTS)
    T["domain"] = 1800
    control = cw1.Gate1Control()
    original = cw1.install_receiver_shim(
        cueengine_read_messenger, control,
        frame_timeout=1800, poll_interval=T["poll"], max_body_bytes=2 * 1024**3,
    )
    summary = {"steps": []}
    pytg = None

    def phase(name, timeout, fn, tx):
        r = cw1.run_phase(control, name, timeout, fn, transaction=tx)
        summary["steps"].append({k: v for k, v in r.items() if k not in ("value", "trace")})
        (out / "hotspot_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
        if not r["ok"]:
            raise RuntimeError(f"{name} failed: {r.get('error')}")
        return r.get("value")

    try:
        pytg = phase("launch", T["launch"], lambda: launch_turbogrid(
            turbogrid_path=args.cfxtg, log_level=PyTurboGrid.TurboGridLogLevel.DEBUG,
            log_filename_suffix="_hotspot"), "launch")
        summary["engine_pid"] = getattr(getattr(pytg, "engine_proc", None), "pid", None)
        cw1.wait_for_receiver_quiet(control, pytg)
        pytg.block_each_message = True
        control.enable_strict_transactions()
        phase("read_state", T["read_state"], lambda: pytg.read_state(str(sp)), "task")
        phase("generate_mesh", T["generate"], lambda: pytg.unsuspend(object="/TOPOLOGY SET"), "task")
        cw1.wait_for_receiver_quiet(control, pytg)
        t0 = time.time()
        cgns = out / "hotspot_mesh.cgns"
        phase(
            "save_cgns", 900,
            lambda: pytg.perform_action(
                "savemesh",
                f" filename = {cgns}, prefix = Row1, onefile = True, onedomain = True, "
                "addsecondary = True, solver = cgns",
            ),
            "task",
        )
        summary["save_sec"] = round(time.time() - t0, 1)
        summary["cgns_bytes"] = cgns.stat().st_size if cgns.is_file() else None
        summary["verdict"] = "SAVED"
    except BaseException as exc:  # noqa: BLE001
        summary["fatal"] = repr(exc)
        summary["trace"] = traceback.format_exc()
        summary["verdict"] = "FAILED"
    finally:
        control.disable_strict_transactions()
        if pytg is not None and control.failure is None:
            try:
                cw1.run_phase(control, "quit", T["quit"], pytg.quit, transaction="launch")
            except BaseException as exc:  # noqa: BLE001
                summary["quit_error"] = repr(exc)
        elif pytg is not None:
            cw1.abort_transport(pytg)
            pid = summary.get("engine_pid")
            if pid:
                os.system(f"taskkill /PID {pid} /T /F >nul 2>&1")
        cw1.restore_receiver_shim(cueengine_read_messenger, original)
        (out / "hotspot_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
