import argparse
import json
import math
import os
import traceback
from pathlib import Path

from ansys.geometry.core import launch_modeler_with_discovery
from ansys.geometry.core.connection.backend import ApiVersions
from ansys.geometry.core.misc.options import ImportOptions


def scalar(value):
    for attr in ("magnitude", "value"):
        if hasattr(value, attr):
            try:
                return float(getattr(value, attr))
            except Exception:
                pass
    try:
        return float(value)
    except Exception:
        return None


def point_xyz(point):
    values = []
    for attr in ("x", "y", "z"):
        if hasattr(point, attr):
            values.append(scalar(getattr(point, attr)))
    if len(values) == 3 and all(v is not None for v in values):
        return values
    try:
        values = [scalar(v) for v in list(point)[:3]]
        if len(values) == 3 and all(v is not None for v in values):
            return values
    except Exception:
        pass
    return [None, None, None]


def object_name(obj):
    try:
        return str(getattr(obj, "name"))
    except Exception:
        return ""


def object_id(obj):
    try:
        return str(getattr(obj, "id"))
    except Exception:
        return ""


def safe_len(value):
    try:
        return len(value)
    except Exception:
        try:
            return len(list(value))
        except Exception:
            return None


def quantity_value(value):
    direct = scalar(value)
    if direct is not None:
        return direct
    for method_name, unit in (("m_as", "m**2"), ("to", "m**2")):
        method = getattr(value, method_name, None)
        if method is None:
            continue
        try:
            converted = method(unit)
            converted_value = scalar(converted)
            if converted_value is not None:
                return converted_value
        except Exception:
            pass
    return None


def bbox_row(face):
    try:
        box = getattr(face, "bounding_box")
        mn = point_xyz(getattr(box, "min_corner"))
        mx = point_xyz(getattr(box, "max_corner"))
        center = point_xyz(getattr(box, "center"))
        if center[0] is None and mn[0] is not None and mx[0] is not None:
            center = [(mn[i] + mx[i]) * 0.5 for i in range(3)]
        return mn, mx, center
    except Exception:
        return [None, None, None], [None, None, None], [None, None, None]


def radius_yz(point):
    if point[1] is None or point[2] is None:
        return None
    return math.sqrt(point[1] * point[1] + point[2] * point[2])


def angle_yz(point):
    if point[1] is None or point[2] is None:
        return None
    value = math.degrees(math.atan2(point[2], point[1]))
    return value if value >= 0.0 else value + 360.0


def face_row(face, body_name):
    mn, mx, center = bbox_row(face)
    extents = [
        None if mn[i] is None or mx[i] is None else mx[i] - mn[i]
        for i in range(3)
    ]
    r_center = radius_yz(center)
    corners = []
    if mn[0] is not None:
        for y in (mn[1], mx[1]):
            for z in (mn[2], mx[2]):
                corners.append([center[0], y, z])
    radii = [radius_yz(corner) for corner in corners]
    radii = [value for value in radii if value is not None]
    area = None
    try:
        area = quantity_value(getattr(face, "area"))
    except Exception:
        pass
    return {
        "id": object_id(face),
        "body": body_name,
        "surfaceType": str(getattr(face, "surface_type", "")),
        "area": area,
        "bboxMin": mn,
        "bboxMax": mx,
        "bboxCenter": center,
        "bboxExtents": extents,
        "radiusCenter": r_center,
        "radiusMinCorner": min(radii) if radii else None,
        "radiusMaxCorner": max(radii) if radii else None,
        "thetaCenterDeg": angle_yz(center),
        "_face": face,
    }


def public_row(row):
    return {key: value for key, value in row.items() if key != "_face"}


def find_body(bodies, wanted):
    exact = [body for body in bodies if object_name(body) == wanted]
    if exact:
        return exact[0]
    wanted_lower = wanted.lower()
    partial = [body for body in bodies if wanted_lower in object_name(body).lower()]
    return partial[0] if partial else None


def nearest_blade(theta, phases):
    if theta is None:
        return None
    best_index = None
    best_delta = None
    for index, phase in enumerate(phases, start=1):
        delta = abs(((theta - phase + 180.0) % 360.0) - 180.0)
        if best_delta is None or delta < best_delta:
            best_delta = delta
            best_index = index
    return best_index


def classify_stationary_faces(rows, args):
    groups = {"inlet": [], "outlet": [], "farfield": [], "stationary_other": []}
    for row in rows:
        center = row["bboxCenter"]
        if center[0] is None:
            groups["stationary_other"].append(row)
            continue
        if center[0] <= args.stationary_xmin_m + args.length_tol_m:
            groups["inlet"].append(row)
        elif center[0] >= args.stationary_xmax_m - args.length_tol_m:
            groups["outlet"].append(row)
        else:
            groups["farfield"].append(row)
    return groups


def classify_rotating_faces(rows, args):
    groups = {
        "mrf_interface": [],
        "prop_wall_all": [],
        "prop_hub_wall": [],
        "prop_blade_01_wall": [],
        "prop_blade_02_wall": [],
        "prop_blade_03_wall": [],
        "rotating_other": [],
    }
    phases = [float(part.strip()) % 360.0 for part in args.blade_phase_deg.split(",")]
    for row in rows:
        center = row["bboxCenter"]
        extents = row["bboxExtents"]
        rmax = row["radiusMaxCorner"]
        x_min = row["bboxMin"][0]
        x_max = row["bboxMax"][0]
        touches_rotor_side = rmax is not None and rmax >= args.rotor_radius_m - args.radial_tol_m
        touches_rotor_end = (
            x_min is not None
            and x_max is not None
            and (
                x_min <= args.rotor_xmin_m + args.length_tol_m
                or x_max >= args.rotor_xmax_m - args.length_tol_m
            )
            and (rmax is None or rmax >= args.hub_radius_m + args.radial_tol_m)
        )
        broad_planar_end = (
            extents[0] is not None
            and extents[0] <= args.length_tol_m
            and rmax is not None
            and rmax > args.tip_radius_m
        )
        if touches_rotor_side or touches_rotor_end or broad_planar_end:
            groups["mrf_interface"].append(row)
            continue

        groups["prop_wall_all"].append(row)
        if rmax is not None and rmax <= args.hub_radius_m + args.hub_wall_tol_m:
            groups["prop_hub_wall"].append(row)
        elif rmax is not None and rmax >= args.hub_radius_m + args.hub_wall_tol_m:
            blade_index = nearest_blade(row["thetaCenterDeg"], phases)
            if blade_index is None:
                groups["rotating_other"].append(row)
            else:
                groups[f"prop_blade_{blade_index:02d}_wall"].append(row)
        else:
            groups["rotating_other"].append(row)
    return groups


def summarize_body(body):
    faces = list(getattr(body, "faces", []))
    edges = list(getattr(body, "edges", []))
    return {
        "name": object_name(body),
        "id": object_id(body),
        "repr": repr(body),
        "faceCount": len(faces),
        "edgeCount": len(edges),
    }


def create_named_selection(design, name, rows):
    faces = [row["_face"] for row in rows]
    if not faces:
        return {"name": name, "requestedFaceCount": 0, "created": False}
    selection = design.create_named_selection(name, faces=faces)
    return {
        "name": name,
        "requestedFaceCount": len(faces),
        "created": True,
        "id": object_id(selection),
        "repr": repr(selection),
    }


def export_active_design(modeler, design, out_dir, basename):
    result = {}
    out_dir = Path(out_dir)
    direct_scdocx = out_dir / f"{basename}_direct.scdocx"
    direct_step = out_dir / f"{basename}_direct.step"
    direct_pmdb = out_dir / f"{basename}_direct.pmdb"
    for label, method_name, path in (
        ("direct_scdocx", "export_to_scdocx", direct_scdocx),
        ("direct_step", "export_to_step", direct_step),
        ("direct_pmdb", "export_to_pmdb", direct_pmdb),
    ):
        try:
            method = getattr(design, method_name)
            exported = method(location=str(path))
            exported_path = Path(exported) if exported else path
            result[label] = str(exported_path)
            result[label + "Bytes"] = exported_path.stat().st_size if exported_path.exists() else 0
        except Exception as exc:
            result[label + "Error"] = str(exc)

    script_path = out_dir / "discovery_export_active_design.py"
    script_path.write_text(
        "\n".join(
            [
                "import os",
                "result = {}",
                "step_path = argsDict['step_path']",
                "scdocx_path = argsDict['scdocx_path']",
                "dsco_path = argsDict['dsco_path']",
                "try:",
                "    step_result = DocumentSave.Execute(step_path, ExportOptions.Create())",
                "    result['step_save_result'] = str(step_result)",
                "except Exception as exc:",
                "    result['step_save_error'] = str(exc)",
                "try:",
                "    scdocx_result = DocumentSave.Execute(scdocx_path)",
                "    result['scdocx_save_result'] = str(scdocx_result)",
                "except Exception as exc:",
                "    result['scdocx_save_error'] = str(exc)",
                "try:",
                "    dsco_result = DocumentSave.Execute(dsco_path)",
                "    result['dsco_save_result'] = str(dsco_result)",
                "except Exception as exc:",
                "    result['dsco_save_error'] = str(exc)",
                "result['step_exists'] = str(os.path.isfile(step_path))",
                "result['scdocx_exists'] = str(os.path.isfile(scdocx_path))",
                "result['dsco_exists'] = str(os.path.isfile(dsco_path))",
            ]
        ),
        encoding="ascii",
    )
    discovery_step = out_dir / f"{basename}.step"
    discovery_scdocx = out_dir / f"{basename}.scdocx"
    discovery_dsco = out_dir / f"{basename}.dsco"
    try:
        export_result, _ = modeler.run_discovery_script_file(
            file_path=str(script_path),
            script_args={
                "step_path": str(discovery_step),
                "scdocx_path": str(discovery_scdocx),
                "dsco_path": str(discovery_dsco),
            },
            import_design=False,
            api_version=ApiVersions.V_252,
        )
        result["discoveryExportResult"] = export_result
    except Exception as exc:
        result["discoveryExportError"] = str(exc)
        result["discoveryExportTraceback"] = traceback.format_exc()
    for label, path in (
        ("discovery_step", discovery_step),
        ("discovery_scdocx", discovery_scdocx),
        ("discovery_dsco", discovery_dsco),
    ):
        result[label] = str(path) if path.exists() else ""
        result[label + "Bytes"] = path.stat().st_size if path.exists() else 0
    return result


def named_selection_names(design):
    rows = []
    try:
        selections = list(getattr(design, "named_selections"))
    except Exception:
        selections = []
    for selection in selections:
        rows.append(
            {
                "name": object_name(selection),
                "id": object_id(selection),
                "repr": repr(selection),
                "bodyCount": safe_len(getattr(selection, "bodies", [])),
                "faceCount": safe_len(getattr(selection, "faces", [])),
                "edgeCount": safe_len(getattr(selection, "edges", [])),
            }
        )
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--basename", default="op_0057_named_selection_probe")
    parser.add_argument("--stationary-body", default="stationary_fluid")
    parser.add_argument("--rotating-body", default="rotating_fluid")
    parser.add_argument("--stationary-xmin-m", type=float, default=-1.143)
    parser.add_argument("--stationary-xmax-m", type=float, default=1.524)
    parser.add_argument("--rotor-xmin-m", type=float, default=-0.2286)
    parser.add_argument("--rotor-xmax-m", type=float, default=0.2286)
    parser.add_argument("--rotor-radius-m", type=float, default=0.24765)
    parser.add_argument("--tip-radius-m", type=float, default=0.1905)
    parser.add_argument("--hub-radius-m", type=float, default=0.05715)
    parser.add_argument("--radial-tol-m", type=float, default=0.003)
    parser.add_argument("--length-tol-m", type=float, default=0.003)
    parser.add_argument("--hub-wall-tol-m", type=float, default=0.018)
    parser.add_argument("--blade-phase-deg", default="0,120,240")
    parser.add_argument("--launch-timeout", type=int, default=180)
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--reopen-export", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    status_path = Path(args.out) / "named_selection_probe_status.json"
    error_path = Path(args.out) / "named_selection_probe_error.txt"

    status = {
        "step": args.step,
        "stepExists": os.path.isfile(args.step),
        "out": args.out,
        "basename": args.basename,
        "classification": {
            "stationaryXMinM": args.stationary_xmin_m,
            "stationaryXMaxM": args.stationary_xmax_m,
            "rotorXMinM": args.rotor_xmin_m,
            "rotorXMaxM": args.rotor_xmax_m,
            "rotorRadiusM": args.rotor_radius_m,
            "tipRadiusM": args.tip_radius_m,
            "hubRadiusM": args.hub_radius_m,
            "radialTolM": args.radial_tol_m,
            "lengthTolM": args.length_tol_m,
            "hubWallTolM": args.hub_wall_tol_m,
            "bladePhaseDeg": args.blade_phase_deg,
        },
    }

    modeler = None
    try:
        modeler = launch_modeler_with_discovery(
            version=252,
            api_version=ApiVersions.V_252,
            hidden=True,
            timeout=args.launch_timeout,
            server_working_dir=args.out,
            client_log_file=os.path.join(args.out, "client.log"),
            transport_mode="insecure",
        )
        status["modeler"] = repr(modeler)
        design = modeler.open_file(
            args.step,
            upload_to_server=False,
            import_options=ImportOptions(import_names=True, import_named_selections=True),
        )
        status["designReprBefore"] = repr(design)
        status["namedSelectionsBefore"] = named_selection_names(design)
        bodies = list(design.get_all_bodies())
        status["bodySummaries"] = [summarize_body(body) for body in bodies]

        stationary = find_body(bodies, args.stationary_body)
        rotating = find_body(bodies, args.rotating_body)
        if stationary is None:
            raise RuntimeError(f"Could not find stationary body matching {args.stationary_body}")
        if rotating is None:
            raise RuntimeError(f"Could not find rotating body matching {args.rotating_body}")

        stationary_rows = [face_row(face, object_name(stationary)) for face in list(stationary.faces)]
        rotating_rows = [face_row(face, object_name(rotating)) for face in list(rotating.faces)]
        stationary_groups = classify_stationary_faces(stationary_rows, args)
        rotating_groups = classify_rotating_faces(rotating_rows, args)
        all_groups = {}
        all_groups.update(stationary_groups)
        all_groups.update(rotating_groups)

        status["stationaryFaceCount"] = len(stationary_rows)
        status["rotatingFaceCount"] = len(rotating_rows)
        status["groupCounts"] = {name: len(rows) for name, rows in all_groups.items()}
        status["groupAreas"] = {
            name: sum(row["area"] or 0.0 for row in rows) for name, rows in all_groups.items()
        }
        status["sampleRows"] = {
            name: [public_row(row) for row in rows[:8]] for name, rows in all_groups.items()
        }

        created = []
        for name in (
            "inlet",
            "outlet",
            "farfield",
            "mrf_interface",
            "prop_wall_all",
            "prop_hub_wall",
            "prop_blade_01_wall",
            "prop_blade_02_wall",
            "prop_blade_03_wall",
        ):
            created.append(create_named_selection(design, name, all_groups.get(name, [])))
        status["createdNamedSelections"] = created
        status["namedSelectionsAfterCreate"] = named_selection_names(design)
        status["designReprAfterCreate"] = repr(design)

        required = [
            "inlet",
            "outlet",
            "farfield",
            "mrf_interface",
            "prop_wall_all",
            "prop_hub_wall",
            "prop_blade_01_wall",
            "prop_blade_02_wall",
            "prop_blade_03_wall",
        ]
        status["namedSelectionProbePass"] = all(
            any(row["name"] == name and (row["faceCount"] or 0) > 0 for row in status["namedSelectionsAfterCreate"])
            for name in required
        )
        status["industryGate"] = {
            "standard": "Create face-level named selections on valid fluid bodies; do not preserve wall labels by meshing coincident prop solid volumes.",
            "readyForFluentNamedSelectionImportProbe": bool(status["namedSelectionProbePass"]),
            "readyForMrfSmoke": False,
            "readyForDoeRso": False,
        }

        if args.export:
            status["export"] = export_active_design(modeler, design, args.out, args.basename)

        if args.reopen_export and status.get("export"):
            reopen_candidates = [
                status["export"].get("discovery_dsco"),
                status["export"].get("discovery_scdocx"),
                status["export"].get("direct_pmdb"),
                status["export"].get("direct_scdocx"),
                status["export"].get("discovery_step"),
                status["export"].get("direct_step"),
            ]
            status["reopen"] = []
            for candidate in [item for item in reopen_candidates if item and os.path.isfile(item)]:
                try:
                    reopened = modeler.open_file(
                        candidate,
                        upload_to_server=False,
                        import_options=ImportOptions(import_names=True, import_named_selections=True),
                    )
                    status["reopen"].append(
                        {
                            "path": candidate,
                            "designRepr": repr(reopened),
                            "namedSelections": named_selection_names(reopened),
                            "bodySummaries": [summarize_body(body) for body in list(reopened.get_all_bodies())],
                        }
                    )
                except Exception as exc:
                    status["reopen"].append(
                        {
                            "path": candidate,
                            "error": str(exc),
                            "traceback": traceback.format_exc(),
                        }
                    )

        status_path.write_text(json.dumps(status, indent=2, sort_keys=True), encoding="ascii")
    except Exception as exc:
        error_path.write_text(str(exc) + "\n" + traceback.format_exc(), encoding="utf-8")
        raise
    finally:
        if modeler is not None:
            try:
                modeler.close()
            except Exception:
                pass
    if args.quiet:
        print(
            json.dumps(
                {
                    "namedSelectionProbePass": status.get("namedSelectionProbePass"),
                    "groupCounts": status.get("groupCounts"),
                    "export": status.get("export"),
                    "reopenCount": len(status.get("reopen") or []),
                    "statusPath": str(status_path),
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        print(json.dumps(status, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
