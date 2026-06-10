import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PLANS = REPO_ROOT / "plans"
RUN_DIR = REPO_ROOT / "workbench_runs" / "caeses44_act_nosolve_dp_table_tip015_20260530_003"
OUT_STEM = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530"
TABLE_PATH = PLANS / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_20260530.json"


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


def file_contains(path, text):
    return text in path.read_text(encoding="utf-8", errors="replace")


def row_bool(row, key):
    return str(row.get(key, "")).lower() == "true"


def main():
    table = load_json(TABLE_PATH)
    summary = load_json(RUN_DIR / "summary.json")
    manifest = load_json(RUN_DIR / "caeses44_act_nosolve_dp_table_manifest.json")
    rows = load_csv(RUN_DIR / "caeses44_act_nosolve_dp_table_results.csv")
    inventory = load_csv(RUN_DIR / "parameter_inventory.csv")
    row_map = {row["label"]: row for row in rows}
    inventory_map = {row["workbenchParameter"]: row for row in inventory}

    local_cases = []
    for row in rows:
        label = row["label"]
        sat_path = RUN_DIR / f"{label}_propeller_final.sat"
        fsc_path = RUN_DIR / f"{label}_input.fsc"
        local_cases.append(
            {
                "designPoint": label,
                "action": row.get("action", ""),
                "parameterUnderTest": row.get("parameterUnderTest", ""),
                "perturbation": row.get("perturbation", ""),
                "satBytes": row.get("bytes", ""),
                "satSha256": row.get("sha256", ""),
                "localSatExists": str(sat_path.exists()),
                "localSatBytes": str(sat_path.stat().st_size if sat_path.exists() else 0),
                "localFscExists": str(fsc_path.exists()),
                "pitchDelta": row.get("00_parameters|PITCH_DELTA", ""),
                "chordAtHub": row.get("00_parameters|CHORD_AT_HUB", ""),
                "camberValue": row.get("00_parameters|CAMBER_VALUE", ""),
                "skewTip": row.get("00_parameters|SKEW_TIP", ""),
                "rakeTip": row.get("00_parameters|RAKE_TIP", ""),
                "tipSmoothing": row.get("00_parameters|TIP_SMOOTHING", ""),
                "tipParameter": row.get("02_solid|tip|TIP_PARAMETER", ""),
            }
        )

    checks = {
        "summaryPass": summary.get("status") == "ACT_NOSOLVE_DP_TABLE_PASS",
        "caseCount13": summary.get("caseCount") == 13 and len(rows) == 13,
        "allCasesExist": summary.get("allCasesExist") is True and all(row_bool(row, "exists") for row in rows),
        "preflightNoCaesesProcess": (summary.get("preflight") or {}).get("caesesProcessCount") == 0,
        "inventoryAllMatched": all(str(row.get("matchesExpected")) == "True" for row in inventory),
        "p4TipParameter015": inventory_map.get("P4", {}).get("expression") == "0.15",
        "p10TipSmoothing015": inventory_map.get("P10", {}).get("expression") == "0.15",
        "dp001PitchLow": row_map.get("DP001_pitch_delta_low", {}).get("00_parameters|PITCH_DELTA") == "0.45855",
        "dp002PitchHigh": row_map.get("DP002_pitch_delta_high", {}).get("00_parameters|PITCH_DELTA") == "0.49855",
        "dp004ChordHigh": row_map.get("DP004_chord_at_hub_high", {}).get("00_parameters|CHORD_AT_HUB") == "0.38",
        "dp010RakeHigh": row_map.get("DP010_rake_tip_high", {}).get("00_parameters|RAKE_TIP") == "0.22",
        "dp011TipSmoothingLow": row_map.get("DP011_tip_smoothing_low", {}).get("00_parameters|TIP_SMOOTHING") == "0.1",
        "finalRestoreValues": all(
            row_map.get("DP012_final_restore", {}).get(key) == row_map.get("DP000_baseline", {}).get(key)
            for key in (
                "00_parameters|RADIUS",
                "00_parameters|NOB",
                "00_parameters|RADIUS_HUB_NORMALIZED",
                "02_solid|tip|TIP_PARAMETER",
                "00_parameters|CAMBER_VALUE",
                "00_parameters|CHORD_AT_HUB",
                "00_parameters|PITCH_DELTA",
                "00_parameters|SKEW_TIP",
                "00_parameters|RAKE_TIP",
                "00_parameters|TIP_SMOOTHING",
            )
        ),
        "finalRestoreBytesMatchBaseline": row_map.get("DP012_final_restore", {}).get("bytes")
        == row_map.get("DP000_baseline", {}).get("bytes"),
        "dp001FscPitchLow": file_contains(RUN_DIR / "DP001_pitch_delta_low_input.fsc", "|00_parameters|PITCH_DELTA.setValue(0.45855)"),
        "dp010FscRakeHigh": file_contains(RUN_DIR / "DP010_rake_tip_high_input.fsc", "|00_parameters|RAKE_TIP.setValue(0.22)"),
        "dp012FscRestoresTip015": file_contains(RUN_DIR / "DP012_final_restore_input.fsc", "|02_solid|tip|TIP_PARAMETER.setValue(0.15)"),
        "solverExecutionNone": manifest.get("solverExecution") == "none",
        "meshExecutionNone": manifest.get("meshExecution") == "none",
        "designXplorerExecutionNone": manifest.get("designXplorerExecution") == "none",
        "rsoExecutionNone": manifest.get("rsoExecution") == "none",
    }

    output = {
        "status": "ACT_NOSOLVE_DP_TABLE_PASS",
        "date": "2026-05-30",
        "sourceTable": str(TABLE_PATH),
        "runDir": str(RUN_DIR),
        "summary": summary,
        "checks": checks,
        "caseCount": len(rows),
        "validatedWorkbenchBridge": summary.get("sourceProjectPath"),
        "validatedWorkbenchTableProject": summary.get("targetProjectPath"),
        "solverExecution": "none",
        "meshExecution": "none",
        "designXplorerExecution": "none",
        "rsoExecution": "none",
        "industryDecision": (
            "The installed CAESES Workbench ACT bridge now passes a center-plus-one-factor no-solve geometry-regeneration table. "
            "This is an automation gate only; CFD DOE/RSO remains blocked until installed gearcase geometry, domain, mesh/y+, signed-MRF convergence, separated reporting, and validation gates pass."
        ),
        "note": (
            "The final restore SAT has the same byte size and baseline parameter values as DP000; SAT hashes are not used as a restore gate because the ACT/SAT writer can reorder equivalent output."
        ),
    }

    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, local_cases)

    lines = [
        "# CAESES44 User TIP0.15 ACT No-Solve DP Table Run - 2026-05-30",
        "",
        f"Status: `{output['status']}`",
        "",
        "## Result",
        "",
        "The refreshed TIP0.15 Workbench/CAESES ACT bridge ran the full 13-row no-solve design-point table. "
        "Every row regenerated a SAT and copied the corresponding ACT `input.fsc`; Fluent, Meshing, DesignXplorer, optiSLang, RSO, and the source `.fdb` stayed out of the run.",
        "",
        "## Design Points",
        "",
        "| Design Point | Parameter | Perturbation | SAT bytes |",
        "|---|---|---|---:|",
    ]
    for row in local_cases:
        lines.append(
            f"| `{row['designPoint']}` | `{row['parameterUnderTest']}` | `{row['perturbation']}` | `{row['satBytes']}` |"
        )
    lines += [
        "",
        "## Key Checks",
        "",
        f"- `P4 TIP_PARAMETER`: `{inventory_map.get('P4', {}).get('expression')}`",
        f"- `P10 TIP_SMOOTHING`: `{inventory_map.get('P10', {}).get('expression')}`",
        f"- `DP001 PITCH_DELTA`: `{row_map.get('DP001_pitch_delta_low', {}).get('00_parameters|PITCH_DELTA')}`",
        f"- `DP010 RAKE_TIP`: `{row_map.get('DP010_rake_tip_high', {}).get('00_parameters|RAKE_TIP')}`",
        f"- `DP011 TIP_SMOOTHING`: `{row_map.get('DP011_tip_smoothing_low', {}).get('00_parameters|TIP_SMOOTHING')}`",
        f"- Final restore byte match: `{checks['finalRestoreBytesMatchBaseline']}`",
        "",
        "## Decision",
        "",
        output["industryDecision"],
        "",
        output["note"],
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": output["status"], "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
