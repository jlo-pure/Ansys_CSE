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
        "transientScheme": summary.get("transientScheme", "first-order"),
        "endpointRotationDeg": endpoint.get("cumulativeApproxRotationDeg"),
        "endpointStep": endpoint.get("cumulativeTimeStep"),
        "endpointForceXN": sample_force_x(endpoint),
        "endpointMomentXNm": endpoint.get("momentXNm"),
        "endpointAbsKQ": coeffs.get("absKQFromMx"),
        "endpointAbsKT": coeffs.get("absKTFromFx"),
        "endpointMassFlowImbalancePct": endpoint.get("massFlowImbalancePctOfInlet"),
        "periodMeanAbsKQ": mean(sample_coeff(sample, "absKQFromMx") for sample in samples),
        "periodMeanAbsKT": mean(sample_coeff(sample, "absKTFromFx") for sample in samples),
        "periodMeanMassFlowImbalancePct": mean(sample.get("massFlowImbalancePctOfInlet") for sample in samples),
        "wallProbeSuccess": wall.get("success") is True,
        "wallPressureMomentXNm": wall_moment,
        "wallLobeVsOpenProp50To90": abs(wall_moment) / abs(openprop_sector_moment)
        if wall_moment is not None and openprop_sector_moment
        else None,
        "wallPreferredPressureMeanPa": preferred.get("pressurePaAreaWeighted"),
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

    labels = [
        "1080 base",
        "1200 full dt",
        "1200 half dt",
        "1200 2nd order",
        "1320 2nd order",
        "1440 2nd order",
        "1560 2nd order",
    ]
    x = list(range(len(rows)))
    endpoint_kq = [as_float(row["endpointAbsKQ"]) for row in rows]
    mean_kq = [as_float(row["periodMeanAbsKQ"]) for row in rows]
    wall = [as_float(row["wallLobeVsOpenProp50To90"]) for row in rows]

    fig, ax1 = plt.subplots(figsize=(10.5, 4.8))
    ax1.plot(x, endpoint_kq, marker="o", color="#1f77b4", label="Endpoint absKQ")
    ax1.plot(x, mean_kq, marker="s", color="#2ca02c", label="Period mean absKQ")
    ax1.set_xticks(x, labels, rotation=0)
    ax1.set_ylabel("KQ")
    ax1.grid(True, alpha=0.3)

    ax2 = ax1.twinx()
    ax2.plot(x, wall, marker="^", color="#d62728", label="Wall-lobe / OpenProp")
    ax2.axhline(1.25, color="#d62728", linestyle="--", alpha=0.35, linewidth=1, label="1.25 wall-lobe gate")
    ax2.set_ylabel("50-90%R wall-lobe ratio")
    lines = ax1.get_lines() + ax2.get_lines()
    ax1.legend(lines, [line.get_label() for line in lines], loc="upper left")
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
            "hiiter10_1080deg_base",
            "pyfluent_mrf_runs/openprop_sliding_mesh_hiiter10_op0057_from960deg_dt0009921875_n160_20260526_0918/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_hiiter10_1080_dt0009921875_20260526_0932/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1200deg_full_dt",
            "pyfluent_mrf_runs/openprop_sliding_mesh_hiiter10_op0057_from1080deg_dt0009921875_n160_20260526_0945/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_hiiter10_1200_dt0009921875_20260526_0956/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1200deg_half_dt",
            "pyfluent_mrf_runs/openprop_sliding_mesh_dt_half_op0057_from1080deg_dt00049609375_n320_20260526_1005/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_dt_half_1200_dt00049609375_20260526_1346/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1200deg_half_dt_second_order",
            "pyfluent_mrf_runs/openprop_sliding_mesh_second_order_op0057_from1080deg_dt00049609375_n320_20260526_1416/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_second_order_1200_dt00049609375_20260526_1441/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1320deg_half_dt_second_order",
            "pyfluent_mrf_runs/openprop_sliding_mesh_second_order_op0057_from1200deg_dt00049609375_n320_20260526_1452/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_second_order_1320_dt00049609375_20260526_1532/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1440deg_half_dt_second_order",
            "pyfluent_mrf_runs/openprop_sliding_mesh_second_order_op0057_from1320deg_dt00049609375_n320_20260526_1535/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_second_order_1440_dt00049609375_20260526_1608/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
        summarize_run(
            "hiiter10_1560deg_half_dt_second_order",
            "pyfluent_mrf_runs/openprop_sliding_mesh_second_order_op0057_from1440deg_dt00049609375_n320_20260526_1614/openprop_sliding_mesh_feasibility_summary.json",
            "pyfluent_mrf_runs/openprop_wall_lobe_probe_op0057_second_order_1560_dt00049609375_20260526_1657/openprop_wall_lobe_probe_summary.json",
            openprop_sector_moment,
        ),
    ]
    base = rows[0]
    full_dt = rows[1]
    half_dt = rows[2]
    second_order = rows[3]
    second_order_1320 = rows[4]
    second_order_1440 = rows[5]
    second_order_1560 = rows[6]
    half_dt.update(
        {
            "endpointAbsKQDeltaPctVsFullDt1200": pct_delta(half_dt["endpointAbsKQ"], full_dt["endpointAbsKQ"]),
            "periodMeanAbsKQDeltaPctVsFullDt1200": pct_delta(half_dt["periodMeanAbsKQ"], full_dt["periodMeanAbsKQ"]),
            "wallLobeDeltaPctVsFullDt1200": pct_delta(
                half_dt["wallLobeVsOpenProp50To90"], full_dt["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVs1080Base": pct_delta(half_dt["endpointAbsKQ"], base["endpointAbsKQ"]),
            "periodMeanAbsKQDeltaPctVs1080Base": pct_delta(half_dt["periodMeanAbsKQ"], base["periodMeanAbsKQ"]),
            "wallLobeDeltaPctVs1080Base": pct_delta(
                half_dt["wallLobeVsOpenProp50To90"], base["wallLobeVsOpenProp50To90"]
            ),
        }
    )
    second_order.update(
        {
            "endpointAbsKQDeltaPctVsHalfDt1200": pct_delta(
                second_order["endpointAbsKQ"], half_dt["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVsHalfDt1200": pct_delta(
                second_order["periodMeanAbsKQ"], half_dt["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVsHalfDt1200": pct_delta(
                second_order["wallLobeVsOpenProp50To90"], half_dt["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVs1080Base": pct_delta(
                second_order["endpointAbsKQ"], base["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVs1080Base": pct_delta(
                second_order["periodMeanAbsKQ"], base["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVs1080Base": pct_delta(
                second_order["wallLobeVsOpenProp50To90"], base["wallLobeVsOpenProp50To90"]
            ),
        }
    )
    second_order_1320.update(
        {
            "endpointAbsKQDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1320["endpointAbsKQ"], second_order["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1320["periodMeanAbsKQ"], second_order["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1320["wallLobeVsOpenProp50To90"], second_order["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVs1080Base": pct_delta(
                second_order_1320["endpointAbsKQ"], base["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVs1080Base": pct_delta(
                second_order_1320["periodMeanAbsKQ"], base["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVs1080Base": pct_delta(
                second_order_1320["wallLobeVsOpenProp50To90"], base["wallLobeVsOpenProp50To90"]
            ),
        }
    )
    second_order_1440.update(
        {
            "endpointAbsKQDeltaPctVsSecondOrder1320": pct_delta(
                second_order_1440["endpointAbsKQ"], second_order_1320["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVsSecondOrder1320": pct_delta(
                second_order_1440["periodMeanAbsKQ"], second_order_1320["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVsSecondOrder1320": pct_delta(
                second_order_1440["wallLobeVsOpenProp50To90"], second_order_1320["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1440["endpointAbsKQ"], second_order["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1440["periodMeanAbsKQ"], second_order["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1440["wallLobeVsOpenProp50To90"], second_order["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVs1080Base": pct_delta(
                second_order_1440["endpointAbsKQ"], base["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVs1080Base": pct_delta(
                second_order_1440["periodMeanAbsKQ"], base["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVs1080Base": pct_delta(
                second_order_1440["wallLobeVsOpenProp50To90"], base["wallLobeVsOpenProp50To90"]
            ),
        }
    )
    second_order_1560.update(
        {
            "endpointAbsKQDeltaPctVsSecondOrder1440": pct_delta(
                second_order_1560["endpointAbsKQ"], second_order_1440["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVsSecondOrder1440": pct_delta(
                second_order_1560["periodMeanAbsKQ"], second_order_1440["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVsSecondOrder1440": pct_delta(
                second_order_1560["wallLobeVsOpenProp50To90"], second_order_1440["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVsSecondOrder1320": pct_delta(
                second_order_1560["endpointAbsKQ"], second_order_1320["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVsSecondOrder1320": pct_delta(
                second_order_1560["periodMeanAbsKQ"], second_order_1320["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVsSecondOrder1320": pct_delta(
                second_order_1560["wallLobeVsOpenProp50To90"], second_order_1320["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1560["endpointAbsKQ"], second_order["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1560["periodMeanAbsKQ"], second_order["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVsSecondOrder1200": pct_delta(
                second_order_1560["wallLobeVsOpenProp50To90"], second_order["wallLobeVsOpenProp50To90"]
            ),
            "endpointAbsKQDeltaPctVs1080Base": pct_delta(
                second_order_1560["endpointAbsKQ"], base["endpointAbsKQ"]
            ),
            "periodMeanAbsKQDeltaPctVs1080Base": pct_delta(
                second_order_1560["periodMeanAbsKQ"], base["periodMeanAbsKQ"]
            ),
            "wallLobeDeltaPctVs1080Base": pct_delta(
                second_order_1560["wallLobeVsOpenProp50To90"], base["wallLobeVsOpenProp50To90"]
            ),
        }
    )
    diagnostics = {
        "timestepSensitivityAuditPass": True,
        "readyForDoeRso": False,
        "periodicityAcceptedForDoeRso": False,
        "halfDtImprovesKQVsFullDt1200": as_float(half_dt["endpointAbsKQ"]) < as_float(full_dt["endpointAbsKQ"]),
        "halfDtImprovesWallLobeVsFullDt1200": as_float(half_dt["wallLobeVsOpenProp50To90"]) < as_float(
            full_dt["wallLobeVsOpenProp50To90"]
        ),
        "halfDtWallLobeBelowGate": as_float(half_dt["wallLobeVsOpenProp50To90"], 999.0) <= 1.25,
        "halfDtEndpointAbsKQDeltaPctVsFullDt1200": half_dt["endpointAbsKQDeltaPctVsFullDt1200"],
        "halfDtPeriodMeanAbsKQDeltaPctVsFullDt1200": half_dt["periodMeanAbsKQDeltaPctVsFullDt1200"],
        "halfDtWallLobeDeltaPctVsFullDt1200": half_dt["wallLobeDeltaPctVsFullDt1200"],
        "halfDtEndpointAbsKQDeltaPctVs1080Base": half_dt["endpointAbsKQDeltaPctVs1080Base"],
        "halfDtPeriodMeanAbsKQDeltaPctVs1080Base": half_dt["periodMeanAbsKQDeltaPctVs1080Base"],
        "halfDtWallLobeDeltaPctVs1080Base": half_dt["wallLobeDeltaPctVs1080Base"],
        "secondOrderImprovesKQVsHalfDt1200": as_float(second_order["endpointAbsKQ"]) < as_float(
            half_dt["endpointAbsKQ"]
        ),
        "secondOrderImprovesWallLobeVsHalfDt1200": as_float(second_order["wallLobeVsOpenProp50To90"]) < as_float(
            half_dt["wallLobeVsOpenProp50To90"]
        ),
        "secondOrderWallLobeBelowGate": as_float(second_order["wallLobeVsOpenProp50To90"], 999.0) <= 1.25,
        "secondOrderEndpointAbsKQDeltaPctVsHalfDt1200": second_order[
            "endpointAbsKQDeltaPctVsHalfDt1200"
        ],
        "secondOrderPeriodMeanAbsKQDeltaPctVsHalfDt1200": second_order[
            "periodMeanAbsKQDeltaPctVsHalfDt1200"
        ],
        "secondOrderWallLobeDeltaPctVsHalfDt1200": second_order["wallLobeDeltaPctVsHalfDt1200"],
        "secondOrderEndpointAbsKQDeltaPctVs1080Base": second_order[
            "endpointAbsKQDeltaPctVs1080Base"
        ],
        "secondOrderPeriodMeanAbsKQDeltaPctVs1080Base": second_order[
            "periodMeanAbsKQDeltaPctVs1080Base"
        ],
        "secondOrderWallLobeDeltaPctVs1080Base": second_order["wallLobeDeltaPctVs1080Base"],
        "secondOrder1320EndpointAbsKQDeltaPctVsSecondOrder1200": second_order_1320[
            "endpointAbsKQDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1320PeriodMeanAbsKQDeltaPctVsSecondOrder1200": second_order_1320[
            "periodMeanAbsKQDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1320WallLobeDeltaPctVsSecondOrder1200": second_order_1320[
            "wallLobeDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1320EndpointAbsKQDeltaPctVs1080Base": second_order_1320[
            "endpointAbsKQDeltaPctVs1080Base"
        ],
        "secondOrder1320PeriodMeanAbsKQDeltaPctVs1080Base": second_order_1320[
            "periodMeanAbsKQDeltaPctVs1080Base"
        ],
        "secondOrder1320WallLobeDeltaPctVs1080Base": second_order_1320["wallLobeDeltaPctVs1080Base"],
        "secondOrder1320WallLobeBelowGate": as_float(second_order_1320["wallLobeVsOpenProp50To90"], 999.0) <= 1.25,
        "secondOrder1320EndpointNearlyPeriodicVsSecondOrder1200At5Pct": abs(
            as_float(second_order_1320["endpointAbsKQDeltaPctVsSecondOrder1200"], 999.0)
        )
        <= 5.0,
        "secondOrder1320PeriodMeanNearlyPeriodicVsSecondOrder1200At5Pct": abs(
            as_float(second_order_1320["periodMeanAbsKQDeltaPctVsSecondOrder1200"], 999.0)
        )
        <= 5.0,
        "secondOrder1440EndpointAbsKQDeltaPctVsSecondOrder1320": second_order_1440[
            "endpointAbsKQDeltaPctVsSecondOrder1320"
        ],
        "secondOrder1440PeriodMeanAbsKQDeltaPctVsSecondOrder1320": second_order_1440[
            "periodMeanAbsKQDeltaPctVsSecondOrder1320"
        ],
        "secondOrder1440WallLobeDeltaPctVsSecondOrder1320": second_order_1440[
            "wallLobeDeltaPctVsSecondOrder1320"
        ],
        "secondOrder1440EndpointAbsKQDeltaPctVsSecondOrder1200": second_order_1440[
            "endpointAbsKQDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1440PeriodMeanAbsKQDeltaPctVsSecondOrder1200": second_order_1440[
            "periodMeanAbsKQDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1440WallLobeDeltaPctVsSecondOrder1200": second_order_1440[
            "wallLobeDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1440EndpointAbsKQDeltaPctVs1080Base": second_order_1440[
            "endpointAbsKQDeltaPctVs1080Base"
        ],
        "secondOrder1440PeriodMeanAbsKQDeltaPctVs1080Base": second_order_1440[
            "periodMeanAbsKQDeltaPctVs1080Base"
        ],
        "secondOrder1440WallLobeDeltaPctVs1080Base": second_order_1440["wallLobeDeltaPctVs1080Base"],
        "secondOrder1440WallLobeBelowGate": as_float(second_order_1440["wallLobeVsOpenProp50To90"], 999.0) <= 1.25,
        "secondOrder1440EndpointNearlyPeriodicVsSecondOrder1200At5Pct": abs(
            as_float(second_order_1440["endpointAbsKQDeltaPctVsSecondOrder1200"], 999.0)
        )
        <= 5.0,
        "secondOrder1440PeriodMeanNearlyPeriodicVsSecondOrder1200At5Pct": abs(
            as_float(second_order_1440["periodMeanAbsKQDeltaPctVsSecondOrder1200"], 999.0)
        )
        <= 5.0,
        "secondOrder1560EndpointAbsKQDeltaPctVsSecondOrder1440": second_order_1560[
            "endpointAbsKQDeltaPctVsSecondOrder1440"
        ],
        "secondOrder1560PeriodMeanAbsKQDeltaPctVsSecondOrder1440": second_order_1560[
            "periodMeanAbsKQDeltaPctVsSecondOrder1440"
        ],
        "secondOrder1560WallLobeDeltaPctVsSecondOrder1440": second_order_1560[
            "wallLobeDeltaPctVsSecondOrder1440"
        ],
        "secondOrder1560EndpointAbsKQDeltaPctVsSecondOrder1320": second_order_1560[
            "endpointAbsKQDeltaPctVsSecondOrder1320"
        ],
        "secondOrder1560PeriodMeanAbsKQDeltaPctVsSecondOrder1320": second_order_1560[
            "periodMeanAbsKQDeltaPctVsSecondOrder1320"
        ],
        "secondOrder1560WallLobeDeltaPctVsSecondOrder1320": second_order_1560[
            "wallLobeDeltaPctVsSecondOrder1320"
        ],
        "secondOrder1560EndpointAbsKQDeltaPctVsSecondOrder1200": second_order_1560[
            "endpointAbsKQDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1560PeriodMeanAbsKQDeltaPctVsSecondOrder1200": second_order_1560[
            "periodMeanAbsKQDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1560WallLobeDeltaPctVsSecondOrder1200": second_order_1560[
            "wallLobeDeltaPctVsSecondOrder1200"
        ],
        "secondOrder1560EndpointAbsKQDeltaPctVs1080Base": second_order_1560[
            "endpointAbsKQDeltaPctVs1080Base"
        ],
        "secondOrder1560PeriodMeanAbsKQDeltaPctVs1080Base": second_order_1560[
            "periodMeanAbsKQDeltaPctVs1080Base"
        ],
        "secondOrder1560WallLobeDeltaPctVs1080Base": second_order_1560["wallLobeDeltaPctVs1080Base"],
        "secondOrder1560WallLobeBelowGate": as_float(second_order_1560["wallLobeVsOpenProp50To90"], 999.0) <= 1.25,
        "secondOrder1560EndpointNearlyPeriodicVsSecondOrder1200At5Pct": abs(
            as_float(second_order_1560["endpointAbsKQDeltaPctVsSecondOrder1200"], 999.0)
        )
        <= 5.0,
        "secondOrder1560PeriodMeanNearlyPeriodicVsSecondOrder1200At5Pct": abs(
            as_float(second_order_1560["periodMeanAbsKQDeltaPctVsSecondOrder1200"], 999.0)
        )
        <= 5.0,
        "recommendation": (
            "Do not start DOE/RSO. The second-order half-step continuation from 1440 to 1560 degrees "
            "keeps climbing and is back above the wall-lobe gate. Endpoint KQ is close to the 1200-degree "
            "second-order endpoint, but period mean and wall loading are not repeatable and the 1320-degree "
            "low point did not establish a useful periodic baseline. This keeps the model outside an "
            "industry-standard periodic/timestep-independent baseline. Stop blind sector extensions and "
            "run a setup/physics review focused on the sliding-mesh oscillation before spending more CFD "
            "time."
        ),
    }

    out_csv = "plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.csv"
    out_json = "plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.json"
    out_png = "plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.png"
    out_md = "plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.md"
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
        "# OpenProp OP0057 Sliding-Mesh Timestep Sensitivity",
        "",
        "## Decision",
        "",
        diagnostics["recommendation"],
        "",
        "## Key Metrics",
        "",
        "| Case | Scheme | dt s | steps | Rotation deg | endpoint absKQ | period mean absKQ | wall-lobe / OpenProp | mass imbalance % |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        md.append(
            "| {case} | {scheme} | {dt:.12f} | {steps} | {rot:.4f} | {kq:.6f} | {mean_kq:.6f} | {wall:.3f} | {imb:.8f} |".format(
                case=row["case"],
                scheme=row["transientScheme"],
                dt=as_float(row["timeStepSizeS"], 0.0),
                steps=int(row["timeStepCount"]),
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
            "## Half-Step Delta",
            "",
            "- Endpoint absKQ vs full-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["halfDtEndpointAbsKQDeltaPctVsFullDt1200"], 0.0)
            ),
            "- Period mean absKQ vs full-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["halfDtPeriodMeanAbsKQDeltaPctVsFullDt1200"], 0.0)
            ),
            "- Wall-lobe ratio vs full-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["halfDtWallLobeDeltaPctVsFullDt1200"], 0.0)
            ),
            "- Endpoint absKQ vs 1080 deg base: `{:.2f}%`".format(
                as_float(diagnostics["halfDtEndpointAbsKQDeltaPctVs1080Base"], 0.0)
            ),
            "- Wall-lobe ratio vs 1080 deg base: `{:.2f}%`".format(
                as_float(diagnostics["halfDtWallLobeDeltaPctVs1080Base"], 0.0)
            ),
            "",
            "## Second-Order Delta",
            "",
            "- Endpoint absKQ vs first-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrderEndpointAbsKQDeltaPctVsHalfDt1200"], 0.0)
            ),
            "- Period mean absKQ vs first-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrderPeriodMeanAbsKQDeltaPctVsHalfDt1200"], 0.0)
            ),
            "- Wall-lobe ratio vs first-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrderWallLobeDeltaPctVsHalfDt1200"], 0.0)
            ),
            "- Endpoint absKQ vs 1080 deg base: `{:.2f}%`".format(
                as_float(diagnostics["secondOrderEndpointAbsKQDeltaPctVs1080Base"], 0.0)
            ),
            "- Wall-lobe ratio vs 1080 deg base: `{:.2f}%`".format(
                as_float(diagnostics["secondOrderWallLobeDeltaPctVs1080Base"], 0.0)
            ),
            "",
            "## Second-Order 1320 Delta",
            "",
            "- Endpoint absKQ vs second-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1320EndpointAbsKQDeltaPctVsSecondOrder1200"], 0.0)
            ),
            "- Period mean absKQ vs second-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1320PeriodMeanAbsKQDeltaPctVsSecondOrder1200"], 0.0)
            ),
            "- Wall-lobe ratio vs second-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1320WallLobeDeltaPctVsSecondOrder1200"], 0.0)
            ),
            "- Endpoint absKQ vs 1080 deg base: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1320EndpointAbsKQDeltaPctVs1080Base"], 0.0)
            ),
            "- Wall-lobe ratio vs 1080 deg base: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1320WallLobeDeltaPctVs1080Base"], 0.0)
            ),
            "",
            "## Second-Order 1440 Delta",
            "",
            "- Endpoint absKQ vs second-order half-step 1320 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1440EndpointAbsKQDeltaPctVsSecondOrder1320"], 0.0)
            ),
            "- Period mean absKQ vs second-order half-step 1320 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1440PeriodMeanAbsKQDeltaPctVsSecondOrder1320"], 0.0)
            ),
            "- Wall-lobe ratio vs second-order half-step 1320 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1440WallLobeDeltaPctVsSecondOrder1320"], 0.0)
            ),
            "- Endpoint absKQ vs second-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1440EndpointAbsKQDeltaPctVsSecondOrder1200"], 0.0)
            ),
            "- Wall-lobe ratio vs second-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1440WallLobeDeltaPctVsSecondOrder1200"], 0.0)
            ),
            "",
            "## Second-Order 1560 Delta",
            "",
            "- Endpoint absKQ vs second-order half-step 1440 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1560EndpointAbsKQDeltaPctVsSecondOrder1440"], 0.0)
            ),
            "- Period mean absKQ vs second-order half-step 1440 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1560PeriodMeanAbsKQDeltaPctVsSecondOrder1440"], 0.0)
            ),
            "- Wall-lobe ratio vs second-order half-step 1440 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1560WallLobeDeltaPctVsSecondOrder1440"], 0.0)
            ),
            "- Endpoint absKQ vs second-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1560EndpointAbsKQDeltaPctVsSecondOrder1200"], 0.0)
            ),
            "- Wall-lobe ratio vs second-order half-step 1200 deg: `{:.2f}%`".format(
                as_float(diagnostics["secondOrder1560WallLobeDeltaPctVsSecondOrder1200"], 0.0)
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
