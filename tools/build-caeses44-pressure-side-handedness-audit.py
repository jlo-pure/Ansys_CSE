import argparse
import csv
import json
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def get_path(row, keys, default=None):
    value = row
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return default
        value = value[key]
    return value


def fmt(value, digits=6):
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def expected_high_pressure_side(omega_rad_s):
    if omega_rad_s is None:
        return None
    # Shaft axis is +X. e_theta=(0,-z/r,y/r), so positive omega moves the
    # blade in +e_theta and the relative incoming tangential component is
    # -e_theta. The pressure face should oppose that relative inflow.
    return "negative_nTheta" if omega_rad_s > 0.0 else "positive_nTheta"


def selected_side_bands(summary, threshold):
    bands = get_path(
        summary,
        ["reports", "surfaceMomentDecomposition", "tangentialNormalSidePressureAudit", "bands"],
        [],
    )
    wanted = {"blade_50_to_80R", "blade_80_to_90R"}
    rows = []
    for band in bands:
        if band.get("label") not in wanted:
            continue
        if abs(as_float(band.get("normalThetaAbsThreshold"), -999.0) - threshold) > 1.0e-9:
            continue
        rows.append(band)
    return rows


def chord_weighted_pitch_margin(source_section):
    stations = source_section.get("stations") or []
    weight_sum = 0.0
    margin_deg = 0.0
    margin_in = 0.0
    negative_count = 0
    count = 0
    for row in stations:
        station = as_float(row.get("rOverR"))
        if station is None or station < 0.5 or station > 0.9:
            continue
        chord = as_float(row.get("chordMm"), 1.0)
        pitch_minus_deg = as_float(row.get("pitchMinusAdvanceDeg"))
        pitch_in = as_float(row.get("pitchIn"))
        advance_ratio = as_float(get_path(source_section, ["inputs", "advanceRatioJ"]))
        diameter_in = as_float(get_path(source_section, ["inputs", "diameterIn"]))
        if pitch_minus_deg is None or pitch_in is None or advance_ratio is None or diameter_in is None:
            continue
        pitch_minus_in = pitch_in - advance_ratio * diameter_in
        count += 1
        if pitch_minus_in < 0.0:
            negative_count += 1
        weight_sum += chord
        margin_deg += pitch_minus_deg * chord
        margin_in += pitch_minus_in * chord
    if weight_sum <= 0.0:
        return {
            "stationCount": count,
            "negativeStationCount": negative_count,
            "chordWeightedPitchMinusAdvanceDeg": None,
            "chordWeightedPitchMinusAdvanceIn": None,
        }
    return {
        "stationCount": count,
        "negativeStationCount": negative_count,
        "chordWeightedPitchMinusAdvanceDeg": margin_deg / weight_sum,
        "chordWeightedPitchMinusAdvanceIn": margin_in / weight_sum,
    }


def build_report(mrf_summary, source_section, threshold):
    omega = as_float(mrf_summary.get("omegaRadS"))
    expected_side = expected_high_pressure_side(omega)
    side_rows = selected_side_bands(mrf_summary, threshold)
    for row in side_rows:
        row["expectedHighPressureSide"] = expected_side
        row["matchesExpected"] = row.get("highPressureSide") == expected_side

    wall_speed = get_path(
        mrf_summary,
        ["reports", "wallFieldDiagnostics", "wallSpeedCheck", "velocity-magnitude"],
        {},
    )
    yplus = get_path(mrf_summary, ["reports", "loadingHealth", "yPlus"], {})
    coeffs = get_path(mrf_summary, ["reports", "coefficients"], {})
    loading = get_path(mrf_summary, ["reports", "loadingHealth"], {})
    force = get_path(mrf_summary, ["reports", "force"], [])
    pressure_force = get_path(mrf_summary, ["reports", "pressureForce"], [])
    viscous_force = get_path(mrf_summary, ["reports", "viscousForce"], [])
    pitch_margin = chord_weighted_pitch_margin(source_section)

    all_side_rows_match = bool(side_rows) and all(bool(row.get("matchesExpected")) for row in side_rows)
    wall_speed_mean = as_float(wall_speed.get("meanObservedOverExpected"))
    wall_speed_ok = wall_speed_mean is not None and 0.9 <= wall_speed_mean <= 1.1
    yplus_p95 = as_float(yplus.get("p95"))
    yplus_reject = yplus_p95 is not None and yplus_p95 > 300.0

    if not all_side_rows_match:
        status = "PRESSURE_SIDE_HANDEDNESS_MISMATCH"
    elif yplus_reject:
        status = "PRESSURE_SIDE_MATCHES_WALL_TREATMENT_REJECTED"
    else:
        status = "PRESSURE_SIDE_HANDEDNESS_NO_GROSS_INVERSION"

    return {
        "status": status,
        "inputs": {
            "mrfSummary": str(mrf_summary.get("runDir") or ""),
            "omegaRadS": omega,
            "axialFlowDirection": mrf_summary.get("axialFlowDirection"),
            "inletVelocityMS": mrf_summary.get("inletVelocityMS"),
            "normalThetaAbsThreshold": threshold,
            "expectedHighPressureSide": expected_side,
            "sourceSectionStatus": source_section.get("status"),
        },
        "sourcePitchMargin": pitch_margin,
        "sideBands": side_rows,
        "solverChecks": {
            "forceN": force,
            "pressureForceN": pressure_force,
            "viscousForceN": viscous_force,
            "momentXNm": get_path(mrf_summary, ["reports", "momentXNm"]),
            "absKT": coeffs.get("absKTFromFx"),
            "absKQ": coeffs.get("absKQFromMx"),
            "absEta0": coeffs.get("absEta0"),
            "pressureMomentXFractionOfTotal": loading.get("pressureMomentXFractionOfTotal"),
            "pressureRangePa": loading.get("pressureRangePa"),
            "wallSpeedMeanObservedOverExpected": wall_speed.get("meanObservedOverExpected"),
            "wallSpeedMinObservedOverExpected": wall_speed.get("minObservedOverExpected"),
            "wallSpeedMaxObservedOverExpected": wall_speed.get("maxObservedOverExpected"),
            "yPlusP95": yplus.get("p95"),
            "yPlusAreaWeightedMean": yplus.get("areaWeightedMean"),
        },
        "decision": {
            "pressureSideHandedness": (
                "No gross tangential pressure-side inversion detected."
                if all_side_rows_match
                else "Observed high-pressure side does not match expected tangential side."
            ),
            "wallMotion": (
                "Wall speed is consistent with omega*r."
                if wall_speed_ok
                else "Wall speed check is outside the 0.9-1.1 screening band."
            ),
            "wallTreatment": (
                "Reject near-wall treatment for this smoke because y+ p95 is above 300."
                if yplus_reject
                else "Near-wall y+ is not rejected by the coarse p95>300 screen."
            ),
            "nextGate": (
                "Repair/prove near-wall mesh scale or inspect axial pressure/field slices; do not continue DOE/RSO."
                if all_side_rows_match
                else "Audit CAESES handedness/pressure-side construction before more CFD."
            ),
        },
    }


def write_csv(path, data):
    fieldnames = [
        "label",
        "rMinOverR",
        "rMaxOverR",
        "normalThetaAbsThreshold",
        "expectedHighPressureSide",
        "observedHighPressureSide",
        "matchesExpected",
        "positiveNThetaPressureAreaWeightedMeanPa",
        "negativeNThetaPressureAreaWeightedMeanPa",
        "highMinusLowPressureAreaWeightedMeanPa",
        "positiveNThetaPressureMomentXNm",
        "negativeNThetaPressureMomentXNm",
        "classifiedPressureMomentXNm",
        "classifiedAreaFraction",
    ]
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in data["sideBands"]:
            writer.writerow(
                {
                    "label": row.get("label"),
                    "rMinOverR": row.get("rMinOverR"),
                    "rMaxOverR": row.get("rMaxOverR"),
                    "normalThetaAbsThreshold": row.get("normalThetaAbsThreshold"),
                    "expectedHighPressureSide": row.get("expectedHighPressureSide"),
                    "observedHighPressureSide": row.get("highPressureSide"),
                    "matchesExpected": row.get("matchesExpected"),
                    "positiveNThetaPressureAreaWeightedMeanPa": row.get(
                        "positiveNThetaPressureAreaWeightedMeanPa"
                    ),
                    "negativeNThetaPressureAreaWeightedMeanPa": row.get(
                        "negativeNThetaPressureAreaWeightedMeanPa"
                    ),
                    "highMinusLowPressureAreaWeightedMeanPa": row.get(
                        "highMinusLowPressureAreaWeightedMeanPa"
                    ),
                    "positiveNThetaPressureMomentXNm": row.get("positiveNThetaPressureMomentXNm"),
                    "negativeNThetaPressureMomentXNm": row.get("negativeNThetaPressureMomentXNm"),
                    "classifiedPressureMomentXNm": row.get("classifiedPressureMomentXNm"),
                    "classifiedAreaFraction": row.get("classifiedAreaFraction"),
                }
            )


def write_markdown(path, data):
    checks = data["solverChecks"]
    pitch = data["sourcePitchMargin"]
    md = [
        "# CAESES 15x23p Pitch23 Pressure-Side Handedness Audit - 2026-05-29",
        "",
        f"Status: `{data['status']}`",
        "",
        "## Purpose",
        "",
        "This is a fixed-geometry diagnostic for the repaired pitch23 full-360 branch. It checks whether the observed high-pressure side is on the expected tangential side for the requested rotation, using Fluent's side-resolved pressure diagnostic where source-side labels are not preserved.",
        "",
        "## Inputs",
        "",
        f"- omega: `{fmt(data['inputs']['omegaRadS'])} rad/s`",
        f"- axial flow direction: `{data['inputs']['axialFlowDirection']}`",
        f"- inlet velocity: `{fmt(data['inputs']['inletVelocityMS'], 5)} m/s`",
        f"- expected high-pressure side: `{data['inputs']['expectedHighPressureSide']}`",
        f"- normal theta threshold: `{data['inputs']['normalThetaAbsThreshold']}`",
        f"- source section status: `{data['inputs']['sourceSectionStatus']}`",
        "",
        "## Source Pitch Screen",
        "",
        f"- main-span stations checked: `{pitch['stationCount']}`",
        f"- negative pitch-minus-advance stations: `{pitch['negativeStationCount']}`",
        f"- chord-weighted pitch-minus-advance: `{fmt(pitch['chordWeightedPitchMinusAdvanceDeg'], 4)} deg`, `{fmt(pitch['chordWeightedPitchMinusAdvanceIn'], 4)} in`",
        "",
        "## Side Pressure Bands",
        "",
        "| band | expected high side | observed high side | match | +nTheta mean Pa | -nTheta mean Pa | high-low Pa | pressure Mx N m | area fraction |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in data["sideBands"]:
        md.append(
            "| "
            + " | ".join(
                [
                    str(row.get("label")),
                    str(row.get("expectedHighPressureSide")),
                    str(row.get("highPressureSide")),
                    str(row.get("matchesExpected")),
                    fmt(row.get("positiveNThetaPressureAreaWeightedMeanPa"), 1),
                    fmt(row.get("negativeNThetaPressureAreaWeightedMeanPa"), 1),
                    fmt(row.get("highMinusLowPressureAreaWeightedMeanPa"), 1),
                    fmt(row.get("classifiedPressureMomentXNm"), 4),
                    fmt(row.get("classifiedAreaFraction"), 4),
                ]
            )
            + " |"
        )
    md.extend(
        [
            "",
            "## Solver Checks",
            "",
            f"- `absKT`: `{fmt(checks['absKT'])}`",
            f"- `absKQ`: `{fmt(checks['absKQ'])}`",
            f"- `absEta0`: `{fmt(checks['absEta0'])}`",
            f"- pressure-force vector: `{checks['pressureForceN']}`",
            f"- viscous-force vector: `{checks['viscousForceN']}`",
            f"- pressure moment fraction of total: `{fmt(checks['pressureMomentXFractionOfTotal'], 4)}`",
            f"- wall speed observed/omega-r mean: `{fmt(checks['wallSpeedMeanObservedOverExpected'], 4)}`",
            f"- wall speed observed/omega-r min/max: `{fmt(checks['wallSpeedMinObservedOverExpected'], 4)}` / `{fmt(checks['wallSpeedMaxObservedOverExpected'], 4)}`",
            f"- y+ p95 / area-weighted mean: `{fmt(checks['yPlusP95'], 3)}` / `{fmt(checks['yPlusAreaWeightedMean'], 3)}`",
            "",
            "## Decision",
            "",
            f"- Pressure-side handedness: {data['decision']['pressureSideHandedness']}",
            f"- Wall motion: {data['decision']['wallMotion']}",
            f"- Wall treatment: {data['decision']['wallTreatment']}",
            f"- Next gate: {data['decision']['nextGate']}",
        ]
    )
    Path(path).write_text("\n".join(md) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mrf-summary", required=True)
    parser.add_argument("--source-section-json", required=True)
    parser.add_argument("--output-stem", required=True)
    parser.add_argument("--normal-theta-threshold", type=float, default=0.25)
    args = parser.parse_args()

    mrf_summary = load_json(args.mrf_summary)
    source_section = load_json(args.source_section_json)
    data = build_report(mrf_summary, source_section, args.normal_theta_threshold)

    output_stem = Path(args.output_stem)
    json_path = output_stem.with_suffix(".json")
    csv_path = output_stem.with_suffix(".csv")
    md_path = output_stem.with_suffix(".md")
    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    write_csv(csv_path, data)
    write_markdown(md_path, data)
    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "md": str(md_path), "status": data["status"]}, indent=2))


if __name__ == "__main__":
    main()
