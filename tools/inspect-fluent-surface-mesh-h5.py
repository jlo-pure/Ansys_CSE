import argparse
import csv
import json
from pathlib import Path

import h5py
import numpy as np


def split_names(raw):
    if raw is None:
        return []
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="replace")
    elif hasattr(raw, "shape"):
        items = raw.reshape(-1)
        text = ";".join(
            item.decode("utf-8", errors="replace") if isinstance(item, bytes) else str(item)
            for item in items
        )
    else:
        text = str(raw)
    return [item for item in text.split(";") if item]


def polygon_area(points):
    if len(points) < 3:
        return 0.0
    p0 = points[0]
    area = 0.0
    for index in range(1, len(points) - 1):
        area += 0.5 * float(np.linalg.norm(np.cross(points[index] - p0, points[index + 1] - p0)))
    return area


def area_weighted(values, weights):
    mask = np.isfinite(values) & np.isfinite(weights) & (weights > 0.0)
    if not mask.any():
        return None
    return float(np.average(values[mask], weights=weights[mask]))


def build_node_lookup(handle):
    coords_group = handle["meshes/1/nodes/coords"]
    coords_keys = sorted(coords_group.keys(), key=lambda value: int(value) if str(value).isdigit() else str(value))
    coords_blocks = [coords_group[key][()] for key in coords_keys]
    all_coords = np.vstack(coords_blocks) if coords_blocks else np.zeros((0, 3), dtype=float)

    topo_path = "meshes/1/nodes/zoneTopology"
    if topo_path not in handle:
        lookup = np.full((len(all_coords) + 1, 3), np.nan, dtype=float)
        if len(all_coords):
            lookup[1:, :] = all_coords
        return all_coords, lookup

    topo = handle[topo_path]
    min_ids = topo["minId"][()]
    max_ids = topo["maxId"][()]
    max_node_id = int(np.max(max_ids)) if len(max_ids) else len(all_coords)
    lookup = np.full((max_node_id + 1, 3), np.nan, dtype=float)
    for index, block in enumerate(coords_blocks):
        if index < len(min_ids):
            start = int(min_ids[index])
            stop = start + len(block)
            lookup[start:stop, :] = block
        else:
            start = int(np.where(np.isfinite(lookup[:, 0]))[0][-1] + 1) if np.isfinite(lookup[:, 0]).any() else 1
            lookup[start : start + len(block), :] = block
    return all_coords, lookup


def classify(row, target_radius_m, hub_radius_m):
    if row["areaM2"] <= 0.0:
        return "empty"
    if row["radiusMaxM"] < 1.25 * hub_radius_m and row["radiusAreaWeightedM"] < 1.15 * hub_radius_m:
        return "hub_like"
    if row["radiusMaxM"] > 0.85 * target_radius_m and row["radiusP95M"] > 0.70 * target_radius_m:
        return "blade_or_mixed_prop_like"
    if row["radiusMaxM"] > 0.55 * target_radius_m:
        return "mid_radius_prop_like"
    return "unclassified_wall"


def inspect_mesh(mesh_h5, target_radius_m, hub_radius_m):
    rows = []
    with h5py.File(mesh_h5, "r") as handle:
        coords, coord_by_node_id = build_node_lookup(handle)
        raw_radius = np.sqrt(coords[:, 1] ** 2 + coords[:, 2] ** 2)
        max_radius_raw = float(np.nanmax(raw_radius)) if raw_radius.size else 0.0
        ratio_m = abs(max_radius_raw - target_radius_m) / max(target_radius_m, 1.0e-12)
        ratio_mm = abs(max_radius_raw * 0.001 - target_radius_m) / max(target_radius_m, 1.0e-12)
        scale_to_m = 0.001 if ratio_mm < ratio_m else 1.0

        topo = handle["meshes/1/faces/zoneTopology"]
        zone_ids = topo["id"][()]
        min_ids = topo["minId"][()]
        max_ids = topo["maxId"][()]
        names = split_names(topo["name"][()])

        for zone_index, zone_id in enumerate(zone_ids, start=1):
            nnodes = handle[f"meshes/1/faces/nodes/{zone_index}/nnodes"][()]
            flat_nodes = handle[f"meshes/1/faces/nodes/{zone_index}/nodes"][()]
            offset = 0
            centroids = []
            areas = []
            for node_count in nnodes:
                face_node_ids = flat_nodes[offset : offset + int(node_count)].astype(int)
                offset += int(node_count)
                if np.any(face_node_ids >= len(coord_by_node_id)):
                    raise IndexError(
                        f"Face node id exceeds lookup: max face id {int(np.max(face_node_ids))}, "
                        f"lookup length {len(coord_by_node_id)}"
                    )
                points = coord_by_node_id[face_node_ids] * scale_to_m
                if not np.isfinite(points).all():
                    raise ValueError(f"Missing coordinates for face node ids in zone {zone_id}")
                centroids.append(points.mean(axis=0))
                areas.append(polygon_area(points))

            centroids = np.asarray(centroids)
            areas = np.asarray(areas)
            radius = np.sqrt(centroids[:, 1] ** 2 + centroids[:, 2] ** 2)
            area_sum = float(np.sum(areas))
            row = {
                "zoneIndex": zone_index,
                "zoneId": int(zone_id),
                "name": names[zone_index - 1] if zone_index - 1 < len(names) else str(zone_id),
                "minFaceId": int(min_ids[zone_index - 1]),
                "maxFaceId": int(max_ids[zone_index - 1]),
                "faceCount": int(len(centroids)),
                "areaM2": area_sum,
                "xMinM": float(np.min(centroids[:, 0])),
                "xMaxM": float(np.max(centroids[:, 0])),
                "yMinM": float(np.min(centroids[:, 1])),
                "yMaxM": float(np.max(centroids[:, 1])),
                "zMinM": float(np.min(centroids[:, 2])),
                "zMaxM": float(np.max(centroids[:, 2])),
                "radiusMinM": float(np.min(radius)),
                "radiusP05M": float(np.percentile(radius, 5)),
                "radiusP50M": float(np.percentile(radius, 50)),
                "radiusP95M": float(np.percentile(radius, 95)),
                "radiusMaxM": float(np.max(radius)),
                "radiusAreaWeightedM": area_weighted(radius, areas),
                "radiusMaxOverTarget": float(np.max(radius) / target_radius_m),
                "radiusAreaWeightedOverTarget": (
                    float(area_weighted(radius, areas) / target_radius_m)
                    if area_weighted(radius, areas) is not None
                    else None
                ),
                "radiusMaxOverHub": float(np.max(radius) / hub_radius_m),
            }
            row["classification"] = classify(row, target_radius_m, hub_radius_m)
            rows.append(row)

    return {
        "source": str(mesh_h5),
        "coordinateScaleToM": scale_to_m,
        "maxRadiusRaw": max_radius_raw,
        "targetRadiusM": target_radius_m,
        "targetHubRadiusM": hub_radius_m,
        "rows": rows,
        "labelGate": {
            "passForSeparateBladeHubWalls": bool(
                any(row["classification"] == "hub_like" for row in rows)
                and any(row["classification"] == "blade_or_mixed_prop_like" for row in rows)
            )
        },
    }


def write_csv(path, rows):
    columns = []
    for row in rows:
        for key in row.keys():
            if key not in columns:
                columns.append(key)
    with path.open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mesh-h5", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--stem", default="fluent_surface_mesh_zone_metrics")
    parser.add_argument("--target-radius-mm", type=float, default=190.5)
    parser.add_argument("--target-hub-radius-mm", type=float, default=57.15)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = inspect_mesh(
        Path(args.mesh_h5),
        target_radius_m=args.target_radius_mm * 0.001,
        hub_radius_m=args.target_hub_radius_mm * 0.001,
    )
    decision = (
        "STEP mesh separates blade-like and hub-like wall zones."
        if summary["labelGate"]["passForSeparateBladeHubWalls"]
        else "STEP mesh does not separate blade and hub wall zones."
    )
    summary["labelGate"]["decision"] = decision
    json_path = output_dir / f"{args.stem}.json"
    csv_path = output_dir / f"{args.stem}.csv"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_csv(csv_path, summary["rows"])
    print(json.dumps({"json": str(json_path), "csv": str(csv_path), "decision": decision}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
