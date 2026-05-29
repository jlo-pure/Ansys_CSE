import argparse
import json
import sys
from pathlib import Path


EXPECTED_NAMES = [
    "stationary_fluid",
    "rotating_fluid",
    "blade_01_side_a",
    "blade_01_side_b",
    "blade_02_side_a",
    "blade_02_side_b",
    "blade_03_side_a",
    "blade_03_side_b",
]


def add_check(checks, name, ok, summary, details=None):
    checks.append(
        {
            "name": name,
            "status": "pass" if ok else "fail",
            "summary": summary,
            "details": details or {},
        }
    )


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def latest_summary(repo_root):
    root = repo_root / "openwater_domain_runs"
    summaries = []
    for pattern in (
        "op_0057_sector_periodic_*/op_0057_side_named_openwater_domain_summary.json",
        "op_0057_side_split_solid_reset_*/op_0057_side_named_openwater_domain_summary.json",
        "op_0057_side_named_reset_*/op_0057_side_named_openwater_domain_summary.json",
    ):
        summaries.extend(root.glob(pattern))
    summaries = sorted(summaries, key=lambda item: item.stat().st_mtime, reverse=True)
    if not summaries:
        raise FileNotFoundError("No side-named OpenProp domain summary found.")
    return summaries[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument("--summary", default="")
    parser.add_argument(
        "--output",
        default="plans/OPENPROP_SIDE_NAMED_DOMAIN_AUDIT_latest.json",
        help="Path relative to repo root unless absolute.",
    )
    args = parser.parse_args()

    repo_root = Path(args.repo_root).resolve()
    summary_path = Path(args.summary) if args.summary else latest_summary(repo_root)
    if not summary_path.is_absolute():
        summary_path = repo_root / summary_path
    output_path = Path(args.output)
    if not output_path.is_absolute():
        output_path = repo_root / output_path

    checks = []
    try:
        summary = load_json(summary_path)
        step_path = Path(summary.get("outStep", ""))
        if not step_path.is_absolute():
            step_path = summary_path.parent / step_path

        add_check(
            checks,
            "summary_success",
            bool(summary.get("success"))
            and bool(summary.get("outStepExists"))
            and int(summary.get("outStepBytes") or 0) > 0,
            "Side-named domain summary reports a written STEP artifact.",
            {
                "summaryPath": str(summary_path),
                "stepPath": str(step_path),
                "outStepBytes": summary.get("outStepBytes"),
            },
        )
        domain_mode = summary.get("domainMode")
        is_sector = domain_mode == "sector_periodic_cutout"
        add_check(
            checks,
            "domain_mode",
            domain_mode in ("full_prop_cutout", "sector_periodic_cutout")
            and int(summary.get("bladeCount") or 0) == 3,
            "Domain is either the full three-blade cutout or the explicit 120-degree sector cutout.",
            {
                "domainMode": domain_mode,
                "includeSideSurfaceBaffles": summary.get("includeSideSurfaceBaffles"),
                "bladeSolidMode": summary.get("bladeSolidMode"),
                "bladeCount": summary.get("bladeCount"),
            },
        )

        if is_sector:
            sector = summary.get("sector") or {}
            kept_labels = [str(label) for label in sector.get("keptCutLabels") or []]
            periodic_planes = sector.get("periodicBoundaryPlanes") or []
            rotating = summary.get("rotatingFluid") or {}
            stationary = summary.get("stationaryFluid") or {}
            add_check(
                checks,
                "sector_periodic_definition",
                abs(float(sector.get("angleDeg") or 0.0) - 120.0) < 1.0e-6
                and len(periodic_planes) == 2
                and {row.get("name") for row in periodic_planes}
                == {"periodic_low", "periodic_high"},
                "Sector summary records the two rotational periodic planes for a 120-degree pitch.",
                {"sector": sector},
            )
            add_check(
                checks,
                "sector_cut_records",
                any("hub" in label.lower() for label in kept_labels)
                and len([label for label in kept_labels if "blade" in label.lower()]) == 1,
                "Sector cut keeps the hub plus one blade in the one-pitch wedge.",
                {"keptCutLabels": kept_labels},
            )
            add_check(
                checks,
                "sector_fluid_bodies",
                int(rotating.get("solids") or 0) == 1
                and int(stationary.get("solids") or 0) == 1
                and float(rotating.get("volume") or 0.0) > 0.0
                and float(stationary.get("volume") or 0.0) > 0.0,
                "Sector domain keeps one valid rotating fluid and one valid stationary fluid body.",
                {"rotatingFluid": rotating, "stationaryFluid": stationary},
            )

            step_text = step_path.read_text(encoding="utf-8", errors="ignore") if step_path.exists() else ""
            missing_names = [name for name in EXPECTED_NAMES[:2] if name not in step_text]
            add_check(
                checks,
                "step_product_names",
                not missing_names,
                "STEP product names preserve sector fluid labels.",
                {"missingNames": missing_names},
            )
            result = {
                "status": "pass" if not [check for check in checks if check["status"] == "fail"] else "fail",
                "checkCount": len(checks),
                "failedCount": len([check for check in checks if check["status"] == "fail"]),
                "summary": "",
                "sourceSummary": str(summary_path),
                "checks": checks,
            }
            failed = [check for check in checks if check["status"] == "fail"]
            result["summary"] = (
                "OpenProp side-named domain audit passed."
                if not failed
                else "OpenProp side-named domain audit failed: "
                + ", ".join(check["name"] for check in failed)
            )
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(result, indent=2), encoding="ascii")
            print(json.dumps(result, indent=2))
            return 0 if not failed else 1

        if summary.get("bladeSolidMode") == "side-split":
            build = summary.get("sideSplitBladeBuild") or {}
            blade_rows = build.get("blades") or []
            valid_blades = [
                row
                for row in blade_rows
                if int(row.get("sectionCount") or 0) == 41
                and (row.get("shape") or {}).get("isValid")
                and int((row.get("shape") or {}).get("solids") or 0) == 1
                and int((row.get("shape") or {}).get("faces") or 0) >= 100
            ]
            add_check(
                checks,
                "side_split_blade_solids",
                len(blade_rows) == 3 and len(valid_blades) == 3,
                "Three valid ruled side-split blade solids were generated from OpenProp section CSVs.",
                {"bladeRows": blade_rows},
            )

            cut_sequence = (
                summary.get("propCutSequence")
                or summary.get("propCutFusionSequence")
                or []
            )
            cut_labels = [row.get("label") for row in cut_sequence]
            rotating = summary.get("rotatingFluid") or {}
            add_check(
                checks,
                "connected_rotating_cutout",
                not bool(summary.get("includeSideSurfaceBaffles"))
                and bool(summary.get("propCutHubFirst"))
                and cut_labels[:1] == ["hub"]
                and int(rotating.get("solids") or 0) == 1
                and int(rotating.get("faces") or 0) >= 300
                and float(rotating.get("volume") or 0.0) > 0.0,
                "Connected side-split cutout keeps one valid high-face-count rotating fluid body.",
                {
                    "includeSideSurfaceBaffles": summary.get("includeSideSurfaceBaffles"),
                    "propCutHubFirst": summary.get("propCutHubFirst"),
                    "cutLabels": cut_labels,
                    "rotatingFluid": rotating,
                },
            )

            step_text = step_path.read_text(encoding="utf-8", errors="ignore") if step_path.exists() else ""
            missing_names = [name for name in EXPECTED_NAMES[:2] if name not in step_text]
            add_check(
                checks,
                "step_product_names",
                not missing_names,
                "STEP product names preserve connected fluid labels.",
                {"missingNames": missing_names},
            )
        else:
            surfaces = summary.get("sideSurfaceBaffles") or []
            surface_names = [row.get("name") for row in surfaces]
            valid_surfaces = [
                row
                for row in surfaces
                if row.get("name")
                and (row.get("shape") or {}).get("isValid")
                and int((row.get("shape") or {}).get("faces") or 0) >= 1
                and int((row.get("shape") or {}).get("edges") or 0) >= 4
            ]
            add_check(
                checks,
                "side_surface_shapes",
                bool(summary.get("includeSideSurfaceBaffles"))
                and len(surfaces) == 6
                and len(valid_surfaces) == 6
                and sorted(surface_names)
                == sorted(name for name in EXPECTED_NAMES if name.startswith("blade_")),
                "Six valid named blade side surfaces were generated.",
                {"surfaceNames": surface_names},
            )

            build = summary.get("sideSurfaceBuild") or {}
            section_rows = build.get("sections") or []
            add_check(
                checks,
                "section_split_counts",
                len(section_rows) == 3
                and all(int(row.get("sectionCount") or 0) == 41 for row in section_rows),
                "Each blade side surface was lofted from 41 OpenProp section CSVs.",
                {"sections": section_rows},
            )

            step_text = step_path.read_text(encoding="utf-8", errors="ignore") if step_path.exists() else ""
            missing_names = [name for name in EXPECTED_NAMES if name not in step_text]
            add_check(
                checks,
                "step_product_names",
                not missing_names,
                "STEP product names preserve fluid and blade-side labels.",
                {"missingNames": missing_names},
            )
    except Exception as exc:
        add_check(
            checks,
            "side_named_domain_audit",
            False,
            str(exc),
            {"exceptionType": type(exc).__name__},
        )

    failed = [check for check in checks if check["status"] == "fail"]
    result = {
        "status": "pass" if not failed else "fail",
        "checkCount": len(checks),
        "failedCount": len(failed),
        "summary": "OpenProp side-named domain audit passed."
        if not failed
        else "OpenProp side-named domain audit failed: "
        + ", ".join(check["name"] for check in failed),
        "sourceSummary": str(summary_path),
        "checks": checks,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="ascii")
    print(json.dumps(result, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
