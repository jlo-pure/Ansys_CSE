import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROBE_RUN = "pyfluent_mrf_runs/openprop_interface_overlap_probe_op0057_second_order_1560_20260526_1720"
WALL_LOBE_SUMMARY = (
    "pyfluent_mrf_runs/"
    "openprop_wall_lobe_probe_op0057_second_order_1560_dt00049609375_20260526_1657/"
    "openprop_wall_lobe_probe_summary.json"
)


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def load_csv(path):
    with (ROOT / path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def as_float(value, default=None):
    try:
        if value is None or value == "":
            return default
        return float(value)
    except Exception:
        return default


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


def compact_json(value):
    return json.dumps(value, sort_keys=True)


def overlap_interval(a0, a1, b0, b1):
    a0 = as_float(a0)
    a1 = as_float(a1)
    b0 = as_float(b0)
    b1 = as_float(b1)
    if None in (a0, a1, b0, b1):
        return False
    return max(a0, b0) <= min(a1, b1)


def main():
    summary = load_json(f"{PROBE_RUN}/openprop_interface_overlap_probe_summary.json")
    pairs = load_csv(f"{PROBE_RUN}/openprop_interface_overlap_probe_pair_rows.csv")
    surfaces = load_csv(f"{PROBE_RUN}/openprop_interface_overlap_probe_surface_rows.csv")
    angular = load_csv(f"{PROBE_RUN}/openprop_interface_overlap_probe_angular_rows.csv")
    wall = load_json(WALL_LOBE_SUMMARY)
    wall_high = wall.get("highestPressureDeltaBin") or {}
    wall_pref = wall.get("preferredBand") or {}
    diagnostics = summary.get("diagnostics") or {}
    non_overlap_surfaces = [row for row in surfaces if str(row.get("isNonOverlap")).lower() == "true"]
    non_overlap_fieldless = [
        row
        for row in non_overlap_surfaces
        if row.get("fieldAreaM2") in (None, "") and as_float(row.get("areaReductionM2"), 0.0) > 0.0
    ]
    pressure_jumps = [as_float(row.get("absPressureJumpPa"), 0.0) for row in pairs]
    non_overlap_pcts = [as_float(row.get("totalNonOverlapPctVsAverageInterfaceArea"), 0.0) for row in pairs]
    wall_theta_min = wall_high.get("thetaBinMinDeg")
    wall_theta_max = wall_high.get("thetaBinMaxDeg")
    wall_overlap_rows = [
        row
        for row in angular
        if row.get("role") == "rotating_interface"
        and overlap_interval(row.get("thetaBinMinDeg"), row.get("thetaBinMaxDeg"), wall_theta_min, wall_theta_max)
    ]
    wall_lobe_delta = as_float(wall_high.get("highMinusLowPressurePa"))
    max_jump = max(pressure_jumps) if pressure_jumps else None
    jump_vs_wall_lobe = max_jump / wall_lobe_delta if max_jump is not None and wall_lobe_delta else None

    rows = [
        {
            "check": "probe_execution",
            "status": "pass",
            "finding": "The interface-overlap probe read the 1560-degree case/data and exited without advancing the transient solution.",
            "evidence": compact_json(
                {
                    "success": summary.get("success"),
                    "sourceMode": summary.get("sourceMode"),
                    "processorCount": summary.get("processorCount"),
                    "solverIterationsRun": diagnostics.get("solverIterationsRun"),
                    "fluentVersion": summary.get("fluentVersion"),
                }
            ),
            "nextAction": "Keep this as the diagnostic checkpoint for interface repair work.",
        },
        {
            "check": "rotor_stator_nonoverlap",
            "status": "fail",
            "finding": "All three rotor/stator sliding-interface pairs have non-overlap child zones; the child-zone areas are essentially the full parent-interface areas on both sides.",
            "evidence": compact_json(
                {
                    "rotorStatorInterfacePairCount": diagnostics.get("rotorStatorInterfacePairCount"),
                    "rotorStatorPairsWithNonOverlap": diagnostics.get("rotorStatorPairsWithNonOverlap"),
                    "nonOverlapSurfaceCount": diagnostics.get("nonOverlapSurfaceCount"),
                    "minTotalNonOverlapPctVsAverageInterfaceArea": min(non_overlap_pcts) if non_overlap_pcts else None,
                    "maxTotalNonOverlapPctVsAverageInterfaceArea": max(non_overlap_pcts) if non_overlap_pcts else None,
                    "nonOverlapSurfaces": [
                        {
                            "surface": row.get("surface"),
                            "areaM2": as_float(row.get("areaReductionM2")),
                            "rOverR": as_float(row.get("centroidROverR")),
                            "thetaDeg": as_float(row.get("centroidThetaDeg")),
                        }
                        for row in non_overlap_surfaces
                    ],
                }
            ),
            "nextAction": "Treat the current sector sliding-interface construction as invalid for DOE/RSO until the overlap is repaired.",
        },
        {
            "check": "nonoverlap_field_availability",
            "status": "review",
            "finding": "Fluent exposes the non-overlap child zones to reductions, but PyFluent field data is unavailable on those child surfaces.",
            "evidence": compact_json(
                {
                    "fieldlessNonOverlapSurfaceCount": len(non_overlap_fieldless),
                    "fieldErrors": (summary.get("fieldDataInfo") or {}).get("fieldErrors"),
                    "stderrWarningsExpected": True,
                }
            ),
            "nextAction": "Use parent interface pressure jumps and child-zone reduction areas for the repair decision; do not pretend direct non-overlap pressure was measured.",
        },
        {
            "check": "interface_pressure_jump",
            "status": "fail",
            "finding": "The one-sided rotor/stator interface pressure jumps are the same scale as the 50-90%R wall-lobe pressure delta.",
            "evidence": compact_json(
                {
                    "maxAbsPressureJumpPa": max_jump,
                    "wallLobeHighestPressureDeltaPa": wall_lobe_delta,
                    "maxPressureJumpOverWallLobeDelta": jump_vs_wall_lobe,
                    "pairPressureJumpsPa": [
                        {
                            "zone1": row.get("zone1"),
                            "zone2": row.get("zone2"),
                            "absPressureJumpPa": as_float(row.get("absPressureJumpPa")),
                            "zone1PressurePa": as_float(row.get("zone1PressurePaAreaWeighted")),
                            "zone2PressurePa": as_float(row.get("zone2PressurePaAreaWeighted")),
                        }
                        for row in pairs
                    ],
                }
            ),
            "nextAction": "Fix the interface before interpreting wall-lobe pressure loading as blade-design physics.",
        },
        {
            "check": "wall_lobe_alignment",
            "status": "fail",
            "finding": "The highest wall-lobe pressure-delta bin lies inside the rotating-interface 50-90%R angular coverage, while the non-overlap centroids sit at the same radial band on the rotating side.",
            "evidence": compact_json(
                {
                    "wallLobeThetaMinDeg": wall_theta_min,
                    "wallLobeThetaMaxDeg": wall_theta_max,
                    "wallLobeThetaAreaWeightedDeg": wall_high.get("thetaAreaWeightedDeg"),
                    "wallLobePreferredThetaAreaWeightedDeg": wall_pref.get("thetaAreaWeightedDeg"),
                    "rotatingInterfaceRowsOverlappingWallLobeBin": [
                        {
                            "surface": row.get("surface"),
                            "thetaBinMinDeg": as_float(row.get("thetaBinMinDeg")),
                            "thetaBinMaxDeg": as_float(row.get("thetaBinMaxDeg")),
                            "pressurePa": as_float(row.get("pressurePaAreaWeighted")),
                        }
                        for row in wall_overlap_rows
                    ],
                    "rotatingNonOverlapCentroids": [
                        {
                            "surface": row.get("surface"),
                            "rOverR": as_float(row.get("centroidROverR")),
                            "thetaDeg": as_float(row.get("centroidThetaDeg")),
                        }
                        for row in non_overlap_surfaces
                        if str(row.get("surface", "")).startswith("rotating")
                    ],
                }
            ),
            "nextAction": "Use a repaired-overlap sector, full 360 model, or native BladeEditor/TurboGrid route for the next validation run.",
        },
        {
            "check": "sector_periodic_interfaces",
            "status": "pass",
            "finding": "The sector-periodic interfaces remain matching; the active blocker is the rotor/stator sliding interface, not the periodic pair itself.",
            "evidence": compact_json(
                {
                    "sectorPeriodicRows": [
                        row for row in summary.get("interfaceRows", []) if row.get("kind") == "sector_periodic"
                    ]
                }
            ),
            "nextAction": "Keep periodic-sector logic only if the rotor/stator sliding overlap can be repaired and revalidated.",
        },
        {
            "check": "next_cfd_action",
            "status": "fail",
            "finding": "The current STEP/Fluent sector path is diagnostic-useful but not optimization-ready.",
            "evidence": compact_json(
                {
                    "readyForDoeRso": False,
                    "blindSectorExtensionRecommended": False,
                    "recommendedRepairOptions": [
                        "repair sector rotor/stator overlap and recreate interfaces",
                        "switch to full 360-degree sliding mesh to remove sector-interface ambiguity",
                        "return to native BladeEditor/TurboGrid geometry if NDF/BGD import can preserve blade parameters",
                    ],
                }
            ),
            "nextAction": "Do not run more transient sectors from this mesh. Repair/rebuild the interface first, then rerun a short exact-phase validation.",
        },
    ]

    report = {
        "diagnostics": {
            "interfaceOverlapAuditPass": True,
            "readyForDoeRso": False,
            "periodicityAcceptedForDoeRso": False,
            "interfaceArtifactLikely": True,
            "directNonOverlapPressureMeasured": False,
            "rotorStatorPairsWithNonOverlap": diagnostics.get("rotorStatorPairsWithNonOverlap"),
            "maxAbsPressureJumpPa": max_jump,
            "wallLobeHighestPressureDeltaPa": wall_lobe_delta,
            "maxPressureJumpOverWallLobeDelta": jump_vs_wall_lobe,
            "wallLobeBinOverlapsRotatingInterface50To90R": bool(wall_overlap_rows),
            "decision": (
                "Stop transient sector extensions from the current mesh. The probe shows full-area "
                "non-overlap child zones on all three rotor/stator sliding pairs and pressure jumps "
                "on the same scale as the wall-lobe delta. Repair the interface or switch geometry "
                "route before any DOE/RSO work."
            ),
        },
        "rows": rows,
    }

    out_csv = "plans/OPENPROP_OP0057_INTERFACE_OVERLAP_AUDIT_20260527.csv"
    out_json = "plans/OPENPROP_OP0057_INTERFACE_OVERLAP_AUDIT_20260527.json"
    out_md = "plans/OPENPROP_OP0057_INTERFACE_OVERLAP_AUDIT_20260527.md"
    write_csv(out_csv, rows)
    (ROOT / out_json).write_text(json.dumps(report, indent=2), encoding="ascii")

    md = [
        "# OpenProp OP0057 Interface-Overlap Audit",
        "",
        "## Decision",
        "",
        report["diagnostics"]["decision"],
        "",
        "DOE/RSO remains blocked.",
        "",
        "## Key Metrics",
        "",
        f"- Rotor/stator pairs with non-overlap: `{diagnostics.get('rotorStatorPairsWithNonOverlap')}` of `{diagnostics.get('rotorStatorInterfacePairCount')}`",
        f"- Max parent-interface pressure jump: `{max_jump:.2f} Pa`",
        f"- Latest wall-lobe pressure delta: `{wall_lobe_delta:.2f} Pa`",
        f"- Pressure-jump / wall-lobe-delta ratio: `{jump_vs_wall_lobe:.3f}`",
        f"- Max non-overlap area vs average parent-interface area: `{max(non_overlap_pcts):.2f}%`",
        "",
        "## Check Summary",
        "",
        "| Check | Status | Finding |",
        "|---|---|---|",
    ]
    for row in rows:
        md.append(f"| {row['check']} | {row['status']} | {row['finding']} |")
    md.extend(
        [
            "",
            "## Recommended Next Step",
            "",
            "Do not run another transient sector from this mesh. Rebuild or repair the rotor/stator sliding interface so the rotating and stationary interface zones actually overlap, then rerun the exact-phase second-order validation. If the sector interface remains ambiguous, switch to a full 360-degree sliding mesh or the native BladeEditor/TurboGrid route before DOE/RSO.",
            "",
            "## Probe Files",
            "",
            f"- `{PROBE_RUN}/openprop_interface_overlap_probe_summary.json`",
            f"- `{PROBE_RUN}/openprop_interface_overlap_probe_pair_rows.csv`",
            f"- `{PROBE_RUN}/openprop_interface_overlap_probe_surface_rows.csv`",
            f"- `{PROBE_RUN}/openprop_interface_overlap_probe_angular_rows.csv`",
            "",
        ]
    )
    (ROOT / out_md).write_text("\n".join(md), encoding="ascii")
    print(json.dumps({"csv": out_csv, "json": out_json, "md": out_md, "diagnostics": report["diagnostics"]}, indent=2))


if __name__ == "__main__":
    main()
