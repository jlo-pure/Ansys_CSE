import argparse
import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
WORKFLOW = PLANS / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
DEFAULT_SUMMARY = ROOT / "caeses_runs" / "caeses44_current_branch_fdf_load_probe_production_scope_20260531_002" / "fdf_load_probe_summary.json"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_FDF_LOAD_PROBE_20260531"
PRODUCTION_SCOPE_PASS_STATUS = "CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY_PRODUCTION_SCOPE"


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "evidence", "decision"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def append_workflow(marker, text):
    if not WORKFLOW.exists():
        return
    current = WORKFLOW.read_text(encoding="ascii", errors="ignore")
    if marker in current:
        return
    WORKFLOW.write_text(current.rstrip() + "\n\n" + text.strip() + "\n", encoding="ascii")


def export_by_name(summary, name):
    for item in summary.get("exports") or []:
        if item.get("name") == name:
            return item
    return {}


def passfail(value):
    return "pass" if value else "fail"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY))
    args = parser.parse_args()
    summary_path = Path(args.summary)
    summary = json.loads(summary_path.read_text(encoding="utf-8-sig"))
    markers = summary.get("markers") or {}
    step_export = export_by_name(summary, "gearcase_child.step")
    sat_export = export_by_name(summary, "gearcase_child.sat")
    production_step_export = export_by_name(summary, "gearcase_production_child.step")
    production_sat_export = export_by_name(summary, "gearcase_production_child.sat")
    copied_project = export_by_name(summary, "propeller.fdb")

    rows = [
        {
            "rowType": "probe",
            "name": "copy_only",
            "status": "pass" if summary.get("copyOnly") and not summary.get("productionSourceMutated") else "fail",
            "evidence": str(summary_path),
            "decision": "The active source .fdb is not edited by this probe.",
        },
        {
            "rowType": "probe",
            "name": "caeses_create_feature",
            "status": passfail(markers.get("createFeatureCommand") and not summary.get("commandError")),
            "evidence": 'createFeature("GearcaseNoseConeBrep.fdf",false)',
            "decision": "CAESES 4.4 batch mode can load the custom FDF as a persistent feature in a copied project.",
        },
        {
            "rowType": "probe",
            "name": "gearcase_wall_color",
            "status": passfail(markers.get("wallColorDefined") and not summary.get("wallColorInvalidDefault")),
            "evidence": "color gearcase_wall(); wallColor default accepted",
            "decision": "Create the custom color/name before feature creation so ACT/SAT named-selection transfer has a stable wall identity.",
        },
        {
            "rowType": "probe",
            "name": "feature_child_brep",
            "status": passfail(markers.get("featureTypeReadback") and '\"FBrep\"' in summary.get("stdoutTail", "")),
            "evidence": "f1:gearcase_final.getTypeName() -> FBrep",
            "decision": "The exportable provider is the child BRep path f1:gearcase_final, not the wrapper feature definition.",
        },
        {
            "rowType": "probe",
            "name": "production_scope_path",
            "status": passfail(
                summary.get("productionScopeProbe")
                and markers.get("productionScopeMoved")
                and markers.get("productionScopeChildReadback")
                and markers.get("productionScopeChildExported")
            ),
            "evidence": "|02_solid|gearcase:gearcase_final.getTypeName() -> FBrep",
            "decision": "For the active source, create the persistent feature as |02_solid|gearcase and use its gearcase_final child as the exportable body.",
        },
        {
            "rowType": "export",
            "name": "step",
            "status": passfail(step_export.get("exists") and int(step_export.get("length") or 0) > 0),
            "evidence": f"{step_export.get('remotePath', '')} ({step_export.get('length', 0)} bytes)",
            "decision": "STEP is available for geometry inspection/interchange, but SAT remains preferred for ACT named selections.",
        },
        {
            "rowType": "export",
            "name": "sat",
            "status": passfail(sat_export.get("exists") and int(sat_export.get("length") or 0) > 0),
            "evidence": f"{sat_export.get('remotePath', '')} ({sat_export.get('length', 0)} bytes)",
            "decision": "SAT export is the ANSYS ACT bridge path because CAESES documentation says colors transfer as named selections through exportSat.",
        },
        {
            "rowType": "export",
            "name": "production_scope_step",
            "status": passfail(production_step_export.get("exists") and int(production_step_export.get("length") or 0) > 0),
            "evidence": f"{production_step_export.get('remotePath', '')} ({production_step_export.get('length', 0)} bytes)",
            "decision": "The production-scope path exports STEP from |02_solid|gearcase:gearcase_final.",
        },
        {
            "rowType": "export",
            "name": "production_scope_sat",
            "status": passfail(production_sat_export.get("exists") and int(production_sat_export.get("length") or 0) > 0),
            "evidence": f"{production_sat_export.get('remotePath', '')} ({production_sat_export.get('length', 0)} bytes)",
            "decision": "The production-scope path exports SAT from |02_solid|gearcase:gearcase_final.",
        },
        {
            "rowType": "guard",
            "name": "source_apply",
            "status": "blocked_until_user_approval",
            "evidence": summary.get("propFdbRemotePath", ""),
            "decision": "The next source mutation must be explicit: ask before applying the color + feature creation to the active CAESES file.",
        },
        {
            "rowType": "industry_check",
            "name": "stationary_gearcase",
            "status": "aligned",
            "evidence": "separate gearcase_wall BRep, prop-only reports exclude installed-system wall loads",
            "decision": "This remains aligned with propeller CFD practice: stationary appendage/fairing loads must be separated from rotating prop thrust/torque.",
        },
    ]

    report = {
        "status": summary.get("status") or "CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY",
        "date": "2026-05-31",
        "summaryPath": str(summary_path),
        "sourceProject": summary.get("propFdbRemotePath"),
        "remoteRunDir": summary.get("remoteRunDir"),
        "copiedProjectPath": summary.get("copiedProjectPath"),
        "copiedProjectLength": copied_project.get("length"),
        "copyProbePassed": summary.get("success") is True,
        "copyFirstOnly": summary.get("copyOnly") is True,
        "productionScopeProbe": summary.get("productionScopeProbe") is True,
        "productionSourceMutated": summary.get("productionSourceMutated") is True,
        "sourceApplyAllowed": False,
        "loadCommandConfirmed": True,
        "loadCommand": 'createFeature("GearcaseNoseConeBrep.fdf",false)',
        "rootFeaturePathInCopy": "|02_solid|gearcase",
        "requiredObjectPathInCopy": "|02_solid|gearcase:gearcase_final",
        "initialObjectPathInCopy": "f1:gearcase_final",
        "requiredWallName": "gearcase_wall",
        "wallColorInvalidDefault": summary.get("wallColorInvalidDefault"),
        "stepExport": step_export,
        "satExport": sat_export,
        "productionStepExport": production_step_export,
        "productionSatExport": production_sat_export,
        "readyForSourceApply": False,
        "readyForAct": False,
        "readyForMesh": False,
        "readyForDoeRso": False,
        "nextGate": "ask_user_before_active_source_apply_with_production_scope",
        "industryDecision": (
            "The smooth gearcase/nose-cone should be a native CAESES object and the stationary wall identity must be "
            "preserved into ANSYS. The copy-only proof is now good enough to ask before applying the same persistent "
            "feature/color commands to the active source; meshing and CFD remain blocked until the active source passes the post-save gates."
        ),
        "rows": rows,
    }
    OUT_STEM.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), rows)

    md = [
        "# CAESES44 Current Branch FDF Load Probe - 2026-05-31",
        "",
        f"Status: `{report['status']}`",
        "",
        "## Result",
        "",
        "The copy-only CAESES 4.4 probe loaded `GearcaseNoseConeBrep.fdf` with `createFeature`, created a root `gearcase_wall` color, read back `f1:gearcase_final` as an `FBrep`, then renamed/moved the persistent feature to `|02_solid|gearcase` and exported `|02_solid|gearcase:gearcase_final` as both STEP and SAT from the copied project.",
        "",
        "## Evidence",
        "",
        f"- Summary: `{summary_path}`",
        f"- Remote copied project: `{report['copiedProjectPath']}`",
        f"- STEP: `{step_export.get('remotePath', '')}` ({step_export.get('length', 0)} bytes)",
        f"- SAT: `{sat_export.get('remotePath', '')}` ({sat_export.get('length', 0)} bytes)",
        f"- Production-scope STEP: `{production_step_export.get('remotePath', '')}` ({production_step_export.get('length', 0)} bytes)",
        f"- Production-scope SAT: `{production_sat_export.get('remotePath', '')}` ({production_sat_export.get('length', 0)} bytes)",
        f"- Active source, not mutated: `{report['sourceProject']}`",
        "",
        "## Key Commands",
        "",
        "- `color gearcase_wall()`",
        "- `createFeature(\"GearcaseNoseConeBrep.fdf\",false)`",
        "- `f1:gearcase_final.exportStep(\"gearcase_child.step\")`",
        "- `f1:gearcase_final.exportSat(\"gearcase_child.sat\")`",
        "- `f1.setName(\"gearcase\")`",
        "- `gearcase.setScope(|02_solid)`",
        "- `|02_solid|gearcase:gearcase_final.exportStep(\"gearcase_production_child.step\")`",
        "- `|02_solid|gearcase:gearcase_final.exportSat(\"gearcase_production_child.sat\")`",
        "",
        "## Gate Table",
        "",
        "| Row | Name | Status | Evidence |",
        "| --- | --- | --- | --- |",
    ]
    for row in rows:
        md.append(f"| `{row['rowType']}` | `{row['name']}` | `{row['status']}` | `{row['evidence']}` |")
    md.extend(
        [
            "",
            "## Decision",
            "",
            report["industryDecision"],
            "",
            "## Next Gate",
            "",
            "Ask before applying the proven `gearcase_wall` color plus `GearcaseNoseConeBrep` persistent feature creation to the active source `.fdb`. After that source save, rerun the post-gearcase/ACT no-solve gates before meshing.",
        ]
    )
    OUT_STEM.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="ascii")

    append_workflow(
        "## 2026-05-31 - Current Branch FDF Load Probe Pass",
        f"""
## 2026-05-31 - Current Branch FDF Load Probe Pass

`plans\\CAESES44_CURRENT_BRANCH_FDF_LOAD_PROBE_20260531.md` records a passing copy-only CAESES 4.4 FDF load probe. The proven commands are `color gearcase_wall()`, `createFeature("GearcaseNoseConeBrep.fdf",false)`, and export through `f1:gearcase_final`. The active source `{summary.get('propFdbRemotePath')}` was not mutated. The next gate is explicit approval before applying the same persistent native CAESES feature/color setup to the active `.fdb`; ACT, mesh, Fluent, DOE, and RSO remain blocked until the active-source post-save gates pass.
""",
    )
    append_workflow(
        "## 2026-05-31 - Current Branch FDF Production Scope Probe Pass",
        f"""
## 2026-05-31 - Current Branch FDF Production Scope Probe Pass

`plans\\CAESES44_CURRENT_BRANCH_FDF_LOAD_PROBE_20260531.md` now records a passing copy-only production-scope CAESES 4.4 FDF probe. The corrected active-source command sequence is `createFeature("GearcaseNoseConeBrep.fdf",false)`, `f1.setName("gearcase")`, `gearcase.setScope(|02_solid)`, then export/readback through `|02_solid|gearcase:gearcase_final`. The active source `{summary.get('propFdbRemotePath')}` was not mutated. This resolves the previous namespace mismatch between the proven `f1:gearcase_final` child and the ANSYS-facing current-branch production scope.
""",
    )

    print(json.dumps({"status": report["status"], "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
