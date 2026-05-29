import argparse
import importlib
import inspect
import json
import pkgutil


KEYWORDS = (
    "yplus",
    "y_plus",
    "y+",
    "boundary",
    "layer",
    "mesh",
    "size",
    "tip",
    "first",
    "offset",
    "vertex",
    "ccl",
    "object",
    "param",
)


def is_relevant(name, doc):
    text = f"{name}\n{doc or ''}".lower()
    return any(keyword in text for keyword in KEYWORDS)


def safe_signature(obj):
    try:
        return str(inspect.signature(obj))
    except Exception as exc:
        return "ERR:" + repr(exc)


def short_doc(obj, limit=500):
    try:
        doc = inspect.getdoc(obj) or ""
    except Exception:
        doc = ""
    return doc[:limit]


def collect_module_members(module_name):
    result = {"module": module_name, "functions": [], "classes": []}
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:
        result["import_error"] = repr(exc)
        return result

    for name, member in inspect.getmembers(module):
        if inspect.isfunction(member) and is_relevant(name, short_doc(member)):
            result["functions"].append(
                {"name": name, "signature": safe_signature(member), "doc": short_doc(member)}
            )
        elif inspect.isclass(member) and is_relevant(name, short_doc(member)):
            class_entry = {
                "name": name,
                "module": getattr(member, "__module__", ""),
                "doc": short_doc(member),
                "methods": [],
            }
            for method_name, method in inspect.getmembers(member):
                if method_name.startswith("__"):
                    continue
                if (inspect.isfunction(method) or inspect.ismethod(method)) and is_relevant(
                    method_name, short_doc(method)
                ):
                    class_entry["methods"].append(
                        {
                            "name": method_name,
                            "signature": safe_signature(method),
                            "doc": short_doc(method),
                        }
                    )
            result["classes"].append(class_entry)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--max-modules", type=int, default=80)
    args = parser.parse_args()

    import ansys.turbogrid.core as core

    modules = ["ansys.turbogrid.core"]
    package = importlib.import_module("ansys.turbogrid")
    for info in pkgutil.walk_packages(package.__path__, package.__name__ + "."):
        modules.append(info.name)
        if len(modules) >= args.max_modules:
            break

    report = {
        "core_file": getattr(core, "__file__", ""),
        "core_version": getattr(core, "__version__", ""),
        "modules_scanned": modules,
        "matches": [collect_module_members(module_name) for module_name in modules],
    }
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps({"out": args.out, "module_count": len(modules)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
