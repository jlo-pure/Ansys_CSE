import argparse
import inspect
import json
import os
import traceback

from ansys.turbogrid.core import launch_turbogrid


NEEDLES = (
    "mesh",
    "boundary",
    "layer",
    "wall",
    "near",
    "first",
    "element",
    "offset",
    "vertex",
    "yplus",
    "y plus",
    "y+",
    "tip",
    "shroud",
    "blade",
)


def is_relevant(text):
    low = str(text or "").lower()
    return any(needle in low for needle in NEEDLES)


def safe(label, fn):
    try:
        return {"ok": True, "value": fn()}
    except BaseException as exc:
        return {"ok": False, "error": repr(exc), "trace": traceback.format_exc()}


def signature(obj):
    try:
        return str(inspect.signature(obj))
    except BaseException as exc:
        return "ERR:" + repr(exc)


def short(value, limit=3000):
    text = str(value)
    if len(text) <= limit:
        return text
    return text[:limit] + "...<truncated>"


def collect_relevant_definition(type_name, definition):
    text = json.dumps(definition, default=str)
    if not is_relevant(type_name) and not is_relevant(text):
        return None
    relevant_params = {}
    if isinstance(definition, dict):
        for key, value in definition.items():
            if is_relevant(key) or is_relevant(value):
                relevant_params[key] = value
    return {
        "type": type_name,
        "definition": relevant_params if relevant_params else definition,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--bg-dir", required=True)
    parser.add_argument("--cfxtg", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    os.makedirs(args.run_dir, exist_ok=True)
    os.chdir(args.run_dir)
    report = {"run_dir": args.run_dir, "bg_dir": args.bg_dir}
    pytg = None
    try:
        pytg = launch_turbogrid(turbogrid_path=args.cfxtg, log_filename_suffix="_rules_probe")
        pytg.read_inf(os.path.join(args.bg_dir, "BG.inf"))
        report["pytg_methods"] = {
            name: signature(getattr(pytg, name))
            for name in (
                "get_rules",
                "get_state",
                "read_state",
                "save_state",
                "send_ccl",
                "set_obj_param",
                "get_object_param",
                "perform_action",
                "perform_action_with_object_params",
                "perform_action_with_target",
            )
            if hasattr(pytg, name)
        }

        rules_result = safe("get_rules", pytg.get_rules)
        report["get_rules"] = {
            "ok": rules_result["ok"],
            "length": len(rules_result.get("value") or "") if rules_result["ok"] else 0,
            "error": rules_result.get("error"),
        }
        if rules_result["ok"]:
            rules_text = rules_result["value"]
            rules_path = os.path.join(args.run_dir, "pyturbogrid_rules.ccl")
            with open(rules_path, "w", encoding="utf-8", errors="replace") as handle:
                handle.write(rules_text)
            report["rules_path"] = rules_path
            report["rules_needles"] = [
                {"line": index, "text": line[:500]}
                for index, line in enumerate(rules_text.splitlines(), start=1)
                if is_relevant(line)
            ][:1000]

            parser_result = safe(
                "parse_rules",
                lambda: __import__(
                    "ansys.turbogrid.api.CCL.ccl_rules_parser",
                    fromlist=["CCLRulesParser"],
                ).CCLRulesParser(rules_text),
            )
            if parser_result["ok"]:
                rules_parser = parser_result["value"]
                process_result = safe("process_rules", lambda: rules_parser.process(rules_text))
                report["parser_process"] = {
                    "ok": process_result["ok"],
                    "value": process_result.get("value"),
                    "error": process_result.get("error"),
                }
                type_result = safe("get_object_type_list", rules_parser.get_object_type_list)
                if type_result["ok"]:
                    types = type_result["value"]
                    report["object_type_count"] = len(types)
                    report["relevant_object_types"] = [item for item in types if is_relevant(item)]
                    definitions = []
                    for type_name in types:
                        definition_result = safe(
                            "get_object_definition",
                            lambda type_name=type_name: rules_parser.get_object_definition(type_name),
                        )
                        if not definition_result["ok"]:
                            continue
                        relevant = collect_relevant_definition(type_name, definition_result["value"])
                        if relevant:
                            definitions.append(relevant)
                    report["relevant_definitions"] = definitions[:300]
                else:
                    report["object_type_error"] = type_result.get("error")
            else:
                report["parser_import_error"] = parser_result.get("error")

        state_result = safe("get_state", pytg.get_state)
        report["get_state"] = {
            "ok": state_result["ok"],
            "length": len(state_result.get("value") or "") if state_result["ok"] else 0,
            "error": state_result.get("error"),
        }
        if state_result["ok"]:
            state_text = state_result["value"]
            state_path = os.path.join(args.run_dir, "pyturbogrid_state_from_get_state.ccl")
            with open(state_path, "w", encoding="utf-8", errors="replace") as handle:
                handle.write(state_text)
            report["state_path"] = state_path
            report["state_needles"] = [
                {"line": index, "text": line[:500]}
                for index, line in enumerate(state_text.splitlines(), start=1)
                if is_relevant(line)
            ][:1000]

        return 0
    except BaseException as exc:
        report["fatal_error"] = repr(exc)
        report["fatal_trace"] = traceback.format_exc()
        return 1
    finally:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, default=str)
        if pytg:
            try:
                pytg.quit()
            except BaseException:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
