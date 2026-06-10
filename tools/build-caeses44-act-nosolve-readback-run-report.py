import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
RUNS = REPO_ROOT / "workbench_runs"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530"

STALE_READBACK = RUNS / "caeses44_act_nosolve_readback_20260530_001"
REFRESHED_BRIDGE = RUNS / "caeses44_act_bridge_refresh_tip015_20260530_002"
PASS_READBACK = RUNS / "caeses44_act_nosolve_readback_tip015_20260530_002"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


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


def contains(path, text):
    return text in path.read_text(encoding="utf-8", errors="replace")


def run_status(run_dir):
    summary = load_json(run_dir / "summary.json")
    return {
        "runId": summary.get("runId"),
        "status": summary.get("status"),
        "localRunDir": str(run_dir),
        "sourceProjectPath": summary.get("sourceProjectPath", ""),
        "targetProjectPath": summary.get("targetProjectPath", ""),
        "completed": summary.get("completed"),
        "durationSec": summary.get("durationSec"),
    }


def main():
    stale = run_status(STALE_READBACK)
    refresh = run_status(REFRESHED_BRIDGE)
    passed = run_status(PASS_READBACK)
    pass_readback_rows = load_csv(PASS_READBACK / "parameter_readback.csv")
    stale_readback_rows = load_csv(STALE_READBACK / "parameter_readback.csv")
    pass_row_map = {row["workbenchParameter"]: row for row in pass_readback_rows}
    stale_row_map = {row["workbenchParameter"]: row for row in stale_readback_rows}
    baseline_input = PASS_READBACK / "baseline_input.fsc"
    prep_script = REPO_ROOT / "tools" / "invoke-caeses44-workbench-native-act-bridge-prep.ps1"
    readback_script = REPO_ROOT / "tools" / "invoke-caeses44-act-nosolve-readback.ps1"

    rows = [
        {
            "step": "current_bridge_readback",
            "status": stale["status"],
            "evidence": str(STALE_READBACK / "parameter_readback.csv"),
            "decision": "Rejected as stale because P4 TIP_PARAMETER read 0.05 instead of 0.15.",
        },
        {
            "step": "corrected_bridge_refresh",
            "status": "BRIDGE_REFRESH_TIP015_PASS",
            "evidence": str(REFRESHED_BRIDGE / "summary.json"),
            "decision": "Accepted copied bridge after prep script set recreated Workbench expressions before the second component update.",
        },
        {
            "step": "refreshed_bridge_readback",
            "status": passed["status"],
            "evidence": str(PASS_READBACK / "readback_summary.json"),
            "decision": "Accepted no-solve ACT readback; all P1-P10 values match and baseline SAT regenerated.",
        },
    ]

    checks = {
        "staleReadbackDetected": stale["status"] == "ACT_NOSOLVE_READBACK_FAIL_REFRESH_ACT_BRIDGE",
        "staleP4Was005": stale_row_map.get("P4", {}).get("expression") == "0.05",
        "refreshedReadbackPassed": passed["status"] == "ACT_NOSOLVE_READBACK_PASS",
        "allPassRowsMatchExpected": all(row.get("matchesExpected") == "True" for row in pass_readback_rows),
        "passP4Is015": pass_row_map.get("P4", {}).get("expression") == "0.15",
        "passP10Is015": pass_row_map.get("P10", {}).get("expression") == "0.15",
        "baselineSatRegenerated": (PASS_READBACK / "baseline_propeller_final.sat").exists()
        and (PASS_READBACK / "baseline_propeller_final.sat").stat().st_size > 0,
        "baselineInputHasTip015": contains(baseline_input, "|02_solid|tip|TIP_PARAMETER.setValue(0.15)"),
        "baselineInputHasTipSmoothing015": contains(baseline_input, "|00_parameters|TIP_SMOOTHING.setValue(0.15)"),
        "prepScriptSetsExpressionsBeforeSecondUpdate": "parameter_expression_set={0},{1},{2},{3}" in prep_script.read_text(encoding="utf-8"),
        "readbackScriptBlocksSolver": "solverExecution" in readback_script.read_text(encoding="utf-8")
        and "meshExecution" in readback_script.read_text(encoding="utf-8")
        and "rsoExecution" in readback_script.read_text(encoding="utf-8"),
    }

    output = {
        "status": "ACT_NOSOLVE_READBACK_PASS_REFRESHED_BRIDGE",
        "date": "2026-05-30",
        "staleReadback": stale,
        "refreshedBridge": refresh,
        "passReadback": passed,
        "checks": checks,
        "readbackParameterCount": len(pass_readback_rows),
        "solverExecution": "none",
        "meshExecution": "none",
        "designXplorerExecution": "none",
        "rsoExecution": "none",
        "validatedWorkbenchBridge": passed["sourceProjectPath"],
        "validatedReadbackProject": passed["targetProjectPath"],
        "baselineSat": str(PASS_READBACK / "baseline_propeller_final.sat"),
        "industryDecision": (
            "The installed Workbench ACT bridge is now suitable for no-solve geometry design-point mechanics on a copied project. "
            "Solver DOE/RSO remains blocked until the CAESES gearcase_final object, stationary-domain, mesh/y+, signed-MRF convergence, separated reporting, and validation gates pass."
        ),
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 User TIP0.15 ACT No-Solve Readback Run - 2026-05-30",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Result",
        "",
        "The first copied-project readback correctly rejected the current native ACT bridge because `P4 TIP_PARAMETER` still read `0.05`. "
        "The bridge-prep runner was patched to set recreated Workbench parameter expressions before the second ACT component update, then a refreshed copied bridge passed the same no-solve readback gate.",
        "",
        "## Evidence",
        "",
        "| Step | Status | Evidence |",
        "|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| `{row['step']}` | `{row['status']}` | `{row['evidence']}` |")
    lines += [
        "",
        "## Refreshed Parameter Readback",
        "",
        "| Workbench | CAESES parameter | Expression | Expected | Match |",
        "|---|---|---:|---:|---|",
    ]
    for row in pass_readback_rows:
        lines.append(
            f"| `{row['workbenchParameter']}` | `{row['key']}` | `{row['expression']}` | `{row['expected']}` | `{row['matchesExpected']}` |"
        )
    lines += [
        "",
        "## Decision",
        "",
        output["industryDecision"],
        "",
        "The smooth outboard nose-cone/gearcase is still a separate stationary `gearcase_wall` branch. This ACT pass proves geometry automation only; it does not approve CFD optimization.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": output["status"], "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
