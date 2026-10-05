"""Locate worst-quality hexahedra in a TurboGrid CGNS export (read via VTK).

Computes, per hexahedron: min/max quad-face interior angle and edge-length ratio (max/min of the
12 edges). Validated against TurboGrid's own ALL-domain statistics before the locations are trusted.
Run with a Python that has numpy + vtk (the PyTurboGrid venv on DualEPYC).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy

FACES = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def blocks(obj, prefix=""):
    if obj.IsA("vtkMultiBlockDataSet"):
        for i in range(obj.GetNumberOfBlocks()):
            name = obj.GetMetaData(i).Get(vtk.vtkCompositeDataSet.NAME()) or str(i)
            yield from blocks(obj.GetBlock(i), f"{prefix}/{name}")
    elif obj is not None:
        yield prefix, obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cgns")
    ap.add_argument("--out", required=True)
    ap.add_argument("--top", type=int, default=12)
    args = ap.parse_args()
    r = vtk.vtkCGNSReader()
    r.SetFileName(args.cgns)
    r.UpdateInformation()
    r.EnableAllBases()
    r.EnableAllFamilies()
    r.Update()
    out = {"blocks": [], "top": args.top}
    allrec = []  # (metric arrays per block)
    for name, grid in blocks(r.GetOutput()):
        if not grid.IsA("vtkUnstructuredGrid"):
            out["blocks"].append({"name": name, "type": grid.GetClassName(), "cells": grid.GetNumberOfCells(), "skipped": True})
            continue
        types = vtk_to_numpy(grid.GetCellTypesArray())
        pts = vtk_to_numpy(grid.GetPoints().GetData()).astype(np.float64)
        conn = vtk_to_numpy(grid.GetCells().GetConnectivityArray()).astype(np.int64)
        offs = vtk_to_numpy(grid.GetCells().GetOffsetsArray()).astype(np.int64)
        hexmask = types == vtk.VTK_HEXAHEDRON
        out["blocks"].append({"name": name, "cells": int(len(types)), "hex": int(hexmask.sum())})
        if not hexmask.any():
            continue
        starts = offs[:-1][hexmask]
        ids = conn[starts[:, None] + np.arange(8)[None, :]]
        P = pts[ids]  # (n, 8, 3)
        # edge length ratio
        e = np.stack([np.linalg.norm(P[:, b] - P[:, a], axis=1) for a, b in EDGES], axis=1)
        elr = e.max(axis=1) / np.maximum(e.min(axis=1), 1e-300)
        # face angles
        minfa = np.full(len(P), 1e9)
        maxfa = np.zeros(len(P))
        for f in FACES:
            for k in range(4):
                a, b, c = P[:, f[k - 1]], P[:, f[k]], P[:, f[(k + 1) % 4]]
                u, v = a - b, c - b
                cosang = (u * v).sum(1) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-300)
                ang = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
                minfa = np.minimum(minfa, ang)
                maxfa = np.maximum(maxfa, ang)
        cen = P.mean(axis=1)
        allrec.append((name, np.flatnonzero(hexmask), cen, elr, minfa, maxfa, P))
    if not allrec:
        out["error"] = "no hexahedra found"
        Path(args.out).write_text(json.dumps(out, indent=2))
        return 1
    cen = np.vstack([a[2] for a in allrec])
    elr = np.concatenate([a[3] for a in allrec])
    minfa = np.concatenate([a[4] for a in allrec])
    maxfa = np.concatenate([a[5] for a in allrec])
    bname = np.concatenate([[a[0]] * len(a[3]) for a in allrec])
    out["totals"] = {
        "hex_cells": int(len(elr)),
        "min_face_angle_deg": float(minfa.min()),
        "max_face_angle_deg": float(maxfa.max()),
        "edge_length_ratio_max": float(elr.max()),
        "bbox_min": cen.min(axis=0).tolist(),
        "bbox_max": cen.max(axis=0).tolist(),
        "radius_max": float(np.hypot(cen[:, 0], cen[:, 1]).max()),
    }
    rad = np.hypot(cen[:, 0], cen[:, 1])
    theta = np.degrees(np.arctan2(cen[:, 1], cen[:, 0]))

    def top(metric, values, largest):
        idx = np.argsort(-values if largest else values)[: args.top]
        return [
            {
                "value": float(values[i]),
                "block": str(bname[i]),
                "centroid_xyz": cen[i].tolist(),
                "radius": float(rad[i]),
                "theta_deg": float(theta[i]),
                "axial_z": float(cen[i, 2]),
                "min_face_angle": float(minfa[i]),
                "max_face_angle": float(maxfa[i]),
                "edge_ratio": float(elr[i]),
            }
            for i in idx
        ]

    out["worst_min_face_angle"] = top("minfa", minfa, False)
    out["worst_max_face_angle"] = top("maxfa", maxfa, True)
    out["worst_edge_ratio"] = top("elr", elr, True)
    # cluster summary: how many of the worst 200 cells (by min face angle) fall in each 1/20 radius / axial bin
    sel = np.argsort(minfa)[:200]
    out["worst200_minfa_radius_range"] = [float(rad[sel].min()), float(rad[sel].max())]
    out["worst200_minfa_z_range"] = [float(cen[sel, 2].min()), float(cen[sel, 2].max())]
    out["worst200_minfa_theta_range"] = [float(theta[sel].min()), float(theta[sel].max())]
    out["worst200_minfa_blocks"] = {str(k): int((bname[sel] == k).sum()) for k in set(bname[sel])}
    Path(args.out).write_text(json.dumps(out, indent=2))
    print(json.dumps(out["totals"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
