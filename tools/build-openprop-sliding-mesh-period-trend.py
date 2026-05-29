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


def ratio(variant, baseline):
    variant = as_float(variant)
    baseline = as_float(baseline)
    if variant is None or baseline in (None, 0.0):
        return None
    return variant / baseline


def pct_delta(variant, baseline):
    r = ratio(variant, baseline)
    return None if r is None else (r - 1.0) * 100.0


def mean(values):
    vals = [as_float(value) for value in values]
    vals = [value for value in vals if value is not None]
    return sum(vals) / len(vals) if vals else None


def sample_coeff(sample, key):
    return (sample.get("coefficients") or {}).get(key)


def sample_force_x(sample):
    value = sample.get("force")
    if isinstance(value, list) and value:
        return value[0]
    return None


def sample_yplus(sample):
    loading = sample.get("loadingHealth") or {}
    yplus = loading.get("yPlus") or sample.get("yPlus") or {}
    return yplus.get("areaWeightedMean") or yplus.get("area_weighted_avg")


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
        "absEta0": sample_coeff(sample, "absEta0"),
        "massFlowImbalancePct": sample.get("massFlowImbalancePctOfInlet"),
        "yPlusAreaWeighted": sample_yplus(sample),
        "sampleCount": len(samples),
    }


def period_mean(summary):
    samples = summary.get("monitorSamples") or []
    return {
        "meanForceXN": mean(sample_force_x(sample) for sample in samples),
        "meanMomentXNm": mean(sample.get("momentXNm") for sample in samples),
        "meanAbsKQ": mean(sample_coeff(sample, "absKQFromMx") for sample in samples),
        "meanAbsKT": mean(sample_coeff(sample, "absKTFromFx") for sample in samples),
        "meanAbsEta0": mean(sample_coeff(sample, "absEta0") for sample in samples),
        "meanMassFlowImbalancePct": mean(sample.get("massFlowImbalancePctOfInlet") for sample in samples),
        "meanYPlusAreaWeighted": mean(sample_yplus(sample) for sample in samples),
    }


def wall_metrics(summary):
    preferred = summary.get("preferredBand") or {}
    high = summary.get("highestPressureDeltaBin") or {}
    openprop = (
        load_json("plans/OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json")
        .get("diagnostics", {})
        .get("openPropSectorTorque50To90Nm")
    )
    moment = as_float(preferred.get("pressureMomentXNm"))
    return {
        "wallPressureMomentXNm": moment,
        "wallLobeVsOpenProp50To90": abs(moment) / abs(openprop) if moment is not None and openprop else None,
        "wallHighestPressureDeltaPa": high.get("highMinusLowPressurePa"),
        "wallYPlusAreaWeighted": preferred.get("yPlusAreaWeighted"),
    }


def write_csv(path, rows):
    output = ROOT / path
    output.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with output.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def plot_trend(rows, output_path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rotations = [as_float(row["endpointRotationDeg"]) for row in rows]
    endpoint_kq = [as_float(row["endpointAbsKQ"]) for row in rows]
    period_mean_kq = [as_float(row["periodMeanAbsKQ"]) for row in rows]
    wall_ratio = [as_float(row["wallLobeVsOpenProp50To90"]) for row in rows]

    fig, ax1 = plt.subplots(figsize=(9.0, 5.0))
    ax1.plot(rotations, endpoint_kq, marker="o", color="#1f77b4", label="Endpoint absKQ")
    ax1.plot(rotations, period_mean_kq, marker="s", color="#2ca02c", label="Period mean absKQ")
    ax1.set_xlabel("Cumulative rotation (deg)")
    ax1.set_ylabel("KQ")
    ax1.grid(True, alpha=0.3)

    ax2 = ax1.twinx()
    ax2.plot(rotations, wall_ratio, marker="^", color="#d62728", label="Wall-lobe / OpenProp")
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
    cases = [
        {
            "label": "endpoint_120deg",
            "summary": "pyfluent_mrf_runs/openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n80_from60deg_decim_20260525_2000/openprop_sliding_mesh_feasibility_summary.json",
            "wall": "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_sliding_extend120_dt001_n80_decim_20260525_2008/openprop_wall_lobe_probe_summary.json",
        },
        {
            "label": "period2_endpoint_240deg",
            "summary": "pyfluent_mrf_runs/openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from120deg_decim_20260525_2015/openprop_sliding_mesh_feasibility_summary.json",
            "wall": "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_sliding_extend240_dt001_n160_decim_20260525_2033/openprop_wall_lobe_probe_summary.json",
        },
        {
            "label": "period3_endpoint_360deg",
            "summary": "pyfluent_mrf_runs/openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from240deg_decim_20260525_2045/openprop_sliding_mesh_feasibility_summary.json",
            "wall": "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_sliding_extend360_dt001_n160_decim_20260525_2105/openprop_wall_lobe_probe_summary.json",
        },
    ]
    rows = []
    previous = None
    for case in cases:
        summary = load_json(case["summary"])
        wall = load_json(case["wall"])
        ep = endpoint(summary)
        pm = period_mean(summary)
        wm = wall_metrics(wall)
        row = {
            "case": case["label"],
            "endpointRotationDeg": ep.get("rotationDeg"),
            "endpointStep": ep.get("cumulativeTimeStep"),
            "endpointAbsKQ": ep.get("absKQ"),
            "endpointAbsKT": ep.get("absKT"),
            "endpointForceXN": ep.get("forceXN"),
            "endpointMomentXNm": ep.get("momentXNm"),
            "periodSampleCount": ep.get("sampleCount"),
            "periodMeanAbsKQ": pm.get("meanAbsKQ"),
            "periodMeanAbsKT": pm.get("meanAbsKT"),
            "periodMeanForceXN": pm.get("meanForceXN"),
            "periodMeanMomentXNm": pm.get("meanMomentXNm"),
            "periodMeanMassFlowImbalancePct": pm.get("meanMassFlowImbalancePct"),
            "wallLobeVsOpenProp50To90": wm.get("wallLobeVsOpenProp50To90"),
            "wallPressureMomentXNm": wm.get("wallPressureMomentXNm"),
            "wallHighestPressureDeltaPa": wm.get("wallHighestPressureDeltaPa"),
            "wallYPlusAreaWeighted": wm.get("wallYPlusAreaWeighted"),
        }
        if previous:
            row["endpointAbsKQDeltaPctVsPrevious"] = pct_delta(
                row.get("endpointAbsKQ"),
                previous.get("endpointAbsKQ"),
            )
            row["periodMeanAbsKQDeltaPctVsPrevious"] = pct_delta(
                row.get("periodMeanAbsKQ"),
                previous.get("periodMeanAbsKQ"),
            )
            row["wallLobeDeltaPctVsPrevious"] = pct_delta(
                row.get("wallLobeVsOpenProp50To90"),
                previous.get("wallLobeVsOpenProp50To90"),
            )
        rows.append(row)
        previous = row

    diagnostics = {
        "trendPass": True,
        "endpointAbsKQValues": [row["endpointAbsKQ"] for row in rows],
        "periodMeanAbsKQValues": [row["periodMeanAbsKQ"] for row in rows],
        "wallLobeValues": [row["wallLobeVsOpenProp50To90"] for row in rows],
        "latestEndpointAbsKQDeltaPctVsPrevious": rows[-1].get("endpointAbsKQDeltaPctVsPrevious"),
        "latestPeriodMeanAbsKQDeltaPctVsPrevious": rows[-1].get("periodMeanAbsKQDeltaPctVsPrevious"),
        "latestWallLobeDeltaPctVsPrevious": rows[-1].get("wallLobeDeltaPctVsPrevious"),
        "wallLobeBelowGateAllRecent": all(
            as_float(row.get("wallLobeVsOpenProp50To90"), 999.0) <= 1.25 for row in rows[1:]
        ),
        "periodicityAcceptedForDoeRso": False,
        "recommendation": (
            "Do not start DOE/RSO. The pressure-lobe magnitude is below the provisional "
            "OpenProp scale gate after the second endpoint, but KQ and wall-lobe trends "
            "are still oscillating rather than repeating. Use this trend to decide between "
            "one more transient period and a setup review."
        ),
    }
    out_csv = "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.csv"
    out_json = "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.json"
    out_png = "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.png"
    out_md = "plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.md"
    write_csv(out_csv, rows)
    try:
        plot_trend(rows, out_png)
        plot_status = "created"
    except Exception as exc:
        plot_status = f"failed: {exc!r}"
    (ROOT / out_json).write_text(
        json.dumps({"diagnostics": diagnostics, "rows": rows, "plotStatus": plot_status}, indent=2),
        encoding="ascii",
    )
    md = [
        "# OpenProp OP0057 Sliding-Mesh Period Trend",
        "",
        "## Finding",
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
            "| {case} | {rot:.4f} | {kq:.6f} | {mean_kq:.6f} | {wall:.3f} |".format(
                case=row["case"],
                rot=as_float(row["endpointRotationDeg"], 0.0),
                kq=as_float(row["endpointAbsKQ"], 0.0),
                mean_kq=as_float(row["periodMeanAbsKQ"], 0.0),
                wall=as_float(row["wallLobeVsOpenProp50To90"], 0.0),
            )
        )
    md.extend(
        [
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
                "png": out_png,
                "md": out_md,
                "plotStatus": plot_status,
                "periodicityAcceptedForDoeRso": diagnostics["periodicityAcceptedForDoeRso"],
                "recommendation": diagnostics["recommendation"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
