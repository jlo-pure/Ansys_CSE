import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
DP_TABLE_PATH = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_20260530.json"
MANIFEST_PATH = PLANS / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_GATE_20260530"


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


def md_cell(value):
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def scalar(value):
    if isinstance(value, float):
        return f"{value:.14g}"
    return str(value)


def main():
    table = load_json(DP_TABLE_PATH)
    manifest = load_json(MANIFEST_PATH)
    wb_map = table["workbenchParameterMap"]

    readback_rows = []
    for item in wb_map:
        baseline = item["baseline"]
        readback_rows.append(
            {
                "workbenchParameter": item["workbenchParameter"],
                "caesesPath": item["caesesPath"],
                "name": item["name"],
                "expectedExpression": scalar(baseline),
                "expectedNumericValue": scalar(baseline),
                "statusIfDifferent": "abort_refresh_act_bridge",
                "note": "No-solve readback must match the installed DOE manifest before any design-point table is run.",
            }
        )

    artifact_rows = [
        {
            "artifact": "parameter_inventory_before.csv",
            "required": "true",
            "purpose": "Raw Workbench parameter inventory before any update.",
            "passCriteria": "All expected CAESES parameters P1-P10 are present and mapped to the expected paths.",
        },
        {
            "artifact": "baseline_propeller_final.sat",
            "required": "true",
            "purpose": "Baseline CAESES ACT SAT regeneration proof.",
            "passCriteria": "File exists, non-empty, and downstream ANSYS Geometry cell points to this SAT.",
        },
        {
            "artifact": "baseline_input.fsc",
            "required": "true",
            "purpose": "CAESES command file emitted by the ACT app.",
            "passCriteria": "Contains current baseline values including TIP_PARAMETER=0.15 and TIP_SMOOTHING=0.15.",
        },
        {
            "artifact": "final_parameter_inventory_after.csv",
            "required": "true",
            "purpose": "Raw Workbench parameter inventory after restore/save.",
            "passCriteria": "Expressions still match the baseline manifest after the no-solve refresh.",
        },
        {
            "artifact": "readback_summary.json",
            "required": "true",
            "purpose": "Machine-readable gate result.",
            "passCriteria": "status is ACT_NOSOLVE_READBACK_PASS before the DP table can be run.",
        },
    ]

    guard = {
        "mustCopyWorkbenchProjectBeforeRun": True,
        "mustNotUpdateMeshOrFluent": True,
        "mustNotRunDesignXplorerOptislangOrRso": True,
        "mustNotModifySourceFdb": True,
        "mustLeaveExistingWorkbenchProcessesUntouched": True,
        "abortIfCaesesProcessOpenOnSourceFdb": True,
        "abortIfTipParameterReadbackIsLegacy005": True,
        "abortIfAnyExpectedParameterMissing": True,
        "abortIfSatDoesNotRegenerate": True,
    }

    output = {
        "status": "ACT_NOSOLVE_READBACK_GATE_READY_NOT_RUN",
        "date": "2026-05-30",
        "sourceManifest": str(MANIFEST_PATH),
        "sourceNoSolveTable": str(DP_TABLE_PATH),
        "sourceProject": table["sourceProject"],
        "workbenchProject": table["workbenchProject"],
        "readyForSolverDoeRso": False,
        "readyForDesignPointTable": False,
        "readyAfterReadbackPasses": True,
        "solverExecution": "none",
        "expectedParameterReadback": readback_rows,
        "requiredArtifacts": artifact_rows,
        "executionGuard": guard,
        "passStatus": "ACT_NOSOLVE_READBACK_PASS",
        "failStatus": "ACT_NOSOLVE_READBACK_FAIL_REFRESH_ACT_BRIDGE",
        "nextIfPass": "Run the 13-row no-solve design-point table on the copied Workbench project only.",
        "nextIfFail": "Refresh the installed CAESES ACT bridge from the current CAESES source before any parameter sweep.",
        "industryDecision": (
            "A no-solve readback gate is the correct next Workbench step because it proves the installed ACT parameter map, "
            "SAT regeneration, and baseline restore behavior before mixing geometry automation with CFD convergence or response-surface ranking."
        ),
        "installedOutboardDecision": (
            "The smooth outboard nose cone should remain a separate stationary gearcase_wall export and is not part of prop shaft torque or prop-only KT/KQ."
        ),
        "upstreamStatuses": {
            "dpTableStatus": table["status"],
            "manifestStatus": manifest["status"],
        },
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, readback_rows)

    lines = [
        "# CAESES44 User TIP0.15 ACT No-Solve Readback Gate - 2026-05-30",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Purpose",
        "",
        output["industryDecision"],
        "",
        "This gate must not launch Fluent, update Meshing, run DesignXplorer, run optiSLang, or start RSO. It is Workbench/CAESES ACT geometry readback and SAT regeneration only.",
        "",
        "## Guard",
        "",
        "- Copy the Workbench project before running the gate.",
        "- Do not modify `C:\\caeses\\propeller.fdb` from this gate.",
        "- Leave existing user Workbench processes untouched.",
        "- Abort if CAESES is editing the source `.fdb`.",
        "- Abort if any expected Workbench CAESES parameter is missing.",
        "- Abort if `P4 TIP_PARAMETER` reads `0.05`; the current installed manifest expects `0.15`.",
        "- Abort if the baseline SAT does not regenerate or the downstream ANSYS Geometry cell does not refresh to that SAT.",
        "",
        "## Expected Readback",
        "",
        "| Workbench | CAESES parameter | Expected |",
        "|---|---|---:|",
    ]
    for row in readback_rows:
        lines.append(
            f"| `{row['workbenchParameter']}` | `{md_cell(row['caesesPath'])}` / `{row['name']}` | `{row['expectedExpression']}` |"
        )
    lines += [
        "",
        "## Required Evidence",
        "",
        "| Artifact | Purpose | Pass Criteria |",
        "|---|---|---|",
    ]
    for row in artifact_rows:
        lines.append(f"| `{row['artifact']}` | {row['purpose']} | {row['passCriteria']} |")
    lines += [
        "",
        "## Installed Outboard Note",
        "",
        output["installedOutboardDecision"],
        "",
        "## Next Outcomes",
        "",
        f"- Pass: `{output['nextIfPass']}`",
        f"- Fail: `{output['nextIfFail']}`",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")

    print(
        json.dumps(
            {
                "status": output["status"],
                "json": str(json_path),
                "csv": str(csv_path),
                "md": str(md_path),
                "rows": len(readback_rows),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
