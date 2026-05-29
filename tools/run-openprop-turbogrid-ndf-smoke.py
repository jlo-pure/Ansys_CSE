import argparse
import json
import os
import shutil
import traceback
import xml.etree.ElementTree as ET


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "value": str(value)[:4000]})
        return True, value
    except Exception as exc:
        summary["steps"].append(
            {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        )
        summary["errors"].append(name)
        if fatal:
            raise
        return False, None


def text_or_none(element, path):
    found = element.find(path)
    if found is None or found.text is None:
        return None
    return found.text.strip()


def parse_ndf_metadata(path):
    root = ET.parse(path).getroot()
    flow_paths = []
    for flow_path in root.findall(".//flow-path"):
        flow_paths.append(
            {
                "name": text_or_none(flow_path, "flow-path-name"),
                "machineType": text_or_none(flow_path, "machine-type"),
                "hubDefinition": text_or_none(flow_path, "hub-definition"),
                "shroudDefinition": text_or_none(flow_path, "shroud-definition"),
                "inletDefinition": text_or_none(flow_path, "inlet-definition"),
                "outletDefinition": text_or_none(flow_path, "outlet-definition"),
            }
        )

    blades = []
    for blade in root.findall(".//blade"):
        blades.append(
            {
                "name": text_or_none(blade, "blade-name"),
                "reference": text_or_none(blade, "blade-reference"),
                "type": text_or_none(blade, "blade-type"),
                "numberBladeSet": text_or_none(blade, "number-blade-set"),
                "surfaceConstruction": text_or_none(blade, "surface-construction"),
                "thicknessConstruction": text_or_none(blade, "thickness-construction"),
                "profileCount": len(blade.findall(".//profile")),
            }
        )

    return {
        "rootTag": root.tag,
        "version": text_or_none(root, ".//general-information/version"),
        "modelName": text_or_none(root, ".//model-name"),
        "lengthUnit": text_or_none(root, ".//length-unit"),
        "angularUnit": text_or_none(root, ".//angular-unit"),
        "betaDefinition": text_or_none(root, ".//beta-definition"),
        "flowPaths": flow_paths,
        "blades": blades,
    }


def file_rows(path):
    rows = []
    if not os.path.isdir(path):
        return rows
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames.sort()
        filenames.sort()
        for filename in filenames:
            full_path = os.path.join(dirpath, filename)
            rel_path = os.path.relpath(full_path, path)
            try:
                size = os.path.getsize(full_path)
            except OSError:
                size = None
            rows.append({"relativePath": rel_path, "length": size})
    return rows


def parse_state_evidence(path):
    evidence = {
        "exists": os.path.exists(path),
        "inputMode": None,
        "cadSource": None,
        "cadGenerationTool": None,
        "geometryUnits": None,
        "hasGeometry": False,
        "hasBlade": False,
        "hasBladeSet": False,
    }
    if not evidence["exists"]:
        return evidence

    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for raw_line in handle:
            stripped = raw_line.strip()
            if stripped == "GEOMETRY:":
                evidence["hasGeometry"] = True
            elif stripped == "BLADE SET:":
                evidence["hasBladeSet"] = True
            elif stripped.startswith("BLADE:"):
                evidence["hasBlade"] = True
            elif stripped.startswith("Input Mode ="):
                evidence["inputMode"] = stripped.split("=", 1)[1].strip()
            elif stripped.startswith("CAD Source ="):
                evidence["cadSource"] = stripped.split("=", 1)[1].strip()
            elif stripped.startswith("CAD Generation Tool ="):
                evidence["cadGenerationTool"] = stripped.split("=", 1)[1].strip()
            elif stripped.startswith("Geometry Units ="):
                evidence["geometryUnits"] = stripped.split("=", 1)[1].strip()
    return evidence


def read_error_log(path):
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read().strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--ndf", required=True)
    parser.add_argument("--cfxtg", required=True)
    parser.add_argument("--cad-name", default="openprop_from_ndf.x_b")
    parser.add_argument("--state-name", default="openprop_turbogrid_ndf_state.tst")
    parser.add_argument("--summary-name", default="openprop_turbogrid_ndf_summary.json")
    parser.add_argument("--flowpath", default="")
    parser.add_argument("--bladerow", default="")
    parser.add_argument("--bladename", default="")
    args = parser.parse_args()

    os.makedirs(args.run_dir, exist_ok=True)
    ndf_source = os.path.abspath(args.ndf)
    ndf_run_path = os.path.join(args.run_dir, os.path.basename(ndf_source))
    cad_path = os.path.join(args.run_dir, args.cad_name)
    state_path = os.path.join(args.run_dir, args.state_name)
    summary_path = os.path.join(args.run_dir, args.summary_name)

    summary = {
        "runDir": args.run_dir,
        "ndfSource": ndf_source,
        "ndfRunPath": ndf_run_path,
        "cfxtg": args.cfxtg,
        "cadPath": cad_path,
        "statePath": state_path,
        "flowpath": args.flowpath,
        "bladerow": args.bladerow,
        "bladename": args.bladename,
        "steps": [],
        "errors": [],
        "success": False,
    }

    pytg = None
    try:
        record(summary, "copy_ndf_to_run_dir", lambda: shutil.copy2(ndf_source, ndf_run_path), fatal=True)
        record(summary, "parse_ndf_metadata", lambda: summary.update({"ndfMetadata": parse_ndf_metadata(ndf_run_path)}), fatal=True)

        from ansys.turbogrid.core import launch_turbogrid

        os.chdir(args.run_dir)
        _, pytg = record(
            summary,
            "launch_turbogrid",
            lambda: launch_turbogrid(
                turbogrid_path=args.cfxtg,
                log_filename_suffix="_openprop_tg_ndf",
            ),
            fatal=True,
        )
        import_ok, read_result = record(
            summary,
            "read_ndf",
            lambda: pytg.read_ndf(
                ndf_run_path,
                cad_path,
                args.flowpath,
                args.bladerow,
                args.bladename,
            ),
            fatal=False,
        )
        summary["readNdfResult"] = str(read_result)[:4000]

        if import_ok:
            record(summary, "query_valid_topology_choices", lambda: pytg.query_valid_topology_choices())
            record(summary, "save_state", lambda: pytg.save_state(state_path))
            record(summary, "query_mesh_statistics_ALL", lambda: pytg.query_mesh_statistics("ALL"))

        summary["cadExists"] = os.path.exists(cad_path)
        summary["stateExists"] = os.path.exists(state_path)
        summary["cfxtgErrorLog"] = read_error_log(os.path.join(args.run_dir, "cfxtg_error.log"))
        summary["cadGenerationError"] = "CAD generation" in summary["cfxtgErrorLog"]
        summary["stateEvidence"] = parse_state_evidence(state_path)
        summary["profileStateImported"] = bool(
            import_ok
            and summary["stateExists"]
            and summary["stateEvidence"].get("hasGeometry")
            and summary["stateEvidence"].get("hasBlade")
        )
        summary["cadGatePassed"] = bool(summary["profileStateImported"] and summary["cadExists"] and not summary["cadGenerationError"])
        summary["success"] = summary["cadGatePassed"]
        return 0 if summary["success"] else 1
    except Exception:
        summary["fatalTrace"] = traceback.format_exc()
        return 1
    finally:
        if pytg is not None:
            try:
                pytg.quit()
            except Exception as exc:
                summary["quitError"] = repr(exc)
        summary["files"] = file_rows(args.run_dir)
        with open(summary_path, "w", encoding="utf-8") as handle:
            json.dump(summary, handle, indent=2)
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
