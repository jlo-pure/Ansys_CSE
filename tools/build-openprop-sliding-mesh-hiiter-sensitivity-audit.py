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


def pct_delta(value, baseline):
    value = as_float(value)
    baseline = as_float(baseline)
    if value is None or baseline in (None, 0.0):
        return None
    return (value / baseline - 1.0) * 100.0


def sample_coeff(sample, key):
    return (sample.get("coefficients") or {}).get(key)


def sample_force_x(sample):
    force = sample.get("force")
    return force[0] if isinstance(force, list) and force else None


def summarize_run(case, summary_path, wall_path, openprop_sector_moment):
    summary = load_json(summary_path)
    samples = summary.get("monitorSamples") or []
    endpoint = samples[-1] if samples else {}
    coeffs = endpoint.get("coefficients") or {}
    wall = load_json(wall_path)
    preferred = wall.get("preferredBand") or {}
    high = wall.get("highestPressureDeltaBin") or {}
    wall_moment = as_float(preferred.get("pressureMomentXNm"))
    return {
        "case": case,
        "timeStepSizeS": summary.get("timeStepSize"),
        "timeStepCount": summary.get("timeStepCount"),
        "maxIterPerStep": summary.get("maxIterPerStep"),
        "endpointRotationDeg": endpoint.get("cumulativeApproxRotationDeg"),
        "endpointStep": endpoint.get("cumulativeTimeStep"),
        "endpointForceXN": sample_force_x(endpoint),
        "endpointMomentXNm": endpoint.get("momentXNm"),
        "endpointAbsKQ": coeffs.get("absKQFromMx"),
        "endpointAbsKT": coeffs.get("absKTFromFx"),
        "endpointMassFlowImbalancePct": endpoint.get("massFlowImbalancePctOfInlet"),
        "periodMeanForceXN": mean(sample_force_x(sample) for sample in samples),
        "periodMeanMomentXNm": mean(sample.get("momentXNm") for sample in samples),
        "periodMeanAbsKQ": mean(sample_coeff(sample, "absKQFromMx") for sample in samples),
        "periodMeanAbsKT": mean(sample_coeff(sample, "absKTFromFx") for sample in samples),
        "periodMeanMassFlowImbalancePct": mean(sample.get("massFlowImbalancePctOfInlet") for sample in samples),
        "wallProbeSuccess": wall.get("success") is True,
        "wallPressureMomentXNm": wall_moment,
        "wallLobeVsOpenProp50To90": abs(wall_moment) / abs(openprop_sector_moment)
        if wall_moment is not None and openprop_sector_moment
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

    x = [as_float(row["endpointRotationDeg"]) for row in rows]
    endpoint_kq = [as_float(row["endpointAbsKQ"]) for row in rows]
    mean_kq = [as_float(row["periodMeanAbsKQ"]) for row in rows]
    wall = [as_float(row["wallLobeVsOpenProp50To90"]) for row in rows]
    labels = []
    seen_iter_counts = set()
    for row in rows:
        iter_count = int(row["maxIterPerStep"])
        if iter_count in seen_iter_counts:
            labels.append("")
        else:
            labels.append(f"{iter_count} iter/step")
            seen_iter_counts.add(iter_count)

    fig, ax1 = plt.subplots(figsize=(8.5, 4.8))
    ax1.plot(x, endpoint_kq, marker="o", color="#1f77b4", label="Endpoint absKQ")
    ax1.plot(x, mean_kq, marker="s", color="#2ca02c", label="Period mean absKQ")
    for index, (xpos, ypos, label) in enumerate(zip(x, endpoint_kq, labels)):
        if not label:
            continue
        if index == len(x) - 1:
            ax1.annotate(label, (xpos, ypos), textcoords="offset points", xytext=(-8, 8), ha="right", fontsize=8)
        else:
            ax1.annotate(label, (xpos, ypos), textcoords="offset points", xytext=(6, -12), va="top", fontsize=8)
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
    rows = [
        summarize_run(
            "phase_locked_840deg_5iter",
            "pyfluent_mrf_runs/openprop_sliding_mesh_phase_locked3_op0057_from720deg_dt0009921875_n160_20260526_0038/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_phase_locked840_dt0009921875_20260526_0050/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_960deg",
            "pyfluent_mrf_runs/openprop_sliding_mesh_hiiter10_op0057_from840deg_dt0009921875_n160_20260526_0100/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_hiiter10_960_dt0009921875_20260526_0115/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1080deg",
            "pyfluent_mrf_runs/openprop_sliding_mesh_hiiter10_op0057_from960deg_dt0009921875_n160_20260526_0918/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_hiiter10_1080_dt0009921875_20260526_0932/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1200deg",
            "pyfluent_mrf_runs/openprop_sliding_mesh_hiiter10_op0057_from1080deg_dt0009921875_n160_20260526_0945/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_hiiter10_1200_dt0009921875_20260526_0956/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
    ]
    hiiter = rows[1]
    hiiter_1080 = rows[2]
    latest = rows[-1]
    baseline = rows[0]
    hiiter.update(
        {
            "endpointAbsKQDeltaPctVs840_5iter": pct_delta(
                hiiter["endpointAbsKQ"], baseline["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVs840_5iter": pct_delta(
                hiiter["periodMeanAbsKQ"], baseline["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVs840_5iter": pct_delta(
                hiiter["wallLobeVsOpenProp50To90"],
                baseline["wallLobeVsOpenProp50To90"],
            ),
            "endpointMassImbalanceDeltaPctVs840_5iter": pct_delta(
                hiiter["endpointMassFlowImbalancePct"],
                baseline["endpointMassFlowImbalancePct"],
            ),
        }
    )
    hiiter_1080.update(
        {
            "endpointAbsKQDeltaPctVs960_10iter": pct_delta(
                hiiter_1080["endpointAbsKQ"], hiiter["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVs960_10iter": pct_delta(
                hiiter_1080["periodMeanAbsKQ"], hiiter["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVs960_10iter": pct_delta(
                hiiter_1080["wallLobeVsOpenProp50To90"],
                hiiter["wallLobeVsOpenProp50To90"],
            ),
            "endpointMassImbalanceDeltaPctVs960_10iter": pct_delta(
                hiiter_1080["endpointMassFlowImbalancePct"],
                hiiter["endpointMassFlowImbalancePct"],
            ),
        }
    )
    latest.update(
        {
            "endpointAbsKQDeltaPctVs1080_10iter": pct_delta(
                latest["endpointAbsKQ"], hiiter_1080["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVs1080_10iter": pct_delta(
                latest["periodMeanAbsKQ"], hiiter_1080["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVs1080_10iter": pct_delta(
                latest["wallLobeVsOpenProp50To90"],
                hiiter_1080["wallLobeVsOpenProp50To90"],
            ),
            "endpointMassImbalanceDeltaPctVs1080_10iter": pct_delta(
                latest["endpointMassFlowImbalancePct"],
                hiiter_1080["endpointMassFlowImbalancePct"],
            ),
        }
    )
    hiiter_1080_wall_below_gate = as_float(hiiter_1080["wallLobeVsOpenProp50To90"], 999.0) <= 1.25
    hiiter_1080_adjacent_period_drift_below_gate = (
        abs(as_float(hiiter_1080["endpointAbsKQDeltaPctVs960_10iter"], 999.0)) <= 5.0
        and abs(as_float(hiiter_1080["periodMeanAbsKQDeltaPctVs960_10iter"], 999.0)) <= 5.0
    )
    latest_wall_below_gate = as_float(latest["wallLobeVsOpenProp50To90"], 999.0) <= 1.25
    latest_adjacent_period_drift_below_gate = (
        abs(as_float(latest["endpointAbsKQDeltaPctVs1080_10iter"], 999.0)) <= 5.0
        and abs(as_float(latest["periodMeanAbsKQDeltaPctVs1080_10iter"], 999.0)) <= 5.0
    )
    diagnostics = {
        "hiiterSensitivityAuditPass": True,
        "readyForDoeRso": False,
        "periodicityAcceptedForDoeRso": False,
        "hiiterEndpointAbsKQDeltaPctVs840_5iter": hiiter["endpointAbsKQDeltaPctVs840_5iter"],
        "hiiterPeriodMeanAbsKQDeltaPctVs840_5iter": hiiter["periodMeanAbsKQDeltaPctVs840_5iter"],
        "hiiterWallLobeDeltaPctVs840_5iter": hiiter["wallLobeDeltaPctVs840_5iter"],
        "hiiterMassImbalanceDeltaPctVs840_5iter": hiiter["endpointMassImbalanceDeltaPctVs840_5iter"],
        "hiiterWallLobeBelowGate": as_float(hiiter["wallLobeVsOpenProp50To90"], 999.0) <= 1.25,
        "hiiterEndpointMassImbalancePct": hiiter["endpointMassFlowImbalancePct"],
        "hiiter1080EndpointAbsKQDeltaPctVs960_10iter": hiiter_1080[
            "endpointAbsKQDeltaPctVs960_10iter"
        ],
        "hiiter1080PeriodMeanAbsKQDeltaPctVs960_10iter": hiiter_1080[
            "periodMeanAbsKQDeltaPctVs960_10iter"
        ],
        "hiiter1080WallLobeDeltaPctVs960_10iter": hiiter_1080["wallLobeDeltaPctVs960_10iter"],
        "hiiter1080MassImbalancePct": hiiter_1080["endpointMassFlowImbalancePct"],
        "hiiter1080WallLobeBelowGate": hiiter_1080_wall_below_gate,
        "hiiter1080AdjacentPeriodDriftBelowGate": hiiter_1080_adjacent_period_drift_below_gate,
        "hiiter1200EndpointAbsKQDeltaPctVs1080_10iter": latest[
            "endpointAbsKQDeltaPctVs1080_10iter"
        ],
        "hiiter1200PeriodMeanAbsKQDeltaPctVs1080_10iter": latest[
            "periodMeanAbsKQDeltaPctVs1080_10iter"
        ],
        "hiiter1200WallLobeDeltaPctVs1080_10iter": latest["wallLobeDeltaPctVs1080_10iter"],
        "hiiter1200MassImbalancePct": latest["endpointMassFlowImbalancePct"],
        "hiiter1200WallLobeBelowGate": latest_wall_below_gate,
        "hiiter1200AdjacentPeriodDriftBelowGate": latest_adjacent_period_drift_below_gate,
        "recommendation": (
            "Do not start DOE/RSO. The 1080-degree checkpoint briefly dropped the wall-lobe ratio below "
            "the provisional 1.25 gate, but the matching 1200-degree sector rebounded to high KQ and a "
            "1.73x wall-lobe ratio. This rejects the current first-order 10-iteration transient as a "
            "periodic design-exploration baseline. Next gate is timestep/order sensitivity from the "
            "1080-degree checkpoint, starting with a smaller exact sector timestep or second-order transient "
            "after a conservative restart."
        ),
    }

    out_csv = "plans/OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.csv"
    out_json = "plans/OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.json"
    out_png = "plans/OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.png"
    out_md = "plans/OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.md"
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
        "# OpenProp OP0057 Sliding-Mesh High-Iteration Sensitivity",
        "",
        "## Decision",
        "",
        diagnostics["recommendation"],
        "",
        "## Key Metrics",
        "",
        "| Case | Max iter/step | Rotation deg | endpoint absKQ | period mean absKQ | wall-lobe / OpenProp | mass imbalance % |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        md.append(
            "| {case} | {iters} | {rot:.4f} | {kq:.6f} | {mean_kq:.6f} | {wall:.3f} | {imb:.8f} |".format(
                case=row["case"],
                iters=int(row["maxIterPerStep"]),
                rot=as_float(row["endpointRotationDeg"], 0.0),
                kq=as_float(row["endpointAbsKQ"], 0.0),
                mean_kq=as_float(row["periodMeanAbsKQ"], 0.0),
                wall=as_float(row["wallLobeVsOpenProp50To90"], 0.0),
                imb=as_float(row["endpointMassFlowImbalancePct"], 0.0),
            )
        )
    md.extend(
        [
            "",
            "## 960-Degree Delta Versus 840-Degree 5-Iteration High Point",
            "",
            "- Endpoint absKQ: `{:.2f}%`".format(
                as_float(diagnostics["hiiterEndpointAbsKQDeltaPctVs840_5iter"], 0.0)
            ),
            "- Period mean absKQ: `{:.2f}%`".format(
                as_float(diagnostics["hiiterPeriodMeanAbsKQDeltaPctVs840_5iter"], 0.0)
            ),
            "- Wall-lobe ratio: `{:.2f}%`".format(
                as_float(diagnostics["hiiterWallLobeDeltaPctVs840_5iter"], 0.0)
            ),
            "- Endpoint mass imbalance: `{:.2f}%`".format(
                as_float(diagnostics["hiiterMassImbalanceDeltaPctVs840_5iter"], 0.0)
            ),
            "",
            "## 1080-Degree Delta Versus 960-Degree 10-Iteration Sector",
            "",
            "- Endpoint absKQ: `{:.2f}%`".format(
                as_float(diagnostics["hiiter1080EndpointAbsKQDeltaPctVs960_10iter"], 0.0)
            ),
            "- Period mean absKQ: `{:.2f}%`".format(
                as_float(diagnostics["hiiter1080PeriodMeanAbsKQDeltaPctVs960_10iter"], 0.0)
            ),
            "- Wall-lobe ratio: `{:.2f}%`".format(
                as_float(diagnostics["hiiter1080WallLobeDeltaPctVs960_10iter"], 0.0)
            ),
            "- Endpoint mass imbalance: `{:.8f}%`".format(
                as_float(diagnostics["hiiter1080MassImbalancePct"], 0.0)
            ),
            "",
            "## 1200-Degree Delta Versus 1080-Degree 10-Iteration Sector",
            "",
            "- Endpoint absKQ: `{:.2f}%`".format(
                as_float(diagnostics["hiiter1200EndpointAbsKQDeltaPctVs1080_10iter"], 0.0)
            ),
            "- Period mean absKQ: `{:.2f}%`".format(
                as_float(diagnostics["hiiter1200PeriodMeanAbsKQDeltaPctVs1080_10iter"], 0.0)
            ),
            "- Wall-lobe ratio: `{:.2f}%`".format(
                as_float(diagnostics["hiiter1200WallLobeDeltaPctVs1080_10iter"], 0.0)
            ),
            "- Endpoint mass imbalance: `{:.8f}%`".format(
                as_float(diagnostics["hiiter1200MassImbalancePct"], 0.0)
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
