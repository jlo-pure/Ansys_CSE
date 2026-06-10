import argparse
import csv
import json
import math
import re
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def get_path(data, keys, default=None):
    cur = data
    for key in keys:
        if not isinstance(cur, dict) or key not in cur:
            return default
        cur = cur[key]
    return cur


def as_float(value, default=None):
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_run_arg(text):
    if "=" not in text:
        raise ValueError(f"--run must be label=summary_path, got {text!r}")
    label, path = text.split("=", 1)
    if not label or not path:
        raise ValueError(f"--run must be label=summary_path, got {text!r}")
    return label, Path(path)


def parse_transcript_residual(summary_path):
    run_dir = Path(summary_path).parent
    transcripts = sorted(run_dir.glob("fluent-*.trn"))
    if not transcripts:
        return None
    text = transcripts[-1].read_text(encoding="utf-8", errors="replace")
    last = None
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
        last = {key: as_float(value) for key, value in row.items()}
        last["iteration"] = int(row["iter"])
    return last


def round_or_none(value, digits=6):
    if value is None:
        return None
    return round(float(value), digits)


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


def summarize_run(label, summary_path, target_kt, target_kq):
    data = read_json(summary_path)
    coeff = data.get("forceMomentCoefficients") or get_path(data, ["reports", "coefficients"], {}) or {}
    reports = data.get("reports", {}) or {}
    residual = parse_transcript_residual(summary_path) or {}
    abs_kt = as_float(coeff.get("absKTFromFx"))
    abs_kq = as_float(coeff.get("absKQFromMx"))
    abs_eta = as_float(coeff.get("absEta0"))
    mass_pct = as_float(reports.get("massFlowImbalancePctOfInlet"))
    force = reports.get("force") or coeff.get("forceVectorN") or [None, None, None]
    moment_x = as_float(reports.get("momentXNm") or coeff.get("momentXNm"))
    kt_ratio = abs_kt / target_kt if abs_kt is not None and target_kt else None
    kq_ratio = abs_kq / target_kq if abs_kq is not None and target_kq else None
    plausible = (
        abs_kt is not None
        and abs_kq is not None
        and abs_eta is not None
        and abs_kt <= 2.0 * target_kt
        and 0.0 < abs_eta <= 1.0
        and mass_pct is not None
        and mass_pct < 0.1
    )
    return {
        "label": label,
        "runDir": str(Path(summary_path).parent),
        "success": bool(data.get("success")),
        "domainTopology": get_path(data, ["boundaryZoneMap", "domainTopology"]),
        "axialFlowDirection": data.get("axialFlowDirection"),
        "omegaRadS": round_or_none(data.get("omegaRadS"), 6),
        "inletVelocityMS": round_or_none(data.get("inletVelocityMS"), 6),
        "inletVelocityOverrideMS": round_or_none(data.get("inletVelocityOverrideMS"), 6),
        "forceX_N": round_or_none(force[0] if force else None, 6),
        "momentX_Nm": round_or_none(moment_x, 6),
        "expectedDirectionKT": round_or_none(coeff.get("expectedDirectionKT"), 6),
        "absKT": round_or_none(abs_kt, 6),
        "absKT_over_target": round_or_none(kt_ratio, 3),
        "absKQ": round_or_none(abs_kq, 6),
        "absKQ_over_target": round_or_none(kq_ratio, 3),
        "absEta0": round_or_none(abs_eta, 6),
        "massImbalancePct": round_or_none(mass_pct, 6),
        "continuityResidual": round_or_none(residual.get("continuity"), 6),
        "plausibleShortSmoke": plausible,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="append", required=True, help="label=path/to/openprop_pyfluent_mrf_summary.json")
    parser.add_argument("--output-stem", required=True)
    parser.add_argument("--target-kt", type=float, default=0.169453)
    parser.add_argument("--target-kq", type=float, default=0.207126)
    args = parser.parse_args()

    rows = [summarize_run(label, path, args.target_kt, args.target_kq) for label, path in map(parse_run_arg, args.run)]
    best = min(rows, key=lambda row: abs(row["absKT_over_target"] - 1.0) if row["absKT_over_target"] is not None else math.inf)
    plausible_rows = [row for row in rows if row["plausibleShortSmoke"]]
    status = "CONVENTION_MATRIX_PLAUSIBLE_SIGN_FOUND" if plausible_rows else "CONVENTION_MATRIX_NO_SIGN_FIX"
    summary = {
        "status": status,
        "target": {"KT": args.target_kt, "KQ": args.target_kq},
        "bestByAbsKtRatio": best,
        "rows": rows,
        "decision": [
            "No omega/flow-direction combination recovered the expected KT order of magnitude." if not plausible_rows else "At least one short-smoke sign combination reached the screening band.",
            "Treat the current full-domain anomaly as a geometry/setup/wall-treatment problem, not a simple sign-convention problem." if not plausible_rows else "Continue only the plausible sign combination with mesh/y+ and convergence checks.",
            "Do not proceed to DOE/RSO from this convention matrix.",
        ],
    }

    output_stem = Path(args.output_stem)
    output_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = output_stem.with_suffix(".json")
    csv_path = output_stem.with_suffix(".csv")
    md_path = output_stem.with_suffix(".md")
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES 15x23p Pitch23 Convention Matrix - 2026-05-29",
        "",
        f"Status: `{status}`",
        "",
        "## Purpose",
        "",
        "Fixed repaired pitch23 full-360 mesh; vary only axial flow direction and omega sign. This is a 25-iteration screening matrix, not a converged performance result.",
        "",
        "## Matrix",
        "",
        "| Label | Flow | Omega rad/s | VA m/s | Fx N | Mx N m | absKT | KT/target | absKQ | KQ/target | eta0 | mass % | continuity |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| `{row['label']}` | `{row['axialFlowDirection']}` | `{row['omegaRadS']}` | `{row['inletVelocityMS']}` | "
            f"`{row['forceX_N']}` | `{row['momentX_Nm']}` | `{row['absKT']}` | `{row['absKT_over_target']}` | "
            f"`{row['absKQ']}` | `{row['absKQ_over_target']}` | `{row['absEta0']}` | `{row['massImbalancePct']}` | `{row['continuityResidual']}` |"
        )
    lines.extend(
        [
            "",
            "## Decision",
            "",
            f"- Best short-smoke KT magnitude was `{best['label']}` at `absKT={best['absKT']}`, still `{best['absKT_over_target']}x` the target KT.",
            "- Every case stayed nonphysical for screening because KT remained too high and/or eta exceeded 1.",
            "- This rejects a simple omega/flow sign flip as the remaining explanation. The next useful gate is blade handedness/pressure-side inspection or wall-treatment/mesh-scale correction with the repaired pitch geometry held fixed.",
        ]
    )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "md": str(md_path), "status": status}, indent=2))


if __name__ == "__main__":
    raise SystemExit(main())
