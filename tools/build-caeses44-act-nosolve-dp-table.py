import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
MANIFEST_PATH = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_20260530"


WORKBENCH_MAP = [
    ("P1", "RADIUS", "|00_parameters|RADIUS"),
    ("P2", "NOB", "|00_parameters|NOB"),
    ("P3", "RADIUS_HUB_NORMALIZED", "|00_parameters|RADIUS_HUB_NORMALIZED"),
    ("P4", "TIP_PARAMETER", "|02_solid|tip|TIP_PARAMETER"),
    ("P5", "CAMBER_VALUE", "|00_parameters|CAMBER_VALUE"),
    ("P6", "CHORD_AT_HUB", "|00_parameters|CHORD_AT_HUB"),
    ("P7", "PITCH_DELTA", "|00_parameters|PITCH_DELTA"),
    ("P8", "SKEW_TIP", "|00_parameters|SKEW_TIP"),
    ("P9", "RAKE_TIP", "|00_parameters|RAKE_TIP"),
    ("P10", "TIP_SMOOTHING", "|00_parameters|TIP_SMOOTHING"),
]


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def scalar(value):
    if value == "":
        return ""
    if isinstance(value, float):
        return f"{value:.14g}"
    return str(value)


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def build_row(label, action, parameter, perturbation, values, note):
    row = {
        "designPoint": label,
        "action": action,
        "solverExecution": "none",
        "geometryRefresh": "Workbench CAESES ACT geometry only",
        "parameterUnderTest": parameter,
        "perturbation": perturbation,
        "note": note,
    }
    for wb, name, _path in WORKBENCH_MAP:
        row[f"{wb}_{name}"] = scalar(values[name])
    return row


def main():
    manifest = load_json(MANIFEST_PATH)
    params = {item["name"]: item for item in manifest["parameters"]}

    baseline = {name: params[name]["baseline"] for _wb, name, _path in WORKBENCH_MAP}
    rows = [
        build_row(
            "DP000_baseline",
            "readback_and_regenerate",
            "",
            "baseline",
            baseline,
            "Baseline readback and SAT regeneration only; no solver update.",
        )
    ]

    candidate_names = [
        "PITCH_DELTA",
        "CHORD_AT_HUB",
        "CAMBER_VALUE",
        "SKEW_TIP",
        "RAKE_TIP",
        "TIP_SMOOTHING",
    ]
    dp_index = 1
    for name in candidate_names:
        item = params[name]
        for side, key in (("low", "firstProofLow"), ("high", "firstProofHigh")):
            value = item.get(key, "")
            if value == "":
                continue
            if scalar(value) == scalar(item["baseline"]):
                continue
            values = dict(baseline)
            values[name] = value
            rows.append(
                build_row(
                    f"DP{dp_index:03d}_{name.lower()}_{side}",
                    "single_factor_geometry_regen",
                    name,
                    side,
                    values,
                    f"One-factor {side} perturbation from installed DOE manifest first-proof bounds.",
                )
            )
            dp_index += 1

    rows.append(
        build_row(
            f"DP{dp_index:03d}_final_restore",
            "restore_baseline",
            "",
            "baseline_restore",
            baseline,
            "Restore all Workbench parameters to the baseline after no-solve geometry checks.",
        )
    )

    guard = {
        "mustNotSolve": True,
        "mustCopyWorkbenchProjectBeforeRun": True,
        "mustConfirmNoOpenCaesesEditingSourceFdb": True,
        "mustConfirmWorkbenchReadbackMatchesManifest": True,
        "abortIfTipParameterReadbackIsLegacy005": True,
        "legacyRisk": (
            "Earlier native bridge evidence recorded P4/TIP_PARAMETER=0.05, while the current installed manifest expects 0.15. "
            "If Workbench readback still shows 0.05, refresh the ACT bridge from the current CAESES source before running this table."
        ),
    }

    output = {
        "status": "ACT_NOSOLVE_DP_TABLE_READY_READBACK_REQUIRED",
        "date": "2026-05-30",
        "sourceManifest": str(MANIFEST_PATH),
        "sourceProject": manifest["sourceProject"],
        "workbenchProject": manifest["currentWorkbenchBridge"],
        "rowCount": len(rows),
        "solverExecution": "none",
        "readyForWorkbenchRun": False,
        "readyAfterReadbackPasses": True,
        "workbenchParameterMap": [
            {"workbenchParameter": wb, "name": name, "caesesPath": path, "baseline": baseline[name]}
            for wb, name, path in WORKBENCH_MAP
        ],
        "designPointRows": rows,
        "executionGuard": guard,
        "blockedParameters": [
            "GEARCASE_NOSE_LENGTH",
            "GEARCASE_TIP_RADIUS",
            "GEARCASE_BLEND_LENGTH",
        ],
        "industryDecision": (
            "Use a center-plus-one-factor no-solve Workbench table first. This proves ACT parameter regeneration and restore behavior "
            "without mixing geometry automation risk with CFD convergence or response-surface ranking."
        ),
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 User TIP0.15 ACT No-Solve Design-Point Table - 2026-05-30",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Decision",
        "",
        output["industryDecision"],
        "",
        "This table is for Workbench/CAESES ACT regeneration only. It must not update Fluent, mesh, DesignXplorer, optiSLang, or RSO.",
        "",
        "## Execution Guard",
        "",
        "- Copy the Workbench project before running the table.",
        "- Confirm CAESES is not editing the source `.fdb`.",
        "- Confirm Workbench parameter readback matches this manifest before updating design points.",
        "- Abort and refresh the ACT bridge if `P4 TIP_PARAMETER` reads `0.05`; the current installed manifest expects `0.15`.",
        "",
        "## Workbench Parameter Map",
        "",
        "| Workbench | CAESES parameter | Baseline |",
        "|---|---|---:|",
    ]
    for wb, name, path in WORKBENCH_MAP:
        lines.append(f"| `{wb}` | `{md_cell(path)}` / `{name}` | `{scalar(baseline[name])}` |")
    lines += [
        "",
        "## Design-Point Rows",
        "",
        f"Rows: `{len(rows)}`",
        "",
        "| Design Point | Action | Parameter | Perturbation | Solver |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| `{row['designPoint']}` | `{row['action']}` | `{row['parameterUnderTest']}` | `{row['perturbation']}` | `{row['solverExecution']}` |"
        )
    lines += [
        "",
        "Blocked from this table until the dedicated stationary gearcase object exists: `GEARCASE_NOSE_LENGTH`, `GEARCASE_TIP_RADIUS`, and `GEARCASE_BLEND_LENGTH`.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": output["status"], "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
