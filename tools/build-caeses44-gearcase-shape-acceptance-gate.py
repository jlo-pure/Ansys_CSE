import argparse
import csv
import json
import math
import os
import sys
from pathlib import Path


DISALLOWED_OBJECT_PATHS = {"|02_solid|hub", "|02_solid|final"}
ITTC_OPEN_WATER_TEST_URL = "https://ittc.info/media/11808/75-02-03-021.pdf"
KONGSBERG_OPEN_WATER_TEST_URL = (
    "https://www.kongsbergmaritime.com/services/hydrodynamic-research-centre/"
    "cavitation-tunnel-testing/propeller-open-water-test/"
)
ITTC_STANDARD_CHECKS = [
    {
        "name": "streamlined_upstream_cap",
        "status": "required_design_intent",
        "note": "Use a streamlined upstream cap/fairing long enough to condition hub inflow, rather than a blunt flat hub face.",
    },
    {
        "name": "smooth_gap_free_hub_connection",
        "status": "required_shape_gate",
        "note": "The fairing-to-hub transition must be smooth and gap-free; the local gate enforces root-end hub-face and bore coverage.",
    },
    {
        "name": "record_cap_size_and_shape",
        "status": "required_report_metadata",
        "note": "Record the nose/fairing size and shape through target dimensions and measured STEP shape metrics.",
    },
    {
        "name": "separate_appendage_force_accounting",
        "status": "required_reporting_gate",
        "note": "For pod/Z-drive-style appendages, track axial force separately from prop-only thrust and shaft torque.",
    },
    {
        "name": "non_rotating_smooth_transition",
        "status": "required_load_split",
        "url": KONGSBERG_OPEN_WATER_TEST_URL,
        "note": "Open-water tunnel practice arranges a non-rotating smooth transition between upstream shaft and propeller hub; model that as stationary gearcase_wall, not a rotating prop wall.",
    },
]
MODEL_FIDELITY = {
    "class": "axisymmetric_outboard_nose_cap",
    "description": "Axisymmetric smooth upstream nose cap/bullet that emulates the outboard gearcase nose at the propeller hub.",
    "notFullLowerUnit": True,
    "modeled": [
        "smooth upstream hub fairing",
        "covered/closed hub-center bore for the first water-only CFD branch",
        "separate stationary gearcase_wall reporting group",
    ],
    "notModeled": [
        "complete lower-unit/skeg geometry",
        "anti-ventilation plate",
        "exhaust flow through the hub",
        "shaft leakage through an open center bore",
    ],
    "futureUpgrade": "Promote to a full outboard lower-unit model only after the axisymmetric installed branch passes geometry, mesh, MRF, separated-reporting, and validation gates.",
}


def read_json(path):
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def smoothstep(value):
    value = min(max(float(value), 0.0), 1.0)
    return value * value * (3.0 - 2.0 * value)


def expected_nose_radius_at_t(axial_t, bullet_radius_mm, tip_radius_mm, blend_length_mm, nose_length_mm):
    shoulder_fraction = min(max(blend_length_mm / max(nose_length_mm, 1.0e-9), 0.0), 0.95)
    if axial_t <= shoulder_fraction:
        return bullet_radius_mm
    local_t = (axial_t - shoulder_fraction) / max(1.0 - shoulder_fraction, 1.0e-9)
    return tip_radius_mm + (bullet_radius_mm - tip_radius_mm) * (1.0 - smoothstep(local_t))


def expected_rounded_ogive_radius_at_t(axial_t, root_radius_mm, tip_bin_radius_mm):
    axial_t = min(max(float(axial_t), 0.0), 1.0)
    # This is an acceptance envelope, not the exact CAESES construction curve.
    # A broad convex ogive should stay large near the hub and then taper
    # smoothly into the rounded nose without regrowth or a flat/blunt cap.
    exponent = 2.25
    return tip_bin_radius_mm + (root_radius_mm - tip_bin_radius_mm) * (1.0 - axial_t**exponent)


def profile_envelope_comparison(shape, bullet_radius_mm, tip_radius_mm, blend_length_mm, nose_length_mm):
    populated = []
    for row in shape.get("radiusProfileBins") or []:
        measured = as_float(row.get("radialMaxMm"), 0.0)
        if measured <= 0.0:
            continue
        center_t = 0.5 * (as_float(row.get("tMin"), 0.0) + as_float(row.get("tMax"), 0.0))
        populated.append((row, center_t, measured))
    if not populated:
        return {
            "rows": [],
            "maxAbsErrorMm": None,
            "maxOversizeMm": None,
            "maxUndersizeMm": None,
            "mode": "rounded_ogive_from_fairing_shoulder",
            "startBinIndex": None,
        }

    peak_pos = max(range(len(populated)), key=lambda idx: populated[idx][2])
    compared = populated[peak_pos:]
    start_t = compared[0][1]
    end_t = compared[-1][1]
    t_span = max(end_t - start_t, 1.0e-9)
    root_radius = compared[0][2]
    tip_bin_radius = max(compared[-1][2], 0.0)

    rows = []
    for row, center_t, measured in compared:
        local_t = (center_t - start_t) / t_span
        expected = expected_rounded_ogive_radius_at_t(local_t, root_radius, tip_bin_radius)
        error = measured - expected
        rows.append(
            {
                "index": row.get("index"),
                "tCenter": center_t,
                "localTFromFairingShoulder": local_t,
                "measuredRadiusMm": measured,
                "expectedRadiusMm": expected,
                "errorMm": error,
            }
        )
    return {
        "rows": rows,
        "maxAbsErrorMm": max(abs(row["errorMm"]) for row in rows),
        "maxOversizeMm": max(max(0.0, row["errorMm"]) for row in rows),
        "maxUndersizeMm": max(max(0.0, -row["errorMm"]) for row in rows),
        "mode": "rounded_ogive_from_fairing_shoulder",
        "startBinIndex": compared[0][0].get("index"),
        "rootRadiusMm": root_radius,
        "tipBinRadiusMm": tip_bin_radius,
    }


def fmt(value, digits=6):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.{digits}g}"
    return str(value)


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with Path(path).open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def candidate_geometry_path(probe):
    for key in (
        "productionGeometryPath",
        "productionGearcaseGeometryPath",
        "gearcaseGeometryPath",
        "finalGearcaseGeometryPath",
    ):
        value = probe.get(key)
        if value:
            return value
    production_path = probe.get("productionGearcaseObjectPath") or probe.get("preferredObjectPath")
    if production_path:
        for row in probe.get("candidateResults") or []:
            if row.get("objectPath") == production_path:
                for key in ("localGeometryPath", "localStepPath", "geometryPath"):
                    if row.get(key):
                        return row[key]
    if probe.get("dedicatedGearcaseFound") is True:
        return probe.get("preferredGeometryPath") or ""
    return ""


def import_freecad():
    try:
        import FreeCAD as App  # type: ignore
        import Import  # type: ignore
    except Exception as exc:
        raise RuntimeError(f"FreeCAD Python modules are not available: {exc}") from exc
    return App, Import


def shape_summary_from_step(step_path, source_axis, hub_bore_probe_radius_mm):
    App, Import = import_freecad()
    doc = App.newDocument("caeses44_gearcase_shape_gate")
    Import.insert(str(step_path), doc.Name)
    doc.recompute()

    shapes = []
    import_method = "Import.insert"
    for obj in doc.Objects:
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull():
            continue
        solids = list(shape.Solids)
        if solids:
            shapes.extend(solids)
        elif shape.Faces:
            shapes.append(shape)
    if not shapes:
        # CAESES can export a revSurface as a geometric surface representation
        # that Import.insert ignores. Try Part.read so we can explicitly reject
        # surface-only geometry instead of reporting an opaque import failure.
        import Part  # type: ignore

        fallback = Part.read(str(step_path))
        if fallback is not None and not fallback.isNull() and fallback.Faces:
            shapes.append(fallback)
            import_method = "Part.read"
        else:
            raise RuntimeError(f"No usable solid or face geometry imported from {step_path}.")

    if len(shapes) == 1:
        shape = shapes[0]
    else:
        import Part  # type: ignore

        shape = Part.makeCompound(shapes)

    # Align the CAESES shaft axis to solver X for simple bounding checks.
    from FreeCAD import Vector  # type: ignore

    if source_axis in {"z", "negativez"}:
        angle = 90.0 if source_axis == "z" else -90.0
        aligned = shape.copy()
        aligned.rotate(Vector(0, 0, 0), Vector(0, 1, 0), angle)
        shape = aligned
    elif source_axis != "x":
        raise ValueError(f"Unsupported source axis: {source_axis}")

    box = shape.BoundBox
    edge_lengths = sorted(float(edge.Length) for edge in shape.Edges)
    face_areas = sorted(float(face.Area) for face in shape.Faces)
    radial_max = max(abs(float(box.YMin)), abs(float(box.YMax)), abs(float(box.ZMin)), abs(float(box.ZMax)))
    y_center = 0.5 * (float(box.YMin) + float(box.YMax))
    z_center = 0.5 * (float(box.ZMin) + float(box.ZMax))
    bbox_radial_center_offset = math.sqrt(y_center * y_center + z_center * z_center)
    axial_tol = max(float(box.XLength) * 0.02, 0.25)
    x_min = float(box.XMin)
    x_max = float(box.XMax)
    x_span = max(float(box.XLength), 1.0e-9)
    profile_points = [vertex.Point for vertex in shape.Vertexes]
    try:
        tessellation_points, _triangles = shape.tessellate(max(min(x_span / 80.0, 2.0), 0.5))
        profile_points.extend(tessellation_points)
    except Exception:
        pass
    sampled_radial_center_offset = bbox_radial_center_offset
    sampled_radial_max = radial_max
    if profile_points:
        sample_y = [float(point.y) for point in profile_points]
        sample_z = [float(point.z) for point in profile_points]
        sample_y_center = 0.5 * (min(sample_y) + max(sample_y))
        sample_z_center = 0.5 * (min(sample_z) + max(sample_z))
        sampled_radial_center_offset = math.sqrt(sample_y_center * sample_y_center + sample_z_center * sample_z_center)
        sampled_radial_max = max(math.sqrt(float(point.y) * float(point.y) + float(point.z) * float(point.z)) for point in profile_points)
    x_min_end_radii = []
    x_max_end_radii = []
    for point in profile_points:
        radius = math.sqrt(float(point.y) * float(point.y) + float(point.z) * float(point.z))
        x_value = float(point.x)
        if abs(x_value - x_min) <= axial_tol:
            x_min_end_radii.append(radius)
        if abs(x_value - x_max) <= axial_tol:
            x_max_end_radii.append(radius)
    x_min_end_radial_max = max(x_min_end_radii) if x_min_end_radii else 0.0
    x_max_end_radial_max = max(x_max_end_radii) if x_max_end_radii else 0.0
    end_radial_max = max(x_min_end_radial_max, x_max_end_radial_max)
    large_end = "xMin" if x_min_end_radial_max >= x_max_end_radial_max else "xMax"
    small_end = "xMax" if large_end == "xMin" else "xMin"
    small_end_radial_max = min(x_min_end_radial_max, x_max_end_radial_max)
    root_probe_inset = max(min(axial_tol * 0.5, float(box.XLength) * 0.05), 0.1)
    root_probe_x = x_min + root_probe_inset if large_end == "xMin" else x_max - root_probe_inset
    bore_probe_radius = min(max(float(hub_bore_probe_radius_mm), 0.0), max(radial_max * 0.98, 0.0))
    root_probe_radii = sorted(
        {
            0.0,
            min(max(radial_max * 0.05, 1.0), 5.0),
            min(max(radial_max * 0.20, 2.0), 15.0),
            bore_probe_radius * 0.25,
            bore_probe_radius * 0.50,
            bore_probe_radius * 0.75,
            bore_probe_radius,
        }
    )
    root_centerline_results = []
    for radius in root_probe_radii:
        sample_points = (
            [(root_probe_x, 0.0, 0.0)]
            if radius == 0.0
            else [
                (root_probe_x, radius, 0.0),
                (root_probe_x, -radius, 0.0),
                (root_probe_x, 0.0, radius),
                (root_probe_x, 0.0, -radius),
            ]
        )
        for x_value, y_value, z_value in sample_points:
            try:
                inside = bool(shape.isInside(Vector(x_value, y_value, z_value), 0.01, True))
            except Exception:
                inside = False
            root_centerline_results.append(
                {
                    "x": x_value,
                    "y": y_value,
                    "z": z_value,
                    "radiusMm": radius,
                    "inside": inside,
                }
            )
    root_centerline_solid = bool(root_centerline_results) and all(row["inside"] for row in root_centerline_results)
    profile_bins = []
    bin_count = 11
    for index in range(bin_count):
        profile_bins.append({"index": index, "tMin": index / bin_count, "tMax": (index + 1) / bin_count, "radialMaxMm": 0.0})
    for point in profile_points:
        x_value = float(point.x)
        if large_end == "xMin":
            axial_t = (x_value - x_min) / x_span
        else:
            axial_t = (x_max - x_value) / x_span
        axial_t = min(max(axial_t, 0.0), 0.999999)
        bin_index = min(int(axial_t * bin_count), bin_count - 1)
        radius = math.sqrt(float(point.y) * float(point.y) + float(point.z) * float(point.z))
        profile_bins[bin_index]["radialMaxMm"] = max(profile_bins[bin_index]["radialMaxMm"], radius)
    populated_profile = [row for row in profile_bins if row["radialMaxMm"] > 0.0]
    profile_radii = [row["radialMaxMm"] for row in populated_profile]
    if profile_radii:
        peak_index = max(range(len(profile_radii)), key=lambda idx: profile_radii[idx])
        fairing_root_row = populated_profile[peak_index]
        fairing_root_radius = profile_radii[peak_index]
        fairing_root_t_center = 0.5 * (
            as_float(fairing_root_row.get("tMin"), 0.0) + as_float(fairing_root_row.get("tMax"), 0.0)
        )
        reverse_growth = [
            max(0.0, profile_radii[idx + 1] - profile_radii[idx])
            for idx in range(peak_index, len(profile_radii) - 1)
        ]
        adjacent_drops = [
            max(0.0, profile_radii[idx] - profile_radii[idx + 1])
            for idx in range(len(profile_radii) - 1)
        ]
    else:
        peak_index = -1
        fairing_root_row = {}
        fairing_root_radius = 0.0
        fairing_root_t_center = None
        reverse_growth = []
        adjacent_drops = []
    solid_count = int(len(shape.Solids))
    return {
        "inspected": True,
        "importMethod": import_method,
        "isValid": bool(shape.isValid()),
        "geometryKind": "solid_body" if solid_count >= 1 else "surface_or_shell",
        "solids": solid_count,
        "shells": int(len(shape.Shells)),
        "faces": int(len(shape.Faces)),
        "edges": int(len(shape.Edges)),
        "volumeMm3": float(shape.Volume) if hasattr(shape, "Volume") else None,
        "areaMm2": float(shape.Area) if hasattr(shape, "Area") else None,
        "bbox": {
            "xMin": float(box.XMin),
            "xMax": float(box.XMax),
            "yMin": float(box.YMin),
            "yMax": float(box.YMax),
            "zMin": float(box.ZMin),
            "zMax": float(box.ZMax),
        },
        "axialSpanMm": float(box.XLength),
        "radialMaxMm": radial_max,
        "endRadialMaxMm": end_radial_max,
        "xMinEndRadialMaxMm": x_min_end_radial_max,
        "xMaxEndRadialMaxMm": x_max_end_radial_max,
        "largeEnd": large_end,
        "smallEnd": small_end,
        "smallEndRadialMaxMm": small_end_radial_max,
        "endRadialSearchTolMm": axial_tol,
        "rootProbeX": root_probe_x,
        "rootProbeAxialInsetMm": root_probe_inset,
        "centerBoreClosureProbeRadiusMm": bore_probe_radius,
        "rootCenterlineProbeRadiiMm": root_probe_radii,
        "rootCenterlineInsideResults": root_centerline_results,
        "rootCenterlineSolid": root_centerline_solid,
        "centerBoreClosedAtRoot": root_centerline_solid,
        "radiusProfileBins": profile_bins,
        "radiusProfileSamplePointCount": len(profile_points),
        "radiusProfilePopulatedBinCount": len(populated_profile),
        "radiusProfilePeakBinIndex": peak_index,
        "fairingRootProfileBinIndex": fairing_root_row.get("index"),
        "fairingRootTCenter": fairing_root_t_center,
        "fairingRootRadialMaxMm": fairing_root_radius,
        "radiusProfileMaxReverseGrowthMm": max(reverse_growth) if reverse_growth else 0.0,
        "radiusProfileMaxAdjacentDropMm": max(adjacent_drops) if adjacent_drops else 0.0,
        "radialCenterOffsetMm": sampled_radial_center_offset,
        "sampledRadialCenterOffsetMm": sampled_radial_center_offset,
        "bboxRadialCenterOffsetMm": bbox_radial_center_offset,
        "sampledRadialMaxMm": sampled_radial_max,
        "minEdgeLengthMm": edge_lengths[0] if edge_lengths else None,
        "minFaceAreaMm2": face_areas[0] if face_areas else None,
        "shortEdgeCountLt0p01": sum(1 for value in edge_lengths if value < 0.01),
        "tinyFaceCountLt0p001": sum(1 for value in face_areas if value < 0.001),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--object-probe-summary", default=os.environ.get("CAESES_GEARCASE_OBJECT_PROBE_SUMMARY", ""))
    parser.add_argument("--gearcase-step", default=os.environ.get("CAESES_GEARCASE_STEP", ""))
    parser.add_argument("--domain-summary", default=os.environ.get("CAESES_GEARCASE_DOMAIN_SUMMARY", ""))
    parser.add_argument(
        "--out-stem",
        default=os.environ.get(
            "CAESES_GEARCASE_SHAPE_OUT_STEM",
            "plans/CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530",
        ),
    )
    parser.add_argument("--diameter-mm", type=float, default=as_float(os.environ.get("CAESES_DIAMETER_MM"), 381.0))
    parser.add_argument("--hub-diameter-mm", type=float, default=as_float(os.environ.get("CAESES_HUB_DIAMETER_MM"), 114.3))
    parser.add_argument("--bullet-radius-mm", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_BULLET_RADIUS_MM"), 57.15))
    parser.add_argument("--nose-length-mm", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_NOSE_LENGTH_MM"), 142.875))
    parser.add_argument("--tip-radius-mm", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_TIP_RADIUS_MM"), 5.0))
    parser.add_argument(
        "--blend-length-mm",
        "--blend-radius-mm",
        dest="blend_length_mm",
        type=float,
        default=as_float(
            os.environ.get("CAESES_GEARCASE_BLEND_LENGTH_MM")
            or os.environ.get("CAESES_GEARCASE_BLEND_RADIUS_MM"),
            7.5,
        ),
    )
    parser.add_argument(
        "--source-axis",
        choices=("x", "z", "negativez"),
        default=os.environ.get("CAESES_GEARCASE_SOURCE_AXIS", "negativez").strip().lower(),
    )
    parser.add_argument("--min-file-bytes", type=int, default=int(as_float(os.environ.get("CAESES_GEARCASE_MIN_FILE_BYTES"), 1000)))
    parser.add_argument("--min-axial-span-ratio", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_MIN_AXIAL_SPAN_RATIO"), 0.75))
    parser.add_argument("--max-radius-ratio", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_MAX_RADIUS_RATIO"), 1.25))
    parser.add_argument("--min-radius-ratio", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_MIN_RADIUS_RATIO"), 0.90))
    parser.add_argument("--max-tip-radius-ratio", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_MAX_TIP_RADIUS_RATIO"), 2.5))
    parser.add_argument("--min-tip-radius-ratio", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_MIN_TIP_RADIUS_RATIO"), 0.25))
    parser.add_argument(
        "--max-profile-reverse-growth-ratio",
        type=float,
        default=as_float(os.environ.get("CAESES_GEARCASE_MAX_PROFILE_REVERSE_GROWTH_RATIO"), 0.12),
        help="Maximum allowed radial growth after the profile peak, as a fraction of bullet radius.",
    )
    parser.add_argument(
        "--max-profile-adjacent-drop-ratio",
        type=float,
        default=as_float(os.environ.get("CAESES_GEARCASE_MAX_PROFILE_ADJACENT_DROP_RATIO"), 0.70),
        help="Maximum allowed adjacent radius drop in the axial radius profile, as a fraction of bullet radius.",
    )
    parser.add_argument(
        "--max-profile-envelope-error-ratio",
        type=float,
        default=as_float(os.environ.get("CAESES_GEARCASE_MAX_PROFILE_ENVELOPE_ERROR_RATIO"), 0.30),
        help="Loose maximum allowed radius error against the intended smoothstep nose envelope, as a fraction of bullet radius.",
    )
    parser.add_argument(
        "--min-root-coverage-ratio",
        type=float,
        default=as_float(os.environ.get("CAESES_GEARCASE_MIN_ROOT_COVERAGE_RATIO"), 0.90),
    )
    parser.add_argument(
        "--hub-bore-probe-radius-mm",
        type=float,
        default=as_float(os.environ.get("CAESES_GEARCASE_HUB_BORE_PROBE_RADIUS_MM"), 0.0),
        help="Radius of the hub-center bore disk that must be solid/covered at the root end. Defaults to max(25 mm, 0.45 * bullet radius).",
    )
    parser.add_argument("--max-center-offset-mm", type=float, default=as_float(os.environ.get("CAESES_GEARCASE_MAX_CENTER_OFFSET_MM"), 2.0))
    parser.add_argument(
        "--allow-missing-freecad",
        action="store_true",
        help="Emit a pending status instead of failing when a STEP exists but FreeCAD is unavailable.",
    )
    args = parser.parse_args()
    if args.hub_bore_probe_radius_mm <= 0.0:
        args.hub_bore_probe_radius_mm = max(25.0, 0.45 * args.bullet_radius_mm)

    probe = read_json(args.object_probe_summary)
    domain = read_json(args.domain_summary)
    production_object = probe.get("productionGearcaseObjectPath") or probe.get("preferredObjectPath") or ""
    dedicated_found = as_bool(probe.get("dedicatedGearcaseFound")) or (
        bool(production_object) and production_object not in DISALLOWED_OBJECT_PATHS
    )
    gearcase_candidate = args.gearcase_step or candidate_geometry_path(probe)
    gearcase_step = Path(gearcase_candidate) if gearcase_candidate else None
    gearcase_step_exists = bool(gearcase_step and gearcase_step.exists())
    gearcase_step_bytes = gearcase_step.stat().st_size if gearcase_step_exists else 0

    checks = {
        "dedicatedGearcaseObjectFound": dedicated_found and bool(production_object),
        "objectPathIsProduction": bool(production_object) and production_object not in DISALLOWED_OBJECT_PATHS,
        "stepExists": gearcase_step_exists,
        "stepNonEmpty": gearcase_step_bytes >= args.min_file_bytes,
        "domainGateNotFailed": not domain or str(domain.get("status", "")).lower() not in {"fail", "failed"},
        "radiusProfileMostlyTapered": None,
        "radiusProfileNoAbruptKink": None,
        "smoothNoseRadiusProfile": None,
        "radiusProfileMatchesIntendedEnvelope": None,
    }

    shape = {"inspected": False}
    profile_envelope = {"rows": [], "maxAbsErrorMm": None, "maxOversizeMm": None, "maxUndersizeMm": None}
    inspection_error = ""
    if (
        checks["dedicatedGearcaseObjectFound"]
        and checks["objectPathIsProduction"]
        and checks["stepExists"]
        and checks["stepNonEmpty"]
    ):
        try:
            shape = shape_summary_from_step(gearcase_step, args.source_axis, args.hub_bore_probe_radius_mm)
        except RuntimeError as exc:
            inspection_error = str(exc)
            if not args.allow_missing_freecad:
                checks["freecadInspectionAvailable"] = False
            else:
                checks["freecadInspectionAvailable"] = None
        except Exception as exc:
            inspection_error = repr(exc)
            checks["freecadInspectionAvailable"] = False
        else:
            min_span = args.min_axial_span_ratio * args.nose_length_mm
            min_radius = args.min_radius_ratio * args.bullet_radius_mm
            min_root_radius = args.min_root_coverage_ratio * args.bullet_radius_mm
            max_radius = args.max_radius_ratio * args.bullet_radius_mm
            min_tip_radius = max(0.5, args.min_tip_radius_ratio * args.tip_radius_mm)
            max_tip_radius = max(args.max_tip_radius_ratio * args.tip_radius_mm, 0.15 * args.bullet_radius_mm)
            max_profile_reverse_growth = max(1.0, args.max_profile_reverse_growth_ratio * args.bullet_radius_mm)
            max_profile_adjacent_drop = max(5.0, args.max_profile_adjacent_drop_ratio * args.bullet_radius_mm)
            max_profile_envelope_error = max(5.0, args.max_profile_envelope_error_ratio * args.bullet_radius_mm)
            small_end_radius = as_float(shape.get("smallEndRadialMaxMm"), 999999.0)
            root_end_radius = as_float(shape.get("endRadialMaxMm"), 0.0)
            fairing_root_radius = as_float(shape.get("fairingRootRadialMaxMm"), root_end_radius)
            root_coverage_radius = max(root_end_radius, fairing_root_radius)
            profile_envelope = profile_envelope_comparison(
                shape,
                args.bullet_radius_mm,
                args.tip_radius_mm,
                args.blend_length_mm,
                args.nose_length_mm,
            )
            shape.update(
                {
                    "radiusProfileExpectedEnvelope": profile_envelope["rows"],
                    "radiusProfileEnvelopeMaxAbsErrorMm": profile_envelope["maxAbsErrorMm"],
                    "radiusProfileEnvelopeMaxOversizeMm": profile_envelope["maxOversizeMm"],
                    "radiusProfileEnvelopeMaxUndersizeMm": profile_envelope["maxUndersizeMm"],
                    "radiusProfileEnvelopeMode": profile_envelope.get("mode"),
                    "radiusProfileEnvelopeStartBinIndex": profile_envelope.get("startBinIndex"),
                    "radiusProfileEnvelopeRootRadiusMm": profile_envelope.get("rootRadiusMm"),
                    "radiusProfileEnvelopeTipBinRadiusMm": profile_envelope.get("tipBinRadiusMm"),
                    "rootFaceCoverageRadiusMm": root_coverage_radius,
                }
            )
            profile_mostly_tapered = (
                int(shape.get("radiusProfilePopulatedBinCount") or 0) >= 4
                and as_float(shape.get("radiusProfileMaxReverseGrowthMm"), 999999.0) <= max_profile_reverse_growth
            )
            profile_no_abrupt_kink = (
                int(shape.get("radiusProfilePopulatedBinCount") or 0) >= 4
                and as_float(shape.get("radiusProfileMaxAdjacentDropMm"), 999999.0) <= max_profile_adjacent_drop
            )
            checks.update(
                {
                    "freecadInspectionAvailable": True,
                    "shapeValid": shape.get("isValid") is True,
                    "isSolidBody": int(shape.get("solids") or 0) >= 1,
                    "hasSolidVolume": as_float(shape.get("volumeMm3"), 0.0) > 0.0 and int(shape.get("solids") or 0) >= 1,
                    "axialSpanLongEnough": as_float(shape.get("axialSpanMm"), 0.0) >= min_span,
                    "radialEnvelopeCoversHub": as_float(shape.get("radialMaxMm"), 0.0) >= min_radius,
                    "rootEndCoversHubFace": root_coverage_radius >= min_root_radius,
                    "centerBoreClosedAtRoot": shape.get("centerBoreClosedAtRoot") is True,
                    "rootCenterlineSolid": shape.get("rootCenterlineSolid") is True,
                    "radialEnvelopeMatchesHub": as_float(shape.get("radialMaxMm"), 999999.0) <= max_radius,
                    "noseTipFinite": small_end_radius >= min_tip_radius,
                    "noseTipNotBlunt": small_end_radius <= max_tip_radius,
                    "taperedNoseEnvelope": (
                        small_end_radius <= max_tip_radius
                        and root_coverage_radius >= min_root_radius
                        and small_end_radius < 0.5 * root_coverage_radius
                    ),
                    "radiusProfileMostlyTapered": profile_mostly_tapered,
                    "radiusProfileNoAbruptKink": profile_no_abrupt_kink,
                    "smoothNoseRadiusProfile": profile_mostly_tapered and profile_no_abrupt_kink,
                    "radiusProfileMatchesIntendedEnvelope": (
                        profile_envelope["maxOversizeMm"] is not None
                        and profile_envelope["maxOversizeMm"] <= max_profile_envelope_error
                    ),
                    "radialCenterOnShaft": as_float(shape.get("radialCenterOffsetMm"), 999999.0)
                    <= args.max_center_offset_mm,
                    "noNearZeroTopology": int(shape.get("shortEdgeCountLt0p01") or 0) <= 4
                    and int(shape.get("tinyFaceCountLt0p001") or 0) == 0,
                }
            )
    else:
        checks["freecadInspectionAvailable"] = None

    if not checks["dedicatedGearcaseObjectFound"]:
        status = "SHAPE_GATE_BLOCKED_NO_DEDICATED_GEARCASE_EXPORT"
        decision = "No dedicated stationary gearcase/nose-cone object has been exported; do not mesh a hub or full-prop diagnostic fallback."
    elif not checks["objectPathIsProduction"]:
        status = "SHAPE_GATE_REJECTED_DIAGNOSTIC_OBJECT_PATH"
        decision = "The selected object path is a diagnostic hub/final object, not a production stationary fairing."
    elif not checks["stepExists"] or not checks["stepNonEmpty"]:
        status = "SHAPE_GATE_BLOCKED_MISSING_GEARCASE_STEP"
        decision = "A dedicated object path was reported, but the gearcase STEP/SAT export is missing or empty."
    elif checks["freecadInspectionAvailable"] is None:
        status = "SHAPE_GATE_PENDING_STEP_INSPECTION"
        decision = "A gearcase STEP exists, but geometric inspection was skipped because FreeCAD is unavailable in this runtime."
    elif checks.get("freecadInspectionAvailable") is not True:
        status = "SHAPE_GATE_BLOCKED_STEP_INSPECTION_ERROR"
        decision = "The gearcase STEP exists, but shape inspection failed; do not proceed to domain meshing."
    elif checks.get("isSolidBody") is not True:
        status = "SHAPE_GATE_REJECTED_SURFACE_ONLY_EXPORT"
        decision = "The exported fairing imports as a surface/shell, not a solid BRep/body; create a real CAESES BRep before domain meshing."
    elif all(
        checks.get(name) is True
        for name in (
            "shapeValid",
            "isSolidBody",
            "hasSolidVolume",
            "axialSpanLongEnough",
            "radialEnvelopeCoversHub",
            "rootEndCoversHubFace",
            "centerBoreClosedAtRoot",
            "rootCenterlineSolid",
            "radialEnvelopeMatchesHub",
            "noseTipFinite",
            "noseTipNotBlunt",
            "taperedNoseEnvelope",
            "smoothNoseRadiusProfile",
            "radiusProfileMatchesIntendedEnvelope",
            "radialCenterOnShaft",
            "noNearZeroTopology",
            "domainGateNotFailed",
        )
    ):
        status = "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE"
        decision = "The exported fairing looks like a dedicated smooth stationary gearcase/nose-cone candidate; proceed to stationary-domain and wall-label gates."
    else:
        status = "SHAPE_GATE_REJECTED_GEOMETRY"
        decision = "The exported fairing failed at least one shape-contract check; repair it in CAESES before meshing."

    rows = [
        {
            "rowType": "model_fidelity",
            "name": "class",
            "status": "explicit",
            "value": MODEL_FIDELITY["class"],
            "note": MODEL_FIDELITY["description"],
        },
        {
            "rowType": "model_fidelity",
            "name": "not_full_lower_unit",
            "status": "explicit",
            "value": "; ".join(MODEL_FIDELITY["notModeled"]),
            "note": "Do not interpret this first fairing as a complete outboard lower-unit/skeg simulation.",
        },
        {
            "rowType": "object",
            "name": "productionGearcaseObjectPath",
            "status": "pass" if checks["objectPathIsProduction"] else "blocked",
            "value": production_object,
        },
        {
            "rowType": "geometry",
            "name": "gearcaseStep",
            "status": "pass" if checks["stepNonEmpty"] else "blocked",
            "value": str(gearcase_step or ""),
            "bytes": gearcase_step_bytes,
        },
        {
            "rowType": "target",
            "name": "bullet_radius_mm",
            "status": "reference",
            "value": args.bullet_radius_mm,
        },
        {
            "rowType": "target",
            "name": "min_accepted_radial_envelope_mm",
            "status": "reference",
            "value": args.min_radius_ratio * args.bullet_radius_mm,
        },
        {
            "rowType": "target",
            "name": "min_root_face_coverage_radius_mm",
            "status": "reference",
            "value": args.min_root_coverage_ratio * args.bullet_radius_mm,
        },
        {
            "rowType": "target",
            "name": "center_bore_closed_at_root",
            "status": "reference",
            "value": "required for first water-only CFD branch",
        },
        {
            "rowType": "target",
            "name": "center_bore_closure_probe_radius_mm",
            "status": "reference",
            "value": args.hub_bore_probe_radius_mm,
        },
        {
            "rowType": "target",
            "name": "nose_length_mm",
            "status": "reference",
            "value": args.nose_length_mm,
        },
        {
            "rowType": "target",
            "name": "tip_radius_mm",
            "status": "reference",
            "value": args.tip_radius_mm,
        },
        {
            "rowType": "target",
            "name": "nose_tip_radius_window_mm",
            "status": "reference",
            "value": f"{fmt(max(0.5, args.min_tip_radius_ratio * args.tip_radius_mm))}..{fmt(max(args.max_tip_radius_ratio * args.tip_radius_mm, 0.15 * args.bullet_radius_mm))}",
        },
        {
            "rowType": "target",
            "name": "max_profile_reverse_growth_mm",
            "status": "reference",
            "value": args.max_profile_reverse_growth_ratio * args.bullet_radius_mm,
        },
        {
            "rowType": "target",
            "name": "max_profile_adjacent_drop_mm",
            "status": "reference",
            "value": args.max_profile_adjacent_drop_ratio * args.bullet_radius_mm,
        },
        {
            "rowType": "target",
            "name": "max_profile_envelope_error_mm",
            "status": "reference",
            "value": args.max_profile_envelope_error_ratio * args.bullet_radius_mm,
        },
        {
            "rowType": "target",
            "name": "blend_length_mm",
            "status": "reference",
            "value": args.blend_length_mm,
        },
    ]
    for row in ITTC_STANDARD_CHECKS:
        rows.append(
            {
                "rowType": "standard_check",
                "name": row["name"],
                "status": row["status"],
                "value": row.get("url", ITTC_OPEN_WATER_TEST_URL),
                "note": row["note"],
            }
        )
    for key, value in checks.items():
        rows.append(
            {
                "rowType": "check",
                "name": key,
                "status": "pending" if value is None else ("pass" if value else "fail"),
                "value": value,
            }
        )
    for key in (
        "axialSpanMm",
        "radialMaxMm",
        "endRadialMaxMm",
        "xMinEndRadialMaxMm",
        "xMaxEndRadialMaxMm",
        "largeEnd",
        "smallEnd",
        "smallEndRadialMaxMm",
        "rootProbeX",
        "rootProbeAxialInsetMm",
        "centerBoreClosureProbeRadiusMm",
        "rootCenterlineSolid",
        "centerBoreClosedAtRoot",
        "radiusProfilePopulatedBinCount",
        "radiusProfilePeakBinIndex",
        "radiusProfileMaxReverseGrowthMm",
        "radiusProfileMaxAdjacentDropMm",
        "radiusProfileEnvelopeMaxAbsErrorMm",
        "radiusProfileEnvelopeMaxOversizeMm",
        "radiusProfileEnvelopeMaxUndersizeMm",
        "radialCenterOffsetMm",
        "minEdgeLengthMm",
        "minFaceAreaMm2",
        "shortEdgeCountLt0p01",
        "tinyFaceCountLt0p001",
        "geometryKind",
        "importMethod",
    ):
        if key in shape:
            rows.append({"rowType": "shape_metric", "name": key, "status": "measured", "value": shape.get(key)})

    output = {
        "status": status,
        "decision": decision,
        "objectProbeSummary": str(Path(args.object_probe_summary)) if args.object_probe_summary else "",
        "domainSummary": str(Path(args.domain_summary)) if args.domain_summary else "",
        "productionGearcaseObjectPath": production_object,
        "disallowedObjectPaths": sorted(DISALLOWED_OBJECT_PATHS),
        "gearcaseStep": str(gearcase_step or ""),
        "gearcaseStepExists": gearcase_step_exists,
        "gearcaseStepBytes": gearcase_step_bytes,
        "checks": checks,
        "shape": shape,
        "inspectionError": inspection_error,
        "targets": {
            "diameterMm": args.diameter_mm,
            "hubDiameterMm": args.hub_diameter_mm,
            "bulletRadiusMm": args.bullet_radius_mm,
            "noseLengthMm": args.nose_length_mm,
            "tipRadiusMm": args.tip_radius_mm,
            "blendLengthMm": args.blend_length_mm,
            "minAxialSpanMm": args.min_axial_span_ratio * args.nose_length_mm,
            "minGearcaseRadiusMm": args.min_radius_ratio * args.bullet_radius_mm,
            "minRootFaceCoverageRadiusMm": args.min_root_coverage_ratio * args.bullet_radius_mm,
            "minNoseTipRadiusMm": max(0.5, args.min_tip_radius_ratio * args.tip_radius_mm),
            "maxNoseTipRadiusMm": max(args.max_tip_radius_ratio * args.tip_radius_mm, 0.15 * args.bullet_radius_mm),
            "maxProfileReverseGrowthMm": args.max_profile_reverse_growth_ratio * args.bullet_radius_mm,
            "maxProfileAdjacentDropMm": args.max_profile_adjacent_drop_ratio * args.bullet_radius_mm,
            "maxProfileEnvelopeErrorMm": args.max_profile_envelope_error_ratio * args.bullet_radius_mm,
            "centerBoreClosedAtRoot": "required",
            "hubBoreProbeRadiusMm": args.hub_bore_probe_radius_mm,
            "maxGearcaseRadiusMm": args.max_radius_ratio * args.bullet_radius_mm,
            "maxCenterOffsetMm": args.max_center_offset_mm,
            "sourceAxis": args.source_axis,
        },
        "industryDecision": (
            "Use a smooth, separately reportable, stationary fairing for the outboard-condition branch. "
            "For the first CFD branch this is an axisymmetric gearcase-emulating nose cap, not a full lower-unit/skeg. "
            "Do not count gearcase loads in shaft torque, and do not use a rotating rounded hub cap as the installed outboard fairing."
        ),
        "modelFidelity": MODEL_FIDELITY,
        "standardCheck": {
            "source": "ITTC Recommended Procedure 7.5-02-03-02.1 Open Water Test",
            "url": ITTC_OPEN_WATER_TEST_URL,
            "supplementalSources": [
                {
                    "source": "Kongsberg Maritime Propeller Open Water Test",
                    "url": KONGSBERG_OPEN_WATER_TEST_URL,
                    "appliesTo": "non-rotating smooth transition between upstream shaft and propeller hub",
                }
            ],
            "appliedDecisions": ITTC_STANDARD_CHECKS,
            "localInterpretation": (
        "The installed outboard branch should remove the isolated flat hub-face flow path by adding a "
                "smooth upstream fairing with a gap-free hub connection and covered center bore for the first water-only CFD branch, while keeping gearcase_wall loads "
                "separate from prop-only coefficients and shaft torque."
            ),
        },
        "researchBasis": [
            f"ITTC Open Water Test procedure defines KT, KQ, eta0, and requires fairing geometry and setup details to be recorded: {ITTC_OPEN_WATER_TEST_URL}",
            "The same ITTC procedure recommends a streamlined nose cap upstream of the hub with a smooth, gap-free connection for conventional propeller tests.",
            "It also calls for axial forces from pod/Z-drive-style devices to be measured separately, matching our gearcase_wall reporting split.",
            f"Kongsberg describes open-water tests with a non-rotating smooth transition between the upstream shaft and propeller hub: {KONGSBERG_OPEN_WATER_TEST_URL}",
        ],
        "intendedProfileEnvelope": {
            "method": "smoothstep_radius_envelope_after_hub_shoulder",
            "shoulderFraction": min(max(args.blend_length_mm / max(args.nose_length_mm, 1.0e-9), 0.0), 0.95),
            "maxEnvelopeErrorMm": args.max_profile_envelope_error_ratio * args.bullet_radius_mm,
            "comparison": profile_envelope,
            "note": "This is a loose upper-envelope sanity check against the CAESES native feature intent; a slimmer smooth bullet is acceptable when smoothNoseRadiusProfile and bore/root checks pass.",
        },
        "readyForDomainGate": status == "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE",
        "readyForDoeRso": False,
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    lines = [
        "# CAESES44 User TIP0.15 Gearcase Shape Acceptance Gate - 2026-05-30",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Purpose",
        "",
        "This gate turns the smooth hub/nose-cone discussion into an enforceable geometry contract for the outboard-condition branch. It accepts only a dedicated stationary axisymmetric outboard gearcase/nose-cone fairing export, preferably `|02_solid|gearcase_final`, rejects diagnostic `|02_solid|hub` or `|02_solid|final` exports, and rejects a skinny shaft bullet that does not cover the hub-radius connection or the flat hub face and center bore.",
        "",
        "## Model Fidelity",
        "",
        f"Fidelity class: `{MODEL_FIDELITY['class']}`.",
        "",
        "This branch emulates the smooth outboard gearcase nose at the propeller hub. It does not yet model the complete lower-unit/skeg, anti-ventilation plate, exhaust flow, or shaft leakage. Those are future installed-system branches after the axisymmetric fairing passes geometry, mesh, MRF, separated-reporting, and validation gates.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        "ITTC open-water guidance defines propeller `KT`, `KQ`, and `eta0`, calls for a streamlined upstream nose cap/fairing with a smooth gap-free hub connection, records cap size/shape, and separately accounts for axial force from pod/Z-drive-style devices. Kongsberg's cavitation-tunnel open-water description likewise uses a non-rotating smooth transition between upstream shaft and propeller hub. For our installed outboard branch, that supports a separate stationary fairing wall group; it does not support folding the fairing into shaft torque or treating a rounded rotating hub cap as the same physical model.",
        "",
        f"Source: {ITTC_OPEN_WATER_TEST_URL}",
        f"Supplemental source: {KONGSBERG_OPEN_WATER_TEST_URL}",
        "",
        "## Applied Standard Checks",
        "",
        "| Check | Source | Gate Use |",
        "|---|---|---|",
    ]
    for row in ITTC_STANDARD_CHECKS:
        lines.append(f"| `{row['name']}` | {row.get('url', ITTC_OPEN_WATER_TEST_URL)} | {row['note']} |")
    lines += [
        "",
        "## Target Shape Contract",
        "",
        "| Item | Target |",
        "|---|---:|",
        f"| Fidelity class | `{MODEL_FIDELITY['class']}` |",
        f"| Prop diameter | `{fmt(args.diameter_mm)} mm` |",
        f"| Hub diameter | `{fmt(args.hub_diameter_mm)} mm` |",
        f"| Bullet/nose radius | `{fmt(args.bullet_radius_mm)} mm` |",
        f"| Minimum accepted radial envelope | `{fmt(args.min_radius_ratio * args.bullet_radius_mm)} mm` |",
        f"| Minimum root face / bore coverage radius | `{fmt(args.min_root_coverage_ratio * args.bullet_radius_mm)} mm` |",
        "| Center bore at hub-root end | `closed/solid for first water-only CFD branch` |",
        f"| Center bore closure probe radius | `{fmt(args.hub_bore_probe_radius_mm)} mm` |",
        f"| Nose length | `{fmt(args.nose_length_mm)} mm` |",
        f"| Tip radius | `{fmt(args.tip_radius_mm)} mm` |",
        f"| Accepted finite nose-tip radius window | `{fmt(max(0.5, args.min_tip_radius_ratio * args.tip_radius_mm))}..{fmt(max(args.max_tip_radius_ratio * args.tip_radius_mm, 0.15 * args.bullet_radius_mm))} mm` |",
        f"| Maximum reverse radius growth after profile peak | `{fmt(args.max_profile_reverse_growth_ratio * args.bullet_radius_mm)} mm` |",
        f"| Maximum adjacent radius-profile drop | `{fmt(args.max_profile_adjacent_drop_ratio * args.bullet_radius_mm)} mm` |",
        f"| Maximum intended-profile envelope error | `{fmt(args.max_profile_envelope_error_ratio * args.bullet_radius_mm)} mm` |",
        f"| Blend length | `{fmt(args.blend_length_mm)} mm` |",
        "",
        "## Checks",
        "",
        "| Check | Result |",
        "|---|---:|",
    ]
    for key, value in checks.items():
        state = "PENDING" if value is None else ("PASS" if value else "FAIL")
        lines.append(f"| `{key}` | `{state}` |")
    if shape.get("inspected"):
        lines += [
            "",
            "## Measured Shape",
            "",
            "| Metric | Value |",
            "|---|---:|",
            f"| axial span | `{fmt(shape.get('axialSpanMm'))} mm` |",
            f"| radial max | `{fmt(shape.get('radialMaxMm'))} mm` |",
            f"| end/root radial max | `{fmt(shape.get('endRadialMaxMm'))} mm` |",
            f"| nose-tip/small-end radial max | `{fmt(shape.get('smallEndRadialMaxMm'))} mm` |",
            f"| radius-profile populated bins | `{fmt(shape.get('radiusProfilePopulatedBinCount'))}` |",
            f"| radius-profile max reverse growth | `{fmt(shape.get('radiusProfileMaxReverseGrowthMm'))} mm` |",
            f"| radius-profile max adjacent drop | `{fmt(shape.get('radiusProfileMaxAdjacentDropMm'))} mm` |",
            f"| radius-profile intended envelope max abs error | `{fmt(shape.get('radiusProfileEnvelopeMaxAbsErrorMm'))} mm` |",
            f"| radius-profile intended envelope max oversize | `{fmt(shape.get('radiusProfileEnvelopeMaxOversizeMm'))} mm` |",
            f"| radius-profile intended envelope max undersize | `{fmt(shape.get('radiusProfileEnvelopeMaxUndersizeMm'))} mm` |",
            f"| root centerline solid | `{fmt(shape.get('rootCenterlineSolid'))}` |",
            f"| center bore closed at root | `{fmt(shape.get('centerBoreClosedAtRoot'))}` |",
            f"| center bore closure probe radius | `{fmt(shape.get('centerBoreClosureProbeRadiusMm'))} mm` |",
            f"| radial center offset | `{fmt(shape.get('radialCenterOffsetMm'))} mm` |",
            f"| minimum edge length | `{fmt(shape.get('minEdgeLengthMm'))} mm` |",
            f"| minimum face area | `{fmt(shape.get('minFaceAreaMm2'))} mm^2` |",
        ]
    if inspection_error:
        lines += ["", "## Inspection Error", "", f"`{inspection_error}`"]
    lines += [
        "",
        "## Next Gate",
        "",
        "When this gate reaches `SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE`, run `tools\\invoke-caeses44-gearcase-domain-gate.ps1` and require a recovered `gearcase_wall` before any Fluent mesh, signed MRF, DOE, or RSO run. A direct CAESES `revSurface` export that imports only as faces/shells must stay rejected until converted to a real BRep/body. A fairing with a lumpy, reverse-growing, abrupt, or oversized radius profile must stay rejected even if its bounding box looks acceptable.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")

    print(json.dumps({"status": status, "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0 if status not in {"SHAPE_GATE_REJECTED_GEOMETRY", "SHAPE_GATE_REJECTED_SURFACE_ONLY_EXPORT"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
