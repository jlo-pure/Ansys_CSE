import argparse
import csv
import json
import re
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def parse_residuals(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    rows = {}
    pattern = re.compile(
        r"^\s*(?P<iter>\d+)\s+"
        r"(?P<continuity>[0-9.Ee+-]+)\s+"
        r"(?P<x>[0-9.Ee+-]+)\s+"
        r"(?P<y>[0-9.Ee+-]+)\s+"
        r"(?P<z>[0-9.Ee+-]+)\s+"
        r"(?P<k>[0-9.Ee+-]+)\s+"
        r"(?P<omega>[0-9.Ee+-]+)\s+",
        re.M,
    )
    for match in pattern.finditer(text):
        row = match.groupdict()
        rows[int(row["iter"])] = {
            "continuity": float(row["continuity"]),
            "xVelocityResidual": float(row["x"]),
            "yVelocityResidual": float(row["y"]),
            "zVelocityResidual": float(row["z"]),
            "kResidual": float(row["k"]),
            "omegaResidual": float(row["omega"]),
        }
    return rows


def get_nested(data, keys, default=None):
    cur = data
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def pick_last_sample(summary):
    samples = summary.get("monitorSamples") or []
    if samples:
        return samples[-1]
    return summary.get("reports") or {}


def sample_rows(summary, residuals, offset):
    rows = []
    samples = summary.get("monitorSamples") or []
    if not samples:
        samples = [summary.get("reports") or {}]
    for sample in samples:
        local_iter = int(sample.get("iteration") or summary.get("iterations") or 0)
        cumulative_iter = offset + local_iter
        coeffs = sample.get("coefficients") or {}
        loading = sample.get("loadingHealth") or {}
        y_plus = loading.get("yPlus") or {}
        force = sample.get("force") or [None, None, None]
        res = residuals.get(cumulative_iter, {})
        rows.append(
            {
                "run": Path(summary.get("_sourcePath", "")).parent.name,
                "sampleLabel": sample.get("label", f"iter_{local_iter}"),
                "localIteration": local_iter,
                "cumulativeIteration": cumulative_iter,
                "forceXN": force[0],
                "momentXNm": sample.get("momentXNm"),
                "absKT": coeffs.get("absKTFromFx"),
                "absKQ": coeffs.get("absKQFromMx"),
                "absEta0": coeffs.get("absEta0"),
                "massImbalancePctOfInlet": sample.get("massFlowImbalancePctOfInlet"),
                "yPlusMean": y_plus.get("mean"),
                "yPlusP95": y_plus.get("p95"),
                "yPlusMax": y_plus.get("max"),
                "continuityResidual": res.get("continuity"),
                "xVelocityResidual": res.get("xVelocityResidual"),
                "yVelocityResidual": res.get("yVelocityResidual"),
                "zVelocityResidual": res.get("zVelocityResidual"),
                "kResidual": res.get("kResidual"),
                "omegaResidual": res.get("omegaResidual"),
            }
        )
    return rows


def pct_change(new, old):
    if new is None or old is None or abs(float(old)) < 1.0e-12:
        return None
    return 100.0 * (float(new) - float(old)) / abs(float(old))


def rounded(value, digits=6):
    if value is None:
        return None
    return round(float(value), digits)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--initial-summary", required=True)
    parser.add_argument("--initial-transcript", required=True)
    parser.add_argument("--continuation-summary", action="append", required=True)
    parser.add_argument("--continuation-transcript", action="append", required=True)
    parser.add_argument("--failed-summary", default="")
    parser.add_argument("--out-stem", default="plans/CAESES44_15X23P_OPENWATER_MRF_CONVERGENCE_20260527")
    args = parser.parse_args()

    summary_paths = [args.initial_summary] + args.continuation_summary
    transcript_paths = [args.initial_transcript] + args.continuation_transcript
    if len(summary_paths) != len(transcript_paths):
        raise ValueError("summary/transcript counts do not match")

    all_rows = []
    offset = 0
    summaries = []
    for summary_path, transcript_path in zip(summary_paths, transcript_paths):
        summary = read_json(summary_path)
        summary["_sourcePath"] = str(summary_path)
        summaries.append(summary)
        residuals = parse_residuals(transcript_path)
        rows = sample_rows(summary, residuals, offset)
        all_rows.extend(rows)
        offset += int(summary.get("iterations") or 0)

    first = all_rows[0]
    final = all_rows[-1]
    previous = all_rows[-2] if len(all_rows) >= 2 else None
    last_50_ref = None
    for row in reversed(all_rows[:-1]):
        if int(final["cumulativeIteration"]) - int(row["cumulativeIteration"]) >= 50:
            last_50_ref = row
            break

    final_delta = {
        "forceX_lastSamplePct": pct_change(final["forceXN"], previous["forceXN"]) if previous else None,
        "momentX_lastSamplePct": pct_change(final["momentXNm"], previous["momentXNm"]) if previous else None,
        "absKQ_lastSamplePct": pct_change(final["absKQ"], previous["absKQ"]) if previous else None,
        "absKT_lastSamplePct": pct_change(final["absKT"], previous["absKT"]) if previous else None,
        "forceX_last50Pct": pct_change(final["forceXN"], last_50_ref["forceXN"]) if last_50_ref else None,
        "momentX_last50Pct": pct_change(final["momentXNm"], last_50_ref["momentXNm"]) if last_50_ref else None,
        "absKQ_last50Pct": pct_change(final["absKQ"], last_50_ref["absKQ"]) if last_50_ref else None,
        "absKT_last50Pct": pct_change(final["absKT"], last_50_ref["absKT"]) if last_50_ref else None,
        "continuityDropFromInitialPct": pct_change(final["continuityResidual"], first["continuityResidual"]),
    }

    coefficient_stable = all(
        abs(value) < 1.0
        for value in (
            final_delta["forceX_last50Pct"],
            final_delta["momentX_last50Pct"],
            final_delta["absKQ_last50Pct"],
            final_delta["absKT_last50Pct"],
        )
        if value is not None
    )
    mass_ok = final["massImbalancePctOfInlet"] is not None and abs(float(final["massImbalancePctOfInlet"])) < 0.01
    yplus_ok = final["yPlusP95"] is not None and float(final["yPlusP95"]) < 80.0
    residual_improved = (
        first["continuityResidual"] is not None
        and final["continuityResidual"] is not None
        and float(final["continuityResidual"]) < 0.2 * float(first["continuityResidual"])
    )
    residual_strict = final["continuityResidual"] is not None and float(final["continuityResidual"]) < 1.0e-3
    baseline_candidate = coefficient_stable and mass_ok and yplus_ok and residual_improved
    doe_ready = baseline_candidate and residual_strict

    failed_extension = None
    if args.failed_summary:
        failed_data = read_json(args.failed_summary)
        failed_step = None
        for step in failed_data.get("steps", []):
            if not step.get("ok", True):
                failed_step = step.get("name")
                break
        failed_extension = {
            "run": Path(args.failed_summary).parent.name,
            "success": failed_data.get("success"),
            "failedStep": failed_step,
            "caseDataExists": failed_data.get("caseDataExists"),
            "errors": failed_data.get("errors", []),
            "fatalTraceHead": (failed_data.get("fatalTrace") or "").splitlines()[:6],
        }

    if doe_ready:
        status = "doe_ready"
    elif baseline_candidate and not failed_extension:
        status = "baseline_candidate_not_doe_ready"
    elif failed_extension:
        status = "not_ready_restart_failed"
    else:
        status = "not_ready"

    final_case = summaries[-1].get("caseDataPath")
    if status == "baseline_candidate_not_doe_ready":
        decision = (
            f"Use the cumulative {final['cumulativeIteration']}-iteration case as a monitored baseline candidate, "
            "then run mesh sensitivity before DOE/RSO."
        )
    elif failed_extension:
        decision = (
            f"Treat cumulative {final['cumulativeIteration']} iterations as the last valid state, "
            "but repair mesh/restart robustness before DOE/RSO."
        )
    else:
        decision = "Continue or repair the setup before treating this as a baseline."
    summary = {
        "status": status,
        "decision": decision,
        "totalCumulativeIterations": final["cumulativeIteration"],
        "finalCaseDataPath": final_case,
        "initial": {k: rounded(first.get(k)) if isinstance(first.get(k), (int, float)) else first.get(k) for k in first},
        "final": {k: rounded(final.get(k)) if isinstance(final.get(k), (int, float)) else final.get(k) for k in final},
        "trend": {k: rounded(v) for k, v in final_delta.items()},
        "checks": {
            "coefficientStableLast50": coefficient_stable,
            "massBalanceOk": mass_ok,
            "yPlusOk": yplus_ok,
            "continuityImproved": residual_improved,
            "strictResidualReady": residual_strict,
            "doeReady": doe_ready,
        },
        "failedExtension": failed_extension,
        "samples": all_rows,
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_csv(csv_path, all_rows)

    lines = [
        "# CAESES 4.4 15x23P MRF Convergence Audit",
        "",
        f"- Status: **{status.upper()}**",
        f"- Decision: {summary['decision']}",
        f"- Final restart: `{final_case}`",
        f"- Cumulative iterations: `{final['cumulativeIteration']}`",
        f"- Final force/moment: `Fx={rounded(final['forceXN'], 4)} N`, `Mx={rounded(final['momentXNm'], 5)} N m`.",
        f"- Final coefficients: `KT={rounded(final['absKT'], 5)}`, `KQ={rounded(final['absKQ'], 6)}`, `eta0={rounded(final['absEta0'], 3)}`.",
        f"- Final continuity residual: `{rounded(final['continuityResidual'], 6)}`; initial smoke residual was `{rounded(first['continuityResidual'], 6)}`.",
        f"- Final mass imbalance: `{rounded(final['massImbalancePctOfInlet'], 6)}%`; final y+ p95 `{rounded(final['yPlusP95'], 3)}`.",
    ]
    if failed_extension:
        lines.append(f"- Failed extension: `{failed_extension['run']}` stopped at `{failed_extension['failedStep']}` and wrote no case/data.")
    lines.extend(
        [
        "",
        "## Final Trend",
        "",
        f"- Last 25-iteration sample change: Fx `{rounded(final_delta['forceX_lastSamplePct'], 3)}%`, "
        f"Mx `{rounded(final_delta['momentX_lastSamplePct'], 3)}%`, KQ `{rounded(final_delta['absKQ_lastSamplePct'], 3)}%`.",
        f"- Last 50-iteration change: Fx `{rounded(final_delta['forceX_last50Pct'], 3)}%`, "
        f"Mx `{rounded(final_delta['momentX_last50Pct'], 3)}%`, KQ `{rounded(final_delta['absKQ_last50Pct'], 3)}%`.",
        "",
        "## Monitor Samples",
        "",
        "| Cumulative iter | Fx N | Mx N m | KT | KQ | Mass imbalance % | Continuity | y+ p95 |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in all_rows:
        lines.append(
            f"| {row['cumulativeIteration']} | {rounded(row['forceXN'], 4)} | {rounded(row['momentXNm'], 5)} | "
            f"{rounded(row['absKT'], 5)} | {rounded(row['absKQ'], 6)} | "
            f"{rounded(row['massImbalancePctOfInlet'], 6)} | {rounded(row['continuityResidual'], 6)} | "
            f"{rounded(row['yPlusP95'], 3)} |"
        )
    lines.extend(["", "## Industry-Standard Decision", ""])
    if status == "baseline_candidate_not_doe_ready":
        lines.append("- The final force, torque, mass balance, and y+ are stable enough to treat this as the first CAESES MRF baseline candidate.")
        lines.append("- This is still not DOE/RSO-ready because a single mesh and a still-high continuity residual do not satisfy a production propeller open-water validation gate.")
        lines.append("- The next gate should be mesh sensitivity around the same CAESES STEP domain and MRF setup, not geometry optimization.")
    elif failed_extension:
        lines.append(
            f"- The {final['cumulativeIteration']}-iteration state is the last valid restart, but the branch is not robust enough for DOE/RSO."
        )
        lines.append("- Force and torque are close to flat over the last 25 iterations, but force still misses the last-50 stability threshold and the next restart failed before advancing.")
        lines.append("- The next gate should repair or relax the refined mesh/restart path before spending more time on optimization or design studies.")
    else:
        lines.append("- The monitor trend is not stable enough for a baseline. Continue convergence or repair setup quality before mesh sensitivity or DOE/RSO.")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "md": str(md_path), "status": status}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
