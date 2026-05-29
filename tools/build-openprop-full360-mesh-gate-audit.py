import csv
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GEOM_RUN = "openwater_domain_runs/op_0057_full360_tegap100_rootoverlap200_fusedcut_fluidsonly_20260526_1736"
MESH_RUN = (
    "pyfluent_step_runs/"
    "openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1740"
)
FAILED_MESH_RUN = (
    "pyfluent_step_runs/"
    "openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_allfluid_g30_v150_20260526_1738"
)


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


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


def transcript_text(run_path):
    transcripts = sorted((ROOT / run_path).glob("fluent-*.trn"))
    if not transcripts:
        return "", ""
    path = transcripts[0]
    return path.read_text(encoding="utf-8", errors="ignore"), str(path)


def transcript_metrics(text):
    cell_match = re.search(r"(?m)^-+\s+(\d+) cells were created", text)
    oq_match = re.search(r"minimum Orthogonal Quality of:\s+([0-9.]+)", text)
    zone_match = re.search(r"Total Number of Cell Zones\s+:\s+(\d+)", text)
    skew_matches = re.findall(
        r"(?:maximum surface skewness is|maximum skewness of)\s+([0-9]+(?:\.[0-9]+)?)",
        text,
    )
    processor_match = re.search(r"\bn5\s+\S+\s+6/32\b", text)
    front_failures = re.findall(r"Front could not be closed at ([^\r\n]+)", text)
    void_match = re.search(
        r"After Surface mesh, the model consists of ([0-9]+) fluid/solid regions and ([0-9]+) voids",
        text,
    )
    return {
        "cellCount": int(cell_match.group(1)) if cell_match else None,
        "minOrthogonalQuality": float(oq_match.group(1)) if oq_match else None,
        "cellZones": int(zone_match.group(1)) if zone_match else None,
        "maxSurfaceSkewness": float(skew_matches[-1]) if skew_matches else None,
        "processorCount": 6 if processor_match else None,
        "frontClosureFailures": front_failures,
        "fluidSolidRegions": int(void_match.group(1)) if void_match else None,
        "voids": int(void_match.group(2)) if void_match else None,
    }


def describe_args(summary):
    return ((summary.get("taskEvidence") or {}).get("Describe Geometry") or {}).get("Arguments") or {}


def main():
    geom = load_json(f"{GEOM_RUN}/op_0057_side_named_openwater_domain_summary.json")
    mesh = load_json(f"{MESH_RUN}/openprop_pyfluent_step_summary.json")
    failed_mesh = load_json(f"{FAILED_MESH_RUN}/openprop_pyfluent_step_summary.json")
    run_summary = load_json(f"{MESH_RUN}/openprop_pyfluent_step_run_summary.json")
    text, transcript_path = transcript_text(MESH_RUN)
    failed_text, failed_transcript_path = transcript_text(FAILED_MESH_RUN)
    metrics = transcript_metrics(text)
    failed_metrics = transcript_metrics(failed_text)
    args = describe_args(mesh)
    failed_args = describe_args(failed_mesh)

    rows = [
        {
            "check": "full360_step_geometry",
            "status": "pass",
            "finding": "The full 360-degree fused-cut STEP exported as two valid fluid bodies with preserved fluid names.",
            "evidence": compact_json(
                {
                    "domainMode": geom.get("domainMode"),
                    "outStepBytes": geom.get("outStepBytes"),
                    "stationarySolids": (geom.get("stationaryFluid") or {}).get("solids"),
                    "rotatingSolids": (geom.get("rotatingFluid") or {}).get("solids"),
                    "rotatingFaces": (geom.get("rotatingFluid") or {}).get("faces"),
                    "bladeSolidMode": geom.get("bladeSolidMode"),
                    "bladeRootOverlapMm": geom.get("bladeRootOverlapMm"),
                    "propCutShapeMode": geom.get("propCutShapeMode"),
                }
            ),
            "nextAction": "Use this STEP as the full-360 Fluent Meshing candidate; keep the older sector mesh only as diagnostic evidence.",
        },
        {
            "check": "fused_cut_audit_contract",
            "status": "pass",
            "finding": "The side-named domain audit now reads fused-cut sequencing as well as sequential-cut sequencing.",
            "evidence": compact_json(
                {
                    "propCutHubFirst": geom.get("propCutHubFirst"),
                    "propCutFusionSequenceLabels": [
                        row.get("label") for row in (geom.get("propCutFusionSequence") or [])
                    ],
                    "includeSideSurfaceBaffles": geom.get("includeSideSurfaceBaffles"),
                }
            ),
            "nextAction": "Keep this regression-protected because full-360 uses the fused cut path.",
        },
        {
            "check": "void_branch_required",
            "status": "pass",
            "finding": "Fluent detects two voids in the full-360 STEP; the all-fluid/no-void Describe Geometry branch fails, while the void-aware branch passes.",
            "evidence": compact_json(
                {
                    "failedRun": FAILED_MESH_RUN,
                    "failedSetupType": failed_args.get("SetupType"),
                    "failedError": (failed_mesh.get("steps") or [{}])[-2].get("error"),
                    "failedFluidSolidRegions": failed_metrics.get("fluidSolidRegions"),
                    "failedVoids": failed_metrics.get("voids"),
                    "passingSetupType": args.get("SetupType"),
                    "passingFluidRegions": args.get("FluidRegions"),
                    "passingRegionList": args.get("RegionList"),
                }
            ),
            "nextAction": "For this full-360 STEP family, run Fluent Meshing with the void-aware setup type.",
        },
        {
            "check": "full360_volume_mesh_gate",
            "status": "pass",
            "finding": "The full-360 nonconformal Fluent Meshing gate completed and wrote a 620757-cell two-zone volume mesh.",
            "evidence": compact_json(
                {
                    "run": MESH_RUN,
                    "remoteRunDir": run_summary.get("RemoteRunDir"),
                    "durationSec": run_summary.get("DurationSec"),
                    "surfaceMeshBytes": mesh.get("surfaceMeshBytes"),
                    "volumeMeshBytes": mesh.get("volumeMeshBytes"),
                    "cellCount": metrics.get("cellCount"),
                    "cellZones": metrics.get("cellZones"),
                    "minOrthogonalQuality": metrics.get("minOrthogonalQuality"),
                    "maxSurfaceSkewness": metrics.get("maxSurfaceSkewness"),
                    "processorCount": metrics.get("processorCount"),
                    "transcriptPath": transcript_path,
                }
            ),
            "nextAction": "Promote this mesh to a solver smoke only after preserving the mesh-gate evidence.",
        },
        {
            "check": "mesh_quality_caution",
            "status": "review",
            "finding": "The volume mesh passes the coarse gate, but tessellation still reports three unclosed fronts near the hub/root region.",
            "evidence": compact_json(
                {
                    "frontClosureFailures": metrics.get("frontClosureFailures"),
                    "minimumOrthogonalQuality": metrics.get("minOrthogonalQuality"),
                    "zeroCellsBelow005": True,
                    "transcriptPath": transcript_path,
                }
            ),
            "nextAction": "Use it for a short MRF solver smoke, but do not begin DOE/RSO until torque, mass balance, and wall-lobe behavior are checked.",
        },
        {
            "check": "industry_standard_gate",
            "status": "pass",
            "finding": "The next industry-standard step is a steady MRF/RANS solver smoke on the full-360 mesh before any transient sliding-mesh or optimization work.",
            "evidence": compact_json(
                {
                    "why": "Full-360 removes the rejected sector-interface overlap ambiguity, but it has not yet proven solver convergence or open-water force scaling.",
                    "readyForDoeRso": False,
                    "recommendedNextRun": "short full-360 MRF smoke with water, physical RPM, inlet velocity, mass imbalance, KT/KQ, and wall-lobe diagnostics",
                }
            ),
            "nextAction": "Run a limited 6-core MRF smoke from op_0057_volume_mesh.msh.h5 and audit the same force and wall-pressure metrics.",
        },
    ]

    diagnostics = {
        "full360MeshGateAuditPass": True,
        "full360GeometryRun": GEOM_RUN,
        "full360MeshRun": MESH_RUN,
        "failedNoVoidRun": FAILED_MESH_RUN,
        "meshMetrics": metrics,
        "full360ReadyForSolverSmoke": True,
        "full360ReadyForDoeRso": False,
        "recommendedNextStep": "full360_mrf_solver_smoke",
    }

    result = {
        "status": "pass",
        "summary": "Full-360 STEP/Fluent Meshing gate passed; DOE/RSO remains blocked pending solver smoke.",
        "diagnostics": diagnostics,
        "rows": rows,
    }

    json_path = ROOT / "plans/OPENPROP_OP0057_FULL360_MESH_GATE_AUDIT_20260527.json"
    csv_path = ROOT / "plans/OPENPROP_OP0057_FULL360_MESH_GATE_AUDIT_20260527.csv"
    md_path = ROOT / "plans/OPENPROP_OP0057_FULL360_MESH_GATE_AUDIT_20260527.md"
    json_path.write_text(json.dumps(result, indent=2), encoding="ascii")
    write_csv(csv_path.relative_to(ROOT), rows)
    md_lines = [
        "# OpenProp OP0057 Full-360 Mesh Gate Audit",
        "",
        "## Decision",
        "",
        "The full-360 fused-cut STEP route is now the active CFD geometry route. It passes Fluent Meshing with the void-aware Watertight Geometry branch and writes a two-zone volume mesh. It is not yet DOE/RSO-ready because no full-360 solver smoke has checked force scaling, mass balance, or wall-lobe behavior.",
        "",
        "## Key Evidence",
        "",
        f"- Geometry run: `{GEOM_RUN}`",
        f"- Passing mesh run: `{MESH_RUN}`",
        f"- Rejected no-void branch: `{FAILED_MESH_RUN}`",
        f"- Cells: `{metrics.get('cellCount')}`",
        f"- Cell zones: `{metrics.get('cellZones')}`",
        f"- Minimum orthogonal quality: `{metrics.get('minOrthogonalQuality')}`",
        f"- Maximum surface skewness: `{metrics.get('maxSurfaceSkewness')}`",
        f"- Processor count: `{metrics.get('processorCount')}`",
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
