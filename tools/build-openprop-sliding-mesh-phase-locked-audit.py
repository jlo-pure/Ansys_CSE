import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def mean(values):
    vals = [as_float(value) for value in values]
    vals = [value for value in vals if value is not None]
    return sum(vals) / len(vals) if vals else None


def ratio(value, baseline):
    value = as_float(value)
    baseline = as_float(baseline)
    if value is None or baseline in (None, 0.0):
        return None
    return value / baseline


def pct_delta(value, baseline):
    r = ratio(value, baseline)
    return None if r is None else (r - 1.0) * 100.0


def sample_coeff(sample, key):
    return (sample.get("coefficients") or {}).get(key)


def sample_force_x(sample):
    force = sample.get("force")
    return force[0] if isinstance(force, list) and force else None


def endpoint(summary):
    samples = summary.get("monitorSamples") or []
    sample = samples[-1] if samples else {}
    return {
        "cumulativeTimeStep": sample.get("cumulativeTimeStep"),
        "rotationDeg": sample.get("cumulativeApproxRotationDeg"),
        "forceXN": sample_force_x(sample),
        "momentXNm": sample.get("momentXNm"),
        "absKQ": sample_coeff(sample, "absKQFromMx"),
        "absKT": sample_coeff(sample, "absKTFromFx"),
        "massFlowImbalancePct": sample.get("massFlowImbalancePctOfInlet"),
        "sampleCount": len(samples),
    }


def period_mean(summary):
    samples = summary.get("monitorSamples") or []
    return {
        "meanForceXN": mean(sample_force_x(sample) for sample in samples),
        "meanMomentXNm": mean(sample.get("momentXNm") for sample in samples),
        "meanAbsKQ": mean(sample_coeff(sample, "absKQFromMx") for sample in samples),
        "meanAbsKT": mean(sample_coeff(sample, "absKTFromFx") for sample in samples),
        "meanMassFlowImbalancePct": mean(sample.get("massFlowImbalancePctOfInlet") for sample in samples),
    }


def wall_row(path, openprop_sector_moment):
    if path is None:
        return {}
    summary = load_json(path)
    preferred = summary.get("preferredBand") or {}
    high = summary.get("highestPressureDeltaBin") or {}
    moment = as_float(preferred.get("pressureMomentXNm"))
    return {
        "wallProbeSuccess": summary.get("success") is True,
        "wallPressureMomentXNm": moment,
        "wallLobeVsOpenProp50To90": abs(moment) / abs(openprop_sector_moment)
        if moment is not None and openprop_sector_moment
        else None,
        "wallHighestPressureDeltaPa": high.get("highMinusLowPressurePa"),
        "wallYPlusAreaWeighted": preferred.get("yPlusAreaWeighted"),
    }


def write_csv(path, rows):
    output = ROOT / path
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with output.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def plot(rows, output_path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plot_rows = [row for row in rows if row["case"].startswith("phase_locked")]
    x = [as_float(row["endpointRotationDeg"]) for row in plot_rows]
    endpoint_kq = [as_float(row["endpointAbsKQ"]) for row in plot_rows]
    mean_kq = [as_float(row["periodMeanAbsKQ"]) for row in plot_rows]
    wall = [as_float(row.get("wallLobeVsOpenProp50To90")) for row in plot_rows]

    fig, ax1 = plt.subplots(figsize=(8.5, 4.8))
    ax1.plot(x, endpoint_kq, marker="o", color="#1f77b4", label="Endpoint absKQ")
    ax1.plot(x, mean_kq, marker="s", color="#2ca02c", label="Period mean absKQ")
    ax1.set_xlabel("Cumulative rotation (deg)")
    ax1.set_ylabel("KQ")
    ax1.grid(True, alpha=0.3)

    ax2 = ax1.twinx()
    ax2.plot(x, wall, marker="^", color="#d62728", label="Wall-lobe / OpenProp")
    ax2.axhline(
        1.25,
        color="#d62728",
        linestyle="--",
        alpha=0.35,
        linewidth=1,
        label="1.25 wall-lobe gate",
    )
    ax2.set_ylabel("50-90%R wall-lobe ratio")

    lines = ax1.get_lines() + ax2.get_lines()
    labels = [line.get_label() for line in lines]
    ax1.legend(lines, labels, loc="upper right")
    fig.tight_layout()
    fig.savefig(ROOT / output_path, dpi=160)
    plt.close(fig)


def main():
    openprop_sector_moment = (
        load_json("plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json")
        .get("diagnostics", {})
        .get("openPropSectorTorque50To90Nm")
    )
    cases = [
        {
            "case": "phase_correction_480deg",
            "summary": "pyfluent_mrf_runs/openprop_sliding_mesh_phase_correct_op0057_from362deg_dt001_n155_20260525_2125/openprop_sliding_mesh_feasibility_summary.json",
            "wall": None,
        },
        {
            "case": "phase_locked_600deg",
            "summary": "pyfluent_mrf_runs/openprop_sliding_mesh_phase_locked1_op0057_from480deg_dt0009921875_n160_20260525_2236/openprop_sliding_mesh_feasibility_summary.json",
            "wall": "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_phase_locked600_dt0009921875_20260525_2302/openprop_wall_lobe_probe_summary.json",
        },
        {
            "case": "phase_locked_720deg",
            "summary": "pyfluent_mrf_runs/openprop_sliding_mesh_phase_locked2_op0057_from600deg_dt0009921875_n160_20260525_2250/openprop_sliding_mesh_feasibility_summary.json",
            "wall": "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_phase_locked720_dt0009921875_20260525_2303/openprop_wall_lobe_probe_summary.json",
        },
        {
            "case": "phase_locked_840deg",
            "summary": "pyfluent_mrf_runs/openprop_sliding_mesh_phase_locked3_op0057_from720deg_dt0009921875_n160_20260526_0038/openprop_sliding_mesh_feasibility_summary.json",
            "wall": "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_phase_locked840_dt0009921875_20260526_0050/openprop_wall_lobe_probe_summary.json",
        },
    ]
    rows = []
    previous_locked = None
    for case in cases:
        summary = load_json(case["summary"])
        ep = endpoint(summary)
        pm = period_mean(summary)
        wall = wall_row(case["wall"], openprop_sector_moment)
        row = {
            "case": case["case"],
            "timeStepSizeS": summary.get("timeStepSize"),
            "timeStepCount": summary.get("timeStepCount"),
            "sampleEverySteps": summary.get("sampleEverySteps"),
            "maxIterPerStep": summary.get("maxIterPerStep"),
            "endpointRotationDeg": ep.get("rotationDeg"),
            "endpointStep": ep.get("cumulativeTimeStep"),
            "endpointForceXN": ep.get("forceXN"),
            "endpointMomentXNm": ep.get("momentXNm"),
            "endpointAbsKQ": ep.get("absKQ"),
            "endpointAbsKT": ep.get("absKT"),
            "endpointMassFlowImbalancePct": ep.get("massFlowImbalancePct"),
            "periodSampleCount": ep.get("sampleCount"),
            "periodMeanForceXN": pm.get("meanForceXN"),
            "periodMeanMomentXNm": pm.get("meanMomentXNm"),
            "periodMeanAbsKQ": pm.get("meanAbsKQ"),
            "periodMeanAbsKT": pm.get("meanAbsKT"),
            "periodMeanMassFlowImbalancePct": pm.get("meanMassFlowImbalancePct"),
            **wall,
        }
        if case["case"].startswith("phase_locked") and previous_locked:
            row["endpointAbsKQDeltaPctVsPreviousLocked"] = pct_delta(
                row["endpointAbsKQ"],
                previous_locked["endpointAbsKQ"],
            )
            row["periodMeanAbsKQDeltaPctVsPreviousLocked"] = pct_delta(
                row["periodMeanAbsKQ"],
                previous_locked["periodMeanAbsKQ"],
            )
            row["wallLobeDeltaPctVsPreviousLocked"] = pct_delta(
                row.get("wallLobeVsOpenProp50To90"),
                previous_locked.get("wallLobeVsOpenProp50To90"),
            )
        rows.append(row)
        if case["case"].startswith("phase_locked"):
            previous_locked = row

    locked_rows = [row for row in rows if row["case"].startswith("phase_locked")]
    latest = locked_rows[-1]
    previous = locked_rows[-2] if len(locked_rows) > 1 else {}
    first_locked = locked_rows[0] if locked_rows else {}
    diagnostics = {
        "phaseLockedAuditPass": True,
        "readyForDoeRso": False,
        "periodicityAcceptedForDoeRso": False,
        "phaseCorrectionEndpointDeg": rows[0]["endpointRotationDeg"],
        "phaseLockedEndpointDegrees": [row["endpointRotationDeg"] for row in locked_rows],
        "phaseLockedTimeStepSizeS": locked_rows[0]["timeStepSizeS"],
        "phaseLockedPeriodStepCount": locked_rows[0]["timeStepCount"],
        "phaseLockedEndpointAbsKQDeltaPct": latest.get("endpointAbsKQDeltaPctVsPreviousLocked"),
        "phaseLockedMeanAbsKQDeltaPct": latest.get("periodMeanAbsKQDeltaPctVsPreviousLocked"),
        "phaseLockedWallLobeDeltaPct": latest.get("wallLobeDeltaPctVsPreviousLocked"),
        "phaseLockedEndpointAbsKQDeltaPctLatestVsFirstLocked": pct_delta(
            latest.get("endpointAbsKQ"),
            first_locked.get("endpointAbsKQ"),
        ),
        "phaseLockedMeanAbsKQDeltaPctLatestVsFirstLocked": pct_delta(
            latest.get("periodMeanAbsKQ"),
            first_locked.get("periodMeanAbsKQ"),
        ),
        "phaseLockedWallLobeDeltaPctLatestVsFirstLocked": pct_delta(
            latest.get("wallLobeVsOpenProp50To90"),
            first_locked.get("wallLobeVsOpenProp50To90"),
        ),
        "previousLockedEndpointDeg": previous.get("endpointRotationDeg"),
        "latestLockedEndpointDeg": latest.get("endpointRotationDeg"),
        "latestWallLobeVsOpenProp50To90": latest.get("wallLobeVsOpenProp50To90"),
        "latestMassFlowImbalancePct": latest.get("endpointMassFlowImbalancePct"),
        "meanKQNearlyPeriodicAt5Pct": abs(as_float(latest.get("periodMeanAbsKQDeltaPctVsPreviousLocked"), 999.0)) < 5.0,
        "endpointKQNearlyPeriodicAt5Pct": abs(as_float(latest.get("endpointAbsKQDeltaPctVsPreviousLocked"), 999.0)) < 5.0,
        "wallLobeBelowGateLatest": as_float(latest.get("wallLobeVsOpenProp50To90"), 999.0) <= 1.25,
        "recommendation": (
            "Do not start DOE/RSO. Three exact phase-locked sectors now show a high-low-high "
            "oscillation rather than a period-1 repeat. The 840-degree endpoint is closer to "
            "the 600-degree endpoint than to the 720-degree endpoint, but adjacent-sector "
            "endpoint and wall-lobe deltas are still too large. The next gate should be a "
            "numerics/setup sensitivity, not another identical same-cadence period."
        ),
    }

    out_csv = "plans/OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.csv"
    out_json = "plans/OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.json"
    out_png = "plans/OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.png"
    out_md = "plans/OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.md"
    write_csv(out_csv, rows)
    try:
        plot(rows, out_png)
        plot_status = "created"
    except Exception as exc:
        plot_status = f"failed: {exc!r}"
    (ROOT / out_json).write_text(
        json.dumps({"diagnostics": diagnostics, "rows": rows, "plotStatus": plot_status}, indent=2),
        encoding="ascii",
    )

    md = [
        "# OpenProp OP0057 Phase-Locked Sliding-Mesh Audit",
        "",
        "## Decision",
        "",
        diagnostics["recommendation"],
        "",
        "## Key Metrics",
        "",
        "| Case | Rotation deg | endpoint absKQ | period mean absKQ | wall-lobe / OpenProp |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in rows:
        md.append(
            "| {case} | {rot:.4f} | {kq:.6f} | {mean_kq:.6f} | {wall} |".format(
                case=row["case"],
                rot=as_float(row.get("endpointRotationDeg"), 0.0),
                kq=as_float(row.get("endpointAbsKQ"), 0.0),
                mean_kq=as_float(row.get("periodMeanAbsKQ"), 0.0),
                wall=(
                    "{:.3f}".format(as_float(row.get("wallLobeVsOpenProp50To90")))
                    if row.get("wallLobeVsOpenProp50To90") not in (None, "")
                    else ""
                ),
            )
        )
    md.extend(
        [
            "",
            "## Matched-Phase Delta",
            "",
            "- Endpoint absKQ delta, latest vs previous locked sector: `{:.2f}%`".format(
                as_float(diagnostics["phaseLockedEndpointAbsKQDeltaPct"], 0.0)
            ),
            "- Period mean absKQ delta, latest vs previous locked sector: `{:.2f}%`".format(
                as_float(diagnostics["phaseLockedMeanAbsKQDeltaPct"], 0.0)
            ),
            "- Wall-lobe delta, latest vs previous locked sector: `{:.2f}%`".format(
                as_float(diagnostics["phaseLockedWallLobeDeltaPct"], 0.0)
            ),
            "- Endpoint absKQ delta, latest vs first locked sector: `{:.2f}%`".format(
                as_float(diagnostics["phaseLockedEndpointAbsKQDeltaPctLatestVsFirstLocked"], 0.0)
            ),
            "- Period mean absKQ delta, latest vs first locked sector: `{:.2f}%`".format(
                as_float(diagnostics["phaseLockedMeanAbsKQDeltaPctLatestVsFirstLocked"], 0.0)
            ),
            "",
            "## Generated Files",
            "",
            f"- `{out_csv}`",
            f"- `{out_json}`",
            f"- `{out_png}` ({plot_status})",
        ]
    )
    (ROOT / out_md).write_text("\n".join(md) + "\n", encoding="ascii")
    print(
        json.dumps(
            {
                "csv": out_csv,
                "json": out_json,
                "md": out_md,
                "png": out_png,
                "plotStatus": plot_status,
                "diagnostics": diagnostics,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
