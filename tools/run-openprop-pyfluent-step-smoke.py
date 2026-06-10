import argparse
import json
import os
import traceback
from pathlib import Path


def stringify(value, limit=4000):
    text = str(value)
    return text[:limit]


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


def read_text(path, limit=12000):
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


def task_evidence(task):
    evidence = {"repr": repr(task)}
    for attr_name in ("Arguments", "State", "Errors", "Warnings"):
        try:
            attr = getattr(task, attr_name)
            try:
                evidence[attr_name] = attr.get_state()
            except Exception:
                evidence[attr_name] = stringify(attr)
        except Exception as exc:
            evidence[attr_name + "Error"] = repr(exc)
    try:
        evidence["getState"] = task.get_state()
    except Exception as exc:
        evidence["getStateError"] = repr(exc)
    return evidence


def split_csv_arg(value):
    if not value:
        return []
    return [item.strip() for item in str(value).split(",") if item.strip()]


def normalize_label_list(value):
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if str(item).strip()]
    return split_csv_arg(value)


def apply_local_sizing(add_local_sizing, args):
    labels = split_csv_arg(args.local_sizing_labels)
    if not labels or args.local_sizing_size <= 0.0:
        add_local_sizing.AddChildToTask()
        add_local_sizing.Execute()
        return {"enabled": False, "mode": "default-empty-local-sizing-task"}

    state = {
        "AddChild": "yes",
        "BOIControlName": args.local_sizing_control_name,
        "BOIExecution": args.local_sizing_execution,
        "BOISize": args.local_sizing_size,
        "BOIZoneorLabel": args.local_sizing_scope,
        "DrawSizeControl": False,
    }
    if args.local_sizing_min_size > 0.0:
        state["BOIMinSize"] = args.local_sizing_min_size
    if args.local_sizing_scope.lower() == "zone":
        state["BOIFaceZoneList"] = labels
    else:
        state["BOIFaceLabelList"] = labels

    errors = []
    try:
        add_local_sizing.Arguments.set_state(state)
        add_local_sizing.AddChildAndUpdate(DeferUpdate=False)
        return {"enabled": True, "state": state, "method": "AddChildAndUpdate"}
    except Exception as exc:
        errors.append({"method": "AddChildAndUpdate", "error": repr(exc)})

    try:
        add_local_sizing.Arguments.set_state({})
    except Exception:
        pass
    add_local_sizing.AddChildToTask()
    add_local_sizing.Execute()
    return {
        "enabled": False,
        "requestedState": state,
        "fallback": "default-empty-local-sizing-task",
        "errors": errors,
    }


def task_object_or_none(tasks, name):
    try:
        return tasks[name]
    except Exception:
        return None


def controls_from_boundary_layer_args(args):
    controls = {
        "BLControlName": args.boundary_layer_name,
        "OffsetMethodType": args.boundary_layer_method,
        "NumberOfLayers": args.boundary_layer_count,
    }
    if args.boundary_layer_first_height > 0.0:
        controls["FirstHeight"] = args.boundary_layer_first_height
    if args.boundary_layer_rate > 0.0:
        controls["Rate"] = args.boundary_layer_rate
    if args.boundary_layer_transition_ratio > 0.0:
        controls["TransitionRatio"] = args.boundary_layer_transition_ratio
    return controls


def scope_boundary_layer_child(child, args):
    if args.boundary_layer_zone_mode == "all":
        return {"zoneMode": "all"}

    current = child.Arguments.get_state()
    zones = [str(zone) for zone in current.get("BLZoneList", [])]
    if args.boundary_layer_zone_mode == "rotating-noninterface":
        scoped_zones = [
            zone
            for zone in zones
            if zone.startswith("rotating_fluid-solid") and not zone.endswith(":1")
        ]
    elif args.boundary_layer_zone_mode == "prop-solid-or-rotating-wall":
        prop_solid_zones = [
            zone
            for zone in zones
            if zone.startswith("prop_solid") and not zone.endswith("-shadow")
        ]
        scoped_zones = prop_solid_zones or [
            zone
            for zone in zones
            if zone.startswith("rotating_fluid-solid") and zone.endswith(":1")
        ]
    else:
        scoped_zones = zones

    if not scoped_zones:
        raise RuntimeError(
            f"No boundary layer zones matched {args.boundary_layer_zone_mode}; available zones: {zones}"
        )

    scoped_state = {
        **controls_from_boundary_layer_args(args),
        "BLZoneList": scoped_zones,
        "BLRegionList": ["rotating_fluid-solid"],
        "CompleteRegionScope": ["rotating_fluid-solid"],
    }
    child.Arguments.set_state(scoped_state)
    child.Execute()
    return {
        "zoneMode": args.boundary_layer_zone_mode,
        "availableZones": zones,
        "scopedZones": scoped_zones,
        "state": child.Arguments.get_state(),
    }


def apply_boundary_layers(tasks, args):
    if not args.add_boundary_layers:
        return {"enabled": False}

    add_boundary_layers = tasks["Add Boundary Layers"]
    labels = split_csv_arg(args.boundary_layer_labels)
    state = {
        "AddChild": "yes",
        **controls_from_boundary_layer_args(args),
    }
    if labels:
        state["BlLabelList"] = labels

    errors = []
    for method in ("AddChildAndUpdate", "compound-child"):
        try:
            add_boundary_layers.Arguments.set_state(state)
            if method == "AddChildAndUpdate":
                add_boundary_layers.AddChildAndUpdate(DeferUpdate=False)
                child = task_object_or_none(tasks, args.boundary_layer_name)
                scoped = scope_boundary_layer_child(child, args) if child is not None else None
                return {"enabled": True, "state": state, "method": method, "scope": scoped}

            add_boundary_layers.AddChildToTask()
            add_boundary_layers.InsertCompoundChildTask()
            child = task_object_or_none(tasks, args.boundary_layer_name)
            if child is not None:
                child_state = dict(state)
                child_state.pop("AddChild", None)
                child.Arguments.set_state(child_state)
                add_boundary_layers.Arguments.set_state({})
                child.Execute()
                scoped = scope_boundary_layer_child(child, args)
            else:
                add_boundary_layers.Execute()
                scoped = None
            return {"enabled": True, "state": state, "method": method, "scope": scoped}
        except Exception as exc:
            errors.append({"method": method, "error": repr(exc)})

    raise RuntimeError(f"Boundary layer task failed: {errors}")


def apply_scoped_prism_growth_options(session, args):
    if not args.boundary_layer_growth_options:
        return {"enabled": False}

    method = str(args.boundary_layer_prism_quality_method)
    if method.lower() == "auto":
        method_candidates = [
            "skewness",
            "Skewness",
            "orthogonal",
            "Orthogonal",
            "orthogonal-quality",
            "Orthogonal Quality",
            "inverse-orthogonal-quality",
            "Inverse Orthogonal Quality",
            "fluent-aspect-ratio",
            "FLUENT Aspect Ratio",
            "ortho-skew",
            "Ortho Skew",
            "0",
            "1",
            "2",
        ]
    else:
        method_candidates = [method]

    errors = []
    accepted_args = None
    for quality_method in method_candidates:
        command_args = [
            "yes" if args.boundary_layer_fix_first_height else "no",
            args.boundary_layer_gap_factor,
            args.boundary_layer_max_aspect_ratio,
            quality_method,
            args.boundary_layer_stairstep_quality_threshold,
        ]
        try:
            session.tui.mesh.scoped_prisms.growth_options(*command_args)
            accepted_args = command_args
            break
        except Exception as exc:
            errors.append({"qualityMethod": quality_method, "error": repr(exc)})

    if accepted_args is None:
        raise RuntimeError(f"Scoped prism growth-options failed: {errors}")

    return {
        "enabled": True,
        "command": "mesh/scoped-prisms/growth-options",
        "args": accepted_args,
        "candidateErrors": errors,
    }


def parse_tui_arg(value):
    text = str(value).strip()
    if text.lower() in {"yes", "no"}:
        return text.lower()
    if text.lower() in {"true", "false"}:
        return "yes" if text.lower() == "true" else "no"
    try:
        number = float(text)
    except ValueError:
        return text
    if number.is_integer():
        return int(number)
    return number


def parse_tui_arg_list(value):
    if not str(value).strip():
        return []
    return [parse_tui_arg(item) for item in str(value).split(",") if str(item).strip()]


def apply_scoped_prism_advanced_controls(session, args):
    if not args.boundary_layer_advanced_controls:
        return {"enabled": False}

    command_args = parse_tui_arg_list(args.boundary_layer_advanced_control_args)
    if not command_args:
        raise RuntimeError("BoundaryLayerAdvancedControls requires BoundaryLayerAdvancedControlArgs.")

    result = session.tui.mesh.scoped_prisms.set_advanced_controls(*command_args)
    return {
        "enabled": True,
        "command": "mesh/scoped-prisms/set-advanced-controls",
        "args": command_args,
        "result": stringify(result),
    }


def list_scoped_prisms(session):
    result = session.tui.mesh.scoped_prisms.list()
    return {"command": "mesh/scoped-prisms/list", "result": stringify(result)}


def is_task_up_to_date(summary, task_name):
    evidence = summary.get("taskEvidence", {}).get(task_name, {})
    return evidence.get("State") == "Up-to-date"


def apply_improve_volume_mesh(session, args):
    if not args.improve_volume_mesh:
        return {"enabled": False}

    command_args = {
        "QualityMethod": args.improve_volume_quality_method,
        "CellQualityLimit": args.improve_volume_cell_quality_limit,
        "AddMultipleQualityMethods": "No",
        "VMImprovePreferences": {
            "ShowVMImprovePreferences": True,
            "VIgnoreFeature": "yes" if args.improve_volume_ignore_feature else "no",
            "VIQualityIterations": args.improve_volume_iterations,
            "VIQualityMinAngle": args.improve_volume_min_angle,
        },
    }
    result = session.meshing.ImproveVolumeMesh(**command_args)
    return {
        "enabled": True,
        "command": "meshing.ImproveVolumeMesh",
        "args": command_args,
        "result": result,
    }


def nested_strings(value):
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        rows = []
        for item in value.values():
            rows.extend(nested_strings(item))
        return rows
    if isinstance(value, (list, tuple)):
        rows = []
        for item in value:
            rows.extend(nested_strings(item))
        return rows
    return [str(value)]


def task_arguments(summary, task_name):
    evidence = summary.get("taskEvidence", {}).get(task_name, {})
    args = evidence.get("Arguments")
    if args is not None:
        return args
    state = evidence.get("getState")
    if isinstance(state, dict):
        return state.get("Arguments", {})
    return {}


def list_arg(summary, task_name, arg_name):
    args = task_arguments(summary, task_name)
    value = args.get(arg_name) if isinstance(args, dict) else None
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def update_label_audit(summary):
    labels = []
    labels.extend(normalize_label_list(summary.get("localSizing", {}).get("labels", [])))
    labels.extend(normalize_label_list(summary.get("boundaryLayer", {}).get("labels", [])))
    labels = sorted(set(labels))
    if not labels:
        summary["labelAudit"] = {"expectedLabels": [], "note": "No expected labels requested."}
        return

    sources = {
        "surfaceOriginalZones": list_arg(summary, "Generate the Surface Mesh", "OriginalZones"),
        "describeFluidRegions": list_arg(summary, "Describe Geometry", "FluidRegions"),
        "describeRegionList": list_arg(summary, "Describe Geometry", "RegionList"),
        "describeEdgeZoneList": list_arg(summary, "Describe Geometry", "EdgeZoneList"),
    }
    source_text = {name: "\n".join(nested_strings(value)) for name, value in sources.items()}
    label_hits = {}
    for label in labels:
        solid_label = label + "-solid"
        label_hits[label] = {
            "exactSources": [name for name, text in source_text.items() if label in text],
            "solidSources": [name for name, text in source_text.items() if solid_label in text],
        }
    summary["labelAudit"] = {
        "expectedLabels": labels,
        "sources": sources,
        "labelHits": label_hits,
        "allLabelsObservedInGeometryTasks": all(
            bool(hit["exactSources"] or hit["solidSources"]) for hit in label_hits.values()
        ),
    }


def write_summary(summary, summary_path):
    update_label_audit(summary)
    summary["files"] = file_rows(summary["runDir"])
    Path(summary_path).write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--step", required=True)
    parser.add_argument("--summary-name", default="openprop_pyfluent_step_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--length-unit", default="mm")
    parser.add_argument("--processor-count", type=int, default=2)
    parser.add_argument("--surface-max-size", type=float, default=15.0)
    parser.add_argument("--surface-min-size", type=float, default=1.5)
    parser.add_argument("--attempt-volume-mesh", action="store_true")
    parser.add_argument("--nonconformal", action="store_true")
    parser.add_argument(
        "--setup-type",
        default="The geometry consists of both fluid and solid regions and/or voids",
    )
    parser.add_argument("--volume-max-cell-length", type=float, default=250.0)
    parser.add_argument("--local-sizing-labels", default="")
    parser.add_argument("--local-sizing-size", type=float, default=0.0)
    parser.add_argument("--local-sizing-min-size", type=float, default=0.0)
    parser.add_argument("--local-sizing-control-name", default="rotating_surface_refine")
    parser.add_argument("--local-sizing-execution", default="Face Size")
    parser.add_argument("--local-sizing-scope", choices=["label", "zone"], default="label")
    parser.add_argument("--add-boundary-layers", action="store_true")
    parser.add_argument("--boundary-layer-name", default="smooth-transition_1")
    parser.add_argument("--boundary-layer-method", default="smooth-transition")
    parser.add_argument("--boundary-layer-count", type=int, default=8)
    parser.add_argument("--boundary-layer-first-height", type=float, default=0.05)
    parser.add_argument("--boundary-layer-rate", type=float, default=1.2)
    parser.add_argument("--boundary-layer-transition-ratio", type=float, default=0.272)
    parser.add_argument("--boundary-layer-labels", default="")
    parser.add_argument("--boundary-layer-growth-options", action="store_true")
    parser.add_argument("--boundary-layer-fix-first-height", action="store_true")
    parser.add_argument("--boundary-layer-gap-factor", type=float, default=0.5)
    parser.add_argument("--boundary-layer-max-aspect-ratio", type=float, default=80.0)
    parser.add_argument("--boundary-layer-prism-quality-method", default="skewness")
    parser.add_argument("--boundary-layer-stairstep-quality-threshold", type=float, default=0.05)
    parser.add_argument("--boundary-layer-advanced-controls", action="store_true")
    parser.add_argument("--boundary-layer-advanced-control-args", default="")
    parser.add_argument("--boundary-layer-list-controls", action="store_true")
    parser.add_argument("--improve-volume-mesh", action="store_true")
    parser.add_argument("--improve-volume-quality-method", default="Orthogonal")
    parser.add_argument("--improve-volume-cell-quality-limit", type=float, default=0.04)
    parser.add_argument("--improve-volume-iterations", type=int, default=5)
    parser.add_argument("--improve-volume-min-angle", type=float, default=0.0)
    parser.add_argument("--improve-volume-ignore-feature", action="store_true")
    parser.add_argument(
        "--boundary-layer-zone-mode",
        choices=["all", "rotating-noninterface", "prop-solid-or-rotating-wall"],
        default="all",
    )
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    step_path = Path(args.step)
    summary_path = run_dir / args.summary_name
    mesh_path = run_dir / "op_0057_surface_mesh.msh.h5"
    case_path = run_dir / "op_0057_surface_checkpoint.cas.h5"

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "stepPath": str(step_path),
        "stepExists": step_path.exists(),
        "stepBytes": step_path.stat().st_size if step_path.exists() else None,
        "productVersion": args.product_version,
        "lengthUnit": args.length_unit,
        "surfaceMaxSize": args.surface_max_size,
        "surfaceMinSize": args.surface_min_size,
        "nonconformal": args.nonconformal,
        "steps": [],
        "errors": [],
        "warnings": [],
        "importSuccess": False,
        "surfaceMeshSuccess": False,
        "surfaceMeshPath": str(mesh_path),
        "surfaceMeshExists": False,
        "casePath": str(case_path),
        "caseExists": False,
        "volumeMeshAttempted": False,
        "volumeMeshSuccess": False,
        "volumeMeshSkippedReason": "",
        "volumeMeshPath": str(run_dir / "op_0057_volume_mesh.msh.h5"),
        "improveVolumeMesh": {
            "enabled": bool(args.improve_volume_mesh),
            "qualityMethod": args.improve_volume_quality_method,
            "cellQualityLimit": args.improve_volume_cell_quality_limit,
            "iterations": args.improve_volume_iterations,
            "minAngle": args.improve_volume_min_angle,
            "ignoreFeature": bool(args.improve_volume_ignore_feature),
        },
        "localSizing": {
            "labels": split_csv_arg(args.local_sizing_labels),
            "size": args.local_sizing_size,
            "minSize": args.local_sizing_min_size,
            "execution": args.local_sizing_execution,
            "scope": args.local_sizing_scope,
        },
        "boundaryLayer": {
            "enabled": bool(args.add_boundary_layers),
            "name": args.boundary_layer_name,
            "method": args.boundary_layer_method,
            "count": args.boundary_layer_count,
            "firstHeight": args.boundary_layer_first_height,
            "rate": args.boundary_layer_rate,
            "transitionRatio": args.boundary_layer_transition_ratio,
            "labels": split_csv_arg(args.boundary_layer_labels),
            "zoneMode": args.boundary_layer_zone_mode,
            "growthOptions": {
                "enabled": bool(args.boundary_layer_growth_options),
                "fixFirstHeight": bool(args.boundary_layer_fix_first_height),
                "gapFactor": args.boundary_layer_gap_factor,
                "maxAspectRatio": args.boundary_layer_max_aspect_ratio,
                "prismQualityMethod": args.boundary_layer_prism_quality_method,
                "stairstepQualityThreshold": args.boundary_layer_stairstep_quality_threshold,
            },
            "advancedControls": {
                "enabled": bool(args.boundary_layer_advanced_controls),
                "args": parse_tui_arg_list(args.boundary_layer_advanced_control_args),
                "listControls": bool(args.boundary_layer_list_controls),
            },
        },
    }

    session = None
    try:
        if not step_path.exists():
            raise FileNotFoundError(str(step_path))

        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")

        import ansys.fluent.core as pyfluent

        _, session = record(
            summary,
            "launch_fluent_meshing",
            lambda: pyfluent.launch_fluent(
                product_version=args.product_version,
                mode="meshing",
                dimension=3,
                precision="double",
                processor_count=args.processor_count,
                ui_mode="no_gui",
                cleanup_on_exit=True,
                start_transcript=False,
                cwd=str(run_dir),
                start_timeout=240,
            ),
            fatal=True,
        )
        record(summary, "get_fluent_version", lambda: summary.update({"fluentVersion": session.get_fluent_version()}))

        workflow = session.workflow
        record(
            summary,
            "initialize_watertight_geometry",
            lambda: workflow.InitializeWorkflow(WorkflowType="Watertight Geometry"),
            fatal=True,
        )
        tasks = workflow.TaskObject

        import_geometry = tasks["Import Geometry"]
        record(
            summary,
            "import_geometry_set_arguments",
            lambda: import_geometry.Arguments.set_state(
                {"FileName": str(step_path), "LengthUnit": args.length_unit}
            ),
            fatal=True,
        )
        record(summary, "import_geometry_execute", lambda: import_geometry.Execute(), fatal=True)
        summary["importSuccess"] = True
        summary.setdefault("taskEvidence", {})["Import Geometry"] = task_evidence(import_geometry)

        add_local_sizing = tasks["Add Local Sizing"]
        _, local_sizing_result = record(
            summary, "apply_local_sizing", lambda: apply_local_sizing(add_local_sizing, args)
        )
        summary["localSizing"]["result"] = local_sizing_result
        summary.setdefault("taskEvidence", {})["Add Local Sizing"] = task_evidence(add_local_sizing)

        surface_mesh = tasks["Generate the Surface Mesh"]
        surface_args = {
            "CFDSurfaceMeshControls": {
                "MaxSize": args.surface_max_size,
                "MinSize": args.surface_min_size,
            }
        }
        if args.nonconformal:
            surface_args["ExecuteShareTopology"] = "No"
        ok, _ = record(
            summary,
            "surface_mesh_set_arguments_with_min",
            lambda: surface_mesh.Arguments.set_state(surface_args),
        )
        if not ok:
            record(
                summary,
                "surface_mesh_set_arguments_max_only",
                lambda: surface_mesh.Arguments.set_state(
                    {"CFDSurfaceMeshControls": {"MaxSize": args.surface_max_size}}
                ),
                fatal=True,
            )
        record(summary, "surface_mesh_execute", lambda: surface_mesh.Execute(), fatal=True)
        summary["surfaceMeshSuccess"] = True
        summary.setdefault("taskEvidence", {})["Generate the Surface Mesh"] = task_evidence(surface_mesh)

        if args.attempt_volume_mesh:
            summary["volumeMeshAttempted"] = True
            describe_geometry = tasks["Describe Geometry"]
            record(
                summary,
                "describe_geometry_update_child_tasks_before",
                lambda: describe_geometry.UpdateChildTasks(SetupTypeChanged=False),
            )
            record(
                summary,
                "describe_geometry_set_arguments",
                lambda: describe_geometry.Arguments.set_state(
                    {
                        **(
                            {
                                "CappingRequired": "No",
                                "InvokeShareTopology": "No",
                                "NonConformal": "Yes",
                            }
                            if args.nonconformal
                            else {}
                        ),
                        "SetupType": args.setup_type,
                    }
                ),
                fatal=True,
            )
            record(
                summary,
                "describe_geometry_update_child_tasks_after",
                lambda: describe_geometry.UpdateChildTasks(SetupTypeChanged=True),
            )
            record(summary, "describe_geometry_execute", lambda: describe_geometry.Execute(), fatal=True)
            summary.setdefault("taskEvidence", {})["Describe Geometry"] = task_evidence(describe_geometry)

            update_boundaries = tasks["Update Boundaries"]
            record(summary, "update_boundaries_execute", lambda: update_boundaries.Execute(), fatal=True)
            summary.setdefault("taskEvidence", {})["Update Boundaries"] = task_evidence(update_boundaries)

            update_regions = tasks["Update Regions"]
            record(summary, "update_regions_execute", lambda: update_regions.Execute(), fatal=True)
            summary.setdefault("taskEvidence", {})["Update Regions"] = task_evidence(update_regions)

            if args.add_boundary_layers:
                add_boundary_layers = tasks["Add Boundary Layers"]
                _, boundary_layer_result = record(
                    summary,
                    "apply_boundary_layers",
                    lambda: apply_boundary_layers(tasks, args),
                    fatal=True,
                )
                summary["boundaryLayer"]["result"] = boundary_layer_result
                summary.setdefault("taskEvidence", {})["Add Boundary Layers"] = task_evidence(add_boundary_layers)
                child = task_object_or_none(tasks, args.boundary_layer_name)
                if child is not None:
                    summary.setdefault("taskEvidence", {})[args.boundary_layer_name] = task_evidence(child)
                _, growth_options_result = record(
                    summary,
                    "apply_scoped_prism_growth_options",
                    lambda: apply_scoped_prism_growth_options(session, args),
                    fatal=args.boundary_layer_growth_options,
                )
                summary["boundaryLayer"]["growthOptions"]["result"] = growth_options_result
                if args.boundary_layer_list_controls:
                    _, list_before_advanced = record(
                        summary,
                        "list_scoped_prisms_before_advanced_controls",
                        lambda: list_scoped_prisms(session),
                    )
                    summary["boundaryLayer"]["advancedControls"]["listBefore"] = list_before_advanced
                _, advanced_controls_result = record(
                    summary,
                    "apply_scoped_prism_advanced_controls",
                    lambda: apply_scoped_prism_advanced_controls(session, args),
                    fatal=args.boundary_layer_advanced_controls,
                )
                summary["boundaryLayer"]["advancedControls"]["result"] = advanced_controls_result
                if args.boundary_layer_list_controls:
                    _, list_after_advanced = record(
                        summary,
                        "list_scoped_prisms_after_advanced_controls",
                        lambda: list_scoped_prisms(session),
                    )
                    summary["boundaryLayer"]["advancedControls"]["listAfter"] = list_after_advanced

            volume_mesh = tasks["Generate the Volume Mesh"]
            volume_args = {
                "VolumeFill": "poly-hexcore",
                "VolumeFillControls": {"HexMaxSize": args.volume_max_cell_length},
            }
            record(
                summary,
                "volume_mesh_set_arguments",
                lambda: volume_mesh.Arguments.set_state(volume_args),
                fatal=True,
            )
            record(summary, "volume_mesh_execute", lambda: volume_mesh.Execute(), fatal=True)
            summary["volumeMeshSuccess"] = True
            summary.setdefault("taskEvidence", {})["Generate the Volume Mesh"] = task_evidence(volume_mesh)
            _, improve_volume_result = record(
                summary,
                "improve_volume_mesh",
                lambda: apply_improve_volume_mesh(session, args),
                fatal=args.improve_volume_mesh,
            )
            summary["improveVolumeMesh"]["result"] = improve_volume_result
        else:
            # The OpenProp STEP is a propeller solid, not a prepared open-water fluid domain.
            # Do not create a misleading volume mesh unless a real enclosure/fluid region exists.
            summary["volumeMeshSkippedReason"] = (
                "Watertight import/surface mesh passed, but volume meshing was not requested. "
                "For the prop-only STEP, a CFD-ready open-water volume mesh requires an enclosure/fluid-volume setup "
                "and rotating-domain labels."
            )

        record(summary, "mesh_check", lambda: session.tui.mesh.check_mesh())

        write_attempts = [
            ("write_mesh_tui", lambda: session.tui.file.write_mesh(str(mesh_path))),
            (
                "write_mesh_datamodel",
                lambda: session.meshing.File.WriteMesh(FileName=str(mesh_path)),
            ),
            (
                "write_case_datamodel",
                lambda: session.meshing.File.WriteCase(FileName=str(case_path)),
            ),
        ]
        if args.attempt_volume_mesh:
            volume_mesh_path = run_dir / "op_0057_volume_mesh.msh.h5"
            write_attempts.append(
                (
                    "write_volume_mesh_tui",
                    lambda volume_mesh_path=volume_mesh_path: session.tui.file.write_mesh(
                        str(volume_mesh_path)
                    ),
                )
            )
        for name, fn in write_attempts:
            record(summary, name, fn)

        summary["surfaceMeshExists"] = mesh_path.exists()
        summary["surfaceMeshBytes"] = mesh_path.stat().st_size if mesh_path.exists() else 0
        summary["caseExists"] = case_path.exists()
        summary["caseBytes"] = case_path.stat().st_size if case_path.exists() else 0

        volume_mesh_path = run_dir / "op_0057_volume_mesh.msh.h5"
        summary["volumeMeshExists"] = volume_mesh_path.exists()
        summary["volumeMeshBytes"] = volume_mesh_path.stat().st_size if volume_mesh_path.exists() else 0
        if args.attempt_volume_mesh:
            summary["success"] = bool(
                summary["importSuccess"]
                and summary["surfaceMeshSuccess"]
                and summary["volumeMeshSuccess"]
                and is_task_up_to_date(summary, "Generate the Surface Mesh")
                and is_task_up_to_date(summary, "Describe Geometry")
                and is_task_up_to_date(summary, "Update Boundaries")
                and is_task_up_to_date(summary, "Update Regions")
                and is_task_up_to_date(summary, "Generate the Volume Mesh")
            )
        else:
            summary["success"] = bool(
                summary["importSuccess"]
                and summary["surfaceMeshSuccess"]
                and is_task_up_to_date(summary, "Generate the Surface Mesh")
            )
        return 0 if summary["success"] else 1
    except Exception:
        summary["fatalTrace"] = traceback.format_exc()
        return 1
    finally:
        if session is not None:
            record(summary, "exit_fluent", lambda: session.exit())
        summary["surfaceMeshExists"] = mesh_path.exists()
        summary["surfaceMeshBytes"] = mesh_path.stat().st_size if mesh_path.exists() else 0
        summary["caseExists"] = case_path.exists()
        summary["caseBytes"] = case_path.stat().st_size if case_path.exists() else 0
        volume_mesh_path = run_dir / "op_0057_volume_mesh.msh.h5"
        summary["volumeMeshExists"] = volume_mesh_path.exists()
        summary["volumeMeshBytes"] = volume_mesh_path.stat().st_size if volume_mesh_path.exists() else 0
        summary["transcripts"] = [
            {"path": str(item), "textHead": read_text(item, 4000)}
            for item in sorted(run_dir.glob("*.trn"))
        ]
        write_summary(summary, summary_path)


if __name__ == "__main__":
    raise SystemExit(main())
