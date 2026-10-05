"""Headless TurboGrid mesh sweep for the cw2 project (hub/shroud boundary-layer trials).

Reads the TurboGrid state embedded in a copied designPoint.wbdp (GeneralState +
TopologyState, same extraction as prepare-cw1-yplus-trial-state.py), rebases the CAD
path to a copied tgcaddata file, applies one variant of top-level MESH DATA overrides,
loads it through PyTurboGrid, generates the mesh, and records readback + statistics.
Nothing is written to the source project; the live Workbench TurboGrid session is
never touched (each variant launches its own cfxtg).
"""
import argparse
import json
import math
import os
import importlib.util
import re
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_spec = importlib.util.spec_from_file_location("cw1run", HERE / "run-cw1-yplus-trial-mesh.py")
cw1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cw1)  # transport shim + bounded run_phase; its main() is guarded

GENERAL_START = '"GeneralState": r"""'
GENERAL_END = '""", "ExpressionState":'
TOPOLOGY_START = '"TopologyState": r"""'
TOPOLOGY_END = '""", "MeshState":'
CAD_RE = r"(?m)^(\s*File Name\s*=\s*).+?tgcaddata_[^\r\n]*\.x_b\s*$"

READBACK = [
    "Global Size Factor",
    "Hub Boundary Layer Number Of Elements",
    "Hub Boundary Layer Expansion Rate",
    "Hub Boundary Layer Distance",
    "Shroud Boundary Layer Number Of Elements",
    "Shroud Boundary Layer Expansion Rate",
    "Hub Vertex YPlus",
    "Shroud Vertex YPlus",
    "TE Cutoff Edge Split Factor",
    "LE Cutoff Edge Split Factor",
    "Number Of Shroud Tip Elements",
    "Target Maximum Expansion Rate",
    "Target Maximum Expansion Rate Enabled",
    "Reynolds Number",
    "Number Of Elements",
    "Number Of Vertices",
]


def extract(text, start, end, label):
    i = text.find(start)
    if i < 0:
        raise RuntimeError(f"{label} start marker not found")
    i += len(start)
    j = text.find(end, i)
    if j < 0:
        raise RuntimeError(f"{label} end marker not found")
    return text[i:j]


def set_top(state, name, value):
    """Replace one top-level (2-space indent) MESH DATA parameter; exactly one match required."""
    block = re.search(r"(?ms)^MESH DATA:\s*$\r?\n.*?^END\s*$", state)
    if not block:
        raise RuntimeError("top-level MESH DATA block not found")
    body = block.group(0)
    new_body, n = re.subn(
        rf"(?m)^  {re.escape(name)}\s*=\s*[^\r\n]*$", f"  {name} = {value}", body
    )
    if n != 1:
        raise RuntimeError(f"expected exactly one top-level '{name}', found {n}")
    return state[: block.start()] + new_body + state[block.end():]


def set_blade(state, blade, name, value):
    pat = re.compile(
        rf"(?ms)^  BLADE MESH DATA:\s*Blade {blade}\s*$\r?\n(?P<body>.*?)(?=^  END\s*$)"
    )
    m = pat.search(state)
    if not m:
        raise RuntimeError(f"Blade {blade} mesh data not found")
    body, n = re.subn(
        rf"(?m)^    {re.escape(name)}\s*=\s*[^\r\n]*$", f"    {name} = {value}", m.group("body")
    )
    if n != 1:
        raise RuntimeError(f"expected one Blade {blade} '{name}', found {n}")
    return state[: m.start("body")] + body + state[m.end("body"):]


def build_state(wbdp, cad, variant):
    text = wbdp.read_text(encoding="utf-8-sig", errors="strict")
    general = extract(text, GENERAL_START, GENERAL_END, "GeneralState")
    topology = extract(text, TOPOLOGY_START, TOPOLOGY_END, "TopologyState")
    state = "\n".join(p.strip("\r\n") for p in (general, topology)) + "\n"
    state, n = re.subn(CAD_RE, lambda m: m.group(1) + str(cad), state)
    if n != 1:
        raise RuntimeError(f"expected one CAD File Name, found {n}")
    for name, value in variant.get("top", {}).items():
        state = set_top(state, name, value)
    for blade in (1, 2):
        for name, value in variant.get("blade", {}).items():
            state = set_blade(state, blade, name, value)
    state = set_top(state, "Mesh Generation", "false")
    return state


def num(value):
    m = re.search(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?", str(value))
    return float(m.group(0)) if m else None


def run_variant(vid, variant, args, out_root):
    from ansys.turbogrid.api import cueengine_read_messenger
    from ansys.turbogrid.api.pyturbogrid_core import PyTurboGrid
    from ansys.turbogrid.core import launch_turbogrid

    T = cw1.TIMEOUTS
    run_dir = out_root / vid
    run_dir.mkdir(parents=True, exist_ok=True)
    summary = {"id": vid, "variant": variant, "steps": [], "verdict": "NOT_RUN"}
    sp = run_dir / "summary.json"

    def flush():
        summary["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        sp.write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    control = cw1.Gate1Control()
    original = None
    pytg = None

    def phase(name, timeout, fn, transaction):
        r = cw1.run_phase(control, name, timeout, fn, transaction=transaction)
        summary["steps"].append({k: v for k, v in r.items() if k not in ("value", "trace")})
        if not r["ok"]:
            summary["trace"] = r.get("trace")
        flush()
        if not r["ok"]:
            raise RuntimeError(f"{name} failed: {r.get('error')}")
        return r.get("value")

    def readback():
        out = {}
        for name in READBACK:
            try:
                out[name] = phase(
                    f"rb_{name}", T["query"],
                    lambda name=name: cw1.raw_object_param(pytg, "/MESH DATA", name), "query",
                )
            except RuntimeError as exc:
                out[name] = f"ERR:{exc}"[:160]
                raise
        return out

    try:
        state = build_state(Path(args.wbdp), Path(args.cad), variant)
        state_path = run_dir / f"{vid}_input.tst"
        state_path.write_text(state, encoding="utf-8", newline="\n")
        flush()
        os.chdir(run_dir)
        original = cw1.install_receiver_shim(
            cueengine_read_messenger, control,
            frame_timeout=T["frame"], poll_interval=T["poll"], max_body_bytes=64 * 1024 * 1024,
        )
        pytg = phase(
            "launch", T["launch"],
            lambda: launch_turbogrid(
                turbogrid_path=args.cfxtg,
                log_level=PyTurboGrid.TurboGridLogLevel.DEBUG,
                log_filename_suffix=f"_{vid}",
            ),
            "launch",
        )
        summary["engine_pid"] = getattr(getattr(pytg, "engine_proc", None), "pid", None)
        summary["steps"].append(cw1.wait_for_receiver_quiet(control, pytg))
        pytg.block_each_message = True
        control.enable_strict_transactions()
        summary["version"] = phase("version", T["query"], pytg.get_version, "query")
        phase("read_state", T["read_state"], lambda: pytg.read_state(str(state_path)), "task")
        summary["readback_pre"] = readback()
        flush()
        if args.preflight_only:
            summary["verdict"] = "PREFLIGHT_ONLY"
            return summary
        t0 = time.time()
        phase("generate_mesh", T["generate"], lambda: pytg.unsuspend(object="/TOPOLOGY SET"), "task")
        summary["generate_sec"] = round(time.time() - t0, 1)
        # generation emits unsolicited reply frames; let the receiver go quiet before strict queries
        summary["steps"].append(cw1.wait_for_receiver_quiet(control, pytg))
        summary["mesh_statistics"] = phase(
            "mesh_statistics", T["statistics"], lambda: pytg.query_mesh_statistics("ALL"), "query"
        )
        out_state = run_dir / f"{vid}_generated.tst"
        try:
            phase("save_state", 120, lambda: pytg.save_state(str(out_state)), "task")
            txt = out_state.read_text(encoding="utf-8", errors="replace")
            layers = re.search(r"(?ms)^LAYERS:\s*$.*?^END\s*$", txt)
            summary["layers_block"] = layers.group(0)[:4000] if layers else None
        except Exception as exc:  # noqa: BLE001
            summary["save_state_error"] = repr(exc)
        try:  # last and non-fatal: post-generation replies arrive doubled on this engine build
            summary["readback_post"] = readback()
        except Exception as exc:  # noqa: BLE001
            summary["readback_post_error"] = repr(exc)
        if args.save_mesh:
            phase(
                "save_mesh", T["save_mesh"],
                lambda: pytg.perform_action(
                    "savemesh",
                    f" filename = {run_dir / (vid + '.gtm')}, prefix = Row1, onefile = True, "
                    "onedomain = True, addsecondary = True, solver = cfx5",
                ),
                "task",
            )
        summary["verdict"] = "GENERATED"
    except BaseException as exc:  # noqa: BLE001
        summary["fatal"] = repr(exc)
        summary["verdict"] = "FAILED"
        summary["trace"] = summary.get("trace") or traceback.format_exc()
    finally:
        control.disable_strict_transactions()
        if pytg is not None and control.failure is None:
            try:
                r = cw1.run_phase(control, "quit", T["quit"], pytg.quit, transaction="launch")
                summary["quit_ok"] = r["ok"]
            except BaseException as exc:  # noqa: BLE001
                summary["quit_error"] = repr(exc)
        elif pytg is not None:
            cw1.abort_transport(pytg)
            summary["quit_ok"] = False
            pid = summary.get("engine_pid")
            if pid:  # engine we launched ourselves; the user's GUI cfxtg is a different pid
                os.system(f"taskkill /PID {pid} /T /F >nul 2>&1")
        if control.failure is not None:
            summary["receiver_failure"] = {
                "phase": control.failure.phase,
                "error_type": control.failure.error_type,
                "message": control.failure.message,
            }
        if original is not None:
            cw1.restore_receiver_shim(cueengine_read_messenger, original)
        errs = []
        for pth in run_dir.glob("*.txt"):
            try:
                for line in pth.read_text(encoding="utf-8", errors="replace").splitlines():
                    if re.search(r"(?i)error|warning|fail", line):
                        errs.append(f"{pth.name}: {line.strip()[:240]}")
            except OSError:
                pass
        summary["log_errors"] = errs[:60]
        flush()
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wbdp", required=True)
    ap.add_argument("--cad", required=True)
    ap.add_argument("--cfxtg", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--variants", required=True, help="JSON file: {id: {top:{}, blade:{}}}")
    ap.add_argument("--only", default="", help="comma list of variant ids")
    ap.add_argument("--preflight-only", action="store_true")
    ap.add_argument("--save-mesh", action="store_true")
    args = ap.parse_args()
    variants = json.loads(Path(args.variants).read_text(encoding="utf-8"))
    wanted = [v for v in args.only.split(",") if v] or list(variants)
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    results = {}
    for vid in wanted:
        results[vid] = run_variant(vid, variants[vid], args, out_root)
        (out_root / "sweep_summary.json").write_text(
            json.dumps(
                {k: {"verdict": v.get("verdict"), "generate_sec": v.get("generate_sec")} for k, v in results.items()},
                indent=2,
            ),
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
