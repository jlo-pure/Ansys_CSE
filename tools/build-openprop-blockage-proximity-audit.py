import argparse
import csv
import json
import math
import re
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def write_csv(path, rows):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    output = Path(path)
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


def circular_delta_deg(a, b):
    if a is None or b is None:
        return None
    delta = (a - b + 180.0) % 360.0 - 180.0
    return abs(delta)


def radius_from_centroid(centroid):
    if not centroid or len(centroid) < 3:
        return None
    return math.hypot(float(centroid[1]), float(centroid[2]))


def geometry_envelope(rows):
    blade_rows = [row for row in rows if str(row.get("label", "")).startswith("blade_")]
    rotor_rows = [row for row in rows if str(row.get("label", "")).startswith("blade_") or row.get("label") == "hub"]
    if not blade_rows or not rotor_rows:
        raise ValueError("STEP geometry audit does not include expected blade/hub rows.")

    def bounds(selected):
        return {
            "xMinM": min(as_float(row.get("bboxXMinM")) for row in selected),
            "xMaxM": max(as_float(row.get("bboxXMaxM")) for row in selected),
            "yMinM": min(as_float(row.get("bboxYMinM")) for row in selected),
            "yMaxM": max(as_float(row.get("bboxYMaxM")) for row in selected),
            "zMinM": min(as_float(row.get("bboxZMinM")) for row in selected),
            "zMaxM": max(as_float(row.get("bboxZMaxM")) for row in selected),
            "count": len(selected),
        }

    blade = bounds(blade_rows)
    rotor = bounds(rotor_rows)
    blade["xLengthM"] = blade["xMaxM"] - blade["xMinM"]
    rotor["xLengthM"] = rotor["xMaxM"] - rotor["xMinM"]
    return {"blade": blade, "rotor": rotor}


def mesh_volume_metrics(summary, summary_path):
    run_dir = Path(summary.get("runDir") or "")
    if not run_dir.exists():
        run_dir = Path(summary_path).parent
    transcript_paths = sorted(run_dir.glob("fluent-*.trn")) if run_dir.exists() else []
    transcript = ""
    transcript_path = None
    for candidate in transcript_paths:
        text = candidate.read_text(encoding="utf-8", errors="ignore")
        if "minimum volume" in text.lower() or "maximum volume" in text.lower():
            transcript = text
            transcript_path = candidate
            break
    min_match = re.search(r"minimum volume \(m3\):\s*([0-9.eE+-]+)", transcript)
    max_match = re.search(r"maximum volume \(m3\):\s*([0-9.eE+-]+)", transcript)
    min_volume = float(min_match.group(1)) if min_match else None
    max_volume = float(max_match.group(1)) if max_match else None
    return {
        "transcriptPath": str(transcript_path) if transcript_path else "",
        "minCellVolumeM3": min_volume,
        "maxCellVolumeM3": max_volume,
        "maxToMinCellVolumeRatio": max_volume / min_volume if min_volume not in (None, 0.0) and max_volume is not None else None,
        "localCellQualityAvailable": False,
        "localCellQualityNote": (
            "The retained PyFluent summaries contain global mesh volume checks, but no face/bin-resolved "
            "cell orthogonality, skewness, or volume data."
        ),
    }


def surface_lookup(rows):
    lookup = {}
    for row in rows:
        key = (row.get("sampleGroup"), row.get("label"), row.get("surface"))
        lookup[key] = row
    return lookup


def classify_surface(x, rotor_envelope):
    rotor_min = rotor_envelope["xMinM"]
    rotor_max = rotor_envelope["xMaxM"]
    if x is None:
        return "unknown", None
    if x < rotor_min:
        return "upstream_axial_cap", rotor_min - x
    if x > rotor_max:
        return "downstream_axial_cap", x - rotor_max
    return "within_rotor_axial_envelope", 0.0


def interface_rows(summary, audit, diameter_m, rotor_envelope):
    surface_metrics = summary.get("surfaceMetrics") or {}
    zones = summary.get("boundaryZoneMap") or {}
    lookup = surface_lookup(audit.get("surfaceRows") or [])
    rows = []
    for group, key in (
        ("rotating_interface", "rotatingInterfaceZones"),
        ("stationary_interface", "stationaryInterfaceZones"),
    ):
        for surface in zones.get(key) or []:
            metric = surface_metrics.get(surface) or {}
            centroid = metric.get("centroid") or []
            x = float(centroid[0]) if centroid else None
            radius = radius_from_centroid(centroid)
            kind, gap = classify_surface(x, rotor_envelope)
            surface_band = lookup.get((group, "blade_50_to_90R", surface)) or {}
            included = bool(surface_band)
            rows.append(
                {
                    "rowType": "interface_surface",
                    "sampleGroup": group,
                    "surface": surface,
                    "surfaceKind": kind,
                    "includedIn50To90Sample": included,
                    "centroidXM": x,
                    "centroidRadiusM": radius,
                    "centroidRadiusOverR": radius / (0.5 * diameter_m) if radius is not None and diameter_m else None,
                    "areaM2": metric.get("area"),
                    "axialGapToRotorEnvelopeM": gap,
                    "axialGapToRotorEnvelopeOverD": gap / diameter_m if gap is not None and diameter_m else None,
                    "faceCount50To90": surface_band.get("faceCount"),
                    "area50To90M2": surface_band.get("areaM2"),
                    "relativeFlowAngleBetaDeg": surface_band.get("relativeFlowAngleBetaDeg"),
                    "betaDeltaDeg": surface_band.get("betaDeltaDeg"),
                    "axialPositiveAreaFraction": surface_band.get("axialPositiveAreaFraction"),
                    "pressureAreaWeightedMeanPa": surface_band.get("pressureAreaWeightedMeanPa"),
                }
            )
    return rows


def band_rows(audit):
    rows = []
    for row in audit.get("bandRows") or []:
        if row.get("label") != "blade_50_to_90R":
            continue
        rows.append(
            {
                "rowType": "sample_group_band",
                "sampleGroup": row.get("sampleGroup"),
                "faceCount50To90": row.get("faceCount"),
                "surfaceCount": row.get("surfaceCount"),
                "area50To90M2": row.get("areaM2"),
                "thetaAreaWeightedDeg": row.get("thetaAreaWeightedDeg"),
                "relativeFlowAngleBetaDeg": row.get("relativeFlowAngleBetaDeg"),
                "betaDeltaDeg": row.get("betaDeltaDeg"),
                "axialVelocityAreaWeightedMps": row.get("axialVelocityAreaWeightedMps"),
                "axialPositiveAreaFraction": row.get("axialPositiveAreaFraction"),
                "pressureAreaWeightedMeanPa": row.get("pressureAreaWeightedMeanPa"),
            }
        )
    return rows


def low_beta_rows(audit):
    rows = []
    for row in audit.get("angularRows") or []:
        if row.get("sampleGroup") != "rotating_interface" or row.get("label") != "blade_50_to_90R":
            continue
        beta_delta = as_float(row.get("betaDeltaDeg"))
        if beta_delta is None or beta_delta >= -10.0:
            continue
        rows.append(
            {
                "rowType": "low_beta_angular_bin",
                "sampleGroup": row.get("sampleGroup"),
                "angularBin": row.get("angularBin"),
                "thetaBinMinDeg": row.get("thetaBinMinDeg"),
                "thetaBinMaxDeg": row.get("thetaBinMaxDeg"),
                "thetaAreaWeightedDeg": row.get("thetaAreaWeightedDeg"),
                "faceCount50To90": row.get("faceCount"),
                "area50To90M2": row.get("areaM2"),
                "relativeFlowAngleBetaDeg": row.get("relativeFlowAngleBetaDeg"),
                "betaDeltaDeg": row.get("betaDeltaDeg"),
                "axialVelocityAreaWeightedMps": row.get("axialVelocityAreaWeightedMps"),
                "axialPositiveAreaFraction": row.get("axialPositiveAreaFraction"),
                "pressureAreaWeightedMeanPa": row.get("pressureAreaWeightedMeanPa"),
            }
        )
    return rows


def area_sum(rows):
    return sum(as_float(row.get("area50To90M2"), 0.0) for row in rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--passage-audit",
        default="plans/OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_20260525.json",
    )
    parser.add_argument(
        "--passage-summary",
        default=(
            "pyfluent_mrf_runs/"
            "openprop_pyfluent_mrf_op0057_rootoverlap200_passage_it0_20260525_1250/"
            "openprop_pyfluent_mrf_summary.json"
        ),
    )
    parser.add_argument(
        "--step-geometry-csv",
        default="plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_STEP_20260525.csv",
    )
    parser.add_argument(
        "--csv",
        default="plans/OPENPROP_OP0057_BLOCKAGE_PROXIMITY_AUDIT_20260525.csv",
    )
    parser.add_argument(
        "--json",
        default="plans/OPENPROP_OP0057_BLOCKAGE_PROXIMITY_AUDIT_20260525.json",
    )
    args = parser.parse_args()

    audit = load_json(args.passage_audit)
    summary = load_json(args.passage_summary)
    envelope = geometry_envelope(load_csv(args.step_geometry_csv))
    diameter_m = as_float(summary.get("diameterM"), 0.381)
    mesh = mesh_volume_metrics(summary, args.passage_summary)
    interfaces = interface_rows(summary, audit, diameter_m, envelope["rotor"])
    groups = band_rows(audit)
    low_bins = low_beta_rows(audit)
    rows = groups + interfaces + low_bins

    rotating_interface_samples = [
        row
        for row in interfaces
        if row["sampleGroup"] == "rotating_interface" and row["includedIn50To90Sample"]
    ]
    rotating_cap_samples = [
        row
        for row in rotating_interface_samples
        if row["surfaceKind"] in ("upstream_axial_cap", "downstream_axial_cap")
    ]
    rotating_interface_band = next(
        (row for row in groups if row.get("sampleGroup") == "rotating_interface"),
        {},
    )
    wall_reference_band = next(
        (row for row in groups if row.get("sampleGroup") == "prop_walls_no_slip_reference"),
        {},
    )
    lowest = audit.get("lowestBetaRotatingInterfaceBin") or {}
    high_pressure = audit.get("highestPressureP95WallReferenceBin") or audit.get("highestPressureWallReferenceBin") or {}
    low_area = area_sum(low_bins)
    total_rotating_area = as_float(rotating_interface_band.get("area50To90M2"), 0.0)
    nearest_gap = min(
        (
            as_float(row.get("axialGapToRotorEnvelopeM"))
            for row in rotating_interface_samples
            if as_float(row.get("axialGapToRotorEnvelopeM")) is not None
        ),
        default=None,
    )
    diagnostics = {
        "summarySuccess": summary.get("success"),
        "sourceMode": summary.get("sourceMode"),
        "iterations": summary.get("iterations"),
        "processorCount": summary.get("processorCount"),
        "bladeEnvelope": envelope["blade"],
        "rotorEnvelope": envelope["rotor"],
        "mesh": mesh,
        "rotatingInterface50To90SampleSurfaceCount": len(rotating_interface_samples),
        "rotatingInterface50To90AxialCapSurfaceCount": len(rotating_cap_samples),
        "rotatingInterface50To90AllSamplesOnAxialCaps": (
            bool(rotating_interface_samples) and len(rotating_interface_samples) == len(rotating_cap_samples)
        ),
        "interfaceSurfaceProbeIsDirectPassagePlane": False,
        "nearestRotatingInterfaceSampleGapM": nearest_gap,
        "nearestRotatingInterfaceSampleGapOverDiameter": nearest_gap / diameter_m if nearest_gap is not None else None,
        "rotatingInterfaceFaceCount50To90": as_float(rotating_interface_band.get("faceCount50To90")),
        "wallReferenceFaceCount50To90": as_float(wall_reference_band.get("faceCount50To90")),
        "rotatingInterfaceBetaDeg": as_float(rotating_interface_band.get("relativeFlowAngleBetaDeg")),
        "wallReferenceBetaDeg": as_float(wall_reference_band.get("relativeFlowAngleBetaDeg")),
        "rotatingMinusWallReferenceBetaDeg": (
            as_float(rotating_interface_band.get("relativeFlowAngleBetaDeg"))
            - as_float(wall_reference_band.get("relativeFlowAngleBetaDeg"))
            if rotating_interface_band and wall_reference_band
            else None
        ),
        "lowBetaAngularBinCount": len(low_bins),
        "lowBetaAreaM2": low_area,
        "lowBetaAreaFractionOfRotatingInterface50To90": (
            low_area / total_rotating_area if total_rotating_area else None
        ),
        "lowestBetaThetaDeg": as_float(lowest.get("thetaAreaWeightedDeg")),
        "highestWallPressureP95ThetaDeg": as_float(high_pressure.get("thetaAreaWeightedDeg")),
        "lowestBetaToHighestWallPressureP95ThetaDeltaDeg": circular_delta_deg(
            as_float(lowest.get("thetaAreaWeightedDeg")),
            as_float(high_pressure.get("thetaAreaWeightedDeg")),
        ),
        "blockageAuditPass": (
            summary.get("success") is True
            and len(rotating_interface_samples) >= 2
            and bool(low_bins)
            and bool(rotating_cap_samples)
        ),
    }
    finding = (
        "The retained evidence does not contain local cell-quality data, but it does show that the "
        "50-90%R rotating-interface beta sample is taken entirely on upstream/downstream rotor-stator "
        "axial cap surfaces, not on an internal blade-passage section. The nearest sampled cap is "
        f"{diagnostics['nearestRotatingInterfaceSampleGapOverDiameter']:.3f}D from the rotor solid envelope. "
        "The low-beta bins therefore diagnose boundary/interface flow and angular pressure-lobe alignment, "
        "but they are not enough to prove local blade-passage blockage or mesh-cell quality near the blade."
    )
    next_action = (
        "Before DOE/RSO, add a zero-iteration internal passage-plane probe inside the rotating volume "
        "at the blade axial envelope, with face/bin-resolved velocity plus mesh-quality or cell-volume "
        "statistics. If that true passage plane still shows broad beta deficit, run a focused mesh/model "
        "probe; if it does not, treat the existing interface beta audit as a far-boundary diagnostic."
    )
    result = {
        "source": {
            "passageAudit": args.passage_audit,
            "passageSummary": args.passage_summary,
            "stepGeometryCsv": args.step_geometry_csv,
        },
        "definition": (
            "Compares low-beta angular bins against retained surface topology, rotor solid envelope, "
            "global mesh volume checks, and rotor-stator interface proximity."
        ),
        "diagnostics": diagnostics,
        "finding": finding,
        "nextAction": next_action,
        "rows": rows,
    }

    write_csv(args.csv, rows)
    output = Path(args.json)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="ascii")
    print(json.dumps({"blockageAuditPass": diagnostics["blockageAuditPass"], **diagnostics}, indent=2))


if __name__ == "__main__":
    main()
