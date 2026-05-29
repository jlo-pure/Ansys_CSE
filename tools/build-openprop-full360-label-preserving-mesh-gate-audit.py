import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
OUT_STEM = "OPENPROP_OP0057_FULL360_LABEL_PRESERVING_MESH_GATE_AUDIT_20260527"

FLUID_ONLY_GEOM_RUN = (
    "openwater_domain_runs/"
    "op_0057_full360_tegap100_rootoverlap200_fusedcut_fluidsonly_20260526_1736"
)
FLUID_ONLY_MESH_RUN = (
    "pyfluent_step_runs/"
    "openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1740"
)
FUSED_GEOM_RUN = (
    "openwater_domain_runs/"
    "op_0057_full360_labelprops_tegap100_rootoverlap200_fusedcut_20260526_190610"
)
FUSED_MESH_RUN = (
    "pyfluent_step_runs/"
    "openprop_pyfluent_step_op0057_full360_labelprops_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1908"
)
SEQUENTIAL_GEOM_RUN = (
    "openwater_domain_runs/"
    "op_0057_full360_labelprops_tegap100_rootoverlap200_seqcut_20260526_1916"
)
SEQUENTIAL_MESH_RUN = (
    "pyfluent_step_runs/"
    "openprop_pyfluent_step_op0057_full360_labelprops_rootoverlap200_seqcut_nonconf_voidbranch_g30_v150_20260526_1915"
)

EXPECTED_PROP_ZONES = [
    "prop_solid_blade_01_side_split-solid",
    "prop_solid_blade_02_side_split-solid",
    "prop_solid_blade_03_side_split-solid",
    "prop_solid_hub-solid",
]


def load_json(rel_path):
    return json.loads((ROOT / rel_path).read_text(encoding="utf-8-sig"))


def compact_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def write_csv(path, rows):
    fields = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def transcript_text(run_path):
    transcripts = sorted((ROOT / run_path).glob("fluent-*.trn"))
    if not transcripts:
        return "", ""
    path = transcripts[0]
    return path.read_text(encoding="utf-8", errors="ignore"), str(path)


def task_args(summary, task):
    return ((summary.get("taskEvidence") or {}).get(task) or {}).get("Arguments") or {}


def transcript_metrics(text):
    skew_matches = re.findall(
        r"(?:maximum surface skewness is|maximum skewness of)\s+([0-9]+(?:\.[0-9]+)?)",
        text,
    )
    void_match = re.search(
        r"After Surface mesh, the model consists of ([0-9]+) fluid/solid regions and ([0-9]+) voids",
        text,
    )
    cell_match = re.search(r"(?m)^-+\s+(\d+) cells were created", text)
    oq_match = re.search(r"minimum Orthogonal Quality of:\s+([0-9.]+)", text)
    zone_match = re.search(r"Total Number of Cell Zones\s+:\s+(\d+)", text)
    return {
        "cellCount": int(cell_match.group(1)) if cell_match else None,
        "cellZones": int(zone_match.group(1)) if zone_match else None,
        "minOrthogonalQuality": float(oq_match.group(1)) if oq_match else None,
        "maxSurfaceSkewness": float(skew_matches[-1]) if skew_matches else None,
        "fluidSolidRegions": int(void_match.group(1)) if void_match else None,
        "voids": int(void_match.group(2)) if void_match else None,
        "duplicateIntersectionFailure": "tet intialization failed possibly due to duplicate nodes/faces or intersections" in text,
        "edgeFaceIntersection": "intersects face" in text,
        "rotatingFluidFailedCells": '"rotating_fluid-solid" region has failed to get cells' in text,
        "sigsegv": "SIGSEGV" in text,
    }


def prop_body_names(geometry):
    return [body.get("name") for body in (geometry.get("propSolidBodies") or [])]


def label_evidence(mesh):
    surface_args = task_args(mesh, "Generate the Surface Mesh")
    describe_args = task_args(mesh, "Describe Geometry")
    original_zones = surface_args.get("OriginalZones") or []
    region_list = describe_args.get("RegionList") or []
    preserved = all(zone in original_zones for zone in EXPECTED_PROP_ZONES)
    region_preserved = all(zone in region_list for zone in EXPECTED_PROP_ZONES)
    return {
        "originalZones": original_zones,
        "regionList": region_list,
        "edgeZoneList": describe_args.get("EdgeZoneList") or [],
        "labelsPreservedInOriginalZones": preserved,
        "labelsPreservedInRegionList": region_preserved,
    }


def add_row(rows, check, status, finding, evidence, next_action):
    rows.append(
        {
            "check": check,
            "status": status,
            "finding": finding,
            "evidence": compact_json(evidence),
            "nextAction": next_action,
        }
    )


def geometry_evidence(geometry, run_id):
    return {
        "run": run_id,
        "success": geometry.get("success"),
        "outStepBytes": geometry.get("outStepBytes"),
        "domainMode": geometry.get("domainMode"),
        "includePropSolidBodies": geometry.get("includePropSolidBodies"),
        "includeSideSurfaceBaffles": geometry.get("includeSideSurfaceBaffles"),
        "bladeSolidMode": geometry.get("bladeSolidMode"),
        "bladeEdgeChamferMm": geometry.get("bladeEdgeChamferMm"),
        "bladeRootOverlapMm": geometry.get("bladeRootOverlapMm"),
        "propCutToolMode": geometry.get("propCutToolMode"),
        "propCutShapeMode": geometry.get("propCutShapeMode"),
        "stationaryFluid": geometry.get("stationaryFluid"),
        "rotatingFluid": geometry.get("rotatingFluid"),
        "propSolidBodies": prop_body_names(geometry),
    }


def mesh_evidence(mesh, run_id, metrics, transcript_path):
    labels = label_evidence(mesh)
    return {
        "run": run_id,
        "success": mesh.get("success"),
        "importSuccess": mesh.get("importSuccess"),
        "surfaceMeshSuccess": mesh.get("surfaceMeshSuccess"),
        "volumeMeshAttempted": mesh.get("volumeMeshAttempted"),
        "volumeMeshSuccess": mesh.get("volumeMeshSuccess"),
        "errors": mesh.get("errors") or [],
        "labelEvidence": labels,
        "transcriptMetrics": metrics,
        "transcriptPath": transcript_path,
    }


def main():
    PLANS.mkdir(parents=True, exist_ok=True)

    fluid_geometry = load_json(f"{FLUID_ONLY_GEOM_RUN}/op_0057_side_named_openwater_domain_summary.json")
    fluid_mesh = load_json(f"{FLUID_ONLY_MESH_RUN}/openprop_pyfluent_step_summary.json")
    fused_geometry = load_json(f"{FUSED_GEOM_RUN}/op_0057_side_named_openwater_domain_summary.json")
    fused_mesh = load_json(f"{FUSED_MESH_RUN}/openprop_pyfluent_step_summary.json")
    sequential_geometry = load_json(f"{SEQUENTIAL_GEOM_RUN}/op_0057_side_named_openwater_domain_summary.json")
    sequential_mesh = load_json(f"{SEQUENTIAL_MESH_RUN}/openprop_pyfluent_step_summary.json")

    fluid_text, fluid_transcript = transcript_text(FLUID_ONLY_MESH_RUN)
    fused_text, fused_transcript = transcript_text(FUSED_MESH_RUN)
    sequential_text, sequential_transcript = transcript_text(SEQUENTIAL_MESH_RUN)
    fluid_metrics = transcript_metrics(fluid_text)
    fused_metrics = transcript_metrics(fused_text)
    sequential_metrics = transcript_metrics(sequential_text)

    fused_labels = label_evidence(fused_mesh)
    sequential_labels = label_evidence(sequential_mesh)
    solid_label_surface_preserved = (
        fused_mesh.get("importSuccess") is True
        and fused_mesh.get("surfaceMeshSuccess") is True
        and fused_labels["labelsPreservedInOriginalZones"]
        and fused_labels["labelsPreservedInRegionList"]
        and sequential_mesh.get("importSuccess") is True
        and sequential_mesh.get("surfaceMeshSuccess") is True
        and sequential_labels["labelsPreservedInOriginalZones"]
        and sequential_labels["labelsPreservedInRegionList"]
    )
    fused_volume_failed_as_overlap = (
        fused_mesh.get("volumeMeshSuccess") is False
        and "volume_mesh_execute" in (fused_mesh.get("errors") or [])
        and fused_metrics["duplicateIntersectionFailure"]
        and fused_metrics["rotatingFluidFailedCells"]
        and fused_metrics["sigsegv"]
    )
    sequential_volume_failed_as_overlap = (
        sequential_mesh.get("volumeMeshSuccess") is False
        and "volume_mesh_execute" in (sequential_mesh.get("errors") or [])
        and sequential_metrics["duplicateIntersectionFailure"]
        and sequential_metrics["rotatingFluidFailedCells"]
        and sequential_metrics["sigsegv"]
    )
    cut_order_is_root_cause = fused_volume_failed_as_overlap != sequential_volume_failed_as_overlap
    overlapping_solid_volume_strategy_rejected = (
        solid_label_surface_preserved
        and fused_volume_failed_as_overlap
        and sequential_volume_failed_as_overlap
        and not cut_order_is_root_cause
    )

    rows = []
    add_row(
        rows,
        "fluid_only_reference_mesh",
        "pass" if fluid_mesh.get("volumeMeshSuccess") else "fail",
        "The prior full-360 fluid-only STEP remains the accepted reference mesh, but it has only a collapsed rotating wall label.",
        {
            "geometry": geometry_evidence(fluid_geometry, FLUID_ONLY_GEOM_RUN),
            "mesh": mesh_evidence(fluid_mesh, FLUID_ONLY_MESH_RUN, fluid_metrics, fluid_transcript),
        },
        "Use this run as proof that the base fluid volume can mesh; do not treat it as label-complete for force attribution.",
    )
    add_row(
        rows,
        "fused_label_geometry_export",
        "pass" if fused_geometry.get("success") and fused_geometry.get("includePropSolidBodies") else "fail",
        "The fused-cut label-preserving STEP exported cleanly with blade and hub prop-solid bodies present.",
        geometry_evidence(fused_geometry, FUSED_GEOM_RUN),
        "Use this only as diagnostic evidence unless volume meshing can be made valid without overlapping solid volumes.",
    )
    add_row(
        rows,
        "fused_label_surface_labels",
        "pass" if fused_labels["labelsPreservedInOriginalZones"] and fused_labels["labelsPreservedInRegionList"] else "fail",
        "Fluent Meshing preserves the fused branch prop-solid blade and hub names through import, surface mesh, and geometry description.",
        mesh_evidence(fused_mesh, FUSED_MESH_RUN, fused_metrics, fused_transcript),
        "Keep the naming mechanism, but change how the named wall partitions are represented.",
    )
    add_row(
        rows,
        "fused_label_volume_mesh",
        "fail" if fused_volume_failed_as_overlap else "review",
        "The fused branch fails volume meshing with duplicate/intersection errors, no rotating-fluid cells, and SIGSEGV.",
        mesh_evidence(fused_mesh, FUSED_MESH_RUN, fused_metrics, fused_transcript),
        "Do not run MRF, sliding mesh, DOE, or RSO from this geometry.",
    )
    add_row(
        rows,
        "sequential_label_geometry_export",
        "pass" if sequential_geometry.get("success") and sequential_geometry.get("includePropSolidBodies") else "fail",
        "The sequential-cut label-preserving STEP exported cleanly with the same blade and hub prop-solid bodies present.",
        geometry_evidence(sequential_geometry, SEQUENTIAL_GEOM_RUN),
        "Use this as the cut-order control case for the fused branch.",
    )
    add_row(
        rows,
        "sequential_label_surface_labels",
        "pass" if sequential_labels["labelsPreservedInOriginalZones"] and sequential_labels["labelsPreservedInRegionList"] else "fail",
        "Fluent Meshing preserves the sequential branch prop-solid blade and hub names through import, surface mesh, and geometry description.",
        mesh_evidence(sequential_mesh, SEQUENTIAL_MESH_RUN, sequential_metrics, sequential_transcript),
        "Keep label preservation as a requirement, but do not keep overlapping solid-volume bodies.",
    )
    add_row(
        rows,
        "sequential_label_volume_mesh",
        "fail" if sequential_volume_failed_as_overlap else "review",
        "The sequential branch fails with the same duplicate/intersection, rotating-fluid no-cell, and SIGSEGV signature as the fused branch.",
        mesh_evidence(sequential_mesh, SEQUENTIAL_MESH_RUN, sequential_metrics, sequential_transcript),
        "Stop testing cut-order variations for this overlapping-solid strategy.",
    )
    add_row(
        rows,
        "industry_standard_gate",
        "fail" if overlapping_solid_volume_strategy_rejected else "review",
        "Industry-standard CFD practice rejects solving or optimizing from an invalid volume mesh; the next geometry must preserve wall names without meshing coincident prop solids.",
        {
            "solidLabelSurfacePreserved": solid_label_surface_preserved,
            "fusedVolumeMeshPassed": fused_mesh.get("volumeMeshSuccess"),
            "sequentialVolumeMeshPassed": sequential_mesh.get("volumeMeshSuccess"),
            "cutOrderIsRootCause": cut_order_is_root_cause,
            "overlappingSolidVolumeLabelStrategyRejected": overlapping_solid_volume_strategy_rejected,
            "readyForMrfSmoke": False,
            "readyForDoeRso": False,
            "recommendedNextStep": "full360_named_wall_partition_or_native_ansys_geometry",
        },
        "Build named wall partitions without solid-volume overlap, or switch the geometry handoff to native Ansys named selections through BladeEditor/SpaceClaim/Discovery.",
    )

    diagnostics = {
        "full360LabelPreservingMeshGateAuditPass": True,
        "fluidOnlyReferenceMeshPassed": fluid_mesh.get("volumeMeshSuccess") is True,
        "solidLabelSurfacePreserved": solid_label_surface_preserved,
        "fusedVolumeMeshPassed": fused_mesh.get("volumeMeshSuccess") is True,
        "sequentialVolumeMeshPassed": sequential_mesh.get("volumeMeshSuccess") is True,
        "cutOrderIsRootCause": cut_order_is_root_cause,
        "overlappingSolidVolumeLabelStrategyRejected": overlapping_solid_volume_strategy_rejected,
        "readyForMrfSmoke": False,
        "readyForDoeRso": False,
        "recommendedNextStep": "full360_named_wall_partition_or_native_ansys_geometry",
        "fusedOriginalZones": fused_labels["originalZones"],
        "sequentialOriginalZones": sequential_labels["originalZones"],
        "fusedRegionList": fused_labels["regionList"],
        "sequentialRegionList": sequential_labels["regionList"],
        "failureSignature": {
            "duplicateOrIntersection": (
                fused_metrics["duplicateIntersectionFailure"]
                and sequential_metrics["duplicateIntersectionFailure"]
            ),
            "edgeFaceIntersection": (
                fused_metrics["edgeFaceIntersection"]
                and sequential_metrics["edgeFaceIntersection"]
            ),
            "rotatingFluidFailedToGetCells": (
                fused_metrics["rotatingFluidFailedCells"]
                and sequential_metrics["rotatingFluidFailedCells"]
            ),
            "sigsegv": fused_metrics["sigsegv"] and sequential_metrics["sigsegv"],
        },
    }

    result = {
        "status": "fail",
        "summary": "Label-preserving prop-solid STEP branches preserve names to surface mesh, but both fail volume meshing; overlapping solid-volume label preservation is rejected.",
        "diagnostics": diagnostics,
        "rows": rows,
    }

    json_path = PLANS / f"{OUT_STEM}.json"
    csv_path = PLANS / f"{OUT_STEM}.csv"
    md_path = PLANS / f"{OUT_STEM}.md"
    json_path.write_text(json.dumps(result, indent=2), encoding="ascii")
    write_csv(csv_path, rows)

    md_lines = [
        "# OpenProp OP0057 Full-360 Label-Preserving Mesh Gate Audit",
        "",
        "## Decision",
        "",
        "The label-preserving prop-solid STEP approach is rejected for solver use. Both fused and sequential cut-order variants preserve the blade and hub prop-solid labels into Fluent Meshing's surface setup, but both fail the volume mesh with duplicate/intersection errors, no cells in the rotating fluid region, and SIGSEGV. The cut order is therefore not the root cause.",
        "",
        "The accepted next geometry path is named wall partitions without overlapping solid-label bodies, or a native Ansys geometry/named-selection route through BladeEditor, SpaceClaim, or Discovery. This is the industry-standard gate: do not solve, compare KT/KQ, or start DOE/RSO from a failed volume mesh.",
        "",
        "## Key Evidence",
        "",
        f"- Fluid-only reference mesh: `{FLUID_ONLY_MESH_RUN}`",
        f"- Fused label-props mesh: `{FUSED_MESH_RUN}`",
        f"- Sequential label-props mesh: `{SEQUENTIAL_MESH_RUN}`",
        f"- Prop labels preserved: `{', '.join(EXPECTED_PROP_ZONES)}`",
        "- Shared failure: `tet intialization failed possibly due to duplicate nodes/faces or intersections`; `rotating_fluid-solid` failed to get cells; `SIGSEGV`.",
        "",
        "## Checks",
        "",
    ]
    for row in rows:
        md_lines.extend(
            [
                f"### {row['check']} - {row['status']}",
                "",
                row["finding"],
                "",
                f"Next action: {row['nextAction']}",
                "",
            ]
        )
    md_path.write_text("\n".join(md_lines), encoding="ascii")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
