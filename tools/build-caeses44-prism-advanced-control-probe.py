import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_BASE = ROOT / "plans" / "CAESES44_15X23P_PITCH23_PRISM_ADVANCED_CONTROL_PROBE_20260529"


CASES = [
    {
        "variant": "bad_signature",
        "label": "Advanced controls probe, 3 integer signature",
        "summary": ROOT
        / "pyfluent_step_runs"
        / "caeses44_pitch23_ztox_fh0030_advnostair_g60v128_mesh_20260529_001"
        / "openprop_pyfluent_step_summary.json",
        "args": "10,10,10,yes,yes,yes,no,no,no",
    },
    {
        "variant": "no_auto_stairstep",
        "label": "Advanced controls probe, no auto stair-step",
        "summary": ROOT
        / "pyfluent_step_runs"
        / "caeses44_pitch23_ztox_fh0030_advnostair2_g60v128_mesh_20260529_001"
        / "openprop_pyfluent_step_summary.json",
        "args": "10,10,10,10,10,yes,no,no,no",
    },
]


def load_json(path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8", errors="replace"))


def run_text(summary_path):
    if not summary_path.exists():
        return ""
    run_dir = summary_path.parent
    parts = []
    for path in sorted(run_dir.glob("fluent-*.trn")):
        parts.append(path.read_text(encoding="utf-8", errors="replace"))
    stderr = run_dir / "openprop_pyfluent_step.stderr.txt"
    if stderr.exists():
        parts.append(stderr.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def get_step(summary, name):
    for step in summary.get("steps", []):
        if step.get("name") == name:
            return step
    return {}


def status_for(case, summary, text):
    if summary is None:
        return {
            "variant": case["variant"],
            "label": case["label"],
            "requestedArgs": case["args"],
            "status": "MISSING",
            "decision": "Missing run summary.",
        }

    advanced = get_step(summary, "apply_scoped_prism_advanced_controls")
    volume = get_step(summary, "volume_mesh_execute")
    advanced_ok = bool(advanced.get("ok"))
    volume_ok = bool(volume.get("ok"))
    invalid_integer = "ERROR: Invalid integer" in text
    compute_fatal = "Fatal error in one of the compute processes" in text
    generated_prisms = "Generating Prisms" in text
    invalid_dihedral = "Found 42 faces with invalid dihedral angle" in text

    if invalid_integer:
        status = "REJECT_SIGNATURE"
        decision = "The command was called with too few integer iteration controls; Fluent treated yes/no tokens as invalid integers."
    elif advanced_ok and compute_fatal:
        status = "REJECT_MESH_CRASH"
        decision = "Corrected signature was accepted, but disabling automatic stair-step/proximity/quality gates crashed prism generation."
    elif advanced_ok and volume_ok:
        status = "PASS_MESH"
        decision = "Advanced-control mesh completed; run solver wall-distance/y+ proof next."
    else:
        status = "REJECT_UNKNOWN"
        decision = "Advanced-control branch failed before a valid volume mesh; inspect transcript before solving."

    return {
        "variant": case["variant"],
        "label": case["label"],
        "requestedArgs": case["args"],
        "status": status,
        "decision": decision,
        "runDir": summary.get("runDir"),
        "success": summary.get("success"),
        "surfaceMeshSuccess": summary.get("surfaceMeshSuccess"),
        "volumeMeshSuccess": summary.get("volumeMeshSuccess"),
        "advancedControlsOk": advanced_ok,
        "advancedControlsError": advanced.get("error", ""),
        "advancedControlsValue": advanced.get("value", ""),
        "volumeMeshOk": volume_ok,
        "volumeMeshError": volume.get("error", ""),
        "invalidIntegerInTranscript": invalid_integer,
        "generatedPrismsInTranscript": generated_prisms,
        "invalidDihedral42InTranscript": invalid_dihedral,
        "fatalComputeProcessInTranscript": compute_fatal,
        "boundaryLayerFirstHeightMm": summary.get("boundaryLayer", {}).get("firstHeight"),
        "boundaryLayerCount": summary.get("boundaryLayer", {}).get("count"),
        "surfaceMaxSizeMm": summary.get("surfaceMaxSize"),
        "surfaceMinSizeMm": summary.get("surfaceMinSize"),
        "volumeMaxCellLengthMm": summary.get("taskEvidence", {})
        .get("Generate the Volume Mesh", {})
        .get("Arguments", {})
        .get("VolumeFillControls", {})
        .get("HexMaxSize"),
    }


def write_csv(rows, path):
    fields = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def write_md(rows, path):
    lines = [
        "# CAESES 15x23p Pitch23 Prism Advanced-Control Probe - 2026-05-29",
        "",
        "## Decision",
        "",
        "Reject the current advanced scoped-prism branch for DOE/RSO and for long MRF runs. The corrected `mesh/scoped-prisms/set-advanced-controls` signature is usable, but the no-auto-stair-step mesh fails during prism generation before a valid volume mesh is written.",
        "",
        "Industry-standard reason: prism/inflation controls are only acceptable when the generated volume mesh survives quality checks and then proves the intended wall treatment by solver-side wall-distance/y+ diagnostics. This branch does neither.",
        "",
        "## Evidence Table",
        "",
        "| Variant | Args | Advanced command | Volume mesh | Transcript flags | Decision |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        flags = []
        if row.get("invalidIntegerInTranscript"):
            flags.append("invalid-integer")
        if row.get("generatedPrismsInTranscript"):
            flags.append("generated-prisms")
        if row.get("invalidDihedral42InTranscript"):
            flags.append("42-invalid-dihedral-faces")
        if row.get("fatalComputeProcessInTranscript"):
            flags.append("fatal-compute-process")
        lines.append(
            "| "
            + " | ".join(
                [
                    row["label"],
                    f"`{row['requestedArgs']}`",
                    "PASS" if row.get("advancedControlsOk") else "FAIL",
                    "PASS" if row.get("volumeMeshSuccess") else "FAIL",
                    ", ".join(flags) if flags else "",
                    row["decision"],
                ]
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## What Changed",
            "",
            "- The first probe used `10,10,10,yes,yes,yes,no,no,no`; Fluent rejected the `yes/no` tokens as invalid integers, proving the command needs more integer iteration inputs before the boolean prompts.",
            "- The corrected probe used `10,10,10,10,10,yes,no,no,no`; Fluent accepted the advanced-control command.",
            "- With the corrected signature and the last three automatic stair-step triggers disabled, volume meshing reached `Generating Prisms...` and then the Fluent compute process ended abnormally after reporting `42` invalid-dihedral faces.",
            "",
            "## Next Gate",
            "",
            "Stop trying to force wall-resolved SST by disabling Fluent's automatic stair-step/proximity/quality protections on this STEP topology. The next defensible branch is source/topology cleanup in CAESES or an intentionally documented wall-function mesh setup. Either path must produce a valid volume mesh and a solver-side y+/wall-distance proof before another long MRF run.",
            "",
            "## Artifact Paths",
            "",
            f"- CSV: `{OUT_BASE.name}.csv`",
            f"- JSON: `{OUT_BASE.name}.json`",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    rows = []
    for case in CASES:
        summary = load_json(case["summary"])
        rows.append(status_for(case, summary, run_text(case["summary"])))
    write_csv(rows, OUT_BASE.with_suffix(".csv"))
    OUT_BASE.with_suffix(".json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    write_md(rows, OUT_BASE.with_suffix(".md"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
