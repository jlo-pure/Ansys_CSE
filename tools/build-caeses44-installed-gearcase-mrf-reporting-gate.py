import argparse
import csv
import json
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FIRST_CFD = REPO_ROOT / "plans" / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.json"


def read_json(path):
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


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


def listify(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes"}


def prop_wall_reporting_clean_mode(mode):
    return mode in {"prop_solid_named_walls", "fluent_hub_axis_register_split"}


def get_final_reports(summary):
    reports = summary.get("reports")
    if isinstance(reports, dict) and reports:
        return reports
    samples = listify(summary.get("monitorSamples"))
    for sample in reversed(samples):
        if isinstance(sample, dict) and sample:
            return sample
    return {}


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mrf-summary", default=os.environ.get("CAESES_INSTALLED_MRF_SUMMARY", ""))
    parser.add_argument(
        "--out-stem",
        default=os.environ.get(
            "CAESES_INSTALLED_MRF_REPORTING_OUT_STEM",
            "plans/CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530",
        ),
    )
    parser.add_argument(
        "--require-gearcase-wall",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Require at least one named gearcase wall for installed-gearcase branch promotion.",
    )
    args = parser.parse_args()

    summary_path = Path(args.mrf_summary) if args.mrf_summary else None
    summary_exists = bool(summary_path and summary_path.exists())
    summary = read_json(summary_path) if summary_exists else {}
    first_cfd = read_json(FIRST_CFD) if FIRST_CFD.exists() else {}
    model_fidelity = first_cfd.get("modelFidelity") or {}
    boundary = summary.get("boundaryZoneMap") or {}
    prop_selection = boundary.get("selectionEvidence") or {}
    selection = prop_selection.get("gearcaseWallSelection") or {}
    reports = get_final_reports(summary)
    load_accounting = reports.get("installedLoadAccounting") or {}
    installed_reports = reports.get("installedWallGroupReports") or {}

    prop_walls = listify(boundary.get("propWalls"))
    blade_walls = listify(boundary.get("propBladeWalls"))
    hub_walls = listify(boundary.get("propHubWalls"))
    gearcase_walls = listify(boundary.get("gearcaseWalls"))
    shaft_torque_surfaces = listify(load_accounting.get("shaftTorqueSurfaces"))
    prop_coefficient_surfaces = listify(load_accounting.get("propCoefficientSurfaces"))
    full_system_surfaces = listify(load_accounting.get("fullSystemAxialForceSurfaces"))
    gearcase_wall_surfaces = listify(load_accounting.get("gearcaseWallSurfaces"))
    prop_coefficient_surface_mode = load_accounting.get("propCoefficientSurfaceMode", "")

    overlap_with_prop = sorted(set(gearcase_walls).intersection(prop_walls))
    overlap_with_blade = sorted(set(gearcase_walls).intersection(blade_walls))
    overlap_with_hub = sorted(set(gearcase_walls).intersection(hub_walls))
    overlap_with_shaft = sorted(set(gearcase_walls).intersection(shaft_torque_surfaces))
    prop_wall_set = set(prop_walls)
    prop_coefficient_set = set(prop_coefficient_surfaces)
    shaft_torque_set = set(shaft_torque_surfaces)
    gearcase_wall_set = set(gearcase_walls)
    full_system_set = set(full_system_surfaces)
    compact_prop_surfaces = prop_coefficient_surface_mode == "blade_hub_groups"
    prop_coefficient_surfaces_valid = (
        bool(prop_coefficient_set)
        and not prop_coefficient_set.intersection(gearcase_wall_set)
        and (
            prop_coefficient_set == prop_wall_set
            or (compact_prop_surfaces and prop_coefficient_set.issubset(prop_wall_set))
        )
    )
    shaft_torque_surfaces_valid = (
        bool(shaft_torque_set)
        and not shaft_torque_set.intersection(gearcase_wall_set)
        and (
            shaft_torque_set == prop_wall_set
            or (compact_prop_surfaces and shaft_torque_set == prop_coefficient_set)
        )
    )
    full_system_surfaces_valid = full_system_set == prop_coefficient_set.union(gearcase_wall_set)

    gearcase_group = installed_reports.get("gearcase") or {}
    prop_group = installed_reports.get("prop_coefficient") or {}
    full_system_group = installed_reports.get("full_system") or {}
    prop_wall_selection_mode = prop_selection.get("propWallSelectionMode", "")

    checks = {
        "mrfSummaryExists": summary_exists,
        "modelFidelityAxisymmetricNoseCap": model_fidelity.get("class") == "axisymmetric_outboard_nose_cap",
        "modelFidelityNotFullLowerUnit": model_fidelity.get("notFullLowerUnit") is True,
        "mrfRunSucceededOrUnavailable": (summary.get("success") is True) if summary else None,
        "reportsAvailable": bool(reports),
        "propWallSelectionNamed": prop_wall_selection_mode == "prop_solid_named_walls",
        "propWallSelectionRepaired": prop_wall_selection_mode == "fluent_hub_axis_register_split",
        "propWallReportingClean": prop_wall_reporting_clean_mode(prop_wall_selection_mode),
        "gearcaseWallFound": bool(gearcase_walls),
        "gearcaseSelectionRecorded": selection.get("mode") == "name_token_match" and bool(selection.get("gearcaseWalls")),
        "gearcaseExcludedFromPropWalls": not overlap_with_prop,
        "gearcaseExcludedFromBladeWalls": not overlap_with_blade,
        "gearcaseExcludedFromHubWalls": not overlap_with_hub,
        "gearcaseExcludedFromShaftTorque": (
            load_accounting.get("gearcaseIncludedInShaftTorque") is False and not overlap_with_shaft
        ),
        "propCoefficientSurfaceModeAccepted": prop_coefficient_surface_mode
        in {"", "prop_walls", "blade_hub_groups"},
        "propCoefficientSurfacesMatchPropWalls": prop_coefficient_surfaces_valid if reports else False,
        "shaftTorqueSurfacesMatchPropWalls": shaft_torque_surfaces_valid if reports else False,
        "gearcaseSurfacesMatchGearcaseWalls": set(gearcase_wall_surfaces) == set(gearcase_walls) if reports else False,
        "fullSystemIncludesPropAndGearcase": full_system_surfaces_valid if reports else False,
        "gearcaseGroupReportAvailable": as_bool(gearcase_group.get("available")),
        "propGroupReportAvailable": as_bool(prop_group.get("available")),
        "fullSystemGroupReportAvailable": as_bool(full_system_group.get("available")),
    }

    if not summary_exists:
        status = "INSTALLED_MRF_REPORTING_BLOCKED_MISSING_SUMMARY"
        decision = "No PyFluent MRF summary was provided; installed gearcase load accounting cannot be verified."
    elif not checks["reportsAvailable"]:
        status = "INSTALLED_MRF_REPORTING_BLOCKED_NO_REPORTS"
        decision = "The MRF summary exists, but no final solution reports were found."
    elif not checks["propWallReportingClean"]:
        status = "INSTALLED_MRF_REPORTING_BLOCKED_PROP_WALL_FALLBACK"
        decision = "The MRF run used rotating-domain fallback for propeller load surfaces; named prop_solid walls or a controlled Fluent hub-axis split are required before convergence."
    elif args.require_gearcase_wall and not checks["gearcaseWallFound"]:
        status = "INSTALLED_MRF_REPORTING_BLOCKED_NO_GEARCASE_WALL"
        decision = "The MRF run did not expose a named gearcase wall, so installed-propeller load accounting is not proven."
    elif all(
        checks.get(name) is True
        for name in (
            "propWallReportingClean",
            "gearcaseWallFound",
            "gearcaseSelectionRecorded",
            "gearcaseExcludedFromPropWalls",
            "gearcaseExcludedFromBladeWalls",
            "gearcaseExcludedFromHubWalls",
            "gearcaseExcludedFromShaftTorque",
            "propCoefficientSurfaceModeAccepted",
            "propCoefficientSurfacesMatchPropWalls",
            "shaftTorqueSurfacesMatchPropWalls",
            "gearcaseSurfacesMatchGearcaseWalls",
            "fullSystemIncludesPropAndGearcase",
            "gearcaseGroupReportAvailable",
            "propGroupReportAvailable",
            "fullSystemGroupReportAvailable",
            "modelFidelityAxisymmetricNoseCap",
            "modelFidelityNotFullLowerUnit",
        )
    ):
        status = "INSTALLED_MRF_REPORTING_GATE_PASS"
        decision = "Installed gearcase load accounting is separated correctly: prop coefficients and shaft torque exclude gearcase_wall."
    else:
        status = "INSTALLED_MRF_REPORTING_GATE_FAIL"
        decision = "Installed gearcase load accounting failed at least one separation/reporting check."

    rows = []
    for key, value in checks.items():
        rows.append(
            {
                "rowType": "check",
                "name": key,
                "status": "pending" if value is None else ("pass" if value else "fail"),
                "value": fmt(value),
            }
        )
    for name, surfaces in (
        ("propWalls", prop_walls),
        ("gearcaseWalls", gearcase_walls),
        ("propCoefficientSurfaces", prop_coefficient_surfaces),
        ("shaftTorqueSurfaces", shaft_torque_surfaces),
        ("fullSystemAxialForceSurfaces", full_system_surfaces),
    ):
        rows.append({"rowType": "surface_set", "name": name, "status": "recorded", "value": ";".join(surfaces)})

    output = {
        "status": status,
        "decision": decision,
        "mrfSummary": str(summary_path or ""),
        "modelFidelityClass": model_fidelity.get("class", ""),
        "notFullLowerUnit": model_fidelity.get("notFullLowerUnit") is True,
        "checks": checks,
        "propWallSelectionMode": prop_wall_selection_mode,
        "propWallSelectionNamed": checks["propWallSelectionNamed"],
        "propWallSelectionRepaired": checks["propWallSelectionRepaired"],
        "propWallReportingClean": checks["propWallReportingClean"],
        "propCoefficientSurfaceMode": prop_coefficient_surface_mode,
        "propWallCount": len(prop_walls),
        "surfaceSets": {
            "propWalls": prop_walls,
            "propBladeWalls": blade_walls,
            "propHubWalls": hub_walls,
            "gearcaseWalls": gearcase_walls,
            "propCoefficientSurfaces": prop_coefficient_surfaces,
            "shaftTorqueSurfaces": shaft_torque_surfaces,
            "gearcaseWallSurfaces": gearcase_wall_surfaces,
            "fullSystemAxialForceSurfaces": full_system_surfaces,
        },
        "overlaps": {
            "gearcaseWithPropWalls": overlap_with_prop,
            "gearcaseWithBladeWalls": overlap_with_blade,
            "gearcaseWithHubWalls": overlap_with_hub,
            "gearcaseWithShaftTorqueSurfaces": overlap_with_shaft,
        },
        "installedReportGroups": {
            "prop_coefficient": prop_group,
            "gearcase": gearcase_group,
            "full_system": full_system_group,
        },
        "industryDecision": (
            "Propeller KT, KQ, eta0, and shaft torque must stay scoped to rotating propeller surfaces. "
            "The stationary gearcase wall is an installed-system force contribution and must be reported separately."
        ),
        "researchBasis": [
            "ITTC Open Water Test procedure defines propeller thrust/torque coefficients and documents fairings/appendage forces separately: https://ittc.info/media/11808/75-02-03-021.pdf",
            "Ansys Fluent MRF model uses separate rotating and stationary subdomains; the stationary gearcase should not be silently included in rotating shaft torque: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_th/flu_th_sec_mrf.html",
        ],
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
        "# CAESES44 User TIP0.15 Installed Gearcase MRF Reporting Gate - 2026-05-30",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Purpose",
        "",
        "This gate prevents an installed outboard gearcase CFD run from being promoted unless the stationary `gearcase_wall` is separated from propeller coefficient and shaft-torque reports. Source-named `prop_solid` blade/hub walls are preferred; a controlled Fluent hub-axis register split is accepted only as a reporting repair gate.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        "ITTC open-water practice keeps propeller thrust/torque coefficients tied to propeller measurements while fairings, ducts, pods, and appendages are documented or measured separately. Fluent MRF practice also treats rotating and stationary subdomains separately. Therefore `gearcase_wall` can contribute to installed-system axial force, but not to propeller shaft torque.",
        "",
        "This first installed branch is also constrained to `axisymmetric_outboard_nose_cap` fidelity. It is not a full lower-unit/skeg, exhaust-flow, or shaft-leakage model.",
        "",
        "Sources:",
        "",
        "- https://ittc.info/media/11808/75-02-03-021.pdf",
        "- https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_th/flu_th_sec_mrf.html",
        "",
        "## Checks",
        "",
        "| Check | Result |",
        "|---|---:|",
    ]
    for key, value in checks.items():
        state = "PENDING" if value is None else ("PASS" if value else "FAIL")
        lines.append(f"| `{key}` | `{state}` |")
    lines += [
        "",
        "## Surface Sets",
        "",
        "| Set | Surfaces |",
        "|---|---|",
        f"| `propWalls` | `{'; '.join(prop_walls)}` |",
        f"| `gearcaseWalls` | `{'; '.join(gearcase_walls)}` |",
        f"| `shaftTorqueSurfaces` | `{'; '.join(shaft_torque_surfaces)}` |",
        f"| `fullSystemAxialForceSurfaces` | `{'; '.join(full_system_surfaces)}` |",
        "",
        "## Next Gate",
        "",
        "Run this after the gearcase object-path, shape, stationary-domain, wall-label, mesh, and short signed-MRF gates produce a PyFluent summary. Passing this gate does not by itself make the branch DOE/RSO-ready; it only proves load accounting is not mixing stationary gearcase loads into propeller coefficients.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0 if status in {"INSTALLED_MRF_REPORTING_GATE_PASS", "INSTALLED_MRF_REPORTING_BLOCKED_MISSING_SUMMARY"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
