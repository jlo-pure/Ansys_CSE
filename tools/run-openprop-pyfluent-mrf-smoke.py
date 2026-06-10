import argparse
import json
import math
import os
import traceback
from pathlib import Path


def stringify(value, limit=8000):
    return str(value)[:limit]


def file_rows(path):
    rows = []
    root = Path(path)
    if not root.is_dir():
        return rows
    for item in sorted(root.rglob("*")):
        if not item.is_file():
            continue
        try:
            size = item.stat().st_size
        except OSError:
            size = None
        rows.append({"relativePath": str(item.relative_to(root)), "length": size})
    return rows


def read_text(path, limit=12000):
    item = Path(path)
    if not item.exists():
        return ""
    return item.read_text(encoding="utf-8", errors="replace")[:limit]


def record(summary, name, fn, fatal=False):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "value": stringify(value)})
        return True, value
    except Exception as exc:
        summary["steps"].append(
            {"name": name, "ok": False, "error": repr(exc), "trace": traceback.format_exc()}
        )
        summary["errors"].append(name)
        if fatal:
            raise
        return False, None


def write_summary(summary, summary_path):
    summary["files"] = file_rows(summary["runDir"])
    Path(summary_path).write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")


def get_surfaces(session):
    # field_info is still present in PyFluent 0.38 and exposes stable zone names.
    return list(session.fields.field_info.get_surfaces_info().keys())


def surface_group_from_zone_keys(zones, available_surfaces, list_key, scalar_key=None):
    names = []
    for value in zones.get(list_key) or []:
        if value in available_surfaces and value not in names:
            names.append(value)
    if scalar_key:
        value = zones.get(scalar_key)
        if value in available_surfaces and value not in names:
            names.append(value)
    return names


def passage_sampling_plane_specs(summary):
    radius_m = 0.5 * float(summary.get("diameterM", 1.0))
    axial_flow_direction = summary.get("axialFlowDirection", "minus-x-to-plus-x")
    upstream_sign = -1.0 if axial_flow_direction == "minus-x-to-plus-x" else 1.0
    offsets = (
        ("upstream_050r", upstream_sign * 0.50 * radius_m),
        ("upstream_025r", upstream_sign * 0.25 * radius_m),
        ("disk_000r", 0.0),
        ("downstream_025r", -upstream_sign * 0.25 * radius_m),
        ("downstream_050r", -upstream_sign * 0.50 * radius_m),
    )
    return [
        {
            "name": f"op_passage_yz_{label}",
            "label": label,
            "xM": float(x_m),
            "radiusM": radius_m,
            "axialFlowDirection": axial_flow_direction,
        }
        for label, x_m in offsets
    ]


def create_passage_sampling_plane(session, summary, spec):
    name = spec["name"]
    before = set(get_surfaces(session))
    if name in before:
        return {"name": name, "surfaces": [name], "alreadyExists": True, "attempts": []}

    x_m = spec["xM"]
    radius_m = spec["radiusM"]
    attempts = [
        {
            "method": "yz-plane",
            "name_format": name,
            "x": x_m,
            "surfaces": 1,
            "spacing": 0.0,
        },
        {
            "method": "point-and-normal",
            "name_format": name,
            "point": [x_m, 0.0, 0.0],
            "normal_computation_method": "direct",
            "normal": [1.0, 0.0, 0.0],
            "surfaces": 1,
            "spacing": 0.0,
        },
        {
            "method": "three-points",
            "name_format": name,
            "p0": [x_m, -radius_m, -radius_m],
            "p1": [x_m, radius_m, -radius_m],
            "p2": [x_m, -radius_m, radius_m],
            "bounded": False,
            "surfaces": 1,
            "spacing": 0.0,
        },
    ]
    result = {"name": name, "surfaces": [], "alreadyExists": False, "attempts": []}
    command = session.settings.results.surfaces.create_multiple_plane_surfaces
    for kwargs in attempts:
        attempt = {"kwargs": kwargs}
        try:
            value = command(**kwargs)
            after = set(get_surfaces(session))
            created = sorted(after - before)
            selected = [surface for surface in created if name in surface]
            if not selected and name in after:
                selected = [name]
            if not selected:
                selected = created
            attempt.update({"ok": True, "value": stringify(value), "createdSurfaces": created})
            result["attempts"].append(attempt)
            if selected:
                result["surfaces"] = selected
                return result
            before = after
        except Exception as exc:
            attempt.update({"ok": False, "error": repr(exc)})
            result["attempts"].append(attempt)
    return result


def ensure_passage_sampling_planes(session, summary):
    evidence = summary.setdefault("passageSamplingPlaneCreation", {})
    if evidence.get("surfaces"):
        available = set(get_surfaces(session))
        return [surface for surface in evidence["surfaces"] if surface in available]

    plane_rows = []
    surfaces = []
    for spec in passage_sampling_plane_specs(summary):
        row = dict(spec)
        try:
            result = create_passage_sampling_plane(session, summary, spec)
            row.update(result)
            for surface in result.get("surfaces") or []:
                if surface not in surfaces:
                    surfaces.append(surface)
        except Exception as exc:
            row.update({"surfaces": [], "error": repr(exc)})
        plane_rows.append(row)

    evidence.update(
        {
            "mode": "post_processing_yz_planes",
            "reason": "Sample disk-normal passage sections instead of cylindrical MRF coupling surfaces.",
            "planes": plane_rows,
            "surfaces": surfaces,
        }
    )
    if not surfaces:
        summary.setdefault("warnings", []).append(
            {
                "step": "passage_sampling_plane_creation",
                "reason": "No post-processing passage plane surfaces were created.",
                "planes": plane_rows,
            }
        )
    return surfaces


def surface_metrics(session, surfaces):
    metrics = {}
    for surface in surfaces:
        row = {}
        ok, area = record(
            {"steps": [], "errors": []},
            "area",
            lambda surface=surface: session.fields.reduction.area(locations=[surface]),
        )
        row["area"] = area if ok else None
        ok, centroid = record(
            {"steps": [], "errors": []},
            "centroid",
            lambda surface=surface: session.fields.reduction.centroid(locations=[surface]),
        )
        if ok and centroid is not None:
            row["centroid"] = [float(x) for x in centroid]
        else:
            row["centroid"] = None
        metrics[surface] = row
    return metrics


def metric_area(row):
    try:
        return float(row.get("area") or 0.0)
    except Exception:
        return 0.0


def metric_centroid(row):
    centroid = row.get("centroid")
    if centroid is None:
        return None
    try:
        return [float(value) for value in centroid]
    except Exception:
        return None


def metric_yz_radius(row):
    centroid = metric_centroid(row)
    if centroid is None or len(centroid) < 3:
        return None
    return math.hypot(float(centroid[1]), float(centroid[2]))


def usable_surface_item(item):
    name, row = item
    return (
        not name.endswith("-non-overlapping")
        and metric_centroid(row) is not None
        and metric_area(row) > 0.0
    )


def shadow_base_name(name):
    suffix = "-shadow"
    return name[: -len(suffix)] if name.endswith(suffix) else name


def rotating_stationary_coupling_shadow_pair_member(name, surface_names):
    base_name = shadow_base_name(name)
    return (
        base_name.startswith("rotating_fluid-solid-stationary_fluid-solid")
        and base_name in surface_names
        and f"{base_name}-shadow" in surface_names
    )


def rotating_stationary_coupling_shadow_pairs(metrics):
    surface_names = set(metrics)
    pairs = []
    for name in sorted(surface_names):
        if name.endswith("-shadow"):
            continue
        if not name.startswith("rotating_fluid-solid-stationary_fluid-solid"):
            continue
        shadow_name = f"{name}-shadow"
        if shadow_name not in surface_names:
            continue
        if not usable_surface_item((name, metrics[name])):
            continue
        if not usable_surface_item((shadow_name, metrics[shadow_name])):
            continue
        pairs.append(
            {
                "rotating": name,
                "stationary": shadow_name,
                "zones": [shadow_name, name],
                "rotatingArea": metric_area(metrics[name]),
                "stationaryArea": metric_area(metrics[shadow_name]),
                "areaDelta": relative_area_delta(
                    metric_area(metrics[name]),
                    metric_area(metrics[shadow_name]),
                ),
            }
        )
    return pairs


def rotating_domain_prop_wall_candidates(rotating_items, excluded_zones):
    surface_names = {name for name, _ in rotating_items}
    candidates = []
    excluded_coupling_walls = []
    for name, _ in sorted(rotating_items, key=lambda item: (item[0].endswith("-shadow"), item[0])):
        if name in excluded_zones:
            continue
        if rotating_stationary_coupling_shadow_pair_member(name, surface_names):
            excluded_coupling_walls.append(name)
            continue
        candidates.append(name)
    return candidates, excluded_coupling_walls


def relative_area_delta(area_a, area_b):
    denom = max(abs(area_a), abs(area_b), 1.0e-12)
    return abs(area_a - area_b) / denom


def yz_angle_deg(point):
    if point is None:
        return None
    return (math.degrees(math.atan2(float(point[2]), float(point[1]))) + 360.0) % 360.0


def paired_shadow_surface(name, metrics):
    if name.endswith("-shadow"):
        paired = name[: -len("-shadow")]
    else:
        paired = f"{name}-shadow"
    return paired if paired in metrics else None


def interface_selection(stationary_items, rotating_items, metrics):
    if len(stationary_items) < 3:
        raise RuntimeError("Expected stationary outer wall to split into inlet, outlet, and farfield zones.")
    if len(rotating_items) < 2:
        raise RuntimeError("Expected rotating interface and propeller wall zones.")

    # The MRF interface is the largest rotating-fluid surface. Some imported
    # side-split STEP meshes expose its stationary side only as a -shadow mate.
    rotating_interface, rotating_interface_row = max(
        rotating_items,
        key=lambda item: (metric_area(item[1]), not item[0].endswith("-shadow")),
    )
    paired_interface = paired_shadow_surface(rotating_interface, metrics)
    if rotating_interface.endswith("-shadow") and paired_interface:
        rotating_interface = paired_interface
        rotating_interface_row = metrics[rotating_interface]
        paired_interface = paired_shadow_surface(rotating_interface, metrics)
    interface_area = metric_area(rotating_interface_row)

    stationary_match, stationary_match_row = min(
        stationary_items,
        key=lambda item: (
            abs(metric_area(item[1]) - interface_area),
            abs(metric_centroid(item[1])[0]),
        ),
    )
    if relative_area_delta(metric_area(stationary_match_row), interface_area) <= 0.2:
        stationary_interface = stationary_match
        interface_selection_mode = "stationary_area_match"
    elif (
        paired_interface
        and usable_surface_item((paired_interface, metrics[paired_interface]))
        and relative_area_delta(metric_area(metrics[paired_interface]), interface_area) <= 0.05
    ):
        stationary_interface = paired_interface
        interface_selection_mode = "rotating_shadow_pair"
    elif rotating_interface.startswith("rotating_fluid-solid-stationary_fluid-solid"):
        stationary_interface = rotating_interface
        interface_selection_mode = "interior_restart"
    elif len(stationary_items) == 3 and len(rotating_items) >= 2:
        rotating_areas = sorted((metric_area(row) for _, row in rotating_items), reverse=True)
        second_rotating_area = rotating_areas[1] if len(rotating_areas) > 1 else 0.0
        if second_rotating_area > 0.0 and interface_area >= 10.0 * second_rotating_area:
            stationary_interface = rotating_interface
            interface_selection_mode = "interior_restart"
        else:
            raise RuntimeError("Expected a stationary interface or rotating interface shadow pair.")
    else:
        raise RuntimeError("Expected a stationary interface or rotating interface shadow pair.")

    return {
        "stationaryInterface": stationary_interface,
        "rotatingInterface": rotating_interface,
        "interfaceSelectionMode": interface_selection_mode,
        "rotatingInterfaceArea": interface_area,
        "stationaryInterfaceArea": metric_area(metrics[stationary_interface]),
    }


def periodic_sector_pair(candidates, sector_angle_deg=120.0):
    pairs = periodic_sector_pairs(candidates, sector_angle_deg=sector_angle_deg)
    return pairs[0] if pairs else None


def periodic_sector_pairs(candidates, sector_angle_deg=120.0, max_angle_error_deg=3.0):
    possible = []
    for index, item_a in enumerate(candidates):
        name_a, row_a = item_a
        centroid_a = metric_centroid(row_a)
        area_a = metric_area(row_a)
        if not centroid_a or area_a <= 0.0:
            continue
        for name_b, row_b in candidates[index + 1 :]:
            centroid_b = metric_centroid(row_b)
            area_b = metric_area(row_b)
            if not centroid_b or area_b <= 0.0:
                continue
            yz_scale = max(
                abs(centroid_a[1]),
                abs(centroid_a[2]),
                abs(centroid_b[1]),
                abs(centroid_b[2]),
                1.0e-9,
            )
            same_side_product_tolerance = (yz_scale * 1.0e-8) ** 2
            if centroid_a[1] * centroid_b[1] > same_side_product_tolerance:
                continue
            if relative_area_delta(area_a, area_b) > 0.03:
                continue
            x_delta = abs(centroid_a[0] - centroid_b[0])
            z_delta = abs(centroid_a[2] - centroid_b[2])
            if x_delta > 0.05 or z_delta > 0.05:
                continue
            angle_a = yz_angle_deg(centroid_a)
            angle_b = yz_angle_deg(centroid_b)
            angle_delta = abs(angle_a - angle_b)
            angle_delta = min(angle_delta, 360.0 - angle_delta)
            if abs(angle_delta - sector_angle_deg) > max_angle_error_deg:
                continue
            possible.append(
                {
                    "names": [name_a, name_b],
                    "rows": [row_a, row_b],
                    "meanArea": 0.5 * (area_a + area_b),
                    "areaDelta": relative_area_delta(area_a, area_b),
                    "xDelta": x_delta,
                    "zDelta": z_delta,
                    "anglesDeg": [angle_a, angle_b],
                    "angleDeltaDeg": angle_delta,
                }
            )
    possible = sorted(possible, key=lambda row: row["meanArea"], reverse=True)
    pairs = []
    used = set()
    for pair in possible:
        if any(name in used for name in pair["names"]):
            continue
        pairs.append(pair)
        used.update(pair["names"])
    return pairs


def periodic_pair_low_high(pair):
    ordered = sorted(zip(pair["names"], pair["anglesDeg"]), key=lambda item: item[1])
    return [ordered[0][0], ordered[1][0]]


def public_periodic_pair(pair, kind):
    return {
        **{key: value for key, value in pair.items() if key != "rows"},
        "kind": kind,
        "lowHigh": periodic_pair_low_high(pair),
    }


def centroid_distance(row_a, row_b):
    centroid_a = metric_centroid(row_a)
    centroid_b = metric_centroid(row_b)
    if centroid_a is None or centroid_b is None:
        return float("inf")
    return math.sqrt(sum((centroid_a[index] - centroid_b[index]) ** 2 for index in range(3)))


def matching_surface_pairs(stationary_items, rotating_items, max_area_delta=0.03, max_centroid_distance=0.005):
    possible = []
    for stationary_name, stationary_row in stationary_items:
        stationary_area = metric_area(stationary_row)
        if stationary_area <= 0.0:
            continue
        for rotating_name, rotating_row in rotating_items:
            rotating_area = metric_area(rotating_row)
            if rotating_area <= 0.0:
                continue
            area_delta = relative_area_delta(stationary_area, rotating_area)
            distance = centroid_distance(stationary_row, rotating_row)
            if area_delta > max_area_delta or distance > max_centroid_distance:
                continue
            possible.append(
                {
                    "stationary": stationary_name,
                    "rotating": rotating_name,
                    "stationaryArea": stationary_area,
                    "rotatingArea": rotating_area,
                    "areaDelta": area_delta,
                    "centroidDistance": distance,
                }
            )
    possible = sorted(possible, key=lambda row: (row["centroidDistance"], row["areaDelta"]))
    pairs = []
    used_stationary = set()
    used_rotating = set()
    for pair in possible:
        if pair["stationary"] in used_stationary or pair["rotating"] in used_rotating:
            continue
        pairs.append(pair)
        used_stationary.add(pair["stationary"])
        used_rotating.add(pair["rotating"])
    return sorted(pairs, key=lambda row: row["rotatingArea"], reverse=True)


def select_axial_inlet_outlet(stationary_outer, axial_flow_direction):
    min_x = min(stationary_outer, key=lambda item: metric_centroid(item[1])[0])
    max_x = max(stationary_outer, key=lambda item: metric_centroid(item[1])[0])
    if axial_flow_direction == "minus-x-to-plus-x":
        inlet, outlet = min_x, max_x
    elif axial_flow_direction == "plus-x-to-minus-x":
        inlet, outlet = max_x, min_x
    else:
        raise ValueError(f"Unsupported axial flow direction: {axial_flow_direction}")
    return {
        "inlet": inlet[0],
        "outlet": outlet[0],
        "minXZone": min_x[0],
        "maxXZone": max_x[0],
        "inletCentroid": metric_centroid(inlet[1]),
        "outletCentroid": metric_centroid(outlet[1]),
        "minXCentroid": metric_centroid(min_x[1]),
        "maxXCentroid": metric_centroid(max_x[1]),
    }


def expected_thrust_direction_sign(axial_flow_direction):
    if axial_flow_direction == "minus-x-to-plus-x":
        return -1.0
    if axial_flow_direction == "plus-x-to-minus-x":
        return 1.0
    return 1.0


def choose_sector_boundary_zones(stationary_items, rotating_items, metrics, interface, axial_flow_direction):
    stationary_outer = [
        item
        for item in stationary_items
        if item[0] != interface["stationaryInterface"]
    ]
    if len(stationary_outer) < 5:
        raise RuntimeError("Expected sector stationary wall to split into inlet, outlet, farfield, and two periodic faces.")

    axial_selection = select_axial_inlet_outlet(stationary_outer, axial_flow_direction)
    inlet = axial_selection["inlet"]
    outlet = axial_selection["outlet"]
    non_axial = [item for item in stationary_outer if item[0] not in (inlet, outlet)]
    stationary_periodic_pairs = [public_periodic_pair(pair, "stationary") for pair in periodic_sector_pairs(non_axial)]
    if not stationary_periodic_pairs:
        raise RuntimeError("Could not identify a mirrored periodic sector face pair.")

    primary_periodic_pair = stationary_periodic_pairs[0]
    periodic_low, periodic_high = primary_periodic_pair["lowHigh"]
    stationary_periodic_names = {
        name
        for pair in stationary_periodic_pairs
        for name in pair["names"]
    }

    rotating_non_interface = [
        item
        for item in rotating_items
        if item[0] not in {interface["rotatingInterface"], interface["stationaryInterface"]}
    ]
    rotating_periodic_pairs = [
        public_periodic_pair(pair, "rotating")
        for pair in periodic_sector_pairs(rotating_non_interface)
    ]
    rotating_periodic_names = {
        name
        for pair in rotating_periodic_pairs
        for name in pair["names"]
    }

    stationary_interface_candidates = [
        item
        for item in stationary_items
        if item[0] not in {inlet, outlet} and item[0] not in stationary_periodic_names
    ]
    rotating_interface_candidates = [
        item
        for item in rotating_items
        if item[0] not in rotating_periodic_names
    ]
    rotor_stator_pairs = matching_surface_pairs(stationary_interface_candidates, rotating_interface_candidates)
    if not any(
        pair["stationary"] == interface["stationaryInterface"]
        and pair["rotating"] == interface["rotatingInterface"]
        for pair in rotor_stator_pairs
    ):
        rotor_stator_pairs.insert(
            0,
            {
                "stationary": interface["stationaryInterface"],
                "rotating": interface["rotatingInterface"],
                "stationaryArea": metric_area(metrics[interface["stationaryInterface"]]),
                "rotatingArea": metric_area(metrics[interface["rotatingInterface"]]),
                "areaDelta": relative_area_delta(
                    metric_area(metrics[interface["stationaryInterface"]]),
                    metric_area(metrics[interface["rotatingInterface"]]),
                ),
                "centroidDistance": centroid_distance(
                    metrics[interface["stationaryInterface"]],
                    metrics[interface["rotatingInterface"]],
                ),
            },
        )

    stationary_interface_names = {pair["stationary"] for pair in rotor_stator_pairs}
    rotating_interface_names = {pair["rotating"] for pair in rotor_stator_pairs}
    periodic_pairs = stationary_periodic_pairs + rotating_periodic_pairs
    farfield_items = [
        item
        for item in non_axial
        if item[0] not in stationary_periodic_names and item[0] not in stationary_interface_names
    ]
    if not farfield_items:
        raise RuntimeError("No sector farfield zones remain after periodic-pair selection.")
    farfield = max(farfield_items, key=lambda item: metric_area(item[1]))[0]
    farfield_zones = [name for name, _ in sorted(farfield_items)]

    excluded_rotating_zones = rotating_interface_names | rotating_periodic_names | stationary_interface_names
    rotating_domain_wall_candidates, excluded_coupling_wall_candidates = (
        rotating_domain_prop_wall_candidates(rotating_items, excluded_rotating_zones)
    )
    prop_solid_walls = [
        name
        for name, row in sorted(metrics.items())
        if name.startswith("prop_solid") and usable_surface_item((name, row)) and not name.endswith("-shadow")
    ]
    prop_walls = prop_solid_walls or rotating_domain_wall_candidates
    if not prop_walls:
        raise RuntimeError("No propeller wall zones were found.")

    zones = {
        "domainTopology": "sector_periodic",
        "inlet": inlet,
        "outlet": outlet,
        "farfield": farfield,
        "farfieldZones": farfield_zones,
        "stationaryInterface": interface["stationaryInterface"],
        "rotatingInterface": interface["rotatingInterface"],
        "stationaryInterfaceZones": sorted(stationary_interface_names),
        "rotatingInterfaceZones": sorted(rotating_interface_names),
        "rotorStatorInterfacePairs": rotor_stator_pairs,
        "periodicLow": periodic_low,
        "periodicHigh": periodic_high,
        "periodicPair": [periodic_low, periodic_high],
        "periodicPairs": periodic_pairs,
        "propWalls": prop_walls,
        "selectionEvidence": {
            "axialFlowDirection": axial_flow_direction,
            "axialInletOutletSelection": axial_selection,
            "interfaceSelectionMode": interface["interfaceSelectionMode"],
            "rotatingInterfaceArea": interface["rotatingInterfaceArea"],
            "stationaryInterfaceArea": interface["stationaryInterfaceArea"],
            "stationaryOuterAreas": {name: metric_area(row) for name, row in stationary_outer},
            "periodicPairSelection": primary_periodic_pair,
            "periodicPairs": periodic_pairs,
            "rotorStatorInterfacePairs": rotor_stator_pairs,
            "farfieldZones": farfield_zones,
            "farfieldAreas": {name: metric_area(metrics[name]) for name in farfield_zones},
            "propWallAreas": {name: metric_area(metrics[name]) for name in prop_walls},
            "propWallSelectionMode": "prop_solid_named_walls" if prop_solid_walls else "rotating_domain_fallback",
            "rotatingDomainWallCandidates": rotating_domain_wall_candidates,
            "excludedRotatingStationaryCouplingWallCandidates": excluded_coupling_wall_candidates,
            "excludedRotatingBoundaryZones": sorted(excluded_rotating_zones),
        },
    }
    return classify_prop_wall_groups_from_names(zones, metrics=metrics)


def choose_boundary_zones(metrics, domain_topology="auto", axial_flow_direction="minus-x-to-plus-x"):
    stationary_items = [
        item
        for item in metrics.items()
        if item[0].startswith("stationary_fluid-solid") and usable_surface_item(item)
    ]
    rotating_items = [
        item
        for item in metrics.items()
        if item[0].startswith("rotating_fluid-solid") and usable_surface_item(item)
    ]
    if len(stationary_items) < 3:
        raise RuntimeError("Expected stationary outer wall to split into inlet, outlet, and farfield zones.")
    if len(rotating_items) < 2:
        raise RuntimeError("Expected rotating interface and propeller wall zones.")

    interface = interface_selection(stationary_items, rotating_items, metrics)
    coupling_shadow_pairs = rotating_stationary_coupling_shadow_pairs(metrics)
    coupling_shadow_pair_zones = {
        zone
        for pair in coupling_shadow_pairs
        for zone in pair.get("zones", [])
    }

    if domain_topology in ("sector", "auto") and len(stationary_items) >= 7:
        try:
            return choose_sector_boundary_zones(
                stationary_items,
                rotating_items,
                metrics,
                interface,
                axial_flow_direction,
            )
        except Exception:
            if domain_topology == "sector":
                raise

    stationary_outer = [
        item
        for item in stationary_items
        if item[0] != interface["stationaryInterface"]
    ]
    if len(stationary_outer) < 3:
        raise RuntimeError("Expected stationary outer wall to split into inlet, outlet, and farfield zones.")

    axial_selection = select_axial_inlet_outlet(stationary_outer, axial_flow_direction)
    inlet = axial_selection["inlet"]
    outlet = axial_selection["outlet"]
    farfield_candidates = [item for item in stationary_outer if item[0] not in (inlet, outlet)]
    farfield = max(farfield_candidates, key=lambda item: metric_area(item[1]))[0]

    excluded_rotating_zones = {
        interface["rotatingInterface"],
        interface["stationaryInterface"],
    } | coupling_shadow_pair_zones
    rotating_domain_wall_candidates, excluded_coupling_wall_candidates = (
        rotating_domain_prop_wall_candidates(rotating_items, excluded_rotating_zones)
    )
    prop_solid_walls = [
        name
        for name, row in sorted(metrics.items())
        if name.startswith("prop_solid") and usable_surface_item((name, row)) and not name.endswith("-shadow")
    ]
    prop_walls = prop_solid_walls or rotating_domain_wall_candidates
    if not prop_walls:
        raise RuntimeError("No propeller wall zones were found.")

    zones = {
        "domainTopology": "full",
        "inlet": inlet,
        "outlet": outlet,
        "farfield": farfield,
        "farfieldZones": [farfield],
        "stationaryInterface": interface["stationaryInterface"],
        "rotatingInterface": interface["rotatingInterface"],
        "rotorStatorInteriorShadowPairs": coupling_shadow_pairs,
        "rotorStatorInteriorShadowPairZones": sorted(coupling_shadow_pair_zones),
        "propWalls": prop_walls,
        "selectionEvidence": {
            "axialFlowDirection": axial_flow_direction,
            "axialInletOutletSelection": axial_selection,
            "interfaceSelectionMode": interface["interfaceSelectionMode"],
            "rotatingInterfaceArea": interface["rotatingInterfaceArea"],
            "stationaryInterfaceArea": interface["stationaryInterfaceArea"],
            "stationaryOuterAreas": {name: metric_area(row) for name, row in stationary_outer},
            "propWallAreas": {name: metric_area(metrics[name]) for name in prop_walls},
            "propWallSelectionMode": "prop_solid_named_walls" if prop_solid_walls else "rotating_domain_fallback",
            "rotatingDomainWallCandidates": rotating_domain_wall_candidates,
            "excludedRotatingStationaryCouplingWallCandidates": excluded_coupling_wall_candidates,
            "rotorStatorInteriorShadowPairs": coupling_shadow_pairs,
        },
    }
    return classify_prop_wall_groups_from_names(zones, metrics=metrics)


def classify_prop_wall_groups_from_names(zones, metrics=None, hub_radius_m=None):
    prop_walls = list(zones.get("propWalls") or [])
    if not prop_walls:
        zones["propBladeWalls"] = []
        zones["propHubWalls"] = []
        return zones
    if zones.get("propBladeWalls") is not None and zones.get("propHubWalls") is not None:
        return zones

    metrics = metrics or {}
    wall_areas = {wall: metric_area(metrics.get(wall, {})) for wall in prop_walls}
    wall_radii = {wall: metric_yz_radius(metrics.get(wall, {})) for wall in prop_walls}
    max_area = max(wall_areas.values(), default=0.0)
    small_fragment_limit = max_area * 0.05 if max_area > 0.0 else 0.0

    if metrics and hub_radius_m is not None and hub_radius_m > 0.0:
        hub_walls = []
        blade_walls = []
        for wall in prop_walls:
            area = wall_areas.get(wall, 0.0)
            radius = wall_radii.get(wall)
            is_dominant_wall = max_area > 0.0 and area >= 0.75 * max_area
            if (
                not is_dominant_wall
                and radius is not None
                and radius <= 1.25 * hub_radius_m
                and (small_fragment_limit <= 0.0 or area > small_fragment_limit)
            ):
                hub_walls.append(wall)
            else:
                blade_walls.append(wall)
        if hub_walls:
            zones["propBladeWalls"] = blade_walls
            zones["propHubWalls"] = hub_walls
            zones.setdefault("selectionEvidence", {})["propWallGroupClassification"] = {
                "mode": "metric_hub_radius",
                "hubRadiusM": hub_radius_m,
                "wallAreas": wall_areas,
                "wallCentroidRadiiM": wall_radii,
                "bladeWalls": blade_walls,
                "hubWalls": hub_walls,
            }
            return zones

    for base_wall in prop_walls:
        suffix_walls = [
            wall
            for wall in prop_walls
            if wall != base_wall and wall.startswith(f"{base_wall}:")
        ]
        if suffix_walls:
            tiny_suffix_walls = [
                wall
                for wall in suffix_walls
                if wall_areas.get(wall, 0.0) <= small_fragment_limit
            ]
            if len(tiny_suffix_walls) == len(suffix_walls):
                zones["propBladeWalls"] = prop_walls
                zones["propHubWalls"] = []
                zones.setdefault("selectionEvidence", {})["propWallGroupClassification"] = {
                    "mode": "dominant_wall_with_tiny_suffix_fragments",
                    "baseBladeWall": base_wall,
                    "tinySuffixBladeFragments": suffix_walls,
                    "wallAreas": wall_areas,
                    "smallFragmentAreaLimit": small_fragment_limit,
                }
                return zones
            zones["propBladeWalls"] = [base_wall]
            zones["propHubWalls"] = suffix_walls
            zones.setdefault("selectionEvidence", {})["propWallGroupClassification"] = {
                "mode": "base_wall_plus_split_suffix",
                "baseBladeWall": base_wall,
                "suffixHubWalls": suffix_walls,
            }
            return zones

    zones["propBladeWalls"] = prop_walls
    zones["propHubWalls"] = []
    zones.setdefault("selectionEvidence", {})["propWallGroupClassification"] = {
        "mode": "all_prop_walls_as_blade",
        "reason": "No base-wall/suffix split pattern was present.",
    }
    return zones


def parse_name_tokens(value):
    if value is None:
        return []
    if isinstance(value, str):
        raw_tokens = value.replace(";", ",").split(",")
    else:
        raw_tokens = list(value)
    tokens = []
    for token in raw_tokens:
        text = str(token).strip().lower()
        if text:
            tokens.append(text)
    return tokens


def find_named_wall_zones(metrics, tokens):
    tokens = parse_name_tokens(tokens)
    if not tokens:
        return []
    matches = []
    for name, row in sorted((metrics or {}).items()):
        lowered = str(name).lower()
        if usable_surface_item((name, row)) and any(token in lowered for token in tokens):
            matches.append(name)
    return matches


def assign_gearcase_wall_groups_from_names(zones, metrics=None, gearcase_tokens=None):
    gearcase_walls = find_named_wall_zones(metrics or {}, gearcase_tokens)
    prop_walls = list(zones.get("propWalls") or [])
    if gearcase_walls:
        prop_walls = [wall for wall in prop_walls if wall not in gearcase_walls]
        zones["propWalls"] = prop_walls
        zones["propBladeWalls"] = [
            wall for wall in list(zones.get("propBladeWalls") or []) if wall not in gearcase_walls
        ]
        zones["propHubWalls"] = [
            wall for wall in list(zones.get("propHubWalls") or []) if wall not in gearcase_walls
        ]
    zones["gearcaseWalls"] = gearcase_walls
    zones.setdefault("selectionEvidence", {})["gearcaseWallSelection"] = {
        "mode": "name_token_match" if gearcase_walls else "not_found",
        "nameTokens": parse_name_tokens(gearcase_tokens),
        "gearcaseWalls": gearcase_walls,
        "gearcaseWallAreas": {name: metric_area((metrics or {}).get(name, {})) for name in gearcase_walls},
        "excludedFromPropCoefficientSurfaces": bool(gearcase_walls),
        "excludedFromShaftTorque": bool(gearcase_walls),
    }
    return zones


def split_prop_wall_by_hub_axis_register(session, summary, zones, args, metrics=None):
    prop_walls = zones.get("propWalls") or []
    metrics = metrics or {}
    wall_areas = {wall: metric_area(metrics.get(wall, {})) for wall in prop_walls}
    max_area = max(wall_areas.values(), default=0.0)
    split_source_walls = [
        wall
        for wall in prop_walls
        if wall_areas.get(wall, 0.0) >= max(max_area * 0.05, 1.0e-12)
        and not wall.endswith("-shadow")
    ]
    evidence = {
        "enabled": True,
        "sourcePropWalls": prop_walls,
        "sourcePropWallAreas": wall_areas,
        "splitSourceWalls": split_source_walls,
        "registerName": args.hub_wall_register_name,
        "hubRegisterRadiusM": args.hub_wall_register_radius_m,
        "hubRegisterAxisMinXM": args.hub_wall_register_axis_min_x_m,
        "hubRegisterAxisMaxXM": args.hub_wall_register_axis_max_x_m,
    }
    if not split_source_walls:
        evidence["skipped"] = True
        evidence["reason"] = "no_dominant_physical_prop_wall_candidates"
        zones.setdefault("selectionEvidence", {})["hubAxisWallSplit"] = evidence
        summary.setdefault("warnings", []).append({"step": "hub_axis_wall_split", **evidence})
        return zones, None

    register_name = args.hub_wall_register_name
    crs = session.settings.solution.cell_registers
    if register_name not in crs.get_object_names():
        record(summary, "create_hub_axis_cell_register", lambda: crs.create(register_name), fatal=True)
    register = crs[register_name]
    register_state = {
        "option": "cylinder",
        "cylinder": {
            "axis_begin": [args.hub_wall_register_axis_min_x_m, 0.0, 0.0],
            "axis_end": [args.hub_wall_register_axis_max_x_m, 0.0, 0.0],
            "radius": args.hub_wall_register_radius_m,
            "inside": True,
        },
    }
    record(
        summary,
        "set_hub_axis_cell_register_cylinder",
        lambda: register.type.set_state(register_state),
        fatal=True,
    )
    split_attempts = []
    for source_wall in split_source_walls:
        try:
            result = session.settings.mesh.modify_zones.sep_face_zone_mark(
                face_zone_name=source_wall,
                register_name=register_name,
                move_faces=True,
            )
            summary["steps"].append(
                {
                    "name": f"split_prop_wall_by_hub_axis_register_{report_name_token(source_wall)}",
                    "ok": True,
                    "value": stringify(result),
                }
            )
            split_attempts.append({"sourceWall": source_wall, "ok": True, "value": stringify(result)})
        except Exception as exc:
            summary["steps"].append(
                {
                    "name": f"split_prop_wall_by_hub_axis_register_{report_name_token(source_wall)}",
                    "ok": False,
                    "error": repr(exc),
                    "trace": traceback.format_exc(),
                }
            )
            split_attempts.append({"sourceWall": source_wall, "ok": False, "error": repr(exc)})
    evidence["splitAttempts"] = split_attempts
    if not any(row.get("ok") for row in split_attempts):
        evidence["skipped"] = True
        evidence["reason"] = "all_split_attempts_failed"
        zones.setdefault("selectionEvidence", {})["hubAxisWallSplit"] = evidence
        summary.setdefault("warnings", []).append({"step": "hub_axis_wall_split", **evidence})
        return zones, None

    surfaces_after = get_surfaces(session)
    metrics_after = surface_metrics(session, surfaces_after)
    zones_after = choose_boundary_zones(metrics_after, args.domain_topology, args.axial_flow_direction)
    split_walls = zones_after.get("propWalls") or []
    new_walls = [name for name in split_walls if name not in prop_walls]
    retained_walls = [name for name in split_walls if name in prop_walls]
    evidence.update(
        {
            "registerState": register_state,
            "splitPropWalls": split_walls,
            "newHubWallCandidates": new_walls,
            "retainedBladeWallCandidates": retained_walls,
            "splitWallAreas": {name: metric_area(metrics_after.get(name, {})) for name in split_walls},
        }
    )
    if new_walls:
        zones_after["propHubWalls"] = new_walls
        blade_walls = []
        for hub_wall in new_walls:
            if ":" not in hub_wall:
                continue
            base_wall = hub_wall.rsplit(":", 1)[0]
            if base_wall in split_walls and base_wall not in blade_walls:
                blade_walls.append(base_wall)
        if not blade_walls:
            blade_walls = [name for name in split_walls if name not in new_walls]
        zones_after["propBladeWalls"] = blade_walls
        evidence["classificationMode"] = "marked_faces_moved_to_new_zone"
        zones_after.setdefault("selectionEvidence", {})["propWallSelectionMode"] = "fluent_hub_axis_register_split"
        zones_after.setdefault("selectionEvidence", {})["propWallSelectionRepairMode"] = "hub_axis_cell_register"
        zones_after.setdefault("selectionEvidence", {})["propWallSelectionRepair"] = {
            "mode": "hub_axis_cell_register",
            "sourceMode": (zones.get("selectionEvidence") or {}).get("propWallSelectionMode"),
            "newHubWallCandidates": new_walls,
            "retainedBladeWallCandidates": zones_after["propBladeWalls"],
            "broadRotatingWallCandidatesExcludedFromCoefficients": [
                name for name in split_walls if name not in set(zones_after["propBladeWalls"] + zones_after["propHubWalls"])
            ],
            "note": (
                "Fluent-side face-zone split repaired prop/hub coefficient reporting for a setup audit. "
                "Source-named CAESES labels are still preferred when a clean imprinted export is available."
            ),
        }
    else:
        zones_after = classify_prop_wall_groups_from_names(
            zones_after,
            metrics=metrics_after,
            hub_radius_m=args.hub_wall_register_radius_m,
        )
        evidence["classificationMode"] = "unclassified_split"
        summary.setdefault("warnings", []).append({"step": "hub_axis_wall_split_classification", **evidence})
    zones_after.setdefault("selectionEvidence", {})["hubAxisWallSplit"] = evidence
    return zones_after, metrics_after


def reduction_value(summary, name, fn):
    ok, value = record(summary, name, fn)
    return value if ok else None


def optional_value(summary, name, fn):
    try:
        value = fn()
        summary["steps"].append({"name": name, "ok": True, "optional": True, "value": stringify(value)})
        return value
    except Exception as exc:
        summary["steps"].append(
            {
                "name": name,
                "ok": False,
                "optional": True,
                "error": repr(exc),
                "trace": traceback.format_exc(),
            }
        )
        summary["warnings"].append({"step": name, "error": repr(exc)})
        return None


def vector_or_none(value):
    if value is None:
        return None
    try:
        return [float(x) for x in value]
    except Exception:
        return None


def safe_vector(value):
    result = vector_or_none(value)
    return result if result is not None else None


def first_component_or_none(value):
    if value is None:
        return None
    if isinstance(value, dict):
        for key in ("value", "result", "compute"):
            if key in value:
                return first_component_or_none(value[key])
        return None
    if isinstance(value, (list, tuple)):
        if not value:
            return None
        return first_component_or_none(value[0])
    try:
        return float(value)
    except Exception:
        return None


def extract_report_value(result, name):
    rows = result if isinstance(result, list) else [result]
    for row in rows:
        if isinstance(row, dict) and name in row:
            return row[name]
    return result


def report_definition_value(session, category, name, state):
    report_defs = session.settings.solution.report_definitions
    collection = getattr(report_defs, category)
    if name not in collection.get_object_names():
        collection.create(name)
    collection[name].set_state(state)
    result = report_defs.compute(report_defs=[name])
    return {
        "name": name,
        "category": category,
        "state": state,
        "compute": result,
        "value": extract_report_value(result, name),
    }


def cell_zone_material_from_state(state):
    if isinstance(state, dict):
        general = state.get("general")
        if isinstance(general, dict):
            material = general.get("material")
            if material is not None:
                return material
        material = state.get("material")
        if material is not None:
            return material
    return None


def set_fluid_zone_material(session, zone_name, material_name):
    fluid_zones = session.settings.setup.cell_zone_conditions.fluid
    attempts = []

    def attempt(label, fn):
        try:
            fn()
            state = fluid_zones[zone_name].get_state()
            attempts.append(
                {
                    "label": label,
                    "ok": True,
                    "material": cell_zone_material_from_state(state),
                    "state": stringify(state),
                }
            )
        except Exception as exc:
            attempts.append({"label": label, "ok": False, "error": repr(exc)})

    attempt(
        "collection_single_zone_set_state",
        lambda: session.settings.setup.cell_zone_conditions.set_state(
            {"fluid": {zone_name: {"general": {"material": material_name}}}}
        ),
    )
    attempt(
        "zone_general_set_state",
        lambda: fluid_zones[zone_name].general.set_state({"material": material_name}),
    )

    def merged_zone_set_state():
        state = fluid_zones[zone_name].get_state()
        if not isinstance(state, dict):
            state = {}
        general = state.setdefault("general", {})
        if not isinstance(general, dict):
            general = {}
            state["general"] = general
        general["material"] = material_name
        fluid_zones[zone_name].set_state(state)

    attempt("zone_merged_set_state", merged_zone_set_state)
    attempt(
        "zone_material_leaf_set_state",
        lambda: fluid_zones[zone_name].general.material.set_state(material_name),
    )

    final_state = fluid_zones[zone_name].get_state()
    final_material = cell_zone_material_from_state(final_state)
    return {
        "zone": zone_name,
        "targetMaterial": material_name,
        "finalMaterial": final_material,
        "pass": final_material == material_name,
        "attempts": attempts,
    }


def assign_material_to_fluid_zones(session, material_name, required=None):
    fluid_zones = session.settings.setup.cell_zone_conditions.fluid
    available = list(fluid_zones.get_object_names())
    if required is None:
        required = ["rotating_fluid-solid", "stationary_fluid-solid"]
    missing = [zone for zone in required if zone not in available]
    if missing:
        raise RuntimeError(f"Required fluid cell zone(s) missing: {missing}; available={available}")
    results = [set_fluid_zone_material(session, zone, material_name) for zone in required]
    failed = [row for row in results if not row["pass"]]
    if failed:
        raise RuntimeError(f"Failed to assign {material_name} to all fluid zones: {failed}")
    return {"material": material_name, "availableFluidZones": available, "zones": results}


def assign_water_to_fluid_zones(session, material_name="water-liquid"):
    return assign_material_to_fluid_zones(session, material_name)


def validate_fluid_zone_materials(session, material_name="water-liquid", required=None):
    fluid_zones = session.settings.setup.cell_zone_conditions.fluid
    available = list(fluid_zones.get_object_names())
    if required is None:
        required = ["rotating_fluid-solid", "stationary_fluid-solid"]
    missing = [zone for zone in required if zone not in available]
    materials = []
    for zone in required:
        if zone in available:
            state = fluid_zones[zone].get_state()
            materials.append(
                {
                    "zone": zone,
                    "material": cell_zone_material_from_state(state),
                    "state": stringify(state),
                }
            )
    failed = [row for row in materials if row["material"] != material_name]
    result = {
        "targetMaterial": material_name,
        "availableFluidZones": available,
        "missing": missing,
        "zones": materials,
        "pass": not missing and not failed,
    }
    if missing or failed:
        raise RuntimeError(f"Fluid material validation failed: {result}")
    return result


def results_force_moment_queries(session, summary, zones):
    report = session.settings.results.report
    prop_walls = zones["propWalls"]
    rows = {}
    rows["forces_x"] = optional_value(
        summary,
        "results_report_get_forces_forces_x",
        lambda: report.get_forces(
            option="forces",
            wall_zones=prop_walls,
            direction_vector=[1.0, 0.0, 0.0],
        ),
    )
    rows["moments_x"] = optional_value(
        summary,
        "results_report_get_forces_moments_x",
        lambda: report.get_forces(
            option="moments",
            wall_zones=prop_walls,
            momentum_center=[0.0, 0.0, 0.0],
            momentum_axis=[1.0, 0.0, 0.0],
        ),
    )
    return rows


def set_operating_point(session, zones, args, inlet_velocity):
    bc = session.settings.setup.boundary_conditions
    session.settings.setup.cell_zone_conditions.fluid[
        "rotating_fluid-solid"
    ].reference_frame.set_state(
        {
            "frame_motion": True,
            "mrf_omega": {"option": "value", "value": args.omega_rad_s},
            "reference_frame_axis_origin": [
                {"option": "value", "value": 0.0},
                {"option": "value", "value": 0.0},
                {"option": "value", "value": 0.0},
            ],
            "reference_frame_axis_direction": [
                {"option": "value", "value": 1.0},
                {"option": "value", "value": 0.0},
                {"option": "value", "value": 0.0},
            ],
        }
    )
    bc.velocity_inlet[zones["inlet"]].momentum.set_state(
        {
            "velocity_specification_method": "Magnitude, Normal to Boundary",
            "reference_frame": "Absolute",
            "velocity_magnitude": {"option": "value", "value": inlet_velocity},
        }
    )
    return {
        "rotatingFrame": session.settings.setup.cell_zone_conditions.fluid[
            "rotating_fluid-solid"
        ].reference_frame.get_state(),
        "inletMomentum": bc.velocity_inlet[zones["inlet"]].momentum.get_state(),
    }


def set_velocity_formulation(session, requested):
    solver = session.settings.setup.general.solver
    formulation = solver.velocity_formulation
    before = formulation.get_state()
    if requested == "preserve":
        return {
            "requested": requested,
            "before": before,
            "after": before,
            "solver": solver.get_state(),
        }
    candidates = [requested, requested.capitalize()]
    errors = []
    for candidate in candidates:
        try:
            formulation.set_state(candidate)
            after = formulation.get_state()
            return {
                "requested": requested,
                "applied": candidate,
                "before": before,
                "after": after,
                "solver": solver.get_state(),
            }
        except Exception as exc:
            errors.append({"candidate": candidate, "error": repr(exc)})
    raise RuntimeError(f"Could not set velocity formulation to {requested}: {errors}")


def set_viscous_model(session, requested):
    viscous = session.settings.setup.models.viscous
    before = viscous.get_state()
    if requested == "preserve":
        return {"requested": requested, "before": before, "after": before}

    def set_state_only(state):
        viscous.set_state(state)

    def set_model_attrs(model, model_attr=None, model_value=None):
        viscous.model.set_state(model)
        if model_attr and model_value:
            getattr(viscous, model_attr).set_state(model_value)

    if requested == "sst":
        candidates = [
            ("set_state_komega_sst", lambda: set_state_only({"model": "k-omega", "k_omega_model": "sst"})),
            ("set_attrs_komega_sst", lambda: set_model_attrs("k-omega", "k_omega_model", "sst")),
        ]
        expected_model = "k-omega"
        expected_submodel = ("k_omega_model", "sst")
    elif requested == "realizable-ke":
        candidates = [
            (
                "set_state_realizable_ke",
                lambda: set_state_only({"model": "k-epsilon", "k_epsilon_model": "realizable"}),
            ),
            ("set_attrs_realizable_ke", lambda: set_model_attrs("k-epsilon", "k_epsilon_model", "realizable")),
        ]
        expected_model = "k-epsilon"
        expected_submodel = ("k_epsilon_model", "realizable")
    elif requested == "laminar":
        candidates = [
            ("set_state_laminar", lambda: set_state_only({"model": "laminar"})),
            ("set_attr_laminar", lambda: viscous.model.set_state("laminar")),
        ]
        expected_model = "laminar"
        expected_submodel = None
    else:
        raise ValueError(f"Unknown viscous model: {requested}")

    errors = []
    for label, apply_candidate in candidates:
        try:
            apply_candidate()
            after = viscous.get_state()
            model_ok = after.get("model") == expected_model
            submodel_ok = True
            if expected_submodel:
                submodel_key, submodel_value = expected_submodel
                submodel_ok = after.get(submodel_key) == submodel_value
            if model_ok and submodel_ok:
                return {
                    "requested": requested,
                    "applied": label,
                    "before": before,
                    "after": after,
                }
            errors.append({"candidate": label, "state": after})
        except Exception as exc:
            errors.append({"candidate": label, "error": repr(exc)})
    raise RuntimeError(f"Could not set viscous model to {requested}: {errors}")


def set_solution_method_variant(session, args):
    methods = session.settings.solution.methods
    before = methods.get_state()
    requested = {
        "pressureVelocityCoupling": args.pressure_velocity_coupling,
        "pressureScheme": args.pressure_scheme,
        "momentumScheme": args.momentum_scheme,
        "turbulenceScheme": args.turbulence_scheme,
        "implicitBodyforceTreatment": args.implicit_bodyforce_treatment,
    }
    coupling_map = {
        "preserve": None,
        "coupled": "Coupled",
        "simple": "SIMPLE",
        "simplec": "SIMPLEC",
        "piso": "PISO",
    }
    pressure_map = {
        "preserve": None,
        "second-order": "second-order",
        "presto": "presto!",
    }
    changed = False
    coupling_after = None
    if args.pressure_velocity_coupling != "preserve":
        coupling = methods.p_v_coupling.get_state()
        coupling["flow_scheme"] = coupling_map[args.pressure_velocity_coupling]
        methods.p_v_coupling.set_state(coupling)
        coupling_after = methods.p_v_coupling.get_state()
        changed = True

    spatial_after = None
    if (
        args.pressure_scheme != "preserve"
        or args.momentum_scheme != "preserve"
        or args.turbulence_scheme != "preserve"
    ):
        spatial = methods.spatial_discretization.get_state()
        discretization = spatial.setdefault("discretization_scheme", {})
        pressure_value = pressure_map[args.pressure_scheme]
        if pressure_value is not None:
            discretization["pressure"] = pressure_value
            changed = True
        if args.momentum_scheme != "preserve":
            discretization["mom"] = args.momentum_scheme
            changed = True
        if args.turbulence_scheme != "preserve":
            for variable in ("k", "omega", "epsilon"):
                if variable in discretization:
                    discretization[variable] = args.turbulence_scheme
                    changed = True
        methods.spatial_discretization.set_state(spatial)
        spatial_after = methods.spatial_discretization.get_state()

    expert_after = None
    if args.implicit_bodyforce_treatment != "preserve":
        expert = methods.expert.get_state()
        expert["implicit_bodyforce_treatment"] = args.implicit_bodyforce_treatment == "enable"
        methods.expert.set_state(expert)
        expert_after = methods.expert.get_state()
        changed = True

    after = methods.get_state()
    return {
        "requested": requested,
        "changed": changed,
        "before": before,
        "pressureVelocityCouplingAfter": coupling_after,
        "spatialDiscretizationAfter": spatial_after,
        "expertAfter": expert_after,
        "after": after,
    }


def set_courant_number(session, value):
    if value is None or value <= 0.0:
        return {"requested": value, "changed": False}

    def snapshot_state():
        state = {}
        try:
            state["controls"] = session.settings.solution.controls.get_state()
        except Exception as exc:
            state["controlsError"] = repr(exc)
        try:
            state["pseudoTimeMethod"] = session.settings.solution.methods.pseudo_time_method.get_state()
        except Exception as exc:
            state["pseudoTimeMethodError"] = repr(exc)
        return state

    def apply_candidates():
        candidates = [
        (
            "settings_solution_controls_p_v_controls_flow_courant_number_set_state",
            lambda: session.settings.solution.controls.p_v_controls.flow_courant_number.set_state(value),
        ),
        (
            "settings_solution_controls_p_v_controls_flow_courant_number_call",
            lambda: session.settings.solution.controls.p_v_controls.flow_courant_number(value),
        ),
        (
            "settings_solution_controls_p_v_controls_pseudo_time_localdt_courant_number_set_state",
            lambda: session.settings.solution.controls.p_v_controls.pseudo_time_localdt_courant_number.set_state(value),
        ),
        (
            "settings_solution_controls_p_v_controls_pseudo_time_localdt_courant_number_call",
            lambda: session.settings.solution.controls.p_v_controls.pseudo_time_localdt_courant_number(value),
        ),
        (
            "settings_solution_controls_courant_number_set_state",
            lambda: session.settings.solution.controls.courant_number.set_state(value),
        ),
        (
            "settings_solution_controls_courant_number_call",
            lambda: session.settings.solution.controls.courant_number(value),
        ),
        ("tui_solve_set_courant_number_float", lambda: session.tui.solve.set.courant_number(value)),
        ("tui_solve_set_courant_number_text", lambda: session.tui.solve.set.courant_number(str(value))),
        ]
        errors = []
        for label, apply_candidate in candidates:
            try:
                result = apply_candidate()
                return {
                    "ok": True,
                    "applied": label,
                    "result": repr(result),
                    "errors": errors,
                }
            except Exception as exc:
                errors.append({"candidate": label, "error": repr(exc)})
        return {"ok": False, "errors": errors}

    before = snapshot_state()
    first = apply_candidates()
    if first["ok"]:
        return {
            "requested": value,
            "changed": True,
            "applied": first["applied"],
            "result": first["result"],
            "candidateErrors": first["errors"],
            "before": before,
            "after": snapshot_state(),
        }

    activation_errors = []
    activation_candidates = [
        (
            "methods_pseudo_time_formulation_coupled_solver_local_time_step_set_state",
            lambda: session.settings.solution.methods.pseudo_time_method.formulation.coupled_solver.set_state("local-time-step"),
        ),
        (
            "methods_pseudo_time_formulation_coupled_solver_local_time_step_call",
            lambda: session.settings.solution.methods.pseudo_time_method.formulation.coupled_solver("local-time-step"),
        ),
    ]
    for label, activate_candidate in activation_candidates:
        try:
            activation_result = activate_candidate()
            second = apply_candidates()
            if second["ok"]:
                return {
                    "requested": value,
                    "changed": True,
                    "activationApplied": label,
                    "activationResult": repr(activation_result),
                    "applied": second["applied"],
                    "result": second["result"],
                    "candidateErrorsBeforeActivation": first["errors"],
                    "candidateErrorsAfterActivation": second["errors"],
                    "before": before,
                    "after": snapshot_state(),
                }
            activation_errors.append(
                {
                    "candidate": label,
                    "result": repr(activation_result),
                    "postActivationErrors": second["errors"],
                }
            )
        except Exception as exc:
            activation_errors.append({"candidate": label, "error": repr(exc)})

    raise RuntimeError(
        f"Could not set coupled solver Courant number to {value}: "
        f"before={before}; direct={first['errors']}; activation={activation_errors}"
    )


def set_p_v_explicit_relaxation(session, pressure_value, momentum_value):
    if (pressure_value is None or pressure_value <= 0.0) and (momentum_value is None or momentum_value <= 0.0):
        return {"requestedPressure": pressure_value, "requestedMomentum": momentum_value, "changed": False}
    controls = session.settings.solution.controls.p_v_controls
    before = controls.get_state()
    changed = False
    applied = {}
    if pressure_value is not None and pressure_value > 0.0:
        controls.explicit_pressure_under_relaxation.set_state(pressure_value)
        applied["explicitPressureUnderRelaxation"] = pressure_value
        changed = True
    if momentum_value is not None and momentum_value > 0.0:
        controls.explicit_momentum_under_relaxation.set_state(momentum_value)
        applied["explicitMomentumUnderRelaxation"] = momentum_value
        changed = True
    return {
        "requestedPressure": pressure_value,
        "requestedMomentum": momentum_value,
        "changed": changed,
        "applied": applied,
        "before": before,
        "after": controls.get_state(),
    }


def set_inlet_turbulence(session, zones, args):
    bc = session.settings.setup.boundary_conditions
    turbulence = bc.velocity_inlet[zones["inlet"]].turbulence
    turbulence.set_state(
        {
            "turbulence_specification": "Intensity and Viscosity Ratio",
            "turbulent_intensity": args.inlet_turbulence_intensity,
            "turbulent_viscosity_ratio": args.inlet_turbulence_viscosity_ratio,
        }
    )
    return turbulence.get_state()


def set_outlet_turbulence(session, zones, args):
    bc = session.settings.setup.boundary_conditions
    return set_pressure_outlet_turbulence_for_zones(session, [zones["outlet"]], args)[zones["outlet"]]


def fluent_outlet_backflow_direction_method(method):
    if method == "from-neighboring-cell":
        return "From Neighboring Cell"
    return "Normal to Boundary"


def vector_state(x_value, y_value, z_value):
    return [
        {"option": "value", "value": x_value},
        {"option": "value", "value": y_value},
        {"option": "value", "value": z_value},
    ]


def pressure_outlet_momentum_state(args, radial_equilibrium=False):
    use_radial_equilibrium = bool(radial_equilibrium)
    state = {
        "gauge_pressure": {"option": "value", "value": 0.0},
        "backflow_dir_spec_method": fluent_outlet_backflow_direction_method(
            args.outlet_backflow_direction_method
        ),
        "radial_equ_pressure_distribution": use_radial_equilibrium,
    }
    if use_radial_equilibrium:
        state.update(
            {
                "axis_origin": vector_state(0.0, 0.0, 0.0),
                "axis_direction": vector_state(1.0, 0.0, 0.0),
            }
        )
    return state


def set_pressure_outlet_momentum_for_zones(session, zone_names, args, radial_equilibrium=False):
    bc = session.settings.setup.boundary_conditions
    out = {}
    for zone_name in zone_names:
        momentum = bc.pressure_outlet[zone_name].momentum
        momentum.set_state(pressure_outlet_momentum_state(args, radial_equilibrium=radial_equilibrium))
        out[zone_name] = momentum.get_state()
    return out


def set_pressure_outlet_turbulence_for_zones(session, zone_names, args):
    bc = session.settings.setup.boundary_conditions
    out = {}
    for zone_name in zone_names:
        turbulence = bc.pressure_outlet[zone_name].turbulence
        turbulence.set_state(
            {
                "turbulence_specification": "Intensity and Viscosity Ratio",
                "backflow_turbulent_intensity": args.outlet_backflow_turbulence_intensity,
                "backflow_turbulent_viscosity_ratio": args.outlet_backflow_turbulence_viscosity_ratio,
            }
        )
        out[zone_name] = turbulence.get_state()
    return out


def set_outlet_pressure(session, zones, args):
    return set_pressure_outlet_momentum_for_zones(
        session,
        [zones["outlet"]],
        args,
        radial_equilibrium=bool(args.outlet_radial_equilibrium),
    )[zones["outlet"]]


def set_farfield_pressure_outlet(session, zones, args):
    farfield_zones = zones.get("farfieldZones") or [zones["farfield"]]
    return {
        "momentum": set_pressure_outlet_momentum_for_zones(
            session,
            farfield_zones,
            args,
            radial_equilibrium=False,
        ),
        "turbulence": set_pressure_outlet_turbulence_for_zones(session, farfield_zones, args),
    }


def build_coefficients(args, force, moment):
    force_v = vector_or_none(force)
    moment_x = first_component_or_none(moment)
    if not force_v or moment_x is None:
        return None
    rho = args.rho
    diameter = args.diameter_m
    n_rev_s = args.omega_rad_s / (2.0 * math.pi)
    denom_t = rho * (n_rev_s**2) * (diameter**4)
    denom_q = rho * (n_rev_s**2) * (diameter**5)
    fx = force_v[0]
    mx = moment_x
    thrust_sign = expected_thrust_direction_sign(args.axial_flow_direction)
    thrust_along_expected = thrust_sign * fx
    kt = fx / denom_t if denom_t else None
    kq = mx / denom_q if denom_q else None
    expected_kt = thrust_along_expected / denom_t if denom_t else None
    eta = args.advance_ratio * kt / (2.0 * math.pi * kq) if kq else None
    return {
        "forceVectorN": force_v,
        "momentXNm": mx,
        "axialFlowDirection": args.axial_flow_direction,
        "expectedThrustDirectionSign": thrust_sign,
        "thrustAlongExpectedDirectionN": thrust_along_expected,
        "rawKTFromFx": kt,
        "rawKQFromMx": kq,
        "rawEta0": eta,
        "expectedDirectionKT": expected_kt,
        "absKTFromFx": abs(kt) if kt is not None else None,
        "absKQFromMx": abs(kq) if kq is not None else None,
        "absEta0": abs(args.advance_ratio * kt / (2.0 * math.pi * kq)) if kq else None,
    }


def safe_ratio(value, target):
    if value is None or not target:
        return None
    return value / target


def available_field_names(session, kind):
    try:
        if kind == "scalar":
            info = session.fields.field_info.get_scalar_fields_info()
        else:
            info = session.fields.field_info.get_vector_fields_info()
        if isinstance(info, dict):
            return sorted(str(name) for name in info.keys())
        return sorted(str(name) for name in info)
    except Exception:
        return []


def surface_data_value(surface_row, *names):
    attribute_map = {
        "centroid": "face_centroids",
        "face-normal": "face_normals",
        "vertices": "vertices",
        "faces": "connectivity",
    }
    for name in names:
        name_value = getattr(name, "value", name)
        attribute = attribute_map.get(str(name_value))
        if attribute and hasattr(surface_row, attribute):
            value = getattr(surface_row, attribute)
            if value is not None:
                return value
    if hasattr(surface_row, "items"):
        for name in names:
            if name in surface_row:
                return surface_row[name]
        wanted = {str(getattr(name, "value", name)) for name in names}
        for key, value in surface_row.items():
            key_value = getattr(key, "value", key)
            if str(key_value) in wanted or str(key) in wanted:
                return value
    raise KeyError(f"None of {names} found in surface data keys: {list(surface_row.keys())}")


def field_data_value(field_rows, surface):
    if surface in field_rows:
        return field_rows[surface]
    for key, value in field_rows.items():
        if str(key) == str(surface):
            return value
    if len(field_rows) == 1:
        return next(iter(field_rows.values()))
    raise KeyError(f"Surface {surface} not found in field data keys: {list(field_rows.keys())}")


def vector_error(candidate, target):
    if candidate is None or target is None:
        return None
    return math.sqrt(sum((float(a) - float(b)) ** 2 for a, b in zip(candidate, target)))


def scalar_stats(values, weights=None):
    try:
        import numpy as np
    except Exception:
        return None
    arr = np.asarray(values, dtype=float).reshape((-1,))
    mask = np.isfinite(arr)
    arr = arr[mask]
    if arr.size == 0:
        return {"count": 0}
    row = {
        "count": int(arr.size),
        "min": float(np.min(arr)),
        "max": float(np.max(arr)),
        "mean": float(np.mean(arr)),
        "std": float(np.std(arr)),
        "p01": float(np.percentile(arr, 1)),
        "p05": float(np.percentile(arr, 5)),
        "p50": float(np.percentile(arr, 50)),
        "p95": float(np.percentile(arr, 95)),
        "p99": float(np.percentile(arr, 99)),
    }
    if weights is not None:
        w = np.asarray(weights, dtype=float).reshape((-1,))
        if len(w) >= len(mask):
            w = w[: len(mask)][mask]
            finite_weight = np.isfinite(w)
            weight_sum = float(np.sum(w[finite_weight])) if finite_weight.any() else 0.0
            if len(w) == len(arr) and finite_weight.any() and weight_sum != 0.0:
                row["areaWeightedMean"] = float(np.average(arr[finite_weight], weights=w[finite_weight]))
                row["weightSum"] = weight_sum
    return row


def radial_bins(centroids, values, weights=None, moment_x_faces=None, bin_count=8):
    try:
        import numpy as np
    except Exception:
        return []
    xyz = np.asarray(centroids, dtype=float).reshape((-1, 3))
    vals = np.asarray(values, dtype=float).reshape((-1,))
    n = min(len(xyz), len(vals))
    xyz = xyz[:n]
    vals = vals[:n]
    if n == 0:
        return []
    r = np.sqrt(xyz[:, 1] ** 2 + xyz[:, 2] ** 2)
    finite = np.isfinite(r) & np.isfinite(vals)
    if not finite.any():
        return []
    xyz = xyz[finite]
    vals = vals[finite]
    r = r[finite]
    w = None
    if weights is not None:
        w_all = np.asarray(weights, dtype=float).reshape((-1,))[:n]
        if len(w_all) == n:
            w = w_all[finite]
    mx = None
    if moment_x_faces is not None:
        mx_all = np.asarray(moment_x_faces, dtype=float).reshape((-1,))[:n]
        if len(mx_all) == n:
            mx = mx_all[finite]
    r_min = float(np.min(r))
    r_max = float(np.max(r))
    if r_max <= r_min:
        edges = np.asarray([r_min, r_max + 1.0e-12], dtype=float)
    else:
        edges = np.linspace(r_min, r_max, bin_count + 1)
    rows = []
    for i in range(len(edges) - 1):
        lo = edges[i]
        hi = edges[i + 1]
        mask = (r >= lo) & ((r <= hi) if i == len(edges) - 2 else (r < hi))
        if not mask.any():
            continue
        row = {
            "rMinM": float(lo),
            "rMaxM": float(hi),
            "rMidM": float(0.5 * (lo + hi)),
            "count": int(mask.sum()),
            "value": scalar_stats(vals[mask], w[mask] if w is not None else None),
        }
        if mx is not None:
            row["momentXNm"] = float(np.sum(mx[mask]))
        rows.append(row)
    return rows


def scalar_diagnostic_field_groups(scalar_names):
    names = list(scalar_names)
    lowered = {name: name.lower() for name in names}

    def matching(*needles, limit=8):
        rows = []
        for name, low in lowered.items():
            if any(needle in low for needle in needles):
                rows.append(name)
        return rows[:limit]

    def exact_then_matching(exact, *needles, limit=8):
        rows = [name for name in exact if name in names]
        for name in matching(*needles, limit=limit):
            if name not in rows:
                rows.append(name)
        return rows[:limit]

    return {
        "pressure": exact_then_matching(
            ("pressure", "static-pressure", "absolute-pressure"),
            "press",
            limit=6,
        ),
        "yPlus": exact_then_matching(
            ("wall-yplus", "wall-y-plus", "y-plus", "yplus", "y-star"),
            "yplus",
            "y-plus",
            "y-star",
            "wall-y",
            limit=10,
        ),
        "wallShearScalar": matching("wall-shear", "shear", "skin-friction", "friction", "stress", limit=10),
        "wallDistance": matching("wall-distance", "wall distance", "wall_dist", "distance", limit=6),
        "velocity": exact_then_matching(
            ("velocity-magnitude", "relative-velocity-magnitude"),
            "velocity-magnitude",
            limit=6,
        ),
    }


def wall_speed_check_from_bins(field_row, omega_rad_s):
    bins = (((field_row or {}).get("combined") or {}).get("radialBins") or [])
    rows = []
    ratios = []
    for item in bins:
        r_mid = item.get("rMidM")
        stats = item.get("value") or {}
        observed = stats.get("areaWeightedMean")
        if observed is None:
            observed = stats.get("mean")
        expected = abs(omega_rad_s * r_mid) if r_mid is not None else None
        ratio = observed / expected if expected not in (None, 0) and observed is not None else None
        if ratio is not None:
            ratios.append(ratio)
        rows.append(
            {
                "rMinM": item.get("rMinM"),
                "rMaxM": item.get("rMaxM"),
                "rMidM": r_mid,
                "expectedOmegaRMps": expected,
                "observedMps": observed,
                "observedOverExpected": ratio,
            }
        )
    return {
        "radialBins": rows,
        "meanObservedOverExpected": sum(ratios) / len(ratios) if ratios else None,
        "minObservedOverExpected": min(ratios) if ratios else None,
        "maxObservedOverExpected": max(ratios) if ratios else None,
    }


def compute_wall_shear_cylindrical_components(prop_walls, geometry, field_values):
    try:
        import numpy as np
    except Exception:
        return None
    needed = ("x-wall-shear", "y-wall-shear", "z-wall-shear")
    if any(name not in field_values for name in needed):
        return None

    component_rows = {
        "axial": {"values": [], "weights": [], "centroids": [], "momentX": []},
        "radial": {"values": [], "weights": [], "centroids": [], "momentX": []},
        "tangential": {"values": [], "weights": [], "centroids": [], "momentX": []},
        "tangentialAbs": {"values": [], "weights": [], "centroids": [], "momentX": []},
    }
    zone_rows = {}
    total_tangential_moment = 0.0

    for zone in prop_walls:
        centroids = geometry[zone]["centroids"]
        weights = geometry[zone]["areas"]
        tx = np.asarray(field_values["x-wall-shear"][zone], dtype=float).reshape((-1,))
        ty = np.asarray(field_values["y-wall-shear"][zone], dtype=float).reshape((-1,))
        tz = np.asarray(field_values["z-wall-shear"][zone], dtype=float).reshape((-1,))
        n = min(len(centroids), len(weights), len(tx), len(ty), len(tz))
        centroids = centroids[:n]
        weights = weights[:n]
        tx = tx[:n]
        ty = ty[:n]
        tz = tz[:n]
        y = centroids[:, 1]
        z = centroids[:, 2]
        r = np.sqrt(y**2 + z**2)
        r_safe = np.where(r > 1.0e-12, r, 1.0)
        tau_radial = ty * y / r_safe + tz * z / r_safe
        tau_theta = -ty * z / r_safe + tz * y / r_safe
        tau_theta_abs = np.abs(tau_theta)
        moment_x_faces = tau_theta * r * weights
        total_tangential_moment += float(np.sum(moment_x_faces))

        zone_rows[zone] = {
            "axial": {
                "stats": scalar_stats(tx, weights),
                "radialBins": radial_bins(centroids, tx, weights),
            },
            "radial": {
                "stats": scalar_stats(tau_radial, weights),
                "radialBins": radial_bins(centroids, tau_radial, weights),
            },
            "tangential": {
                "stats": scalar_stats(tau_theta, weights),
                "radialBins": radial_bins(centroids, tau_theta, weights, moment_x_faces),
                "momentXNm": float(np.sum(moment_x_faces)),
            },
            "tangentialAbs": {
                "stats": scalar_stats(tau_theta_abs, weights),
                "radialBins": radial_bins(centroids, tau_theta_abs, weights),
            },
        }

        for name, values, moment_faces in (
            ("axial", tx, np.zeros_like(tx)),
            ("radial", tau_radial, np.zeros_like(tau_radial)),
            ("tangential", tau_theta, moment_x_faces),
            ("tangentialAbs", tau_theta_abs, np.zeros_like(tau_theta_abs)),
        ):
            component_rows[name]["values"].append(values)
            component_rows[name]["weights"].append(weights)
            component_rows[name]["centroids"].append(centroids)
            component_rows[name]["momentX"].append(moment_faces)

    combined = {}
    for name, row in component_rows.items():
        values = np.concatenate(row["values"]) if row["values"] else np.asarray([])
        weights = np.concatenate(row["weights"]) if row["weights"] else None
        centroids = np.vstack(row["centroids"]) if row["centroids"] else np.asarray([]).reshape((0, 3))
        moment_x = np.concatenate(row["momentX"]) if row["momentX"] else None
        combined[name] = {
            "stats": scalar_stats(values, weights),
            "radialBins": radial_bins(centroids, values, weights, moment_x),
        }
        if name == "tangential" and moment_x is not None:
            combined[name]["momentXNm"] = float(np.sum(moment_x))

    return {
        "definition": "Shaft axis is +X; tangential shear uses e_theta = (0, -z/r, y/r).",
        "combined": combined,
        "zones": zone_rows,
        "tangentialShearMomentXNm": total_tangential_moment,
    }


def compute_wall_field_diagnostics(session, summary, zones):
    try:
        import numpy as np
        from ansys.fluent.core.field_data_interfaces import (
            ScalarFieldDataRequest,
            SurfaceDataType,
            SurfaceFieldDataRequest,
        )
    except Exception as exc:
        summary["warnings"].append({"step": "wall_field_diagnostics_imports", "error": repr(exc)})
        return None

    prop_walls = zones["propWalls"]
    scalar_names = available_field_names(session, "scalar")
    groups = scalar_diagnostic_field_groups(scalar_names)
    result = {
        "availableScalarFieldsYPlusLike": [
            name
            for name in scalar_names
            if any(token in name.lower() for token in ("yplus", "y-plus", "y-star", "wall-y"))
        ][:80],
        "availableScalarFieldsShearLike": [
            name
            for name in scalar_names
            if any(token in name.lower() for token in ("shear", "friction", "stress"))
        ][:80],
        "availableScalarFieldsDistanceLike": [
            name for name in scalar_names if "distance" in name.lower()
        ][:80],
        "candidateGroups": groups,
        "fields": {},
        "wallSpeedCheck": {},
        "wallShearCylindrical": None,
        "fieldErrors": [],
    }
    surface_rows = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=prop_walls,
        )
    )
    geometry = {}
    for zone in prop_walls:
        srow = field_data_value(surface_rows, zone)
        centroids = np.asarray(surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"), dtype=float).reshape((-1, 3))
        normals = np.asarray(surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"), dtype=float).reshape((-1, 3))
        face_count = min(len(centroids), len(normals))
        centroids = centroids[:face_count]
        normals = normals[:face_count]
        geometry[zone] = {"centroids": centroids, "areas": np.linalg.norm(normals, axis=1)}

    selected_fields = []
    for category, fields in groups.items():
        for field in fields:
            if field not in selected_fields:
                selected_fields.append(field)

    field_values = {}
    for field in selected_fields:
        try:
            rows = session.fields.field_data.get_field_data(
                ScalarFieldDataRequest(
                    field_name=field,
                    surfaces=prop_walls,
                    node_value=False,
                    boundary_value=True,
                )
            )
            zones_result = {}
            combined_values = []
            combined_weights = []
            combined_centroids = []
            field_values[field] = {}
            for zone in prop_walls:
                values = np.asarray(field_data_value(rows, zone), dtype=float).reshape((-1,))
                centroids = geometry[zone]["centroids"]
                weights = geometry[zone]["areas"]
                n = min(len(values), len(centroids), len(weights))
                values = values[:n]
                centroids = centroids[:n]
                weights = weights[:n]
                field_values[field][zone] = values
                zones_result[zone] = {
                    "stats": scalar_stats(values, weights),
                    "radialBins": radial_bins(centroids, values, weights),
                }
                combined_values.append(values)
                combined_weights.append(weights)
                combined_centroids.append(centroids)
            values_all = np.concatenate(combined_values) if combined_values else np.asarray([])
            weights_all = np.concatenate(combined_weights) if combined_weights else None
            centroids_all = np.vstack(combined_centroids) if combined_centroids else np.asarray([]).reshape((0, 3))
            result["fields"][field] = {
                "categories": [category for category, fields in groups.items() if field in fields],
                "combined": {
                    "stats": scalar_stats(values_all, weights_all),
                    "radialBins": radial_bins(centroids_all, values_all, weights_all),
                },
                "zones": zones_result,
            }
        except Exception as exc:
            result["fieldErrors"].append({"field": field, "error": repr(exc)})
    for field in ("velocity-magnitude", "rel-velocity-magnitude"):
        if field in result["fields"]:
            result["wallSpeedCheck"][field] = wall_speed_check_from_bins(result["fields"][field], summary.get("omegaRadS", 0.0))
    result["wallShearCylindrical"] = compute_wall_shear_cylindrical_components(prop_walls, geometry, field_values)
    return result


def compute_paired_wall_pressure_loading(prop_walls, zone_rows, normal_sign):
    try:
        import numpy as np
    except Exception:
        return None
    if len(prop_walls) != 2:
        return {
            "available": False,
            "reason": f"Expected exactly two prop wall sides; found {len(prop_walls)}.",
        }

    zone_a, zone_b = prop_walls
    row_a = zone_rows[zone_a]
    row_b = zone_rows[zone_b]
    cent_a = row_a["_centroids"]
    cent_b = row_b["_centroids"]
    norm_a = row_a["_normals"]
    norm_b = row_b["_normals"]
    pres_a = row_a["_pressures"]
    pres_b = row_b["_pressures"]
    area_a = row_a["_normalArea"]
    area_b = row_b["_normalArea"]
    n = min(len(cent_a), len(cent_b), len(norm_a), len(norm_b), len(pres_a), len(pres_b), len(area_a), len(area_b))
    cent_a = cent_a[:n]
    cent_b = cent_b[:n]
    norm_a = norm_a[:n]
    norm_b = norm_b[:n]
    pres_a = pres_a[:n]
    pres_b = pres_b[:n]
    area_a = area_a[:n]
    area_b = area_b[:n]
    if n == 0:
        return {"available": False, "reason": "No paired faces were available."}

    def sorted_indices(centroids):
        return np.lexsort((centroids[:, 2], centroids[:, 1], centroids[:, 0]))

    candidates = [
        ("direct_index_order", np.arange(n), np.arange(n)),
        ("sorted_centroid_xyz", sorted_indices(cent_a), sorted_indices(cent_b)),
    ]
    best_candidate = None
    candidate_scores = []
    for method, idx_a, idx_b in candidates:
        distances = np.linalg.norm(cent_a[idx_a] - cent_b[idx_b], axis=1)
        score = (float(np.percentile(distances, 95)), float(np.mean(distances)), float(np.max(distances)))
        candidate_scores.append({"method": method, "p95M": score[0], "meanM": score[1], "maxM": score[2]})
        if best_candidate is None or score < best_candidate["score"]:
            best_candidate = {"method": method, "idxA": idx_a, "idxB": idx_b, "score": score}
    idx_a = best_candidate["idxA"]
    idx_b = best_candidate["idxB"]
    cent_a = cent_a[idx_a]
    norm_a = norm_a[idx_a]
    pres_a = pres_a[idx_a]
    area_a = area_a[idx_a]
    cent_b = cent_b[idx_b]
    norm_b = norm_b[idx_b]
    pres_b = pres_b[idx_b]
    area_b = area_b[idx_b]

    pair_centroids = 0.5 * (cent_a + cent_b)
    pair_area = 0.5 * (area_a + area_b)
    centroid_delta = np.linalg.norm(cent_a - cent_b, axis=1)
    norm_dot = np.sum(norm_a * norm_b, axis=1) / np.maximum(area_a * area_b, 1.0e-30)
    match_tolerance_m = 1.0e-5
    matched = centroid_delta <= match_tolerance_m
    matched_fraction = float(np.average(matched.astype(float), weights=pair_area)) if float(np.sum(pair_area)) else float(np.mean(matched))
    analysis_mask = matched if matched_fraction >= 0.90 else np.ones_like(matched, dtype=bool)
    all_centroid_delta = centroid_delta
    pair_centroids = pair_centroids[analysis_mask]
    pair_area = pair_area[analysis_mask]
    centroid_delta = centroid_delta[analysis_mask]
    norm_dot = norm_dot[analysis_mask]
    cent_a = cent_a[analysis_mask]
    norm_a = norm_a[analysis_mask]
    pres_a = pres_a[analysis_mask]
    area_a = area_a[analysis_mask]
    cent_b = cent_b[analysis_mask]
    norm_b = norm_b[analysis_mask]
    pres_b = pres_b[analysis_mask]
    area_b = area_b[analysis_mask]

    delta_ab = pres_a - pres_b
    high_pressure = np.maximum(pres_a, pres_b)
    low_pressure = np.minimum(pres_a, pres_b)
    high_minus_low = high_pressure - low_pressure
    a_is_high = pres_a >= pres_b

    paired_pressure_force = normal_sign * (pres_a[:, None] * norm_a + pres_b[:, None] * norm_b)
    paired_pressure_moment = np.cross(pair_centroids, paired_pressure_force)

    differential_force_a_normal = normal_sign * (delta_ab[:, None] * norm_a)
    differential_moment_a_normal = np.cross(pair_centroids, differential_force_a_normal)

    return {
        "available": True,
        "zoneA": zone_a,
        "zoneB": zone_b,
        "facePairCount": int(n),
        "pairingMethod": best_candidate["method"],
        "pairingCandidateScores": candidate_scores,
        "analysisCentroidToleranceM": match_tolerance_m,
        "matchedFacePairCount": int(np.sum(analysis_mask)),
        "matchedAreaWeightedFraction": matched_fraction,
        "analysisUsesMatchedPairsOnly": bool(matched_fraction >= 0.90),
        "centroidSeparationAllPairsM": scalar_stats(all_centroid_delta, 0.5 * (row_a["_normalArea"][:n][best_candidate["idxA"]] + row_b["_normalArea"][:n][best_candidate["idxB"]])),
        "centroidSeparationM": scalar_stats(centroid_delta, pair_area),
        "normalDot": scalar_stats(norm_dot, pair_area),
        "pressureDeltaABPa": {
            "definition": "zoneA pressure minus zoneB pressure",
            "stats": scalar_stats(delta_ab, pair_area),
            "radialBins": radial_bins(pair_centroids, delta_ab, pair_area, paired_pressure_moment[:, 0]),
        },
        "pressureDifferenceHighMinusLowPa": {
            "stats": scalar_stats(high_minus_low, pair_area),
            "radialBins": radial_bins(pair_centroids, high_minus_low, pair_area),
        },
        "pressureSideFractionZoneA": float(np.average(a_is_high.astype(float), weights=pair_area)) if float(np.sum(pair_area)) else None,
        "highPressureStatsPa": scalar_stats(high_pressure, pair_area),
        "lowPressureStatsPa": scalar_stats(low_pressure, pair_area),
        "pairedPressureForceN": [float(x) for x in np.sum(paired_pressure_force, axis=0)],
        "pairedPressureMomentNm": [float(x) for x in np.sum(paired_pressure_moment, axis=0)],
        "differentialUsingZoneANormalForceN": [float(x) for x in np.sum(differential_force_a_normal, axis=0)],
        "differentialUsingZoneANormalMomentNm": [float(x) for x in np.sum(differential_moment_a_normal, axis=0)],
    }


def compute_tangential_normal_side_pressure_audit(prop_walls, zone_rows, normal_sign, diameter_m):
    try:
        import numpy as np
    except Exception:
        return None

    radius_m = 0.5 * float(diameter_m)
    bands = (
        ("blade_50_to_80R", 0.50, 0.80),
        ("blade_80_to_90R", 0.80, 0.90),
        ("blade_50_to_90R", 0.50, 0.90),
    )
    thresholds = (0.0, 0.1, 0.25, 0.5)
    centroids_all = []
    normals_all = []
    pressures_all = []
    areas_all = []
    zones_all = []
    for zone in prop_walls:
        row = zone_rows[zone]
        n = min(
            len(row["_centroids"]),
            len(row["_normals"]),
            len(row["_pressures"]),
            len(row["_normalArea"]),
        )
        if n <= 0:
            continue
        centroids_all.append(row["_centroids"][:n])
        normals_all.append(row["_normals"][:n])
        pressures_all.append(row["_pressures"][:n])
        areas_all.append(row["_normalArea"][:n])
        zones_all.extend([zone] * n)
    if not centroids_all:
        return {"available": False, "reason": "No wall-face field data was available."}

    centroids = np.vstack(centroids_all)
    normals = np.vstack(normals_all)
    pressures = np.concatenate(pressures_all)
    areas = np.concatenate(areas_all)
    zones_array = np.asarray(zones_all, dtype=object)
    n = min(len(centroids), len(normals), len(pressures), len(areas), len(zones_array))
    centroids = centroids[:n]
    normals = normals[:n]
    pressures = pressures[:n]
    areas = areas[:n]
    zones_array = zones_array[:n]
    y = centroids[:, 1]
    z = centroids[:, 2]
    r = np.sqrt(y**2 + z**2)
    r_safe = np.where(r > 1.0e-12, r, 1.0)
    e_theta = np.column_stack((np.zeros_like(r), -z / r_safe, y / r_safe))
    normal_area_safe = np.where(areas > 1.0e-30, areas, 1.0)
    normal_unit = normals / normal_area_safe[:, None]
    normal_theta = np.sum(normal_unit * e_theta, axis=1)
    pressure_force = normal_sign * pressures[:, None] * normals
    pressure_moment_x = np.cross(centroids, pressure_force)[:, 0]

    rows = []
    zone_rows_out = []
    for band_label, r_min_over_r, r_max_over_r in bands:
        band_mask = (r >= r_min_over_r * radius_m) & (r <= r_max_over_r * radius_m)
        band_area = float(np.sum(areas[band_mask]))
        if not band_mask.any() or band_area <= 0.0:
            continue
        for threshold in thresholds:
            side_mask = band_mask & (np.abs(normal_theta) >= threshold)
            side_area = float(np.sum(areas[side_mask]))
            if not side_mask.any() or side_area <= 0.0:
                rows.append(
                    {
                        "label": band_label,
                        "rMinOverR": r_min_over_r,
                        "rMaxOverR": r_max_over_r,
                        "normalThetaAbsThreshold": threshold,
                        "available": False,
                        "reason": "No faces passed the tangential-normal threshold.",
                    }
                )
                continue
            positive = side_mask & (normal_theta >= threshold)
            negative = side_mask & (normal_theta <= -threshold)

            def group_stats(mask):
                group_area = float(np.sum(areas[mask]))
                if group_area <= 0.0:
                    return {
                        "faceCount": int(np.sum(mask)),
                        "areaM2": group_area,
                        "pressureAreaWeightedMeanPa": None,
                        "pressureMomentXNm": 0.0,
                        "normalThetaAreaWeightedMean": None,
                    }
                return {
                    "faceCount": int(np.sum(mask)),
                    "areaM2": group_area,
                    "pressureAreaWeightedMeanPa": float(np.average(pressures[mask], weights=areas[mask])),
                    "pressureMomentXNm": float(np.sum(pressure_moment_x[mask])),
                    "normalThetaAreaWeightedMean": float(np.average(normal_theta[mask], weights=areas[mask])),
                }

            pos_stats = group_stats(positive)
            neg_stats = group_stats(negative)
            pos_p = pos_stats["pressureAreaWeightedMeanPa"]
            neg_p = neg_stats["pressureAreaWeightedMeanPa"]
            if pos_p is None or neg_p is None:
                high_label = None
                low_label = None
                high_minus_low = None
            elif pos_p >= neg_p:
                high_label = "positive_nTheta"
                low_label = "negative_nTheta"
                high_minus_low = pos_p - neg_p
            else:
                high_label = "negative_nTheta"
                low_label = "positive_nTheta"
                high_minus_low = neg_p - pos_p

            rows.append(
                {
                    "label": band_label,
                    "rMinOverR": r_min_over_r,
                    "rMaxOverR": r_max_over_r,
                    "normalThetaAbsThreshold": threshold,
                    "available": True,
                    "faceCount": int(np.sum(side_mask)),
                    "totalBandFaceCount": int(np.sum(band_mask)),
                    "classifiedAreaM2": side_area,
                    "totalBandAreaM2": band_area,
                    "classifiedAreaFraction": side_area / band_area if band_area else None,
                    "positiveNThetaFaceCount": pos_stats["faceCount"],
                    "positiveNThetaAreaM2": pos_stats["areaM2"],
                    "positiveNThetaPressureAreaWeightedMeanPa": pos_stats["pressureAreaWeightedMeanPa"],
                    "positiveNThetaPressureMomentXNm": pos_stats["pressureMomentXNm"],
                    "positiveNThetaMean": pos_stats["normalThetaAreaWeightedMean"],
                    "negativeNThetaFaceCount": neg_stats["faceCount"],
                    "negativeNThetaAreaM2": neg_stats["areaM2"],
                    "negativeNThetaPressureAreaWeightedMeanPa": neg_stats["pressureAreaWeightedMeanPa"],
                    "negativeNThetaPressureMomentXNm": neg_stats["pressureMomentXNm"],
                    "negativeNThetaMean": neg_stats["normalThetaAreaWeightedMean"],
                    "highPressureSide": high_label,
                    "lowPressureSide": low_label,
                    "highMinusLowPressureAreaWeightedMeanPa": high_minus_low,
                    "classifiedPressureMomentXNm": float(np.sum(pressure_moment_x[side_mask])),
                    "totalBandPressureMomentXNm": float(np.sum(pressure_moment_x[band_mask])),
                    "normalThetaAreaWeightedMean": float(np.average(normal_theta[side_mask], weights=areas[side_mask])),
                    "normalThetaStats": scalar_stats(normal_theta[side_mask], areas[side_mask]),
                    "pressureStatsPa": scalar_stats(pressures[side_mask], areas[side_mask]),
                }
            )

        for zone in sorted(set(zones_array[band_mask])):
            zmask = band_mask & (zones_array == zone)
            zone_area = float(np.sum(areas[zmask]))
            if zone_area <= 0.0:
                continue
            zone_rows_out.append(
                {
                    "label": band_label,
                    "zone": zone,
                    "faceCount": int(np.sum(zmask)),
                    "areaM2": zone_area,
                    "areaFractionOfBand": zone_area / band_area if band_area else None,
                    "pressureAreaWeightedMeanPa": float(np.average(pressures[zmask], weights=areas[zmask])),
                    "pressureMomentXNm": float(np.sum(pressure_moment_x[zmask])),
                    "normalThetaAreaWeightedMean": float(np.average(normal_theta[zmask], weights=areas[zmask])),
                    "normalThetaAbsAreaWeightedMean": float(np.average(np.abs(normal_theta[zmask]), weights=areas[zmask])),
                }
            )

    preferred = None
    for candidate in rows:
        if (
            candidate.get("label") == "blade_50_to_90R"
            and candidate.get("normalThetaAbsThreshold") == 0.1
            and candidate.get("available")
            and (candidate.get("classifiedAreaFraction") or 0.0) >= 0.80
        ):
            preferred = candidate
            break
    if preferred is None:
        preferred_candidates = [
            row
            for row in rows
            if row.get("label") == "blade_50_to_90R" and row.get("available")
        ]
        if preferred_candidates:
            preferred = max(preferred_candidates, key=lambda row: row.get("classifiedAreaFraction") or 0.0)

    return {
        "available": True,
        "definition": (
            "Faces are grouped by tangential component of the area-normal unit vector around the +X shaft axis; "
            "positive nTheta uses e_theta=(0,-z/r,y/r). This is a side-resolved diagnostic when source side labels "
            "are not preserved in Fluent wall names."
        ),
        "radiusM": radius_m,
        "bands": rows,
        "zoneBreakdown": zone_rows_out,
        "preferredBand": preferred,
    }


def velocity_vector_from_fields(session, surfaces, scalar_names, vector_names):
    try:
        import numpy as np
        from ansys.fluent.core.field_data_interfaces import (
            ScalarFieldDataRequest,
            VectorFieldDataRequest,
        )
    except Exception as exc:
        return None, {"available": False, "reason": repr(exc)}

    lower_vector = {name.lower(): name for name in vector_names}
    vector_candidates = []
    for exact in ("velocity", "absolute-velocity", "velocity-vector"):
        if exact in lower_vector:
            vector_candidates.append(lower_vector[exact])
    vector_candidates.extend(
        name
        for name in vector_names
        if "vel" in name.lower()
        and name not in vector_candidates
        and "relative" not in name.lower()
        and "magnitude" not in name.lower()
    )
    errors = []
    for name in vector_candidates:
        try:
            rows = session.fields.field_data.get_field_data(
                VectorFieldDataRequest(field_name=name, surfaces=surfaces)
            )
            values = {
                surface: np.asarray(field_data_value(rows, surface), dtype=float).reshape((-1, 3))
                for surface in surfaces
            }
            return values, {"available": True, "source": "vector", "field": name}
        except Exception as exc:
            errors.append({"field": name, "error": repr(exc)})

    lower_scalar = {name.lower(): name for name in scalar_names}
    component_sets = (
        ("x-velocity", "y-velocity", "z-velocity"),
        ("x velocity", "y velocity", "z velocity"),
        ("velocity-x", "velocity-y", "velocity-z"),
        ("x-vel", "y-vel", "z-vel"),
    )
    for component_names in component_sets:
        if not all(name in lower_scalar for name in component_names):
            continue
        try:
            component_rows = []
            for component in component_names:
                component_rows.append(
                    session.fields.field_data.get_field_data(
                        ScalarFieldDataRequest(
                            field_name=lower_scalar[component],
                            surfaces=surfaces,
                            node_value=False,
                            boundary_value=True,
                        )
                    )
                )
            values = {}
            for surface in surfaces:
                components = [
                    np.asarray(field_data_value(rows, surface), dtype=float).reshape((-1,))
                    for rows in component_rows
                ]
                n = min(len(item) for item in components)
                values[surface] = np.column_stack([item[:n] for item in components])
            return values, {
                "available": True,
                "source": "scalar_components",
                "fields": [lower_scalar[name] for name in component_names],
            }
        except Exception as exc:
            errors.append({"fields": list(component_names), "error": repr(exc)})

    return None, {
        "available": False,
        "reason": "No usable velocity vector or scalar component fields were available.",
        "vectorCandidates": vector_candidates,
        "errors": errors,
    }


def pressure_scalar_from_fields(session, surfaces, scalar_names):
    try:
        import numpy as np
        from ansys.fluent.core.field_data_interfaces import ScalarFieldDataRequest
    except Exception as exc:
        return None, {"available": False, "reason": repr(exc)}

    lower_scalar = {name.lower(): name for name in scalar_names}
    candidates = []
    for exact in ("pressure", "static-pressure", "gauge-pressure", "absolute-pressure"):
        if exact in lower_scalar:
            candidates.append(lower_scalar[exact])
    candidates.extend(
        name
        for name in scalar_names
        if "pressure" in name.lower()
        and "total" not in name.lower()
        and "dynamic" not in name.lower()
        and name not in candidates
    )
    errors = []
    for name in candidates:
        try:
            rows = session.fields.field_data.get_field_data(
                ScalarFieldDataRequest(
                    field_name=name,
                    surfaces=surfaces,
                    node_value=False,
                    boundary_value=True,
                )
            )
            values = {
                surface: np.asarray(field_data_value(rows, surface), dtype=float).reshape((-1,))
                for surface in surfaces
            }
            return values, {"available": True, "field": name}
        except Exception as exc:
            errors.append({"field": name, "error": repr(exc)})
    return None, {
        "available": False,
        "reason": "No usable pressure scalar field was available.",
        "pressureCandidates": candidates,
        "errors": errors,
    }


def compute_velocity_triangle_audit(session, summary, zones):
    try:
        import numpy as np
        from ansys.fluent.core.field_data_interfaces import (
            SurfaceDataType,
            SurfaceFieldDataRequest,
        )
    except Exception as exc:
        return {"available": False, "reason": repr(exc)}

    passage_sampling_surfaces = ensure_passage_sampling_planes(session, summary)
    available_surfaces = set(get_surfaces(session))
    groups = {
        "prop_walls_no_slip_reference": surface_group_from_zone_keys(
            zones, available_surfaces, "propWalls"
        ),
        "rotating_interface": surface_group_from_zone_keys(
            zones, available_surfaces, "rotatingInterfaceZones", "rotatingInterface"
        ),
        "stationary_interface": surface_group_from_zone_keys(
            zones, available_surfaces, "stationaryInterfaceZones", "stationaryInterface"
        ),
        "passage_yz_planes": [
            surface for surface in passage_sampling_surfaces if surface in available_surfaces
        ],
    }
    surfaces = []
    for group_surfaces in groups.values():
        for surface in group_surfaces:
            if surface not in surfaces:
                surfaces.append(surface)
    if not surfaces:
        return {"available": False, "reason": "No sampling surfaces were available."}

    scalar_names = available_field_names(session, "scalar")
    vector_names = available_field_names(session, "vector")
    velocity_vectors, velocity_source = velocity_vector_from_fields(
        session,
        surfaces,
        scalar_names,
        vector_names,
    )
    if not velocity_vectors:
        return {
            "available": False,
            "reason": "No velocity vector data could be queried.",
            "velocitySource": velocity_source,
            "availableScalarFieldsVelocityLike": [
                name for name in scalar_names if "vel" in name.lower()
            ][:60],
            "availableVectorFieldsVelocityLike": [
                name for name in vector_names if "vel" in name.lower()
            ][:60],
        }

    surface_rows = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=surfaces,
        )
    )

    geometry = {}
    for surface in surfaces:
        srow = field_data_value(surface_rows, surface)
        centroids = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"),
            dtype=float,
        ).reshape((-1, 3))
        normals = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"),
            dtype=float,
        ).reshape((-1, 3))
        values = np.asarray(velocity_vectors[surface], dtype=float).reshape((-1, 3))
        n = min(len(centroids), len(normals), len(values))
        if n <= 0:
            continue
        geometry[surface] = {
            "centroids": centroids[:n],
            "areas": np.linalg.norm(normals[:n], axis=1),
            "velocity": values[:n],
        }
    radius_m = 0.5 * float(summary.get("diameterM", 1.0))
    omega = float(summary.get("omegaRadS", 0.0))
    bands = (
        ("blade_50_to_80R", 0.50, 0.80),
        ("blade_80_to_90R", 0.80, 0.90),
        ("blade_50_to_90R", 0.50, 0.90),
    )
    rows = []
    surface_rows_out = []

    def weighted_mean(values, weights):
        values = np.asarray(values, dtype=float).reshape((-1,))
        weights = np.asarray(weights, dtype=float).reshape((-1,))
        mask = np.isfinite(values) & np.isfinite(weights)
        if not mask.any() or float(np.sum(weights[mask])) == 0.0:
            return None
        return float(np.average(values[mask], weights=weights[mask]))

    for group, group_surfaces in groups.items():
        group_centroids = []
        group_areas = []
        group_velocity = []
        for surface in group_surfaces:
            item = geometry.get(surface)
            if not item:
                continue
            group_centroids.append(item["centroids"])
            group_areas.append(item["areas"])
            group_velocity.append(item["velocity"])
        if not group_centroids:
            continue
        centroids = np.vstack(group_centroids)
        areas = np.concatenate(group_areas)
        velocity = np.vstack(group_velocity)
        y = centroids[:, 1]
        z = centroids[:, 2]
        r = np.sqrt(y**2 + z**2)
        r_safe = np.where(r > 1.0e-12, r, 1.0)
        e_theta = np.column_stack((np.zeros_like(r), -z / r_safe, y / r_safe))
        axial = velocity[:, 0]
        tangential = np.sum(velocity * e_theta, axis=1)
        omega_r = omega * r
        relative_tangential = tangential - omega_r
        absolute_speed = np.linalg.norm(velocity, axis=1)
        relative_speed = np.sqrt(axial**2 + relative_tangential**2)
        beta_relative_deg = np.degrees(np.arctan2(np.abs(axial), np.abs(relative_tangential)))

        for band_label, r_min_over_r, r_max_over_r in bands:
            mask = (r >= r_min_over_r * radius_m) & (r <= r_max_over_r * radius_m)
            if not mask.any():
                continue
            weights = areas[mask]
            area = float(np.sum(weights))
            rows.append(
                {
                    "sampleGroup": group,
                    "label": band_label,
                    "rMinOverR": r_min_over_r,
                    "rMaxOverR": r_max_over_r,
                    "faceCount": int(np.sum(mask)),
                    "surfaceCount": len(group_surfaces),
                    "areaM2": area,
                    "radiusAreaWeightedM": weighted_mean(r[mask], weights),
                    "axialVelocityAreaWeightedMps": weighted_mean(axial[mask], weights),
                    "tangentialVelocityAreaWeightedMps": weighted_mean(tangential[mask], weights),
                    "omegaRAreaWeightedMps": weighted_mean(omega_r[mask], weights),
                    "relativeTangentialVelocityAreaWeightedMps": weighted_mean(relative_tangential[mask], weights),
                    "absoluteSpeedAreaWeightedMps": weighted_mean(absolute_speed[mask], weights),
                    "relativeSpeedAreaWeightedMps": weighted_mean(relative_speed[mask], weights),
                    "relativeFlowAngleBetaDeg": weighted_mean(beta_relative_deg[mask], weights),
                    "axialVelocityP05Mps": float(np.percentile(axial[mask], 5)),
                    "axialVelocityP95Mps": float(np.percentile(axial[mask], 95)),
                    "relativeTangentialP05Mps": float(np.percentile(relative_tangential[mask], 5)),
                    "relativeTangentialP95Mps": float(np.percentile(relative_tangential[mask], 95)),
                    "tangentialOverOmegaR": safe_ratio(
                        weighted_mean(tangential[mask], weights),
                        weighted_mean(omega_r[mask], weights),
                    ),
                    "relativeTangentialOverOmegaR": safe_ratio(
                        weighted_mean(relative_tangential[mask], weights),
                        weighted_mean(omega_r[mask], weights),
                    ),
                    "axialPositiveAreaFraction": float(
                        np.average((axial[mask] > 0.0).astype(float), weights=weights)
                    )
                    if area
                    else None,
                }
            )

        for surface in group_surfaces:
            item = geometry.get(surface)
            if not item:
                continue
            cent = item["centroids"]
            area_s = item["areas"]
            vel_s = item["velocity"]
            y_s = cent[:, 1]
            z_s = cent[:, 2]
            r_s = np.sqrt(y_s**2 + z_s**2)
            r_safe_s = np.where(r_s > 1.0e-12, r_s, 1.0)
            e_theta_s = np.column_stack((np.zeros_like(r_s), -z_s / r_safe_s, y_s / r_safe_s))
            axial_s = vel_s[:, 0]
            tangential_s = np.sum(vel_s * e_theta_s, axis=1)
            relative_tangential_s = tangential_s - omega * r_s
            for band_label, r_min_over_r, r_max_over_r in bands:
                mask = (r_s >= r_min_over_r * radius_m) & (r_s <= r_max_over_r * radius_m)
                if not mask.any():
                    continue
                weights = area_s[mask]
                surface_rows_out.append(
                    {
                        "sampleGroup": group,
                        "surface": surface,
                        "label": band_label,
                        "faceCount": int(np.sum(mask)),
                        "areaM2": float(np.sum(weights)),
                        "radiusAreaWeightedM": weighted_mean(r_s[mask], weights),
                        "axialVelocityAreaWeightedMps": weighted_mean(axial_s[mask], weights),
                        "tangentialVelocityAreaWeightedMps": weighted_mean(tangential_s[mask], weights),
                        "relativeTangentialVelocityAreaWeightedMps": weighted_mean(relative_tangential_s[mask], weights),
                    }
                )

    preferred = None
    for group_name in ("passage_yz_planes", "rotating_interface", "stationary_interface"):
        for row in rows:
            if row.get("sampleGroup") == group_name and row.get("label") == "blade_50_to_90R":
                preferred = row
                break
        if preferred is not None:
            break
    if preferred is None:
        for row in rows:
            if row.get("label") == "blade_50_to_90R":
                preferred = row
                break
    return {
        "available": True,
        "definition": (
            "Velocity vectors are decomposed in cylindrical coordinates around the +X shaft axis. "
            "Relative tangential velocity is absolute tangential velocity minus omega*r; beta is atan(|Vx|/|Vtheta_rel|)."
        ),
        "velocitySource": velocity_source,
        "availableScalarFieldsVelocityLike": [
            name for name in scalar_names if "vel" in name.lower()
        ][:60],
        "availableVectorFieldsVelocityLike": [
            name for name in vector_names if "vel" in name.lower()
        ][:60],
        "sampleGroups": groups,
        "bands": rows,
        "surfaceBreakdown": surface_rows_out,
        "preferredBand": preferred,
    }


def compute_passage_field_sample_audit(session, summary, zones):
    try:
        import numpy as np
        from ansys.fluent.core.field_data_interfaces import (
            SurfaceDataType,
            SurfaceFieldDataRequest,
        )
    except Exception as exc:
        return {"available": False, "reason": repr(exc)}

    passage_sampling_surfaces = ensure_passage_sampling_planes(session, summary)
    available_surfaces = set(get_surfaces(session))
    groups = {
        "prop_walls_no_slip_reference": surface_group_from_zone_keys(
            zones, available_surfaces, "propWalls"
        ),
        "rotating_interface": surface_group_from_zone_keys(
            zones, available_surfaces, "rotatingInterfaceZones", "rotatingInterface"
        ),
        "stationary_interface": surface_group_from_zone_keys(
            zones, available_surfaces, "stationaryInterfaceZones", "stationaryInterface"
        ),
        "passage_yz_planes": [
            surface for surface in passage_sampling_surfaces if surface in available_surfaces
        ],
    }
    surfaces = []
    for group_surfaces in groups.values():
        for surface in group_surfaces:
            if surface not in surfaces:
                surfaces.append(surface)
    if not surfaces:
        return {"available": False, "reason": "No passage sampling surfaces were available."}

    scalar_names = available_field_names(session, "scalar")
    vector_names = available_field_names(session, "vector")
    velocity_vectors, velocity_source = velocity_vector_from_fields(
        session,
        surfaces,
        scalar_names,
        vector_names,
    )
    if not velocity_vectors:
        return {
            "available": False,
            "reason": "No velocity vector data could be queried.",
            "velocitySource": velocity_source,
        }
    pressure_values, pressure_source = pressure_scalar_from_fields(session, surfaces, scalar_names)

    surface_rows = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=surfaces,
        )
    )

    geometry = {}
    for surface in surfaces:
        srow = field_data_value(surface_rows, surface)
        centroids = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"),
            dtype=float,
        ).reshape((-1, 3))
        normals = np.asarray(
            surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"),
            dtype=float,
        ).reshape((-1, 3))
        values = np.asarray(velocity_vectors[surface], dtype=float).reshape((-1, 3))
        pressure = None
        if pressure_values and surface in pressure_values:
            pressure = np.asarray(pressure_values[surface], dtype=float).reshape((-1,))
        n = min(len(centroids), len(normals), len(values), len(pressure) if pressure is not None else len(values))
        if n <= 0:
            continue
        geometry[surface] = {
            "centroids": centroids[:n],
            "areas": np.linalg.norm(normals[:n], axis=1),
            "velocity": values[:n],
            "pressure": pressure[:n] if pressure is not None else None,
        }

    radius_m = 0.5 * float(summary.get("diameterM", 1.0))
    omega = float(summary.get("omegaRadS", 0.0))
    angular_bin_count = 12
    bands = (
        ("blade_50_to_80R", 0.50, 0.80),
        ("blade_80_to_90R", 0.80, 0.90),
        ("blade_50_to_90R", 0.50, 0.90),
    )
    band_rows = []
    angular_rows = []
    surface_rows_out = []

    def weighted_mean(values, weights):
        values = np.asarray(values, dtype=float).reshape((-1,))
        weights = np.asarray(weights, dtype=float).reshape((-1,))
        n = min(len(values), len(weights))
        values = values[:n]
        weights = weights[:n]
        mask = np.isfinite(values) & np.isfinite(weights)
        if not mask.any() or float(np.sum(weights[mask])) == 0.0:
            return None
        return float(np.average(values[mask], weights=weights[mask]))

    def percentile(values, pct):
        values = np.asarray(values, dtype=float).reshape((-1,))
        values = values[np.isfinite(values)]
        if values.size == 0:
            return None
        return float(np.percentile(values, pct))

    def adjusted_theta_degrees(y_values, z_values):
        theta = np.degrees(np.arctan2(z_values, y_values))
        finite = np.isfinite(theta)
        if finite.any() and float(np.nanmax(theta[finite]) - np.nanmin(theta[finite])) > 180.0:
            theta = np.where(theta < 0.0, theta + 360.0, theta)
        return theta

    def derived(centroids, velocity):
        y = centroids[:, 1]
        z = centroids[:, 2]
        r = np.sqrt(y**2 + z**2)
        r_safe = np.where(r > 1.0e-12, r, 1.0)
        e_theta = np.column_stack((np.zeros_like(r), -z / r_safe, y / r_safe))
        axial = velocity[:, 0]
        tangential = np.sum(velocity * e_theta, axis=1)
        omega_r = omega * r
        relative_tangential = tangential - omega_r
        relative_speed = np.sqrt(axial**2 + relative_tangential**2)
        beta = np.degrees(np.arctan2(np.abs(axial), np.abs(relative_tangential)))
        theta = adjusted_theta_degrees(y, z)
        return r, theta, axial, tangential, omega_r, relative_tangential, relative_speed, beta

    def summarize(label, group, face_count, surface_count, areas, r, theta, axial, tangential, omega_r, rel_tan, rel_speed, beta, pressure=None):
        area = float(np.sum(areas))
        row = {
            "sampleGroup": group,
            "label": label,
            "faceCount": int(face_count),
            "surfaceCount": int(surface_count),
            "areaM2": area,
            "radiusAreaWeightedM": weighted_mean(r, areas),
            "thetaMinDeg": float(np.min(theta)) if len(theta) else None,
            "thetaMaxDeg": float(np.max(theta)) if len(theta) else None,
            "thetaAreaWeightedDeg": weighted_mean(theta, areas),
            "axialVelocityAreaWeightedMps": weighted_mean(axial, areas),
            "tangentialVelocityAreaWeightedMps": weighted_mean(tangential, areas),
            "omegaRAreaWeightedMps": weighted_mean(omega_r, areas),
            "relativeTangentialVelocityAreaWeightedMps": weighted_mean(rel_tan, areas),
            "relativeSpeedAreaWeightedMps": weighted_mean(rel_speed, areas),
            "relativeFlowAngleBetaDeg": weighted_mean(beta, areas),
            "relativeFlowAngleBetaP05Deg": percentile(beta, 5),
            "relativeFlowAngleBetaP95Deg": percentile(beta, 95),
            "axialVelocityP05Mps": percentile(axial, 5),
            "axialVelocityP95Mps": percentile(axial, 95),
            "relativeTangentialP05Mps": percentile(rel_tan, 5),
            "relativeTangentialP95Mps": percentile(rel_tan, 95),
            "tangentialOverOmegaR": safe_ratio(weighted_mean(tangential, areas), weighted_mean(omega_r, areas)),
            "relativeTangentialOverOmegaR": safe_ratio(weighted_mean(rel_tan, areas), weighted_mean(omega_r, areas)),
            "axialPositiveAreaFraction": float(np.average((axial > 0.0).astype(float), weights=areas))
            if area
            else None,
        }
        if pressure is not None:
            row.update(
                {
                    "pressureAreaWeightedMeanPa": weighted_mean(pressure, areas),
                    "pressureP05Pa": percentile(pressure, 5),
                    "pressureP95Pa": percentile(pressure, 95),
                }
            )
        else:
            row.update(
                {
                    "pressureAreaWeightedMeanPa": None,
                    "pressureP05Pa": None,
                    "pressureP95Pa": None,
                }
            )
        return row

    for group, group_surfaces in groups.items():
        group_centroids = []
        group_areas = []
        group_velocity = []
        group_pressure = []
        group_surface_names = []
        for surface in group_surfaces:
            item = geometry.get(surface)
            if not item:
                continue
            group_centroids.append(item["centroids"])
            group_areas.append(item["areas"])
            group_velocity.append(item["velocity"])
            if item.get("pressure") is not None:
                group_pressure.append(item["pressure"])
            else:
                group_pressure.append(np.full((len(item["areas"]),), np.nan))
            group_surface_names.extend([surface] * len(item["areas"]))
        if not group_centroids:
            continue
        centroids = np.vstack(group_centroids)
        areas = np.concatenate(group_areas)
        velocity = np.vstack(group_velocity)
        pressures = np.concatenate(group_pressure)
        surfaces_for_face = np.asarray(group_surface_names, dtype=object)
        r, theta, axial, tangential, omega_r, rel_tan, rel_speed, beta = derived(centroids, velocity)

        for band_label, r_min_over_r, r_max_over_r in bands:
            band_mask = (r >= r_min_over_r * radius_m) & (r <= r_max_over_r * radius_m)
            if not band_mask.any():
                continue
            band_pressure = pressures[band_mask] if np.isfinite(pressures[band_mask]).any() else None
            band_row = summarize(
                band_label,
                group,
                int(np.sum(band_mask)),
                len(group_surfaces),
                areas[band_mask],
                r[band_mask],
                theta[band_mask],
                axial[band_mask],
                tangential[band_mask],
                omega_r[band_mask],
                rel_tan[band_mask],
                rel_speed[band_mask],
                beta[band_mask],
                band_pressure,
            )
            band_row["rMinOverR"] = r_min_over_r
            band_row["rMaxOverR"] = r_max_over_r
            band_rows.append(band_row)

            theta_band = theta[band_mask]
            theta_min = float(np.min(theta_band))
            theta_max = float(np.max(theta_band))
            if theta_max <= theta_min:
                edges = np.asarray([theta_min, theta_min + 1.0e-9])
            else:
                edges = np.linspace(theta_min, theta_max, angular_bin_count + 1)
            for index in range(len(edges) - 1):
                lo = edges[index]
                hi = edges[index + 1]
                local = band_mask & (theta >= lo) & ((theta <= hi) if index == len(edges) - 2 else (theta < hi))
                if not local.any():
                    continue
                local_pressure = pressures[local] if np.isfinite(pressures[local]).any() else None
                row = summarize(
                    band_label,
                    group,
                    int(np.sum(local)),
                    len(set(surfaces_for_face[local])),
                    areas[local],
                    r[local],
                    theta[local],
                    axial[local],
                    tangential[local],
                    omega_r[local],
                    rel_tan[local],
                    rel_speed[local],
                    beta[local],
                    local_pressure,
                )
                row.update(
                    {
                        "rMinOverR": r_min_over_r,
                        "rMaxOverR": r_max_over_r,
                        "angularBin": index + 1,
                        "angularBinCount": angular_bin_count,
                        "thetaBinMinDeg": float(lo),
                        "thetaBinMaxDeg": float(hi),
                    }
                )
                angular_rows.append(row)

        for surface in group_surfaces:
            item = geometry.get(surface)
            if not item:
                continue
            s_r, s_theta, s_axial, s_tangential, s_omega_r, s_rel_tan, s_rel_speed, s_beta = derived(
                item["centroids"],
                item["velocity"],
            )
            s_pressure = item.get("pressure")
            for band_label, r_min_over_r, r_max_over_r in bands:
                mask = (s_r >= r_min_over_r * radius_m) & (s_r <= r_max_over_r * radius_m)
                if not mask.any():
                    continue
                local_pressure = s_pressure[mask] if s_pressure is not None else None
                row = summarize(
                    band_label,
                    group,
                    int(np.sum(mask)),
                    1,
                    item["areas"][mask],
                    s_r[mask],
                    s_theta[mask],
                    s_axial[mask],
                    s_tangential[mask],
                    s_omega_r[mask],
                    s_rel_tan[mask],
                    s_rel_speed[mask],
                    s_beta[mask],
                    local_pressure,
                )
                row.update(
                    {
                        "surface": surface,
                        "rMinOverR": r_min_over_r,
                        "rMaxOverR": r_max_over_r,
                    }
                )
                surface_rows_out.append(row)

    preferred = None
    for group_name in ("passage_yz_planes", "rotating_interface", "stationary_interface"):
        for row in band_rows:
            if row.get("sampleGroup") == group_name and row.get("label") == "blade_50_to_90R":
                preferred = row
                break
        if preferred is not None:
            break
    low_beta_candidates = [
        row
        for row in angular_rows
        if row.get("sampleGroup") in {"passage_yz_planes", "rotating_interface", "stationary_interface"}
        and row.get("label") == "blade_50_to_90R"
        and row.get("relativeFlowAngleBetaDeg") is not None
    ]
    lowest_beta_bin = (
        min(low_beta_candidates, key=lambda row: row.get("relativeFlowAngleBetaDeg"))
        if low_beta_candidates
        else None
    )
    highest_pressure_bin = None
    pressure_candidates = [
        row
        for row in angular_rows
        if row.get("sampleGroup") == "prop_walls_no_slip_reference"
        and row.get("label") == "blade_50_to_90R"
        and row.get("pressureAreaWeightedMeanPa") is not None
    ]
    if pressure_candidates:
        highest_pressure_bin = max(pressure_candidates, key=lambda row: row.get("pressureAreaWeightedMeanPa"))

    return {
        "available": True,
        "definition": (
            "Passage-field sample bins face-centered velocity and pressure data by radial band and circumferential "
            "theta around the +X shaft axis on prop-wall reference, rotating-interface, and stationary-interface "
            "surfaces. It is a repeatable data equivalent of a contour/section-plane triage probe."
        ),
        "velocitySource": velocity_source,
        "pressureSource": pressure_source,
        "angularBinCount": angular_bin_count,
        "sampleGroups": groups,
        "bandRows": band_rows,
        "angularRows": angular_rows,
        "surfaceRows": surface_rows_out,
        "preferredBand": preferred,
        "lowestBetaPassageOrInterfaceBin": lowest_beta_bin,
        "lowestBetaRotatingInterfaceBin": lowest_beta_bin,
        "highestPressureWallReferenceBin": highest_pressure_bin,
    }


def compute_surface_moment_decomposition(
    session,
    summary,
    zones,
    pressure_force,
    viscous_force,
    target_surfaces=None,
    target_label="prop_walls",
):
    try:
        import numpy as np
        from ansys.fluent.core.field_data_interfaces import (
            ScalarFieldDataRequest,
            SurfaceDataType,
            SurfaceFieldDataRequest,
            VectorFieldDataRequest,
        )
    except Exception as exc:
        summary["warnings"].append({"step": "surface_moment_decomposition_imports", "error": repr(exc)})
        return None

    prop_walls = list(target_surfaces or zones["propWalls"])
    scalar_names = available_field_names(session, "scalar")
    vector_names = available_field_names(session, "vector")
    pressure_candidates = [
        name
        for name in ("pressure", "static-pressure", "absolute-pressure")
        if name in scalar_names
    ]
    shear_candidates = [
        name
        for name in (
            "wall-shear",
            "wall-shear-stress",
            "wall-shear-stress-magnitude",
            "skin-friction-vector",
            "surface-stress",
        )
        if name in vector_names
    ]

    result = {
        "scalarFieldCandidates": pressure_candidates,
        "vectorFieldCandidates": shear_candidates,
        "availableScalarFieldsPressureLike": [name for name in scalar_names if "press" in name.lower()][:40],
        "availableVectorFieldsShearLike": [
            name
            for name in vector_names
            if "shear" in name.lower() or "stress" in name.lower() or "friction" in name.lower()
        ][:40],
        "surfaceSet": target_label,
        "surfaceCount": len(prop_walls),
        "zones": {},
    }
    if not pressure_candidates:
        summary["warnings"].append({"step": "surface_moment_decomposition_pressure_field", "error": "No pressure field candidate found."})
        return result

    pressure_name = pressure_candidates[0]
    surface_rows = session.fields.field_data.get_field_data(
        SurfaceFieldDataRequest(
            data_types=[SurfaceDataType.FacesCentroid, SurfaceDataType.FacesNormal],
            surfaces=prop_walls,
        )
    )
    pressure_rows = session.fields.field_data.get_field_data(
        ScalarFieldDataRequest(
            field_name=pressure_name,
            surfaces=prop_walls,
            node_value=False,
            boundary_value=True,
        )
    )

    zone_rows = {}
    combined_pressure_force_plus = np.zeros(3)
    combined_pressure_force_minus = np.zeros(3)
    combined_pressure_moment_plus = np.zeros(3)
    combined_pressure_moment_minus = np.zeros(3)

    for zone in prop_walls:
        srow = field_data_value(surface_rows, zone)
        centroids = np.asarray(surface_data_value(srow, SurfaceDataType.FacesCentroid, "centroid"), dtype=float).reshape((-1, 3))
        normals = np.asarray(surface_data_value(srow, SurfaceDataType.FacesNormal, "face-normal"), dtype=float).reshape((-1, 3))
        pressures = np.asarray(field_data_value(pressure_rows, zone), dtype=float).reshape((-1,))
        face_count = min(len(centroids), len(normals), len(pressures))
        centroids = centroids[:face_count]
        normals = normals[:face_count]
        pressures = pressures[:face_count]
        p_force_plus = (pressures[:, None] * normals).sum(axis=0)
        p_force_minus = -p_force_plus
        p_moment_plus = np.cross(centroids, pressures[:, None] * normals).sum(axis=0)
        p_moment_minus = -p_moment_plus
        combined_pressure_force_plus += p_force_plus
        combined_pressure_force_minus += p_force_minus
        combined_pressure_moment_plus += p_moment_plus
        combined_pressure_moment_minus += p_moment_minus
        zone_rows[zone] = {
            "faceCount": int(face_count),
            "normalAreaSum": float(np.linalg.norm(normals, axis=1).sum()),
            "pressure": {
                "field": pressure_name,
                "forcePlusNormalN": [float(x) for x in p_force_plus],
                "forceMinusNormalN": [float(x) for x in p_force_minus],
                "momentPlusNormalNm": [float(x) for x in p_moment_plus],
                "momentMinusNormalNm": [float(x) for x in p_moment_minus],
            },
            "_centroids": centroids,
            "_normals": normals,
            "_pressures": pressures,
            "_normalArea": np.linalg.norm(normals, axis=1),
        }

    pressure_force_target = safe_vector(pressure_force)
    plus_error = vector_error(combined_pressure_force_plus, pressure_force_target)
    minus_error = vector_error(combined_pressure_force_minus, pressure_force_target)
    use_minus = minus_error is not None and (plus_error is None or minus_error < plus_error)
    selected_pressure_force = combined_pressure_force_minus if use_minus else combined_pressure_force_plus
    selected_pressure_moment = combined_pressure_moment_minus if use_minus else combined_pressure_moment_plus

    combined = {
        "pressure": {
            "field": pressure_name,
            "selectedNormalSign": -1 if use_minus else 1,
            "forceN": [float(x) for x in selected_pressure_force],
            "momentNm": [float(x) for x in selected_pressure_moment],
            "forceComparison": {
                "targetN": pressure_force_target,
                "plusNormalError": plus_error,
                "minusNormalError": minus_error,
            },
        }
    }
    all_centroids = []
    all_pressures = []
    all_areas = []
    all_pressure_moment_x = []
    normal_sign = -1 if use_minus else 1
    for zone, row in zone_rows.items():
        moment_faces = normal_sign * np.cross(row["_centroids"], row["_pressures"][:, None] * row["_normals"])[:, 0]
        row["pressure"]["stats"] = scalar_stats(row["_pressures"], row["_normalArea"])
        row["pressure"]["radialBins"] = radial_bins(
            row["_centroids"],
            row["_pressures"],
            row["_normalArea"],
            moment_faces,
        )
        all_centroids.append(row["_centroids"])
        all_pressures.append(row["_pressures"])
        all_areas.append(row["_normalArea"])
        all_pressure_moment_x.append(moment_faces)
    if all_pressures:
        combined_centroids = np.vstack(all_centroids)
        combined_pressures = np.concatenate(all_pressures)
        combined_areas = np.concatenate(all_areas)
        combined_moment_x = np.concatenate(all_pressure_moment_x)
        combined["pressure"]["stats"] = scalar_stats(combined_pressures, combined_areas)
        combined["pressure"]["radialBins"] = radial_bins(
            combined_centroids,
            combined_pressures,
            combined_areas,
            combined_moment_x,
        )

    result["pairedWallPressureLoading"] = compute_paired_wall_pressure_loading(prop_walls, zone_rows, normal_sign)
    result["tangentialNormalSidePressureAudit"] = compute_tangential_normal_side_pressure_audit(
        prop_walls,
        zone_rows,
        normal_sign,
        summary.get("diameterM", 1.0),
    )

    best_shear = None
    viscous_target = safe_vector(viscous_force)
    for shear_name in shear_candidates:
        try:
            shear_rows = session.fields.field_data.get_field_data(
                VectorFieldDataRequest(field_name=shear_name, surfaces=prop_walls)
            )
            raw_force = np.zeros(3)
            area_force = np.zeros(3)
            raw_moment = np.zeros(3)
            area_moment = np.zeros(3)
            for zone in prop_walls:
                vectors = np.asarray(field_data_value(shear_rows, zone), dtype=float).reshape((-1, 3))
                centroids = zone_rows[zone]["_centroids"]
                areas = zone_rows[zone]["_normalArea"]
                face_count = min(len(vectors), len(centroids), len(areas))
                vectors = vectors[:face_count]
                centroids = centroids[:face_count]
                areas = areas[:face_count]
                raw_force += vectors.sum(axis=0)
                area_vectors = vectors * areas[:, None]
                area_force += area_vectors.sum(axis=0)
                raw_moment += np.cross(centroids, vectors).sum(axis=0)
                area_moment += np.cross(centroids, area_vectors).sum(axis=0)
            candidates = []
            for mode, force_v, moment_v in (
                ("raw", raw_force, raw_moment),
                ("area", area_force, area_moment),
                ("raw_minus", -raw_force, -raw_moment),
                ("area_minus", -area_force, -area_moment),
            ):
                candidates.append(
                    {
                        "field": shear_name,
                        "mode": mode,
                        "forceN": [float(x) for x in force_v],
                        "momentNm": [float(x) for x in moment_v],
                        "forceError": vector_error(force_v, viscous_target),
                    }
                )
            field_best = min(
                candidates,
                key=lambda row: float("inf") if row["forceError"] is None else row["forceError"],
            )
            if best_shear is None or (
                field_best["forceError"] is not None
                and field_best["forceError"] < (best_shear["forceError"] if best_shear["forceError"] is not None else float("inf"))
            ):
                best_shear = field_best
        except Exception as exc:
            summary["warnings"].append({"step": f"surface_moment_decomposition_shear_{shear_name}", "error": repr(exc)})

    if best_shear:
        best_shear["forceComparison"] = {"targetN": viscous_target}
        combined["viscous"] = best_shear
        combined["total"] = {
            "forceN": [float(a + b) for a, b in zip(selected_pressure_force, best_shear["forceN"])],
            "momentNm": [float(a + b) for a, b in zip(selected_pressure_moment, best_shear["momentNm"])],
        }

    for zone_row in zone_rows.values():
        zone_row.pop("_centroids", None)
        zone_row.pop("_normals", None)
        zone_row.pop("_pressures", None)
        zone_row.pop("_normalArea", None)
    result["zones"] = zone_rows
    result["combined"] = combined
    return result


def compute_coefficients(summary, args, force, moment):
    coefficients = build_coefficients(args, force, moment)
    if coefficients:
        summary["forceMomentCoefficients"] = coefficients
    return coefficients


def build_loading_health(reports, args):
    health = {}
    force_v = reports.get("force")
    moment_x = reports.get("momentXNm")
    if force_v and moment_x is not None:
        fx = force_v[0]
        denom = abs(fx) * args.diameter_m
        health["torqueToThrustDiameterRatio"] = abs(moment_x) / denom if denom else None
    decomp = reports.get("surfaceMomentDecomposition") or {}
    combined = decomp.get("combined") or {}
    pressure_moment = (combined.get("pressure") or {}).get("momentNm")
    viscous_moment = (combined.get("viscous") or {}).get("momentNm")
    if moment_x not in (None, 0):
        if pressure_moment:
            health["pressureMomentXFractionOfTotal"] = pressure_moment[0] / moment_x
        if viscous_moment:
            health["viscousMomentXFractionOfTotal"] = viscous_moment[0] / moment_x
    pressure_stats = (combined.get("pressure") or {}).get("stats")
    if pressure_stats:
        health["pressurePa"] = {
            key: pressure_stats.get(key)
            for key in ("min", "max", "mean", "std", "p05", "p50", "p95", "areaWeightedMean")
            if key in pressure_stats
        }
        if pressure_stats.get("min") is not None and pressure_stats.get("max") is not None:
            health["pressureRangePa"] = pressure_stats["max"] - pressure_stats["min"]
    diagnostics = reports.get("wallFieldDiagnostics") or {}
    for field, row in (diagnostics.get("fields") or {}).items():
        categories = row.get("categories") or []
        if "yPlus" in categories:
            stats = ((row.get("combined") or {}).get("stats") or {})
            health["yPlus"] = {
                key: stats.get(key)
                for key in ("min", "max", "mean", "p05", "p50", "p95", "areaWeightedMean")
                if key in stats
            }
            health["yPlusField"] = field
            break
    return health


def report_name_token(value, limit=56):
    chars = []
    last_was_sep = False
    for char in str(value):
        if char.isalnum():
            chars.append(char.lower())
            last_was_sep = False
        elif not last_was_sep:
            chars.append("_")
            last_was_sep = True
    token = "".join(chars).strip("_")
    return (token or "report")[:limit].strip("_")


def add_total_load_fractions(row, total_force, total_moment_x):
    force_v = row.get("force")
    fx = force_v[0] if force_v else None
    moment_x = row.get("momentXNm")
    row["fractionOfTotalFx"] = safe_ratio(fx, total_force[0]) if total_force else None
    row["fractionOfTotalAbsFx"] = (
        safe_ratio(abs(fx), abs(total_force[0]))
        if fx is not None and total_force and total_force[0] not in (None, 0)
        else None
    )
    row["fractionOfTotalMomentX"] = safe_ratio(moment_x, total_moment_x)
    row["fractionOfTotalAbsMomentX"] = (
        safe_ratio(abs(moment_x), abs(total_moment_x))
        if moment_x is not None and total_moment_x not in (None, 0)
        else None
    )


def vector_component(value, index):
    vector = vector_or_none(value)
    if vector is None or index >= len(vector):
        return None
    return vector[index]


def installed_surface_force_pair_gate(surface_reports, combined_report):
    rows = [
        row for row in surface_reports
        if row.get("available") and vector_component(row.get("force"), 0) is not None
    ]
    combined_fx = vector_component((combined_report or {}).get("force"), 0)
    combined_abs_fx = abs(combined_fx) if combined_fx is not None else None
    pairs = []
    for index_a, row_a in enumerate(rows):
        fx_a = vector_component(row_a.get("force"), 0)
        pressure_a = vector_component(row_a.get("pressureForce"), 0)
        for row_b in rows[index_a + 1:]:
            fx_b = vector_component(row_b.get("force"), 0)
            pressure_b = vector_component(row_b.get("pressureForce"), 0)
            if fx_a is None or fx_b is None or fx_a * fx_b >= 0.0:
                continue
            pair_max = max(abs(fx_a), abs(fx_b))
            pair_sum = fx_a + fx_b
            cancellation_fraction = abs(pair_sum) / pair_max if pair_max else None
            pair_to_combined = (
                pair_max / max(combined_abs_fx, 1.0e-12)
                if combined_abs_fx is not None
                else None
            )
            pressure_dominated = (
                pressure_a is not None
                and pressure_b is not None
                and abs(pressure_a) >= 0.95 * abs(fx_a)
                and abs(pressure_b) >= 0.95 * abs(fx_b)
            )
            suspicious = (
                cancellation_fraction is not None
                and cancellation_fraction <= 0.10
                and pair_to_combined is not None
                and pair_to_combined >= 5.0
                and pair_max >= 100.0
            )
            pairs.append(
                {
                    "surfaceA": row_a.get("label"),
                    "surfaceB": row_b.get("label"),
                    "forceXA_N": fx_a,
                    "forceXB_N": fx_b,
                    "pressureXA_N": pressure_a,
                    "pressureXB_N": pressure_b,
                    "pairSumFxN": pair_sum,
                    "pairMaxAbsFxN": pair_max,
                    "combinedFxN": combined_fx,
                    "cancellationFraction": cancellation_fraction,
                    "pairToCombinedAbsFx": pair_to_combined,
                    "pressureDominated": pressure_dominated,
                    "suspiciousCancellation": suspicious,
                }
            )
    suspicious_pairs = [pair for pair in pairs if pair.get("suspiciousCancellation")]
    return {
        "pass": not suspicious_pairs,
        "mode": "per_surface_opposing_force_pair_gate",
        "surfaceCount": len(rows),
        "combinedFxN": combined_fx,
        "pairs": pairs,
        "suspiciousPairs": suspicious_pairs,
        "decision": (
            "Installed gearcase load is acceptable for continuation."
            if not suspicious_pairs
            else (
                "Installed gearcase load is blocked: large opposing pressure-loaded surface pairs "
                "nearly cancel in the combined report. Treat the installed load as topology/accounting evidence, "
                "not validated physical drag."
            )
        ),
    }


def compute_wall_load_report(session, summary, args, surfaces, step_prefix, token, label, total_force, total_moment_x):
    surfaces = [surface for surface in surfaces if surface]
    row = {
        "label": label,
        "surfaces": surfaces,
        "available": bool(surfaces),
    }
    if not surfaces:
        return row

    safe_token = report_name_token(f"{step_prefix}{token}")
    force = reduction_value(
        summary,
        f"{step_prefix}{token}_force",
        lambda: session.fields.reduction.force(locations=surfaces),
    )
    pressure_force = reduction_value(
        summary,
        f"{step_prefix}{token}_pressure_force",
        lambda: session.fields.reduction.pressure_force(locations=surfaces),
    )
    viscous_force = reduction_value(
        summary,
        f"{step_prefix}{token}_viscous_force",
        lambda: session.fields.reduction.viscous_force(locations=surfaces),
    )
    force_x_report = reduction_value(
        summary,
        f"{step_prefix}{token}_report_force_x",
        lambda: report_definition_value(
            session,
            "force",
            f"{safe_token}_force_x",
            {"zones": surfaces, "force_vector": [1.0, 0.0, 0.0]},
        ),
    )
    moment_reports = {}
    for axis_name, axis_vector in (
        ("x", [1.0, 0.0, 0.0]),
        ("y", [0.0, 1.0, 0.0]),
        ("z", [0.0, 0.0, 1.0]),
    ):
        moment_reports[axis_name] = reduction_value(
            summary,
            f"{step_prefix}{token}_report_moment_{axis_name}",
            lambda axis_name=axis_name, axis_vector=axis_vector: report_definition_value(
                session,
                "moment",
                f"{safe_token}_moment_{axis_name}",
                {
                    "zones": surfaces,
                    "mom_center": [0.0, 0.0, 0.0],
                    "mom_axis": axis_vector,
                    "report_output_type": "Moment",
                },
            ),
        )

    moment_x = first_component_or_none(moment_reports.get("x"))
    row.update(
        {
            "force": vector_or_none(force),
            "pressureForce": vector_or_none(pressure_force),
            "viscousForce": vector_or_none(viscous_force),
            "forceXReport": force_x_report,
            "momentReports": moment_reports,
            "momentXReport": moment_reports.get("x"),
            "momentXNm": moment_x,
            "momentYNm": first_component_or_none(moment_reports.get("y")),
            "momentZNm": first_component_or_none(moment_reports.get("z")),
            "coefficients": build_coefficients(args, force, [moment_x, "N m"]),
        }
    )
    add_total_load_fractions(row, total_force, total_moment_x)
    return row


def compute_prop_wall_load_reports(session, summary, zones, args, step_prefix, total_force, total_moment_x):
    prop_walls = list(zones.get("propWalls") or [])
    zone_reports = {}
    if args.fast_screening_reports or args.skip_prop_wall_zone_reports:
        summary.setdefault("warnings", []).append(
            {
                "step": f"{step_prefix}prop_wall_zone_reports",
                "skipped": True,
                "reason": (
                    "fast_screening_reports or --skip-prop-wall-zone-reports skips per-zone "
                    "wall load reports to keep setup/field audits bounded."
                ),
                "zoneCount": len(prop_walls),
            }
        )
    else:
        for index, zone in enumerate(prop_walls, start=1):
            zone_reports[zone] = compute_wall_load_report(
                session,
                summary,
                args,
                [zone],
                step_prefix,
                f"prop_wall_zone_{index}",
                zone,
                total_force,
                total_moment_x,
            )

    group_specs = [
        ("blade", zones.get("propBladeWalls") or []),
        ("hub", zones.get("propHubWalls") or []),
    ]
    group_reports = {}
    for group_name, surfaces in group_specs:
        group_reports[group_name] = compute_wall_load_report(
            session,
            summary,
            args,
            surfaces,
            step_prefix,
            f"prop_{group_name}_walls",
            group_name,
            total_force,
            total_moment_x,
        )

    return {
        "zones": zone_reports,
        "groups": group_reports,
        "momentXByZoneNm": {
            zone: row.get("momentXNm")
            for zone, row in zone_reports.items()
        },
        "momentXByZoneReports": {
            zone: row.get("momentXReport")
            for zone, row in zone_reports.items()
        },
    }


def unique_surfaces(surfaces):
    result = []
    for surface in surfaces:
        if surface and surface not in result:
            result.append(surface)
    return result


def prop_coefficient_surfaces(zones):
    blade_walls = list(zones.get("propBladeWalls") or [])
    hub_walls = list(zones.get("propHubWalls") or [])
    cleaned = unique_surfaces(blade_walls + hub_walls)
    if cleaned:
        return cleaned
    return unique_surfaces(zones.get("propWalls") or [])


def prop_coefficient_surface_mode(zones):
    blade_walls = list(zones.get("propBladeWalls") or [])
    hub_walls = list(zones.get("propHubWalls") or [])
    if blade_walls or hub_walls:
        return "blade_hub_groups"
    return "prop_walls_fallback"


def stationary_installed_wall_surfaces(zones):
    return unique_surfaces(
        list(zones.get("stationaryInstalledRotatingDomainWalls") or [])
        + list(zones.get("gearcaseWalls") or [])
    )


def boundary_type_map(session):
    state = session.settings.setup.boundary_conditions.get_state()
    rows = {}
    if not isinstance(state, dict):
        return rows
    for bc_type, zones in state.items():
        if isinstance(zones, dict):
            for name in zones:
                rows[str(name)] = str(bc_type)
        elif isinstance(zones, list):
            for name in zones:
                rows[str(name)] = str(bc_type)
    return rows


def filter_report_wall_surfaces(session, surfaces, allowed_type="wall"):
    boundary_types = boundary_type_map(session)
    kept = []
    excluded = []
    for surface in unique_surfaces(surfaces):
        bc_type = boundary_types.get(surface, "")
        if bc_type == allowed_type:
            kept.append(surface)
        else:
            excluded.append({"surface": surface, "boundaryType": bc_type or "missing"})
    return {
        "kept": kept,
        "excluded": excluded,
        "boundaryTypes": {surface: boundary_types.get(surface, "") for surface in unique_surfaces(surfaces)},
    }


def assign_stationary_installed_walls_from_repair(zones, metrics=None):
    metrics = metrics or {}
    evidence = zones.setdefault("selectionEvidence", {})
    repair = evidence.get("propWallSelectionRepair") or {}
    excluded = list(repair.get("broadRotatingWallCandidatesExcludedFromCoefficients") or [])
    repair_mode = repair.get("mode") or "prop_wall_selection_repair"
    if not excluded:
        prop_coeff_set = set(prop_coefficient_surfaces(zones))
        excluded = [
            wall
            for wall in list(zones.get("propWalls") or [])
            if wall not in prop_coeff_set and not str(wall).endswith("-shadow")
        ]
        repair_mode = "prop_coefficient_extra_walls"
        if not excluded:
            evidence["stationaryInstalledWallRepair"] = {
                "mode": "not_applicable",
                "reason": "no_broad_rotating_wall_candidates_excluded_from_coefficients",
            }
            return zones

    prop_coeff = prop_coefficient_surfaces(zones)
    prop_coeff_area = sum(metric_area(metrics.get(wall, {})) for wall in prop_coeff)
    min_area = max(1.0e-8, 0.02 * prop_coeff_area)
    excluded_areas = {wall: metric_area(metrics.get(wall, {})) for wall in excluded}
    stationary_installed = [wall for wall in excluded if excluded_areas.get(wall, 0.0) >= min_area]
    if not stationary_installed:
        evidence["stationaryInstalledWallRepair"] = {
            "mode": "none_significant",
            "minAreaM2": min_area,
            "excludedWallAreasM2": excluded_areas,
        }
        return zones

    stationary_set = set(stationary_installed)
    zones["stationaryInstalledRotatingDomainWalls"] = stationary_installed
    zones["gearcaseWalls"] = unique_surfaces(list(zones.get("gearcaseWalls") or []) + stationary_installed)
    zones["propWalls"] = [wall for wall in list(zones.get("propWalls") or []) if wall not in stationary_set]
    zones["propBladeWalls"] = [wall for wall in list(zones.get("propBladeWalls") or []) if wall not in stationary_set]
    zones["propHubWalls"] = [wall for wall in list(zones.get("propHubWalls") or []) if wall not in stationary_set]
    evidence["stationaryInstalledWallRepair"] = {
        "mode": "significant_excluded_rotating_walls_as_stationary_installed",
        "sourceMode": repair_mode,
        "minAreaM2": min_area,
        "stationaryInstalledRotatingDomainWalls": stationary_installed,
        "stationaryInstalledWallAreasM2": {wall: excluded_areas.get(wall, 0.0) for wall in stationary_installed},
        "excludedWallAreasM2": excluded_areas,
        "note": (
            "Large rotating-domain wall fragments excluded from prop coefficients are treated as stationary installed "
            "geometry, not propeller walls. They receive absolute-zero wall motion and are reported with gearcase loads."
        ),
    }
    return zones


def compute_installed_wall_load_reports(session, summary, zones, args, step_prefix, total_force, total_moment_x):
    prop_walls = list(zones.get("propWalls") or [])
    prop_coefficient_walls = prop_coefficient_surfaces(zones)
    raw_gearcase_walls = list(zones.get("gearcaseWalls") or [])
    gearcase_wall_filter = filter_report_wall_surfaces(session, raw_gearcase_walls, allowed_type="wall")
    gearcase_walls = gearcase_wall_filter["kept"]
    if gearcase_wall_filter["excluded"]:
        summary.setdefault("warnings", []).append(
            {
                "step": f"{step_prefix}installed_load_wall_only_filter",
                "excludedNonWallGearcaseReportSurfaces": gearcase_wall_filter["excluded"],
                "decision": (
                    "Installed gearcase/full-system reports only include physical wall zones. Non-wall "
                    "interior/interface/cap artifacts are excluded from force/moment accounting."
                ),
            }
        )
    full_system_walls = prop_coefficient_walls + [wall for wall in gearcase_walls if wall not in prop_coefficient_walls]
    group_specs = [
        ("prop_coefficient", prop_coefficient_walls, "prop coefficient surfaces"),
        ("gearcase", gearcase_walls, "stationary gearcase wall"),
        ("full_system", full_system_walls, "prop plus stationary gearcase system"),
    ]
    group_reports = {}
    for token, surfaces, label in group_specs:
        group_reports[token] = compute_wall_load_report(
            session,
            summary,
            args,
            surfaces,
            step_prefix,
            f"installed_{token}_walls",
            label,
            total_force,
            total_moment_x,
        )
    gearcase_surface_reports = {}
    for index, surface in enumerate(gearcase_walls, start=1):
        gearcase_surface_reports[surface] = compute_wall_load_report(
            session,
            summary,
            args,
            [surface],
            step_prefix,
            f"installed_gearcase_surface_{index}",
            surface,
            total_force,
            total_moment_x,
        )
    topology_gate = installed_surface_force_pair_gate(
        list(gearcase_surface_reports.values()),
        group_reports.get("gearcase"),
    )
    if args.gearcase_wall_name_tokens and not gearcase_walls:
        topology_gate = {
            **topology_gate,
            "pass": False,
            "mode": "missing_requested_installed_wall_surfaces",
            "decision": (
                "Installed gearcase load is blocked: gearcase/nosecone wall tokens were requested, but no stationary "
                "installed wall surfaces were recovered. Do not accept prop-only versus installed-load accounting "
                "from an empty gearcase surface set."
            ),
        }
    if not topology_gate.get("pass"):
        summary.setdefault("warnings", []).append(
            {"step": f"{step_prefix}installed_load_topology_gate", **topology_gate}
        )
    return {
        "groups": group_reports,
        "gearcaseSurfaceReports": gearcase_surface_reports,
        "installedLoadTopologyGate": topology_gate,
        "loadAccounting": {
            "broadPropWallSurfaces": prop_walls,
            "propCoefficientSurfaces": prop_coefficient_walls,
            "shaftTorqueSurfaces": prop_coefficient_walls,
            "rawGearcaseWallSurfaces": raw_gearcase_walls,
            "gearcaseWallSurfaces": gearcase_walls,
            "excludedNonWallGearcaseReportSurfaces": gearcase_wall_filter["excluded"],
            "gearcaseIncludedInShaftTorque": False,
            "fullSystemAxialForceSurfaces": full_system_walls,
            "propCoefficientSurfaceMode": prop_coefficient_surface_mode(zones),
            "installedLoadTopologyGate": topology_gate,
            "decision": (
                "Installed-prop coefficients and shaft torque are computed from the cleaned blade/hub prop surfaces only. "
                "Stationary gearcase loads are reported separately and only combined for full-system axial force."
            ),
        },
    }


def compute_solution_reports(session, summary, zones, args, label):
    prop_walls = zones["propWalls"]
    prop_coefficient_walls = prop_coefficient_surfaces(zones)
    prefix = f"{label}_" if label else ""
    force = reduction_value(
        summary,
        f"{prefix}force_prop_coefficient_walls",
        lambda: session.fields.reduction.force(locations=prop_coefficient_walls),
    )
    pressure_force = reduction_value(
        summary,
        f"{prefix}pressure_force_prop_coefficient_walls",
        lambda: session.fields.reduction.pressure_force(locations=prop_coefficient_walls),
    )
    viscous_force = reduction_value(
        summary,
        f"{prefix}viscous_force_prop_coefficient_walls",
        lambda: session.fields.reduction.viscous_force(locations=prop_coefficient_walls),
    )
    force_x_report = reduction_value(
        summary,
        f"{prefix}report_force_x_prop_coefficient_walls",
        lambda: report_definition_value(
            session,
            "force",
            "prop_force_x",
            {"zones": prop_coefficient_walls, "force_vector": [1.0, 0.0, 0.0]},
        ),
    )
    moment_reports = {}
    for axis_name, axis_vector in (
        ("x", [1.0, 0.0, 0.0]),
        ("y", [0.0, 1.0, 0.0]),
        ("z", [0.0, 0.0, 1.0]),
    ):
        moment_reports[axis_name] = reduction_value(
            summary,
            f"{prefix}report_moment_{axis_name}_prop_coefficient_walls",
            lambda axis_name=axis_name, axis_vector=axis_vector: report_definition_value(
                session,
                "moment",
                f"prop_moment_{axis_name}",
                {
                    "zones": prop_coefficient_walls,
                    "mom_center": [0.0, 0.0, 0.0],
                    "mom_axis": axis_vector,
                    "report_output_type": "Moment",
                },
            ),
        )
    moment_x_by_zone = {}
    mass_in = reduction_value(
        summary,
        f"{prefix}mass_flow_inlet",
        lambda: session.fields.reduction.mass_flow_integral(expression="1", locations=[zones["inlet"]]),
    )
    mass_out = reduction_value(
        summary,
        f"{prefix}mass_flow_outlet",
        lambda: session.fields.reduction.mass_flow_integral(expression="1", locations=[zones["outlet"]]),
    )
    surface_moment_decomposition = None
    if args.skip_surface_moment_decomposition:
        summary["warnings"].append(
            {
                "step": f"{prefix}surface_moment_decomposition",
                "message": "Skipped by --skip-surface-moment-decomposition.",
            }
        )
    else:
        surface_moment_decomposition = optional_value(
            summary,
            f"{prefix}surface_moment_decomposition",
            lambda: compute_surface_moment_decomposition(
                session,
                summary,
                zones,
                pressure_force,
                viscous_force,
                target_surfaces=prop_coefficient_walls,
                target_label="prop_coefficient_walls",
            ),
        )

    reports = {
        "label": label,
        "propWalls": prop_walls,
        "propCoefficientWalls": prop_coefficient_walls,
        "propCoefficientSurfaceMode": prop_coefficient_surface_mode(zones),
        "force": vector_or_none(force),
        "pressureForce": vector_or_none(pressure_force),
        "viscousForce": vector_or_none(viscous_force),
        "forceXReport": force_x_report,
        "momentReports": moment_reports,
        "momentXReport": moment_reports.get("x"),
        "momentXNm": first_component_or_none(moment_reports.get("x")),
        "momentYNm": first_component_or_none(moment_reports.get("y")),
        "momentZNm": first_component_or_none(moment_reports.get("z")),
        "momentXByZone": moment_x_by_zone,
        "nativeForceMomentQueries": (
            None
            if args.fast_screening_reports or args.skip_native_force_moment_queries
            else optional_value(
            summary,
            f"{prefix}native_force_moment_queries",
            lambda: results_force_moment_queries(session, summary, zones),
            )
        ),
        "surfaceMomentDecomposition": surface_moment_decomposition,
        "velocityTriangleAudit": (
            None
            if args.fast_screening_reports or args.skip_velocity_triangle_audit
            else optional_value(
            summary,
            f"{prefix}velocity_triangle_audit",
            lambda: compute_velocity_triangle_audit(session, summary, zones),
            )
        ),
        "passageFieldSampleAudit": (
            None
            if args.fast_screening_reports or args.skip_passage_field_sample_audit
            else optional_value(
            summary,
            f"{prefix}passage_field_sample_audit",
            lambda: compute_passage_field_sample_audit(session, summary, zones),
            )
        ),
        "wallFieldDiagnostics": (
            None
            if args.fast_screening_reports or args.skip_wall_field_diagnostics
            else optional_value(
            summary,
            f"{prefix}wall_field_diagnostics",
            lambda: compute_wall_field_diagnostics(session, summary, zones),
            )
        ),
        "massFlowInlet": mass_in,
        "massFlowOutlet": mass_out,
        "massFlowImbalanceAbs": abs(mass_in + mass_out) if mass_in is not None and mass_out is not None else None,
        "massFlowImbalancePctOfInlet": (
            100.0 * abs(mass_in + mass_out) / abs(mass_in)
            if mass_in not in (None, 0) and mass_out is not None
            else None
        ),
    }
    wall_loads = compute_prop_wall_load_reports(
        session,
        summary,
        zones,
        args,
        prefix,
        reports["force"],
        reports["momentXNm"],
    )
    reports["propWallZoneReports"] = wall_loads["zones"]
    reports["propWallGroupReports"] = wall_loads["groups"]
    installed_loads = compute_installed_wall_load_reports(
        session,
        summary,
        zones,
        args,
        prefix,
        reports["force"],
        reports["momentXNm"],
    )
    reports["installedWallGroupReports"] = installed_loads["groups"]
    reports["installedLoadAccounting"] = installed_loads["loadAccounting"]
    reports["momentXByZone"] = wall_loads["momentXByZoneReports"]
    reports["momentXByZoneNm"] = wall_loads["momentXByZoneNm"]
    if reports["momentXNm"] is None:
        valid_zone_moments = {
            zone: value
            for zone, value in reports["momentXByZoneNm"].items()
            if value is not None
        }
        if valid_zone_moments:
            reports["momentXNm"] = sum(valid_zone_moments.values())
            reports["momentXReportFallback"] = {
                "method": "sum_valid_per_zone_moment_reports",
                "validZoneCount": len(valid_zone_moments),
                "missingZoneCount": len(reports["momentXByZoneNm"]) - len(valid_zone_moments),
                "validZoneMomentsNm": valid_zone_moments,
            }
    else:
        reports["momentXByZoneComputed"] = {
            "reason": "total_moment_report_available_and_per_zone_audit_enabled",
            "propWallZoneCount": len(prop_walls),
        }
    reports["coefficients"] = build_coefficients(args, force, [reports["momentXNm"], "N m"])
    reports["loadingHealth"] = build_loading_health(reports, args)
    return reports


def wall_translational_zero_state(relative):
    return {
        "wall_motion": "Moving Wall",
        "relative": relative,
        "shear_condition": "No Slip",
        "velocity_spec": "Translational",
        "speed": {"option": "value", "value": 0.0},
        "direction": [1.0, 0.0, 0.0],
    }


def set_prop_wall_mode(session, zones, mode, capture_state=True):
    bc = session.settings.setup.boundary_conditions
    applied = {}
    if mode == "skip":
        if capture_state:
            return {wall: bc.wall[wall].momentum.get_state() for wall in prop_coefficient_surfaces(zones)}
        return {"mode": mode, "wallCount": len(prop_coefficient_surfaces(zones)), "stateCaptureSkipped": True}
    for wall in prop_coefficient_surfaces(zones):
        if mode == "relative-zero":
            state = wall_translational_zero_state(True)
        elif mode == "absolute-zero":
            state = wall_translational_zero_state(False)
        elif mode == "stationary":
            state = {
                "wall_motion": "Stationary Wall",
                "shear_condition": "No Slip",
            }
        else:
            raise ValueError(f"Unknown prop wall mode: {mode}")
        bc.wall[wall].momentum.set_state(state)
        applied[wall] = bc.wall[wall].momentum.get_state() if capture_state else {"applied": True}
    return applied


def set_stationary_installed_wall_mode(session, zones, capture_state=True):
    bc = session.settings.setup.boundary_conditions
    requested_walls = stationary_installed_wall_surfaces(zones)
    if not requested_walls:
        return {"mode": "none", "wallCount": 0, "requestedWallCount": 0}
    available_walls = set(bc.wall.get_object_names())
    walls = [wall for wall in requested_walls if wall in available_walls]
    missing_walls = [wall for wall in requested_walls if wall not in available_walls]
    if not walls:
        raise RuntimeError(
            "No stationary installed wall surfaces are available in Fluent wall boundary conditions: "
            f"requested={requested_walls}"
        )
    state = wall_translational_zero_state(False)
    applied = {}
    for wall in walls:
        bc.wall[wall].momentum.set_state(state)
        applied[wall] = bc.wall[wall].momentum.get_state() if capture_state else {"applied": True}
    return {
        "mode": "absolute-zero",
        "requestedWallCount": len(requested_walls),
        "wallCount": len(walls),
        "missingWalls": missing_walls,
        "applied": applied,
    }


def iterate_with_monitoring(session, summary, zones, args):
    summary["monitorSamples"] = []
    if args.iterations < 0:
        raise ValueError("--iterations must be non-negative")
    chunk = args.chunk_iterations if args.chunk_iterations and args.chunk_iterations > 0 else args.iterations
    if args.iterations == 0:
        sample = compute_solution_reports(session, summary, zones, args, "iter_0")
        sample["iteration"] = 0
        summary["monitorSamples"].append(sample)
        return sample
    completed = 0
    while completed < args.iterations:
        step = min(chunk, args.iterations - completed)
        completed += step
        record(
            summary,
            f"iterate_to_{completed}",
            lambda step=step: session.settings.solution.run_calculation.iterate(iter_count=step),
            fatal=True,
        )
        sample = compute_solution_reports(session, summary, zones, args, f"iter_{completed}")
        sample["iteration"] = completed
        summary["monitorSamples"].append(sample)
    return summary["monitorSamples"][-1]


def create_one_rotor_stator_interface(session, summary, stationary_zone, rotating_zone, interface_name):
    mesh_interfaces = session.settings.setup.mesh_interfaces
    zone_pairs = [
        (stationary_zone, rotating_zone),
        (rotating_zone, stationary_zone),
    ]
    for index, (zone1, zone2) in enumerate(zone_pairs, start=1):
        try:
            return mesh_interfaces.create_manually(
                name=f"{interface_name}_manual_{index}",
                zone_list_1=[zone1],
                zone_list_2=[zone2],
                matching=False,
                ignore_area_difference=True,
            )
        except Exception:
            pass
    try:
        return mesh_interfaces.create(
            si_name=interface_name,
            all_bnd=False,
            zone1_list=[stationary_zone],
            zone2_list=[rotating_zone],
            mapped=False,
            periodic=False,
            coupled=False,
            matching=False,
            static=False,
            ignore_area_difference=True,
        )
    except Exception as exc:
        summary["warnings"].append(
                {
                    "step": "mesh_interfaces.create",
                    "interface": interface_name,
                    "error": repr(exc),
                    "fallback": "mesh_interfaces.auto_create without explicit interface_zones",
                }
            )
    for index, (zone1, zone2) in enumerate(zone_pairs, start=1):
        try:
            return mesh_interfaces.create_manually(
                name=f"{interface_name}_manual_{index}",
                zone_list_1=[zone1],
                zone_list_2=[zone2],
                matching=False,
                ignore_area_difference=True,
            )
        except Exception as exc:
            summary["warnings"].append(
                {
                    "step": "mesh_interfaces.create_manually",
                    "interface": interface_name,
                    "zone1": zone1,
                    "zone2": zone2,
                    "error": repr(exc),
                }
            )
    try:
        return mesh_interfaces.auto_create(
            pair_all=False,
            one_to_one_pairs=True,
            interface_zones=[stationary_zone, rotating_zone],
            create=True,
            name=f"{interface_name}_scoped",
            static_interface=False,
        )
    except Exception as exc:
        summary["warnings"].append(
            {
                "step": "mesh_interfaces.auto_create_scoped",
                "interface": interface_name,
                "error": repr(exc),
                "fallback": "mesh_interfaces.auto_create without explicit interface_zones",
            }
        )
    return mesh_interfaces.auto_create(
        pair_all=True,
        one_to_one_pairs=True,
        create=True,
        name=interface_name,
        static_interface=False,
    )


def create_rotor_stator_interface(session, summary, zones):
    pairs = zones.get("rotorStatorInterfacePairs") or [
        {"stationary": zones["stationaryInterface"], "rotating": zones["rotatingInterface"]}
    ]
    created = []
    for index, pair in enumerate(pairs, start=1):
        interface_name = "rotor_interface" if index == 1 else f"rotor_interface_{index}"
        result = create_one_rotor_stator_interface(
            session,
            summary,
            pair["stationary"],
            pair["rotating"],
            interface_name,
        )
        created.append(
            {
                "interfaceName": interface_name,
                "stationary": pair["stationary"],
                "rotating": pair["rotating"],
                "result": stringify(result),
            }
        )
    return {"mode": "nonconformal_interface_pairs", "interfaces": created}


def set_rotor_stator_shadow_pairs_to_interior(session, zones):
    pairs = list(zones.get("rotorStatorInteriorShadowPairs") or [])
    requested_zones = unique_surfaces(
        zone
        for pair in pairs
        for zone in pair.get("zones", [])
    )
    evidence = {
        "mode": "interior_shadow_pair",
        "pairCount": len(pairs),
        "zones": requested_zones,
        "pairs": pairs,
        "convertedWallZones": [],
        "alreadyNonWallOrMissingZones": [],
        "existingInteriorRestartZones": [],
    }
    restart_zone = zones.get("rotatingInterface")
    if zones.get("selectionEvidence", {}).get("interfaceSelectionMode") == "interior_restart" and restart_zone:
        evidence["existingInteriorRestartZones"] = [restart_zone]
    if not requested_zones:
        evidence["mode"] = "none"
        evidence["reason"] = "no_rotor_stator_wall_shadow_pairs"
        return evidence

    bc = session.settings.setup.boundary_conditions
    available_walls = set(bc.wall.get_object_names())
    wall_zones = [zone for zone in requested_zones if zone in available_walls]
    non_wall_or_missing = [zone for zone in requested_zones if zone not in available_walls]
    if wall_zones:
        bc.set_zone_type(zone_list=wall_zones, new_type="interior")
    evidence["convertedWallZones"] = wall_zones
    evidence["alreadyNonWallOrMissingZones"] = non_wall_or_missing
    return evidence


def create_sector_periodic_interface(session, summary, zones, args):
    if zones.get("domainTopology") != "sector_periodic":
        return {"enabled": False, "reason": "Domain topology is not sector_periodic."}

    angular_offset = math.radians(args.sector_angle_deg)
    pairs = zones.get("periodicPairs") or [
        {"kind": "stationary", "lowHigh": [zones["periodicLow"], zones["periodicHigh"]]}
    ]
    created = []
    for index, pair in enumerate(pairs, start=1):
        interface_name = "sector_periodic" if index == 1 else f"sector_periodic_{index}"
        periodic_zone, shadow_zone = pair.get("lowHigh") or pair["names"]
        result = session.settings.mesh.modify_zones.create_periodic_interface(
            creation_method="auto",
            interface_name=interface_name,
            periodic_zone=periodic_zone,
            shadow_zone=shadow_zone,
            rotational_periodic=True,
            update_origin=True,
            origin=[0.0, 0.0, 0.0],
            update_direction=True,
            direction=[1.0, 0.0, 0.0],
            auto_compute_offset=False,
            angular_offset=angular_offset,
            translational_offset=[0.0, 0.0, 0.0],
            create_periodic=True,
            create_matching=False,
        )
        bc_state = session.settings.setup.boundary_conditions.get_state()
        periodic_state = (bc_state.get("periodic") or {}).get(interface_name)
        if not periodic_state:
            raise RuntimeError(f"Fluent did not create the {interface_name} boundary.")
        created.append(
            {
                "interfaceName": interface_name,
                "periodicZone": periodic_zone,
                "shadowZone": shadow_zone,
                "kind": pair.get("kind"),
                "commandResult": result,
                "periodicState": periodic_state,
            }
        )
    return {
        "enabled": True,
        "method": "mesh.modify_zones.create_periodic_interface",
        "created": created,
        "sectorAngleDeg": args.sector_angle_deg,
        "angularOffsetRad": angular_offset,
        "axisOrigin": [0.0, 0.0, 0.0],
        "axisDirection": [1.0, 0.0, 0.0],
    }


def existing_sector_periodic_count(setup_state, zones):
    interfaces = (((setup_state or {}).get("meshInterfaces") or {}).get("interface") or {})
    if not isinstance(interfaces, dict):
        return 0
    expected_pairs = zones.get("periodicPairs") or []
    count = 0
    for name, state in interfaces.items():
        if "sector_periodic" in str(name).lower():
            count += 1
            continue
        zone1 = set(state.get("zone1") or []) if isinstance(state, dict) else set()
        zone2 = set(state.get("zone2") or []) if isinstance(state, dict) else set()
        for pair in expected_pairs:
            names = set(pair.get("names") or [])
            if names and names == (zone1 | zone2):
                count += 1
                break
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--mesh", default="")
    parser.add_argument("--case-data", default="")
    parser.add_argument("--summary-name", default="openprop_pyfluent_mrf_summary.json")
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--operating-point-name", default="")
    parser.add_argument("--processor-count", type=int, default=4)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--advance-ratio", type=float, default=1.25)
    parser.add_argument("--omega-rad-s", type=float, default=13.1930400151272)
    parser.add_argument("--inlet-velocity-ms", type=float, default=None)
    parser.add_argument("--rho", type=float, default=998.2)
    parser.add_argument("--iterations", type=int, default=25)
    parser.add_argument("--chunk-iterations", type=int, default=0)
    parser.add_argument("--split-angle-deg", type=float, default=45.0)
    parser.add_argument("--split-prop-wall-hub-register", action="store_true")
    parser.add_argument("--hub-wall-register-name", default="prop_hub_axis_cells")
    parser.add_argument("--hub-wall-register-radius-m", type=float, default=0.060)
    parser.add_argument("--hub-wall-register-axis-min-x-m", type=float, default=-0.12)
    parser.add_argument("--hub-wall-register-axis-max-x-m", type=float, default=0.12)
    parser.add_argument(
        "--domain-topology",
        choices=["auto", "full", "sector"],
        default="auto",
    )
    parser.add_argument(
        "--axial-flow-direction",
        choices=["minus-x-to-plus-x", "plus-x-to-minus-x"],
        default="minus-x-to-plus-x",
        help="Selects which axial cap is the inlet. The default preserves the original min-X inlet and max-X outlet convention.",
    )
    parser.add_argument("--sector-angle-deg", type=float, default=120.0)
    parser.add_argument("--no-improve-quality", action="store_true")
    parser.add_argument(
        "--velocity-formulation",
        choices=["absolute", "relative", "preserve"],
        default="absolute",
    )
    parser.add_argument(
        "--viscous-model",
        choices=["preserve", "sst", "realizable-ke", "laminar"],
        default="preserve",
    )
    parser.add_argument(
        "--pressure-velocity-coupling",
        choices=["preserve", "coupled", "simple", "simplec", "piso"],
        default="preserve",
    )
    parser.add_argument(
        "--pressure-scheme",
        choices=["preserve", "second-order", "presto"],
        default="preserve",
    )
    parser.add_argument(
        "--momentum-scheme",
        choices=["preserve", "first-order-upwind", "second-order-upwind"],
        default="preserve",
    )
    parser.add_argument(
        "--turbulence-scheme",
        choices=["preserve", "first-order-upwind", "second-order-upwind"],
        default="preserve",
    )
    parser.add_argument(
        "--implicit-bodyforce-treatment",
        choices=["preserve", "enable", "disable"],
        default="preserve",
    )
    parser.add_argument(
        "--courant-number",
        type=float,
        default=0.0,
        help="Optional coupled-solver Courant number for bounded startup/source-update diagnostics.",
    )
    parser.add_argument(
        "--p-v-explicit-pressure-relaxation",
        type=float,
        default=0.0,
        help="Optional active coupled-solver explicit pressure relaxation for bounded startup/source-update diagnostics.",
    )
    parser.add_argument(
        "--p-v-explicit-momentum-relaxation",
        type=float,
        default=0.0,
        help="Optional active coupled-solver explicit momentum relaxation for bounded startup/source-update diagnostics.",
    )
    parser.add_argument("--inlet-turbulence-intensity", type=float, default=0.05)
    parser.add_argument("--inlet-turbulence-viscosity-ratio", type=float, default=10.0)
    parser.add_argument("--outlet-backflow-turbulence-intensity", type=float, default=None)
    parser.add_argument("--outlet-backflow-turbulence-viscosity-ratio", type=float, default=None)
    parser.add_argument(
        "--outlet-backflow-direction-method",
        choices=["normal-to-boundary", "from-neighboring-cell"],
        default="normal-to-boundary",
    )
    parser.add_argument("--outlet-radial-equilibrium", action="store_true")
    parser.add_argument(
        "--farfield-boundary-type",
        choices=["symmetry", "pressure-outlet"],
        default="symmetry",
    )
    parser.add_argument(
        "--prop-wall-mode",
        choices=["relative-zero", "absolute-zero", "stationary", "skip"],
        default="relative-zero",
    )
    parser.add_argument(
        "--gearcase-wall-name-tokens",
        default="gearcase_wall,gearcase,nosecone,nose_cone",
        help="Comma-separated surface-name tokens that identify stationary gearcase/nose-cone walls for installed-prop load reporting.",
    )
    parser.add_argument("--skip-prop-wall-relative-motion", action="store_true")
    parser.add_argument("--skip-surface-moment-decomposition", action="store_true")
    parser.add_argument("--skip-native-force-moment-queries", action="store_true")
    parser.add_argument("--skip-velocity-triangle-audit", action="store_true")
    parser.add_argument("--skip-passage-field-sample-audit", action="store_true")
    parser.add_argument("--skip-wall-field-diagnostics", action="store_true")
    parser.add_argument("--skip-prop-wall-zone-reports", action="store_true")
    parser.add_argument("--skip-mesh-check-after-read-case-data", action="store_true")
    parser.add_argument("--fast-screening-reports", action="store_true")
    parser.add_argument("--skip-case-data-write", action="store_true")
    parser.add_argument("--repair-mesh-before-setup", action="store_true")
    args = parser.parse_args()
    if args.skip_prop_wall_relative_motion:
        args.prop_wall_mode = "skip"
    if args.outlet_backflow_turbulence_intensity is None:
        args.outlet_backflow_turbulence_intensity = args.inlet_turbulence_intensity
    if args.outlet_backflow_turbulence_viscosity_ratio is None:
        args.outlet_backflow_turbulence_viscosity_ratio = args.inlet_turbulence_viscosity_ratio

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    mesh_path = Path(args.mesh) if args.mesh else None
    input_case_data_path = Path(args.case_data) if args.case_data else None
    summary_path = run_dir / args.summary_name
    case_data_path = run_dir / "op_0057_mrf_smoke.cas.h5"

    n_rev_s = args.omega_rad_s / (2.0 * math.pi)
    inlet_velocity = (
        args.inlet_velocity_ms
        if args.inlet_velocity_ms is not None
        else args.advance_ratio * n_rev_s * args.diameter_m
    )

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "sourceMode": "case_data_restart" if input_case_data_path else "mesh_setup",
        "meshPath": str(mesh_path) if mesh_path else None,
        "meshExists": mesh_path.exists() if mesh_path else None,
        "meshBytes": mesh_path.stat().st_size if mesh_path and mesh_path.exists() else None,
        "inputCaseDataPath": str(input_case_data_path) if input_case_data_path else None,
        "inputCaseDataExists": input_case_data_path.exists() if input_case_data_path else None,
        "inputCaseDataBytes": input_case_data_path.stat().st_size if input_case_data_path and input_case_data_path.exists() else None,
        "caseDataPath": str(case_data_path),
        "productVersion": args.product_version,
        "operatingPointName": args.operating_point_name,
        "processorCount": args.processor_count,
        "diameterM": args.diameter_m,
        "advanceRatio": args.advance_ratio,
        "omegaRadS": args.omega_rad_s,
        "nRevS": n_rev_s,
        "inletVelocityMS": inlet_velocity,
        "inletVelocityOverrideMS": args.inlet_velocity_ms,
        "rho": args.rho,
        "iterations": args.iterations,
        "chunkIterations": args.chunk_iterations,
        "domainTopologyRequest": args.domain_topology,
        "axialFlowDirection": args.axial_flow_direction,
        "sectorAngleDeg": args.sector_angle_deg,
        "velocityFormulation": args.velocity_formulation,
        "viscousModelRequest": args.viscous_model,
        "pressureVelocityCouplingRequest": args.pressure_velocity_coupling,
        "pressureSchemeRequest": args.pressure_scheme,
        "momentumSchemeRequest": args.momentum_scheme,
        "implicitBodyforceTreatmentRequest": args.implicit_bodyforce_treatment,
        "courantNumberRequest": args.courant_number,
        "pVExplicitPressureRelaxationRequest": args.p_v_explicit_pressure_relaxation,
        "pVExplicitMomentumRelaxationRequest": args.p_v_explicit_momentum_relaxation,
        "inletTurbulenceIntensity": args.inlet_turbulence_intensity,
        "inletTurbulenceViscosityRatio": args.inlet_turbulence_viscosity_ratio,
        "outletBackflowTurbulenceIntensity": args.outlet_backflow_turbulence_intensity,
        "outletBackflowTurbulenceViscosityRatio": args.outlet_backflow_turbulence_viscosity_ratio,
        "outletBackflowDirectionMethod": args.outlet_backflow_direction_method,
        "outletRadialEquilibrium": args.outlet_radial_equilibrium,
        "farfieldBoundaryType": args.farfield_boundary_type,
        "propWallMode": args.prop_wall_mode,
        "gearcaseWallNameTokens": parse_name_tokens(args.gearcase_wall_name_tokens),
        "setPropWallRelativeMotion": args.prop_wall_mode == "relative-zero",
        "skipSurfaceMomentDecomposition": args.skip_surface_moment_decomposition,
        "skipNativeForceMomentQueries": args.skip_native_force_moment_queries,
        "skipVelocityTriangleAudit": args.skip_velocity_triangle_audit,
        "skipPassageFieldSampleAudit": args.skip_passage_field_sample_audit,
        "skipWallFieldDiagnostics": args.skip_wall_field_diagnostics,
        "skipPropWallZoneReports": args.skip_prop_wall_zone_reports,
        "fastScreeningReports": args.fast_screening_reports,
        "skipCaseDataWrite": args.skip_case_data_write,
        "repairMeshBeforeSetup": args.repair_mesh_before_setup,
        "steps": [],
        "errors": [],
        "warnings": [],
    }

    session = None
    try:
        if input_case_data_path:
            if not input_case_data_path.exists():
                raise FileNotFoundError(str(input_case_data_path))
        elif not mesh_path or not mesh_path.exists():
            raise FileNotFoundError(str(mesh_path))

        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")

        import ansys.fluent.core as pyfluent

        _, session = record(
            summary,
            "launch_fluent_solver",
            lambda: pyfluent.launch_fluent(
                product_version=args.product_version,
                mode="solver",
                dimension=3,
                precision="double",
                processor_count=args.processor_count,
                ui_mode="no_gui",
                cleanup_on_exit=True,
                start_transcript=True,
                cwd=str(run_dir),
                start_timeout=240,
            ),
            fatal=True,
        )
        record(summary, "get_fluent_version", lambda: summary.update({"fluentVersion": session.get_fluent_version()}))
        if input_case_data_path:
            record(
                summary,
                "read_existing_case_data",
                lambda: session.settings.file.read_case_data(file_name=str(input_case_data_path)),
                fatal=True,
            )
            if args.skip_mesh_check_after_read_case_data:
                skip_note = {
                    "step": "mesh_check_after_read_case_data",
                    "skipped": True,
                    "reason": "restart_integrity_probe",
                    "note": "Mesh check after read_case_data is skipped only to isolate a Fluent restart crash trigger. This does not release mesh quality or CFD physics.",
                }
                summary["meshCheckAfterReadCaseData"] = skip_note
                summary.setdefault("warnings", []).append(skip_note)
            else:
                record(summary, "mesh_check_after_read_case_data", lambda: session.settings.mesh.check())
            surfaces = get_surfaces(session)
            metrics = surface_metrics(session, surfaces)
            summary["surfaceMetrics"] = metrics
            zones = choose_boundary_zones(metrics, args.domain_topology, args.axial_flow_direction)
            zones = assign_gearcase_wall_groups_from_names(zones, metrics, args.gearcase_wall_name_tokens)
            if args.split_prop_wall_hub_register:
                evidence = {
                    "enabled": True,
                    "skipped": True,
                    "reason": "case_data_restart_has_existing_interfaces",
                    "sourcePropWalls": zones.get("propWalls") or [],
                    "note": "Face-zone separation after mesh-interface creation triggers Fluent's existing-grid-interface prompt and can invalidate the interface. Run hub splitting only during fresh mesh setup before creating interfaces.",
                }
                zones.setdefault("selectionEvidence", {})["hubAxisWallSplit"] = evidence
                summary.setdefault("warnings", []).append({"step": "hub_axis_wall_split", **evidence})
                zones = assign_stationary_installed_walls_from_repair(zones, metrics)
            summary["boundaryZoneMap"] = zones
            record(
                summary,
                "set_farfield_zone_type",
                lambda: session.settings.setup.boundary_conditions.set_zone_type(
                    zone_list=zones.get("farfieldZones", [zones["farfield"]]),
                    new_type="pressure-outlet" if args.farfield_boundary_type == "pressure-outlet" else "symmetry",
                ),
                fatal=True,
            )
            _, shadow_pair_coupling = record(
                summary,
                "set_all_rotor_stator_shadow_pairs_zone_type_interior",
                lambda: set_rotor_stator_shadow_pairs_to_interior(session, zones),
                fatal=bool(zones.get("rotorStatorInteriorShadowPairs")),
            )
            if shadow_pair_coupling and shadow_pair_coupling.get("mode") != "none":
                summary["rotorStatorCoupling"] = shadow_pair_coupling
            elif zones.get("selectionEvidence", {}).get("interfaceSelectionMode") == "interior_restart":
                summary["rotorStatorCoupling"] = {
                    "mode": "interior_restart",
                    "zones": [zones["rotatingInterface"]],
                }
        else:
            record(summary, "read_mesh_as_case", lambda: session.settings.file.read_case(file_name=str(mesh_path)), fatal=True)
            record(summary, "mesh_check_before_setup", lambda: session.settings.mesh.check())

            if args.repair_mesh_before_setup:
                record(summary, "repair_mesh_before_setup", lambda: session.settings.mesh.repair_improve.repair(), fatal=True)
                record(summary, "mesh_check_after_repair_before_setup", lambda: session.settings.mesh.check())

            if not args.no_improve_quality:
                record(summary, "improve_mesh_quality", lambda: session.settings.mesh.repair_improve.improve_quality())

            record(
                summary,
                "split_stationary_outer_wall_by_angle",
                lambda: session.settings.mesh.modify_zones.sep_face_zone_angle(
                    face_zone_name="stationary_fluid-solid:1",
                    angle=math.radians(args.split_angle_deg),
                    move_faces=True,
                ),
                fatal=True,
            )

            surfaces = get_surfaces(session)
            metrics = surface_metrics(session, surfaces)
            rotating_items = [
                item
                for item in metrics.items()
                if item[0].startswith("rotating_fluid-solid") and usable_surface_item(item)
            ]
            if len(rotating_items) < 2 and "rotating_fluid-solid:1" in metrics:
                record(
                    summary,
                    "split_rotating_boundary_by_angle",
                    lambda: session.settings.mesh.modify_zones.sep_face_zone_angle(
                        face_zone_name="rotating_fluid-solid:1",
                        angle=math.radians(args.split_angle_deg),
                        move_faces=True,
                    ),
                    fatal=True,
                )
                surfaces = get_surfaces(session)
                metrics = surface_metrics(session, surfaces)
            summary["surfaceMetrics"] = metrics
            zones = choose_boundary_zones(metrics, args.domain_topology, args.axial_flow_direction)
            zones = assign_gearcase_wall_groups_from_names(zones, metrics, args.gearcase_wall_name_tokens)
            if args.split_prop_wall_hub_register:
                summary["surfaceMetricsBeforeHubWallSplit"] = metrics
                zones, split_metrics = split_prop_wall_by_hub_axis_register(session, summary, zones, args, metrics)
                if split_metrics is not None:
                    metrics = split_metrics
                    summary["surfaceMetrics"] = metrics
                    summary["surfaceMetricsAfterHubWallSplit"] = metrics
                    zones = assign_gearcase_wall_groups_from_names(zones, metrics, args.gearcase_wall_name_tokens)
                    zones = assign_stationary_installed_walls_from_repair(zones, metrics)
            summary["boundaryZoneMap"] = zones

            bc = session.settings.setup.boundary_conditions
            record(summary, "set_inlet_zone_type", lambda: bc.set_zone_type(zone_list=[zones["inlet"]], new_type="velocity-inlet"), fatal=True)
            record(summary, "set_outlet_zone_type", lambda: bc.set_zone_type(zone_list=[zones["outlet"]], new_type="pressure-outlet"), fatal=True)
            record(
                summary,
                "set_farfield_zone_type",
                lambda: bc.set_zone_type(
                    zone_list=zones.get("farfieldZones", [zones["farfield"]]),
                    new_type="pressure-outlet" if args.farfield_boundary_type == "pressure-outlet" else "symmetry",
                ),
                fatal=True,
            )
            _, shadow_pair_coupling = record(
                summary,
                "set_all_rotor_stator_shadow_pairs_zone_type_interior",
                lambda: set_rotor_stator_shadow_pairs_to_interior(session, zones),
                fatal=bool(zones.get("rotorStatorInteriorShadowPairs")),
            )
            if shadow_pair_coupling and shadow_pair_coupling.get("mode") != "none":
                summary["rotorStatorCoupling"] = shadow_pair_coupling
            if zones.get("domainTopology") == "sector_periodic":
                _, sector_periodic = record(
                    summary,
                    "create_sector_periodic_interface",
                    lambda: create_sector_periodic_interface(session, summary, zones, args),
                    fatal=True,
                )
                summary["sectorPeriodicCoupling"] = sector_periodic

            record(
                summary,
                "pre_copy_normalize_fluid_zones_to_air",
                lambda: assign_material_to_fluid_zones(session, "air"),
                fatal=True,
            )
            record(summary, "copy_water_liquid", lambda: session.settings.setup.materials.database.copy_by_name(type="fluid", name="water-liquid"))
            record(
                summary,
                "assign_water_to_fluid_zones",
                lambda: assign_water_to_fluid_zones(session, "water-liquid"),
                fatal=True,
            )
            record(
                summary,
                "set_rotating_zone_mrf",
                lambda: set_operating_point(session, zones, args, inlet_velocity)["rotatingFrame"],
                fatal=True,
            )
            record(
                summary,
                "set_inlet_velocity",
                lambda: set_operating_point(session, zones, args, inlet_velocity)["inletMomentum"],
                fatal=True,
            )
            record(
                summary,
                "set_velocity_formulation",
                lambda: set_velocity_formulation(session, args.velocity_formulation),
                fatal=True,
            )
            record(
                summary,
                "set_viscous_model",
                lambda: set_viscous_model(session, args.viscous_model),
                fatal=True,
            )
            record(
                summary,
                "set_solution_method_variant",
                lambda: set_solution_method_variant(session, args),
                fatal=True,
            )
            record(
                summary,
                "set_p_v_explicit_relaxation",
                lambda: set_p_v_explicit_relaxation(
                    session,
                    args.p_v_explicit_pressure_relaxation,
                    args.p_v_explicit_momentum_relaxation,
                ),
                fatal=True,
            )
            record(
                summary,
                "set_courant_number",
                lambda: set_courant_number(session, args.courant_number),
                fatal=True,
            )
            record(
                summary,
                "set_inlet_turbulence",
                lambda: set_inlet_turbulence(session, zones, args),
            )
            record(
                summary,
                "set_outlet_pressure",
                lambda: set_outlet_pressure(session, zones, args),
                fatal=True,
            )
            record(
                summary,
                "set_outlet_turbulence",
                lambda: set_outlet_turbulence(session, zones, args),
            )
            if args.farfield_boundary_type == "pressure-outlet":
                record(
                    summary,
                    "set_farfield_pressure_outlet",
                    lambda: set_farfield_pressure_outlet(session, zones, args),
                    fatal=True,
                )
            if summary.get("rotorStatorCoupling", {}).get("mode") != "interior_shadow_pair":
                _, rotor_stator_coupling = record(
                    summary,
                    "auto_create_rotor_stator_interface",
                    lambda: create_rotor_stator_interface(session, summary, zones),
                    fatal=True,
                )
                summary["rotorStatorCoupling"] = rotor_stator_coupling

        if input_case_data_path:
            record(
                summary,
                "reapply_operating_point",
                lambda: set_operating_point(session, zones, args, inlet_velocity),
                fatal=True,
            )
            record(
                summary,
                "set_velocity_formulation",
                lambda: set_velocity_formulation(session, args.velocity_formulation),
                fatal=True,
            )
            record(
                summary,
                "set_viscous_model",
                lambda: set_viscous_model(session, args.viscous_model),
                fatal=True,
            )
            record(
                summary,
                "set_solution_method_variant",
                lambda: set_solution_method_variant(session, args),
                fatal=True,
            )
            record(
                summary,
                "set_p_v_explicit_relaxation",
                lambda: set_p_v_explicit_relaxation(
                    session,
                    args.p_v_explicit_pressure_relaxation,
                    args.p_v_explicit_momentum_relaxation,
                ),
                fatal=True,
            )
            record(
                summary,
                "set_courant_number",
                lambda: set_courant_number(session, args.courant_number),
                fatal=True,
            )
            record(
                summary,
                "set_inlet_turbulence",
                lambda: set_inlet_turbulence(session, zones, args),
            )
            record(
                summary,
                "set_outlet_turbulence",
                lambda: set_outlet_turbulence(session, zones, args),
            )
            if args.farfield_boundary_type == "pressure-outlet":
                record(
                    summary,
                    "set_farfield_pressure_outlet",
                    lambda: set_farfield_pressure_outlet(session, zones, args),
                    fatal=True,
                )

        record(
            summary,
            f"set_prop_wall_mode_{args.prop_wall_mode}",
            lambda: set_prop_wall_mode(
                session,
                zones,
                args.prop_wall_mode,
                capture_state=not args.fast_screening_reports,
            ),
            fatal=True,
        )
        record(
            summary,
            "set_stationary_installed_wall_mode_absolute-zero",
            lambda: set_stationary_installed_wall_mode(
                session,
                zones,
                capture_state=not args.fast_screening_reports,
            ),
            fatal=True,
        )

        if args.fast_screening_reports:
            summary["setupState"] = {
                "fastScreeningReports": True,
                "general": optional_value(summary, "setup_general_state", lambda: session.settings.setup.general.get_state()),
                "boundaryConditions": {"skipped": "fast_screening_reports"},
                "cellZoneConditions": {"skipped": "fast_screening_reports"},
                "meshInterfaces": optional_value(
                    summary,
                    "setup_mesh_interfaces_state",
                    lambda: session.settings.setup.mesh_interfaces.get_state(),
                ) or {},
                "models": optional_value(summary, "setup_models_state", lambda: session.settings.setup.models.get_state()),
                "solutionMethods": optional_value(
                    summary,
                    "setup_solution_methods_state",
                    lambda: session.settings.solution.methods.get_state(),
                ),
            }
        else:
            summary["setupState"] = {
                "general": session.settings.setup.general.get_state(),
                "boundaryConditions": session.settings.setup.boundary_conditions.get_state(),
                "cellZoneConditions": session.settings.setup.cell_zone_conditions.get_state(),
                "meshInterfaces": session.settings.setup.mesh_interfaces.get_state(),
                "models": session.settings.setup.models.get_state(),
                "solutionMethods": session.settings.solution.methods.get_state(),
            }
        record(summary, "mesh_check_after_setup", lambda: session.settings.mesh.check())
        _, material_gate = record(
            summary,
            "validate_fluid_zone_materials_after_setup",
            lambda: validate_fluid_zone_materials(session, "water-liquid"),
            fatal=True,
        )
        summary["fluidZoneMaterialGate"] = material_gate
        if not input_case_data_path:
            record(summary, "hybrid_initialize", lambda: session.settings.solution.initialization.hybrid_initialize(), fatal=True)

        final_reports = iterate_with_monitoring(session, summary, zones, args)
        summary["reports"] = final_reports
        if final_reports.get("coefficients"):
            summary["forceMomentCoefficients"] = final_reports["coefficients"]

        if args.skip_case_data_write:
            summary["caseDataWriteSkipped"] = True
            summary["caseDataExists"] = case_data_path.exists()
            summary["caseDataBytes"] = case_data_path.stat().st_size if case_data_path.exists() else 0
        else:
            record(summary, "write_case_data", lambda: session.settings.file.write_case_data(file_name=str(case_data_path)))
            summary["caseDataExists"] = case_data_path.exists()
            summary["caseDataBytes"] = case_data_path.stat().st_size if case_data_path.exists() else 0
        coupling_ok = bool(summary["setupState"]["meshInterfaces"].get("interface")) or (
            summary.get("rotorStatorCoupling", {}).get("mode")
            in {"interior_shadow_pair", "interior_restart", "nonconformal_interface_pairs"}
        )
        expected_periodic_count = len(zones.get("periodicPairs") or [])
        created_periodic_count = len((summary.get("sectorPeriodicCoupling") or {}).get("created") or [])
        existing_periodic_count = existing_sector_periodic_count(summary["setupState"], zones)
        summary["sectorPeriodicRestartEvidence"] = {
            "expectedPeriodicCount": expected_periodic_count,
            "createdPeriodicCount": created_periodic_count,
            "existingPeriodicCount": existing_periodic_count,
        }
        sector_ok = zones.get("domainTopology") != "sector_periodic" or (
            max(created_periodic_count, existing_periodic_count) >= max(1, expected_periodic_count)
        )
        output_ok = summary["caseDataExists"] or args.skip_case_data_write
        material_ok = bool((summary.get("fluidZoneMaterialGate") or {}).get("pass"))
        summary["success"] = bool(not summary["errors"] and coupling_ok and sector_ok and output_ok and material_ok)
        return 0 if summary["success"] else 1
    except Exception:
        summary["fatalTrace"] = traceback.format_exc()
        return 1
    finally:
        if session is not None:
            record(summary, "exit_fluent", lambda: session.exit())
        summary["caseDataExists"] = case_data_path.exists()
        summary["caseDataBytes"] = case_data_path.stat().st_size if case_data_path.exists() else 0
        summary["transcripts"] = [
            {"path": str(item), "textTail": read_text(item, 20000)[-12000:]}
            for item in sorted(run_dir.glob("*.trn"))
        ]
        write_summary(summary, summary_path)


if __name__ == "__main__":
    raise SystemExit(main())

