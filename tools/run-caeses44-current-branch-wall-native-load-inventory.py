import argparse
import csv
import json
import os
import traceback
from pathlib import Path


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, default=str), encoding="ascii")


def vector_or_none(value):
    if value is None:
        return None
    try:
        return [float(x) for x in value]
    except Exception:
        return None


def vec_x(value):
    vector = vector_or_none(value)
    return vector[0] if vector else None


def safe_ratio(num, den):
    try:
        num = float(num)
        den = float(den)
    except (TypeError, ValueError):
        return None
    if den == 0.0:
        return None
    return num / den


def reduction_value(summary, name, fn):
    try:
        value = fn()
        summary.setdefault("steps", []).append({"name": name, "ok": True})
        return value
    except Exception as exc:
        row = {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        summary.setdefault("warnings", []).append(row)
        return None


def flatten_wall_state(boundary_state):
    walls = (boundary_state or {}).get("wall") or {}
    rows = []
    for name, state in sorted(walls.items()):
        momentum = (state or {}).get("momentum") or {}
        rows.append(
            {
                "surface": str(name),
                "wallMotion": momentum.get("wall_motion"),
                "shearCondition": momentum.get("shear_condition"),
            }
        )
    return rows


def choose_walls(wall_rows, include_tokens, exclude_tokens):
    include_tokens = [str(item).lower() for item in include_tokens if str(item).strip()]
    exclude_tokens = [str(item).lower() for item in exclude_tokens if str(item).strip()]
    selected = []
    for row in wall_rows:
        name = row["surface"]
        lowered = name.lower()
        if include_tokens and not any(token in lowered for token in include_tokens):
            continue
        if exclude_tokens and any(token in lowered for token in exclude_tokens):
            continue
        selected.append(row)
    return selected


def classify_surface(name, known_groups):
    for label, surfaces in known_groups.items():
        if name in surfaces:
            return label
    if name.endswith("-shadow"):
        return "shadow_wall"
    if "rotating_fluid-solid-stationary_fluid-solid" in name:
        return "rotor_stator_wall"
    if "rotating_fluid-solid:1-stationary_fluid-solid" in name:
        return "numbered_wall"
    return "wall"


def read_known_groups(path):
    if not path:
        return {}
    item = Path(path)
    if not item.exists():
        return {}
    summary = json.loads(item.read_text(encoding="utf-8-sig"))
    groups = summary.get("surfaceGroups") or {}
    out = {}
    for label, surfaces in groups.items():
        out[str(label)] = [str(surface) for surface in surfaces or []]
    return out


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def force_row(session, wall, wall_meta, known_groups, summary):
    surface = wall_meta["surface"]
    pressure_force = vector_or_none(
        reduction_value(summary, f"pressure_force_{surface}", lambda: session.fields.reduction.pressure_force(locations=[surface]))
    )
    total_force = vector_or_none(
        reduction_value(summary, f"force_{surface}", lambda: session.fields.reduction.force(locations=[surface]))
    )
    viscous_force = vector_or_none(
        reduction_value(summary, f"viscous_force_{surface}", lambda: session.fields.reduction.viscous_force(locations=[surface]))
    )
    area = reduction_value(summary, f"area_{surface}", lambda: float(session.fields.reduction.area(locations=[surface])))
    pressure_x = vec_x(pressure_force)
    total_x = vec_x(total_force)
    viscous_x = vec_x(viscous_force)
    return {
        "surface": surface,
        "class": classify_surface(surface, known_groups),
        "wallMotion": wall_meta.get("wallMotion"),
        "shearCondition": wall_meta.get("shearCondition"),
        "areaM2": area,
        "forceXN": total_x,
        "forceYN": total_force[1] if total_force and len(total_force) > 1 else None,
        "forceZN": total_force[2] if total_force and len(total_force) > 2 else None,
        "pressureForceXN": pressure_x,
        "pressureForceYN": pressure_force[1] if pressure_force and len(pressure_force) > 1 else None,
        "pressureForceZN": pressure_force[2] if pressure_force and len(pressure_force) > 2 else None,
        "viscousForceXN": viscous_x,
        "viscousForceYN": viscous_force[1] if viscous_force and len(viscous_force) > 1 else None,
        "viscousForceZN": viscous_force[2] if viscous_force and len(viscous_force) > 2 else None,
        "absPressureForceXN": abs(pressure_x) if pressure_x is not None else None,
        "pressureFractionAbsFx": safe_ratio(abs(pressure_x), abs(total_x)) if pressure_x is not None and total_x is not None else None,
        "pressureForceXPerAreaPa": safe_ratio(pressure_x, area),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--source-pressure-summary", default="")
    parser.add_argument("--summary-name", default="caeses44_wall_native_load_inventory_summary.json")
    parser.add_argument("--csv-name", default="caeses44_wall_native_load_inventory_rows.csv")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=8)
    parser.add_argument("--include-token", action="append", default=None)
    parser.add_argument("--exclude-token", action="append", default=None)
    parser.add_argument("--top-count", type=int, default=20)
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    summary_path = run_dir / args.summary_name
    csv_path = run_dir / args.csv_name
    include_tokens = args.include_token or [
        "rotating_fluid-solid:1-stationary_fluid-solid_",
        "rotating_fluid-solid-stationary_fluid-solid_3",
    ]
    exclude_tokens = args.exclude_token or []
    known_groups = read_known_groups(args.source_pressure_summary)
    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else None,
        "sourcePressureSummary": args.source_pressure_summary,
        "productVersion": args.product_version,
        "processorCount": args.processor_count,
        "includeTokens": include_tokens,
        "excludeTokens": exclude_tokens,
        "knownGroups": known_groups,
        "steps": [],
        "warnings": [],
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
        boundary_state = session.settings.setup.boundary_conditions.get_state()
        wall_rows = flatten_wall_state(boundary_state)
        selected = choose_walls(wall_rows, include_tokens, exclude_tokens)
        if not selected:
            raise RuntimeError(f"No walls matched include tokens: {include_tokens}")
        rows = [force_row(session, wall["surface"], wall, known_groups, summary) for wall in selected]
        rows.sort(key=lambda row: row.get("absPressureForceXN") or 0.0, reverse=True)
        pressure_sum_x = sum(float(row.get("pressureForceXN") or 0.0) for row in rows)
        total_sum_x = sum(float(row.get("forceXN") or 0.0) for row in rows)
        abs_pressure_sum_x = sum(abs(float(row.get("pressureForceXN") or 0.0)) for row in rows)
        by_class = {}
        for row in rows:
            item = by_class.setdefault(row["class"], {"count": 0, "pressureForceXN": 0.0, "absPressureForceXN": 0.0, "areaM2": 0.0})
            item["count"] += 1
            item["pressureForceXN"] += float(row.get("pressureForceXN") or 0.0)
            item["absPressureForceXN"] += abs(float(row.get("pressureForceXN") or 0.0))
            item["areaM2"] += float(row.get("areaM2") or 0.0)
        summary.update(
            {
                "success": True,
                "wallCountTotal": len(wall_rows),
                "selectedWallCount": len(selected),
                "rows": rows,
                "totals": {
                    "pressureForceXN": pressure_sum_x,
                    "forceXN": total_sum_x,
                    "absPressureForceXN": abs_pressure_sum_x,
                },
                "byClass": by_class,
                "topAbsPressureForceRows": rows[: args.top_count],
                "files": {"csv": str(csv_path)},
            }
        )
        write_csv(csv_path, rows)
    except Exception as exc:
        summary["errors"].append({"step": "main", "error": repr(exc), "trace": traceback.format_exc()})
        raise
    finally:
        write_json(summary_path, summary)
        if session is not None:
            try:
                session.exit()
            except Exception as exc:
                summary["warnings"].append({"step": "session_exit", "error": repr(exc)})
                write_json(summary_path, summary)


if __name__ == "__main__":
    main()
