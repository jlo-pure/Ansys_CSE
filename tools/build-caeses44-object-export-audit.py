#!/usr/bin/env python3
"""Build the CAESES 4.4 object export audit for the 15x23p propeller."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(r"C:\AI_projects\Ansys_CSE")
RUN_DIR = ROOT / "caeses_runs" / "caeses44_15x23p_object_export_probe_20260527_0228"
SUMMARY_PATH = RUN_DIR / "object_export_probe_summary.json"
OUT_STEM = ROOT / "plans" / "CAESES44_15X23P_OBJECT_EXPORT_AUDIT_20260527"

NUMBER_RE = re.compile(r"[-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?")


def load_summary(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, list):
        raise TypeError(f"Expected list in {path}")
    return [row for row in data if isinstance(row, dict)]


def color_key_from_line(line: str) -> str | None:
    values = [float(value) for value in NUMBER_RE.findall(line)]
    if len(values) < 4:
        return None
    rgb = tuple(round(value * 255) for value in values[-3:])
    return f"{rgb[0]}.{rgb[1]}.{rgb[2]}"


def sat_metrics(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    points: list[tuple[float, float, float]] = []
    colors: dict[str, int] = {}
    body_count = 0
    face_count = 0
    rgb_count = 0

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if re.search(r"^-?\d+\s+body\b", line):
            body_count += 1
        if re.search(r"^-?\d+\s+face\b", line):
            face_count += 1
        if "rgb_color-st-attrib" in line:
            rgb_count += 1
            color_key = color_key_from_line(line)
            if color_key:
                colors[color_key] = colors.get(color_key, 0) + 1

        tokens = NUMBER_RE.findall(line)
        values = [float(token) for token in tokens]
        if 3 <= len(values) <= 4 and not any(abs(value) > 10000 for value in values[:3]):
            if any("." in token or "e" in token.lower() for token in tokens[:3]):
                points.append((values[0], values[1], values[2]))

    extents = None
    if points:
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        zs = [point[2] for point in points]
        extents = {
            "xMin": min(xs),
            "xMax": max(xs),
            "yMin": min(ys),
            "yMax": max(ys),
            "zMin": min(zs),
            "zMax": max(zs),
            "rMax": max(math.hypot(point[0], point[1]) for point in points),
            "pointLikeRows": len(points),
        }

    return {
        "localPath": str(path),
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bodyEntityCount": body_count,
        "faceEntityCount": face_count,
        "rgbAttribCount": rgb_count,
        "colors": dict(sorted(colors.items())),
        "heuristicExtents": extents,
    }


def local_sat_for(row: dict[str, Any]) -> Path | None:
    safe = str(row.get("safe", ""))
    sats = row.get("sats", [])
    if not safe or not isinstance(sats, list) or not sats:
        return None
    first = sats[0]
    if not isinstance(first, dict):
        return None
    remote_name = Path(str(first.get("FullName", ""))).name
    if not remote_name:
        return None
    candidate = RUN_DIR / safe / remote_name
    return candidate if candidate.exists() else None


def classify(row: dict[str, Any], metrics: dict[str, Any] | None) -> tuple[str, str]:
    object_name = str(row.get("object", ""))
    if not metrics:
        return "FAIL", "Object path did not resolve or produced no SAT."
    if object_name == "|02_solid|final":
        return "PASS", "Full 15x23p final prop SAT; still lacks preserved Fluent wall labels."
    if object_name == "|02_solid|hub":
        return "INFO", "Hub is separately exportable and may be useful for multipart wall identity repair."
    if object_name == "|01_blade|blade":
        return "INFO", "Single blade surface is exportable but appears normalized, not the finished full-scale blade assembly."
    return "INFO", "Object exported, but it is not yet classified as a final CFD handoff component."


def md_cell(value: Any) -> str:
    return str(value if value is not None else "").replace("|", "\\|")


def main() -> int:
    rows = load_summary(SUMMARY_PATH)
    audits: list[dict[str, Any]] = []

    for row in rows:
        sat_path = local_sat_for(row)
        metrics = sat_metrics(sat_path) if sat_path else None
        status, decision = classify(row, metrics)
        audits.append(
            {
                "object": row.get("object"),
                "safe": row.get("safe"),
                "status": status,
                "satCount": row.get("satCount"),
                "durationSec": row.get("durationSec"),
                "decision": decision,
                "metrics": metrics,
                "stdoutTail": row.get("stdoutTail", ""),
                "stderrTail": row.get("stderrTail", ""),
            }
        )

    final_metrics = next((item["metrics"] for item in audits if item["object"] == "|02_solid|final"), None)
    hub_metrics = next((item["metrics"] for item in audits if item["object"] == "|02_solid|hub"), None)
    blade_metrics = next((item["metrics"] for item in audits if item["object"] == "|01_blade|blade"), None)

    diagnostics = {
        "auditGeneratedUtc": datetime.now(timezone.utc).isoformat(),
        "runDir": str(RUN_DIR),
        "sourceSummary": str(SUMMARY_PATH),
        "successfulExportObjects": [item["object"] for item in audits if item["metrics"]],
        "failedExportObjects": [item["object"] for item in audits if not item["metrics"]],
        "finalSatRMaxMm": final_metrics.get("heuristicExtents", {}).get("rMax") if final_metrics else None,
        "targetRadiusMm": 190.5,
        "hubSeparatelyExportable": hub_metrics is not None,
        "bladeSeparatelyExportable": blade_metrics is not None,
        "bladeAppearsNormalized": (
            bool(blade_metrics)
            and (blade_metrics.get("heuristicExtents") or {}).get("rMax", 999) < 2.0
        ),
        "objectExportRepairPath": (
            "Use the final 15x23p SAT as the dimensional baseline, then repair wall identity by "
            "custom-named CAESES colors on the final BRep or a deliberate multipart final export."
        ),
        "readyForMrfSmoke": False,
    }

    OUT_STEM.parent.mkdir(parents=True, exist_ok=True)
    json_path = OUT_STEM.with_suffix(".json")
    csv_path = OUT_STEM.with_suffix(".csv")
    md_path = OUT_STEM.with_suffix(".md")

    with json_path.open("w", encoding="utf-8") as handle:
        json.dump({"diagnostics": diagnostics, "audits": audits}, handle, indent=2)

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        fieldnames = [
            "object",
            "status",
            "satCount",
            "bytes",
            "bodyEntityCount",
            "faceEntityCount",
            "rgbAttribCount",
            "rMax",
            "colors",
            "decision",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in audits:
            metrics = item.get("metrics") or {}
            extents = metrics.get("heuristicExtents") or {}
            writer.writerow(
                {
                    "object": item.get("object"),
                    "status": item.get("status"),
                    "satCount": item.get("satCount"),
                    "bytes": metrics.get("bytes"),
                    "bodyEntityCount": metrics.get("bodyEntityCount"),
                    "faceEntityCount": metrics.get("faceEntityCount"),
                    "rgbAttribCount": metrics.get("rgbAttribCount"),
                    "rMax": extents.get("rMax"),
                    "colors": "; ".join(f"{name}={count}" for name, count in (metrics.get("colors") or {}).items()),
                    "decision": item.get("decision"),
                }
            )

    md_lines = [
        "# CAESES 4.4 15x23p Object Export Audit",
        "",
        f"Generated UTC: {diagnostics['auditGeneratedUtc']}",
        "",
        "## Verdict",
        "",
        "CAESES can export the full final 15x23p prop, the hub object, and a single normalized blade object. This is useful evidence for repairing wall identity, but it is not enough for CFD by itself because Fluent still needs stable blade and hub wall labels on the final mesh-readable geometry.",
        "",
        "## Key Diagnostics",
        "",
        f"- successfulExportObjects: `{', '.join(diagnostics['successfulExportObjects'])}`",
        f"- failedExportObjects: `{', '.join(diagnostics['failedExportObjects'])}`",
        f"- finalSatRMaxMm: `{diagnostics['finalSatRMaxMm']}`",
        f"- targetRadiusMm: `{diagnostics['targetRadiusMm']}`",
        f"- hubSeparatelyExportable: `{diagnostics['hubSeparatelyExportable']}`",
        f"- bladeSeparatelyExportable: `{diagnostics['bladeSeparatelyExportable']}`",
        f"- bladeAppearsNormalized: `{diagnostics['bladeAppearsNormalized']}`",
        f"- readyForMrfSmoke: `{diagnostics['readyForMrfSmoke']}`",
        "",
        "## Object Results",
        "",
        "| Object | Status | SAT count | Bytes | Bodies | Faces | Colors | rMax | Decision |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | --- |",
    ]
    for item in audits:
        metrics = item.get("metrics") or {}
        extents = metrics.get("heuristicExtents") or {}
        colors = "; ".join(f"{name}={count}" for name, count in (metrics.get("colors") or {}).items())
        md_lines.append(
            "| {object} | {status} | {sat_count} | {bytes} | {bodies} | {faces} | {colors} | {rmax} | {decision} |".format(
                object=md_cell(item.get("object")),
                status=md_cell(item.get("status")),
                sat_count=item.get("satCount"),
                bytes=metrics.get("bytes", ""),
                bodies=metrics.get("bodyEntityCount", ""),
                faces=metrics.get("faceEntityCount", ""),
                colors=md_cell(colors),
                rmax=extents.get("rMax", ""),
                decision=md_cell(item.get("decision", "")),
            )
        )

    md_lines.extend(
        [
            "",
            "## Industry-Standard Check",
            "",
            "The CFD handoff should keep geometric regeneration, named wall identity, and mesh controls coupled. The final full-scale prop SAT is the dimensional baseline, but the next gate remains wall-label preservation. Do not proceed to MRF, sliding mesh, DOE, or RSO until the imported geometry exposes stable blade and hub partitions for wall functions, local sizing, and force/torque reports.",
            "",
            "## Source Artifacts",
            "",
            f"- Object export summary: `{SUMMARY_PATH}`",
            f"- Full final SAT: `{RUN_DIR / '02_solid_final' / '02_solid_final.sat'}`",
            f"- Hub SAT: `{RUN_DIR / '02_solid_hub' / '02_solid_hub.sat'}`",
            f"- Blade SAT: `{RUN_DIR / '01_blade_blade' / '01_blade_blade.sat'}`",
            f"- Wall-label audit: `{ROOT / 'plans' / 'CAESES44_15X23P_SAT_WALL_LABEL_AUDIT_20260527.md'}`",
        ]
    )
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(json.dumps(diagnostics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
