import argparse
import json
import os
import re
import traceback
from pathlib import Path


def stringify(value, limit=8000):
    return str(value)[:limit]


def file_rows(path):
    rows = []
    root = Path(path)
    if not root.is_dir():
        return rows
    for item in sorted(root.rglob("*")):
        if not item.is_file():
            continue
        try:
            size = item.stat().st_size
        except OSError:
            size = None
        rows.append({"relativePath": str(item.relative_to(root)), "length": size})
    return rows


def read_text(path, limit=500000):
    item = Path(path)
    if not item.exists():
        return ""
    return item.read_text(encoding="utf-8", errors="replace")[:limit]


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "value": stringify(value)})
        return True, value
    except Exception as exc:
        summary["steps"].append(
            {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        )
        summary["errors"].append(name)
        if fatal:
            raise
        return False, None


def tui_dir(obj, contains=None, limit=200):
    try:
        names = sorted(name for name in dir(obj) if not name.startswith("_"))
    except Exception as exc:
        return {"error": repr(exc)}
    if contains:
        low = contains.lower()
        names = [name for name in names if low in name.lower()]
    return names[:limit]


def call_path(root, dotted_path, *args):
    obj = root
    for part in dotted_path.split("."):
        obj = getattr(obj, part)
    return obj(*args)


def try_tui_call(summary, session, name, candidates):
    for dotted_path, args in candidates:
        ok, value = record(
            summary,
            f"{name}:{dotted_path}({', '.join(map(str, args))})",
            lambda dotted_path=dotted_path, args=args: call_path(session.tui, dotted_path, *args),
        )
        if ok:
            return True, {"path": dotted_path, "args": list(args), "value": stringify(value)}
    return False, None


def get_surfaces(session):
    try:
        return sorted(session.fields.field_info.get_surfaces_info().keys())
    except Exception as exc:
        return {"error": repr(exc)}


def get_cell_zones(session):
    try:
        return session.settings.setup.cell_zone_conditions.get_object_names()
    except Exception as exc:
        return {"error": repr(exc)}


def extract_mesh_check_evidence(text):
    lines = text.splitlines()
    evidence = []
    patterns = [
        "Face with non-positive or too small area exists",
        "too small area",
        "minimum face area",
        "maximum face area",
        "Deleted ",
        "Mesh check failed",
        "check-verbosity",
        "repair-improve",
        "Identified",
        "orthogonal quality",
        "contiguous region",
        "zone id",
        "Skipping thread",
        "created new zone",
        "Domain Extents",
        "Volume statistics",
        "Face area statistics",
    ]
    for idx, line in enumerate(lines, start=1):
        if any(pattern.lower() in line.lower() for pattern in patterns):
            evidence.append({"line": idx, "text": line.rstrip()})

    min_face_areas = [
        float(match.group(1))
        for match in re.finditer(r"minimum face area \(m2\):\s*([0-9.eE+-]+)", text)
    ]
    low_quality = []
    for match in re.finditer(
        r"Identified\s+([0-9]+)\s+cell\(s\).*?with orthogonal quality below\s+([0-9.eE+-]+)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    ):
        low_quality.append(
            {
                "cells": int(match.group(1)),
                "threshold": float(match.group(2).rstrip(".")),
            }
        )

    return {
        "tinyFaceWarning": "Face with non-positive or too small area exists" in text,
        "meshCheckFailed": "Mesh check failed" in text,
        "minFaceAreaM2": min(min_face_areas) if min_face_areas else None,
        "minFaceAreasM2": min_face_areas,
        "lowQualityCellReports": low_quality,
        "evidenceLines": evidence[:250],
    }


def collect_text_artifacts(run_dir):
    rows = []
    texts = []
    for item in sorted(Path(run_dir).glob("*")):
        if item.suffix.lower() in {".txt", ".trn", ".out", ".log"} or item.name.endswith(".stdout.txt"):
            text = read_text(item)
            rows.append({"path": str(item), "length": len(text), "tail": text[-16000:]})
            texts.append(text)
    return rows, "\n".join(texts)


def write_summary(summary, summary_path):
    text_artifacts, combined_text = collect_text_artifacts(summary["runDir"])
    summary["textArtifacts"] = text_artifacts
    summary["meshCheckEvidence"] = extract_mesh_check_evidence(combined_text)
    summary["files"] = file_rows(summary["runDir"])
    Path(summary_path).write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--mesh", default="")
    parser.add_argument("--case-data", default="")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=2)
    parser.add_argument("--check-verbosity", type=int, default=2)
    parser.add_argument("--no-improve-quality", action="store_true")
    parser.add_argument("--run-repair-command", action="store_true")
    parser.add_argument("--run-poor-elements-report", action="store_true")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    summary_path = run_dir / "openprop_fluent_mesh_check_diagnostic_summary.json"
    mesh_path = Path(args.mesh) if args.mesh else None
    case_data_path = Path(args.case_data) if args.case_data else None

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "sourceMode": "case_data" if case_data_path else "mesh",
        "meshPath": str(mesh_path) if mesh_path else None,
        "meshExists": mesh_path.exists() if mesh_path else None,
        "caseDataPath": str(case_data_path) if case_data_path else None,
        "caseDataExists": case_data_path.exists() if case_data_path else None,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "checkVerbosityRequested": args.check_verbosity,
        "runRepairCommand": args.run_repair_command,
        "runPoorElementsReport": args.run_poor_elements_report,
        "runImproveQuality": not args.no_improve_quality,
        "steps": [],
        "errors": [],
    }

    session = None
    try:
        if case_data_path:
            if not case_data_path.exists():
                raise FileNotFoundError(str(case_data_path))
        elif not mesh_path or not mesh_path.exists():
            raise FileNotFoundError(str(mesh_path))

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
        record(summary, "tui_mesh_check_attrs", lambda: tui_dir(session.tui.mesh, "check"))
        record(summary, "tui_mesh_repair_attrs", lambda: tui_dir(session.tui.mesh, "repair"))
        record(summary, "tui_mesh_repair_improve_attrs", lambda: tui_dir(session.tui.mesh.repair_improve))

        if case_data_path:
            record(
                summary,
                "read_existing_case_data",
                lambda: session.settings.file.read_case_data(file_name=str(case_data_path)),
                fatal=True,
            )
        else:
            record(summary, "read_mesh_as_case", lambda: session.settings.file.read_case(file_name=str(mesh_path)), fatal=True)

        summary["surfacesAfterRead"] = get_surfaces(session)
        summary["cellZonesAfterRead"] = get_cell_zones(session)

        try_tui_call(
            summary,
            session,
            "set_check_verbosity",
            [
                ("mesh.check_verbosity", (args.check_verbosity,)),
                ("mesh.check_verbosity", (str(args.check_verbosity),)),
            ],
        )
        record(summary, "settings_mesh_check_after_read", lambda: session.settings.mesh.check())
        try_tui_call(
            summary,
            session,
            "tui_mesh_check_after_read",
            [
                ("mesh.check_mesh", ()),
                ("mesh.check", ()),
            ],
        )

        if args.run_poor_elements_report:
            try_tui_call(
                summary,
                session,
                "poor_elements_report_before_repair",
                [
                    ("mesh.repair_improve.report_poor_elements", ()),
                    ("mesh.repair_improve.report_poor_elements", ("yes",)),
                ],
            )

        if args.run_repair_command:
            try_tui_call(
                summary,
                session,
                "run_repair_command",
                [
                    ("mesh.repair_improve.repair", ()),
                    ("mesh.repair_improve.repair_improve", ()),
                ],
            )
            record(summary, "settings_mesh_check_after_repair", lambda: session.settings.mesh.check())
            if args.run_poor_elements_report:
                try_tui_call(
                    summary,
                    session,
                    "poor_elements_report_after_repair",
                    [
                        ("mesh.repair_improve.report_poor_elements", ()),
                        ("mesh.repair_improve.report_poor_elements", ("yes",)),
                    ],
                )

        if not args.no_improve_quality:
            record(summary, "improve_mesh_quality", lambda: session.settings.mesh.repair_improve.improve_quality())
            record(summary, "settings_mesh_check_after_improve", lambda: session.settings.mesh.check())
            if args.run_poor_elements_report:
                try_tui_call(
                    summary,
                    session,
                    "poor_elements_report_after_improve",
                    [
                        ("mesh.repair_improve.report_poor_elements", ()),
                        ("mesh.repair_improve.report_poor_elements", ("yes",)),
                    ],
                )

        summary["surfacesAfterDiagnostics"] = get_surfaces(session)
        summary["cellZonesAfterDiagnostics"] = get_cell_zones(session)
        summary["success"] = True
    except Exception:
        summary["fatalTrace"] = traceback.format_exc()
    finally:
        if session is not None:
            try:
                session.exit()
            except Exception:
                pass
        write_summary(summary, summary_path)

    return 0 if summary["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
