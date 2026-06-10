import argparse
import csv
import importlib.util
import json
import re
import sys
from pathlib import Path


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def as_bool(value):
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes")


def as_float(value):
    if value is None or value == "":
        return None
    return float(value)


def find_row(rows, token):
    for row in rows:
        if token in str(row.get("run", "")):
            return row
    return None


def add_check(checks, name, ok, summary, details=None):
    checks.append(
        {
            "name": name,
            "status": "pass" if ok else "fail",
            "summary": summary,
            "details": details or {},
        }
    )


def mesh_transcript_metrics(run_dir):
    transcript_paths = sorted(Path(run_dir).glob("fluent-*.trn"))
    transcript = transcript_paths[0].read_text(encoding="utf-8", errors="ignore") if transcript_paths else ""
    cells_match = re.search(r"(?m)^-+\s+(\d+) cells were created", transcript)
    quality_match = re.search(r"minimum Orthogonal Quality of:\s+([0-9.]+)", transcript)
    zones_match = re.search(r"Total Number of Cell Zones\s+:\s+(\d+)", transcript)
    stair_match = re.search(r"Stair-stepping of all boundary layers occurred at\s+(\d+) locations", transcript)
    surface_skew_matches = re.findall(
        r"final maximum surface skewness is\s+([0-9]+(?:\.[0-9]+)?)",
        transcript,
    )
    return {
        "cellCount": int(cells_match.group(1)) if cells_match else 0,
        "minOrthogonalQuality": float(quality_match.group(1)) if quality_match else 0.0,
        "cellZones": int(zones_match.group(1)) if zones_match else 0,
        "stairStepLocations": int(stair_match.group(1)) if stair_match else 0,
        "maxSurfaceSkewness": float(surface_skew_matches[-1]) if surface_skew_matches else 0.0,
        "transcriptPath": str(transcript_paths[0]) if transcript_paths else "",
        "transcriptHead": transcript[:2000],
    }


def import_mrf_runner(repo_root):
    runner = repo_root / "tools" / "run-openprop-pyfluent-mrf-smoke.py"
    spec = importlib.util.spec_from_file_location("openprop_mrf_runner", runner)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def import_workbench_output_converter(repo_root):
    runner = repo_root / "tools" / "convert-caeses44-current-branch-mrf-to-workbench-outputs.py"
    spec = importlib.util.spec_from_file_location("caeses44_workbench_output_converter", runner)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_boundary_selection(repo_root, checks):
    module = import_mrf_runner(repo_root)
    metrics = {
        "rotating_fluid-solid:1": {
            "area": 1.084366869525529,
            "centroid": [-0.0001204765807010613, 0.0001047477468304688, 0.0002066389573895249],
        },
        "rotating_fluid-solid:19564": {
            "area": 0.07076623430712213,
            "centroid": [-0.0001987733697220709, -0.0003038514744593935, -0.0001828221300575095],
        },
        "rotating_fluid-solid:19564-shadow": {
            "area": 0.07076623430712213,
            "centroid": [-0.0001987733697220679, -0.0003038514744593982, -0.0001828221300575091],
        },
        "rotating_fluid-solid:1-non-overlapping": {
            "area": 0.0005676226239422912,
            "centroid": [0.08155598656028407, 0.06824906871679057, 0.0617540512379835],
        },
        "stationary_fluid-solid:1": {
            "area": 25.52997856899105,
            "centroid": [0.1905248702115238, -2.84358888627696e-05, 2.09002130928745e-05],
        },
        "stationary_fluid-solid:1:002": {
            "area": 7.290577665502813,
            "centroid": [1.524, -9.23690904980879e-05, 2.49796244285278e-06],
        },
        "stationary_fluid-solid:1:003": {
            "area": 7.28943153657572,
            "centroid": [-1.143000000000001, 2.26734785087562e-05, 6.32128138140602e-05],
        },
        "stationary_fluid-solid:19563": {
            "area": 1.084188713931792,
            "centroid": [-0.0001840324217769731, 4.73567781965008e-05, 0.0002052535893336155],
        },
        "stationary_fluid-solid:19563-non-overlapping": {
            "area": 0.0002832461874972945,
            "centroid": [-0.03502345377796319, 0.04319072222767366, 0.04963096541986343],
        },
    }
    zones = module.choose_boundary_zones(metrics)
    expected = {
        "inlet": "stationary_fluid-solid:1:003",
        "outlet": "stationary_fluid-solid:1:002",
        "farfield": "stationary_fluid-solid:1",
        "stationaryInterface": "stationary_fluid-solid:19563",
        "rotatingInterface": "rotating_fluid-solid:1",
        "propWalls": ["rotating_fluid-solid:19564", "rotating_fluid-solid:19564-shadow"],
    }
    ok = all(zones.get(key) == value for key, value in expected.items())
    add_check(
        checks,
        "boundary_zone_selector_fixture",
        ok,
        "Geometry-based zone selector reproduces the accepted op_0057 boundary map.",
        {"actual": zones, "expected": expected},
    )

    installed_metrics = dict(metrics)
    installed_metrics["gearcase_wall"] = {
        "area": 0.024,
        "centroid": [-0.18, 0.0, 0.0],
    }
    installed_zones = module.choose_boundary_zones(installed_metrics)
    installed_zones = module.assign_gearcase_wall_groups_from_names(
        installed_zones,
        installed_metrics,
        "gearcase_wall,gearcase,nosecone,nose_cone",
    )
    installed_selection = installed_zones.get("selectionEvidence", {}).get("gearcaseWallSelection", {})
    installed_ok = (
        installed_zones.get("propWalls") == expected["propWalls"]
        and installed_zones.get("gearcaseWalls") == ["gearcase_wall"]
        and "gearcase_wall" not in installed_zones.get("propBladeWalls", [])
        and installed_selection.get("excludedFromShaftTorque") is True
        and installed_selection.get("excludedFromPropCoefficientSurfaces") is True
    )
    add_check(
        checks,
        "installed_gearcase_wall_selector",
        installed_ok,
        "Named gearcase_wall surfaces are tracked as stationary installed-system loads and excluded from prop coefficients and shaft torque.",
        {"actual": installed_zones},
    )

    installed_shadow_cap_metrics = {
        "stationary_fluid-solid:1:004": {
            "area": 25.537662471,
            "centroid": [0.1905, 0.0, 0.0],
        },
        "stationary_fluid-solid:1": {
            "area": 7.296241955,
            "centroid": [1.524, 0.0, 0.0],
        },
        "stationary_fluid-solid:1:005": {
            "area": 7.29623609,
            "centroid": [-1.143, 0.0, 0.0],
        },
        "rotating_fluid-solid-stationary_fluid-solid_2": {
            "area": 0.902963395,
            "centroid": [-0.04862, 0.0, 0.0],
        },
        "rotating_fluid-solid-stationary_fluid-solid_2-shadow": {
            "area": 0.902963395,
            "centroid": [-0.04862, 0.0, 0.0],
        },
        "rotating_fluid-solid-stationary_fluid-solid_3": {
            "area": 0.192079744,
            "centroid": [0.2286, 0.0, 0.0],
        },
        "rotating_fluid-solid-stationary_fluid-solid_3-shadow": {
            "area": 0.192079744,
            "centroid": [0.2286, 0.0, 0.0],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_254": {
            "area": 0.093694407,
            "centroid": [-0.00299, 0.00042, 0.0],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_254:006": {
            "area": 0.036983761,
            "centroid": [-0.00484, 0.0, 0.0],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_255": {
            "area": 0.024742715,
            "centroid": [0.01293, 0.0, 0.0],
        },
    }
    shadow_cap_zones = module.choose_boundary_zones(
        installed_shadow_cap_metrics,
        domain_topology="full",
        axial_flow_direction="minus-x-to-plus-x",
    )
    shadow_cap_selection = shadow_cap_zones.get("selectionEvidence") or {}
    shadow_cap_expected_walls = [
        "rotating_fluid-solid:1-stationary_fluid-solid_254",
        "rotating_fluid-solid:1-stationary_fluid-solid_254:006",
        "rotating_fluid-solid:1-stationary_fluid-solid_255",
    ]
    shadow_cap_excluded = shadow_cap_selection.get(
        "excludedRotatingStationaryCouplingWallCandidates"
    ) or []
    shadow_cap_ok = (
        shadow_cap_zones.get("propWalls") == shadow_cap_expected_walls
        and "rotating_fluid-solid-stationary_fluid-solid_3" in shadow_cap_excluded
        and "rotating_fluid-solid-stationary_fluid-solid_3-shadow" in shadow_cap_excluded
        and shadow_cap_zones.get("rotatingInterface")
        == "rotating_fluid-solid-stationary_fluid-solid_2"
        and shadow_cap_zones.get("stationaryInterface")
        == "rotating_fluid-solid-stationary_fluid-solid_2-shadow"
    )
    add_check(
        checks,
        "installed_shadow_cap_prop_wall_selector",
        shadow_cap_ok,
        "Rotating/stationary coupling wall-shadow pairs are excluded from fallback prop-wall force integration.",
        {"actual": shadow_cap_zones, "expectedPropWalls": shadow_cap_expected_walls},
    )

    side_split_metrics = {
        "stationary_fluid-solid:1:002": {
            "area": 25.53430021831066,
            "centroid": [0.19049741801184, 9.955182669862181e-06, -3.162765492780062e-05],
        },
        "stationary_fluid-solid:1:003": {
            "area": 7.293306112868775,
            "centroid": [1.523999999999999, 4.719174752381814e-05, -5.593721996330665e-05],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid": {
            "area": 0.04055468032329501,
            "centroid": [0.001709195599584611, 0.1006567887978305, -0.05912743879925354],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_2": {
            "area": 0.0405547688975131,
            "centroid": [0.001709311372132193, -0.1015344232920445, -0.05760776715454867],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_4": {
            "area": 0.04055314397262325,
            "centroid": [0.001710310156771385, 0.0008818464030188511, 0.1167345603221737],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_5": {
            "area": 0.0497600519791687,
            "centroid": [-0.0001658178033744076, 5.049344014660982e-06, 3.26409777313916e-06],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_3": {
            "area": 0.01016049383694278,
            "centroid": [-0.07143749999999999, 7.322838847141292e-07, -2.304532974567647e-05],
        },
        "rotating_fluid-solid:1-stationary_fluid-solid_1": {
            "area": 0.01015269858636356,
            "centroid": [0.07143749999999999, -1.409877703255225e-05, -1.931473466642215e-05],
        },
        "rotating_fluid-solid-stationary_fluid-solid_1": {
            "area": 1.083707699106244,
            "centroid": [-3.767930265906761e-06, 6.071871375422505e-06, 2.180383100170991e-05],
        },
        "stationary_fluid-solid:1": {
            "area": 7.293518204059112,
            "centroid": [-1.143, -1.384617182458299e-05, -2.29443821944736e-05],
        },
        "rotating_fluid-solid-stationary_fluid-solid_1-shadow": {
            "area": 1.083707699106244,
            "centroid": [-3.767930265914945e-06, 6.071871375443373e-06, 2.180383100171831e-05],
        },
    }
    side_split_zones = module.choose_boundary_zones(side_split_metrics)
    side_split_expected = {
        "inlet": "stationary_fluid-solid:1",
        "outlet": "stationary_fluid-solid:1:003",
        "farfield": "stationary_fluid-solid:1:002",
        "stationaryInterface": "rotating_fluid-solid-stationary_fluid-solid_1-shadow",
        "rotatingInterface": "rotating_fluid-solid-stationary_fluid-solid_1",
        "propWalls": [
            "rotating_fluid-solid:1-stationary_fluid-solid",
            "rotating_fluid-solid:1-stationary_fluid-solid_1",
            "rotating_fluid-solid:1-stationary_fluid-solid_2",
            "rotating_fluid-solid:1-stationary_fluid-solid_3",
            "rotating_fluid-solid:1-stationary_fluid-solid_4",
            "rotating_fluid-solid:1-stationary_fluid-solid_5",
        ],
    }
    side_split_ok = all(side_split_zones.get(key) == value for key, value in side_split_expected.items())
    add_check(
        checks,
        "side_split_shadow_interface_boundary_selector",
        side_split_ok,
        "Boundary selector accepts connected side-split meshes where the stationary interface is a shadow zone.",
        {"actual": side_split_zones, "expected": side_split_expected},
    )

    fragmented_wall_metrics = {
        "stationary_fluid-solid:1": {
            "area": 25.5299785689911,
            "centroid": [0.190524870211523, -2.84358888615693e-05, 2.09002130936572e-05],
        },
        "stationary_fluid-solid:1:003": {
            "area": 7.29057766550281,
            "centroid": [1.524, -9.23690904977986e-05, 2.49796244312689e-06],
        },
        "stationary_fluid-solid:1:004": {
            "area": 7.28943153657572,
            "centroid": [-1.143, 2.26734785091636e-05, 6.32128138135728e-05],
        },
        "rotating_fluid-solid:1": {
            "area": 1.08673515951999,
            "centroid": [-9.65549965169662e-05, 9.5187909646225e-06, 1.4940120165435e-05],
        },
        "stationary_fluid-solid:4330": {
            "area": 1.08633689633391,
            "centroid": [1.60803780506195e-05, 9.00871126136278e-05, 6.8315921565224e-05],
        },
        "rotating_fluid-solid:4331": {
            "area": 0.158435520125102,
            "centroid": [0.00353432146234625, -5.22818774737061e-05, -2.89351012365589e-05],
        },
        "rotating_fluid-solid:4331:13600-p-13627": {
            "area": 4.50195663666137e-07,
            "centroid": [-0.0527102071418715, 0.0554839467521887, 0.178155336314137],
        },
        "rotating_fluid-solid:4331:13636": {
            "area": 3.64959140724903e-07,
            "centroid": [-0.0527470584568132, -0.159563481800493, -0.0204351362472966],
        },
        "rotating_fluid-solid:4331:13600-p-13627-shadow": {
            "area": 4.50195663666137e-07,
            "centroid": [-0.0527102071418715, 0.0554839467521887, 0.178155336314137],
        },
        "rotating_fluid-solid:4331:13636-shadow": {
            "area": 3.64959140724903e-07,
            "centroid": [-0.0527470584568132, -0.159563481800493, -0.0204351362472966],
        },
    }
    fragmented_zones = module.choose_boundary_zones(
        fragmented_wall_metrics,
        domain_topology="full",
        axial_flow_direction="minus-x-to-plus-x",
    )
    fragmented_selection = fragmented_zones.get("selectionEvidence") or {}
    fragmented_classification = fragmented_selection.get("propWallGroupClassification") or {}
    fragmented_expected_walls = [
        "rotating_fluid-solid:4331",
        "rotating_fluid-solid:4331:13600-p-13627",
        "rotating_fluid-solid:4331:13636",
        "rotating_fluid-solid:4331:13600-p-13627-shadow",
        "rotating_fluid-solid:4331:13636-shadow",
    ]
    fragmented_ok = (
        fragmented_zones.get("propWalls") == fragmented_expected_walls
        and fragmented_zones.get("propBladeWalls") == fragmented_expected_walls
        and fragmented_zones.get("propHubWalls") == []
        and fragmented_classification.get("mode") == "dominant_wall_with_tiny_suffix_fragments"
        and fragmented_zones.get("stationaryInterface") == "stationary_fluid-solid:4330"
        and fragmented_zones.get("rotatingInterface") == "rotating_fluid-solid:1"
    )
    add_check(
        checks,
        "fragmented_prop_wall_boundary_selector",
        fragmented_ok,
        "Boundary selector treats tiny Fluent-created prop-wall suffix/shadow zones as blade fragments, not hub walls.",
        {"actual": fragmented_zones, "expectedPropWalls": fragmented_expected_walls},
    )

    restart_metrics = dict(side_split_metrics)
    restart_metrics.pop("rotating_fluid-solid-stationary_fluid-solid_1-shadow")
    restart_zones = module.choose_boundary_zones(restart_metrics)
    restart_expected = dict(side_split_expected)
    restart_expected["stationaryInterface"] = "rotating_fluid-solid-stationary_fluid-solid_1"
    restart_ok = all(restart_zones.get(key) == value for key, value in restart_expected.items())
    restart_ok = (
        restart_ok
        and restart_zones.get("selectionEvidence", {}).get("interfaceSelectionMode")
        == "interior_restart"
    )
    add_check(
        checks,
        "side_split_interior_restart_boundary_selector",
        restart_ok,
        "Boundary selector accepts connected side-split restarts after the rotor/stator pair is converted to interior.",
        {"actual": restart_zones, "expected": restart_expected},
    )

    sector_metrics = {
        "stationary_fluid-solid:1:005": {
            "area": 6.345711079374541,
            "centroid": [0.1905000000000018, 0.0003031616250500574, 0.905779],
        },
        "stationary_fluid-solid:1:002": {
            "area": 3.951282445078523,
            "centroid": [0.1959588538307449, 0.6758726524069163, 0.3899],
        },
        "stationary_fluid-solid:1": {
            "area": 3.951282337013149,
            "centroid": [0.1959588539339095, -0.6756242760473271, 0.3901],
        },
        "stationary_fluid-solid:1:003": {
            "area": 1.484985632971515,
            "centroid": [1.523999999999996, 0.0001974319198814337, 0.62],
        },
        "stationary_fluid-solid:1:006": {
            "area": 1.484985631418086,
            "centroid": [-1.143000000000002, 0.0001974347590633966, 0.62],
        },
        "stationary_fluid-solid:1:007": {
            "area": 0.615846928010797,
            "centroid": [0.190500878523276, 1.257293678135007, 0.858402],
        },
        "stationary_fluid-solid:1:004": {
            "area": 0.6158469144162827,
            "centroid": [0.1904991364300656, -1.256747016546373, 0.8592],
        },
        "rotating_fluid-solid-stationary_fluid-solid_1-shadow": {
            "area": 0.3625268267002102,
            "centroid": [2.03018784038735e-05, 6.4271216245095e-05, 0.12],
        },
        "rotating_fluid-solid-stationary_fluid-solid_1": {
            "area": 0.3625268267002101,
            "centroid": [2.03018784038657e-05, 6.42712162451013e-05, 0.12],
        },
        "rotating_fluid-solid:1": {
            "area": 0.2739757364289472,
            "centroid": [0.0002435785219160158, 0.0001501569754064618, 0.13],
        },
    }
    sector_zones = module.choose_boundary_zones(sector_metrics, domain_topology="sector")
    sector_expected = {
        "domainTopology": "sector_periodic",
        "inlet": "stationary_fluid-solid:1:006",
        "outlet": "stationary_fluid-solid:1:003",
        "farfield": "stationary_fluid-solid:1:005",
        "farfieldZones": [
            "stationary_fluid-solid:1:004",
            "stationary_fluid-solid:1:005",
            "stationary_fluid-solid:1:007",
        ],
        "periodicLow": "stationary_fluid-solid:1:002",
        "periodicHigh": "stationary_fluid-solid:1",
        "stationaryInterface": "rotating_fluid-solid-stationary_fluid-solid_1-shadow",
        "rotatingInterface": "rotating_fluid-solid-stationary_fluid-solid_1",
        "propWalls": ["rotating_fluid-solid:1"],
    }
    sector_ok = all(sector_zones.get(key) == value for key, value in sector_expected.items())
    sector_ok = (
        sector_ok
        and sector_zones.get("selectionEvidence", {})
        .get("periodicPairSelection", {})
        .get("lowHigh")
        == ["stationary_fluid-solid:1:002", "stationary_fluid-solid:1"]
    )
    add_check(
        checks,
        "sector_periodic_boundary_selector",
        sector_ok,
        "Boundary selector identifies inlet, outlet, farfield fragments, prop wall, interface, and rotational periodic pair for the 120-degree sector.",
        {"actual": sector_zones, "expected": sector_expected},
    )

    sector_restart_metrics = dict(sector_metrics)
    sector_restart_metrics.pop("rotating_fluid-solid-stationary_fluid-solid_1-shadow")
    sector_restart_metrics["sector_periodic"] = {"area": None, "centroid": None}
    sector_restart_zones = module.choose_boundary_zones(sector_restart_metrics, domain_topology="sector")
    sector_restart_expected = dict(sector_expected)
    sector_restart_expected["stationaryInterface"] = "rotating_fluid-solid-stationary_fluid-solid_1"
    sector_restart_ok = all(
        sector_restart_zones.get(key) == value
        for key, value in sector_restart_expected.items()
    )
    sector_restart_ok = (
        sector_restart_ok
        and sector_restart_zones.get("selectionEvidence", {}).get("interfaceSelectionMode")
        == "interior_restart"
        and sector_restart_zones.get("selectionEvidence", {})
        .get("periodicPairSelection", {})
        .get("lowHigh")
        == ["stationary_fluid-solid:1:002", "stationary_fluid-solid:1"]
    )
    add_check(
        checks,
        "sector_periodic_restart_boundary_selector",
        sector_restart_ok,
        "Boundary selector accepts saved sector-periodic case/data restarts after Fluent collapses the rotor/stator pair to an interior surface.",
        {"actual": sector_restart_zones, "expected": sector_restart_expected},
    )


def test_mesh_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_MESH_REFINEMENT_AUDIT_20260523.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_MESH_REFINEMENT_AUDIT_20260523.json"
    rows = load_csv(csv_path)
    json_rows = load_json(json_path)
    add_check(
        checks,
        "mesh_audit_parse",
        len(rows) == len(json_rows) and len(rows) >= 8,
        "Mesh audit CSV/JSON parse and row counts match.",
        {"csvRows": len(rows), "jsonRows": len(json_rows)},
    )

    baseline = find_row(rows, "baseline_recheck")
    volrefine = find_row(rows, "volrefine_nobl_g60_v120")
    baseline_ok = (
        baseline is not None
        and as_bool(baseline.get("success"))
        and as_float(baseline.get("cells")) >= 500000
        and as_float(baseline.get("minOrthogonalQuality")) >= 0.05
    )
    volrefine_ok = (
        volrefine is not None
        and as_bool(volrefine.get("success"))
        and as_float(volrefine.get("cells")) > as_float(baseline.get("cells"))
        and as_float(volrefine.get("minOrthogonalQuality")) >= 0.05
    )
    add_check(
        checks,
        "mesh_known_good_branches",
        baseline_ok and volrefine_ok,
        "Baseline and volume-only refinement remain the only accepted mesh branches.",
        {"baseline": baseline, "volumeRefine": volrefine},
    )

    failed_surface_rows = [
        row
        for row in rows
        if not as_bool(row.get("success"))
        and as_float(row.get("surfaceMaxMm")) < 60.0
        and as_float(row.get("invalidCells")) > 0
    ]
    prism_rows = [
        row
        for row in rows
        if not as_bool(row.get("success"))
        and as_bool(row.get("boundaryLayerEnabled"))
        and as_bool(row.get("prismStairStep"))
    ]
    add_check(
        checks,
        "mesh_failure_envelope",
        len(failed_surface_rows) >= 3 and len(prism_rows) >= 2,
        "Surface/prism refinement failure envelope is preserved as regression evidence.",
        {
            "failedSurfaceRows": [row.get("run") for row in failed_surface_rows],
            "failedPrismRows": [row.get("run") for row in prism_rows],
        },
    )


def test_mrf_comparison(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_VOLREFINE_MRF_COMPARISON_20260523.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_VOLREFINE_MRF_COMPARISON_20260523.json"
    rows = load_csv(csv_path)
    json_rows = load_json(json_path)
    add_check(
        checks,
        "mrf_comparison_parse",
        len(rows) == len(json_rows) and len(rows) >= 4,
        "MRF comparison CSV/JSON parse and row counts match.",
        {"csvRows": len(rows), "jsonRows": len(json_rows)},
    )

    jump = find_row(rows, "volrefine_g60_v120_it100")
    settled = find_row(rows, "volrefine_g60_v120_it150")
    wallfield = find_row(rows, "wallfield_it150")
    ok = (
        jump is not None
        and settled is not None
        and wallfield is not None
        and as_float(jump.get("absKQ")) > 0.003
        and as_float(settled.get("absKQ")) < 0.0015
        and as_float(wallfield.get("absKQ")) < 0.0015
        and as_float(settled.get("massFlowImbalancePctOfInlet")) < 0.001
    )
    add_check(
        checks,
        "mrf_low_torque_regression_state",
        ok,
        "Volume-only refinement remains a rejected low-torque state after restart settling.",
        {"jump": jump, "settled": settled, "wallfield": wallfield},
    )


def test_model_setup_sensitivity(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_MODEL_SETUP_SENSITIVITY_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_MODEL_SETUP_SENSITIVITY_20260525.json"
    rows = load_csv(csv_path)
    json_data = load_json(json_path)
    json_rows = json_data.get("rows") or []

    by_label = {row.get("label"): row for row in rows}
    baseline = by_label.get("baseline_sst_it100_from_150")
    low_turb = by_label.get("sst_low_turbulence_it100")
    realizable = by_label.get("realizable_ke_it100")

    ok = (
        len(rows) == len(json_rows) == 3
        and baseline is not None
        and low_turb is not None
        and realizable is not None
        and baseline.get("model") == "k-omega"
        and baseline.get("submodel") == "sst"
        and low_turb.get("model") == "k-omega"
        and low_turb.get("submodel") == "sst"
        and abs(as_float(low_turb.get("inletTurbulenceIntensity")) - 0.01) < 1.0e-9
        and abs(as_float(low_turb.get("inletTurbulenceViscosityRatio")) - 1.0) < 1.0e-9
        and realizable.get("model") == "k-epsilon"
        and realizable.get("submodel") == "realizable"
        and 0.79 < as_float(baseline.get("absKT")) < 0.82
        and 0.18 < as_float(baseline.get("absKQ")) < 0.19
        and abs(as_float(low_turb.get("deltaAbsKTFromBaseline"))) < 0.001
        and abs(as_float(low_turb.get("deltaAbsKQFromBaseline"))) < 0.001
        and abs(as_float(realizable.get("deltaAbsKTFromBaseline"))) < 0.005
        and abs(as_float(realizable.get("deltaAbsKQFromBaseline"))) < 0.001
        and as_float(realizable.get("ktRatioToOpenProp")) > 3.5
        and as_float(realizable.get("kqRatioToOpenProp")) > 3.0
    )
    add_check(
        checks,
        "model_setup_sensitivity",
        ok,
        "Low turbulence and realizable k-epsilon variants remain close to the SST baseline and high versus OpenProp.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "rows": rows,
            "jsonRows": len(json_rows),
            "conclusion": json_data.get("conclusion"),
        },
    )


def test_rootoverlap_coefficient_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.csv"
    radial_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_RADIAL_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.json"
    rows = load_csv(csv_path)
    radial_rows = load_csv(radial_csv_path)
    audit = load_json(json_path)
    final = rows[-1] if rows else {}
    diagnostics = audit.get("diagnostics") or {}
    geometry = audit.get("geometry") or {}

    ok = (
        len(rows) == 6
        and len(radial_rows) >= 8
        and final.get("iteration") == "150"
        and diagnostics.get("nativeReportIsPeriodicFullEquivalent") is True
        and 2.95 < as_float(final.get("nativePressureToManualSectorMomentRatio")) < 3.05
        and 2.8 < as_float(final.get("nativePressureToManualSectorForceRatio")) < 3.1
        and 2.9 < as_float(final.get("nativeFullTorqueVsOpenPropFull")) < 3.1
        and 0.95 < as_float(final.get("nativeDivRepeatTorqueVsOpenPropFull")) < 1.05
        and 2.9 < as_float(final.get("nativeDivRepeatTorqueVsExpectedSector")) < 3.1
        and 2.9 < as_float(final.get("manualSectorPressureTorqueVsExpectedSector")) < 3.1
        and geometry.get("sectorRepeatMatchesBladeCount") is True
        and geometry.get("keptCutLabels") == ["blade_01_side_split", "hub"]
    )
    add_check(
        checks,
        "rootoverlap_coefficient_audit",
        ok,
        "Root-overlap audit confirms native Fluent reports are periodic-full-equivalent while the physical sector remains over-loaded versus the one-sector OpenProp target.",
        {
            "csvPath": str(csv_path),
            "radialCsvPath": str(radial_csv_path),
            "jsonPath": str(json_path),
            "final": final,
            "diagnostics": diagnostics,
            "geometry": geometry,
        },
    )


def test_section_loading_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTION_LOADING_AUDIT_20260525.csv"
    sections_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_SECTION_LOADING_AUDIT_SECTIONS_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTION_LOADING_AUDIT_20260525.json"
    rows = load_csv(csv_path)
    sections = load_csv(sections_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    by_category = diagnostics.get("torqueRatioByCategory") or {}
    final = rows[-1] if rows else {}

    section_count_from_bins = sum(int(row.get("openPropSectionCount") or 0) for row in rows)
    root = by_category.get("blade_root_to_50R") or {}
    mid = by_category.get("blade_50_to_80R") or {}
    outer = by_category.get("blade_80_to_100R") or {}

    ok = (
        len(rows) == 8
        and len(sections) == 40
        and diagnostics.get("sectionCount") == 40
        and section_count_from_bins == 40
        and 0.69 < as_float(diagnostics.get("openPropSectorTorqueNmFromSections")) < 0.70
        and 2.95
        < as_float(diagnostics.get("fluentPressureAbsVsOpenPropSectorTorqueRatio"))
        < 3.05
        and as_float(diagnostics.get("torqueKQChecksumAbsError")) < 1.0e-12
        and as_float(diagnostics.get("thrustKTChecksumAbsError")) < 1.0e-12
        and 2.0 < as_float(root.get("fluentPressureAbsVsOpenPropTotalRatio")) < 2.3
        and 3.0 < as_float(mid.get("fluentPressureAbsVsOpenPropTotalRatio")) < 3.3
        and 3.1 < as_float(outer.get("fluentPressureAbsVsOpenPropTotalRatio")) < 3.4
        and 2.95
        < as_float(final.get("cumulativeFluentPressureAbsVsOpenPropTotalRatio"))
        < 3.05
    )
    add_check(
        checks,
        "section_loading_audit",
        ok,
        "OpenProp per-section dQ checksum matches KQ and radial bins show the accepted Fluent sector is over-loaded across the blade.",
        {
            "csvPath": str(csv_path),
            "sectionsCsvPath": str(sections_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "final": final,
        },
    )


def test_export_geometry_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.csv"
    step_csv_path = repo_root / "plans" / "OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_STEP_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.json"
    rows = load_csv(csv_path)
    step_rows = load_csv(step_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    profile_meta = diagnostics.get("ndfProfileMetadata") or {}
    camthk_meta = diagnostics.get("ndfCamThkMetadata") or {}
    step_blades = [row for row in step_rows if str(row.get("label", "")).startswith("blade_")]
    step_hubs = [row for row in step_rows if row.get("label") == "hub"]

    ok = (
        len(rows) == 41
        and len(step_rows) == 4
        and len(step_blades) == 3
        and len(step_hubs) == 1
        and diagnostics.get("geometryConventionPass") is True
        and diagnostics.get("stepReadSuccess") is True
        and diagnostics.get("stepAllBladeSolidsValidClosed") is True
        and diagnostics.get("stepBladeCount") == 3
        and diagnostics.get("stepHubCount") == 1
        and as_float(diagnostics.get("stepBladeAreaSpreadPct")) < 0.01
        and as_float(diagnostics.get("maxAbsSectionCsvVsNdfProfileChordDeltaPct")) == 0.0
        and as_float(diagnostics.get("maxAbsSectionCsvVsNdfProfilePitchDeltaDeg")) == 0.0
        and as_float(diagnostics.get("maxAbsNdfPitchErrorDeg")) < 0.01
        and as_float(diagnostics.get("maxAbsCamThkChordErrorPct")) < 0.15
        and as_float(diagnostics.get("maxAbsCamThkPitchErrorDeg")) < 0.001
        and as_float(diagnostics.get("maxAbsCamThkThicknessErrorPctChord")) < 0.02
        and as_float(diagnostics.get("maxAbsCamThkCamberErrorPctChord")) < 0.02
        and profile_meta.get("bladeType") == "RotorNegativeRotation"
        and profile_meta.get("numberBladeSet") == 3
        and profile_meta.get("profileCount") == 41
        and camthk_meta.get("layerCount") == 41
        and camthk_meta.get("numberBladeSet") == 3
    )
    add_check(
        checks,
        "export_geometry_audit",
        ok,
        "STEP/NDF export audit confirms clean three-blade geometry, matching profile-point handoff, and matching CamThk chord/pitch/thickness/camber convention.",
        {
            "csvPath": str(csv_path),
            "stepCsvPath": str(step_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_rootoverlap_domain_delta_audit(repo_root, checks):
    csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_ROOTOVERLAP_DOMAIN_DELTA_AUDIT_20260525.csv"
    )
    json_path = (
        repo_root / "plans" / "OPENPROP_OP0057_ROOTOVERLAP_DOMAIN_DELTA_AUDIT_20260525.json"
    )
    rows = load_csv(csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    by_variant = {}
    for row in rows:
        by_variant.setdefault(row.get("variant"), []).append(row)
    accepted = by_variant.get("side_split_tegap100_rootoverlap200") or []
    raw = by_variant.get("side_split_raw") or []
    tegap = by_variant.get("side_split_tegap100") or []

    ok = (
        len(rows) == 9
        and len(accepted) == len(raw) == len(tegap) == 3
        and diagnostics.get("domainDeltaPass") is True
        and diagnostics.get("domainContainsOneBladeAndOneThirdHub") is True
        and diagnostics.get("keptCutLabels") == ["blade_01_side_split", "hub"]
        and diagnostics.get("domainStepObjectLabels") == ["stationary_fluid", "rotating_fluid"]
        and 1.0 < as_float(diagnostics.get("acceptedMeanBladeAreaVsCleanRatio")) < 1.03
        and 0.66 < as_float(diagnostics.get("acceptedMeanBladeVolumeVsCleanRatio")) < 0.69
        and -0.0025 < as_float(diagnostics.get("acceptedMeanBladeRadiusMinDeltaM")) < -0.0015
        and abs(as_float(diagnostics.get("acceptedMeanBladeRadiusMaxDeltaM"))) < 0.0003
        and 0.999 < as_float(diagnostics.get("cutVolumeVsFusedCutRatio")) < 1.001
        and 0.65 < as_float(diagnostics.get("fusedBladeContributionVsCleanBladeVolumeRatio")) < 0.68
        and abs(
            as_float(diagnostics.get("domainHubCutVolumeM3"))
            - as_float(diagnostics.get("expectedOneThirdHubVolumeM3"))
        )
        < 1.0e-12
    )
    add_check(
        checks,
        "rootoverlap_domain_delta_audit",
        ok,
        "Root-overlap CFD-domain geometry contains one blade plus one-third hub and only a small blade-area delta versus clean STEP.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_fluid_setup_physics_audit(repo_root, checks):
    csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_FLUID_SETUP_PHYSICS_AUDIT_20260525.csv"
    )
    json_path = (
        repo_root / "plans" / "OPENPROP_OP0057_FLUID_SETUP_PHYSICS_AUDIT_20260525.json"
    )
    rows = load_csv(csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    by_check = {row.get("check"): row for row in rows}

    ok = (
        len(rows) == 12
        and diagnostics.get("operatingPointPass") is True
        and diagnostics.get("mrfReferenceFramePass") is True
        and diagnostics.get("absoluteVelocityFormulationPass") is True
        and diagnostics.get("inletVelocityFramePass") is True
        and diagnostics.get("pressureReferencePass") is True
        and diagnostics.get("propWallRelativeZeroPass") is True
        and diagnostics.get("sectorPeriodicCouplingPass") is True
        and diagnostics.get("rotorStatorInterfacePass") is True
        and diagnostics.get("forceMomentScalingCleared") is True
        and diagnostics.get("geometryCleared") is True
        and diagnostics.get("modelSensitivityCleared") is True
        and diagnostics.get("remainingLoadingBlocker") is True
        and diagnostics.get("fluidSetupConventionPass") is True
        and 0.78 < as_float(diagnostics.get("finalAbsKT")) < 0.81
        and 0.17 < as_float(diagnostics.get("finalAbsKQ")) < 0.19
        and 2.9
        < as_float(diagnostics.get("manualSectorPressureTorqueVsExpectedSector"))
        < 3.1
        and by_check.get("prop_wall_relative_zero", {}).get("status") == "pass"
        and by_check.get("pressure_reference_and_outlet", {}).get("status") == "pass"
        and "minimal controlled PyFluent sanity probe" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "fluid_setup_physics_audit",
        ok,
        "Fluid setup physics audit confirms the accepted root-overlap sector follows Fluent MRF frame/wall/outlet conventions while the 3x loading blocker remains.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "nextAction": audit.get("nextAction"),
        },
    )


def test_rootoverlap_setup_probe_restart(repo_root, checks):
    run_id = "openprop_pyfluent_mrf_op0057_rootoverlap200_setup_probe_it0_v2_20260525_104915"
    summary_path = repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_summary.json"
    run_summary_path = repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_run_summary.json"
    summary = load_json(summary_path)
    run_summary = load_json(run_summary_path)
    coeffs = summary.get("forceMomentCoefficients") or {}
    restart_evidence = summary.get("sectorPeriodicRestartEvidence") or {}
    reports = summary.get("reports") or {}

    ok = (
        summary.get("success") is True
        and run_summary.get("ExitCode") == 0
        and summary.get("sourceMode") == "case_data_restart"
        and summary.get("iterations") == 0
        and summary.get("processorCount") == 6
        and summary.get("errors") == []
        and summary.get("warnings") == []
        and restart_evidence.get("expectedPeriodicCount") == 2
        and restart_evidence.get("createdPeriodicCount") == 0
        and restart_evidence.get("existingPeriodicCount") == 2
        and len(((summary.get("setupState") or {}).get("meshInterfaces") or {}).get("interface") or {}) == 5
        and abs(as_float(coeffs.get("absKTFromFx")) - 0.7908973844465144) < 1.0e-12
        and abs(as_float(coeffs.get("absKQFromMx")) - 0.1770653472025448) < 1.0e-12
        and as_float(reports.get("massFlowImbalancePctOfInlet")) < 1.0e-4
    )
    add_check(
        checks,
        "rootoverlap_setup_probe_restart",
        ok,
        "Zero-iteration root-overlap case/data restart probe succeeds and accepts already-present sector-periodic interfaces.",
        {
            "summaryPath": str(summary_path),
            "runSummaryPath": str(run_summary_path),
            "restartEvidence": restart_evidence,
            "coefficients": coeffs,
            "massFlowImbalancePct": reports.get("massFlowImbalancePctOfInlet"),
        },
    )


def test_frame_perturbation_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_FRAME_PERTURBATION_AUDIT_20260525.csv"
    monitor_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_FRAME_PERTURBATION_MONITOR_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_FRAME_PERTURBATION_AUDIT_20260525.json"
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    by_label = {row.get("label"): row for row in rows}
    baseline = by_label.get("baseline_positive_omega") or {}
    zero = by_label.get("zero_omega_va1_it25") or {}
    reverse = by_label.get("reverse_omega_va1_it25") or {}

    ok = (
        len(rows) == 3
        and len(monitor_rows) == 10
        and diagnostics.get("framePerturbationPass") is True
        and diagnostics.get("allRunsSucceeded") is True
        and diagnostics.get("allRunsSixCore") is True
        and diagnostics.get("periodicRestartEvidencePass") is True
        and baseline.get("success") == "True"
        and zero.get("success") == "True"
        and reverse.get("success") == "True"
        and as_float(baseline.get("omegaRadS")) > 13.0
        and as_float(zero.get("omegaRadS")) == 0.0
        and as_float(reverse.get("omegaRadS")) < -13.0
        and 0.15 < as_float(zero.get("absMomentVsBaseline")) < 0.18
        and reverse.get("momentSign") == "positive"
        and 0.17 < as_float(reverse.get("absKQVsOpenPropKQ")) < 0.2
        and as_float(zero.get("massFlowImbalancePct")) < 0.01
        and as_float(reverse.get("massFlowImbalancePct")) < 0.05
        and "blade-section pressure/velocity sampling" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "frame_perturbation_audit",
        ok,
        "Frame perturbation audit confirms zero/reversed omega respond strongly, rejecting frozen pressure-reference or report artifact as the high-loading cause.",
        {
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "rows": rows,
        },
    )


def test_blade_section_pressure_velocity_audit(repo_root, checks):
    csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_BLADE_SECTION_PRESSURE_VELOCITY_AUDIT_20260525.csv"
    )
    radial_csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_BLADE_SECTION_PRESSURE_VELOCITY_AUDIT_RADIAL_20260525.csv"
    )
    json_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_BLADE_SECTION_PRESSURE_VELOCITY_AUDIT_20260525.json"
    )
    rows = load_csv(csv_path)
    radial_rows = load_csv(radial_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    by_label = {row.get("label"): row for row in rows}
    blade_50_90 = by_label.get("blade_50_to_90R") or {}
    blade_50_80 = by_label.get("blade_50_to_80R") or {}
    blade_80_90 = by_label.get("blade_80_to_90R") or {}

    ok = (
        len(rows) == 5
        and len(radial_rows) == 8
        and diagnostics.get("sectionPressureVelocityAuditPass") is True
        and diagnostics.get("summarySuccess") is True
        and diagnostics.get("wallSpeedCheckAvailable") is True
        and diagnostics.get("pairedWallPressureAvailable") is False
        and "found 9" in (diagnostics.get("pairedWallPressureReason") or "")
        and 3.18
        < as_float(diagnostics.get("blade50To90FluentPressureAbsVsOpenPropRatio"))
        < 3.21
        and 0.99
        < as_float(diagnostics.get("blade50To90WallSpeedObservedOverExpected"))
        < 1.01
        and 118.0 < as_float(diagnostics.get("blade50To90YPlusAreaWeightedMean")) < 122.0
        and 73.0
        < as_float(diagnostics.get("blade50To90FluentPressureTorqueSharePct"))
        < 75.5
        and 68.0 < as_float(diagnostics.get("blade50To90OpenPropTorqueSharePct")) < 71.0
        and 3.14
        < as_float(blade_50_80.get("fluentPressureAbsVsOpenPropSectorTorqueRatio"))
        < 3.17
        and 3.29
        < as_float(blade_80_90.get("fluentPressureAbsVsOpenPropSectorTorqueRatio"))
        < 3.32
        and 3.18
        < as_float(blade_50_90.get("fluentPressureAbsVsOpenPropSectorTorqueRatio"))
        < 3.21
        and 0.99 < as_float(blade_50_90.get("wallSpeedObservedOverExpected")) < 1.01
        and "side-resolved 50-90%R pressure/suction sampling" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "blade_section_pressure_velocity_audit",
        ok,
        "Stored accepted wall fields isolate the remaining blocker to excessive 50-90%R pressure loading while wall speed remains consistent with omega*r.",
        {
            "csvPath": str(csv_path),
            "radialCsvPath": str(radial_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "blade50To90": blade_50_90,
        },
    )


def test_side_resolved_pressure_audit(repo_root, checks):
    run_id = "openprop_pyfluent_mrf_op0057_rootoverlap200_sideaudit_it0_20260525_1216"
    summary_path = repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_summary.json"
    run_summary_path = (
        repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_run_summary.json"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_20260525.csv"
    zones_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_ZONES_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SIDE_RESOLVED_PRESSURE_AUDIT_20260525.json"
    summary = load_json(summary_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    zone_rows = load_csv(zones_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    preferred = audit.get("preferredBand") or {}
    by_label_threshold = {
        (row.get("label"), row.get("normalThetaAbsThreshold")): row for row in rows
    }
    blade_50_90 = by_label_threshold.get(("blade_50_to_90R", "0.1")) or {}

    ok = (
        summary.get("success") is True
        and summary.get("iterations") == 0
        and summary.get("processorCount") == 6
        and summary.get("sourceMode") == "case_data_restart"
        and run_summary.get("ExitCode") == 0
        and summary.get("errors") == []
        and summary.get("warnings") == []
        and len(rows) == 12
        and len(zone_rows) == 3
        and diagnostics.get("sideResolvedPressureAuditPass") is True
        and diagnostics.get("mainBladeZoneOnlyInPreferredBand") is True
        and 0.99 < as_float(diagnostics.get("positiveNegativeAreaBalance")) < 1.0
        and diagnostics.get("preferredHighPressureSide") == "negative_nTheta"
        and diagnostics.get("preferredLowPressureSide") == "positive_nTheta"
        and 4800.0
        < as_float(diagnostics.get("preferredHighMinusLowPressureAreaWeightedMeanPa"))
        < 5100.0
        and 3.25
        < as_float(diagnostics.get("preferredAbsPressureMomentVsOpenProp50To90Torque"))
        < 3.35
        and preferred.get("label") == "blade_50_to_90R"
        and preferred.get("normalThetaAbsThreshold") == 0.1
        and as_float(preferred.get("classifiedAreaFraction")) == 1.0
        and 4800.0
        < as_float(blade_50_90.get("highMinusLowPressureAreaWeightedMeanPa"))
        < 5100.0
        and "velocity-triangle" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "side_resolved_pressure_audit",
        ok,
        "Zero-iteration accepted-case side audit splits the 50-90%R blade wall by tangential normal sign and confirms a large pressure/suction gap on the over-loaded blade.",
        {
            "summaryPath": str(summary_path),
            "runSummaryPath": str(run_summary_path),
            "csvPath": str(csv_path),
            "zonesCsvPath": str(zones_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "preferredBand": preferred,
        },
    )


def test_velocity_triangle_audit(repo_root, checks):
    run_id = "openprop_pyfluent_mrf_op0057_rootoverlap200_veltri_it0_v2_20260525_1238"
    summary_path = repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_summary.json"
    run_summary_path = (
        repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_run_summary.json"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_VELOCITY_TRIANGLE_AUDIT_20260525.csv"
    surfaces_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_VELOCITY_TRIANGLE_AUDIT_SURFACES_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_VELOCITY_TRIANGLE_AUDIT_20260525.json"
    summary = load_json(summary_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    surface_rows = load_csv(surfaces_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    by_group_label = {(row.get("sampleGroup"), row.get("label")): row for row in rows}
    rotating_50_90 = by_group_label.get(("rotating_interface", "blade_50_to_90R"), {})
    wall_50_90 = by_group_label.get(("prop_walls_no_slip_reference", "blade_50_to_90R"), {})
    stationary_50_90 = by_group_label.get(("stationary_interface", "blade_50_to_90R"), {})

    ok = (
        summary.get("success") is True
        and summary.get("iterations") == 0
        and summary.get("processorCount") == 6
        and summary.get("sourceMode") == "case_data_restart"
        and run_summary.get("ExitCode") == 0
        and summary.get("errors") == []
        and summary.get("warnings") == []
        and len(rows) == 9
        and len(surface_rows) == 15
        and diagnostics.get("velocityTriangleAuditPass") is True
        and diagnostics.get("velocitySourceField") == "velocity"
        and diagnostics.get("preferredSampleGroup") == "rotating_interface"
        and diagnostics.get("preferredBandLabel") == "blade_50_to_90R"
        and 22.0 < as_float(diagnostics.get("preferredRelativeFlowAngleBetaDeg")) < 23.5
        and 34.0 < as_float(diagnostics.get("preferredOpenPropBetaDegTorqueWeighted")) < 36.0
        and -13.5 < as_float(diagnostics.get("preferredBetaDeltaDeg")) < -11.0
        and 0.55 < as_float(diagnostics.get("preferredAxialVelocityAreaWeightedMps")) < 0.7
        and -0.9 < as_float(diagnostics.get("preferredRelativeTangentialOverOmegaR")) < -0.8
        and 22.0 < as_float(rotating_50_90.get("relativeFlowAngleBetaDeg")) < 23.5
        and 38.0 < as_float(wall_50_90.get("relativeFlowAngleBetaDeg")) < 40.5
        and 22.0 < as_float(stationary_50_90.get("relativeFlowAngleBetaDeg")) < 23.5
        and "Fluent contour/section plane" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "velocity_triangle_audit",
        ok,
        "Zero-iteration accepted-case velocity audit reads Fluent velocity vectors and shows the 50-90%R passage beta is about 12 degrees lower than OpenProp section beta.",
        {
            "summaryPath": str(summary_path),
            "runSummaryPath": str(run_summary_path),
            "csvPath": str(csv_path),
            "surfacesCsvPath": str(surfaces_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "rotating50To90": rotating_50_90,
            "wall50To90": wall_50_90,
            "stationary50To90": stationary_50_90,
        },
    )


def test_passage_field_audit(repo_root, checks):
    run_id = "openprop_pyfluent_mrf_op0057_rootoverlap200_passage_it0_20260525_1250"
    summary_path = repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_summary.json"
    run_summary_path = (
        repo_root / "pyfluent_mrf_runs" / run_id / "openprop_pyfluent_mrf_run_summary.json"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_20260525.csv"
    angular_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_ANGULAR_20260525.csv"
    )
    surfaces_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_SURFACES_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_20260525.json"
    summary = load_json(summary_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    angular_rows = load_csv(angular_csv_path)
    surface_rows = load_csv(surfaces_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    preferred = audit.get("preferredBand") or {}
    lowest_beta = audit.get("lowestBetaRotatingInterfaceBin") or {}

    ok = (
        summary.get("success") is True
        and summary.get("iterations") == 0
        and summary.get("processorCount") == 6
        and summary.get("sourceMode") == "case_data_restart"
        and run_summary.get("ExitCode") == 0
        and summary.get("errors") == []
        and summary.get("warnings") == []
        and len(rows) == 9
        and len(angular_rows) == 105
        and len(surface_rows) == 15
        and diagnostics.get("passageFieldAuditPass") is True
        and diagnostics.get("velocitySourceField") == "velocity"
        and diagnostics.get("pressureSourceField") == "pressure"
        and diagnostics.get("preferredSampleGroup") == "rotating_interface"
        and diagnostics.get("preferredBandLabel") == "blade_50_to_90R"
        and 22.0 < as_float(diagnostics.get("preferredRelativeFlowAngleBetaDeg")) < 23.5
        and -13.5 < as_float(diagnostics.get("preferredBetaDeltaDeg")) < -11.0
        and 13.0 < as_float(diagnostics.get("lowestBetaBinRelativeFlowAngleBetaDeg")) < 15.0
        and -22.0 < as_float(diagnostics.get("lowestBetaBinBetaDeltaDeg")) < -20.0
        and 0.55
        < as_float(diagnostics.get("rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp"))
        < 0.62
        and 0.50
        < as_float(diagnostics.get("rotatingInterfaceAreaFractionMoreThan15DegBelowOpenProp"))
        < 0.55
        and 80.0 < as_float(diagnostics.get("lowestBetaBinThetaAreaWeightedDeg")) < 92.0
        and 0.50 < as_float(diagnostics.get("lowestBetaBinAxialPositiveAreaFraction")) < 0.65
        and preferred.get("sampleGroup") == "rotating_interface"
        and lowest_beta.get("angularBin") == 6
        and "targeted perturbation" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "passage_field_audit",
        ok,
        "Zero-iteration passage-field audit bins interface velocity/pressure by theta and shows the low-beta issue covers most of the 50-90%R rotating-interface area, with a partly reversed axial-flow bin near theta 88 degrees.",
        {
            "summaryPath": str(summary_path),
            "runSummaryPath": str(run_summary_path),
            "csvPath": str(csv_path),
            "angularCsvPath": str(angular_csv_path),
            "surfacesCsvPath": str(surfaces_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "preferredBand": preferred,
            "lowestBetaRotatingInterfaceBin": lowest_beta,
        },
    )


def test_passage_perturbation_comparison(repo_root, checks):
    csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_PERTURBATION_COMPARISON_20260525.csv"
    )
    monitor_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_PERTURBATION_MONITOR_20260525.csv"
    )
    json_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_PERTURBATION_COMPARISON_20260525.json"
    )
    perturbed_audit_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_VA110_20260525.json"
    )
    perturbed_summary_path = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_rootoverlap200_va110_j1375_it25_chunk5_20260525_1301"
        / "openprop_pyfluent_mrf_summary.json"
    )
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    comparison = load_json(json_path)
    perturbed_audit = load_json(perturbed_audit_path)
    perturbed_summary = load_json(perturbed_summary_path)
    diagnostics = comparison.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        len(rows) == 12
        and len(monitor_rows) == 5
        and diagnostics.get("comparisonPass") is True
        and diagnostics.get("perturbedRunSuccess") is True
        and diagnostics.get("perturbedErrors") == []
        and diagnostics.get("perturbedWarnings") == []
        and diagnostics.get("perturbedIterations") == 25
        and diagnostics.get("perturbedProcessorCount") == 6
        and 1.09 < as_float(diagnostics.get("perturbedInletVelocityMS")) < 1.11
        and 1.37 < as_float(diagnostics.get("perturbedAdvanceRatio")) < 1.38
        and -0.3 < as_float(diagnostics.get("preferredBetaDeltaChangeDeg")) < -0.1
        and 2.3 < as_float(diagnostics.get("worstBinBetaImprovementDeg")) < 2.6
        and 0.16 < as_float(diagnostics.get("areaMoreThan10DegBelowOpenPropDelta")) < 0.18
        and -0.13 < as_float(diagnostics.get("areaMoreThan15DegBelowOpenPropDelta")) < -0.11
        and -6.2 < as_float(diagnostics.get("absKQDeltaPct")) < -5.9
        and 0.75
        < as_float(
            metric_by_name.get("areaMoreThan10DegBelowOpenProp", {}).get("perturbed")
        )
        < 0.77
        and perturbed_audit.get("diagnostics", {}).get("passageFieldSampleAuditAvailable")
        is True
        and perturbed_summary.get("success") is True
        and "omega -10%" in comparison.get("nextAction", "")
    )
    add_check(
        checks,
        "passage_perturbation_comparison",
        ok,
        "The +10% inlet-speed perturbation removes the local axial-reversal pocket but does not recover the broad low-beta passage field.",
        {
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_omega90_passage_perturbation_comparison(repo_root, checks):
    csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_PASSAGE_PERTURBATION_COMPARISON_OMEGA90_20260525.csv"
    )
    monitor_csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_PASSAGE_PERTURBATION_MONITOR_OMEGA90_20260525.csv"
    )
    json_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_PASSAGE_PERTURBATION_COMPARISON_OMEGA90_20260525.json"
    )
    perturbed_audit_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PASSAGE_FIELD_AUDIT_OMEGA90_20260525.json"
    )
    perturbed_summary_path = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_rootoverlap200_omega90_va100_j1389_it25_chunk5_20260525_1308"
        / "openprop_pyfluent_mrf_summary.json"
    )
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    comparison = load_json(json_path)
    perturbed_audit = load_json(perturbed_audit_path)
    perturbed_summary = load_json(perturbed_summary_path)
    diagnostics = comparison.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        len(rows) == 12
        and len(monitor_rows) == 5
        and diagnostics.get("comparisonPass") is True
        and diagnostics.get("perturbedRunSuccess") is True
        and diagnostics.get("perturbedErrors") == []
        and diagnostics.get("perturbedWarnings") == []
        and diagnostics.get("perturbedIterations") == 25
        and diagnostics.get("perturbedProcessorCount") == 6
        and 0.99 < as_float(diagnostics.get("perturbedInletVelocityMS")) < 1.01
        and 1.38 < as_float(diagnostics.get("perturbedAdvanceRatio")) < 1.40
        and 11.8 < as_float(diagnostics.get("perturbedOmegaRadS")) < 11.9
        and -0.2 < as_float(diagnostics.get("preferredBetaDeltaChangeDeg")) < -0.05
        and 1.0 < as_float(diagnostics.get("worstBinBetaImprovementDeg")) < 1.4
        and 0.16 < as_float(diagnostics.get("areaMoreThan10DegBelowOpenPropDelta")) < 0.18
        and -0.07 < as_float(diagnostics.get("areaMoreThan15DegBelowOpenPropDelta")) < -0.05
        and -5.8 < as_float(diagnostics.get("absKQDeltaPct")) < -5.4
        and 0.75
        < as_float(
            metric_by_name.get("areaMoreThan10DegBelowOpenProp", {}).get("perturbed")
        )
        < 0.77
        and perturbed_audit.get("diagnostics", {}).get("passageFieldSampleAuditAvailable")
        is True
        and perturbed_summary.get("success") is True
        and "mesh/model blockage check" in comparison.get("nextAction", "")
    )
    add_check(
        checks,
        "omega90_passage_perturbation_comparison",
        ok,
        "The -10% omega perturbation improves local axial reversal and mass balance but still does not recover the broad low-beta passage field.",
        {
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_blockage_proximity_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_BLOCKAGE_PROXIMITY_AUDIT_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_BLOCKAGE_PROXIMITY_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-blockage-proximity-audit.py"
    rows = load_csv(csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    mesh = diagnostics.get("mesh") or {}
    interface_rows = [row for row in rows if row.get("rowType") == "interface_surface"]
    low_beta_rows = [row for row in rows if row.get("rowType") == "low_beta_angular_bin"]
    rotating_samples = [
        row
        for row in interface_rows
        if row.get("sampleGroup") == "rotating_interface"
        and as_bool(row.get("includedIn50To90Sample"))
    ]

    ok = (
        script_path.exists()
        and len(rows) == 16
        and len(interface_rows) == 6
        and len(low_beta_rows) == 7
        and len(rotating_samples) == 2
        and diagnostics.get("blockageAuditPass") is True
        and diagnostics.get("summarySuccess") is True
        and diagnostics.get("iterations") == 0
        and diagnostics.get("processorCount") == 6
        and diagnostics.get("rotatingInterface50To90AllSamplesOnAxialCaps") is True
        and diagnostics.get("interfaceSurfaceProbeIsDirectPassagePlane") is False
        and mesh.get("localCellQualityAvailable") is False
        and 0.40
        < as_float(diagnostics.get("nearestRotatingInterfaceSampleGapOverDiameter"))
        < 0.43
        and 0.57
        < as_float(diagnostics.get("lowBetaAreaFractionOfRotatingInterface50To90"))
        < 0.60
        and 15.0
        < as_float(diagnostics.get("lowestBetaToHighestWallPressureP95ThetaDeltaDeg"))
        < 18.0
        and as_float(mesh.get("minCellVolumeM3")) is not None
        and "internal passage-plane probe" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "blockage_proximity_audit",
        ok,
        "Blockage/proximity audit confirms the current low-beta sample is on rotor-stator axial caps, not a true internal passage plane, and that retained summaries lack local cell-quality data.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "scriptPath": str(script_path),
            "diagnostics": diagnostics,
        },
    )


def test_internal_passage_plane_audit(repo_root, checks):
    run_id = "openprop_internal_passage_probe_op0057_xm040_x000_xp040_20260525_1345"
    run_dir = repo_root / "pyfluent_mrf_runs" / run_id
    summary_path = run_dir / "openprop_internal_passage_probe_summary.json"
    run_summary_path = run_dir / "openprop_internal_passage_probe_run_summary.json"
    csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_20260525.csv"
    )
    angular_csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_ANGULAR_20260525.csv"
    )
    surfaces_csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_SURFACES_20260525.csv"
    )
    json_path = (
        repo_root / "plans" / "OPENPROP_OP0057_INTERNAL_PASSAGE_PLANE_AUDIT_20260525.json"
    )
    script_path = repo_root / "tools" / "build-openprop-internal-passage-plane-audit.py"
    summary = load_json(summary_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    angular_rows = load_csv(angular_csv_path)
    surface_rows = load_csv(surfaces_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    aggregate_bins = [
        row
        for row in angular_rows
        if row.get("sampleGroup") == "internal_passage_planes_aggregate"
        and row.get("label") == "blade_50_to_90R"
    ]

    ok = (
        script_path.exists()
        and summary.get("success") is True
        and run_summary.get("ExitCode") == 0
        and run_summary.get("TimedOut") is False
        and len(rows) == 12
        and len(angular_rows) == 144
        and len(surface_rows) == 9
        and len(aggregate_bins) == 12
        and diagnostics.get("internalPassagePlaneAuditPass") is True
        and diagnostics.get("summarySuccess") is True
        and diagnostics.get("processorCount") == 6
        and diagnostics.get("planeCount") == 3
        and diagnostics.get("errorCount") == 0
        and diagnostics.get("warningCount") == 0
        and diagnostics.get("preferredSampleGroup") == "internal_passage_planes_aggregate"
        and diagnostics.get("preferredBandLabel") == "blade_50_to_90R"
        and 45.0 < as_float(diagnostics.get("preferredRelativeFlowAngleBetaDeg")) < 48.0
        and 10.0 < as_float(diagnostics.get("preferredBetaDeltaDeg")) < 13.0
        and 23.0 < as_float(diagnostics.get("internalMinusPriorInterfaceBetaDeg")) < 25.0
        and -6.0 < as_float(diagnostics.get("lowestBetaBinBetaDeltaDeg")) < -3.0
        and as_float(diagnostics.get("internalAreaFractionMoreThan10DegBelowOpenProp")) == 0.0
        and 0.55
        < as_float(diagnostics.get("priorInterfaceAreaFractionMoreThan10DegBelowOpenProp"))
        < 0.60
        and as_float(diagnostics.get("preferredOrthogonalQualityMin")) > 0.5
        and as_float(diagnostics.get("lowestBetaBinOrthogonalQualityMin")) > 0.7
        and as_float(diagnostics.get("globalCellVolumeMinM3")) is not None
        and "pressure-loading and near-wall/model fidelity" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "internal_passage_plane_audit",
        ok,
        "Internal passage-plane audit shows the true 50-90%R passage beta is not broadly low, rejecting the rotor-stator cap/interface sample as a direct incidence measurement.",
        {
            "summaryPath": str(summary_path),
            "runSummaryPath": str(run_summary_path),
            "csvPath": str(csv_path),
            "angularCsvPath": str(angular_csv_path),
            "surfacesCsvPath": str(surfaces_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_wall_lobe_nearwall_audit(repo_root, checks):
    run_id = "openprop_wall_lobe_probe_op0057_rootoverlap200_it0_20260525_1352"
    run_dir = repo_root / "pyfluent_mrf_runs" / run_id
    summary_path = run_dir / "openprop_wall_lobe_probe_summary.json"
    run_summary_path = run_dir / "openprop_wall_lobe_probe_run_summary.json"
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.csv"
    angular_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_ANGULAR_20260525.csv"
    )
    pair_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_SIDE_PAIRS_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_NEARWALL_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-wall-lobe-nearwall-audit.py"
    runner_path = repo_root / "tools" / "run-openprop-wall-lobe-probe.py"
    wrapper_path = repo_root / "tools" / "invoke-openprop-wall-lobe-probe.ps1"
    summary = load_json(summary_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    angular_rows = load_csv(angular_csv_path)
    pair_rows = load_csv(pair_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}

    ok = (
        script_path.exists()
        and runner_path.exists()
        and wrapper_path.exists()
        and summary.get("success") is True
        and run_summary.get("ExitCode") == 0
        and run_summary.get("TimedOut") is False
        and len(rows) == 9
        and len(angular_rows) == 108
        and len(pair_rows) == 36
        and diagnostics.get("wallLobeNearwallAuditPass") is True
        and diagnostics.get("summarySuccess") is True
        and diagnostics.get("processorCount") == 6
        and diagnostics.get("errorCount") == 0
        and diagnostics.get("warningCount") == 0
        and diagnostics.get("fieldErrorCount") == 0
        and diagnostics.get("propWallCount") == 9
        and 3.2
        < as_float(diagnostics.get("preferredAbsPressureMomentVsOpenProp50To90Torque"))
        < 3.4
        and 4800.0 < as_float(diagnostics.get("negativeMinusPositivePressurePa")) < 5100.0
        and 6000.0 < as_float(diagnostics.get("highestPressureDeltaPa")) < 6500.0
        and 100.0 < as_float(diagnostics.get("highestPressureDeltaThetaDeg")) < 108.0
        and 4.0
        < as_float(diagnostics.get("highestPressureDeltaPositiveToNegativeYPlusRatio"))
        < 5.0
        and as_float(diagnostics.get("highestPressureDeltaNegativeOrthogonalQualityMin")) > 0.55
        and as_float(diagnostics.get("highestPressureDeltaPositiveOrthogonalQualityMin")) > 0.55
        and "lower-y+ boundary-layer branch" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "wall_lobe_nearwall_audit",
        ok,
        "Wall-lobe near-wall audit captures the accepted 50-90%R pressure lobe with side pressure, y+, wall-distance, cell-volume, and local quality evidence.",
        {
            "summaryPath": str(summary_path),
            "runSummaryPath": str(run_summary_path),
            "csvPath": str(csv_path),
            "angularCsvPath": str(angular_csv_path),
            "pairCsvPath": str(pair_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_wall_lobe_bl_comparison(repo_root, checks):
    lower_run_id = "openprop_wall_lobe_probe_op0057_rootoverlap200_bl3fh010_it100_20260525_1406"
    lower_run_dir = repo_root / "pyfluent_mrf_runs" / lower_run_id
    lower_summary_path = lower_run_dir / "openprop_wall_lobe_probe_summary.json"
    lower_run_summary_path = lower_run_dir / "openprop_wall_lobe_probe_run_summary.json"
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_BL_COMPARISON_20260525.csv"
    pair_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_BL_COMPARISON_SIDE_PAIRS_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_BL_COMPARISON_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-wall-lobe-bl-comparison.py"
    lower_summary = load_json(lower_summary_path)
    lower_run_summary = load_json(lower_run_summary_path)
    rows = load_csv(csv_path)
    pair_rows = load_csv(pair_csv_path)
    comparison = load_json(json_path)
    diagnostics = comparison.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        script_path.exists()
        and lower_summary.get("success") is True
        and lower_run_summary.get("ExitCode") == 0
        and lower_run_summary.get("TimedOut") is False
        and len(rows) == 14
        and len(pair_rows) == 72
        and diagnostics.get("comparisonPass") is True
        and diagnostics.get("baselineCasePass") is True
        and diagnostics.get("lowerYPlusCasePass") is True
        and diagnostics.get("baselinePropWallsUsedCount") == 9
        and diagnostics.get("lowerYPlusPropWallsUsedCount") == 6
        and 0.96 < as_float(diagnostics.get("momentAbsRatioLowerYPlusToBaseline")) < 0.99
        and 2.0 < as_float(diagnostics.get("momentAbsReductionPct")) < 3.5
        and 0.44 < as_float(diagnostics.get("preferredYPlusRatioLowerYPlusToBaseline")) < 0.49
        and 52.0 < as_float(diagnostics.get("preferredYPlusReductionPct")) < 55.0
        and 0.88 < as_float(diagnostics.get("highestPressureDeltaRatioLowerYPlusToBaseline")) < 0.91
        and 9.0 < as_float(diagnostics.get("highestPressureDeltaReductionPct")) < 12.0
        and 90.0 < as_float(diagnostics.get("lowerYPlusHighestPressureDeltaThetaDeg")) < 96.0
        and 0.43
        < as_float(
            diagnostics.get("highestPressureDeltaPositiveYPlusRatioLowerYPlusToBaseline")
        )
        < 0.47
        and as_float(
            diagnostics.get("lowerYPlusHighestPressureDeltaNegativeOrthogonalQualityMin")
        )
        > 0.85
        and as_float(
            diagnostics.get("lowerYPlusHighestPressureDeltaPositiveOrthogonalQualityMin")
        )
        > 0.90
        and 3.20
        < abs(as_float(metric_by_name.get("preferredAbsPressureMomentVsOpenProp50To90Torque", {}).get("lowerYPlus")))
        < 3.25
        and "pure wall-resolution/y+" in comparison.get("finding", "")
        and "pressure-loading fidelity probe" in comparison.get("nextAction", "")
    )
    add_check(
        checks,
        "wall_lobe_bl_comparison",
        ok,
        "Lower-y+ BL wall-lobe comparison reduces y+ strongly but leaves the pressure-moment excess mostly intact, rejecting pure wall resolution as sufficient.",
        {
            "lowerSummaryPath": str(lower_summary_path),
            "lowerRunSummaryPath": str(lower_run_summary_path),
            "csvPath": str(csv_path),
            "pairCsvPath": str(pair_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_wall_lobe_geometry_normal_audit(repo_root, checks):
    csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_GEOMETRY_NORMAL_AUDIT_20260525.csv"
    )
    bin_csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_WALL_LOBE_GEOMETRY_NORMAL_AUDIT_BINS_20260525.csv"
    )
    json_path = (
        repo_root / "plans" / "OPENPROP_OP0057_WALL_LOBE_GEOMETRY_NORMAL_AUDIT_20260525.json"
    )
    script_path = repo_root / "tools" / "build-openprop-wall-lobe-geometry-normal-audit.py"
    rows = load_csv(csv_path)
    bin_rows = load_csv(bin_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        script_path.exists()
        and len(rows) == 11
        and len(bin_rows) == 12
        and diagnostics.get("wallLobeGeometryNormalAuditPass") is True
        and diagnostics.get("wallLobeNearwallAuditPass") is True
        and diagnostics.get("sideResolvedPressureAuditPass") is True
        and diagnostics.get("geometryConventionPass") is True
        and diagnostics.get("domainDeltaPass") is True
        and diagnostics.get("wallLobeBlComparisonPass") is True
        and diagnostics.get("binCount50To90") == 12
        and diagnostics.get("highSideNegativeNThetaCount") == 12
        and diagnostics.get("sameSignSideMomentBinCount") >= 11
        and diagnostics.get("netNegativeMomentBinCount") == 12
        and diagnostics.get("fullClassifiedAreaBinCount") == 12
        and as_float(diagnostics.get("netToAbsBinMomentRatio")) > 0.98
        and as_float(diagnostics.get("preferredNetToFaceAbsMomentRatio")) > 0.95
        and diagnostics.get("sideMomentSumsSameSign") is True
        and diagnostics.get("preferredHighPressureSide") == "negative_nTheta"
        and diagnostics.get("preferredLowPressureSide") == "positive_nTheta"
        and as_float(diagnostics.get("positiveNegativeAreaBalance")) > 0.99
        and as_float(diagnostics.get("preferredClassifiedAreaFraction")) == 1.0
        and as_float(diagnostics.get("preferredHighMinusLowPressurePa")) > 4800.0
        and 3.2
        < as_float(diagnostics.get("preferredAbsPressureMomentVsOpenProp50To90Torque"))
        < 3.4
        and diagnostics.get("surface50To90Names") == ["rotating_fluid-solid:1"]
        and 0.99 < as_float(diagnostics.get("surfaceAreaVsPreferredArea")) < 1.01
        and diagnostics.get("stepAllBladeSolidsValidClosed") is True
        and as_float(diagnostics.get("stepBladeAreaSpreadPct")) < 0.02
        and as_float(diagnostics.get("maxAbsCamThkPitchErrorDeg")) < 1.0e-3
        and as_float(diagnostics.get("maxAbsCamThkCamberErrorPctChord")) < 0.02
        and diagnostics.get("domainContainsOneBladeAndOneThirdHub") is True
        and 1.0 < as_float(diagnostics.get("acceptedMeanBladeAreaVsCleanRatio")) < 1.03
        and -0.0021 < as_float(diagnostics.get("acceptedMeanBladeRadiusMinDeltaM")) < -0.0019
        and abs(as_float(diagnostics.get("acceptedMeanBladeRadiusMaxDeltaM"))) < 1.0e-5
        and metric_by_name.get("surface50To90Names", {}).get("value")
        == "rotating_fluid-solid:1"
        and "not explained by side/normal bookkeeping" in audit.get("finding", "")
        and "controlled Fluent pressure-loading model probe" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "wall_lobe_geometry_normal_audit",
        ok,
        "Wall-lobe geometry/normal audit rejects side-label, normal-sign, surface-selection, and root-overlap geometry bookkeeping as the pressure-lobe cause.",
        {
            "csvPath": str(csv_path),
            "binCsvPath": str(bin_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_pressure_model_variant_audit(repo_root, checks):
    variant_mrf_run_id = (
        "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_it25_chunk5_cleanwalls_20260525_001"
    )
    variant_wall_run_id = (
        "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_it25_20260525_1435"
    )
    variant_mrf_run_dir = repo_root / "pyfluent_mrf_runs" / variant_mrf_run_id
    variant_wall_run_dir = repo_root / "pyfluent_mrf_runs" / variant_wall_run_id
    variant_mrf_summary_path = variant_mrf_run_dir / "openprop_pyfluent_mrf_summary.json"
    variant_mrf_run_summary_path = variant_mrf_run_dir / "openprop_pyfluent_mrf_run_summary.json"
    variant_wall_summary_path = variant_wall_run_dir / "openprop_wall_lobe_probe_summary.json"
    variant_wall_run_summary_path = variant_wall_run_dir / "openprop_wall_lobe_probe_run_summary.json"
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_PRESSURE_MODEL_VARIANT_AUDIT_20260525.csv"
    wall_pair_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PRESSURE_MODEL_VARIANT_WALL_LOBE_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_PRESSURE_MODEL_VARIANT_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-pressure-model-variant-audit.py"

    variant_mrf_summary = load_json(variant_mrf_summary_path)
    variant_mrf_run_summary = load_json(variant_mrf_run_summary_path)
    variant_wall_summary = load_json(variant_wall_summary_path)
    variant_wall_run_summary = load_json(variant_wall_run_summary_path)
    rows = load_csv(csv_path)
    wall_pair_rows = load_csv(wall_pair_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        script_path.exists()
        and variant_mrf_summary.get("success") is True
        and variant_mrf_run_summary.get("ExitCode") == 0
        and variant_mrf_run_summary.get("TimedOut") is False
        and variant_wall_summary.get("success") is True
        and variant_wall_run_summary.get("ExitCode") == 0
        and variant_wall_run_summary.get("TimedOut") is False
        and len(rows) == 15
        and len(wall_pair_rows) == 72
        and diagnostics.get("pressureModelVariantAuditPass") is True
        and diagnostics.get("baselineMrfCasePass") is True
        and diagnostics.get("variantMrfCasePass") is True
        and diagnostics.get("variantWallLobeCasePass") is True
        and diagnostics.get("methodProbePass") is True
        and diagnostics.get("variantPressureSchemeApplied") == "presto!"
        and diagnostics.get("variantMomentumSchemeApplied") == "second-order-upwind"
        and diagnostics.get("variantImplicitBodyforceTreatmentApplied") is True
        and 13.0 < as_float(diagnostics.get("mrfAbsMomentReductionPct")) < 16.0
        and 13.0 < as_float(diagnostics.get("absKQReductionPct")) < 16.0
        and 8.0 < as_float(diagnostics.get("absKTReductionPct")) < 10.0
        and 17.0 < as_float(diagnostics.get("wallLobeAbsMomentReductionPct")) < 20.0
        and 17.0 < as_float(diagnostics.get("highestPressureDeltaReductionPct")) < 20.5
        and 2.6 < as_float(diagnostics.get("variantWallLobeVsOpenProp50To90")) < 2.8
        and 5000.0 < as_float(diagnostics.get("variantHighestPressureDeltaPa")) < 5200.0
        and 106.0 < as_float(diagnostics.get("variantHighestPressureDeltaThetaDeg")) < 112.0
        and as_float(
            diagnostics.get("variantHighestPressureDeltaNegativeOrthogonalQualityMin")
        )
        > 0.55
        and as_float(
            diagnostics.get("variantHighestPressureDeltaPositiveOrthogonalQualityMin")
        )
        > 0.55
        and as_float(metric_by_name.get("wallLobeAbsMomentVsOpenProp50To90Torque", {}).get("prestoImplicitBodyforce"))
        > 2.6
        and "PRESTO plus implicit body-force treatment materially reduces" in audit.get("finding", "")
        and "longer continuation" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "pressure_model_variant_audit",
        ok,
        "PRESTO plus implicit-body-force MRF variant lowers torque and the wall pressure lobe but leaves a material 50-90%R overload for the next convergence/wall-treatment gate.",
        {
            "variantMrfSummaryPath": str(variant_mrf_summary_path),
            "variantMrfRunSummaryPath": str(variant_mrf_run_summary_path),
            "variantWallSummaryPath": str(variant_wall_summary_path),
            "variantWallRunSummaryPath": str(variant_wall_run_summary_path),
            "csvPath": str(csv_path),
            "wallPairCsvPath": str(wall_pair_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_presto_continuation_audit(repo_root, checks):
    continuation_mrf_run_id = (
        "openprop_pyfluent_mrf_op0057_rootoverlap200_presto_ibf_restart250_chunk25_cleanwalls_20260525_001"
    )
    continuation_wall_run_id = (
        "openprop_wall_lobe_probe_op0057_rootoverlap200_presto_ibf_restart250_20260525_1520"
    )
    continuation_mrf_dir = repo_root / "pyfluent_mrf_runs" / continuation_mrf_run_id
    continuation_wall_dir = repo_root / "pyfluent_mrf_runs" / continuation_wall_run_id
    continuation_mrf_summary_path = continuation_mrf_dir / "openprop_pyfluent_mrf_summary.json"
    continuation_mrf_run_summary_path = continuation_mrf_dir / "openprop_pyfluent_mrf_run_summary.json"
    continuation_wall_summary_path = (
        continuation_wall_dir / "openprop_wall_lobe_probe_summary.json"
    )
    continuation_wall_run_summary_path = (
        continuation_wall_dir / "openprop_wall_lobe_probe_run_summary.json"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_PRESTO_CONTINUATION_AUDIT_20260525.csv"
    monitor_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PRESTO_CONTINUATION_MONITOR_20260525.csv"
    )
    wall_pair_csv_path = (
        repo_root / "plans" / "OPENPROP_OP0057_PRESTO_CONTINUATION_WALL_LOBE_20260525.csv"
    )
    json_path = repo_root / "plans" / "OPENPROP_OP0057_PRESTO_CONTINUATION_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-presto-continuation-audit.py"

    continuation_mrf_summary = load_json(continuation_mrf_summary_path)
    continuation_mrf_run_summary = load_json(continuation_mrf_run_summary_path)
    continuation_wall_summary = load_json(continuation_wall_summary_path)
    continuation_wall_run_summary = load_json(continuation_wall_run_summary_path)
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_pair_rows = load_csv(wall_pair_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        script_path.exists()
        and continuation_mrf_summary.get("success") is True
        and continuation_mrf_run_summary.get("ExitCode") == 0
        and continuation_mrf_run_summary.get("TimedOut") is False
        and continuation_wall_summary.get("success") is True
        and continuation_wall_run_summary.get("ExitCode") == 0
        and continuation_wall_run_summary.get("TimedOut") is False
        and len(rows) == 10
        and len(monitor_rows) == 14
        and len(wall_pair_rows) == 180
        and diagnostics.get("prestoContinuationAuditPass") is True
        and diagnostics.get("baselineMrfCasePass") is True
        and diagnostics.get("presto25MrfCasePass") is True
        and diagnostics.get("presto100MrfCasePass") is True
        and diagnostics.get("presto175MrfCasePass") is True
        and diagnostics.get("presto250MrfCasePass") is True
        and diagnostics.get("presto25WallCasePass") is True
        and diagnostics.get("presto100WallCasePass") is True
        and diagnostics.get("presto175WallCasePass") is True
        and diagnostics.get("presto250WallCasePass") is True
        and diagnostics.get("presto100PressureSchemeApplied") == "presto!"
        and diagnostics.get("presto100ImplicitBodyforceTreatmentApplied") is True
        and diagnostics.get("presto175PressureSchemeApplied") == "presto!"
        and diagnostics.get("presto175ImplicitBodyforceTreatmentApplied") is True
        and diagnostics.get("presto250PressureSchemeApplied") == "presto!"
        and diagnostics.get("presto250ImplicitBodyforceTreatmentApplied") is True
        and 25.0 < as_float(diagnostics.get("presto100AbsMomentReductionPctVsBaseline")) < 28.0
        and 12.0 < as_float(diagnostics.get("presto100AbsMomentReductionPctVsPresto25")) < 15.0
        and 30.0 < as_float(diagnostics.get("presto175AbsMomentReductionPctVsBaseline")) < 34.0
        and 6.0 < as_float(diagnostics.get("presto175AbsMomentReductionPctVsPresto100")) < 10.0
        and 34.0 < as_float(diagnostics.get("presto250AbsMomentReductionPctVsBaseline")) < 36.0
        and 2.0 < as_float(diagnostics.get("presto250AbsMomentReductionPctVsPresto175")) < 5.0
        and 25.0 < as_float(diagnostics.get("presto100AbsKQReductionPctVsBaseline")) < 28.0
        and 30.0 < as_float(diagnostics.get("presto175AbsKQReductionPctVsBaseline")) < 34.0
        and 6.0 < as_float(diagnostics.get("presto175AbsKQReductionPctVsPresto100")) < 10.0
        and 34.0 < as_float(diagnostics.get("presto250AbsKQReductionPctVsBaseline")) < 36.0
        and 2.0 < as_float(diagnostics.get("presto250AbsKQReductionPctVsPresto175")) < 5.0
        and 20.0 < as_float(diagnostics.get("presto100AbsKTReductionPctVsBaseline")) < 24.0
        and 28.0 < as_float(diagnostics.get("presto175AbsKTReductionPctVsBaseline")) < 32.0
        and 31.0 < as_float(diagnostics.get("presto250AbsKTReductionPctVsBaseline")) < 34.0
        and as_float(diagnostics.get("presto100MassFlowImbalancePct")) < 0.01
        and as_float(diagnostics.get("presto175MassFlowImbalancePct")) < 0.01
        and as_float(diagnostics.get("presto250MassFlowImbalancePct")) < 0.01
        and 28.0 < as_float(diagnostics.get("presto100WallLobeMomentReductionPctVsBaseline")) < 31.0
        and 12.0 < as_float(diagnostics.get("presto100WallLobeMomentReductionPctVsPresto25")) < 15.0
        and 34.0 < as_float(diagnostics.get("presto175WallLobeMomentReductionPctVsBaseline")) < 38.0
        and 8.0 < as_float(diagnostics.get("presto175WallLobeMomentReductionPctVsPresto100")) < 12.0
        and 38.0 < as_float(diagnostics.get("presto250WallLobeMomentReductionPctVsBaseline")) < 41.0
        and 3.0 < as_float(diagnostics.get("presto250WallLobeMomentReductionPctVsPresto175")) < 7.0
        and 2.25 < as_float(diagnostics.get("presto100WallLobeVsOpenProp50To90")) < 2.45
        and 2.05 < as_float(diagnostics.get("presto175WallLobeVsOpenProp50To90")) < 2.20
        and 1.98 < as_float(diagnostics.get("presto250WallLobeVsOpenProp50To90")) < 2.05
        and 4600.0 < as_float(diagnostics.get("presto100HighestPressureDeltaPa")) < 4900.0
        and 4000.0 < as_float(diagnostics.get("presto175HighestPressureDeltaPa")) < 4200.0
        and 3400.0 < as_float(diagnostics.get("presto250HighestPressureDeltaPa")) < 3650.0
        and 102.0 < as_float(diagnostics.get("presto100HighestPressureDeltaThetaDeg")) < 106.0
        and 102.0 < as_float(diagnostics.get("presto175HighestPressureDeltaThetaDeg")) < 106.0
        and 102.0 < as_float(diagnostics.get("presto250HighestPressureDeltaThetaDeg")) < 106.0
        and -1.0 < as_float(diagnostics.get("lastChunkAbsKQDeltaPct")) < -0.2
        and metric_by_name.get("wallLobeVsOpenProp50To90", {}).get(
            "prestoIbf250Equivalent"
        ) == str(diagnostics.get("presto250WallLobeVsOpenProp50To90"))
        and "same-method PRESTO/implicit-body-force continuation keeps reducing" in audit.get("finding", "")
        and "Stop same-method convergence probing" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "presto_continuation_audit",
        ok,
        "Same-method PRESTO plus implicit-body-force continuation reached the <1% chunk-drift gate while the wall lobe remains just above 2x OpenProp.",
        {
            "continuationMrfSummaryPath": str(continuation_mrf_summary_path),
            "continuationMrfRunSummaryPath": str(continuation_mrf_run_summary_path),
            "continuationWallSummaryPath": str(continuation_wall_summary_path),
            "continuationWallRunSummaryPath": str(continuation_wall_run_summary_path),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallPairCsvPath": str(wall_pair_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_rotating_region_ab_audit(repo_root, checks):
    domain_dir = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_sector_periodic_120_tegap100_rootoverlap200_rotorR085_L085_fusedcut_fluidsonly_20260525_01"
    )
    mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_rootoverlap200_rotorR085_L085_nonconf_allfluid_g30_v150_20260525_001"
    )
    mrf_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_rootoverlap200_rotorR085_L085_presto_ibf_it75_chunk25_cleanwalls_20260525_001"
    )
    wall_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_wall_lobe_probe_op0057_rootoverlap200_rotorR085_L085_presto_ibf_it75_20260525_1538"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_ROTATING_REGION_AB_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_ROTATING_REGION_AB_MONITOR_20260525.csv"
    wall_pair_csv_path = repo_root / "plans" / "OPENPROP_OP0057_ROTATING_REGION_AB_WALL_LOBE_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_ROTATING_REGION_AB_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-rotating-region-ab-audit.py"

    domain_summary = load_json(domain_dir / "op_0057_side_named_openwater_domain_summary.json")
    mesh_summary = load_json(mesh_dir / "openprop_pyfluent_step_summary.json")
    mrf_summary = load_json(mrf_dir / "openprop_pyfluent_mrf_summary.json")
    mrf_run_summary = load_json(mrf_dir / "openprop_pyfluent_mrf_run_summary.json")
    wall_summary = load_json(wall_dir / "openprop_wall_lobe_probe_summary.json")
    wall_run_summary = load_json(wall_dir / "openprop_wall_lobe_probe_run_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_pair_rows = load_csv(wall_pair_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        script_path.exists()
        and domain_summary.get("success") is True
        and abs(
            as_float(domain_summary.get("rotorRadiusMm"))
            / as_float(domain_summary.get("diameterMm"))
            - 0.85
        )
        < 1.0e-9
        and abs(
            abs(as_float(domain_summary.get("rotorXMaxMm")))
            / as_float(domain_summary.get("diameterMm"))
            - 0.85
        )
        < 1.0e-9
        and mesh_summary.get("success") is True
        and mesh_summary.get("surfaceMeshSuccess") is True
        and mesh_summary.get("volumeMeshSuccess") is True
        and mrf_summary.get("success") is True
        and mrf_run_summary.get("ExitCode") == 0
        and mrf_run_summary.get("TimedOut") is False
        and wall_summary.get("success") is True
        and wall_run_summary.get("ExitCode") == 0
        and wall_run_summary.get("TimedOut") is False
        and len(rows) == 9
        and len(monitor_rows) == 3
        and len(wall_pair_rows) == 62
        and diagnostics.get("rotatingRegionAbAuditPass") is True
        and diagnostics.get("variantRejected") is True
        and diagnostics.get("baselineMrfCasePass") is True
        and diagnostics.get("variantMrfCasePass") is True
        and diagnostics.get("baselineWallCasePass") is True
        and diagnostics.get("variantWallProbeSuccess") is True
        and diagnostics.get("variantWallStrictCasePass") is False
        and 2.4 < as_float(diagnostics.get("variantAbsKQRatioVsBaseline")) < 2.7
        and 2.3 < as_float(diagnostics.get("variantAbsKTRatioVsBaseline")) < 2.6
        and 8.4 < as_float(diagnostics.get("variantWallLobeVsOpenProp50To90")) < 8.9
        and 4.0 < as_float(diagnostics.get("variantWallLobeRatioVsBaseline")) < 4.5
        and 8700.0 < as_float(diagnostics.get("variantHighestPressureDeltaPa")) < 9000.0
        and metric_by_name.get("wallLobeVsOpenProp50To90", {}).get(
            "expandedRotorR085L085Presto75"
        ) == str(diagnostics.get("variantWallLobeVsOpenProp50To90"))
        and "MRF screening should include rotating-region/interface sensitivity" in diagnostics.get(
            "industryStandardCheck", ""
        )
        and "expanded rotating-region case is rejected" in audit.get("finding", "")
        and "Do not continue this expanded-rotor branch" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "rotating_region_ab_audit",
        ok,
        "Expanded 0.85D rotating-region A/B is rejected because it worsens torque, wall-lobe loading, and wall-pair completeness versus the accepted 0.65D branch.",
        {
            "domainSummaryPath": str(domain_dir / "op_0057_side_named_openwater_domain_summary.json"),
            "meshSummaryPath": str(mesh_dir / "openprop_pyfluent_step_summary.json"),
            "mrfSummaryPath": str(mrf_dir / "openprop_pyfluent_mrf_summary.json"),
            "wallSummaryPath": str(wall_dir / "openprop_wall_lobe_probe_summary.json"),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallPairCsvPath": str(wall_pair_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_wake_domain_ab_audit(repo_root, checks):
    domain_dir = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_sector_periodic_120_tegap100_rootoverlap200_wake6D_fusedcut_fluidsonly_20260525_01"
    )
    mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_rootoverlap200_wake6D_nonconf_allfluid_g30_v150_20260525_001"
    )
    mrf_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_rootoverlap200_wake6D_presto_ibf_it75_chunk25_cleanwalls_20260525_001"
    )
    wall_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_wall_lobe_probe_op0057_rootoverlap200_wake6D_presto_ibf_it75_20260525_1551"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_WAKE_DOMAIN_AB_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_WAKE_DOMAIN_AB_MONITOR_20260525.csv"
    wall_pair_csv_path = repo_root / "plans" / "OPENPROP_OP0057_WAKE_DOMAIN_AB_WALL_LOBE_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_WAKE_DOMAIN_AB_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-wake-domain-ab-audit.py"

    domain_summary = load_json(domain_dir / "op_0057_side_named_openwater_domain_summary.json")
    mesh_summary = load_json(mesh_dir / "openprop_pyfluent_step_summary.json")
    mrf_summary = load_json(mrf_dir / "openprop_pyfluent_mrf_summary.json")
    mrf_run_summary = load_json(mrf_dir / "openprop_pyfluent_mrf_run_summary.json")
    wall_summary = load_json(wall_dir / "openprop_wall_lobe_probe_summary.json")
    wall_run_summary = load_json(wall_dir / "openprop_wall_lobe_probe_run_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_pair_rows = load_csv(wall_pair_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}

    ok = (
        script_path.exists()
        and domain_summary.get("success") is True
        and abs(as_float(domain_summary.get("downstreamMm")) / as_float(domain_summary.get("diameterMm")) - 6.0)
        < 1.0e-9
        and abs(as_float(domain_summary.get("upstreamMm")) / as_float(domain_summary.get("diameterMm")) - 3.0)
        < 1.0e-9
        and abs(as_float(domain_summary.get("outerRadiusMm")) / as_float(domain_summary.get("diameterMm")) - 4.0)
        < 1.0e-9
        and abs(as_float(domain_summary.get("rotorRadiusMm")) / as_float(domain_summary.get("diameterMm")) - 0.65)
        < 1.0e-9
        and abs(abs(as_float(domain_summary.get("rotorXMaxMm"))) / as_float(domain_summary.get("diameterMm")) - 0.60)
        < 1.0e-9
        and mesh_summary.get("success") is True
        and mesh_summary.get("surfaceMeshSuccess") is True
        and mesh_summary.get("volumeMeshSuccess") is True
        and mrf_summary.get("success") is True
        and mrf_run_summary.get("ExitCode") == 0
        and mrf_run_summary.get("TimedOut") is False
        and wall_summary.get("success") is True
        and wall_run_summary.get("ExitCode") == 0
        and wall_run_summary.get("TimedOut") is False
        and len(rows) == 9
        and len(monitor_rows) == 3
        and len(wall_pair_rows) == 58
        and diagnostics.get("wakeDomainAbAuditPass") is True
        and diagnostics.get("wakeRejected") is True
        and diagnostics.get("baselineMrfCasePass") is True
        and diagnostics.get("wakeMrfCasePass") is True
        and diagnostics.get("baselineWallCasePass") is True
        and diagnostics.get("wakeWallProbeSuccess") is True
        and diagnostics.get("wakeWallStrictCasePass") is False
        and 1.6 < as_float(diagnostics.get("wakeAbsKQRatioVsBaseline")) < 1.8
        and 1.5 < as_float(diagnostics.get("wakeAbsKTRatioVsBaseline")) < 1.8
        and 0.0 < as_float(diagnostics.get("wakeMassFlowImbalancePct")) < 0.001
        and as_float(diagnostics.get("wakeMassFlowImbalanceRatioVsBaseline")) < 0.2
        and 6.2 < as_float(diagnostics.get("wakeWallLobeVsOpenProp50To90")) < 6.6
        and 3.0 < as_float(diagnostics.get("wakeWallLobeRatioVsBaseline")) < 3.4
        and 5500.0 < as_float(diagnostics.get("wakeHighestPressureDeltaPa")) < 5700.0
        and int(diagnostics.get("wakeWallSidePairRowCount") or 0) == 22
        and int(diagnostics.get("wakeMissingRequestedPropWallCount") or 0) == 1
        and metric_by_name.get("wallLobeVsOpenProp50To90", {}).get(
            "wake6dRotorR065L060Presto75"
        ) == str(diagnostics.get("wakeWallLobeVsOpenProp50To90"))
        and "Open-water propeller CFD should prove boundary/domain independence" in diagnostics.get(
            "industryStandardCheck", ""
        )
        and "6D downstream wake/outlet branch is rejected" in audit.get("finding", "")
        and "Do not continue the wake6D branch to DOE/RSO" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "wake_domain_ab_audit",
        ok,
        "Longer 6D wake/outlet A/B is rejected because it improves mass conservation but worsens torque scale and wall-lobe loading.",
        {
            "domainSummaryPath": str(domain_dir / "op_0057_side_named_openwater_domain_summary.json"),
            "meshSummaryPath": str(mesh_dir / "openprop_pyfluent_step_summary.json"),
            "mrfSummaryPath": str(mrf_dir / "openprop_pyfluent_mrf_summary.json"),
            "wallSummaryPath": str(wall_dir / "openprop_wall_lobe_probe_summary.json"),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallPairCsvPath": str(wall_pair_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
        },
    )


def test_sliding_mesh_feasibility_audit(repo_root, checks):
    run_no_dynamic = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_feasibility_op0057_restart250_dt001_n2_20260525_1608"
    )
    run_bounded = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_feasibility_op0057_restart250_dynmesh_dt001_n2_20260525_1615"
    )
    run_first_order = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_feasibility_op0057_restart250_dynmesh_fo_dt001_n2_20260525_1620"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_FEASIBILITY_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_FEASIBILITY_MONITOR_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_FEASIBILITY_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-feasibility-audit.py"
    runner_path = repo_root / "tools" / "run-openprop-sliding-mesh-feasibility.py"
    wrapper_path = repo_root / "tools" / "invoke-openprop-sliding-mesh-feasibility.ps1"

    no_dynamic = load_json(run_no_dynamic / "openprop_sliding_mesh_feasibility_summary.json")
    bounded = load_json(run_bounded / "openprop_sliding_mesh_feasibility_summary.json")
    first_order = load_json(run_first_order / "openprop_sliding_mesh_feasibility_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    final = {row.get("case"): row for row in rows}.get("dynamic_mesh_first_order_probe") or {}

    ok = (
        script_path.exists()
        and runner_path.exists()
        and wrapper_path.exists()
        and no_dynamic.get("success") is True
        and (no_dynamic.get("slidingMeshStatus") or {}).get("configurationAccepted") is False
        and bounded.get("success") is False
        and (bounded.get("slidingMeshStatus") or {}).get("configurationAccepted") is True
        and "unsteady_2nd_order_bounded" in str(bounded.get("fatalTrace") or "")
        and first_order.get("success") is True
        and (first_order.get("slidingMeshStatus") or {}).get("configurationAccepted") is True
        and len(first_order.get("monitorSamples") or []) == 2
        and len(rows) == 3
        and len(monitor_rows) == 2
        and diagnostics.get("slidingMeshFeasibilityAuditPass") is True
        and diagnostics.get("promoteToSlidingStartup") is True
        and diagnostics.get("firstAttemptConfigurationAccepted") is False
        and diagnostics.get("boundedSecondOrderConfigurationAccepted") is True
        and diagnostics.get("boundedSecondOrderFailureSignature") == "bounded_second_order_dynamic_mesh_menu_unavailable"
        and diagnostics.get("finalConfigurationAccepted") is True
        and diagnostics.get("finalSuccess") is True
        and int(diagnostics.get("finalMonitorSampleCount") or 0) == 2
        and diagnostics.get("finalMeshMotionEnabled") is True
        and diagnostics.get("finalFrameMotionEnabled") is False
        and diagnostics.get("finalDynamicMeshEnabled") is True
        and int(diagnostics.get("rotorStatorInterfacePairCount") or 0) == 3
        and int(diagnostics.get("periodicPairCount") or 0) == 2
        and 1.4 < as_float(diagnostics.get("finalApproxRotationDeg")) < 1.7
        and 1.05 < as_float(diagnostics.get("finalAbsKQRatioVsRestart250")) < 1.2
        and 1.1 < as_float(diagnostics.get("finalAbsKTRatioVsRestart250")) < 1.25
        and as_float(diagnostics.get("finalMassFlowImbalancePct")) < 0.01
        and final.get("meshMotionEnabled") == "True"
        and final.get("frameMotionEnabled") == "False"
        and "MRF as a frozen-rotor approximation" in diagnostics.get("industryStandardCheck", "")
        and "True sliding mesh is feasible" in audit.get("finding", "")
        and "Promote to a short sliding-mesh startup run" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "sliding_mesh_feasibility_audit",
        ok,
        "Accepted restart250 sector case can be converted to dynamic mesh/sliding startup with first-order transient controls.",
        {
            "noDynamicRun": str(run_no_dynamic),
            "boundedRun": str(run_bounded),
            "firstOrderRun": str(run_first_order),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "final": final,
        },
    )


def test_sliding_mesh_startup_audit(repo_root, checks):
    startup_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_startup_op0057_restart250_dynmesh_fo_dt001_n24_20260525_1617"
    )
    wall_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_wall_lobe_probe_op0057_sliding_startup_dt001_n24_20260525_1627"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_STARTUP_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_STARTUP_MONITOR_20260525.csv"
    wall_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_STARTUP_WALL_LOBE_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_STARTUP_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-startup-audit.py"

    startup_summary = load_json(startup_dir / "openprop_sliding_mesh_feasibility_summary.json")
    startup_run_summary = load_json(startup_dir / "openprop_sliding_mesh_feasibility_run_summary.json")
    wall_summary = load_json(wall_dir / "openprop_wall_lobe_probe_summary.json")
    wall_run_summary = load_json(wall_dir / "openprop_wall_lobe_probe_run_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_rows = load_csv(wall_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}
    final = monitor_rows[-1] if monitor_rows else {}

    ok = (
        script_path.exists()
        and startup_summary.get("success") is True
        and startup_run_summary.get("ExitCode") == 0
        and startup_run_summary.get("TimedOut") is False
        and (startup_summary.get("slidingMeshStatus") or {}).get("configurationAccepted") is True
        and (startup_summary.get("cellZoneAfterConversion") or {}).get("meshMotionEnabled") is True
        and (startup_summary.get("cellZoneAfterConversion") or {}).get("frameMotionEnabled") is False
        and (startup_dir / "op_0057_sliding_mesh_feasibility.cas.h5").exists()
        and (startup_dir / "op_0057_sliding_mesh_feasibility.dat.h5").exists()
        and wall_summary.get("success") is True
        and wall_run_summary.get("ExitCode") == 0
        and wall_run_summary.get("TimedOut") is False
        and len(rows) == 9
        and len(monitor_rows) == 24
        and len(wall_rows) == 72
        and diagnostics.get("slidingMeshStartupAuditPass") is True
        and diagnostics.get("startupAcceptedForLongerSliding") is True
        and diagnostics.get("pressureLobeMateriallyImproved") is False
        and diagnostics.get("configurationAccepted") is True
        and diagnostics.get("meshMotionEnabled") is True
        and diagnostics.get("frameMotionEnabled") is False
        and int(diagnostics.get("timeStepCount") or 0) == 24
        and 18.0 < as_float(diagnostics.get("finalApproxRotationDeg")) < 18.3
        and 1.0 < as_float(diagnostics.get("finalAbsKQRatioVsRestart250")) < 1.05
        and 1.0 < as_float(diagnostics.get("finalAbsKTRatioVsRestart250")) < 1.05
        and as_float(diagnostics.get("finalMassFlowImbalancePct")) < 0.001
        and diagnostics.get("wallProbeSuccess") is True
        and diagnostics.get("wallStrictCasePass") is True
        and 2.0 < as_float(diagnostics.get("wallLobeVsOpenProp50To90")) < 2.1
        and 1.0 < as_float(diagnostics.get("wallLobeRatioVsRestart250")) < 1.05
        and 3500.0 < as_float(diagnostics.get("highestPressureDeltaPa")) < 3650.0
        and final.get("timeStep") == "24"
        and 18.0 < as_float(final.get("approxRotationDeg")) < 18.3
        and 18.0 < as_float(final.get("cumulativeApproxRotationDeg")) < 18.3
        and metric_by_name.get("wallLobeVsOpenProp50To90", {}).get("slidingStartup18deg")
        == str(diagnostics.get("wallLobeVsOpenProp50To90"))
        and "Sliding mesh is the appropriate Fluent model" in diagnostics.get("industryStandardCheck", "")
        and "does not materially repair" in audit.get("finding", "")
        and "Continue to about 60 degrees total rotation" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "sliding_mesh_startup_audit",
        ok,
        "The 18-degree first-order sliding startup is stable but does not materially reduce the 50-90%R wall-lobe excess.",
        {
            "startupDir": str(startup_dir),
            "wallDir": str(wall_dir),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallCsvPath": str(wall_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "final": final,
        },
    )


def test_sliding_mesh_extension_audit(repo_root, checks):
    extension_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n56_from18deg_decim_20260525_1732"
    )
    wall_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_wall_lobe_probe_op0057_sliding_extend60_dt001_n56_decim_20260525_1740"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_EXTENSION_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_EXTENSION_MONITOR_20260525.csv"
    wall_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_EXTENSION_WALL_LOBE_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_EXTENSION_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-extension-audit.py"

    extension_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_summary.json")
    extension_run_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_run_summary.json")
    wall_summary = load_json(wall_dir / "openprop_wall_lobe_probe_summary.json")
    wall_run_summary = load_json(wall_dir / "openprop_wall_lobe_probe_run_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_rows = load_csv(wall_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}
    final = monitor_rows[-1] if monitor_rows else {}

    ok = (
        script_path.exists()
        and extension_summary.get("success") is True
        and extension_summary.get("restartMode") == "sliding_mesh_continuation"
        and extension_run_summary.get("ExitCode") == 0
        and extension_run_summary.get("TimedOut") is False
        and int(extension_summary.get("timeStepCount") or 0) == 56
        and int(extension_summary.get("sampleEverySteps") or 0) == 56
        and int(extension_summary.get("checkpointEverySteps") or 0) == 14
        and (extension_summary.get("outputCaseDataExists") is True)
        and (extension_dir / "op_0057_sliding_mesh_feasibility.cas.h5").exists()
        and (extension_dir / "op_0057_sliding_mesh_feasibility.dat.h5").exists()
        and wall_summary.get("success") is True
        and wall_run_summary.get("ExitCode") == 0
        and wall_run_summary.get("TimedOut") is False
        and len(rows) == 10
        and len(monitor_rows) == 1
        and len(wall_rows) == 108
        and diagnostics.get("slidingMeshExtensionAuditPass") is True
        and diagnostics.get("extensionAcceptedForDecision") is True
        and diagnostics.get("continueSlidingToSectorPeriod") is True
        and diagnostics.get("pressureLobeReducedVsBaseline") is True
        and diagnostics.get("pressureLobeStillHighVsOpenProp") is True
        and diagnostics.get("restartMode") == "sliding_mesh_continuation"
        and int(diagnostics.get("timeStepCount") or 0) == 56
        and int(diagnostics.get("sampleEverySteps") or 0) == 56
        and int(diagnostics.get("checkpointEverySteps") or 0) == 14
        and diagnostics.get("momentFallbackUsed") is True
        and int(diagnostics.get("momentFallbackValidZoneCount") or 0) == 9
        and int(diagnostics.get("momentFallbackMissingZoneCount") or 0) == 4
        and 60.0 < as_float(diagnostics.get("finalCumulativeApproxRotationDeg")) < 61.0
        and 0.86 < as_float(diagnostics.get("finalAbsKQRatioVsRestart250")) < 0.91
        and 0.86 < as_float(diagnostics.get("finalAbsKTRatioVsRestart250")) < 0.92
        and as_float(diagnostics.get("finalMassFlowImbalancePct")) < 0.001
        and diagnostics.get("wallProbeSuccess") is True
        and diagnostics.get("wallStrictCasePass") is True
        and 1.75 < as_float(diagnostics.get("wallLobeVsOpenProp50To90")) < 1.82
        and 0.86 < as_float(diagnostics.get("wallLobeRatioVsRestart250")) < 0.91
        and 3050.0 < as_float(diagnostics.get("highestPressureDeltaPa")) < 3120.0
        and final.get("cumulativeTimeStep") == "80"
        and final.get("momentFallbackUsed") == "True"
        and 60.0 < as_float(final.get("cumulativeApproxRotationDeg")) < 61.0
        and metric_by_name.get("wallLobeVsOpenProp50To90", {}).get("slidingExtension60deg")
        == str(diagnostics.get("wallLobeVsOpenProp50To90"))
        and "MRF is an appropriate steady frozen-rotor initializer" in diagnostics.get("industryStandardCheck", "")
        and "does not clear the geometry/physics gate" in audit.get("finding", "")
        and "one full 120-degree sector period" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "sliding_mesh_extension_audit",
        ok,
        "The decimated 60-degree sliding extension is stable and lowers the wall-lobe, but remains too high for DOE/RSO input.",
        {
            "extensionDir": str(extension_dir),
            "wallDir": str(wall_dir),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallCsvPath": str(wall_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "final": final,
        },
    )


def test_sliding_mesh_120deg_audit(repo_root, checks):
    extension_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n80_from60deg_decim_20260525_2000"
    )
    wall_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_wall_lobe_probe_op0057_sliding_extend120_dt001_n80_decim_20260525_2008"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_120DEG_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_120DEG_MONITOR_20260525.csv"
    wall_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_120DEG_WALL_LOBE_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_120DEG_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-120deg-audit.py"

    extension_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_summary.json")
    extension_run_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_run_summary.json")
    wall_summary = load_json(wall_dir / "openprop_wall_lobe_probe_summary.json")
    wall_run_summary = load_json(wall_dir / "openprop_wall_lobe_probe_run_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_rows = load_csv(wall_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}
    final = monitor_rows[-1] if monitor_rows else {}

    ok = (
        script_path.exists()
        and extension_summary.get("success") is True
        and extension_summary.get("restartMode") == "sliding_mesh_continuation"
        and extension_run_summary.get("ExitCode") == 0
        and extension_run_summary.get("TimedOut") is False
        and int(extension_summary.get("timeStepCount") or 0) == 80
        and int(extension_summary.get("sampleEverySteps") or 0) == 80
        and int(extension_summary.get("checkpointEverySteps") or 0) == 20
        and (extension_summary.get("outputCaseDataExists") is True)
        and (extension_dir / "op_0057_sliding_mesh_feasibility.cas.h5").exists()
        and (extension_dir / "op_0057_sliding_mesh_feasibility.dat.h5").exists()
        and wall_summary.get("success") is True
        and wall_run_summary.get("ExitCode") == 0
        and wall_run_summary.get("TimedOut") is False
        and len(rows) == 10
        and len(monitor_rows) == 1
        and len(wall_rows) == 144
        and diagnostics.get("slidingMesh120DegAuditPass") is True
        and diagnostics.get("extensionAcceptedForDecision") is True
        and diagnostics.get("pressureLobeReducedVsBaseline") is True
        and diagnostics.get("pressureLobeClearedVsOpenProp") is True
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("restartMode") == "sliding_mesh_continuation"
        and int(diagnostics.get("timeStepCount") or 0) == 80
        and int(diagnostics.get("sampleEverySteps") or 0) == 80
        and int(diagnostics.get("checkpointEverySteps") or 0) == 20
        and diagnostics.get("wallProbeSuccess") is True
        and diagnostics.get("wallStrictCasePass") is True
        and 120.0 < as_float(diagnostics.get("finalCumulativeApproxRotationDeg")) < 122.0
        and 0.56 < as_float(diagnostics.get("finalAbsKQRatioVsRestart250")) < 0.60
        and 0.63 < as_float(diagnostics.get("finalAbsKQRatioVs60deg")) < 0.68
        and 0.58 < as_float(diagnostics.get("finalAbsKTRatioVsRestart250")) < 0.62
        and as_float(diagnostics.get("finalMassFlowImbalancePct")) < 0.001
        and 1.10 < as_float(diagnostics.get("wallLobeVsOpenProp50To90")) < 1.16
        and 0.54 < as_float(diagnostics.get("wallLobeRatioVsRestart250")) < 0.59
        and 0.61 < as_float(diagnostics.get("wallLobeRatioVs60deg")) < 0.66
        and 2000.0 < as_float(diagnostics.get("highestPressureDeltaPa")) < 2080.0
        and final.get("cumulativeTimeStep") == "160"
        and final.get("momentFallbackUsed") == "False"
        and 120.0 < as_float(final.get("cumulativeApproxRotationDeg")) < 122.0
        and metric_by_name.get("wallLobeVsOpenProp50To90", {}).get("slidingExtension120deg")
        == str(diagnostics.get("wallLobeVsOpenProp50To90"))
        and "one full 3-blade sector period" in diagnostics.get("industryStandardCheck", "")
        and "materially lowers the pressure" in audit.get("finding", "")
        and "second 120-degree sector-period transient" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "sliding_mesh_120deg_audit",
        ok,
        "The full 120-degree sliding continuation is stable and brings the 50-90%R wall-lobe below the provisional OpenProp-scale gate, but remains a transient validation gate rather than DOE/RSO input.",
        {
            "extensionDir": str(extension_dir),
            "wallDir": str(wall_dir),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallCsvPath": str(wall_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "final": final,
        },
    )


def test_sliding_mesh_period2_audit(repo_root, checks):
    extension_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from120deg_decim_20260525_2015"
    )
    wall_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_wall_lobe_probe_op0057_sliding_extend240_dt001_n160_decim_20260525_2033"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD2_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD2_MONITOR_20260525.csv"
    wall_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD2_WALL_LOBE_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD2_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-period2-audit.py"

    extension_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_summary.json")
    extension_run_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_run_summary.json")
    wall_summary = load_json(wall_dir / "openprop_wall_lobe_probe_summary.json")
    wall_run_summary = load_json(wall_dir / "openprop_wall_lobe_probe_run_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_rows = load_csv(wall_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}
    final = monitor_rows[-1] if monitor_rows else {}

    ok = (
        script_path.exists()
        and extension_summary.get("success") is True
        and extension_summary.get("restartMode") == "sliding_mesh_continuation"
        and extension_run_summary.get("ExitCode") == 0
        and extension_run_summary.get("TimedOut") is False
        and int(extension_summary.get("timeStepCount") or 0) == 160
        and int(extension_summary.get("sampleEverySteps") or 0) == 40
        and int(extension_summary.get("checkpointEverySteps") or 0) == 40
        and (extension_summary.get("outputCaseDataExists") is True)
        and (extension_dir / "op_0057_sliding_mesh_feasibility.cas.h5").exists()
        and (extension_dir / "op_0057_sliding_mesh_feasibility.dat.h5").exists()
        and wall_summary.get("success") is True
        and wall_run_summary.get("ExitCode") == 0
        and wall_run_summary.get("TimedOut") is False
        and len(rows) == 9
        and len(monitor_rows) == 4
        and len(wall_rows) == 72
        and diagnostics.get("slidingMeshPeriod2AuditPass") is True
        and diagnostics.get("pressureLobeClearedVsOpenProp") is True
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("secondConfigurationAccepted") is True
        and diagnostics.get("secondMeshMotionEnabled") is True
        and diagnostics.get("secondFrameMotionEnabled") is False
        and int(diagnostics.get("secondTimeStepCount") or 0) == 160
        and int(diagnostics.get("secondMonitorSampleCount") or 0) == 4
        and 241.0 < as_float(diagnostics.get("secondEndpointRotationDeg")) < 243.0
        and 0.79 < as_float(diagnostics.get("endpointAbsKQRatioSecondVsFirst")) < 0.83
        and 0.72 < as_float(diagnostics.get("secondMeanAbsKQRatioVsFirstEndpoint")) < 0.75
        and 0.84 < as_float(diagnostics.get("secondWallLobeVsOpenProp50To90")) < 0.89
        and 1500.0 < as_float(diagnostics.get("secondWallHighestPressureDeltaPa")) < 1550.0
        and diagnostics.get("secondWallProbeSuccess") is True
        and diagnostics.get("secondWallStrictCasePass") is True
        and final.get("cumulativeTimeStep") == "320"
        and 241.0 < as_float(final.get("cumulativeApproxRotationDeg")) < 243.0
        and metric_by_name.get("absKQ", {}).get("secondSectorEndpoint240deg")
        == str(diagnostics.get("secondEndpointAbsKQ"))
        and "transient periodicity check" in diagnostics.get("industryStandardCheck", "")
        and "not time-periodic yet" in audit.get("finding", "")
        and "Continue one more 120-degree sector period" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "sliding_mesh_period2_audit",
        ok,
        "The second sector-period continuation keeps the pressure lobe below OpenProp scale but shows endpoint torque still drifting, so it remains out of DOE/RSO.",
        {
            "extensionDir": str(extension_dir),
            "wallDir": str(wall_dir),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallCsvPath": str(wall_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "final": final,
        },
    )


def test_sliding_mesh_period3_audit(repo_root, checks):
    extension_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from240deg_decim_20260525_2045"
    )
    wall_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_wall_lobe_probe_op0057_sliding_extend360_dt001_n160_decim_20260525_2105"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD3_AUDIT_20260525.csv"
    monitor_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD3_MONITOR_20260525.csv"
    wall_csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD3_WALL_LOBE_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD3_AUDIT_20260525.json"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-period3-audit.py"

    extension_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_summary.json")
    extension_run_summary = load_json(extension_dir / "openprop_sliding_mesh_feasibility_run_summary.json")
    wall_summary = load_json(wall_dir / "openprop_wall_lobe_probe_summary.json")
    wall_run_summary = load_json(wall_dir / "openprop_wall_lobe_probe_run_summary.json")
    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_csv_path)
    wall_rows = load_csv(wall_csv_path)
    audit = load_json(json_path)
    diagnostics = audit.get("diagnostics") or {}
    metric_by_name = {row.get("metric"): row for row in rows}
    final = monitor_rows[-1] if monitor_rows else {}

    ok = (
        script_path.exists()
        and extension_summary.get("success") is True
        and extension_summary.get("restartMode") == "sliding_mesh_continuation"
        and extension_run_summary.get("ExitCode") == 0
        and extension_run_summary.get("TimedOut") is False
        and int(extension_summary.get("timeStepCount") or 0) == 160
        and int(extension_summary.get("sampleEverySteps") or 0) == 40
        and int(extension_summary.get("checkpointEverySteps") or 0) == 40
        and (extension_summary.get("outputCaseDataExists") is True)
        and (extension_dir / "op_0057_sliding_mesh_feasibility.cas.h5").exists()
        and (extension_dir / "op_0057_sliding_mesh_feasibility.dat.h5").exists()
        and wall_summary.get("success") is True
        and wall_run_summary.get("ExitCode") == 0
        and wall_run_summary.get("TimedOut") is False
        and len(rows) == 9
        and len(monitor_rows) == 8
        and len(wall_rows) == 72
        and diagnostics.get("slidingMeshPeriod3AuditPass") is True
        and diagnostics.get("pressureLobeClearedVsOpenProp") is True
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("thirdConfigurationAccepted") is True
        and diagnostics.get("thirdMeshMotionEnabled") is True
        and diagnostics.get("thirdFrameMotionEnabled") is False
        and int(diagnostics.get("thirdTimeStepCount") or 0) == 160
        and int(diagnostics.get("thirdMonitorSampleCount") or 0) == 4
        and 362.0 < as_float(diagnostics.get("thirdEndpointRotationDeg")) < 364.0
        and 1.10 < as_float(diagnostics.get("endpointAbsKQRatioThirdVsSecond")) < 1.15
        and 1.12 < as_float(diagnostics.get("meanAbsKQRatioThirdVsSecond")) < 1.16
        and 0.96 < as_float(diagnostics.get("thirdWallLobeVsOpenProp50To90")) < 1.02
        and 2020.0 < as_float(diagnostics.get("thirdWallHighestPressureDeltaPa")) < 2080.0
        and diagnostics.get("thirdWallProbeSuccess") is True
        and diagnostics.get("thirdWallStrictCasePass") is True
        and final.get("cumulativeTimeStep") == "480"
        and 362.0 < as_float(final.get("cumulativeApproxRotationDeg")) < 364.0
        and metric_by_name.get("absKQ", {}).get("thirdSectorEndpoint360deg")
        == str(diagnostics.get("thirdEndpointAbsKQ"))
        and "transient periodicity check" in diagnostics.get("industryStandardCheck", "")
        and "not periodic" in audit.get("finding", "")
        and "compact period-trend plot/report" in audit.get("nextAction", "")
    )
    add_check(
        checks,
        "sliding_mesh_period3_audit",
        ok,
        "The third sector-period continuation remains stable and below the wall-lobe scale gate, but endpoint and mean torque still are not periodic.",
        {
            "extensionDir": str(extension_dir),
            "wallDir": str(wall_dir),
            "csvPath": str(csv_path),
            "monitorCsvPath": str(monitor_csv_path),
            "wallCsvPath": str(wall_csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "final": final,
        },
    )


def test_sliding_mesh_period_trend(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.md"
    png_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.png"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-period-trend.py"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    json_rows = report.get("rows") or []
    latest = rows[-1] if rows else {}
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    ok = (
        script_path.exists()
        and len(rows) == len(json_rows) == 3
        and [row.get("case") for row in rows]
        == [
            "endpoint_120deg",
            "period2_endpoint_240deg",
            "period3_endpoint_360deg",
        ]
        and md_path.exists()
        and png_path.exists()
        and png_path.stat().st_size > 10_000
        and report.get("plotStatus") == "created"
        and diagnostics.get("trendPass") is True
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("wallLobeBelowGateAllRecent") is True
        and "Do not start DOE/RSO" in str(diagnostics.get("recommendation") or "")
        and "KQ and wall-lobe trends are still oscillating" in str(diagnostics.get("recommendation") or "")
        and "OpenProp OP0057 Sliding-Mesh Period Trend" in markdown
        and "OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.png" in markdown
        and 362.0 < as_float(latest.get("endpointRotationDeg")) < 364.0
        and 0.060 < as_float(latest.get("endpointAbsKQ")) < 0.063
        and 0.055 < as_float(latest.get("periodMeanAbsKQ")) < 0.058
        and 0.96 < as_float(latest.get("wallLobeVsOpenProp50To90")) < 1.02
        and 10.0 < as_float(latest.get("endpointAbsKQDeltaPctVsPrevious")) < 15.0
        and 12.0 < as_float(latest.get("periodMeanAbsKQDeltaPctVsPrevious")) < 16.0
        and 10.0 < as_float(latest.get("wallLobeDeltaPctVsPrevious")) < 18.0
    )
    add_check(
        checks,
        "sliding_mesh_period_trend",
        ok,
        "The compact sector-period trend report captures the nonperiodic 120/240/360-degree loading history and blocks DOE/RSO promotion.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "pngPath": str(png_path),
            "diagnostics": diagnostics,
            "latest": latest,
        },
    )


def test_sliding_mesh_setup_review(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_SETUP_REVIEW_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_SETUP_REVIEW_20260525.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_SETUP_REVIEW_20260525.md"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-setup-review.py"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    by_check = {row.get("check"): row for row in rows}
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""
    phase_evidence = json.loads(by_check.get("phase_locked_period_sampling", {}).get("evidence") or "{}")
    recommended = diagnostics.get("recommendedNextRun") or {}
    phase_correction = recommended.get("phaseCorrectionFromCurrentCheckpoint") or {}
    phase_locked = recommended.get("phaseLockedValidationAfterCorrection") or {}

    ok = (
        script_path.exists()
        and len(rows) == 9
        and md_path.exists()
        and diagnostics.get("setupReviewPass") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("primaryBlocker") == "phase_locked_period_sampling"
        and int(diagnostics.get("blockerCount") or 0) == 2
        and int(diagnostics.get("reviewCount") or 0) == 2
        and by_check.get("geometry_domain", {}).get("status") == "pass"
        and by_check.get("coefficient_reference", {}).get("status") == "pass"
        and by_check.get("dynamic_mesh_motion", {}).get("status") == "pass"
        and by_check.get("sector_periodic_interfaces", {}).get("status") == "pass"
        and by_check.get("rotor_stator_nonconformal_overlap", {}).get("status") == "review"
        and by_check.get("time_integration_for_final_metrics", {}).get("status") == "review"
        and by_check.get("phase_locked_period_sampling", {}).get("status") == "fail"
        and by_check.get("periodicity_gate", {}).get("status") == "fail"
        and 120.9 < float(phase_evidence.get("current160StepRotationDeg") or 0.0) < 121.0
        and 0.94 < float(phase_evidence.get("sectorPhaseErrorDegPer160Steps") or 0.0) < 0.95
        and 0.00099218 < float(phase_evidence.get("exactDtFor160StepsS") or 0.0) < 0.00099220
        and int(phase_correction.get("timeStepCount") or 0) == 155
        and 479.9 < float(phase_correction.get("expectedEndpointRotationDeg") or 0.0) < 480.1
        and int(phase_locked.get("timeStepCountPerSector") or 0) == 160
        and 0.00099218 < float(phase_locked.get("timeStepSizeS") or 0.0) < 0.00099220
        and "phase-locked sampling" in str(diagnostics.get("conclusion") or "")
        and "DOE/RSO remains blocked" in markdown
    )
    add_check(
        checks,
        "sliding_mesh_setup_review",
        ok,
        "The setup review preserves the phase-lock blocker and recommended correction before any more DOE/RSO work.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "diagnostics": diagnostics,
            "phaseEvidence": phase_evidence,
        },
    )


def test_sliding_mesh_phase_locked_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.md"
    png_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.png"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-phase-locked-audit.py"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    json_rows = report.get("rows") or []
    by_case = {row.get("case"): row for row in rows}
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""
    locked_600 = by_case.get("phase_locked_600deg") or {}
    locked_720 = by_case.get("phase_locked_720deg") or {}
    locked_840 = by_case.get("phase_locked_840deg") or {}

    ok = (
        script_path.exists()
        and len(rows) == len(json_rows) == 4
        and by_case.get("phase_correction_480deg") is not None
        and locked_600
        and locked_720
        and locked_840
        and md_path.exists()
        and png_path.exists()
        and png_path.stat().st_size > 10_000
        and report.get("plotStatus") == "created"
        and diagnostics.get("phaseLockedAuditPass") is True
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("meanKQNearlyPeriodicAt5Pct") is False
        and diagnostics.get("endpointKQNearlyPeriodicAt5Pct") is False
        and diagnostics.get("wallLobeBelowGateLatest") is False
        and 599.9 < as_float(locked_600.get("endpointRotationDeg")) < 600.1
        and 719.9 < as_float(locked_720.get("endpointRotationDeg")) < 720.1
        and 839.9 < as_float(locked_840.get("endpointRotationDeg")) < 840.1
        and 0.079 < as_float(locked_600.get("endpointAbsKQ")) < 0.082
        and 0.066 < as_float(locked_720.get("endpointAbsKQ")) < 0.069
        and 0.085 < as_float(locked_840.get("endpointAbsKQ")) < 0.088
        and 0.075 < as_float(locked_600.get("periodMeanAbsKQ")) < 0.078
        and 0.072 < as_float(locked_720.get("periodMeanAbsKQ")) < 0.075
        and 0.078 < as_float(locked_840.get("periodMeanAbsKQ")) < 0.081
        and 1.35 < as_float(locked_600.get("wallLobeVsOpenProp50To90")) < 1.42
        and 1.08 < as_float(locked_720.get("wallLobeVsOpenProp50To90")) < 1.15
        and 1.45 < as_float(locked_840.get("wallLobeVsOpenProp50To90")) < 1.52
        and 25.0 < as_float(diagnostics.get("phaseLockedEndpointAbsKQDeltaPct")) < 30.0
        and 7.0 < as_float(diagnostics.get("phaseLockedMeanAbsKQDeltaPct")) < 10.0
        and 6.0 < as_float(diagnostics.get("phaseLockedEndpointAbsKQDeltaPctLatestVsFirstLocked")) < 9.0
        and 3.0 < as_float(diagnostics.get("phaseLockedMeanAbsKQDeltaPctLatestVsFirstLocked")) < 6.0
        and "high-low-high oscillation" in str(diagnostics.get("recommendation") or "")
        and "numerics/setup sensitivity" in str(diagnostics.get("recommendation") or "")
        and "OpenProp OP0057 Phase-Locked Sliding-Mesh Audit" in markdown
    )
    add_check(
        checks,
        "sliding_mesh_phase_locked_audit",
        ok,
        "The phase-locked sliding-mesh validation improves mean KQ agreement but still blocks DOE/RSO on endpoint periodicity.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "pngPath": str(png_path),
            "diagnostics": diagnostics,
            "phaseLocked600": locked_600,
            "phaseLocked720": locked_720,
            "phaseLocked840": locked_840,
        },
    )


def test_sliding_mesh_hiiter10_sensitivity(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.md"
    png_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_HIITER10_SENSITIVITY_20260526.png"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-hiiter-sensitivity-audit.py"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    json_rows = report.get("rows") or []
    by_case = {row.get("case"): row for row in rows}
    baseline = by_case.get("phase_locked_840deg_5iter") or {}
    hiiter = by_case.get("hiiter10_960deg") or {}
    hiiter_1080 = by_case.get("hiiter10_1080deg") or {}
    hiiter_1200 = by_case.get("hiiter10_1200deg") or {}
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    ok = (
        script_path.exists()
        and len(rows) == len(json_rows) == 4
        and baseline
        and hiiter
        and hiiter_1080
        and hiiter_1200
        and md_path.exists()
        and png_path.exists()
        and png_path.stat().st_size > 10_000
        and report.get("plotStatus") == "created"
        and diagnostics.get("hiiterSensitivityAuditPass") is True
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("hiiterWallLobeBelowGate") is False
        and diagnostics.get("hiiter1080WallLobeBelowGate") is True
        and diagnostics.get("hiiter1080AdjacentPeriodDriftBelowGate") is False
        and diagnostics.get("hiiter1200WallLobeBelowGate") is False
        and diagnostics.get("hiiter1200AdjacentPeriodDriftBelowGate") is False
        and int(float(baseline.get("maxIterPerStep") or 0)) == 5
        and int(float(hiiter.get("maxIterPerStep") or 0)) == 10
        and int(float(hiiter_1080.get("maxIterPerStep") or 0)) == 10
        and int(float(hiiter_1200.get("maxIterPerStep") or 0)) == 10
        and 839.9 < as_float(baseline.get("endpointRotationDeg")) < 840.1
        and 959.9 < as_float(hiiter.get("endpointRotationDeg")) < 960.1
        and 1079.9 < as_float(hiiter_1080.get("endpointRotationDeg")) < 1080.1
        and 1199.9 < as_float(hiiter_1200.get("endpointRotationDeg")) < 1200.1
        and 0.085 < as_float(baseline.get("endpointAbsKQ")) < 0.088
        and 0.078 < as_float(hiiter.get("endpointAbsKQ")) < 0.081
        and 0.074 < as_float(hiiter_1080.get("endpointAbsKQ")) < 0.077
        and 0.097 < as_float(hiiter_1200.get("endpointAbsKQ")) < 0.100
        and 0.078 < as_float(baseline.get("periodMeanAbsKQ")) < 0.081
        and 0.074 < as_float(hiiter.get("periodMeanAbsKQ")) < 0.077
        and 0.077 < as_float(hiiter_1080.get("periodMeanAbsKQ")) < 0.080
        and 0.087 < as_float(hiiter_1200.get("periodMeanAbsKQ")) < 0.089
        and 1.45 < as_float(baseline.get("wallLobeVsOpenProp50To90")) < 1.52
        and 1.29 < as_float(hiiter.get("wallLobeVsOpenProp50To90")) < 1.35
        and 1.22 < as_float(hiiter_1080.get("wallLobeVsOpenProp50To90")) < 1.26
        and 1.70 < as_float(hiiter_1200.get("wallLobeVsOpenProp50To90")) < 1.76
        and -9.5 < as_float(diagnostics.get("hiiterEndpointAbsKQDeltaPctVs840_5iter")) < -6.5
        and -7.0 < as_float(diagnostics.get("hiiterPeriodMeanAbsKQDeltaPctVs840_5iter")) < -4.0
        and -12.5 < as_float(diagnostics.get("hiiterWallLobeDeltaPctVs840_5iter")) < -8.5
        and as_float(diagnostics.get("hiiterMassImbalanceDeltaPctVs840_5iter")) < -95.0
        and as_float(diagnostics.get("hiiterEndpointMassImbalancePct")) < 0.00001
        and -6.5 < as_float(diagnostics.get("hiiter1080EndpointAbsKQDeltaPctVs960_10iter")) < -4.5
        and 3.5 < as_float(diagnostics.get("hiiter1080PeriodMeanAbsKQDeltaPctVs960_10iter")) < 5.5
        and -7.0 < as_float(diagnostics.get("hiiter1080WallLobeDeltaPctVs960_10iter")) < -4.5
        and as_float(diagnostics.get("hiiter1080MassImbalancePct")) < 0.0002
        and 29.0 < as_float(diagnostics.get("hiiter1200EndpointAbsKQDeltaPctVs1080_10iter")) < 32.0
        and 11.0 < as_float(diagnostics.get("hiiter1200PeriodMeanAbsKQDeltaPctVs1080_10iter")) < 13.0
        and 37.0 < as_float(diagnostics.get("hiiter1200WallLobeDeltaPctVs1080_10iter")) < 41.0
        and as_float(diagnostics.get("hiiter1200MassImbalancePct")) < 0.00002
        and "current first-order 10-iteration transient" in str(diagnostics.get("recommendation") or "")
        and "timestep/order sensitivity from the 1080-degree checkpoint" in str(diagnostics.get("recommendation") or "")
        and "High-Iteration Sensitivity" in markdown
    )
    add_check(
        checks,
        "sliding_mesh_hiiter10_sensitivity",
        ok,
        "The 10-inner-iteration sensitivity lowers the 840-degree high point but still blocks DOE/RSO until same-numerics periodicity is checked.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "pngPath": str(png_path),
            "diagnostics": diagnostics,
            "baseline": baseline,
            "hiiter": hiiter,
            "hiiter1080": hiiter_1080,
            "hiiter1200": hiiter_1200,
        },
    )


def test_sliding_mesh_timestep_sensitivity(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.md"
    png_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.png"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-timestep-sensitivity-audit.py"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    json_rows = report.get("rows") or []
    by_case = {row.get("case"): row for row in rows}
    base = by_case.get("hiiter10_1080deg_base") or {}
    full_dt = by_case.get("hiiter10_1200deg_full_dt") or {}
    half_dt = by_case.get("hiiter10_1200deg_half_dt") or {}
    second_order = by_case.get("hiiter10_1200deg_half_dt_second_order") or {}
    second_order_1320 = by_case.get("hiiter10_1320deg_half_dt_second_order") or {}
    second_order_1440 = by_case.get("hiiter10_1440deg_half_dt_second_order") or {}
    second_order_1560 = by_case.get("hiiter10_1560deg_half_dt_second_order") or {}
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    ok = (
        script_path.exists()
        and len(rows) == len(json_rows) == 7
        and base
        and full_dt
        and half_dt
        and second_order
        and second_order_1320
        and second_order_1440
        and second_order_1560
        and md_path.exists()
        and png_path.exists()
        and png_path.stat().st_size > 10_000
        and report.get("plotStatus") == "created"
        and diagnostics.get("timestepSensitivityAuditPass") is True
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("halfDtImprovesKQVsFullDt1200") is True
        and diagnostics.get("halfDtImprovesWallLobeVsFullDt1200") is True
        and diagnostics.get("halfDtWallLobeBelowGate") is False
        and diagnostics.get("secondOrderImprovesKQVsHalfDt1200") is True
        and diagnostics.get("secondOrderImprovesWallLobeVsHalfDt1200") is True
        and diagnostics.get("secondOrderWallLobeBelowGate") is False
        and diagnostics.get("secondOrder1320WallLobeBelowGate") is True
        and diagnostics.get("secondOrder1320EndpointNearlyPeriodicVsSecondOrder1200At5Pct") is False
        and diagnostics.get("secondOrder1320PeriodMeanNearlyPeriodicVsSecondOrder1200At5Pct") is False
        and diagnostics.get("secondOrder1440WallLobeBelowGate") is False
        and diagnostics.get("secondOrder1440EndpointNearlyPeriodicVsSecondOrder1200At5Pct") is False
        and diagnostics.get("secondOrder1440PeriodMeanNearlyPeriodicVsSecondOrder1200At5Pct") is False
        and diagnostics.get("secondOrder1560WallLobeBelowGate") is False
        and diagnostics.get("secondOrder1560EndpointNearlyPeriodicVsSecondOrder1200At5Pct") is True
        and diagnostics.get("secondOrder1560PeriodMeanNearlyPeriodicVsSecondOrder1200At5Pct") is False
        and base.get("transientScheme") == "first-order"
        and full_dt.get("transientScheme") == "first-order"
        and half_dt.get("transientScheme") == "first-order"
        and second_order.get("transientScheme") == "second-order"
        and second_order_1320.get("transientScheme") == "second-order"
        and second_order_1440.get("transientScheme") == "second-order"
        and second_order_1560.get("transientScheme") == "second-order"
        and 0.00099 < as_float(full_dt.get("timeStepSizeS")) < 0.000995
        and 0.00049 < as_float(half_dt.get("timeStepSizeS")) < 0.00050
        and 0.00049 < as_float(second_order.get("timeStepSizeS")) < 0.00050
        and 0.00049 < as_float(second_order_1320.get("timeStepSizeS")) < 0.00050
        and 0.00049 < as_float(second_order_1440.get("timeStepSizeS")) < 0.00050
        and 0.00049 < as_float(second_order_1560.get("timeStepSizeS")) < 0.00050
        and int(float(full_dt.get("timeStepCount") or 0)) == 160
        and int(float(half_dt.get("timeStepCount") or 0)) == 320
        and int(float(second_order.get("timeStepCount") or 0)) == 320
        and int(float(second_order_1320.get("timeStepCount") or 0)) == 320
        and int(float(second_order_1440.get("timeStepCount") or 0)) == 320
        and int(float(second_order_1560.get("timeStepCount") or 0)) == 320
        and 1079.9 < as_float(base.get("endpointRotationDeg")) < 1080.1
        and 1199.9 < as_float(full_dt.get("endpointRotationDeg")) < 1200.1
        and 1199.9 < as_float(half_dt.get("endpointRotationDeg")) < 1200.1
        and 1199.9 < as_float(second_order.get("endpointRotationDeg")) < 1200.1
        and 1319.9 < as_float(second_order_1320.get("endpointRotationDeg")) < 1320.1
        and 1439.9 < as_float(second_order_1440.get("endpointRotationDeg")) < 1440.1
        and 1559.9 < as_float(second_order_1560.get("endpointRotationDeg")) < 1560.1
        and 0.074 < as_float(base.get("endpointAbsKQ")) < 0.077
        and 0.097 < as_float(full_dt.get("endpointAbsKQ")) < 0.100
        and 0.091 < as_float(half_dt.get("endpointAbsKQ")) < 0.094
        and 0.088 < as_float(second_order.get("endpointAbsKQ")) < 0.091
        and 0.083 < as_float(second_order.get("periodMeanAbsKQ")) < 0.086
        and 0.063 < as_float(second_order_1320.get("endpointAbsKQ")) < 0.066
        and 0.071 < as_float(second_order_1320.get("periodMeanAbsKQ")) < 0.073
        and 0.083 < as_float(second_order_1440.get("endpointAbsKQ")) < 0.086
        and 0.074 < as_float(second_order_1440.get("periodMeanAbsKQ")) < 0.077
        and 0.091 < as_float(second_order_1560.get("endpointAbsKQ")) < 0.094
        and 0.088 < as_float(second_order_1560.get("periodMeanAbsKQ")) < 0.091
        and 1.22 < as_float(base.get("wallLobeVsOpenProp50To90")) < 1.26
        and 1.70 < as_float(full_dt.get("wallLobeVsOpenProp50To90")) < 1.76
        and 1.60 < as_float(half_dt.get("wallLobeVsOpenProp50To90")) < 1.65
        and 1.56 < as_float(second_order.get("wallLobeVsOpenProp50To90")) < 1.60
        and 1.00 < as_float(second_order_1320.get("wallLobeVsOpenProp50To90")) < 1.04
        and 1.38 < as_float(second_order_1440.get("wallLobeVsOpenProp50To90")) < 1.43
        and 1.59 < as_float(second_order_1560.get("wallLobeVsOpenProp50To90")) < 1.63
        and -7.0 < as_float(diagnostics.get("halfDtEndpointAbsKQDeltaPctVsFullDt1200")) < -4.5
        and -4.0 < as_float(diagnostics.get("halfDtPeriodMeanAbsKQDeltaPctVsFullDt1200")) < -1.5
        and -7.0 < as_float(diagnostics.get("halfDtWallLobeDeltaPctVsFullDt1200")) < -4.5
        and 20.0 < as_float(diagnostics.get("halfDtEndpointAbsKQDeltaPctVs1080Base")) < 25.0
        and 28.0 < as_float(diagnostics.get("halfDtWallLobeDeltaPctVs1080Base")) < 33.0
        and -3.5 < as_float(diagnostics.get("secondOrderEndpointAbsKQDeltaPctVsHalfDt1200")) < -2.0
        and -2.0 < as_float(diagnostics.get("secondOrderPeriodMeanAbsKQDeltaPctVsHalfDt1200")) < -0.5
        and -4.0 < as_float(diagnostics.get("secondOrderWallLobeDeltaPctVsHalfDt1200")) < -2.0
        and 17.0 < as_float(diagnostics.get("secondOrderEndpointAbsKQDeltaPctVs1080Base")) < 22.0
        and 24.0 < as_float(diagnostics.get("secondOrderWallLobeDeltaPctVs1080Base")) < 29.0
        and -31.0 < as_float(diagnostics.get("secondOrder1320EndpointAbsKQDeltaPctVsSecondOrder1200")) < -26.0
        and -17.0 < as_float(diagnostics.get("secondOrder1320PeriodMeanAbsKQDeltaPctVsSecondOrder1200")) < -12.0
        and -38.0 < as_float(diagnostics.get("secondOrder1320WallLobeDeltaPctVsSecondOrder1200")) < -32.0
        and -17.0 < as_float(diagnostics.get("secondOrder1320EndpointAbsKQDeltaPctVs1080Base")) < -11.0
        and -21.0 < as_float(diagnostics.get("secondOrder1320WallLobeDeltaPctVs1080Base")) < -15.0
        and 29.0 < as_float(diagnostics.get("secondOrder1440EndpointAbsKQDeltaPctVsSecondOrder1320")) < 34.0
        and 2.5 < as_float(diagnostics.get("secondOrder1440PeriodMeanAbsKQDeltaPctVsSecondOrder1320")) < 5.5
        and 35.0 < as_float(diagnostics.get("secondOrder1440WallLobeDeltaPctVsSecondOrder1320")) < 40.0
        and -7.0 < as_float(diagnostics.get("secondOrder1440EndpointAbsKQDeltaPctVsSecondOrder1200")) < -4.0
        and -13.0 < as_float(diagnostics.get("secondOrder1440PeriodMeanAbsKQDeltaPctVsSecondOrder1200")) < -9.0
        and -13.0 < as_float(diagnostics.get("secondOrder1440WallLobeDeltaPctVsSecondOrder1200")) < -8.0
        and 7.0 < as_float(diagnostics.get("secondOrder1560EndpointAbsKQDeltaPctVsSecondOrder1440")) < 10.5
        and 17.0 < as_float(diagnostics.get("secondOrder1560PeriodMeanAbsKQDeltaPctVsSecondOrder1440")) < 21.0
        and 12.0 < as_float(diagnostics.get("secondOrder1560WallLobeDeltaPctVsSecondOrder1440")) < 17.0
        and 1.0 < as_float(diagnostics.get("secondOrder1560EndpointAbsKQDeltaPctVsSecondOrder1200")) < 4.5
        and 4.5 < as_float(diagnostics.get("secondOrder1560PeriodMeanAbsKQDeltaPctVsSecondOrder1200")) < 6.5
        and 0.5 < as_float(diagnostics.get("secondOrder1560WallLobeDeltaPctVsSecondOrder1200")) < 4.0
        and "setup/physics review" in str(
            diagnostics.get("recommendation") or ""
        )
        and "Sliding-Mesh Timestep Sensitivity" in markdown
        and "Second-Order Delta" in markdown
        and "Second-Order 1320 Delta" in markdown
        and "Second-Order 1440 Delta" in markdown
        and "Second-Order 1560 Delta" in markdown
    )
    add_check(
        checks,
        "sliding_mesh_timestep_sensitivity",
        ok,
        "Half timestep and supported second-order transient numerics improve the rejected 1200-degree point but remain above the wall-lobe gate.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "pngPath": str(png_path),
            "diagnostics": diagnostics,
            "base": base,
            "fullDt": full_dt,
            "halfDt": half_dt,
            "secondOrder": second_order,
            "secondOrder1320": second_order_1320,
            "secondOrder1440": second_order_1440,
            "secondOrder1560": second_order_1560,
        },
    )


def test_sliding_mesh_oscillation_review(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_OSCILLATION_REVIEW_20260527.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_OSCILLATION_REVIEW_20260527.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_SLIDING_MESH_OSCILLATION_REVIEW_20260527.md"
    script_path = repo_root / "tools" / "build-openprop-sliding-mesh-oscillation-review.py"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    json_rows = report.get("rows") or []
    by_check = {row.get("check"): row for row in rows}
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""
    wall_evidence = json.loads(by_check.get("wall_lobe_repeatability", {}).get("evidence") or "{}")
    interface_evidence = json.loads(by_check.get("rotor_stator_interface_overlap", {}).get("evidence") or "{}")
    interface_metrics = interface_evidence.get("latestInterfaceMetrics") or {}
    next_probe = diagnostics.get("recommendedNextProbe") or {}

    ok = (
        script_path.exists()
        and len(rows) == len(json_rows) == 8
        and md_path.exists()
        and diagnostics.get("oscillationReviewPass") is True
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("primaryRootCauseCandidate") == "rotor_stator_interface_overlap"
        and int(diagnostics.get("blockerCount") or 0) == 3
        and int(diagnostics.get("reviewCount") or 0) == 2
        and diagnostics.get("phaseErrorIsCurrentRootCause") is False
        and diagnostics.get("grossMassConservationIsCurrentRootCause") is False
        and diagnostics.get("blindSectorExtensionRecommended") is False
        and diagnostics.get("interfaceProbeRecommended") is True
        and diagnostics.get("full360OrNativeBladeEditorFallbackRecommendedIfInterfaceFails") is True
        and by_check.get("industry_standard_gate", {}).get("status") == "fail"
        and by_check.get("phase_sampling", {}).get("status") == "pass"
        and by_check.get("time_order_sensitivity", {}).get("status") == "review"
        and by_check.get("mass_conservation", {}).get("status") == "pass"
        and by_check.get("wall_lobe_repeatability", {}).get("status") == "fail"
        and by_check.get("rotor_stator_interface_overlap", {}).get("status") == "fail"
        and by_check.get("domain_and_coefficients", {}).get("status") == "pass"
        and by_check.get("mesh_resolution_for_final_vv", {}).get("status") == "review"
        and len(wall_evidence.get("wallLobeValues1200To1560") or []) == 4
        and 1.56 < float((wall_evidence.get("wallLobeValues1200To1560") or [0.0])[0]) < 1.60
        and 1.00 < float((wall_evidence.get("wallLobeValues1200To1560") or [0.0, 0.0])[1]) < 1.04
        and 1.38 < float((wall_evidence.get("wallLobeValues1200To1560") or [0.0, 0.0, 0.0])[2]) < 1.43
        and 1.59 < float((wall_evidence.get("wallLobeValues1200To1560") or [0.0, 0.0, 0.0, 0.0])[3]) < 1.63
        and float(wall_evidence.get("endpointKQRangePct") or 0.0) > 35.0
        and float(wall_evidence.get("wallLobeRangePct") or 0.0) > 50.0
        and int(interface_metrics.get("rotorStatorInterfaceCount") or 0) == 3
        and int(interface_metrics.get("nonMatchingRotorStatorInterfaceCount") or 0) == 3
        and int(interface_metrics.get("sectorPeriodicInterfaceCount") or 0) == 2
        and int(interface_metrics.get("matchingSectorPeriodicInterfaceCount") or 0) == 2
        and interface_metrics.get("interfaceSelectionMode") == "stationary_area_match"
        and len(next_probe.get("targetZones") or []) == 3
        and next_probe.get("runType") == "no_iterate_interface_overlap_probe"
        and "non-overlap" in " ".join(next_probe.get("measure") or [])
        and "Stop blind sector extensions" in str(diagnostics.get("conclusion") or "")
        and "Sliding-Mesh Oscillation Review" in markdown
        and "Industry-Standard Check" in markdown
        and "no-iterate interface-overlap diagnostic" in markdown
    )
    add_check(
        checks,
        "sliding_mesh_oscillation_review",
        ok,
        "The oscillation review blocks DOE/RSO and identifies rotor/stator interface overlap as the next diagnostic target.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "diagnostics": diagnostics,
            "wallEvidence": wall_evidence,
            "interfaceEvidence": interface_evidence,
        },
    )


def test_openprop_interface_overlap_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_INTERFACE_OVERLAP_AUDIT_20260527.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_INTERFACE_OVERLAP_AUDIT_20260527.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_INTERFACE_OVERLAP_AUDIT_20260527.md"
    probe_dir = repo_root / "pyfluent_mrf_runs" / "openprop_interface_overlap_probe_op0057_second_order_1560_20260526_1720"
    summary_path = probe_dir / "openprop_interface_overlap_probe_summary.json"
    pair_path = probe_dir / "openprop_interface_overlap_probe_pair_rows.csv"
    surface_path = probe_dir / "openprop_interface_overlap_probe_surface_rows.csv"
    angular_path = probe_dir / "openprop_interface_overlap_probe_angular_rows.csv"
    script_path = repo_root / "tools" / "build-openprop-interface-overlap-audit.py"
    runner_path = repo_root / "tools" / "run-openprop-interface-overlap-probe.py"
    wrapper_path = repo_root / "tools" / "invoke-openprop-interface-overlap-probe.ps1"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    json_rows = report.get("rows") or []
    by_check = {row.get("check"): row for row in rows}
    summary = load_json(summary_path)
    pair_rows = load_csv(pair_path)
    surface_rows = load_csv(surface_path)
    angular_rows = load_csv(angular_path)
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""
    non_overlap = [row for row in surface_rows if str(row.get("isNonOverlap")).lower() == "true"]
    pressure_jumps = [as_float(row.get("absPressureJumpPa")) for row in pair_rows]
    pressure_jumps = [value for value in pressure_jumps if value is not None]
    non_overlap_pcts = [as_float(row.get("totalNonOverlapPctVsAverageInterfaceArea")) for row in pair_rows]
    non_overlap_pcts = [value for value in non_overlap_pcts if value is not None]

    ok = (
        script_path.exists()
        and runner_path.exists()
        and wrapper_path.exists()
        and len(rows) == len(json_rows) == 7
        and len(pair_rows) == 3
        and len(surface_rows) == 16
        and len(angular_rows) >= 40
        and len(non_overlap) == 6
        and summary.get("success") is True
        and (summary.get("diagnostics") or {}).get("solverIterationsRun") == 0
        and (summary.get("diagnostics") or {}).get("rotorStatorPairsWithNonOverlap") == 3
        and (summary.get("diagnostics") or {}).get("nonOverlapSurfaceCount") == 6
        and diagnostics.get("interfaceOverlapAuditPass") is True
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("periodicityAcceptedForDoeRso") is False
        and diagnostics.get("interfaceArtifactLikely") is True
        and diagnostics.get("directNonOverlapPressureMeasured") is False
        and diagnostics.get("rotorStatorPairsWithNonOverlap") == 3
        and 3000.0 < as_float(diagnostics.get("maxAbsPressureJumpPa")) < 3100.0
        and 2900.0 < as_float(diagnostics.get("wallLobeHighestPressureDeltaPa")) < 2940.0
        and 1.02 < as_float(diagnostics.get("maxPressureJumpOverWallLobeDelta")) < 1.06
        and diagnostics.get("wallLobeBinOverlapsRotatingInterface50To90R") is True
        and by_check.get("probe_execution", {}).get("status") == "pass"
        and by_check.get("rotor_stator_nonoverlap", {}).get("status") == "fail"
        and by_check.get("nonoverlap_field_availability", {}).get("status") == "review"
        and by_check.get("interface_pressure_jump", {}).get("status") == "fail"
        and by_check.get("wall_lobe_alignment", {}).get("status") == "fail"
        and by_check.get("sector_periodic_interfaces", {}).get("status") == "pass"
        and by_check.get("next_cfd_action", {}).get("status") == "fail"
        and max(pressure_jumps) > 3000.0
        and min(non_overlap_pcts) > 199.0
        and max(non_overlap_pcts) < 201.0
        and "Stop transient sector extensions" in str(diagnostics.get("decision") or "")
        and "Interface-Overlap Audit" in markdown
        and "full 360-degree sliding mesh" in markdown
    )
    add_check(
        checks,
        "openprop_interface_overlap_audit",
        ok,
        "The no-iterate interface-overlap probe confirms full-area rotor/stator non-overlap and blocks further transient sectors on this mesh.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "probeDir": str(probe_dir),
            "diagnostics": diagnostics,
            "probeDiagnostics": summary.get("diagnostics") or {},
        },
    )


def test_openprop_full360_mesh_gate_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_MESH_GATE_AUDIT_20260527.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_MESH_GATE_AUDIT_20260527.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_MESH_GATE_AUDIT_20260527.md"
    script_path = repo_root / "tools" / "build-openprop-full360-mesh-gate-audit.py"
    geometry_summary = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_full360_tegap100_rootoverlap200_fusedcut_fluidsonly_20260526_1736"
        / "op_0057_side_named_openwater_domain_summary.json"
    )
    mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1740"
    )
    failed_mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_full360_rootoverlap200_nonconf_allfluid_g30_v150_20260526_1738"
    )

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    metric = diagnostics.get("meshMetrics") or {}
    by_check = {row.get("check"): row for row in rows}
    geom = load_json(geometry_summary)
    mesh = load_json(mesh_dir / "openprop_pyfluent_step_summary.json")
    failed_mesh = load_json(failed_mesh_dir / "openprop_pyfluent_step_summary.json")
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    ok = (
        script_path.exists()
        and len(rows) == len(report.get("rows") or []) == 6
        and geom.get("domainMode") == "full_prop_cutout"
        and geom.get("propCutShapeMode") == "fused"
        and (geom.get("rotatingFluid") or {}).get("solids") == 1
        and (geom.get("stationaryFluid") or {}).get("solids") == 1
        and mesh.get("success") is True
        and mesh.get("volumeMeshSuccess") is True
        and mesh.get("volumeMeshBytes", 0) > 90_000_000
        and failed_mesh.get("success") is False
        and diagnostics.get("full360MeshGateAuditPass") is True
        and diagnostics.get("full360ReadyForSolverSmoke") is True
        and diagnostics.get("full360ReadyForDoeRso") is False
        and diagnostics.get("recommendedNextStep") == "full360_mrf_solver_smoke"
        and metric.get("cellCount") == 620757
        and metric.get("cellZones") == 2
        and metric.get("processorCount") == 6
        and 0.06 <= as_float(metric.get("minOrthogonalQuality")) <= 0.08
        and 0.70 <= as_float(metric.get("maxSurfaceSkewness")) <= 0.80
        and metric.get("voids") == 2
        and by_check.get("void_branch_required", {}).get("status") == "pass"
        and by_check.get("full360_volume_mesh_gate", {}).get("status") == "pass"
        and by_check.get("mesh_quality_caution", {}).get("status") == "review"
        and by_check.get("industry_standard_gate", {}).get("status") == "pass"
        and "Full-360 Mesh Gate Audit" in markdown
        and "not yet DOE/RSO-ready" in markdown
    )
    add_check(
        checks,
        "openprop_full360_mesh_gate_audit",
        ok,
        "The full-360 STEP route passes the void-aware Fluent Meshing gate and is ready for a limited solver smoke, not DOE/RSO.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "geometrySummary": str(geometry_summary),
            "meshDir": str(mesh_dir),
            "failedMeshDir": str(failed_mesh_dir),
            "diagnostics": diagnostics,
        },
    )


def test_openprop_full360_mrf_smoke_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_MRF_SMOKE_AUDIT_20260527.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_MRF_SMOKE_AUDIT_20260527.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_MRF_SMOKE_AUDIT_20260527.md"
    monitor_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_MRF_SMOKE_MONITOR_20260527.csv"
    script_path = repo_root / "tools" / "build-openprop-full360-mrf-smoke-audit.py"
    initial_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_full360_presto_ibf_it25_chunk5_20260526_1752"
    )
    continuation_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_full360_presto_ibf_restart75_chunk25_20260526_1757"
    )

    rows = load_csv(csv_path)
    monitor_rows = load_csv(monitor_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    by_check = {row.get("check"): row for row in rows}
    initial = load_json(initial_dir / "openprop_pyfluent_mrf_summary.json")
    continuation = load_json(continuation_dir / "openprop_pyfluent_mrf_summary.json")
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    continuation_kq = as_float(diagnostics.get("continuationAbsKQ"))
    continuation_kq_ratio = as_float(diagnostics.get("continuationKQOverOpenProp"))
    ok = (
        script_path.exists()
        and len(rows) == len(report.get("rows") or []) == 8
        and len(monitor_rows) == 7
        and initial.get("success") is True
        and continuation.get("success") is True
        and (initial_dir / "op_0057_mrf_smoke.cas.h5").exists()
        and (initial_dir / "op_0057_mrf_smoke.dat.h5").exists()
        and (continuation_dir / "op_0057_mrf_smoke.cas.h5").exists()
        and (continuation_dir / "op_0057_mrf_smoke.dat.h5").exists()
        and diagnostics.get("full360MrfSmokeAuditPass") is True
        and diagnostics.get("executionPassed") is True
        and diagnostics.get("massBalancePassed") is True
        and diagnostics.get("continuationMassBalancePassed") is True
        and diagnostics.get("forceScaleAccepted") is False
        and diagnostics.get("monitorConvergenceAccepted") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("recommendedNextStep") == "full360_setup_variant_or_geometry_label_repair"
        and 0.60 <= continuation_kq <= 0.62
        and 10.0 <= continuation_kq_ratio <= 11.0
        and by_check.get("mrf_execution", {}).get("status") == "pass"
        and by_check.get("mrf_continuation_execution", {}).get("status") == "pass"
        and by_check.get("mass_conservation", {}).get("status") == "pass"
        and by_check.get("force_scale", {}).get("status") == "fail"
        and by_check.get("monitor_convergence", {}).get("status") == "fail"
        and by_check.get("industry_standard_gate", {}).get("status") == "fail"
        and "Full-360 MRF Smoke Audit" in markdown
        and "not converged enough for DOE/RSO" in markdown
    )
    add_check(
        checks,
        "openprop_full360_mrf_smoke_audit",
        ok,
        "The full-360 MRF smoke/restart executes with good mass balance but is deliberately blocked from DOE/RSO by force scale and convergence gates.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "monitorPath": str(monitor_path),
            "initialDir": str(initial_dir),
            "continuationDir": str(continuation_dir),
            "diagnostics": diagnostics,
        },
    )


def test_openprop_full360_setup_label_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_SETUP_LABEL_AUDIT_20260527.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_SETUP_LABEL_AUDIT_20260527.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_FULL360_SETUP_LABEL_AUDIT_20260527.md"
    script_path = repo_root / "tools" / "build-openprop-full360-setup-label-audit.py"

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    by_check = {row.get("check"): row for row in rows}
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    expected_thrust = as_float(diagnostics.get("expectedOpenPropThrustN"))
    expected_torque = as_float(diagnostics.get("expectedOpenPropTorqueNm"))
    max_non_overlap = as_float(diagnostics.get("maxInterfaceNonOverlapPct"))
    restart_kq_ratio = as_float(diagnostics.get("restartKQOverOpenProp"))
    ok = (
        script_path.exists()
        and len(rows) == len(report.get("rows") or []) == 8
        and diagnostics.get("full360SetupLabelAuditPass") is True
        and diagnostics.get("operatingPointPassed") is True
        and diagnostics.get("coefficientFormulaPassed") is True
        and diagnostics.get("interfaceOverlapPassed") is True
        and diagnostics.get("domainDimensionsPassedForSmoke") is True
        and diagnostics.get("mrfSetupPlausible") is True
        and diagnostics.get("geometryLabelRepairRequired") is True
        and diagnostics.get("forceScaleAccepted") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("recommendedNextStep") == "full360_label_preserving_geometry_mesh_gate"
        and diagnostics.get("propWallSelectionMode") == "rotating_domain_fallback"
        and diagnostics.get("propWallCount") == 1
        and 19.0 <= expected_thrust <= 21.0
        and 2.0 <= expected_torque <= 2.2
        and 10.0 <= restart_kq_ratio <= 11.0
        and max_non_overlap < 0.01
        and by_check.get("operating_point", {}).get("status") == "pass"
        and by_check.get("coefficient_formula", {}).get("status") == "pass"
        and by_check.get("interface_overlap", {}).get("status") == "pass"
        and by_check.get("wall_label_attribution", {}).get("status") == "fail"
        and by_check.get("force_scale_gate", {}).get("status") == "fail"
        and by_check.get("industry_standard_next_gate", {}).get("status") == "fail"
        and "label-preserving full-360 geometry" in markdown
        and "single `rotating_fluid-solid:20` wall" in markdown
    )
    add_check(
        checks,
        "openprop_full360_setup_label_audit",
        ok,
        "The full-360 setup/label audit rules out operating-point and coefficient-scale errors and gates the next run on label-preserving geometry.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "diagnostics": diagnostics,
        },
    )


def test_openprop_full360_label_preserving_mesh_gate_audit(repo_root, checks):
    csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_FULL360_LABEL_PRESERVING_MESH_GATE_AUDIT_20260527.csv"
    )
    json_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_FULL360_LABEL_PRESERVING_MESH_GATE_AUDIT_20260527.json"
    )
    md_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_FULL360_LABEL_PRESERVING_MESH_GATE_AUDIT_20260527.md"
    )
    script_path = repo_root / "tools" / "build-openprop-full360-label-preserving-mesh-gate-audit.py"
    fused_mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_full360_labelprops_rootoverlap200_nonconf_voidbranch_g30_v150_20260526_1908"
    )
    sequential_mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_full360_labelprops_rootoverlap200_seqcut_nonconf_voidbranch_g30_v150_20260526_1915"
    )

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    by_check = {row.get("check"): row for row in rows}
    fused_mesh = load_json(fused_mesh_dir / "openprop_pyfluent_step_summary.json")
    sequential_mesh = load_json(sequential_mesh_dir / "openprop_pyfluent_step_summary.json")
    fused_zones = (
        (((fused_mesh.get("taskEvidence") or {}).get("Generate the Surface Mesh") or {}).get("Arguments") or {}).get("OriginalZones")
        or []
    )
    sequential_zones = (
        (((sequential_mesh.get("taskEvidence") or {}).get("Generate the Surface Mesh") or {}).get("Arguments") or {}).get("OriginalZones")
        or []
    )
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    expected_zone_present = (
        "prop_solid_blade_01_side_split-solid" in fused_zones
        and "prop_solid_hub-solid" in fused_zones
        and "prop_solid_blade_01_side_split-solid" in sequential_zones
        and "prop_solid_hub-solid" in sequential_zones
    )
    ok = (
        script_path.exists()
        and len(rows) == len(report.get("rows") or []) == 8
        and report.get("status") == "fail"
        and diagnostics.get("full360LabelPreservingMeshGateAuditPass") is True
        and diagnostics.get("fluidOnlyReferenceMeshPassed") is True
        and diagnostics.get("solidLabelSurfacePreserved") is True
        and diagnostics.get("fusedVolumeMeshPassed") is False
        and diagnostics.get("sequentialVolumeMeshPassed") is False
        and diagnostics.get("cutOrderIsRootCause") is False
        and diagnostics.get("overlappingSolidVolumeLabelStrategyRejected") is True
        and diagnostics.get("readyForMrfSmoke") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("recommendedNextStep")
        == "full360_named_wall_partition_or_native_ansys_geometry"
        and (diagnostics.get("failureSignature") or {}).get("duplicateOrIntersection") is True
        and (diagnostics.get("failureSignature") or {}).get("rotatingFluidFailedToGetCells") is True
        and (diagnostics.get("failureSignature") or {}).get("sigsegv") is True
        and fused_mesh.get("importSuccess") is True
        and fused_mesh.get("surfaceMeshSuccess") is True
        and fused_mesh.get("volumeMeshSuccess") is False
        and "volume_mesh_execute" in (fused_mesh.get("errors") or [])
        and sequential_mesh.get("importSuccess") is True
        and sequential_mesh.get("surfaceMeshSuccess") is True
        and sequential_mesh.get("volumeMeshSuccess") is False
        and "volume_mesh_execute" in (sequential_mesh.get("errors") or [])
        and expected_zone_present
        and by_check.get("fluid_only_reference_mesh", {}).get("status") == "pass"
        and by_check.get("fused_label_surface_labels", {}).get("status") == "pass"
        and by_check.get("fused_label_volume_mesh", {}).get("status") == "fail"
        and by_check.get("sequential_label_surface_labels", {}).get("status") == "pass"
        and by_check.get("sequential_label_volume_mesh", {}).get("status") == "fail"
        and by_check.get("industry_standard_gate", {}).get("status") == "fail"
        and "solid-label bodies" in markdown
        and "named wall partitions" in markdown
    )
    add_check(
        checks,
        "openprop_full360_label_preserving_mesh_gate_audit",
        ok,
        "The full-360 label-preserving prop-solid branches preserve names to surface mesh, but both are rejected before solve because the volume mesh fails.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "fusedMeshDir": str(fused_mesh_dir),
            "sequentialMeshDir": str(sequential_mesh_dir),
            "diagnostics": diagnostics,
        },
    )


def test_openprop_native_named_selection_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_NATIVE_NAMED_SELECTION_AUDIT_20260527.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_NATIVE_NAMED_SELECTION_AUDIT_20260527.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_NATIVE_NAMED_SELECTION_AUDIT_20260527.md"
    script_path = repo_root / "tools" / "build-openprop-native-named-selection-audit.py"
    pyansys_status_path = (
        repo_root
        / "workbench_runs"
        / "pyansys_geometry_probe"
        / "named_selection_full360_dsco_20260526_1940"
        / "named_selection_probe_status.json"
    )
    fluent_summary_path = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_full360_namedselection_dsco_surfaceonly_g30_20260526_1942"
        / "openprop_pyfluent_step_summary.json"
    )

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    by_gate = {row.get("gate"): row for row in rows}
    pyansys_status = load_json(pyansys_status_path)
    fluent_summary = load_json(fluent_summary_path)
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""
    created_counts = diagnostics.get("targetNamedSelectionCountsCreated") or {}
    dsco_counts = diagnostics.get("targetNamedSelectionCountsReopenedDsco") or {}
    step_counts = diagnostics.get("targetNamedSelectionCountsReopenedStep") or {}

    ok = (
        script_path.exists()
        and len(rows) == len(report.get("rows") or []) == 5
        and diagnostics.get("nativeNamedSelectionAuditPass") is True
        and diagnostics.get("pyansysNamedSelectionsCreated") is True
        and diagnostics.get("dscoPreservesNamedSelections") is True
        and diagnostics.get("stepPreservesNamedSelections") is False
        and diagnostics.get("fluentDirectDscoImportPassed") is False
        and diagnostics.get("directDscoToFluentRejected") is True
        and diagnostics.get("readyForMrfSmoke") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("recommendedNextStep") == "workbench_spaceclaim_named_selection_transfer_probe"
        and created_counts.get("prop_wall_all") == 429
        and dsco_counts.get("prop_blade_01_wall") == 118
        and dsco_counts.get("prop_blade_02_wall") == 115
        and dsco_counts.get("prop_blade_03_wall") == 116
        and all(step_counts.get(name, 0) == 0 for name in ("inlet", "outlet", "prop_wall_all"))
        and by_gate.get("native_dsco_reopen", {}).get("status") == "PASS"
        and by_gate.get("step_reopen", {}).get("status") == "FAIL"
        and by_gate.get("fluent_direct_dsco_import", {}).get("status") == "FAIL"
        and pyansys_status.get("namedSelectionProbePass") is True
        and any(str(item.get("path", "")).lower().endswith(".dsco") for item in pyansys_status.get("reopen") or [])
        and fluent_summary.get("importSuccess") is False
        and "import_geometry_execute" in (fluent_summary.get("errors") or [])
        and "Workbench/SpaceClaim named-selection transfer probe" in markdown
        and "STEP alone is not sufficient" in markdown
    )
    add_check(
        checks,
        "openprop_native_named_selection_audit",
        ok,
        "The native PyAnsys/Discovery named-selection branch preserves DSCO face selections but rejects direct DSCO-to-Fluent and STEP-only handoff.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "pyansysStatusPath": str(pyansys_status_path),
            "fluentSummaryPath": str(fluent_summary_path),
            "diagnostics": diagnostics,
        },
    )


def test_openprop_workbench_mesh_transfer_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_WORKBENCH_MESH_TRANSFER_AUDIT_20260527.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_WORKBENCH_MESH_TRANSFER_AUDIT_20260527.json"
    md_path = repo_root / "plans" / "OPENPROP_OP0057_WORKBENCH_MESH_TRANSFER_AUDIT_20260527.md"
    script_path = repo_root / "tools" / "build-openprop-workbench-mesh-transfer-audit.py"
    invoke_path = repo_root / "tools" / "invoke-openprop-workbench-mesh-transfer-probe.ps1"
    geometry_summary_path = (
        repo_root
        / "workbench_runs"
        / "openprop_wb_geometry_namedselection_dsco_20260526_1954"
        / "openprop_step_geometry_summary.json"
    )
    savepart_summary_path = (
        repo_root
        / "workbench_runs"
        / "openprop_wb_mesh_transfer_dsco_savepart_20260526_2032"
        / "openprop_wb_mesh_transfer_summary.json"
    )

    rows = load_csv(csv_path)
    report = load_json(json_path)
    diagnostics = report.get("diagnostics") or {}
    by_gate = {row.get("gate"): row for row in rows}
    geometry_summary = load_json(geometry_summary_path)
    savepart_summary = load_json(savepart_summary_path)
    markdown = md_path.read_text(encoding="ascii") if md_path.exists() else ""

    ok = (
        script_path.exists()
        and invoke_path.exists()
        and len(rows) == len(report.get("rows") or []) == 6
        and diagnostics.get("workbenchMeshTransferAuditPass") is True
        and diagnostics.get("nativeNamedSelectionAuditPassed") is True
        and diagnostics.get("workbenchGeometryDscoImportPassed") is True
        and diagnostics.get("geometryImportNamedSelectionsEnabled") is True
        and diagnostics.get("meshFluidFlowSystemCreated") is True
        and diagnostics.get("meshComponentPresent") is True
        and diagnostics.get("meshUpdatePassed") is False
        and diagnostics.get("meshAttachFailed") is True
        and diagnostics.get("savePartFileEnabled") is True
        and diagnostics.get("savePartRetryMeshUpdatePassed") is False
        and diagnostics.get("savePartRetryAttachFailed") is True
        and diagnostics.get("directDscoToWorkbenchMeshRejected") is True
        and diagnostics.get("readyForMrfSmoke") is False
        and diagnostics.get("readyForDoeRso") is False
        and diagnostics.get("recommendedNextStep")
        == "full360_named_wall_partition_geometry_or_non_dsco_native_export"
        and geometry_summary.get("geometryGatePassed") is True
        and savepart_summary.get("meshUpdateSuccess") is False
        and savepart_summary.get("meshComponentPresent") is True
        and by_gate.get("workbench_geometry_dsco_import", {}).get("status") == "PASS"
        and by_gate.get("fluid_flow_mesh_transfer", {}).get("status") == "FAIL"
        and by_gate.get("save_part_retry", {}).get("status") == "FAIL"
        and "GeometryImportSavePartFile=True" in markdown
        and "Mesh cell cannot attach" in markdown
    )
    add_check(
        checks,
        "openprop_workbench_mesh_transfer_audit",
        ok,
        "Workbench imports the DSCO into Geometry, but the Fluid Flow Mesh cell cannot attach it, even with SavePartFile enabled.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "mdPath": str(md_path),
            "geometrySummaryPath": str(geometry_summary_path),
            "savepartSummaryPath": str(savepart_summary_path),
            "diagnostics": diagnostics,
        },
    )


def test_script_contracts(repo_root, checks):
    step_runner = (repo_root / "tools" / "run-openprop-pyfluent-step-smoke.py").read_text(
        encoding="utf-8"
    )
    domain_builder = (repo_root / "tools" / "build-openprop-openwater-domain-freecad.py").read_text(
        encoding="utf-8"
    )
    step_wrapper = (repo_root / "tools" / "invoke-openprop-pyfluent-step-smoke.ps1").read_text(
        encoding="utf-8"
    )
    cfd_common = (repo_root / "tools" / "cfd-common.ps1").read_text(encoding="utf-8")
    mrf_runner = (repo_root / "tools" / "run-openprop-pyfluent-mrf-smoke.py").read_text(
        encoding="utf-8"
    )
    mrf_wrapper = (repo_root / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1").read_text(
        encoding="utf-8"
    )
    sector_audit = (repo_root / "tools" / "build-openprop-sector-pressure-scaling-audit.py").read_text(
        encoding="utf-8"
    )
    wall_probe = (repo_root / "tools" / "run-openprop-sector-wall-isolation-probe.py").read_text(
        encoding="utf-8"
    )
    transient_runner = (
        repo_root / "tools" / "run-openprop-pyfluent-transient-probe.py"
    ).read_text(encoding="utf-8")
    transient_wrapper = (
        repo_root / "tools" / "invoke-openprop-pyfluent-transient-probe.ps1"
    ).read_text(encoding="utf-8")
    transient_controls_probe = (
        repo_root / "tools" / "probe-openprop-pyfluent-transient-controls.py"
    ).read_text(encoding="utf-8")
    coefficient_audit = (
        repo_root / "tools" / "build-openprop-rootoverlap-coefficient-audit.py"
    ).read_text(encoding="utf-8")
    section_loading_audit = (
        repo_root / "tools" / "build-openprop-section-loading-audit.py"
    ).read_text(encoding="utf-8")
    export_geometry_audit = (
        repo_root / "tools" / "build-openprop-export-geometry-audit.py"
    ).read_text(encoding="utf-8")
    domain_delta_audit = (
        repo_root / "tools" / "build-openprop-root-overlap-domain-delta-audit.py"
    ).read_text(encoding="utf-8")
    fluid_setup_audit = (
        repo_root / "tools" / "build-openprop-fluid-setup-physics-audit.py"
    ).read_text(encoding="utf-8")
    perturbation_audit = (
        repo_root / "tools" / "build-openprop-frame-perturbation-audit.py"
    ).read_text(encoding="utf-8")
    blade_section_pressure_velocity_audit = (
        repo_root / "tools" / "build-openprop-blade-section-pressure-velocity-audit.py"
    ).read_text(encoding="utf-8")
    side_resolved_pressure_audit = (
        repo_root / "tools" / "build-openprop-side-resolved-pressure-audit.py"
    ).read_text(encoding="utf-8")
    velocity_triangle_audit = (
        repo_root / "tools" / "build-openprop-velocity-triangle-audit.py"
    ).read_text(encoding="utf-8")
    passage_field_audit = (
        repo_root / "tools" / "build-openprop-passage-field-audit.py"
    ).read_text(encoding="utf-8")
    passage_perturbation_comparison = (
        repo_root / "tools" / "build-openprop-passage-perturbation-comparison.py"
    ).read_text(encoding="utf-8")
    internal_passage_probe = (
        repo_root / "tools" / "run-openprop-internal-passage-probe.py"
    ).read_text(encoding="utf-8")
    internal_passage_plane_audit = (
        repo_root / "tools" / "build-openprop-internal-passage-plane-audit.py"
    ).read_text(encoding="utf-8")
    wall_lobe_probe = (repo_root / "tools" / "run-openprop-wall-lobe-probe.py").read_text(
        encoding="utf-8"
    )
    wall_lobe_wrapper = (
        repo_root / "tools" / "invoke-openprop-wall-lobe-probe.ps1"
    ).read_text(encoding="utf-8")
    wall_lobe_nearwall_audit = (
        repo_root / "tools" / "build-openprop-wall-lobe-nearwall-audit.py"
    ).read_text(encoding="utf-8")
    wall_lobe_bl_comparison = (
        repo_root / "tools" / "build-openprop-wall-lobe-bl-comparison.py"
    ).read_text(encoding="utf-8")
    wall_lobe_geometry_normal_audit = (
        repo_root / "tools" / "build-openprop-wall-lobe-geometry-normal-audit.py"
    ).read_text(encoding="utf-8")
    pressure_model_variant_audit = (
        repo_root / "tools" / "build-openprop-pressure-model-variant-audit.py"
    ).read_text(encoding="utf-8")
    presto_continuation_audit = (
        repo_root / "tools" / "build-openprop-presto-continuation-audit.py"
    ).read_text(encoding="utf-8")
    rotating_region_ab_audit = (
        repo_root / "tools" / "build-openprop-rotating-region-ab-audit.py"
    ).read_text(encoding="utf-8")
    wake_domain_ab_audit = (
        repo_root / "tools" / "build-openprop-wake-domain-ab-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_runner = (
        repo_root / "tools" / "run-openprop-sliding-mesh-feasibility.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_wrapper = (
        repo_root / "tools" / "invoke-openprop-sliding-mesh-feasibility.ps1"
    ).read_text(encoding="utf-8")
    sliding_mesh_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-feasibility-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_startup_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-startup-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_extension_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-extension-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_120deg_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-120deg-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_period2_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-period2-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_period3_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-period3-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_period_trend = (
        repo_root / "tools" / "build-openprop-sliding-mesh-period-trend.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_setup_review = (
        repo_root / "tools" / "build-openprop-sliding-mesh-setup-review.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_phase_locked_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-phase-locked-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_hiiter_sensitivity_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-hiiter-sensitivity-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_timestep_sensitivity_audit = (
        repo_root / "tools" / "build-openprop-sliding-mesh-timestep-sensitivity-audit.py"
    ).read_text(encoding="utf-8")
    sliding_mesh_oscillation_review = (
        repo_root / "tools" / "build-openprop-sliding-mesh-oscillation-review.py"
    ).read_text(encoding="utf-8")
    interface_overlap_runner = (
        repo_root / "tools" / "run-openprop-interface-overlap-probe.py"
    ).read_text(encoding="utf-8")
    interface_overlap_wrapper = (
        repo_root / "tools" / "invoke-openprop-interface-overlap-probe.ps1"
    ).read_text(encoding="utf-8")
    interface_overlap_audit = (
        repo_root / "tools" / "build-openprop-interface-overlap-audit.py"
    ).read_text(encoding="utf-8")
    full360_mesh_gate_audit = (
        repo_root / "tools" / "build-openprop-full360-mesh-gate-audit.py"
    ).read_text(encoding="utf-8")
    full360_mrf_smoke_audit = (
        repo_root / "tools" / "build-openprop-full360-mrf-smoke-audit.py"
    ).read_text(encoding="utf-8")
    full360_setup_label_audit = (
        repo_root / "tools" / "build-openprop-full360-setup-label-audit.py"
    ).read_text(encoding="utf-8")
    full360_label_preserving_mesh_gate_audit = (
        repo_root / "tools" / "build-openprop-full360-label-preserving-mesh-gate-audit.py"
    ).read_text(encoding="utf-8")
    native_named_selection_audit = (
        repo_root / "tools" / "build-openprop-native-named-selection-audit.py"
    ).read_text(encoding="utf-8")
    workbench_mesh_transfer_audit = (
        repo_root / "tools" / "build-openprop-workbench-mesh-transfer-audit.py"
    ).read_text(encoding="utf-8")
    workbench_mesh_transfer_probe = (
        repo_root / "tools" / "invoke-openprop-workbench-mesh-transfer-probe.ps1"
    ).read_text(encoding="utf-8")
    pyansys_named_selection_probe = (
        repo_root / "tools" / "run-openprop-pyansys-named-selection-probe.py"
    ).read_text(encoding="utf-8")
    ok = (
        '"HexMaxSize"' in step_runner
        and "--boundary-layer-zone-mode" in step_wrapper
        and "InstalledGearcasePreflightJson" in step_wrapper
        and "AllowUngatedLegacyPropRun" in step_wrapper
        and 'Assert-CfdInstalledGearcasePreflight -GatePath $InstalledGearcasePreflightJson -RequiredStage "mesh"' in step_wrapper
        and "Assert-CfdInstalledGearcasePreflight" in cfd_common
        and "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH" in cfd_common
        and "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS" in cfd_common
        and "prop-solid-or-rotating-wall" in step_runner
        and "prop-solid-or-rotating-wall" in step_wrapper
        and "selectionEvidence" in mrf_runner
        and "rotatingInterfaceArea" in mrf_runner
        and "interior_shadow_pair" in mrf_runner
        and "interior_restart" in mrf_runner
        and "prop_solid_named_walls" in mrf_runner
        and "rotatingDomainWallCandidates" in mrf_runner
        and "--gearcase-wall-name-tokens" in mrf_runner
        and "assign_gearcase_wall_groups_from_names" in mrf_runner
        and "installedLoadAccounting" in mrf_runner
        and "gearcaseIncludedInShaftTorque" in mrf_runner
        and "--domain-topology" in mrf_runner
        and "create_sector_periodic_interface" in mrf_runner
        and "existing_sector_periodic_count" in mrf_runner
        and "sectorPeriodicRestartEvidence" in mrf_runner
        and "create_periodic_interface" in mrf_runner
        and "angularOffsetRad" in mrf_runner
        and "--viscous-model" in mrf_runner
        and "set_viscous_model" in mrf_runner
        and "--pressure-scheme" in mrf_runner
        and "--momentum-scheme" in mrf_runner
        and "--implicit-bodyforce-treatment" in mrf_runner
        and "set_solution_method_variant" in mrf_runner
        and "implicit_bodyforce_treatment" in mrf_runner
        and "presto!" in mrf_runner
        and "PressureScheme" in mrf_wrapper
        and "MomentumScheme" in mrf_wrapper
        and "ImplicitBodyforceTreatment" in mrf_wrapper
        and "GearcaseWallNameTokens" in mrf_wrapper
        and "InstalledGearcasePreflightJson" in mrf_wrapper
        and "AllowUngatedLegacyPropRun" in mrf_wrapper
        and "AllowMrfLabelRepairAudit" in mrf_wrapper
        and 'RequiredStage $requiredStage' in mrf_wrapper
        and "mrf-label-repair" in cfd_common
        and "fluent_hub_axis_register_split" in mrf_runner
        and "--inlet-turbulence-intensity" in mrf_runner
        and "--include-side-surface-baffles" in domain_builder
        and "--include-prop-solid-bodies" in domain_builder
        and "includePropSolidBodies" in domain_builder
        and "prop_solid_%s" in domain_builder
        and "blade_%02d_%s" in domain_builder
        and "sideSplitBladeBuild" in domain_builder
        and "propCutHubFirst" in domain_builder
        and "--blade-edge-chamfer-mm" in domain_builder
        and "minimum_trailing_edge_gap" in domain_builder
        and "--prop-cut-tool-mode" in domain_builder
        and "fused_cut_shape_from_records" in domain_builder
        and "--blade-root-clearance-mm" in domain_builder
        and "--blade-root-fillet-mm" in domain_builder
        and "--domain-mode" in domain_builder
        and "sector_periodic_cutout" in domain_builder
        and "periodicBoundaryPlanes" in domain_builder
        and "OPENPROP_KT" in sector_audit
        and "nativePressureMomentToManualSectorRatio" in sector_audit
        and "midpointBeyondNominalRadiusMomentSharePct" in sector_audit
        and "rotor_boundary_or_artifact_candidate" in wall_probe
        and "blade_hub_strict" in wall_probe
        and "selectedPressureNormalSign" in wall_probe
        and "choose_surfaces" in wall_probe
        and "selectedWallSurfaces" in wall_probe
        and "unsteady_2nd_order_bounded" in transient_runner
        and "dual_time_iterate" in transient_runner
        and "slidingMeshStatus" in transient_runner
        and "CaseDataRemotePath" in transient_wrapper
        and "Sliding status" in transient_wrapper
        and "unsteady_2nd_order_bounded" in transient_controls_probe
        and "nativeReportIsPeriodicFullEquivalent" in coefficient_audit
        and "manualSectorPressureTorqueVsExpectedSector" in coefficient_audit
        and "OpenProp KT/KQ are full-prop coefficients" in coefficient_audit
        and "read_octave_text_struct" in section_loading_audit
        and "fluentPressureAbsVsOpenPropSectorTorqueRatio" in section_loading_audit
        and "Physical-sector comparison uses OpenProp section torque divided by the 120-degree repeat count" in section_loading_audit
        and "run_freecad_step_audit" in export_geometry_audit
        and "parse_ndf_profiles" in export_geometry_audit
        and "geometryConventionPass" in export_geometry_audit
        and "CamThk NDF chord, thickness, and camber" in export_geometry_audit
        and "side_split_tegap100_rootoverlap200" in domain_delta_audit
        and "domainContainsOneBladeAndOneThirdHub" in domain_delta_audit
        and "acceptedMeanBladeAreaVsCleanRatio" in domain_delta_audit
        and "cutVolumeVsFusedCutRatio" in domain_delta_audit
        and "fluidSetupConventionPass" in fluid_setup_audit
        and "prop_wall_relative_zero" in fluid_setup_audit
        and "pressure_reference_and_outlet" in fluid_setup_audit
        and "minimal controlled PyFluent sanity probe" in fluid_setup_audit
        and "zeroOmegaTorqueDecayVsBaseline" in perturbation_audit
        and "reverseOmegaTorqueSignFlipped" in perturbation_audit
        and "blade-section pressure/velocity sampling" in perturbation_audit
        and "blade50To90FluentPressureAbsVsOpenPropRatio" in blade_section_pressure_velocity_audit
        and "wallSpeedObservedOverExpected" in blade_section_pressure_velocity_audit
        and "pairedWallPressureAvailable" in blade_section_pressure_velocity_audit
        and "side-resolved 50-90%R pressure/suction sampling" in blade_section_pressure_velocity_audit
        and "compute_tangential_normal_side_pressure_audit" in mrf_runner
        and "tangentialNormalSidePressureAudit" in mrf_runner
        and "normalThetaAbsThreshold" in mrf_runner
        and "preferredAbsPressureMomentVsOpenProp50To90Torque" in side_resolved_pressure_audit
        and "positiveNegativeAreaBalance" in side_resolved_pressure_audit
        and "velocity-triangle" in side_resolved_pressure_audit
        and "compute_velocity_triangle_audit" in mrf_runner
        and "velocityTriangleAudit" in mrf_runner
        and "relativeFlowAngleBetaDeg" in mrf_runner
        and "openPropBetaDegTorqueWeighted" in velocity_triangle_audit
        and "betaDeltaDeg" in velocity_triangle_audit
        and "velocityTriangleAuditPass" in velocity_triangle_audit
        and "Fluent contour/section plane" in velocity_triangle_audit
        and "compute_passage_field_sample_audit" in mrf_runner
        and "passageFieldSampleAudit" in mrf_runner
        and "pressure_scalar_from_fields" in mrf_runner
        and "lowestBetaRotatingInterfaceBin" in mrf_runner
        and "Passage-field sample bins face-centered velocity and pressure data" in mrf_runner
        and "passageFieldAuditPass" in passage_field_audit
        and "rotatingInterfaceAreaFractionMoreThan10DegBelowOpenProp" in passage_field_audit
        and "targeted perturbation" in passage_field_audit
        and "comparisonPass" in passage_perturbation_comparison
        and "worstBinBetaImprovementDeg" in passage_perturbation_comparison
        and "omega -10%" in passage_perturbation_comparison
        and "compact_field_data_step" in internal_passage_probe
        and "query_internal_passage_surface_fields" in internal_passage_probe
        and "cell-volume" in internal_passage_probe
        and "orthogonal-quality" in internal_passage_probe
        and "internalPassagePlaneAuditPass" in internal_passage_plane_audit
        and "internalMinusPriorInterfaceBetaDeg" in internal_passage_plane_audit
        and "pressure-loading and near-wall/model fidelity" in internal_passage_plane_audit
        and "Pressure field is required for wall-lobe probing" in wall_lobe_probe
        and "missingRequestedPropWalls" in wall_lobe_probe
        and "cell-wall-distance" in wall_lobe_probe
        and "orthogonal-quality" in wall_lobe_probe
        and "[string[]]$PropWall" in wall_lobe_wrapper
        and "--prop-wall" in wall_lobe_wrapper
        and "wallLobeNearwallAuditPass" in wall_lobe_nearwall_audit
        and "Run the same wall-lobe probe" in wall_lobe_nearwall_audit
        and "preferredYPlusReductionPct" in wall_lobe_bl_comparison
        and "comparisonPass" in wall_lobe_bl_comparison
        and "pressure-loading fidelity probe" in wall_lobe_bl_comparison
        and "wallLobeGeometryNormalAuditPass" in wall_lobe_geometry_normal_audit
        and "side/normal bookkeeping" in wall_lobe_geometry_normal_audit
        and "surface50To90Names" in wall_lobe_geometry_normal_audit
        and "controlled Fluent pressure-loading model probe" in wall_lobe_geometry_normal_audit
        and "pressureModelVariantAuditPass" in pressure_model_variant_audit
        and "PRESTO plus implicit body-force" in pressure_model_variant_audit
        and "same-method longer continuation" in pressure_model_variant_audit
        and "prestoContinuationAuditPass" in presto_continuation_audit
        and "presto_ibf_100_equivalent" in presto_continuation_audit
        and "presto_ibf_175_equivalent" in presto_continuation_audit
        and "presto_ibf_250_equivalent" in presto_continuation_audit
        and "lastChunkAbsKQDeltaPct" in presto_continuation_audit
        and "Stop same-method convergence probing" in presto_continuation_audit
        and "OPENPROP_UPSTREAM_DIAMETERS" in domain_builder
        and "OPENPROP_ROTOR_RADIUS_DIAMETERS" in domain_builder
        and "rotatingRegionAbAuditPass" in rotating_region_ab_audit
        and "expanded_rotor_r085_l085_presto75" in rotating_region_ab_audit
        and "MRF screening should include rotating-region/interface sensitivity" in rotating_region_ab_audit
        and "wakeDomainAbAuditPass" in wake_domain_ab_audit
        and "wake6d_rotor_r065_l060_presto75" in wake_domain_ab_audit
        and "Open-water propeller CFD should prove boundary/domain independence" in wake_domain_ab_audit
        and "copy_mrf_to_mesh_motion" in sliding_mesh_runner
        and "dynamic_mesh.set_state" in sliding_mesh_runner
        and "unsteady-1st-order" in sliding_mesh_runner
        and "unsteady-2nd-order" in sliding_mesh_runner
        and "--transient-scheme" in sliding_mesh_runner
        and "--initial-flow-time-s" in sliding_mesh_runner
        and "--sample-every-steps" in sliding_mesh_runner
        and "--checkpoint-every-steps" in sliding_mesh_runner
        and "transientScheme" in sliding_mesh_runner
        and "cumulativeApproxRotationDeg" in sliding_mesh_runner
        and "openprop_sliding_mesh_feasibility" in sliding_mesh_wrapper
        and "TransientScheme" in sliding_mesh_wrapper
        and "--transient-scheme" in sliding_mesh_wrapper
        and "InitialFlowTimeS" in sliding_mesh_wrapper
        and "--initial-flow-time-s" in sliding_mesh_wrapper
        and "SampleEverySteps" in sliding_mesh_wrapper
        and "--checkpoint-every-steps" in sliding_mesh_wrapper
        and "slidingMeshFeasibilityAuditPass" in sliding_mesh_audit
        and "dynamic_mesh_first_order_probe" in sliding_mesh_audit
        and "MRF as a frozen-rotor approximation" in sliding_mesh_audit
        and "slidingMeshStartupAuditPass" in sliding_mesh_startup_audit
        and "sliding_mesh_startup_18deg" in sliding_mesh_startup_audit
        and "finalCumulativeApproxRotationDeg" in sliding_mesh_startup_audit
        and "Continue to about 60 degrees total rotation" in sliding_mesh_startup_audit
        and "slidingMeshExtensionAuditPass" in sliding_mesh_extension_audit
        and "sliding_mesh_extension_60deg" in sliding_mesh_extension_audit
        and "sum_valid_per_zone_moment_reports" in sliding_mesh_extension_audit
        and "one full 120-degree sector period" in sliding_mesh_extension_audit
        and "slidingMesh120DegAuditPass" in sliding_mesh_120deg_audit
        and "sliding_mesh_extension_120deg" in sliding_mesh_120deg_audit
        and "one full 3-blade sector" in sliding_mesh_120deg_audit
        and "second 120-degree sector-period transient" in sliding_mesh_120deg_audit
        and "slidingMeshPeriod2AuditPass" in sliding_mesh_period2_audit
        and "sliding_mesh_endpoint_240deg" in sliding_mesh_period2_audit
        and "second-period sampled mean absKQ" in sliding_mesh_period2_audit
        and "Continue one more 120-degree sector period" in sliding_mesh_period2_audit
        and "slidingMeshPeriod3AuditPass" in sliding_mesh_period3_audit
        and "sliding_mesh_endpoint_360deg" in sliding_mesh_period3_audit
        and "compact period-trend plot/report" in sliding_mesh_period3_audit
        and "not periodic" in sliding_mesh_period3_audit
        and "periodicityAcceptedForDoeRso" in sliding_mesh_period_trend
        and "Do not start DOE/RSO" in sliding_mesh_period_trend
        and "wall-lobe / OpenProp" in sliding_mesh_period_trend
        and "1.25 wall-lobe gate" in sliding_mesh_period_trend
        and "phase_locked_period_sampling" in sliding_mesh_setup_review
        and "exactDtFor160StepsS" in sliding_mesh_setup_review
        and "rotor_stator_nonconformal_overlap" in sliding_mesh_setup_review
        and "ITTC Recommended Procedures" in sliding_mesh_setup_review
        and "phaseLockedAuditPass" in sliding_mesh_phase_locked_audit
        and "phase_locked_720deg" in sliding_mesh_phase_locked_audit
        and "phase_locked_840deg" in sliding_mesh_phase_locked_audit
        and "endpointKQNearlyPeriodicAt5Pct" in sliding_mesh_phase_locked_audit
        and "numerics/setup sensitivity" in sliding_mesh_phase_locked_audit
        and "hiiterSensitivityAuditPass" in sliding_mesh_hiiter_sensitivity_audit
        and "hiiter10_960deg" in sliding_mesh_hiiter_sensitivity_audit
        and "hiiter10_1080deg" in sliding_mesh_hiiter_sensitivity_audit
        and "hiiter10_1200deg" in sliding_mesh_hiiter_sensitivity_audit
        and "timestep/order sensitivity" in sliding_mesh_hiiter_sensitivity_audit
        and "1080-degree checkpoint" in sliding_mesh_hiiter_sensitivity_audit
        and "timestepSensitivityAuditPass" in sliding_mesh_timestep_sensitivity_audit
        and "hiiter10_1200deg_half_dt" in sliding_mesh_timestep_sensitivity_audit
        and "hiiter10_1200deg_half_dt_second_order" in sliding_mesh_timestep_sensitivity_audit
        and "hiiter10_1320deg_half_dt_second_order" in sliding_mesh_timestep_sensitivity_audit
        and "hiiter10_1440deg_half_dt_second_order" in sliding_mesh_timestep_sensitivity_audit
        and "hiiter10_1560deg_half_dt_second_order" in sliding_mesh_timestep_sensitivity_audit
        and "halfDtWallLobeBelowGate" in sliding_mesh_timestep_sensitivity_audit
        and "secondOrderWallLobeBelowGate" in sliding_mesh_timestep_sensitivity_audit
        and "secondOrder1320WallLobeBelowGate" in sliding_mesh_timestep_sensitivity_audit
        and "secondOrder1440WallLobeBelowGate" in sliding_mesh_timestep_sensitivity_audit
        and "secondOrder1560WallLobeBelowGate" in sliding_mesh_timestep_sensitivity_audit
        and "setup/physics review" in sliding_mesh_timestep_sensitivity_audit
        and "oscillationReviewPass" in sliding_mesh_oscillation_review
        and "rotor_stator_interface_overlap" in sliding_mesh_oscillation_review
        and "no_iterate_interface_overlap_probe" in sliding_mesh_oscillation_review
        and "full360OrNativeBladeEditorFallbackRecommendedIfInterfaceFails" in sliding_mesh_oscillation_review
        and "case_data_restart_no_iterate" in interface_overlap_runner
        and "solverIterationsRun" in interface_overlap_runner
        and "-non-overlapping" in interface_overlap_runner
        and "query_mesh_interfaces" in interface_overlap_runner
        and "totalNonOverlapPctVsAverageInterfaceArea" in interface_overlap_runner
        and "CaseDataRemotePath" in interface_overlap_wrapper
        and "openprop_interface_overlap_probe" in interface_overlap_wrapper
        and "interfaceOverlapAuditPass" in interface_overlap_audit
        and "directNonOverlapPressureMeasured" in interface_overlap_audit
        and "full 360-degree sliding mesh" in interface_overlap_audit
        and "full360MeshGateAuditPass" in full360_mesh_gate_audit
        and "void-aware Watertight Geometry branch" in full360_mesh_gate_audit
        and "full360_mrf_solver_smoke" in full360_mesh_gate_audit
        and "readyForDoeRso" in full360_mesh_gate_audit
        and "full360MrfSmokeAuditPass" in full360_mrf_smoke_audit
        and "MRF_CONTINUATION_RUN" in full360_mrf_smoke_audit
        and "full360_setup_variant_or_geometry_label_repair" in full360_mrf_smoke_audit
        and "continuationKQOverOpenProp" in full360_mrf_smoke_audit
        and "full360SetupLabelAuditPass" in full360_setup_label_audit
        and "full360_label_preserving_geometry_mesh_gate" in full360_setup_label_audit
        and "geometryLabelRepairRequired" in full360_setup_label_audit
        and "maxInterfaceNonOverlapPct" in full360_setup_label_audit
        and "full360LabelPreservingMeshGateAuditPass"
        in full360_label_preserving_mesh_gate_audit
        and "overlappingSolidVolumeLabelStrategyRejected"
        in full360_label_preserving_mesh_gate_audit
        and "full360_named_wall_partition_or_native_ansys_geometry"
        in full360_label_preserving_mesh_gate_audit
        and "create_named_selection" in pyansys_named_selection_probe
        and "discovery_dsco" in pyansys_named_selection_probe
        and "workbench_spaceclaim_named_selection_transfer_probe"
        in native_named_selection_audit
        and "GeometryImportSavePartFile" in workbench_mesh_transfer_probe
        and "meshUpdateSuccess" in workbench_mesh_transfer_probe
        and "directDscoToWorkbenchMeshRejected" in workbench_mesh_transfer_audit
        and "full360_named_wall_partition_geometry_or_non_dsco_native_export"
        in workbench_mesh_transfer_audit
    )
    add_check(
        checks,
        "script_contract_keywords",
        ok,
        "OpenProp runner contracts retain HexMaxSize, scoped boundary layers, prop-solid labeling, geometry-based zone evidence, side-surface hooks, sector-periodic export, model/setup controls, coefficient/section-loading/export/domain-delta/fluid-setup audits, wall-isolation diagnostics, internal passage and wall-lobe probes, transient fixed-mesh MRF controls, and opt-in CAD repair knobs.",
        {},
    )


def test_side_named_pyfluent_evidence(repo_root, checks):
    run_root = repo_root / "pyfluent_step_runs"

    def load_run(run_id):
        path = run_root / run_id / "openprop_pyfluent_step_summary.json"
        return load_json(path)

    expected_surface_zones = {
        "blade_01_side_a-surface",
        "blade_01_side_b-surface",
        "blade_02_side_a-surface",
        "blade_02_side_b-surface",
        "blade_03_side_a-surface",
        "blade_03_side_b-surface",
    }

    surface = load_run("openprop_pyfluent_step_op0057_side_named_surface_g60_20260523_1420")
    surface_zones = set(
        surface.get("taskEvidence", {})
        .get("Generate the Surface Mesh", {})
        .get("Arguments", {})
        .get("OriginalZones", [])
    )
    label_import_ok = (
        surface.get("success") is True
        and surface.get("surfaceMeshSuccess") is True
        and expected_surface_zones.issubset(surface_zones)
    )

    label_sizing = load_run("openprop_pyfluent_step_op0057_side_named_labels_g60_l45_20260523_1415")
    zone_sizing = load_run("openprop_pyfluent_step_op0057_side_named_zoneparts_g60_l45_20260523_1424")
    sizing_rejected = (
        label_sizing.get("success") is False
        and zone_sizing.get("success") is False
        and "does not evaluate to valid zone" in str(label_sizing.get("fatalTrace", ""))
        and "does not evaluate to valid zone" in str(zone_sizing.get("fatalTrace", ""))
    )

    nonconformal = load_run("openprop_pyfluent_step_op0057_side_named_volume_g60_v160_20260523_1425")
    sharetopo = load_run("openprop_pyfluent_step_op0057_side_named_sharetopo_volume_g60_v160_20260523_1431")
    volume_rejected = (
        nonconformal.get("success") is False
        and "Non-connected surface bodies" in str(nonconformal.get("fatalTrace", ""))
        and sharetopo.get("success") is False
        and "Intersect operation in the Apply Share Topology task was not successful"
        in str(sharetopo.get("fatalTrace", ""))
    )

    add_check(
        checks,
        "side_named_pyfluent_evidence",
        label_import_ok and sizing_rejected and volume_rejected,
        "Side-named sheet prototype preserves Fluent surface labels but is rejected for scoped sizing and volume meshing.",
        {
            "surfaceZones": sorted(surface_zones),
            "expectedSurfaceZones": sorted(expected_surface_zones),
            "labelSizingErrors": label_sizing.get("errors"),
            "zoneSizingErrors": zone_sizing.get("errors"),
            "nonconformalErrors": nonconformal.get("errors"),
            "shareTopologyErrors": sharetopo.get("errors"),
        },
    )


def test_connected_side_split_domain(repo_root, checks):
    summary_path = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_side_split_solid_reset_20260523_1541"
        / "op_0057_side_named_openwater_domain_summary.json"
    )
    summary = load_json(summary_path)
    blades = (summary.get("sideSplitBladeBuild") or {}).get("blades") or []
    rotating = summary.get("rotatingFluid") or {}
    cut_labels = [row.get("label") for row in summary.get("propCutSequence") or []]
    valid_blades = [
        row
        for row in blades
        if int(row.get("sectionCount") or 0) == 41
        and (row.get("shape") or {}).get("isValid") is True
        and int((row.get("shape") or {}).get("solids") or 0) == 1
        and int((row.get("shape") or {}).get("faces") or 0) >= 100
    ]
    ok = (
        summary.get("success") is True
        and summary.get("bladeSolidMode") == "side-split"
        and summary.get("includeSideSurfaceBaffles") is False
        and summary.get("propCutHubFirst") is True
        and cut_labels[:1] == ["hub"]
        and len(blades) == 3
        and len(valid_blades) == 3
        and int(rotating.get("solids") or 0) == 1
        and int(rotating.get("faces") or 0) >= 300
        and float(rotating.get("volume") or 0.0) > 8.0e7
    )
    add_check(
        checks,
        "connected_side_split_domain",
        ok,
        "Connected side-split OpenProp domain remains the current local geometry candidate.",
        {
            "summaryPath": str(summary_path),
            "cutLabels": cut_labels,
            "rotatingFluid": rotating,
            "bladeCount": len(blades),
        },
    )


def test_connected_side_split_pyfluent_volume(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_connected_sidesplit_sharet_g45_v160_voidsetup_20260523_1602"
    )
    summary = load_json(run_dir / "openprop_pyfluent_step_summary.json")
    transcript_paths = sorted(run_dir.glob("fluent-*.trn"))
    transcript = transcript_paths[0].read_text(encoding="utf-8", errors="ignore") if transcript_paths else ""
    cells_match = re.search(r"(?m)^-+\s+(\d+) cells were created", transcript)
    quality_match = re.search(r"minimum Orthogonal Quality of:\s+([0-9.]+)", transcript)
    zones_match = re.search(r"Total Number of Cell Zones\s+:\s+(\d+)", transcript)
    cell_count = int(cells_match.group(1)) if cells_match else 0
    min_quality = float(quality_match.group(1)) if quality_match else 0.0
    cell_zones = int(zones_match.group(1)) if zones_match else 0
    surface_args = (
        summary.get("taskEvidence", {})
        .get("Generate the Surface Mesh", {})
        .get("Arguments", {})
    )
    describe_args = (
        summary.get("taskEvidence", {})
        .get("Describe Geometry", {})
        .get("Arguments", {})
    )
    ok = (
        summary.get("success") is True
        and summary.get("importSuccess") is True
        and summary.get("surfaceMeshSuccess") is True
        and summary.get("volumeMeshSuccess") is True
        and summary.get("nonconformal") is False
        and surface_args.get("ExecuteShareTopology") == "Yes"
        and int(summary.get("volumeMeshBytes") or 0) > 100_000_000
        and describe_args.get("SetupType") == "The geometry consists of both fluid and solid regions and/or voids"
        and cell_zones == 2
        and cell_count > 800_000
        and min_quality >= 0.20
    )
    add_check(
        checks,
        "connected_side_split_pyfluent_volume",
        ok,
        "Connected side-split STEP passes PyFluent Share Topology surface and volume meshing.",
        {
            "runDir": str(run_dir),
            "cellCount": cell_count,
            "cellZones": cell_zones,
            "minOrthogonalQuality": min_quality,
            "surfaceArgs": surface_args,
            "describeArgs": describe_args,
            "volumeMeshBytes": summary.get("volumeMeshBytes"),
        },
    )


def test_connected_side_split_boundary_layer(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_connected_sidesplit_sharet_g45_bl3fh010_v160_voidsetup_20260523_1608"
    )
    summary = load_json(run_dir / "openprop_pyfluent_step_summary.json")
    transcript_paths = sorted(run_dir.glob("fluent-*.trn"))
    transcript = transcript_paths[0].read_text(encoding="utf-8", errors="ignore") if transcript_paths else ""
    cells_match = re.search(r"(?m)^-+\s+(\d+) cells were created", transcript)
    quality_match = re.search(r"minimum Orthogonal Quality of:\s+([0-9.]+)", transcript)
    zones_match = re.search(r"Total Number of Cell Zones\s+:\s+(\d+)", transcript)
    stair_match = re.search(r"Stair-stepping of all boundary layers occurred at\s+(\d+) locations", transcript)
    cell_count = int(cells_match.group(1)) if cells_match else 0
    min_quality = float(quality_match.group(1)) if quality_match else 0.0
    cell_zones = int(zones_match.group(1)) if zones_match else 0
    stair_steps = int(stair_match.group(1)) if stair_match else 9999
    boundary = summary.get("boundaryLayer", {})
    describe_args = (
        summary.get("taskEvidence", {})
        .get("Describe Geometry", {})
        .get("Arguments", {})
    )
    ok = (
        summary.get("success") is True
        and summary.get("volumeMeshSuccess") is True
        and boundary.get("enabled") is True
        and int(boundary.get("count") or 0) == 3
        and abs(float(boundary.get("firstHeight") or 0.0) - 0.1) < 1.0e-9
        and describe_args.get("SetupType") == "The geometry consists of both fluid and solid regions and/or voids"
        and cell_zones == 2
        and cell_count > 1_000_000
        and min_quality >= 0.10
        and stair_steps <= 10
    )
    add_check(
        checks,
        "connected_side_split_boundary_layer",
        ok,
        "Connected side-split STEP passes a conservative scoped boundary-layer mesh.",
        {
            "runDir": str(run_dir),
            "cellCount": cell_count,
            "cellZones": cell_zones,
            "minOrthogonalQuality": min_quality,
            "stairStepLocations": stair_steps,
            "boundaryLayer": boundary,
        },
    )


def test_sector_periodic_domain(repo_root, checks):
    summary_path = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_sector_periodic_120_20260523_212059"
        / "op_0057_side_named_openwater_domain_summary.json"
    )
    summary = load_json(summary_path)
    sector = summary.get("sector") or {}
    kept_labels = [str(label) for label in sector.get("keptCutLabels") or []]
    rotating = summary.get("rotatingFluid") or {}
    stationary = summary.get("stationaryFluid") or {}
    periodic_planes = sector.get("periodicBoundaryPlanes") or []
    ok = (
        summary.get("success") is True
        and summary.get("domainMode") == "sector_periodic_cutout"
        and abs(float(sector.get("angleDeg") or 0.0) - 120.0) < 1.0e-9
        and len(periodic_planes) == 2
        and {row.get("name") for row in periodic_planes} == {"periodic_low", "periodic_high"}
        and any("hub" in label.lower() for label in kept_labels)
        and len([label for label in kept_labels if "blade" in label.lower()]) == 1
        and int(rotating.get("solids") or 0) == 1
        and int(stationary.get("solids") or 0) == 1
        and int(rotating.get("faces") or 0) >= 100
        and int(stationary.get("faces") or 0) >= 8
        and float(rotating.get("volume") or 0.0) > 2.0e7
        and float(stationary.get("volume") or 0.0) > 3.0e9
    )
    add_check(
        checks,
        "sector_periodic_domain",
        ok,
        "120-degree OpenProp sector domain keeps one blade, one-third hub, and two recorded periodic planes.",
        {
            "summaryPath": str(summary_path),
            "sector": sector,
            "keptCutLabels": kept_labels,
            "rotatingFluid": rotating,
            "stationaryFluid": stationary,
        },
    )


def test_sector_periodic_boundary_layer_mesh(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_sector_periodic120_g45_bl3fh010_v160_voidsetup_20260523_212228"
    )
    summary = load_json(run_dir / "openprop_pyfluent_step_summary.json")
    run_summary = load_json(run_dir / "openprop_pyfluent_step_run_summary.json")
    metrics = mesh_transcript_metrics(run_dir)
    boundary = summary.get("boundaryLayer", {})
    boundary_scope = ((boundary.get("result") or {}).get("scope") or {})
    describe_args = (
        summary.get("taskEvidence", {})
        .get("Describe Geometry", {})
        .get("Arguments", {})
    )
    ok = (
        summary.get("success") is True
        and run_summary.get("ExitCode") == 0
        and run_summary.get("TimedOut") is False
        and summary.get("volumeMeshSuccess") is True
        and boundary.get("enabled") is True
        and int(boundary.get("count") or 0) == 3
        and abs(float(boundary.get("firstHeight") or 0.0) - 0.1) < 1.0e-9
        and boundary_scope.get("scopedZones") == ["rotating_fluid-solid-stationary_fluid-solid"]
        and describe_args.get("SetupType") == "The geometry consists of both fluid and solid regions and/or voids"
        and metrics["cellZones"] == 2
        and metrics["cellCount"] > 400_000
        and metrics["minOrthogonalQuality"] >= 0.20
        and metrics["stairStepLocations"] <= 2
        and int(summary.get("volumeMeshBytes") or 0) > 50_000_000
    )
    add_check(
        checks,
        "sector_periodic_boundary_layer_mesh",
        ok,
        "120-degree sector STEP passes the 6-core PyFluent BL volume-mesh gate.",
        {
            "runDir": str(run_dir),
            "runSummary": run_summary,
            "meshMetrics": metrics,
            "boundaryLayer": boundary,
            "describeArgs": describe_args,
            "volumeMeshBytes": summary.get("volumeMeshBytes"),
        },
    )


def test_sector_periodic_mrf_smoke(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_sector_periodic120_it25_20260523_220446"
    )
    summary = load_json(run_dir / "openprop_pyfluent_mrf_summary.json")
    reports = summary.get("reports") or {}
    loading = reports.get("loadingHealth") or {}
    y_plus = loading.get("yPlus") or {}
    coefficients = reports.get("coefficients") or {}
    periodic = (
        summary.get("setupState", {})
        .get("boundaryConditions", {})
        .get("periodic", {})
        .get("sector_periodic", {})
        .get("periodic", {})
    )
    wall_speed = (
        reports.get("wallFieldDiagnostics", {})
        .get("wallSpeedCheck", {})
        .get("velocity-magnitude", {})
    )
    ok = (
        summary.get("success") is True
        and int(summary.get("processorCount") or 0) == 6
        and int(summary.get("iterations") or 0) == 25
        and (summary.get("boundaryZoneMap") or {}).get("domainTopology") == "sector_periodic"
        and periodic.get("rotationally_periodic") == "Rotational"
        and (summary.get("sectorPeriodicCoupling") or {}).get("angularOffsetRad") is not None
        and abs(float((summary.get("sectorPeriodicCoupling") or {}).get("angularOffsetRad")) - 2.0943951023931953) < 1.0e-9
        and float(reports.get("massFlowImbalancePctOfInlet") or 999.0) < 0.01
        and float(coefficients.get("absKTFromFx") or 0.0) > 0.5
        and float(coefficients.get("absKQFromMx") or 0.0) > 0.5
        and float(y_plus.get("areaWeightedMean") or 0.0) > 100.0
        and float(y_plus.get("max") or 0.0) > 300.0
        and 0.95 < float(wall_speed.get("meanObservedOverExpected") or 0.0) < 1.05
    )
    add_check(
        checks,
        "sector_periodic_mrf_smoke",
        ok,
        "120-degree sector MRF smoke creates rotational periodic coupling and captures the current high-loading/high-y-plus diagnostic state.",
        {
            "runDir": str(run_dir),
            "boundaryZoneMap": summary.get("boundaryZoneMap"),
            "sectorPeriodicCoupling": summary.get("sectorPeriodicCoupling"),
            "force": reports.get("force"),
            "momentXNm": reports.get("momentXNm"),
            "coefficients": coefficients,
            "massFlowImbalancePctOfInlet": reports.get("massFlowImbalancePctOfInlet"),
            "yPlus": y_plus,
            "wallSpeedCheck": wall_speed,
        },
    )


def test_sector_periodic_mrf_restart_monitor(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_sector_periodic120_restart150_chunk25_20260523_2220"
    )
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_PERIODIC_MRF_MONITOR_20260523.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_PERIODIC_MRF_MONITOR_20260523.json"
    summary = load_json(run_dir / "openprop_pyfluent_mrf_summary.json")
    rows = load_csv(csv_path)
    json_rows = load_json(json_path)
    samples = summary.get("monitorSamples") or []
    final = rows[-1] if rows else {}
    first = rows[0] if rows else {}
    abs_kq_values = [as_float(row.get("absKQ")) for row in rows]
    abs_kq_values = [value for value in abs_kq_values if value is not None]
    ok = (
        summary.get("success") is True
        and summary.get("sourceMode") == "case_data_restart"
        and int(summary.get("processorCount") or 0) == 6
        and int(summary.get("iterations") or 0) == 150
        and int(summary.get("chunkIterations") or 0) == 25
        and len(samples) == 6
        and len(rows) == 7
        and len(json_rows) == len(rows)
        and int(float(final.get("cumulativeIteration") or 0)) == 175
        and as_float(final.get("massImbalancePct")) < 0.01
        and as_float(final.get("absKQ")) > 1.5
        and as_float(final.get("absKQ")) > as_float(first.get("absKQ"))
        and as_float(final.get("yPlusAreaWeighted")) > 200.0
        and as_float(final.get("yPlusMax")) > 500.0
        and max(abs_kq_values) > 1.6
    )
    add_check(
        checks,
        "sector_periodic_mrf_restart_monitor",
        ok,
        "120-degree sector restart monitor captures completed but high-torque/high-y-plus MRF behavior.",
        {
            "runDir": str(run_dir),
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "rows": len(rows),
            "final": final,
            "maxAbsKQ": max(abs_kq_values) if abs_kq_values else None,
        },
    )


def test_sector_pressure_scaling_audit(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_PRESSURE_SCALING_AUDIT_20260523.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_PRESSURE_SCALING_AUDIT_20260523.json"
    rows = load_csv(csv_path)
    audit = load_json(json_path)
    manual = audit.get("manualSurfacePressureIntegration") or {}
    diagnostics = audit.get("diagnostics") or {}
    sector_only = audit.get("sectorOnlyNativeEquivalent") or {}
    categories = {
        row.get("category"): row for row in audit.get("radialMomentCategories") or []
    }
    ok = (
        len(rows) == 8
        and abs(float(audit.get("sectorRepeatCount") or 0.0) - 3.0) < 1.0e-9
        and manual.get("nativePressureRatioMatchesSectorRepeat") is True
        and 2.8 < float(manual.get("nativePressureMomentToManualSectorRatio") or 0.0) < 3.2
        and float(sector_only.get("torqueVsOpenProp") or 0.0) > 9.0
        and float(diagnostics.get("midpointBeyondNominalRadiusMomentSharePct") or 0.0) > 50.0
        and float(diagnostics.get("fullyBeyondNominalRadiusMomentSharePct") or 0.0) > 30.0
        and float(diagnostics.get("maxPressureBinRadiusOverPropRadius") or 0.0) > 1.2
        and "beyond_nominal_radius_by_midpoint" in categories
        and "hub_or_root" in categories
    )
    add_check(
        checks,
        "sector_pressure_scaling_audit",
        ok,
        "Sector pressure/coefficient audit confirms 3x periodic scaling does not explain the high torque.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "manualSurfacePressureIntegration": manual,
            "sectorOnlyNativeEquivalent": sector_only,
            "diagnostics": diagnostics,
            "categories": categories,
        },
    )


def test_sector_wall_isolation_probe(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_WALL_ISOLATION_PROBE_20260524.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_WALL_ISOLATION_PROBE_20260524.json"
    rows = load_csv(csv_path)
    probe = load_json(json_path)
    diagnostics = probe.get("diagnostics") or {}
    categories = {
        row.get("name"): row
        for row in (probe.get("categoryRows") or []) + (probe.get("rollupRows") or [])
    }
    all_wall = categories.get("all_wall") or {}
    strict = categories.get("blade_hub_strict") or {}
    with_tip = categories.get("blade_hub_with_tip_band") or {}
    artifact = categories.get("rotor_boundary_or_artifact_candidate") or {}
    outer = categories.get("rotor_outer_cylinder_candidate") or {}
    axial = categories.get("rotor_axial_cap_candidate") or {}
    ok = (
        probe.get("success") is True
        and int(probe.get("processorCount") or 0) == 6
        and len(rows) == 13
        and abs(float(diagnostics.get("sectorRepeatCount") or 0.0) - 3.0) < 1.0e-9
        and int(diagnostics.get("selectedPressureNormalSign") or 0) == 1
        and float(diagnostics.get("rotorBoundaryArtifactMomentShareOfAllPct") or 0.0) > 70.0
        and float(diagnostics.get("beyondNominalRadiusMomentShareOfAllPct") or 0.0) > 45.0
        and float(diagnostics.get("allWallFullEquivalentTorqueVsOpenProp") or 0.0) > 25.0
        and float(diagnostics.get("strictBladeHubFullEquivalentTorqueVsOpenProp") or 0.0) < 7.0
        and abs(as_float(strict.get("fullEquivalentPressureMomentXNm")) or 0.0) < abs(as_float(all_wall.get("fullEquivalentPressureMomentXNm")) or 0.0)
        and abs(as_float(with_tip.get("fullEquivalentPressureMomentXNm")) or 0.0) < abs(as_float(all_wall.get("fullEquivalentPressureMomentXNm")) or 0.0)
        and int(float(artifact.get("faceCount") or 0.0)) > 0
        and int(float(outer.get("faceCount") or 0.0)) > 0
        and int(float(axial.get("faceCount") or 0.0)) > 0
    )
    add_check(
        checks,
        "sector_wall_isolation_probe",
        ok,
        "Zero-iteration wall probe isolates blade/hub pressure torque from rotor boundary/cap artifacts.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "diagnostics": diagnostics,
            "allWall": all_wall,
            "bladeHubStrict": strict,
            "bladeHubWithTipBand": with_tip,
            "artifact": artifact,
            "outerCylinder": outer,
            "axialCap": axial,
        },
    )


def test_sector_solid_label_domain(repo_root, checks):
    summary_path = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_sector_periodic_120_solidlabels_20260524_0101"
        / "op_0057_side_named_openwater_domain_summary.json"
    )
    summary = load_json(summary_path)
    sector = summary.get("sector") or {}
    kept_labels = [str(label) for label in sector.get("keptCutLabels") or []]
    prop_solids = summary.get("propSolidBodies") or []
    prop_names = {str(row.get("name")) for row in prop_solids}
    valid_prop_solids = [
        row
        for row in prop_solids
        if (row.get("shape") or {}).get("isValid") is True
        and int((row.get("shape") or {}).get("solids") or 0) == 1
        and int((row.get("shape") or {}).get("faces") or 0) >= 5
        and float((row.get("shape") or {}).get("volume") or 0.0) > 0.0
    ]
    ok = (
        summary.get("success") is True
        and summary.get("domainMode") == "sector_periodic_cutout"
        and summary.get("includePropSolidBodies") is True
        and abs(float(sector.get("angleDeg") or 0.0) - 120.0) < 1.0e-9
        and kept_labels == ["blade_01_side_split", "hub"]
        and prop_names == {"prop_solid_blade_01_side_split", "prop_solid_hub"}
        and len(valid_prop_solids) == 2
        and int((summary.get("rotatingFluid") or {}).get("faces") or 0) >= 100
        and int((summary.get("stationaryFluid") or {}).get("faces") or 0) >= 8
    )
    add_check(
        checks,
        "sector_solid_label_domain",
        ok,
        "Solid-label sector STEP preserves separate prop solid bodies for stable Fluent wall selection.",
        {
            "summaryPath": str(summary_path),
            "keptCutLabels": kept_labels,
            "propSolidBodies": prop_solids,
            "rotatingFluid": summary.get("rotatingFluid"),
            "stationaryFluid": summary.get("stationaryFluid"),
        },
    )


def test_sector_solid_label_boundary_layer_mesh(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_sector_periodic120_solidlabels_g45_blprop3fh010_v160_voidsetup_20260524_0103"
    )
    summary = load_json(run_dir / "openprop_pyfluent_step_summary.json")
    run_summary = load_json(run_dir / "openprop_pyfluent_step_run_summary.json")
    metrics = mesh_transcript_metrics(run_dir)
    boundary = summary.get("boundaryLayer", {})
    boundary_scope = ((boundary.get("result") or {}).get("scope") or {})
    scoped_zones = set(boundary_scope.get("scopedZones") or [])
    describe_args = (
        summary.get("taskEvidence", {})
        .get("Describe Geometry", {})
        .get("Arguments", {})
    )
    expected_scoped = {
        "prop_solid_blade_01_side_split-solid:3290",
        "prop_solid_hub-solid:1484",
    }
    ok = (
        summary.get("success") is True
        and run_summary.get("ExitCode") == 0
        and run_summary.get("TimedOut") is False
        and summary.get("importSuccess") is True
        and summary.get("surfaceMeshSuccess") is True
        and summary.get("volumeMeshSuccess") is True
        and boundary.get("enabled") is True
        and int(boundary.get("count") or 0) == 3
        and abs(float(boundary.get("firstHeight") or 0.0) - 0.1) < 1.0e-9
        and scoped_zones == expected_scoped
        and describe_args.get("SetupType") == "The geometry consists of both fluid and solid regions and/or voids"
        and metrics["cellZones"] == 4
        and metrics["cellCount"] > 400_000
        and metrics["minOrthogonalQuality"] >= 0.20
        and metrics["stairStepLocations"] <= 2
        and int(summary.get("volumeMeshBytes") or 0) > 50_000_000
    )
    add_check(
        checks,
        "sector_solid_label_boundary_layer_mesh",
        ok,
        "Solid-label sector STEP passes the PyFluent BL mesh gate with prisms scoped to prop solid walls.",
        {
            "runDir": str(run_dir),
            "runSummary": run_summary,
            "meshMetrics": metrics,
            "boundaryLayer": boundary,
            "describeArgs": describe_args,
            "volumeMeshBytes": summary.get("volumeMeshBytes"),
        },
    )


def test_sector_solid_label_mrf_smoke(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_sector_periodic120_solidlabels_it25_20260524_0110"
    )
    summary = load_json(run_dir / "openprop_pyfluent_mrf_summary.json")
    reports = summary.get("reports") or {}
    boundary_map = summary.get("boundaryZoneMap") or {}
    selection = boundary_map.get("selectionEvidence") or {}
    prop_walls = boundary_map.get("propWalls") or []
    coefficients = reports.get("coefficients") or {}
    loading = reports.get("loadingHealth") or {}
    y_plus = loading.get("yPlus") or {}
    ok = (
        summary.get("success") is True
        and int(summary.get("processorCount") or 0) == 6
        and int(summary.get("iterations") or 0) == 25
        and boundary_map.get("domainTopology") == "sector_periodic"
        and selection.get("propWallSelectionMode") == "prop_solid_named_walls"
        and "rotating_fluid-solid:1" in (selection.get("rotatingDomainWallCandidates") or [])
        and len(prop_walls) >= 4
        and all(str(name).startswith("prop_solid") for name in prop_walls)
        and 40.0 < abs(float((reports.get("force") or [0.0])[0])) < 80.0
        and 4.0 < abs(float(reports.get("momentXNm") or 0.0)) < 5.5
        and 0.5 < float(coefficients.get("absKTFromFx") or 0.0) < 0.8
        and 0.10 < float(coefficients.get("absKQFromMx") or 0.0) < 0.16
        and float(reports.get("massFlowImbalancePctOfInlet") or 999.0) < 0.01
        and 20.0 < float(y_plus.get("areaWeightedMean") or 0.0) < 40.0
        and float(y_plus.get("max") or 999.0) < 150.0
    )
    add_check(
        checks,
        "sector_solid_label_mrf_smoke",
        ok,
        "Solid-label sector MRF smoke uses named prop walls and removes the previous cap/outer-wall loading error.",
        {
            "runDir": str(run_dir),
            "boundaryZoneMap": boundary_map,
            "force": reports.get("force"),
            "momentXNm": reports.get("momentXNm"),
            "coefficients": coefficients,
            "massFlowImbalancePctOfInlet": reports.get("massFlowImbalancePctOfInlet"),
            "yPlus": y_plus,
        },
    )


def test_sector_solid_label_wall_isolation_probe(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_WALL_ISOLATION_PROBE_IT25_20260524.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_WALL_ISOLATION_PROBE_IT25_20260524.json"
    rows = load_csv(csv_path)
    probe = load_json(json_path)
    diagnostics = probe.get("diagnostics") or {}
    selected = [str(name) for name in probe.get("selectedWallSurfaces") or []]
    categories = {
        row.get("name"): row
        for row in (probe.get("categoryRows") or []) + (probe.get("rollupRows") or [])
    }
    artifact = categories.get("rotor_boundary_or_artifact_candidate") or {}
    ok = (
        probe.get("success") is True
        and int(probe.get("processorCount") or 0) == 6
        and len(rows) == 13
        and len(selected) >= 4
        and all(name.startswith("prop_solid") for name in selected)
        and int(diagnostics.get("selectedPressureNormalSign") or 0) == 1
        and int(float(artifact.get("faceCount") or 0.0)) == 0
        and abs(float(diagnostics.get("rotorBoundaryArtifactMomentShareOfAllPct") or 0.0)) < 1.0e-9
        and abs(float(diagnostics.get("beyondNominalRadiusMomentShareOfAllPct") or 0.0)) < 0.01
        and 1.5 < float(diagnostics.get("allWallFullEquivalentTorqueVsOpenProp") or 0.0) < 2.5
        and 1.5 < float(diagnostics.get("strictBladeHubFullEquivalentTorqueVsOpenProp") or 0.0) < 2.5
        and 4.0 < abs(float(diagnostics.get("allWallFullEquivalentPressureMomentXNm") or 0.0)) < 5.0
        and 4.0 < abs(float(diagnostics.get("strictBladeHubFullEquivalentPressureMomentXNm") or 0.0)) < 5.0
        and 4.0 < abs(float(diagnostics.get("nativeMomentXNm") or 0.0)) < 5.0
        and int(diagnostics.get("faceCountFinite") or 0) > 20_000
    )
    add_check(
        checks,
        "sector_solid_label_wall_isolation_probe",
        ok,
        "Solid-label wall-isolation probe selects only prop solid walls and shows rotor cap/outer-wall contamination is removed.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "selectedWallSurfaces": selected,
            "diagnostics": diagnostics,
            "artifact": artifact,
        },
    )


def test_sector_solid_label_mrf_restart_monitor(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_MRF_MONITOR_20260524.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_MRF_MONITOR_20260524.json"
    rows = load_csv(csv_path)
    json_rows = load_json(json_path)
    final = rows[-1] if rows else {}
    torque_ratios = [as_float(row.get("torqueVsOpenProp")) for row in rows]
    torque_ratios = [value for value in torque_ratios if value is not None]
    thrust_ratios = [as_float(row.get("thrustVsOpenProp")) for row in rows]
    thrust_ratios = [value for value in thrust_ratios if value is not None]
    y_plus_max = [as_float(row.get("yPlusMax")) for row in rows]
    y_plus_max = [value for value in y_plus_max if value is not None]
    mass_imbalances = [as_float(row.get("massFlowImbalancePctOfInlet")) for row in rows]
    mass_imbalances = [value for value in mass_imbalances if value is not None]
    ok = (
        len(rows) == len(json_rows) == 7
        and rows[0].get("segment") == "initial_solidlabel_it25"
        and final.get("segment") == "restart_150_from_solidlabel_it25"
        and as_bool(final.get("success"))
        and int(float(final.get("cumulativeIteration") or 0.0)) == 175
        and int(float(final.get("processorCount") or 0.0)) == 6
        and all(row.get("propWallSelectionMode") == "prop_solid_named_walls" for row in rows)
        and max(mass_imbalances) < 0.01
        and min(torque_ratios) < 0.9
        and 1.4 < as_float(final.get("torqueVsOpenProp")) < 1.7
        and as_float(final.get("torqueVsOpenProp")) > 1.5 * min(torque_ratios)
        and as_float(final.get("thrustVsOpenProp")) > 2.0
        and max(y_plus_max) > 180.0
    )
    add_check(
        checks,
        "sector_solid_label_mrf_restart_monitor",
        ok,
        "Solid-label sector restart monitor shows clean walls but drifting/high coefficients, so it remains blocked for DOE.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "rows": len(rows),
            "final": final,
            "minTorqueVsOpenProp": min(torque_ratios) if torque_ratios else None,
            "maxTorqueVsOpenProp": max(torque_ratios) if torque_ratios else None,
            "maxThrustVsOpenProp": max(thrust_ratios) if thrust_ratios else None,
            "maxYPlus": max(y_plus_max) if y_plus_max else None,
            "maxMassImbalancePct": max(mass_imbalances) if mass_imbalances else None,
        },
    )


def test_sector_solid_label_restart_wall_isolation_probe(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_WALL_ISOLATION_PROBE_RESTART150_20260524.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_WALL_ISOLATION_PROBE_RESTART150_20260524.json"
    rows = load_csv(csv_path)
    probe = load_json(json_path)
    diagnostics = probe.get("diagnostics") or {}
    selected = [str(name) for name in probe.get("selectedWallSurfaces") or []]
    categories = {
        row.get("name"): row
        for row in (probe.get("categoryRows") or []) + (probe.get("rollupRows") or [])
    }
    artifact = categories.get("rotor_boundary_or_artifact_candidate") or {}
    ok = (
        probe.get("success") is True
        and int(probe.get("processorCount") or 0) == 6
        and len(rows) == 13
        and len(selected) >= 4
        and all(name.startswith("prop_solid") for name in selected)
        and int(float(artifact.get("faceCount") or 0.0)) == 0
        and abs(float(diagnostics.get("rotorBoundaryArtifactMomentShareOfAllPct") or 0.0)) < 1.0e-9
        and abs(float(diagnostics.get("beyondNominalRadiusMomentShareOfAllPct") or 0.0)) < 0.01
        and 1.4 < float(diagnostics.get("allWallFullEquivalentTorqueVsOpenProp") or 0.0) < 1.7
        and 1.3 < float(diagnostics.get("strictBladeHubFullEquivalentTorqueVsOpenProp") or 0.0) < 1.6
        and 3.0 < abs(float(diagnostics.get("nativeMomentXNm") or 0.0)) < 3.5
        and int(diagnostics.get("faceCountFinite") or 0) > 20_000
    )
    add_check(
        checks,
        "sector_solid_label_restart_wall_isolation_probe",
        ok,
        "Post-continuation wall probe keeps prop-solid wall isolation clean after the 150-iteration restart.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "selectedWallSurfaces": selected,
            "diagnostics": diagnostics,
            "artifact": artifact,
        },
    )


def test_sector_solid_label_dense_monitor(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_DENSE_MONITOR_20260524.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_DENSE_MONITOR_20260524.json"
    rows = load_csv(csv_path)
    json_rows = load_json(json_path)
    final = rows[-1] if rows else {}
    dense_rows = [
        row for row in rows if row.get("segment") == "restart_60_from_solidlabel_iter175_dense10"
    ]
    torque_values = [as_float(row.get("torqueVsOpenProp")) for row in dense_rows]
    thrust_values = [as_float(row.get("thrustVsOpenProp")) for row in dense_rows]
    pressure_area = [
        value
        for value in (as_float(row.get("pressureAreaWeightedPa")) for row in dense_rows)
        if value is not None
    ]
    y_plus_area = [
        value
        for value in (as_float(row.get("yPlusAreaWeighted")) for row in dense_rows)
        if value is not None
    ]
    ok = (
        len(rows) == len(json_rows) == 7
        and len(dense_rows) == 6
        and int(float(rows[0].get("cumulativeIteration") or 0.0)) == 175
        and int(float(final.get("cumulativeIteration") or 0.0)) == 235
        and int(float(final.get("processorCount") or 0.0)) == 6
        and all(row.get("propWallSelectionMode") == "prop_solid_named_walls" for row in dense_rows)
        and all(
            later > earlier
            for earlier, later in zip(torque_values, torque_values[1:])
        )
        and all(
            later >= earlier
            for earlier, later in zip(thrust_values, thrust_values[1:])
        )
        and 1.7 < as_float(final.get("torqueVsOpenProp")) < 2.0
        and as_float(final.get("thrustVsOpenProp")) > 2.5
        and as_float(final.get("massFlowImbalancePctOfInlet")) < 0.01
        and len(pressure_area) == 6
        and len(y_plus_area) == 6
        and max(y_plus_area) < 60.0
        and min(pressure_area) < -2200.0
        and as_float(final.get("bladeMomentXNm")) < -3.7
    )
    add_check(
        checks,
        "sector_solid_label_dense_monitor",
        ok,
        "Dense repaired-sector restart shows monotonic thrust/torque growth despite clean wall selection and good mass balance.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "rows": len(rows),
            "denseRows": len(dense_rows),
            "final": final,
            "torqueVsOpenProp": torque_values,
            "thrustVsOpenProp": thrust_values,
            "pressureAreaWeightedPa": pressure_area,
            "yPlusAreaWeighted": y_plus_area,
        },
    )


def test_sector_solid_label_dense_wall_isolation_probe(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_WALL_ISOLATION_PROBE_RESTART60_DENSE10_20260524.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_WALL_ISOLATION_PROBE_RESTART60_DENSE10_20260524.json"
    rows = load_csv(csv_path)
    probe = load_json(json_path)
    diagnostics = probe.get("diagnostics") or {}
    selected = [str(name) for name in probe.get("selectedWallSurfaces") or []]
    categories = {
        row.get("name"): row
        for row in (probe.get("categoryRows") or []) + (probe.get("rollupRows") or [])
    }
    artifact = categories.get("rotor_boundary_or_artifact_candidate") or {}
    ok = (
        probe.get("success") is True
        and int(probe.get("processorCount") or 0) == 6
        and len(rows) == 13
        and len(selected) >= 4
        and all(name.startswith("prop_solid") for name in selected)
        and int(float(artifact.get("faceCount") or 0.0)) == 0
        and abs(float(diagnostics.get("rotorBoundaryArtifactMomentShareOfAllPct") or 0.0)) < 1.0e-9
        and abs(float(diagnostics.get("beyondNominalRadiusMomentShareOfAllPct") or 0.0)) < 0.01
        and 1.7 < float(diagnostics.get("allWallFullEquivalentTorqueVsOpenProp") or 0.0) < 2.0
        and 1.6 < float(diagnostics.get("strictBladeHubFullEquivalentTorqueVsOpenProp") or 0.0) < 1.9
        and 3.6 < abs(float(diagnostics.get("nativeMomentXNm") or 0.0)) < 4.0
        and int(diagnostics.get("faceCountFinite") or 0) > 20_000
    )
    add_check(
        checks,
        "sector_solid_label_dense_wall_isolation_probe",
        ok,
        "Iteration-235 wall probe remains clean, confirming dense-run torque drift is not wall contamination.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "selectedWallSurfaces": selected,
            "diagnostics": diagnostics,
            "artifact": artifact,
        },
    )


def test_sector_solid_label_transient_mrf_probe(repo_root, checks):
    csv_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_TRANSIENT_MRF_PROBE_20260524.csv"
    )
    json_path = (
        repo_root
        / "plans"
        / "OPENPROP_OP0057_SECTOR_SOLIDLABEL_TRANSIENT_MRF_PROBE_20260524.json"
    )
    rows = load_csv(csv_path)
    probe = load_json(json_path)
    final = probe.get("final") or {}
    sliding_status = probe.get("slidingMeshStatus") or {}
    mesh_gate = probe.get("nonconformalMeshGate") or {}
    torque_values = [as_float(row.get("torqueVsOpenProp")) for row in rows]
    torque_values = [value for value in torque_values if value is not None]
    time_steps = [int(float(row.get("timeStep") or 0.0)) for row in rows]
    ok = (
        probe.get("status") == "pass"
        and len(rows) == len(probe.get("rows") or []) == 6
        and int(probe.get("processorCount") or 0) == 6
        and probe.get("solverTime") == "unsteady-2nd-order-bounded"
        and abs(float(probe.get("timeStepSize") or 0.0) - 0.002) < 1.0e-12
        and int(probe.get("timeStepCount") or 0) == 12
        and int(probe.get("maxIterPerStep") or 0) == 10
        and abs(float(probe.get("approxRotationDeg") or 0.0) - 18.1417) < 0.1
        and sliding_status.get("attempted") is False
        and sliding_status.get("interfaceSelectionMode") == "interior_restart"
        and "transient fixed-mesh MRF probe" in str(sliding_status.get("reason") or "")
        and mesh_gate.get("success") is False
        and mesh_gate.get("importSuccess") is True
        and mesh_gate.get("surfaceMeshSuccess") is True
        and mesh_gate.get("volumeMeshSuccess") is False
        and "nonconf_g45_v160" in str(mesh_gate.get("runDir") or "")
        and time_steps == [2, 4, 6, 8, 10, 12]
        and len(torque_values) == 6
        and min(torque_values) > 1.8
        and max(torque_values) < 1.9
        and int(float(final.get("timeStep") or 0.0)) == 12
        and 53.0 < float(final.get("forceX") or 0.0) < 54.0
        and 3.8 < abs(float(final.get("momentXNm") or 0.0)) < 3.9
        and 0.10 < float(final.get("absKQ") or 0.0) < 0.12
        and 2.6 < float(final.get("thrustVsOpenProp") or 0.0) < 2.8
        and 1.8 < float(final.get("torqueVsOpenProp") or 0.0) < 1.9
        and float(final.get("massFlowImbalancePctOfInlet") or 999.0) < 0.001
        and 53.0 < float(final.get("yPlusAreaWeighted") or 0.0) < 55.0
        and all(not as_bool(row.get("slidingMeshAttempted")) for row in rows)
    )
    add_check(
        checks,
        "sector_solid_label_transient_mrf_probe",
        ok,
        "Transient fixed-mesh MRF probe remains high-loading and records that true sliding mesh is blocked by the nonconformal mesh gate.",
        {
            "csvPath": str(csv_path),
            "jsonPath": str(json_path),
            "rows": len(rows),
            "timeSteps": time_steps,
            "final": final,
            "torqueVsOpenProp": torque_values,
            "slidingMeshStatus": sliding_status,
            "nonconformalMeshGate": mesh_gate,
        },
    )


def test_sector_nonconformal_cad_repair_diagnostics(repo_root, checks):
    fused_summary_path = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_sector_periodic_120_tegap100_fusedcut_fluidsonly_20260524_1340"
        / "op_0057_side_named_openwater_domain_summary.json"
    )
    fused_mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_sector_periodic120_tegap100_fusedcut_fluidsonly_nonconf_allfluid_g30_v150_20260524_1355"
    )
    root_clear_summary_path = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_sector_periodic_120_tegap100_rootclear200_fusedcut_fluidsonly_20260524_1410"
        / "op_0057_side_named_openwater_domain_summary.json"
    )
    root_clear_mesh_dir = (
        repo_root
        / "pyfluent_step_runs"
        / "openprop_pyfluent_step_op0057_sector_periodic120_tegap100_rootclear200_fusedcut_fluidsonly_nonconf_allfluid_g30_v150_20260524_1415"
    )
    fillet_summary_path = (
        repo_root
        / "openwater_domain_runs"
        / "op_0057_sector_periodic_120_tegap100_rootfillet100_min20_fusedcut_fluidsonly_20260524_1435"
        / "op_0057_side_named_openwater_domain_summary.json"
    )

    fused = load_json(fused_summary_path)
    fused_mesh = load_json(fused_mesh_dir / "openprop_pyfluent_step_summary.json")
    fused_metrics = mesh_transcript_metrics(fused_mesh_dir)
    root_clear = load_json(root_clear_summary_path)
    root_clear_mesh = load_json(root_clear_mesh_dir / "openprop_pyfluent_step_summary.json")
    root_clear_text = "\n".join(
        path.read_text(encoding="utf-8", errors="replace")
        for path in root_clear_mesh_dir.glob("*.trn")
    )
    fillet = load_json(fillet_summary_path)
    fillet_attempts = (fillet.get("bladeRootFillet") or {}).get("attempts") or []

    ok = (
        fused.get("success") is True
        and fused.get("propCutToolMode") == "fused"
        and (fused.get("propCutFusedShape") or {}).get("isValid") is True
        and int((fused.get("propCutFusedShape") or {}).get("solids") or 0) == 1
        and fused_mesh.get("success") is False
        and fused_mesh.get("nonconformal") is True
        and fused_mesh.get("volumeMeshSuccess") is False
        and fused_mesh.get("surfaceMeshSuccess") is True
        and fused_metrics["maxSurfaceSkewness"] <= 0.80
        and root_clear.get("success") is True
        and abs(float((root_clear.get("bladeRootClearance") or {}).get("clearanceMm") or 0.0) - 2.0) < 1.0e-9
        and root_clear_mesh.get("success") is False
        and "1 voids" in root_clear_text
        and "SIGSEGV" in root_clear_text
        and (fillet.get("bladeRootFillet") or {}).get("selectedEdgeCount") == 1
        and any(str(row.get("error") or "").find("ChFi3d_Builder") >= 0 for row in fillet_attempts)
        and "Blade root fillet did not produce a valid fused cut shape" in str(fillet.get("fullPropCutoutError") or "")
    )
    add_check(
        checks,
        "sector_nonconformal_cad_repair_diagnostics",
        ok,
        "Nonconformal CAD repair diagnostics preserve the rejected root-topology evidence before Ansys-native repair.",
        {
            "fusedSummaryPath": str(fused_summary_path),
            "fusedMeshDir": str(fused_mesh_dir),
            "fusedMeshMetrics": fused_metrics,
            "rootClearSummaryPath": str(root_clear_summary_path),
            "rootClearMeshDir": str(root_clear_mesh_dir),
            "filletSummaryPath": str(fillet_summary_path),
            "filletAttempts": fillet_attempts,
        },
    )


def test_connected_side_split_mrf_smoke(repo_root, checks):
    run_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "openprop_pyfluent_mrf_op0057_connected_sidesplit_g45_bl3fh010_voidsetup_it25_interior_20260523_1617"
    )
    summary = load_json(run_dir / "openprop_pyfluent_mrf_summary.json")
    reports = summary.get("reports") or {}
    force = reports.get("force") or []
    coefficients = reports.get("coefficients") or {}
    loading = reports.get("loadingHealth") or {}
    y_plus = loading.get("yPlus") or {}
    ok = (
        summary.get("success") is True
        and int(summary.get("processorCount") or 0) == 6
        and int(summary.get("iterations") or 0) == 25
        and (summary.get("rotorStatorCoupling") or {}).get("mode") == "interior_shadow_pair"
        and len(force) >= 3
        and abs(float(force[0])) > 40.0
        and float(reports.get("momentXNm") or 0.0) > 2.5
        and float(coefficients.get("absKQFromMx") or 0.0) > 0.05
        and float(reports.get("massFlowImbalancePctOfInlet") or 999.0) < 1.0
        and 0.0 < float(y_plus.get("areaWeightedMean") or 0.0) < 20.0
        and float(y_plus.get("max") or 999.0) < 60.0
    )
    add_check(
        checks,
        "connected_side_split_mrf_smoke",
        ok,
        "Connected side-split boundary-layer mesh produces nonzero MRF loading with interior rotor/stator coupling.",
        {
            "runDir": str(run_dir),
            "rotorStatorCoupling": summary.get("rotorStatorCoupling"),
            "force": force,
            "momentXNm": reports.get("momentXNm"),
            "coefficients": coefficients,
            "massFlowImbalancePctOfInlet": reports.get("massFlowImbalancePctOfInlet"),
            "yPlus": y_plus,
        },
    )


def test_connected_side_split_mrf_restart_monitor(repo_root, checks):
    csv_path = repo_root / "plans" / "OPENPROP_OP0057_CONNECTED_SIDESPLIT_MRF_MONITOR_20260523.csv"
    json_path = repo_root / "plans" / "OPENPROP_OP0057_CONNECTED_SIDESPLIT_MRF_MONITOR_20260523.json"
    rows = load_csv(csv_path)
    json_rows = load_json(json_path)
    first_restart_rows = [
        row
        for row in rows
        if row.get("segment") == "restart_150_from_initial"
    ]
    second_restart_rows = [
        row
        for row in rows
        if row.get("segment") == "restart_150_from_restart150"
    ]
    final = rows[-1] if rows else None
    peak_abs_kq = max((as_float(row.get("absKQ")) for row in rows), default=0.0)
    has_force_sign_change = any(as_float(row.get("forceX")) > 0.0 for row in rows) and any(
        as_float(row.get("forceX")) < 0.0 for row in rows
    )
    has_moment_sign_change = any(as_float(row.get("momentXNm")) > 0.0 for row in rows) and any(
        as_float(row.get("momentXNm")) < 0.0 for row in rows
    )
    ok = (
        len(rows) == len(json_rows) == 13
        and len(first_restart_rows) == 6
        and len(second_restart_rows) == 6
        and final is not None
        and as_bool(final.get("success"))
        and as_float(final.get("cumulativeIteration")) == 325
        and 0.05 < as_float(final.get("absKQ")) < 0.10
        and as_float(final.get("massFlowImbalancePctOfInlet")) < 0.05
        and 20.0 < as_float(final.get("yPlusAreaWeighted")) < 30.0
        and peak_abs_kq > 0.5
        and has_force_sign_change
        and has_moment_sign_change
    )
    add_check(
        checks,
        "connected_side_split_mrf_restart_monitor",
        ok,
        "Connected side-split restart monitor captures completed but sign-changing MRF coefficients.",
        {
            "csvPath": str(csv_path),
            "rows": len(rows),
            "firstRestartRows": len(first_restart_rows),
            "secondRestartRows": len(second_restart_rows),
            "final": final,
            "peakAbsKQ": peak_abs_kq,
            "hasForceSignChange": has_force_sign_change,
            "hasMomentSignChange": has_moment_sign_change,
        },
    )


def test_caeses44_tip015_blade_full_prop_acceptance_gate(repo_root, checks):
    gate_path = repo_root / "plans" / "CAESES44_USER_TIP015_BLADE_FULL_PROP_ACCEPTANCE_GATE_20260530.json"
    gate = load_json(gate_path)
    checks_map = gate.get("checks") or {}
    groups = gate.get("loadGroups") or {}
    total = groups.get("totalProp") or {}
    blade = groups.get("blade") or {}
    hub = groups.get("hub") or {}
    ok = (
        gate.get("status") == "DOE_BLOCKED_HUB_AXIAL_LOAD_CONTAMINATION"
        and checks_map.get("summarySuccess") is True
        and checks_map.get("hasBladeHubGroups") is True
        and checks_map.get("massBalanceOk") is True
        and checks_map.get("totalEtaPhysical") is False
        and checks_map.get("bladeEtaPhysical") is True
        and checks_map.get("hubAxialLoadSmall") is False
        and checks_map.get("hubLowTorqueContamination") is True
        and checks_map.get("wallFunctionYplusOk") is False
        and checks_map.get("loadTrendSettled") is True
        and 1.0 < as_float(total.get("absEta0")) < 1.02
        and 0.80 < as_float(blade.get("absEta0")) < 0.90
        and as_float(hub.get("thrustSharePct")) > 10.0
        and as_float(hub.get("torqueSharePct")) < 2.0
    )
    add_check(
        checks,
        "caeses44_tip015_blade_full_prop_acceptance_gate",
        ok,
        "Current TIP0.15 blade/full-prop gate blocks DOE because hub axial load contaminates full-prop coefficients.",
        {
            "gatePath": str(gate_path),
            "status": gate.get("status"),
            "checks": checks_map,
            "total": total,
            "blade": blade,
            "hub": hub,
        },
    )


def test_caeses44_tip015_hub_face_pressure_audit(repo_root, checks):
    audit_dir = (
        repo_root
        / "pyfluent_mrf_runs"
        / "caeses44_user_tip015_hub_face_pressure_audit_20260530_004"
    )
    summary_path = audit_dir / "openprop_hub_face_pressure_audit_summary.json"
    rows_path = audit_dir / "openprop_hub_face_pressure_audit_rows.csv"
    summary = load_json(summary_path)
    rows = load_csv(rows_path)
    by_key = {(row.get("rowType"), row.get("name")): row for row in rows}
    native = summary.get("nativeFluentReductions") or {}
    axial_abs = by_key.get(("normal_orientation_band", "axial_faces_abs"), {})
    axial_minus = by_key.get(("normal_orientation_band", "axial_face_minus_x"), {})
    axial_plus = by_key.get(("normal_orientation_band", "axial_face_plus_x"), {})
    bore = by_key.get(("normal_orientation_band", "radial_inner_bore_faces"), {})
    outer = by_key.get(("normal_orientation_band", "radial_outer_faces"), {})
    oblique = by_key.get(("normal_orientation_band", "oblique_or_blend_faces"), {})
    script_text = (repo_root / "tools" / "run-openprop-axial-pressure-force-audit.py").read_text(
        encoding="utf-8"
    )
    ok = (
        summary.get("success") is True
        and summary.get("propWallsUsed") == ["rotating_fluid-solid:16:003"]
        and 2500.0 < as_float((native.get("pressureForceN") or [None])[0]) < 2600.0
        and 2500.0 < as_float((native.get("totalForceN") or [None])[0]) < 2650.0
        and as_float(axial_abs.get("absPressureForceXShareOfNativePct")) > 100.0
        and as_float(axial_minus.get("pressureForceXShareOfNativePct")) > 80.0
        and 10.0 < as_float(axial_plus.get("pressureForceXShareOfNativePct")) < 25.0
        and abs(as_float(bore.get("pressureForceXShareOfNativePct"))) < 5.0
        and abs(as_float(outer.get("pressureForceXShareOfNativePct"))) < 5.0
        and abs(as_float(oblique.get("pressureForceXShareOfNativePct"))) < 2.0
        and "--normal-component-threshold" in script_text
        and 'default=None' in script_text
    )
    add_check(
        checks,
        "caeses44_tip015_hub_face_pressure_audit",
        ok,
        "Current TIP0.15 hub-face audit identifies flat axial hub faces as the hub axial-load contaminant.",
        {
            "summaryPath": str(summary_path),
            "rowsPath": str(rows_path),
            "native": native,
            "axialFacesAbs": axial_abs,
            "axialMinusX": axial_minus,
            "axialPlusX": axial_plus,
            "bore": bore,
            "outer": outer,
            "oblique": oblique,
        },
    )


def test_caeses44_tip015_hub_face_exclusion_gate(repo_root, checks):
    gate_path = repo_root / "plans" / "CAESES44_USER_TIP015_HUB_FACE_EXCLUSION_GATE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_HUB_FACE_EXCLUSION_GATE_20260530.csv"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_HUB_FACE_EXCLUSION_GATE_20260530.md"
    gate = load_json(gate_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    accounting = gate.get("loadAccounting") or {}
    checks_map = gate.get("checks") or {}
    adjusted = accounting.get("propMinusFlatHubAxialFaces") or {}
    residual = accounting.get("hubResidualAfterFlatFaceExclusion") or {}
    flat = accounting.get("flatHubAxialFaces") or {}
    text = md_path.read_text(encoding="ascii")
    ok = (
        gate.get("status") == "REPORTING_BRANCH_READY_WALL_YPLUS_BLOCKS_DOE"
        and checks_map.get("flatHubFacesDominateHubAxialLoad") is True
        and checks_map.get("adjustedEtaPhysical") is True
        and checks_map.get("hubResidualForceSmall") is True
        and checks_map.get("wallFunctionYplusOk") is False
        and 0.83 < as_float(adjusted.get("absEta0")) < 0.86
        and 0.98 < as_float(adjusted.get("absKT")) < 1.01
        and abs(as_float(residual.get("forceX_N"))) < 60.0
        and as_float(accounting.get("hubResidualShareOfAdjustedFxPct")) < 0.5
        and as_float(accounting.get("flatHubAxialFaceMomentShareOfTotalMomentPct")) < 0.01
        and as_float(flat.get("forceX_N")) > 2600.0
        and ("normalPlusXFlatFace" in gate.get("hubFaceClasses", {}))
        and ("normalMinusXFlatFace" in gate.get("hubFaceClasses", {}))
        and row_map.get(("derived_metric", "prop_minus_flat_hub_axial_faces"), {}).get("status")
        == "REPORTING_BRANCH_READY_WALL_YPLUS_BLOCKS_DOE"
        and "not a final DOE metric" in text
    )
    add_check(
        checks,
        "caeses44_tip015_hub_face_exclusion_gate",
        ok,
        "Current TIP0.15 reporting branch produces a physical flat-hub-face-excluded diagnostic metric but keeps DOE blocked on y+.",
        {
            "gatePath": str(gate_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "checks": checks_map,
            "adjusted": adjusted,
            "residual": residual,
            "flatHubAxialFaces": flat,
        },
    )


def test_caeses44_tip015_outboard_gearcase_nosecone_branch(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_OUTBOARD_GEARCASE_NOSECONE_BRANCH_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_OUTBOARD_GEARCASE_NOSECONE_BRANCH_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_OUTBOARD_GEARCASE_NOSECONE_BRANCH_20260530.csv"
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    parameters = {row.get("name") for row in gate.get("recommendedParameters", [])}
    surface_groups = {row.get("name"): row for row in gate.get("surfaceGroups", [])}
    gate_names = {row.get("name") for row in gate.get("acceptanceGates", [])}
    required_parameters = {
        "GEARCASE_ENABLE",
        "GEARCASE_BULLET_RADIUS",
        "GEARCASE_NOSE_LENGTH",
        "GEARCASE_TIP_RADIUS",
        "GEARCASE_BLEND_RADIUS",
        "HUB_AFT_ROUNDING",
        "TIP_PARAMETER",
    }
    required_gates = {
        "caeses_source_readback",
        "step_sat_topology",
        "wall_group_recovery",
        "mrf_motion_accounting",
        "short_mrf_screen",
        "wall_function_or_wall_resolved_mesh",
    }
    ok = (
        gate.get("status") == "PHYSICAL_GEARCASE_NOSECONE_BRANCH_PREFERRED"
        and gate.get("geometryMaster") == "CAESES 4.4"
        and gate.get("doeStatus") == "BLOCKED_UNTIL_GEOMETRY_AND_MESH_GATES_PASS"
        and gate.get("axisConvention", {}).get("upstreamFairingDirectionInCaeses") == "-Z"
        and required_parameters.issubset(parameters)
        and required_gates.issubset(gate_names)
        and surface_groups.get("gearcase_wall", {}).get("motion") == "stationary"
        and surface_groups.get("prop_blade_wall", {}).get("motion") == "rotating"
        and surface_groups.get("prop_hub_wall", {}).get("motion") == "rotating"
        and row_map.get(("surface_group", "gearcase_wall"), {}).get("startingValue") == "stationary"
        and row_map.get(("gate", "mrf_motion_accounting"), {}).get("status") == "required"
        and "stationary fairing/gearcase should live in the stationary fluid region" in text
        and "not included in shaft torque" in text
        and "not a final DOE objective" in text
    )
    add_check(
        checks,
        "caeses44_tip015_outboard_gearcase_nosecone_branch",
        ok,
        "Current TIP0.15 geometry branch captures a CAESES-native outboard nose-cone/gearcase plan with separated rotating and stationary CFD reporting groups.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "parameters": sorted(parameters),
            "surfaceGroups": surface_groups,
            "gateNames": sorted(gate_names),
        },
    )


def test_caeses44_tip015_smooth_nosecone_recipe(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_RECIPE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_RECIPE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_RECIPE_20260530.csv"
    template_path = repo_root / "tools" / "caeses44-gearcase-nosecone-create-template.fsc"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    text = md_path.read_text(encoding="ascii")
    template = template_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    parameters = {row.get("name") for row in gate.get("recommendedParameters", [])}
    required_parameters = {
        "GEARCASE_ENABLE",
        "GEARCASE_BULLET_RADIUS",
        "GEARCASE_NOSE_LENGTH",
        "GEARCASE_TIP_RADIUS",
        "GEARCASE_BLEND_RADIUS",
        "TIP_PARAMETER",
    }
    acceptance_gates = set(gate.get("acceptanceGates") or [])
    ok = (
        gate.get("status") == "SMOOTH_NOSECONE_RECIPE_READY_NOT_APPLIED"
        and gate.get("geometryMaster") == "CAESES 4.4"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("doeStatus") == "BLOCKED_UNTIL_NOSECONE_OBJECT_DOMAIN_MESH_MRF_GATES_PASS"
        and gate.get("axisConvention", {}).get("upstreamFairingDirectionInCaeses") == "-Z"
        and required_parameters.issubset(parameters)
        and "object_path_probe_exports_gearcase_final_step" in acceptance_gates
        and row_map.get(("object_path", "|02_solid|gearcase_final"), {}).get("status")
        == "preferred"
        and row_map.get(("object_path", "|02_solid|final"), {}).get("status")
        == "diagnostic_only"
        and row_map.get(("surface_group", "gearcase_wall"), {}).get("startingValue")
        == "stationary"
        and row_map.get(("gate", "signed_mrf_reporting"), {}).get("status") == "required"
        and "|02_solid|gearcase_final.exportStep(\"gearcase_final.step\")" in template
        and "|02_solid|final.exportStep(\"propeller_final.step\")" in template
        and "GEARCASE_BLEND_LENGTH" in template
        and "Direct revSurface STEP/SAT/IGES export is diagnostic only" in template
        and "fbrepsolidfromintersections gearcase_sfi" in template
        and "Surface of Revolution" in text
        and "BRep colors/custom names transfer through STEP/IGES" in text
        and "not included in shaft torque" in text
        and "TIP0.15 Smooth Nose-Cone Recipe" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_smooth_nosecone_recipe",
        ok,
        "Smooth outboard nose-cone recipe defines the CAESES object path, parameters, stationary wall accounting, and export gate before CFD.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "templatePath": str(template_path),
            "status": gate.get("status"),
            "parameters": sorted(parameters),
            "acceptanceGates": sorted(acceptance_gates),
        },
    )


def test_caeses44_tip015_smooth_nosecone_gui_runbook(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_GUI_RUNBOOK_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_GUI_RUNBOOK_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_GUI_RUNBOOK_20260530.csv"
    template_path = repo_root / "tools" / "caeses44-gearcase-nosecone-create-template.fsc"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    text = md_path.read_text(encoding="ascii")
    template = template_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    parameters = {row.get("name"): row.get("value") for row in gate.get("parameters", [])}
    gui_steps = set(gate.get("guiSteps") or [])
    post_save_gates = set(gate.get("postSaveGates") or [])
    visual_acceptance = set(gate.get("visualAcceptance") or [])
    ok = (
        gate.get("status") == "SMOOTH_NOSECONE_GUI_RUNBOOK_READY_NOT_APPLIED"
        and gate.get("geometryMaster") == "CAESES 4.4"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("requiredPropObjectPath") == "|02_solid|final"
        and gate.get("manualOnly") is True
        and gate.get("scriptedFdbMutation") is False
        and gate.get("doeStatus") == "BLOCKED_UNTIL_MANUAL_NOSECONE_EDIT_AND_GATES_PASS"
        and gate.get("axisConvention", {}).get("upstreamFairingDirectionInCaeses") == "-Z"
        and parameters.get("GEARCASE_BULLET_RADIUS") == "RADIUS * RADIUS_HUB_NORMALIZED"
        and parameters.get("GEARCASE_NOSE_LENGTH") == "2.5 * GEARCASE_BULLET_RADIUS"
        and "Create nose_surface as Surface of Revolution" in gui_steps
        and "Create gearcase_solid BRep" in gui_steps
        and "Expose |02_solid|gearcase_final" in gui_steps
        and "tools/invoke-caeses44-object-path-probe.ps1" in post_save_gates
        and "tools/invoke-caeses44-gearcase-domain-gate.ps1" in post_save_gates
        and "gearcase_final selectable separately from |02_solid|final" in visual_acceptance
        and row_map.get(("object_path", "|02_solid|gearcase_final"), {}).get("status")
        == "preferred"
        and row_map.get(("gui_step", "revolve_surface"), {}).get("value") == "nose_surface"
        and row_map.get(("gate", "wall_recovery"), {}).get("value") == "gearcase_wall"
        and "CAD > parameters > parameter" in text
        and "CAD > Scope" in text
        and "Surface of Revolution" in text
        and "Do not substitute `|02_solid|hub` or `|02_solid|final`" in text
        and "|02_solid|gearcase_final.exportStep(\"gearcase_final.step\")" in template
        and "TIP0.15 Smooth Nose-Cone GUI Runbook" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_smooth_nosecone_gui_runbook",
        ok,
        "Manual CAESES 4.4 smooth nose-cone GUI runbook is tied to native parameters, separate object paths, and post-save ANSYS gates.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "parameters": parameters,
            "guiSteps": sorted(gui_steps),
            "postSaveGates": sorted(post_save_gates),
        },
    )


def test_caeses44_tip015_gearcase_final_gui_exposure_checklist(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    parameter_values = {item.get("name"): item.get("value") for item in gate.get("parameterTargets") or []}
    object_targets = set(gate.get("objectTreeTargets") or [])
    minimal_path = set(gate.get("minimalExposurePath") or [])
    compact_path = set(gate.get("compactClickPath") or [])
    readback = set(gate.get("readbackCommands") or [])
    rejected = set(gate.get("doNotUseAsGearcase") or [])
    acceptance = set(gate.get("acceptanceGates") or [])
    ok = (
        gate.get("status") == "GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_READY_NOT_APPLIED"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("requiredPropObjectPath") == "|02_solid|final"
        and gate.get("branchType") == "outboard_stationary_gearcase"
        and gate.get("manualGuiEditRequired") is True
        and gate.get("scriptedFdbMutation") is False
        and parameter_values.get("GEARCASE_BULLET_RADIUS") == "RADIUS * RADIUS_HUB_NORMALIZED"
        and parameter_values.get("GEARCASE_NOSE_LENGTH") == "2.5 * GEARCASE_BULLET_RADIUS"
        and parameter_values.get("GEARCASE_TIP_RADIUS") == "5"
        and parameter_values.get("GEARCASE_BLEND_RADIUS") == "7.5"
        and "|02_solid|gearcase" in object_targets
        and "|02_solid|gearcase|gearcase_solid" in object_targets
        and "|02_solid|gearcase_final" in object_targets
        and "Expose final output as |02_solid|gearcase_final" in minimal_path
        and "Confirm |02_solid|final remains rotating propeller only" in minimal_path
        and "Create |02_solid|gearcase scope" in compact_path
        and "Blend/cap flat hub face and center bore as one external fairing branch" in compact_path
        and "Save and close CAESES before object-path probe" in compact_path
        and '|02_solid|gearcase_final.exportStep("gearcase_final.step")' in readback
        and '|02_solid|gearcase_final.exportSat("gearcase_final.sat")' in readback
        and '|02_solid|final.exportSat("propeller_final.sat")' in readback
        and {"|02_solid|hub", "|02_solid|final"}.issubset(rejected)
        and "object_path_probe_exports_dedicated_gearcase_final" in acceptance
        and "stationary_only_domain_gate_passes" in acceptance
        and "fluent_wall_recovery_contains_gearcase_wall" in acceptance
        and row_map.get(("object_path", "|02_solid|gearcase_final"), {}).get("status") == "preferred"
        and row_map.get(("object_path", "|02_solid|hub"), {}).get("status") == "rejected"
        and row_map.get(("quick_step", "existing_fairing_expose"), {}).get("status") == "preferred"
        and row_map.get(("quick_step", "compact_brep_expose"), {}).get("status") == "required"
        and row_map.get(("quick_step", "save_close"), {}).get("status") == "required"
        and row_map.get(("visual_check", "bore_branch_explicit"), {}).get("status") == "required"
        and row_map.get(("readback", "gearcase_final_sat"), {}).get("status") == "required"
        and row_map.get(("decision", "DOE_RSO"), {}).get("status") == "blocked"
        and "current hub has a flat face and central bore" in text
        and "Shortest Path If The Fairing Already Exists" in text
        and "Compact Click Path" in text
        and "Do not union `gearcase_final` into `|02_solid|final`" in text
        and "through-hub exhaust branch" in text
        and "GEARCASE_FINAL_GUI_EXPOSURE_CHECKLIST_20260530" in workflow
        and "stationary appendage/wall group named `gearcase_wall`" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_final_gui_exposure_checklist",
        ok,
        "Focused CAESES GUI checklist exposes a separate stationary gearcase_final body for ANSYS, without using the rotating hub/final prop object.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "preferredObjectPath": gate.get("preferredObjectPath"),
            "parameterTargets": parameter_values,
            "objectTreeTargets": sorted(object_targets),
            "minimalExposurePath": sorted(minimal_path),
            "compactClickPath": sorted(compact_path),
            "acceptanceGates": sorted(acceptance),
        },
    )


def test_caeses44_tip015_smooth_nosecone_postsave_gate(repo_root, checks):
    script_path = repo_root / "tools" / "invoke-caeses44-smooth-nosecone-postsave-gate.ps1"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_POSTSAVE_GATE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_POSTSAVE_GATE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_POSTSAVE_GATE_20260530.csv"
    script = script_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("type"), row.get("name")): row for row in rows}
    candidates = set(gate.get("candidateObjectPaths") or [])
    blocks = set(gate.get("defaultBlocks") or [])
    pass_criteria = set(gate.get("passCriteria") or [])
    preflight_only = gate.get("preflightOnlyMode", {})
    ok = (
        gate.get("status") == "SMOOTH_NOSECONE_POSTSAVE_GATE_READY_NOT_RUN"
        and gate.get("script") == "tools/invoke-caeses44-smooth-nosecone-postsave-gate.ps1"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("requiredPropObjectPath") == "|02_solid|final"
        and gate.get("requiredIntermediateGate") == "tools/build-caeses44-gearcase-shape-acceptance-gate.py"
        and gate.get("optionalNextGate") == "tools/invoke-caeses44-gearcase-domain-gate.ps1"
        and preflight_only.get("switch") == "-PreflightOnly"
        and preflight_only.get("readyStatus") == "PREFLIGHT_READY_NO_PROBE"
        and preflight_only.get("startsCaesesCrt") is False
        and "CAESES process still open on CFD host" in blocks
        and "propeller.pid lock file present beside the .fdb" in blocks
        and "preflight-only mode returns PREFLIGHT_READY_NO_PROBE without launching CAESES_crt.exe" in pass_criteria
        and "productionObjectPath is not |02_solid|hub and not |02_solid|final" in pass_criteria
        and "gearcase shape gate reaches SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE before domain gate" in pass_criteria
        and "domain gate is blocked with BLOCKED_SHAPE_GATE_NOT_READY when shape gate has not passed" in pass_criteria
        and "|02_solid|gearcase_final" in candidates
        and "|02_solid|final" in candidates
        and 'Get-Process -Name "CAESES*"' in script
        and "[IO.Path]::ChangeExtension(`$fdbPath, '.pid')" in script
        and "[int]$MinFileAgeSec = 10" in script
        and "[switch]$AllowOpenCaeses" in script
        and "[switch]$AllowPidFile" in script
        and "[switch]$PreflightOnly" in script
        and "[switch]$RunDomainGate" in script
        and '[string]$FreeCadCmd = ""' in script
        and "PREFLIGHT_READY_NO_PROBE" in script
        and "BLOCKED_CAESES_PROCESS_OPEN" in script
        and "BLOCKED_PID_FILE_PRESENT" in script
        and "BLOCKED_FDB_RECENTLY_MODIFIED" in script
        and "invoke-caeses44-object-path-probe.ps1" in script
        and "build-caeses44-gearcase-shape-acceptance-gate.py" in script
        and "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE" in script
        and "BLOCKED_SHAPE_GATE_NOT_READY" in script
        and "invoke-caeses44-gearcase-domain-gate.ps1" in script
        and "Stop-Process" not in script
        and row_map.get(("script", "invoke-caeses44-smooth-nosecone-postsave-gate.ps1"), {}).get("status")
        == "ready"
        and row_map.get(("preflight", "caeses_process_count"), {}).get("status")
        == "required_zero"
        and row_map.get(("preflight", "propeller.pid"), {}).get("status")
        == "required_absent"
        and row_map.get(("preflight", "fdb_age_sec"), {}).get("status")
        == "required_ge_10"
        and row_map.get(("preflight", "PreflightOnly"), {}).get("status")
        == "ready_no_probe"
        and row_map.get(("candidate", "|02_solid|gearcase_final"), {}).get("status")
        == "preferred"
        and row_map.get(("candidate", "|02_solid|final"), {}).get("status")
        == "diagnostic_only"
        and row_map.get(("gate", "build-caeses44-gearcase-shape-acceptance-gate.py"), {}).get("status")
        == "required_before_domain"
        and "It does not call `Stop-Process`" in text
        and "does not consume a CAESES batch license" in text
        and "Readiness check without launching CAESES batch" in text
        and "shape acceptance gate before any stationary-domain gate" in text
        and "stationary wall named `gearcase_wall`" in text
        and "DOE/RSO remains blocked" in text
        and "object-path, shape, domain" in gate.get("industryDecision", "")
    )
    add_check(
        checks,
        "caeses44_tip015_smooth_nosecone_postsave_gate",
        ok,
        "Post-save gate blocks unsafe CAESES sessions and only probes the user-created smooth nose-cone/gearcase object after the .fdb is stable.",
        {
            "scriptPath": str(script_path),
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "defaultBlocks": sorted(blocks),
            "preflightOnlyMode": preflight_only,
            "candidateObjectPaths": sorted(candidates),
        },
    )


def test_caeses44_tip015_smooth_nosecone_preflight_run(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_PREFLIGHT_RUN_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_PREFLIGHT_RUN_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_PREFLIGHT_RUN_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    run_summary_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_smooth_nosecone_preflight_20260530_001"
        / "smooth_nosecone_postsave_summary.json"
    )
    run_csv_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_smooth_nosecone_preflight_20260530_001"
        / "smooth_nosecone_postsave_summary.csv"
    )
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    run_rows = load_csv(run_csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    run_row_map = {(row.get("type"), row.get("name")): row for row in run_rows}
    ok = (
        gate.get("status") == "PREFLIGHT_READY_NO_PROBE"
        and gate.get("preflightOnly") is True
        and gate.get("startedCaesesCrt") is False
        and gate.get("startedAnsys") is False
        and gate.get("startedFluent") is False
        and gate.get("propFdbRemotePath") == "C:\\caeses\\propeller.fdb"
        and gate.get("fdbExists") is True
        and gate.get("fdbLength") == 870400
        and gate.get("fdbLastWriteTimeUtc") == "2026-05-27T04:39:12"
        and gate.get("pidExists") is False
        and gate.get("caesesProcessCount") == 0
        and gate.get("probeStatus") == "NOT_RUN_PREFLIGHT_ONLY"
        and gate.get("domainGateStatus") == "NOT_RUN_PREFLIGHT_ONLY"
        and gate.get("geometryStatus") == "NOT_PROVEN_BY_PREFLIGHT"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("doeStatus") == "BLOCKED_UNTIL_GEARCASE_FINAL_EXPORT_AND_CFD_GATES_PASS"
        and run_summary.get("status") == "PREFLIGHT_READY_NO_PROBE"
        and run_summary.get("preflightOnly") is True
        and run_summary.get("probe") is None
        and run_summary.get("domainGate") is None
        and run_summary.get("preflight", {}).get("fdbExists") is True
        and run_summary.get("preflight", {}).get("pidExists") is False
        and run_summary.get("preflight", {}).get("caesesProcessCount") == 0
        and row_map.get(("execution", "caeses_crt"), {}).get("status") == "not_started"
        and row_map.get(("geometry", "|02_solid|gearcase_final"), {}).get("status") == "not_proven"
        and row_map.get(("decision", "DOE_RSO"), {}).get("status") == "blocked"
        and run_row_map.get(("preflight", "fdb"), {}).get("status") == "present"
        and run_row_map.get(("preflight", "pid"), {}).get("status") == "absent"
        and run_row_map.get(("preflight", "caeses_process_count"), {}).get("status") == "clear"
        and "does not prove that `|02_solid|gearcase_final` exists" in text
        and "readiness evidence only" in text
        and "TIP0.15 Smooth Nose-Cone Preflight Run" in workflow
        and "safe to probe from a lock/license perspective" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_smooth_nosecone_preflight_run",
        ok,
        "License-safe preflight proves the CAESES file is closed/stable without launching CAESES batch, but does not prove gearcase_final geometry exists.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "runSummaryPath": str(run_summary_path),
            "status": gate.get("status"),
            "fdbLastWriteTimeUtc": gate.get("fdbLastWriteTimeUtc"),
            "geometryStatus": gate.get("geometryStatus"),
        },
    )


def test_caeses44_tip015_gearcase_handoff_runner(repo_root, checks):
    script_path = repo_root / "tools" / "invoke-caeses44-gearcase-handoff-runner.ps1"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_HANDOFF_RUNNER_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_HANDOFF_RUNNER_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_HANDOFF_RUNNER_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    statuses = set(gate.get("statuses") or [])
    candidates = set(gate.get("candidateObjectPaths") or [])
    rejected = set(gate.get("rejectedProductionObjectPaths") or [])
    ok = (
        gate.get("status") == "GEARCASE_HANDOFF_RUNNER_READY_NOT_RUN"
        and gate.get("script") == "tools/invoke-caeses44-gearcase-handoff-runner.ps1"
        and gate.get("defaultMode") == "preflight_only"
        and gate.get("requiresRunProbeForCaesesBatch") is True
        and gate.get("skipsUnchangedFdbAfterBlockedProbe") is True
        and gate.get("skipProbeIfFdbUnchangedSinceUtc") == "2026-05-27T04:39:12"
        and gate.get("forceProbeOverride") == "-ForceProbeUnchangedFdb"
        and gate.get("runDomainGateRequiresRunProbe") is True
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and {"|02_solid|hub", "|02_solid|final"}.issubset(rejected)
        and "|02_solid|gearcase_final" in candidates
        and "|02_solid|final" in candidates
        and {
            "BLOCKED_PREFLIGHT",
            "BLOCKED_PREFLIGHT_RECHECK",
            "PREFLIGHT_READY_WAITING_FOR_RUNPROBE",
            "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE",
            "GEARCASE_HANDOFF_BLOCKED_NO_DEDICATED_GEARCASE",
            "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND",
            "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_BLOCKED",
            "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_READY",
            "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_DOMAIN_BLOCKED",
            "GEARCASE_HANDOFF_DOMAIN_GATE_PASS",
        }.issubset(statuses)
        and "[switch]$RunProbe" in script
        and "[switch]$RunDomainGate" in script
        and '[string]$SkipProbeIfFdbUnchangedSinceUtc = "2026-05-27T04:39:12"' in script
        and "[switch]$ForceProbeUnchangedFdb" in script
        and "DateTimeOffset]::Parse" in script
        and "DateTimeStyles]::AssumeUniversal" in script
        and "DateTimeStyles]::AdjustToUniversal" in script
        and "[DateTime]::SpecifyKind([DateTime]::Parse" not in script
        and "ConvertTo-PowerShellSingleQuotedArg" in script
        and "-PropFdbRemotePath $quotedPropFdbRemotePath" in script
        and "-SkipProbeIfFdbUnchangedSinceUtc $quotedSkipProbeTimestamp" in script
        and '[string]$FreeCadCmd = ""' in script
        and "-RunDomainGate requires -RunProbe" in script
        and "-PreflightOnly" in script
        and "PREFLIGHT_READY_WAITING_FOR_RUNPROBE" in script
        and "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE" in script
        and "currentFdbLastWriteTimeUtc" in script
        and "requiredManualEdit" in script
        and 'preferredObjectPath = "|02_solid|gearcase_final"' in script
        and "requiredFdbNewerThanUtc = $SkipProbeIfFdbUnchangedSinceUtc" in script
        and "requiredObjectType" in script
        and "requiredWallIdentity = \"gearcase_wall\"" in script
        and "nextProbeCommand = $nextProbeCommand" in script
        and "nextDomainCommand = $nextDomainCommand" in script
        and "requiredManualEdit = $summary.requiredManualEdit" in script
        and "Do not use |02_solid|hub or |02_solid|final" in script
        and "BLOCKED_PREFLIGHT_RECHECK" in script
        and "GEARCASE_HANDOFF_BLOCKED_NO_DEDICATED_GEARCASE" in script
        and "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_BLOCKED" in script
        and "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_READY" in script
        and "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE" in script
        and "GEARCASE_HANDOFF_DOMAIN_GATE_PASS" in script
        and "Get-ShapeAcceptanceEvidence" in script
        and "shapeAcceptanceEvidence" in script
        and "centerBoreClosedAtRoot" in script
        and "rootCenterlineSolid" in script
        and "radialEnvelopeCoversHub" in script
        and "rootEndCoversHubFace" in script
        and "radiusProfileMatchesIntendedEnvelope" in script
        and "radiusProfileEnvelopeMaxAbsErrorMm" in script
        and "maxProfileEnvelopeErrorMm" in script
        and "intended_profile_envelope" in script
        and "modelFidelityClass" in script
        and "modelFidelityNotFullLowerUnit" in script
        and "shape_evidence" in script
        and "readyForDoeRso = $false" in script
        and "Stop-Process" not in script
        and row_map.get(("script", "invoke-caeses44-gearcase-handoff-runner.ps1"), {}).get("status") == "ready"
        and row_map.get(("safety", "default_mode"), {}).get("status") == "preflight_only"
        and row_map.get(("safety", "RunProbe"), {}).get("status") == "required_for_caeses_crt"
        and row_map.get(("safety", "SkipProbeIfFdbUnchangedSinceUtc"), {}).get("status") == "default_on"
        and row_map.get(("safety", "ForceProbeUnchangedFdb"), {}).get("status") == "manual_override"
        and row_map.get(("safety", "RunDomainGate"), {}).get("status") == "requires_RunProbe"
        and row_map.get(("gate", "shape_acceptance"), {}).get("status") == "required_before_domain"
        and row_map.get(("object_path", "|02_solid|gearcase_final"), {}).get("status") == "preferred"
        and row_map.get(("object_path", "|02_solid|hub"), {}).get("status") == "rejected"
        and row_map.get(("decision", "DOE_RSO"), {}).get("status") == "blocked"
        and "does not launch CAESES batch unless `-RunProbe` is explicitly supplied" in text
        and "Default mode: preflight only" in text
        and "ForceProbeUnchangedFdb" in text
        and "shape acceptance gate did not pass" in text
        and "Do not use a rotating hub or full propeller object" in text
        and "TIP0.15 Gearcase Handoff Runner" in workflow
        and "BLOCKED_SHAPE_GATE_NOT_READY" in workflow
        and "unchanged since the last no-dedicated-gearcase probe" in workflow
        and "`-RunProbe` is required before `CAESES_crt.exe` can launch" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_handoff_runner",
        ok,
        "Guarded handoff runner defaults to license-safe preflight and requires explicit RunProbe before CAESES batch/domain gating.",
        {
            "scriptPath": str(script_path),
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "statuses": sorted(statuses),
            "candidateObjectPaths": sorted(candidates),
        },
    )


def test_caeses44_tip015_gearcase_handoff_runner_preflight_run(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_HANDOFF_RUNNER_PREFLIGHT_RUN_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_HANDOFF_RUNNER_PREFLIGHT_RUN_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_HANDOFF_RUNNER_PREFLIGHT_RUN_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    run_summary_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_gearcase_handoff_preflight_20260530_001"
        / "gearcase_handoff_summary.json"
    )
    run_csv_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_gearcase_handoff_preflight_20260530_001"
        / "gearcase_handoff_summary.csv"
    )
    nested_preflight_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_gearcase_handoff_preflight_20260530_001_preflight"
        / "smooth_nosecone_postsave_summary.json"
    )
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    run_summary = load_json(run_summary_path)
    nested_summary = load_json(nested_preflight_path)
    rows = load_csv(csv_path)
    run_rows = load_csv(run_csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    run_row_map = {(row.get("type"), row.get("name")): row for row in run_rows}
    ok = (
        gate.get("status") == "PREFLIGHT_READY_WAITING_FOR_RUNPROBE"
        and gate.get("runProbe") is False
        and gate.get("runDomainGate") is False
        and gate.get("startedCaesesCrt") is False
        and gate.get("startedDomainGate") is False
        and gate.get("nestedPreflightStatus") == "PREFLIGHT_READY_NO_PROBE"
        and gate.get("propFdbRemotePath") == "C:\\caeses\\propeller.fdb"
        and gate.get("fdbExists") is True
        and gate.get("fdbLastWriteTimeUtc") == "2026-05-27T04:39:12"
        and gate.get("pidExists") is False
        and gate.get("caesesProcessCount") == 0
        and gate.get("geometryStatus") == "NOT_PROVEN_BY_PREFLIGHT"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("doeStatus") == "BLOCKED_UNTIL_GEARCASE_FINAL_EXPORT_AND_CFD_GATES_PASS"
        and run_summary.get("status") == "PREFLIGHT_READY_WAITING_FOR_RUNPROBE"
        and run_summary.get("runProbe") is False
        and run_summary.get("runDomainGate") is False
        and run_summary.get("probe") is None
        and run_summary.get("domainGate") is None
        and run_summary.get("readyForFluentMeshGate") is False
        and run_summary.get("readyForDoeRso") is False
        and run_summary.get("preflight", {}).get("status") == "PREFLIGHT_READY_NO_PROBE"
        and nested_summary.get("status") == "PREFLIGHT_READY_NO_PROBE"
        and nested_summary.get("probe") is None
        and nested_summary.get("domainGate") is None
        and row_map.get(("safety", "runProbe"), {}).get("status") == "disabled"
        and row_map.get(("safety", "runDomainGate"), {}).get("status") == "disabled"
        and row_map.get(("execution", "caeses_crt"), {}).get("status") == "not_started"
        and row_map.get(("geometry", "|02_solid|gearcase_final"), {}).get("status") == "not_proven"
        and row_map.get(("decision", "DOE_RSO"), {}).get("status") == "blocked"
        and run_row_map.get(("safety", "run_probe"), {}).get("status") == "disabled"
        and run_row_map.get(("safety", "run_domain_gate"), {}).get("status") == "disabled"
        and run_row_map.get(("preflight", "caeses_process_count"), {}).get("status") == "clear"
        and "No `-RunProbe` and no `-RunDomainGate` were used" in text
        and "does not prove `|02_solid|gearcase_final` exists" in text
        and "TIP0.15 Gearcase Handoff Runner Preflight Run" in workflow
        and "No `CAESES_crt.exe`, domain gate, ANSYS, or Fluent process was launched" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_handoff_runner_preflight_run",
        ok,
        "Live guarded runner default run proves preflight-only behavior and no CAESES batch/domain launch without RunProbe.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "runSummaryPath": str(run_summary_path),
            "status": gate.get("status"),
            "geometryStatus": gate.get("geometryStatus"),
        },
    )


def test_caeses44_tip015_smooth_nosecone_postsave_gate_run(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_POSTSAVE_GATE_RUN_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_POSTSAVE_GATE_RUN_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_SMOOTH_NOSECONE_POSTSAVE_GATE_RUN_20260530.csv"
    run_summary_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_smooth_nosecone_postsave_20260530_004_object_path_probe"
        / "object_path_probe_summary.json"
    )
    run_csv_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_smooth_nosecone_postsave_20260530_004_object_path_probe"
        / "object_path_probe_candidates.csv"
    )
    hub_step = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_smooth_nosecone_postsave_20260530_004_object_path_probe"
        / "exports"
        / "smooth_nosecone_probe_8_02_solid_hub.step"
    )
    final_step = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip015_smooth_nosecone_postsave_20260530_004_object_path_probe"
        / "exports"
        / "smooth_nosecone_probe_9_02_solid_final.step"
    )
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    run_rows = load_csv(run_csv_path)
    row_map = {(row.get("type"), row.get("name")): row for row in rows}
    run_row_map = {row.get("objectPath"): row for row in run_rows}
    ok = (
        gate.get("status") == "RAN_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT"
        and gate.get("recoveredFromRemoteOutput") is True
        and gate.get("noCaesesProcessLeftRunning") is True
        and gate.get("staleCodexObjectProbeWrappersClosed") is True
        and gate.get("dedicatedGearcaseFound") is False
        and gate.get("domainGateStatus") == "BLOCKED_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT"
        and run_summary.get("recoveredFromRemoteOutput") is True
        and run_summary.get("probeCompleted") is True
        and run_summary.get("dedicatedGearcaseFound") is False
        and run_summary.get("productionMatchingCount") == 0
        and set(run_summary.get("diagnosticExportedObjectPaths") or [])
        == {"|02_solid|hub", "|02_solid|final"}
        and hub_step.exists()
        and hub_step.stat().st_size > 1000
        and final_step.exists()
        and final_step.stat().st_size > 1000000
        and row_map.get(("candidate", "|02_solid|gearcase_final"), {}).get("status")
        == "missing"
        and row_map.get(("candidate", "|02_solid|hub"), {}).get("status")
        == "diagnostic_exported"
        and row_map.get(("gate", "gearcase_domain_gate"), {}).get("status")
        == "blocked"
        and run_row_map.get("|02_solid|gearcase_final", {}).get("localGeometryExists")
        == "False"
        and run_row_map.get("|02_solid|final", {}).get("diagnosticOnly") == "True"
        and "does not expose a dedicated stationary gearcase or nose-cone object" in text
        and "Do not pass `|02_solid|hub` or `|02_solid|final`" in text
    )
    add_check(
        checks,
        "caeses44_tip015_smooth_nosecone_postsave_gate_run",
        ok,
        "Current post-save CAESES probe output was recovered and confirms no dedicated stationary gearcase/nose-cone object exists yet.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "runSummaryPath": str(run_summary_path),
            "status": gate.get("status"),
            "diagnosticExports": gate.get("diagnosticExports"),
        },
    )


def test_caeses44_tip015_act_scope_export_contract(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_SCOPE_EXPORT_CONTRACT_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_SCOPE_EXPORT_CONTRACT_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_SCOPE_EXPORT_CONTRACT_20260530.csv"
    template_path = repo_root / "tools" / "caeses44-ansys-act-scope-export-contract.fsc"
    text = md_path.read_text(encoding="ascii")
    template = template_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("type"), row.get("name")): row for row in rows}
    identifiers = set(gate.get("requiredNamedIdentifiers") or [])
    exports = {item.get("name"): item for item in gate.get("requiredActExports") or []}
    ok = (
        gate.get("status") == "ACT_SCOPE_EXPORT_CONTRACT_READY_FOR_COMBINED_INSTALLED_SCOPE"
        and gate.get("template") == "tools/caeses44-ansys-act-scope-export-contract.fsc"
        and gate.get("doeStatus") == "BLOCKED_UNTIL_COMBINED_INSTALLED_ACT_GEOMETRY_MESH_MRF_AND_VALIDATION_PASS"
        and exports.get("installed_propeller_final.sat", {}).get("objectPath") == "|02_solid|ansys_installed_export"
        and exports.get("installed_propeller_final.sat", {}).get("status") == "required_next_scope"
        and exports.get("propeller_final.sat", {}).get("objectPath") == "|02_solid|final"
        and exports.get("propeller_final.sat", {}).get("status") == "available_sidecar"
        and exports.get("gearcase_final.sat", {}).get("objectPath") == "|02_solid|gearcase:gearcase_final"
        and exports.get("gearcase_final.sat", {}).get("status") == "available_sidecar"
        and {"prop_blade_wall", "prop_hub_wall", "gearcase_wall", "mrf_interface", "inlet", "outlet", "farfield"}.issubset(identifiers)
        and '|02_solid|ansys_installed_export.exportSat("installed_propeller_final.sat")' in template
        and '|02_solid|final.exportSat("propeller_final.sat")' in template
        and '|02_solid|final.exportStep("propeller_final.step")' in template
        and '|02_solid|gearcase:gearcase_final.exportSat("gearcase_final.sat")' in template
        and "do not use STEP-only" in template
        and "exportSat" in text
        and "STEP remains the direct PyFluent/open-water diagnostic path" in text
        and "one combined installed SAT" in text
        and row_map.get(("act_export", "installed_propeller_final.sat"), {}).get("status") == "required_next_scope"
        and row_map.get(("act_export", "propeller_final.sat"), {}).get("status") == "available_sidecar"
        and row_map.get(("act_export", "gearcase_final.sat"), {}).get("status") == "available_sidecar"
        and row_map.get(("named_identifier", "gearcase_wall"), {}).get("status") == "required"
        and row_map.get(("decision", "DOE_RSO"), {}).get("status") == "blocked"
    )
    add_check(
        checks,
        "caeses44_tip015_act_scope_export_contract",
        ok,
        "Workbench ACT handoff contract uses SAT export scopes and stable CAESES identifiers while keeping STEP as the direct Fluent diagnostic path.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "templatePath": str(template_path),
            "status": gate.get("status"),
            "requiredActExports": gate.get("requiredActExports"),
            "requiredNamedIdentifiers": sorted(identifiers),
        },
    )


def test_caeses44_tip015_act_bridge_readiness_gate(repo_root, checks):
    script_path = repo_root / "tools" / "invoke-caeses44-act-bridge-readiness-gate.ps1"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_BRIDGE_READINESS_GATE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_BRIDGE_READINESS_GATE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_BRIDGE_READINESS_GATE_20260530.csv"
    run_summary_path = (
        repo_root
        / "workbench_runs"
        / "caeses44_act_bridge_readiness_20260530_001"
        / "act_bridge_readiness_summary.json"
    )
    run_csv_path = (
        repo_root
        / "workbench_runs"
        / "caeses44_act_bridge_readiness_20260530_001"
        / "act_bridge_readiness_summary.csv"
    )
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    run_rows = load_csv(run_csv_path)
    row_map = {(row.get("type"), row.get("name")): row for row in rows}
    run_row_map = {(row.get("type"), row.get("name")): row for row in run_rows}
    live = gate.get("liveEvidence") or {}
    transfer = live.get("transferXml") or {}
    ok = (
        gate.get("status") == "ACT_BRIDGE_READY_GEARCASE_BLOCKED"
        and gate.get("script") == "tools/invoke-caeses44-act-bridge-readiness-gate.ps1"
        and gate.get("runId") == "caeses44_act_bridge_readiness_20260530_001"
        and "Use the installed CAESES Workbench ACT app as the primary bridge" in gate.get("installedExtensionDecision", "")
        and "SAT export scopes" in gate.get("geometryHandoffDecision", "")
        and live.get("caesesWbApp", {}).get("exists") is True
        and live.get("caesesWbApp", {}).get("bytes") == 530152
        and live.get("caesesTurboGridApp", {}).get("exists") is True
        and transfer.get("hasFemSetup") is True
        and transfer.get("hasTurboGeometry") is True
        and live.get("currentNativeActBridge", {}).get("exists") is True
        and live.get("sourcePropellerFdb", {}).get("exists") is True
        and live.get("caesesProcessCount") == 0
        and gate.get("gearcaseStatus")
        == "BLOCKED_UNTIL_DEDICATED_STATIONARY_GEARCASE_FINAL_EXPORT_PASSES_OBJECT_PATH_PROBE"
        and gate.get("doeStatus")
        == "BLOCKED_UNTIL_GEARCASE_DOMAIN_MESH_MRF_AND_VALIDATION_GATES_PASS"
        and run_summary.get("status") == "ACT_BRIDGE_READY_GEARCASE_BLOCKED"
        and run_summary.get("transferXml", {}).get("hasFemSetup") is True
        and run_summary.get("transferXml", {}).get("hasTurboGeometry") is True
        and run_summary.get("processEvidence", {}).get("caesesProcessCount") == 0
        and run_row_map.get(("status", "act_bridge"), {}).get("status")
        == "ACT_BRIDGE_READY_GEARCASE_BLOCKED"
        and run_row_map.get(("path", "caeses_wb_app"), {}).get("status") == "present"
        and run_row_map.get(("transfer_xml", "FEMSetup"), {}).get("status") == "present"
        and row_map.get(("decision", "installed_extension"), {}).get("status") == "primary"
        and row_map.get(("decision", "custom_act"), {}).get("status") == "fallback_only"
        and row_map.get(("gate", "gearcase"), {}).get("status") == "blocked"
        and "Start-Process" not in script
        and "CAESES_crt.exe" not in script
        and "CAESES_WB_App.wbex" in script
        and "TransferTypeDirectPropertyAccessList.xml" in script
        and "hasFemSetup" in script
        and "hasTurboGeometry" in script
        and "custom ACT fallback" in text
        and "`4`; recorded only, not closed or modified" in text
    )
    add_check(
        checks,
        "caeses44_tip015_act_bridge_readiness_gate",
        ok,
        "No-GUI readiness gate proves the installed CAESES Workbench ACT bridge is present while gearcase/DOE remain gated.",
        {
            "scriptPath": str(script_path),
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "runSummaryPath": str(run_summary_path),
            "status": gate.get("status"),
            "runStatus": run_summary.get("status"),
            "liveEvidence": live,
        },
    )


def test_caeses44_tip015_gearcase_domain_pipeline_contract(repo_root, checks):
    py_builder_path = repo_root / "tools" / "build-caeses44-openwater-domain-freecad.py"
    ps_wrapper_path = repo_root / "tools" / "build-caeses44-openwater-domain.ps1"
    label_builder_path = repo_root / "tools" / "build-caeses44-wall-partition-label-step-freecad.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_DOMAIN_PIPELINE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_DOMAIN_PIPELINE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_DOMAIN_PIPELINE_20260530.csv"
    py_builder = py_builder_path.read_text(encoding="utf-8")
    ps_wrapper = ps_wrapper_path.read_text(encoding="utf-8")
    label_builder = label_builder_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    ok = (
        gate.get("status") == "GEARCASE_DOMAIN_PIPELINE_STATIC_READY"
        and gate.get("doeStatus")
        == "BLOCKED_UNTIL_ACTUAL_GEARCASE_STEP_PASSES_TOPOLOGY_MESH_MRF_GATES"
        and gate.get("domainBuilder", {}).get("defaultGearcaseRegionMode") == "stationary_only"
        and gate.get("domainBuilder", {}).get("strictOverlapGate") is True
        and "--gearcase-step" in py_builder
        and "--gearcase-axis" in py_builder
        and "--gearcase-region-mode" in py_builder
        and "stationary_fluid_minus_gearcase" in py_builder
        and "gearcaseRotorIntersection" in py_builder
        and "gearcase_cut_from_rotating_region_requires_stationary_wall_treatment" in py_builder
        and "Stationary-only gearcase intersects the rotating MRF cylinder" in py_builder
        and "[string]$GearcaseStep" in ps_wrapper
        and "[ValidateSet(\"StationaryOnly\", \"CutBoth\")]" in ps_wrapper
        and "CAESES_GEARCASE_STEP" in ps_wrapper
        and "CAESES_INCLUDE_GEARCASE_SOLID" in ps_wrapper
        and "--gearcase-required" in label_builder
        and "gearcase_wall" in label_builder
        and "gearcase_solid" in label_builder
        and row_map.get(("gate", "stationary_only_overlap"), {}).get("status") == "required"
        and row_map.get(("gate", "fluent_wall_recovery"), {}).get("status") == "pending"
        and "stationary gearcase should not be silently left inside a rotating MRF fluid zone" in text
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_domain_pipeline_contract",
        ok,
        "CAESES TIP0.15 gearcase pipeline exposes an opt-in stationary gearcase STEP path with strict MRF-overlap handling and diagnostic gearcase wall labeling.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "domainBuilder": gate.get("domainBuilder"),
            "wrapper": gate.get("powershellWrapper"),
            "wallPartitionTool": gate.get("wallPartitionTool"),
        },
    )


def test_caeses44_tip015_gearcase_export_run_checklist(repo_root, checks):
    exporter_path = repo_root / "tools" / "invoke-caeses44-propeller-batch-export.ps1"
    gate_wrapper_path = repo_root / "tools" / "invoke-caeses44-gearcase-domain-gate.ps1"
    label_wrapper_path = repo_root / "tools" / "build-caeses44-wall-partition-label-step.ps1"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_EXPORT_RUN_CHECKLIST_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_EXPORT_RUN_CHECKLIST_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_EXPORT_RUN_CHECKLIST_20260530.csv"
    exporter = exporter_path.read_text(encoding="utf-8")
    gate_wrapper = gate_wrapper_path.read_text(encoding="utf-8")
    label_wrapper = label_wrapper_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    pass_criteria = set(gate.get("passCriteria") or [])
    ok = (
        gate.get("status") == "GEARCASE_EXPORT_GATE_READY_WAITING_FOR_ACTUAL_STEP"
        and gate.get("doeStatus")
        == "BLOCKED_UNTIL_ACTUAL_GEARCASE_STEP_DOMAIN_MESH_MRF_GATES_PASS"
        and gate.get("exporter", {}).get("newParameter") == "-ExportObjectPath"
        and gate.get("exporter", {}).get("propellerDefaultObjectPath") == "|02_solid|final"
        and gate.get("domainGate", {}).get("script")
        == "tools/invoke-caeses44-gearcase-domain-gate.ps1"
        and "domain gate status is pass" in pass_criteria
        and "wall-label summary contains gearcase_wall" in pass_criteria
        and "[string]$ExportObjectPath = \"|02_solid|final\"" in exporter
        and "exportObjectPath" in exporter
        and "Invalid exportObjectPath" in exporter
        and "EXPORT_OBJECT_PATH" in exporter
        and "[Parameter(Mandatory = $true)]" in gate_wrapper
        and "[string]$GearcaseStep" in gate_wrapper
        and "-GearcaseStep $GearcaseStep" in gate_wrapper
        and "-IncludeGearcaseSolid" in gate_wrapper
        and "-GearcaseRequired" in gate_wrapper
        and "stationary_fluid_minus_gearcase" in gate_wrapper
        and "gearcase_wall" in gate_wrapper
        and "stationaryOnlyMode" in gate_wrapper
        and "gearcaseSolidExported" in gate_wrapper
        and "gearcaseRotorOverlapWithinTolerance" in gate_wrapper
        and "gearcaseNotCutFromRotating" in gate_wrapper
        and "propHubWallFound" in gate_wrapper
        and "propBladeWallFound" in gate_wrapper
        and "mrfInterfaceFound" in gate_wrapper
        and "gearcaseWallAreaPositive" in gate_wrapper
        and "detachedLabelStepExported" in gate_wrapper
        and "gearcaseSeparatedForLoadAccounting" in gate_wrapper
        and "loadAccounting" in gate_wrapper
        and "gearcaseExcludedFromPropCoefficientSurfaces" in gate_wrapper
        and "gearcaseExcludedFromShaftTorque" in gate_wrapper
        and "readyForWorkbenchActContinuation" in gate_wrapper
        and "readyForFluentMeshGate = $false" in gate_wrapper
        and "[switch]$GearcaseRequired" in label_wrapper
        and "CAESES_GEARCASE_REQUIRED" in label_wrapper
        and row_map.get(("script", "invoke-caeses44-propeller-batch-export.ps1"), {}).get("status")
        == "updated"
        and row_map.get(("gate", "mrf_separated_reporting"), {}).get("status") == "pending"
        and "Use `StationaryOnly` first" in text
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_export_run_checklist",
        ok,
        "CAESES gearcase export/run checklist keeps prop export default intact while enabling separate gearcase object export and a chained domain/wall-label gate.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "exporter": gate.get("exporter"),
            "domainGate": gate.get("domainGate"),
            "passCriteria": sorted(pass_criteria),
        },
    )


def test_caeses44_tip015_gearcase_object_path_probe(repo_root, checks):
    script_path = repo_root / "tools" / "invoke-caeses44-object-path-probe.ps1"
    collector_path = repo_root / "tools" / "collect-caeses44-object-path-probe-run.ps1"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OBJECT_PATH_PROBE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OBJECT_PATH_PROBE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OBJECT_PATH_PROBE_20260530.csv"
    script = script_path.read_text(encoding="utf-8")
    collector = collector_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("type"), row.get("name")): row for row in rows}
    candidates = set(gate.get("defaultCandidateObjectPaths") or [])
    pass_criteria = set(gate.get("passCriteria") or [])
    direct_probe = gate.get("directCandidateProbe") or {}
    ok = (
        gate.get("status") == "GEARCASE_OBJECT_PATH_PROBE_READY_NOT_RUN"
        and gate.get("script") == "tools/invoke-caeses44-object-path-probe.ps1"
        and gate.get("nextGate") == "tools/invoke-caeses44-gearcase-domain-gate.ps1"
        and gate.get("defaultPropFdbRemotePath") == "C:\\caeses\\propeller.fdb"
        and gate.get("defaultExportFormat") == "step"
        and "|02_solid|gearcase_final" in candidates
        and "|02_solid|final" in candidates
        and "matchingCount is at least 1" in pass_criteria
        and "selected gearcase STEP is passed to tools/invoke-caeses44-gearcase-domain-gate.ps1"
        in pass_criteria
        and "direct candidate export can find |02_solid|gearcase_final even when it is not a supplier of |02_solid|final"
        in pass_criteria
        and direct_probe.get("enabled") is True
        and "|02_solid|gearcase_final" in set(direct_probe.get("productionTargets") or [])
        and set(direct_probe.get("diagnosticFallbacksOnly") or [])
        == {"|02_solid|hub", "|02_solid|final"}
        and "[string[]]$CandidateObjectPath" in script
        and "commandErrorExpectedForMissingCandidates" in script
        and "object_path_inventory.fsc" in script
        and "|02_solid|final.getSuppliers(true)" in script
        and "Test-IsDedicatedGearcaseCandidate" in script
        and "object_path_direct_" in script
        and "direct_candidate_probe" in script
        and "directProbeAttemptCount" in script
        and "directProbeCommandErrorCount" in script
        and "selectedForExport" in script
        and "discoveredObjectPaths" in script
        and "preferredObjectPath" in script
        and "finishedByReady" in script
        and "caesesCrtForcedAfterReady" in script
        and "(?m)^ready\\s*$" in script
        and script.count('echo("ready")') >= 3
        and "function Read-SharedText" in script
        and "[IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete" in script
        and "$proc.WaitForExit(`$waitMs)" in script
        and "GetProcessById([int]`$proc.Id).Kill()" in script
        and "Wait-Process -Id" not in script
        and "Invoke-CfdRemotePowerShellFileDetached" in script
        and "probe_runner.pid.json" in script
        and "remoteRunnerTimedOut" in script
        and "REMOTE_RUNNER_DID_NOT_WRITE_SUMMARY" in script
        and "probe_checkpoints.log" in script
        and "Stop-Process -Id `$runnerPid -Force" in script
        and "object_path_probe_candidates.csv" in script
        and "Copy-CfdFromRemote" in script
        and "exports" in script
        and "recoveredFromRemoteOutput" in collector
        and "dedicatedGearcaseFound" in collector
        and "Copy-CfdFromRemote" in collector
        and "Start-Process" not in collector
        and "CAESES_crt.exe" not in collector
        and row_map.get(("script", "invoke-caeses44-object-path-probe.ps1"), {}).get("status")
        == "ready"
        and row_map.get(("probe_mode", "direct_candidate_export"), {}).get("status")
        == "enabled"
        and row_map.get(("candidate", "|02_solid|gearcase_final"), {}).get("status")
        == "preferred"
        and row_map.get(("candidate", "|02_solid|final"), {}).get("status")
        == "diagnostic_only"
        and row_map.get(("gate", "invoke-caeses44-gearcase-domain-gate.ps1"), {}).get("status")
        == "pending"
        and "not the rotating full propeller object" in text
        and "DOE/RSO remains blocked" in text
        and "stationary gearcase/nose-cone CAD body" in gate.get("industryDecision", "")
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_object_path_probe",
        ok,
        "CAESES gearcase object-path probe can prove and export the user-created stationary nose-cone/gearcase object before the ANSYS domain gate.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "collectorPath": str(collector_path),
            "status": gate.get("status"),
            "script": gate.get("script"),
            "directCandidateProbe": direct_probe,
            "defaultCandidateObjectPaths": sorted(candidates),
            "passCriteria": sorted(pass_criteria),
        },
    )


def test_caeses44_tip015_gearcase_object_path_probe_run(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OBJECT_PATH_PROBE_RUN_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OBJECT_PATH_PROBE_RUN_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OBJECT_PATH_PROBE_RUN_20260530.csv"
    run_summary_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_object_path_probe_20260530_inventory_003"
        / "object_path_probe_summary.json"
    )
    run_csv_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_object_path_probe_20260530_inventory_003"
        / "object_path_probe_candidates.csv"
    )
    hub_step = (
        repo_root
        / "caeses_runs"
        / "caeses44_object_path_probe_20260530_inventory_003"
        / "exports"
        / "gearcase_object_probe_8_02_solid_hub.step"
    )
    final_step = (
        repo_root
        / "caeses_runs"
        / "caeses44_object_path_probe_20260530_inventory_003"
        / "exports"
        / "gearcase_object_probe_9_02_solid_final.step"
    )
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    run_rows = load_csv(run_csv_path)
    row_map = {(row.get("type"), row.get("name")): row for row in rows}
    run_row_map = {row.get("objectPath"): row for row in run_rows}
    ok = (
        gate.get("status") == "RAN_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT"
        and gate.get("dedicatedGearcaseFound") is False
        and gate.get("domainGateStatus")
        == "BLOCKED_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT"
        and gate.get("wrapperTimedOut") is True
        and gate.get("noCaesesProcessLeftRunning") is True
        and run_summary.get("dedicatedGearcaseFound") is False
        and run_summary.get("domainGateStatus")
        == "BLOCKED_NO_DEDICATED_GEARCASE_OR_NOSECONE_OBJECT"
        and set(run_summary.get("diagnosticExportedObjectPaths") or [])
        == {"|02_solid|hub", "|02_solid|final"}
        and hub_step.exists()
        and hub_step.stat().st_size > 1000
        and final_step.exists()
        and final_step.stat().st_size > 1000000
        and row_map.get(("candidate", "|02_solid|gearcase_final"), {}).get("status")
        == "missing"
        and row_map.get(("candidate", "|02_solid|hub"), {}).get("status")
        == "diagnostic_exported"
        and row_map.get(("gate", "gearcase_domain_gate"), {}).get("status")
        == "blocked"
        and run_row_map.get("|02_solid|gearcase_final", {}).get("localGeometryExists")
        == "False"
        and run_row_map.get("|02_solid|hub", {}).get("diagnosticOnly") == "True"
        and "No production gearcase/nose-cone STEP exists" in text
        and "Do not use `|02_solid|hub` or `|02_solid|final`" in text
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_object_path_probe_run",
        ok,
        "Current CAESES propeller file was probed and lacks a dedicated gearcase/nose-cone object; only diagnostic hub/final STEP exports exist.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "runSummaryPath": str(run_summary_path),
            "status": gate.get("status"),
            "domainGateStatus": gate.get("domainGateStatus"),
            "diagnosticExports": gate.get("diagnosticExports"),
        },
    )


def test_caeses44_tip015_gearcase_shape_acceptance_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-gearcase-shape-acceptance-gate.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_SHAPE_ACCEPTANCE_GATE_20260530.csv"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    checks_map = gate.get("checks") or {}
    targets = gate.get("targets") or {}
    standard = gate.get("standardCheck") or {}
    model_fidelity = gate.get("modelFidelity") or {}
    standard_names = {item.get("name") for item in standard.get("appliedDecisions") or []}
    supplemental_sources = {item.get("source") for item in standard.get("supplementalSources") or []}
    ok = (
        gate.get("status") == "SHAPE_GATE_BLOCKED_NO_DEDICATED_GEARCASE_EXPORT"
        and gate.get("readyForDomainGate") is False
        and gate.get("readyForDoeRso") is False
        and gate.get("productionGearcaseObjectPath") == ""
        and gate.get("gearcaseStep") == ""
        and set(gate.get("disallowedObjectPaths") or []) == {"|02_solid|hub", "|02_solid|final"}
        and checks_map.get("dedicatedGearcaseObjectFound") is False
        and checks_map.get("objectPathIsProduction") is False
        and checks_map.get("stepExists") is False
        and checks_map.get("freecadInspectionAvailable") is None
        and abs(as_float(targets.get("bulletRadiusMm")) - 57.15) < 1.0e-9
        and abs(as_float(targets.get("noseLengthMm")) - 142.875) < 1.0e-9
        and abs(as_float(targets.get("minGearcaseRadiusMm")) - 51.435) < 1.0e-9
        and abs(as_float(targets.get("minRootFaceCoverageRadiusMm")) - 51.435) < 1.0e-9
        and abs(as_float(targets.get("hubBoreProbeRadiusMm")) - 25.7175) < 1.0e-9
        and abs(as_float(targets.get("minNoseTipRadiusMm")) - 1.25) < 1.0e-9
        and abs(as_float(targets.get("maxNoseTipRadiusMm")) - 12.5) < 1.0e-9
        and abs(as_float(targets.get("maxProfileReverseGrowthMm")) - 6.858) < 1.0e-9
        and abs(as_float(targets.get("maxProfileAdjacentDropMm")) - 40.005) < 1.0e-9
        and abs(as_float(targets.get("maxProfileEnvelopeErrorMm")) - 17.145) < 1.0e-9
        and abs(as_float(targets.get("maxGearcaseRadiusMm")) - 71.4375) < 1.0e-9
        and targets.get("centerBoreClosedAtRoot") == "required"
        and row_map.get(("object", "productionGearcaseObjectPath"), {}).get("status") == "blocked"
        and row_map.get(("geometry", "gearcaseStep"), {}).get("status") == "blocked"
        and row_map.get(("target", "center_bore_closed_at_root"), {}).get("status") == "reference"
        and row_map.get(("target", "center_bore_closure_probe_radius_mm"), {}).get("value") == "25.7175"
        and row_map.get(("target", "nose_tip_radius_window_mm"), {}).get("value") == "1.25..12.5"
        and abs(as_float(row_map.get(("target", "max_profile_reverse_growth_mm"), {}).get("value")) - 6.858) < 1.0e-9
        and abs(as_float(row_map.get(("target", "max_profile_adjacent_drop_mm"), {}).get("value")) - 40.005) < 1.0e-9
        and abs(as_float(row_map.get(("target", "max_profile_envelope_error_mm"), {}).get("value")) - 17.145) < 1.0e-9
        and row_map.get(("check", "freecadInspectionAvailable"), {}).get("status") == "pending"
        and row_map.get(("check", "smoothNoseRadiusProfile"), {}).get("status") == "pending"
        and row_map.get(("check", "radiusProfileMatchesIntendedEnvelope"), {}).get("status") == "pending"
        and row_map.get(("standard_check", "streamlined_upstream_cap"), {}).get("status")
        == "required_design_intent"
        and row_map.get(("standard_check", "smooth_gap_free_hub_connection"), {}).get("status")
        == "required_shape_gate"
        and row_map.get(("standard_check", "separate_appendage_force_accounting"), {}).get("status")
        == "required_reporting_gate"
        and row_map.get(("standard_check", "non_rotating_smooth_transition"), {}).get("status")
        == "required_load_split"
        and standard.get("source") == "ITTC Recommended Procedure 7.5-02-03-02.1 Open Water Test"
        and standard.get("url") == "https://ittc.info/media/11808/75-02-03-021.pdf"
        and "Kongsberg Maritime Propeller Open Water Test" in supplemental_sources
        and model_fidelity.get("class") == "axisymmetric_outboard_nose_cap"
        and "complete lower-unit/skeg geometry" in set(model_fidelity.get("notModeled") or [])
        and row_map.get(("model_fidelity", "class"), {}).get("status") == "explicit"
        and row_map.get(("model_fidelity", "not_full_lower_unit"), {}).get("status") == "explicit"
        and {
            "streamlined_upstream_cap",
            "smooth_gap_free_hub_connection",
            "record_cap_size_and_shape",
            "separate_appendage_force_accounting",
            "non_rotating_smooth_transition",
        }.issubset(standard_names)
        and "gap-free hub connection" in standard.get("localInterpretation", "")
        and "KONGSBERG_OPEN_WATER_TEST_URL" in script
        and "def import_freecad" in script
        and "import FreeCAD as App" in script
        and script.index("def import_freecad") < script.index("import FreeCAD as App")
        and "CAESES_GEARCASE_SHAPE_OUT_STEM" in script
        and "CAESES_GEARCASE_OBJECT_PROBE_SUMMARY" in script
        and "CAESES_GEARCASE_BLEND_LENGTH_MM" in script
        and "blendLengthMm" in script
        and "shape_summary_from_step" in script
        and "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE" in script
        and "SHAPE_GATE_REJECTED_SURFACE_ONLY_EXPORT" in script
        and "Part.read" in script
        and "surface/shell" in script
        and "radialEnvelopeCoversHub" in script
        and "rootEndCoversHubFace" in script
        and "centerBoreClosedAtRoot" in script
        and "noseTipFinite" in script
        and "noseTipNotBlunt" in script
        and "taperedNoseEnvelope" in script
        and "radiusProfileMostlyTapered" in script
        and "radiusProfileNoAbruptKink" in script
        and "smoothNoseRadiusProfile" in script
        and "radiusProfileMaxReverseGrowthMm" in script
        and "radiusProfileMaxAdjacentDropMm" in script
        and "profile_envelope_comparison" in script
        and "expected_nose_radius_at_t" in script
        and "radiusProfileMatchesIntendedEnvelope" in script
        and "radiusProfileEnvelopeMaxAbsErrorMm" in script
        and "max-profile-reverse-growth-ratio" in script
        and "max-profile-adjacent-drop-ratio" in script
        and "max-profile-envelope-error-ratio" in script
        and "hub-bore-probe-radius-mm" in script
        and "max-tip-radius-ratio" in script
        and "min-tip-radius-ratio" in script
        and "centerBoreClosureProbeRadiusMm" in script
        and "rootCenterlineProbeRadiiMm" in script
        and "rootCenterlineSolid" in script
        and "smallEndRadialMaxMm" in script
        and "shape.isInside" in script
        and "rootProbeX" in script
        and "endRadialMaxMm" in script
        and "Minimum accepted radial envelope" in text
        and "Minimum root face / bore coverage radius" in text
        and "Center bore at hub-root end" in text
        and "Center bore closure probe radius" in text
        and "Accepted finite nose-tip radius window" in text
        and "Maximum reverse radius growth after profile peak" in text
        and "Maximum adjacent radius-profile drop" in text
        and "Maximum intended-profile envelope error" in text
        and "Blend length" in text
        and "stationary axisymmetric outboard gearcase/nose-cone fairing" in text
        and "Model Fidelity" in text
        and "axisymmetric_outboard_nose_cap" in text
        and "complete lower-unit/skeg" in text
        and "rejects diagnostic `|02_solid|hub` or `|02_solid|final` exports" in text
        and "flat hub face and center bore" in text
        and "faces/shells must stay rejected" in text
        and "lumpy, reverse-growing, or abrupt radius profile" in text
        and "large deviation from the intended smooth nose envelope" in text
        and "ITTC open-water guidance" in text
        and "smooth gap-free hub connection" in text
        and "Applied Standard Checks" in text
        and "separately accounts for axial force from pod/Z-drive-style devices" in text
        and "https://ittc.info/media/11808/75-02-03-021.pdf" in text
        and "non-rotating smooth transition" in text
        and "https://www.kongsbergmaritime.com/services/hydrodynamic-research-centre/cavitation-tunnel-testing/propeller-open-water-test/" in text
        and "shaft torque" in gate.get("industryDecision", "")
        and gate.get("intendedProfileEnvelope", {}).get("method") == "smoothstep_radius_envelope_after_hub_shoulder"
        and abs(as_float(gate.get("intendedProfileEnvelope", {}).get("maxEnvelopeErrorMm")) - 17.145) < 1.0e-9
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_shape_acceptance_gate",
        ok,
        "Gearcase shape acceptance gate blocks the current diagnostic-only state and defines the smooth stationary nose-cone contract before domain meshing.",
        {
            "scriptPath": str(script_path),
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "targets": targets,
        },
    )


def test_caeses44_tip015_native_nosecone_brep_feature_route(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_NATIVE_NOSECONE_BREP_FEATURE_ROUTE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_NATIVE_NOSECONE_BREP_FEATURE_ROUTE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_NATIVE_NOSECONE_BREP_FEATURE_ROUTE_20260530.csv"
    template_path = repo_root / "tools" / "caeses44-gearcase-nosecone-create-template.fsc"
    shape_gate_path = repo_root / "tools" / "build-caeses44-gearcase-shape-acceptance-gate.py"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    text = md_path.read_text(encoding="ascii")
    template = template_path.read_text(encoding="ascii")
    shape_gate = shape_gate_path.read_text(encoding="utf-8")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    acceptance_gates = set(gate.get("acceptanceGates") or [])
    caeses_files = {row.get("file") for row in gate.get("caesesEvidence", [])}
    ok = (
        gate.get("status") == "NATIVE_BREP_FEATURE_ROUTE_READY_FOR_GUI_TEST"
        and gate.get("geometryMaster") == "CAESES 4.4"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("surfaceScaffold", {}).get("productionExportAllowed") is False
        and gate.get("nativeBrepRoute", {}).get("preferredOperation") == "fbrepsolidfromintersections"
        and "root_cap_brep" in gate.get("nativeBrepRoute", {}).get("sourcePattern", "")
        and "tip_cap_brep" in gate.get("nativeBrepRoute", {}).get("sourcePattern", "")
        and "shape_gate_rejects_surface_only_export" in acceptance_gates
        and "object_path_probe_exports_dedicated_gearcase_final" in acceptance_gates
        and {"DomainBoxBrep.fdf", "CylinderDomain.fdf", "POD.fdf"}.issubset(caeses_files)
        and row_map.get(("surface_scaffold", "revSurface"), {}).get("status") == "diagnostic_only"
        and row_map.get(("brep_operation", "fbrepsolidfromintersections"), {}).get("status") == "preferred"
        and row_map.get(("brep_patch_sources", "root_cap_root_cyl_nose_tip"), {}).get("status") == "preferred"
        and row_map.get(("gate", "shape_gate_rejects_surface_only_export"), {}).get("value")
        == "SHAPE_GATE_REJECTED_SURFACE_ONLY_EXPORT"
        and "Direct revSurface STEP/SAT/IGES export is diagnostic only" in template
        and "fbrepsolidfromintersections gearcase_sfi" in template
        and "root_cap_brep" in template
        and "tip_cap_brep" in template
        and "one-shell revSurface" in template
        and "SHAPE_GATE_REJECTED_SURFACE_ONLY_EXPORT" in shape_gate
        and "Part.read" in shape_gate
        and "DomainBoxBrep.fdf" in text
        and "POD.fdf" in text
        and "TIP0.15 Native Nose-Cone BRep Feature Route" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_native_nosecone_brep_feature_route",
        ok,
        "Native CAESES BRep feature route distinguishes diagnostic revSurface scaffolding from production gearcase_final solid export.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "templatePath": str(template_path),
            "shapeGatePath": str(shape_gate_path),
            "status": gate.get("status"),
            "acceptanceGates": sorted(acceptance_gates),
        },
    )


def test_caeses44_tip015_native_gearcase_feature_scaffold(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_NATIVE_GEARCASE_FEATURE_SCAFFOLD_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_NATIVE_GEARCASE_FEATURE_SCAFFOLD_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_NATIVE_GEARCASE_FEATURE_SCAFFOLD_20260530.csv"
    create_path = repo_root / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
    object_probe_path = repo_root / "tools" / "invoke-caeses44-object-path-probe.ps1"
    post_gate_path = repo_root / "tools" / "invoke-caeses44-smooth-nosecone-postsave-gate.ps1"
    handoff_path = repo_root / "tools" / "invoke-caeses44-gearcase-handoff-runner.ps1"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    text = md_path.read_text(encoding="ascii")
    create_source = create_path.read_text(encoding="ascii")
    object_probe = object_probe_path.read_text(encoding="utf-8")
    post_gate = post_gate_path.read_text(encoding="utf-8")
    handoff = handoff_path.read_text(encoding="utf-8")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    fallback_paths = set(gate.get("fallbackProbePaths") or [])
    argument_map = {item.get("name"): item for item in gate.get("arguments", [])}
    required_arguments = {row.get("name") for row in gate.get("arguments", [])}
    ok = (
        gate.get("status") == "FEATURE_CREATE_FUNCTION_SCAFFOLD_READY_NOT_APPLIED"
        and gate.get("featureTypeName") == "GearcaseNoseConeBrep"
        and gate.get("preferredInstancePath") == "|02_solid|gearcase_final"
        and gate.get("productionRules", {}).get("surfaceOnlyAllowed") is False
        and gate.get("productionRules", {}).get("preferredBrepOperation") == "fbrepsolidfromintersections"
        and "root_cap_brep" in gate.get("productionRules", {}).get("sourcePattern", "")
        and gate.get("productionRules", {}).get("mustCoverFlatHubFaceAndCenterBore") is True
        and gate.get("productionRules", {}).get("wallColorRequired") is True
        and gate.get("productionRules", {}).get("workbenchActExportType") == "exportSat"
        and {"hubRadius", "noseLength", "tipRadius", "blendLength", "rootZ", "wallColor"}.issubset(required_arguments)
        and argument_map.get("noseLength", {}).get("projectExpression") == "GEARCASE_NOSE_LENGTH"
        and argument_map.get("tipRadius", {}).get("projectExpression") == "GEARCASE_TIP_RADIUS"
        and argument_map.get("blendLength", {}).get("projectExpression") == "GEARCASE_BLEND_LENGTH"
        and {"|02_solid|gearcase|gearcase_final", "|02_solid|gearcase|gearcase_solid", "|02_solid|gearcase|nose_surface"}.issubset(fallback_paths)
        and row_map.get(("feature", "GearcaseNoseConeBrep"), {}).get("status") == "ready_not_applied"
        and row_map.get(("argument", "wallColor"), {}).get("status") == "required"
        and row_map.get(("brep_patch", "root_cap_brep"), {}).get("status") == "required"
        and row_map.get(("brep_patch", "root_cyl_brep"), {}).get("status") == "required"
        and row_map.get(("brep_patch", "nose_brep"), {}).get("status") == "required"
        and row_map.get(("brep_patch", "tip_cap_brep"), {}).get("status") == "required"
        and row_map.get(("object_path", "|02_solid|gearcase|nose_surface"), {}).get("status") == "diagnostic_only"
        and "revSurface nose_surface" in create_source
        and "line root_cyl" in create_source
        and "fsplinecurve nose_outer(p_blend, p_tip)" in create_source
        and "Do not leave wallColor unset" in create_source
        and "fbrepsolidfromintersections gearcase_sfi" in create_source
        and "brep root_cap_brep([root_cap_surface]).setColor(wallColor)" in create_source
        and "brep tip_cap_brep([tip_cap_surface]).setColor(wallColor)" in create_source
        and "bore_cyl_brep" in create_source
        and "bore_aft_cap_brep" in create_source
        and ".setSources([root_cap_brep, root_cyl_brep, bore_cyl_brep, bore_aft_cap_brep, nose_brep, tip_cap_brep])" in create_source
        and "brep nose_shell" not in create_source
        and "brep gearcase_final()" in create_source
        and "gearcase_final.setOperations([gearcase_sfi])" in create_source
        and "|02_solid|gearcase|gearcase_final" in object_probe
        and "|02_solid|gearcase|gearcase_solid" in object_probe
        and "|02_solid|gearcase|nose_surface" in object_probe
        and "|02_solid|gearcase|gearcase_final" in post_gate
        and "|02_solid|gearcase|gearcase_final" in handoff
        and "Feature Definition" in text
        and "hub-radius shoulder" in text
        and "gearcase_wall" in text
        and gate.get("productionRules", {}).get("mustCoverHubRadius") is True
        and "TIP0.15 Native Gearcase Feature Scaffold" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_native_gearcase_feature_scaffold",
        ok,
        "Paste-ready CAESES Feature Definition scaffold and nested object-path probes are ready for the native gearcase_final BRep test.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "createFunctionPath": str(create_path),
            "status": gate.get("status"),
            "fallbackProbePaths": sorted(fallback_paths),
        },
    )


def test_caeses44_tip015_gearcase_operator_steps(repo_root, checks):
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    create_path = repo_root / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    create_source = create_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    argument_map = {item.get("name"): item for item in gate.get("requiredArguments", [])}
    required_arguments = {row.get("name") for row in gate.get("requiredArguments", [])}
    acceptance = gate.get("acceptance") or {}
    ok = (
        gate.get("status") == "OPERATOR_STEPS_READY_WAITING_FOR_MANUAL_CAESES_EDIT"
        and gate.get("sourceProject") == "C:\\caeses\\propeller.fdb"
        and gate.get("featureDefinition") == "GearcaseNoseConeBrep"
        and gate.get("createFunctionSource")
        == "tools/caeses44-gearcase-final-feature-create-function.fsc"
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and {"hubRadius", "noseLength", "tipRadius", "blendLength", "rootZ", "wallColor"}.issubset(required_arguments)
        and argument_map.get("noseLength", {}).get("instanceValue") == "GEARCASE_NOSE_LENGTH"
        and argument_map.get("tipRadius", {}).get("instanceValue") == "GEARCASE_TIP_RADIUS"
        and argument_map.get("blendLength", {}).get("instanceValue") == "GEARCASE_BLEND_LENGTH"
        and acceptance.get("dedicatedObjectPathRequired") is True
        and acceptance.get("surfaceOnlyAllowed") is False
        and acceptance.get("wallColorRequired") is True
        and acceptance.get("separateFromRotatingProp") is True
        and abs(as_float(acceptance.get("minimumHubCoverageRadiusMm")) - 51.435) < 1.0e-9
        and acceptance.get("rootFaceCoverageRequired") is True
        and acceptance.get("centerBoreCoveredByFairing") is True
        and abs(as_float(acceptance.get("minimumRootFaceCoverageRadiusMm")) - 51.435) < 1.0e-9
        and acceptance.get("fdbMustBeNewerThanUtc") == "2026-05-27T04:39:12"
        and gate.get("readyForDoeRso") is False
        and row_map.get(("feature", "GearcaseNoseConeBrep"), {}).get("status") == "required"
        and row_map.get(("argument", "wallColor"), {}).get("status") == "required"
        and "GEARCASE_NOSE_LENGTH" in row_map.get(("argument", "noseLength"), {}).get("notes", "")
        and "GEARCASE_TIP_RADIUS" in row_map.get(("argument", "tipRadius"), {}).get("notes", "")
        and "GEARCASE_BLEND_LENGTH" in row_map.get(("argument", "blendLength"), {}).get("notes", "")
        and row_map.get(("visual_check", "root_face_bore_coverage"), {}).get("status") == "required"
        and row_map.get(("object_path", "|02_solid|gearcase_final"), {}).get("status") == "preferred"
        and row_map.get(("object_path", "|02_solid|final"), {}).get("status") == "rejected"
        and row_map.get(("gate", "shape_acceptance"), {}).get("value")
        == "SHAPE_GATE_READY_FOR_STATIONARY_DOMAIN_GATE"
        and "Features > new definition" in text
        and "GEARCASE_NOSE_LENGTH" in text
        and "GEARCASE_TIP_RADIUS" in text
        and "GEARCASE_BLEND_LENGTH" in text
        and "Click `Evaluate`" in text
        and "Do not union the gearcase into `|02_solid|final`" in text
        and "flat hub face and center bore" in text
        and "gearcase_wall" in text
        and "2026-05-27T04:39:12Z" in text
        and "invoke-caeses44-gearcase-handoff-runner.ps1" in text
        and "fbrepsolidfromintersections gearcase_sfi" in create_source
        and "root close disk plus short cylindrical shoulder" in create_source
        and "gearcase_wall" in create_source
        and "Gearcase Operator Steps" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_operator_steps",
        ok,
        "Compact CAESES operator sheet gives exact GearcaseNoseConeBrep creation steps and post-save probe criteria.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "status": gate.get("status"),
            "requiredArguments": sorted(required_arguments),
            "acceptance": acceptance,
        },
    )


def test_caeses44_tip015_installed_gearcase_mrf_reporting_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-installed-gearcase-mrf-reporting-gate.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_MRF_REPORTING_GATE_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    checks_map = gate.get("checks") or {}
    ok = (
        gate.get("status") == "INSTALLED_MRF_REPORTING_GATE_PASS"
        and gate.get("readyForDoeRso") is False
        and checks_map.get("mrfSummaryExists") is True
        and checks_map.get("reportsAvailable") is True
        and checks_map.get("propWallSelectionNamed") is False
        and checks_map.get("propWallSelectionRepaired") is True
        and checks_map.get("propWallReportingClean") is True
        and checks_map.get("gearcaseWallFound") is True
        and checks_map.get("gearcaseExcludedFromShaftTorque") is True
        and gate.get("propWallSelectionMode") == "fluent_hub_axis_register_split"
        and gate.get("propWallCount") == 259
        and row_map.get(("check", "mrfSummaryExists"), {}).get("status") == "pass"
        and row_map.get(("check", "propWallSelectionNamed"), {}).get("status") == "fail"
        and row_map.get(("check", "propWallReportingClean"), {}).get("status") == "pass"
        and "gearcaseIncludedInShaftTorque" in script
        and "installedWallGroupReports" in script
        and "propWallSelectionNamed" in script
        and "propWallReportingClean" in script
        and "fluent_hub_axis_register_split" in script
        and "INSTALLED_MRF_REPORTING_BLOCKED_PROP_WALL_FALLBACK" in script
        and "INSTALLED_MRF_REPORTING_GATE_PASS" in script
        and "gearcaseWallSelection" in script
        and "gearcase_wall" in text
        and "controlled Fluent hub-axis register split" in text
        and "propeller coefficient" in text
        and "shaft torque" in gate.get("industryDecision", "")
        and "TIP0.15 Installed Gearcase MRF Reporting Gate" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_installed_gearcase_mrf_reporting_gate",
        ok,
        "Post-solve installed gearcase MRF gate blocks DOE/RSO promotion until gearcase_wall is separated from prop coefficients and shaft torque.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": gate.get("status"),
            "checks": checks_map,
        },
    )


def test_caeses44_tip015_installed_gearcase_readiness_matrix(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-installed-gearcase-readiness-matrix.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    ready_flags = gate.get("readyFlags") or {}
    geometry_proof = gate.get("currentGeometryProof") or {}
    expected_gates = {
        "manual_caeses_geometry",
        "current_source_evidence",
        "object_path_export",
        "shape_acceptance",
        "smooth_nose_radius_profile",
        "bore_no_bypass_policy",
        "hub_face_and_center_bore_coverage",
        "stationary_domain",
        "separated_gearcase_load_accounting",
        "ansys_act_bridge",
        "fluent_wall_mesh_yplus",
        "signed_mrf_convergence",
        "installed_load_accounting",
        "installed_mrf_reporting",
        "reference_validation",
        "doe_rso",
    }
    actual_gates = {row.get("name") for row in rows if row.get("rowType") == "gate"}
    ok = (
        gate.get("status") == "INSTALLED_GEARCASE_READINESS_BLOCKED_WAITING_FOR_DEDICATED_GEARCASE_FINAL"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and "Do not open C:\\caeses\\propeller.fdb" in gate.get("stalePathWarning", "")
        and gate.get("currentBranchStatus", "").endswith("CAESES44_CURRENT_BRANCH_STATUS_LATEST.json")
        and gate.get("currentBranchPipeline", "").endswith("CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json")
        and gate.get("preeditPackage", "").endswith("CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530.json")
        and gate.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("requiredWallIdentity") == "gearcase_wall"
        and (gate.get("currentSourceEvidence") or {}).get("latestPostsaveSourceMatchesCurrentBranch") is True
        and (gate.get("currentSourceEvidence") or {}).get("latestPostsaveTimestampNewerThanBlockedProbe") is False
        and (gate.get("currentSourceEvidence") or {}).get("postSaveProbeActuallyRan") is False
        and (gate.get("currentSourceEvidence") or {}).get("currentSourceEvidenceFresh") is False
        and geometry_proof.get("shapeEvidencePass") is False
        and geometry_proof.get("shapeSmoothNoseRadiusProfile") is False
        and geometry_proof.get("gearcaseSeparatedForLoadAccounting") is False
        and (gate.get("firstCfdBorePolicy") or {}).get("status") == "closed_or_covered_for_water_only_branch"
        and ready_flags.get("dedicatedObjectProven") is False
        and ready_flags.get("shapeReadyForDomain") is False
        and ready_flags.get("currentSourceEvidenceFresh") is False
        and ready_flags.get("shapeEvidencePass") is False
        and ready_flags.get("shapeSmoothNoseRadiusProfile") is False
        and ready_flags.get("gearcaseSeparatedForLoadAccounting") is False
        and ready_flags.get("readyForDoeRso") is False
        and ready_flags.get("regressionPass") is True
        and expected_gates.issubset(actual_gates)
        and row_map.get(("source_warning", "stale_base_fdb"), {}).get("status") == "do_not_open_for_current_branch"
        and row_map.get(("gate", "current_source_evidence"), {}).get("status") == "not_fresh_current_source"
        and row_map.get(("gate", "object_path_export"), {}).get("status") == "blocked_no_dedicated_gearcase_final"
        and row_map.get(("gate", "smooth_nose_radius_profile"), {}).get("status") == "blocked_until_shape_gate_pass"
        and row_map.get(("gate", "bore_no_bypass_policy"), {}).get("status") == "blocked_until_dedicated_gearcase_final"
        and "open water bypass" in row_map.get(("gate", "bore_no_bypass_policy"), {}).get("nextAction", "")
        and row_map.get(("gate", "hub_face_and_center_bore_coverage"), {}).get("status") == "blocked_until_shape_gate_pass"
        and row_map.get(("gate", "stationary_domain"), {}).get("status") == "static_ready_not_run"
        and row_map.get(("gate", "separated_gearcase_load_accounting"), {}).get("status") == "blocked_until_domain_gate_pass"
        and row_map.get(("gate", "installed_load_accounting"), {}).get("status") == "implemented_waiting_for_installed_summary"
        and row_map.get(("gate", "doe_rso"), {}).get("status") == "blocked"
        and "nextExecutableActionAfterCaesesSave" in gate
        and "invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        in gate.get("nextExecutableActionAfterCaesesSave", "")
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru" in gate.get("nextDomainActionAfterShapePass", "")
        and "CAESES44_USER_TIP015_INSTALLED_GEARCASE_READINESS_MATRIX_20260530" in script
        and "CURRENT_BRANCH_STATUS" in script
        and "currentSourceEvidence" in script
        and "The outboard nose cone should be modeled as a smooth stationary gearcase_wall body" in text
        and "First-CFD bore policy" in text
        and "Current-source evidence fresh: `False`" in text
        and "Smooth nose radius profile: `False`" in text
        and "Gearcase separated for load accounting: `False`" in text
        and "center-bore water bypass" in text
        and "Do not open for this branch: `C:\\caeses\\propeller.fdb`" in text
        and "\\|02_solid\\|gearcase_final" in text
        and "TIP0.15 Installed Gearcase Readiness Matrix" in workflow
        and "Downstream Current Branch Source Refresh" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_installed_gearcase_readiness_matrix",
        ok,
        "Installed gearcase readiness matrix consolidates geometry, ACT, domain, mesh, MRF, reporting, validation, and DOE gates.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": gate.get("status"),
            "gates": sorted(actual_gates),
        },
    )


def test_caeses44_tip015_installed_doe_parameter_manifest(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-installed-doe-parameter-manifest.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    manifest = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    parameters = {item.get("name"): item for item in manifest.get("parameters", [])}
    outputs = {item.get("name"): item for item in manifest.get("outputs", [])}
    geometry_proof = manifest.get("currentGeometryProof") or {}
    required_parameters = {
        "RADIUS",
        "NOB",
        "RADIUS_HUB_NORMALIZED",
        "PITCH_DELTA",
        "CHORD_AT_HUB",
        "CAMBER_VALUE",
        "SKEW_TIP",
        "RAKE_TIP",
        "TIP_PARAMETER",
        "TIP_SMOOTHING",
        "GEARCASE_NOSE_LENGTH",
        "GEARCASE_TIP_RADIUS",
        "GEARCASE_BLEND_LENGTH",
    }
    required_outputs = {
        "KT_prop",
        "KQ_prop",
        "eta0_prop",
        "gearcase_axial_force",
        "full_system_axial_force",
        "mass_imbalance_percent",
        "yplus_p95",
        "mesh_cell_count",
        "domain_gate_status",
        "reference_validation_status",
    }
    ok = (
        manifest.get("status") == "INSTALLED_DOE_PARAMETER_MANIFEST_READY_CFD_DOE_BLOCKED"
        and manifest.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and manifest.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and "Do not open C:\\caeses\\propeller.fdb" in manifest.get("stalePathWarning", "")
        and manifest.get("currentBranchStatus", "").endswith("CAESES44_CURRENT_BRANCH_STATUS_LATEST.json")
        and manifest.get("currentBranchOperator", "").endswith("CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json")
        and manifest.get("readyForWorkbenchParameterProof") is True
        and manifest.get("readyForPostGearcaseParameterProof") is False
        and manifest.get("readyForSolverDoeRso") is False
        and (manifest.get("currentSourceEvidence") or {}).get("latestPostsaveSourceMatchesCurrentBranch") is True
        and (manifest.get("currentSourceEvidence") or {}).get("latestPostsaveTimestampNewerThanBlockedProbe") is False
        and (manifest.get("currentSourceEvidence") or {}).get("postSaveProbeActuallyRan") is False
        and (manifest.get("currentSourceEvidence") or {}).get("currentSourceEvidenceFresh") is False
        and geometry_proof.get("shapeEvidencePass") is False
        and geometry_proof.get("shapeSmoothNoseRadiusProfile") is False
        and geometry_proof.get("gearcaseSeparatedForLoadAccounting") is False
        and manifest.get("currentReadinessStatus")
        == "INSTALLED_GEARCASE_READINESS_BLOCKED_WAITING_FOR_DEDICATED_GEARCASE_FINAL"
        and required_parameters.issubset(parameters)
        and required_outputs.issubset(outputs)
        and parameters["PITCH_DELTA"].get("role") == "design_variable"
        and abs(as_float(parameters["PITCH_DELTA"].get("baseline")) - 0.47855286751601) < 1.0e-12
        and parameters["TIP_PARAMETER"].get("role") == "fixed_topology_guard"
        and parameters["GEARCASE_NOSE_LENGTH"].get("stage") == "blocked_until_gearcase_final_exists"
        and outputs["KT_prop"].get("note") == "Prop-only thrust coefficient; must exclude gearcase_wall."
        and outputs["gearcase_axial_force"].get("role") == "constraint_or_report"
        and (manifest.get("requiredUpstreamEvidence") or {}).get("currentBranchStatus", {}).get("status") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and (manifest.get("requiredUpstreamEvidence") or {}).get("currentBranchOperator", {}).get("status") == "CURRENT_BRANCH_GEARCASE_OPERATOR_READY_WAITING_FOR_MANUAL_CAESES_EDIT"
        and row_map.get(("parameter", "RAKE_TIP"), {}).get("stage") == "act_regen_then_cfd_screen"
        and row_map.get(("parameter", "GEARCASE_TIP_RADIUS"), {}).get("status", "") == ""
        and row_map.get(("guard", "current_source_evidence"), {}).get("status") == "not_fresh_current_source"
        and row_map.get(("guard", "smooth_nose_radius_profile"), {}).get("status") == "blocked_until_shape_gate_pass"
        and row_map.get(("guard", "separated_gearcase_load_accounting"), {}).get("status") == "blocked_until_domain_gate_pass"
        and row_map.get(("output", "mesh_cell_count"), {}).get("gate") == "mesh_gate"
        and "GEARCASE_NOSE_LENGTH" in text
        and "Active source: `C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb`" in text
        and "Do not open for this branch: `C:\\caeses\\propeller.fdb`" in text
        and "Current-source evidence fresh: `False`" in text
        and "Smooth nose radius profile: `False`" in text
        and "Gearcase separated for load accounting: `False`" in text
        and "Post-gearcase Workbench parameter proof" in text
        and "Solver DOE/RSO remains blocked" in text
        and "CAESES44_USER_TIP015_INSTALLED_DOE_PARAMETER_MANIFEST_20260530" in script
        and "CURRENT_BRANCH_STATUS" in script
        and "currentSourceEvidence" in script
        and "TIP0.15 Installed DOE Parameter Manifest" in workflow
        and "Downstream Current Branch Source Refresh" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_installed_doe_parameter_manifest",
        ok,
        "Installed outboard DOE manifest separates fixed baseline dimensions, first-proof CAESES variables, blocked gearcase variables, and allowable CFD outputs.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": manifest.get("status"),
            "parameterCount": len(parameters),
            "outputCount": len(outputs),
        },
    )


def test_caeses44_tip015_gearcase_preedit_package(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-gearcase-preedit-package.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_PACKAGE_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    package = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    globals_map = {item.get("name"): item for item in package.get("globalParameters", [])}
    bindings = {item.get("name"): item for item in package.get("featureArgumentBindings", [])}
    shape_requirements = {item.get("name"): item for item in package.get("shapeRequirements", [])}
    ok = (
        package.get("status") == "GEARCASE_PREEDIT_PACKAGE_READY_WAITING_FOR_MANUAL_SAVE"
        and package.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and package.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and "Do not open C:\\caeses\\propeller.fdb" in package.get("stalePathWarning", "")
        and package.get("currentBranchStatus", "").endswith("CAESES44_CURRENT_BRANCH_STATUS_LATEST.json")
        and package.get("currentBranchOperator", "").endswith("CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json")
        and package.get("featureDefinition") == "GearcaseNoseConeBrep"
        and package.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and package.get("requiredWallIdentity") == "gearcase_wall"
        and package.get("fdbMustBeNewerThanUtc") == "2026-05-30T06:52:00.1368947Z"
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru" in package.get("postSaveProbeCommand", "")
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru" in package.get("postShapeDomainCommand", "")
        and package.get("readyForDoeRso") is False
        and {"GEARCASE_NOSE_LENGTH", "GEARCASE_TIP_RADIUS", "GEARCASE_BLEND_LENGTH"}.issubset(globals_map)
        and abs(as_float(globals_map["GEARCASE_NOSE_LENGTH"].get("baseline")) - 142.875) < 1.0e-9
        and abs(as_float(globals_map["GEARCASE_TIP_RADIUS"].get("baseline")) - 5.0) < 1.0e-9
        and abs(as_float(globals_map["GEARCASE_BLEND_LENGTH"].get("baseline")) - 7.5) < 1.0e-9
        and bindings.get("hubRadius", {}).get("expression") == "RADIUS * RADIUS_HUB_NORMALIZED"
        and bindings.get("noseLength", {}).get("expression") == "GEARCASE_NOSE_LENGTH"
        and bindings.get("tipRadius", {}).get("expression") == "GEARCASE_TIP_RADIUS"
        and bindings.get("blendLength", {}).get("expression") == "GEARCASE_BLEND_LENGTH"
        and bindings.get("wallColor", {}).get("expression") == "gearcase_wall"
        and shape_requirements.get("outboard_gearcase_emulation", {}).get("gate") == "installed_outboard_geometry"
        and shape_requirements.get("flat_hub_face_and_bore_coverage", {}).get("status") == "required_before_save"
        and shape_requirements.get("first_cfd_bore_flow_path_policy", {}).get("gate") == "water_only_cfd_assumption"
        and shape_requirements.get("minimum_lower_unit_body_radius", {}).get("baseline") == ">= 0.90 * hubRadius"
        and shape_requirements.get("smooth_finite_nose", {}).get("gate") == "mesh_readiness"
        and shape_requirements.get("smooth_gap_free_hub_blend", {}).get("expression") == "blendLength = GEARCASE_BLEND_LENGTH"
        and shape_requirements.get("separate_stationary_appendage", {}).get("baseline") == "gearcase_wall"
        and (package.get("firstCfdBorePolicy") or {}).get("status") == "closed_or_covered_for_water_only_branch"
        and "artificial bypass" in (package.get("firstCfdBorePolicy") or {}).get("reason", "")
        and "ITTC Recommended Procedure 7.5-02-03-02.1 Open Water Test"
        in {item.get("source") for item in package.get("standardBasis", [])}
        and "Kongsberg Maritime Propeller Open Water Test"
        in {item.get("source") for item in package.get("standardBasis", [])}
        and "Ansys Fluent User's Guide, Moving/Multiple Reference Frames"
        in {item.get("source") for item in package.get("standardBasis", [])}
        and row_map.get(("global_parameter", "GEARCASE_NOSE_LENGTH"), {}).get("status") == "required_before_save"
        and row_map.get(("global_parameter", "GEARCASE_TIP_RADIUS"), {}).get("status") == "required_before_save"
        and row_map.get(("global_parameter", "GEARCASE_BLEND_LENGTH"), {}).get("status") == "required_before_save"
        and row_map.get(("feature_argument", "noseLength"), {}).get("expression") == "GEARCASE_NOSE_LENGTH"
        and row_map.get(("feature_argument", "tipRadius"), {}).get("expression") == "GEARCASE_TIP_RADIUS"
        and row_map.get(("feature_argument", "blendLength"), {}).get("expression") == "GEARCASE_BLEND_LENGTH"
        and row_map.get(("shape_requirement", "outboard_gearcase_emulation"), {}).get("status") == "required_before_save"
        and row_map.get(("shape_requirement", "flat_hub_face_and_bore_coverage"), {}).get("gate") == "shape_acceptance"
        and row_map.get(("shape_requirement", "first_cfd_bore_flow_path_policy"), {}).get("expression") == "no open hub-center through-flow path in the water-only first CFD branch"
        and row_map.get(("shape_requirement", "minimum_lower_unit_body_radius"), {}).get("gate") == "shape_acceptance"
        and row_map.get(("shape_requirement", "separate_stationary_appendage"), {}).get("gate") == "load_accounting"
        and row_map.get(("object_path", "|02_solid|gearcase_final"), {}).get("status") == "preferred_required"
        and row_map.get(("object_path", "|02_solid|hub"), {}).get("status") == "rejected_production_fairing"
        and row_map.get(("object_path", "|02_solid|final"), {}).get("status") == "rejected_production_fairing"
        and "GEARCASE_PREEDIT_PACKAGE_READY_WAITING_FOR_MANUAL_SAVE" in script
        and "CURRENT_BRANCH_GEARCASE_OPERATOR_20260531" in script
        and "GEARCASE_NOSE_LENGTH" in text
        and "GEARCASE_TIP_RADIUS" in text
        and "GEARCASE_BLEND_LENGTH" in text
        and "outboard_gearcase_emulation" in text
        and "flat_hub_face_and_bore_coverage" in text
        and "first_cfd_bore_flow_path_policy" in text
        and "minimum_lower_unit_body_radius" in text
        and "smooth_finite_nose" in text
        and "Bore Policy For First CFD" in text
        and "Leave a through-hub bore open only when exhaust flow or shaft leakage is explicitly modeled" in text
        and "Standard Basis" in text
        and "non-rotating smooth transition" in text
        and "Active source: `C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb`" in text
        and "Do not open for this branch: `C:\\caeses\\propeller.fdb`" in text
        and "stationary BRep/solid" in package.get("industryDecision", "")
        and "TIP0.15 Gearcase Pre-Edit Package" in workflow
        and "Manual Pre-Edit Current Branch Refresh" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_preedit_package",
        ok,
        "Gearcase pre-edit package makes the manual CAESES fairing edit optimization-ready with global native parameters.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": package.get("status"),
        },
    )


def test_caeses44_tip015_gearcase_preedit_application_aid(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-gearcase-preedit-application-aid.py"
    aid_fsc_path = repo_root / "tools" / "caeses44-gearcase-preedit-application-aid.fsc"
    create_path = repo_root / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_PREEDIT_APPLICATION_AID_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    aid_fsc = aid_fsc_path.read_text(encoding="ascii")
    create_source = create_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    aid = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    evidence_sources = {item.get("source") for item in aid.get("syntaxEvidence", [])}
    exposure = aid.get("featureExposureContract") or {}
    geometry = aid.get("geometryContract") or {}
    scaffold = aid.get("featureScaffoldAudit") or {}
    ok = (
        aid.get("status") == "GEARCASE_PREEDIT_APPLICATION_AID_READY_MANUAL_APPLY_ONLY"
        and aid.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and aid.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and "Do not open C:\\caeses\\propeller.fdb" in aid.get("stalePathWarning", "")
        and aid.get("currentBranchStatus", "").endswith("CAESES44_CURRENT_BRANCH_STATUS_LATEST.json")
        and aid.get("featureDefinition") == "GearcaseNoseConeBrep"
        and aid.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and aid.get("requiredWallIdentity") == "gearcase_wall"
        and aid.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and aid.get("requiredWallName") == "gearcase_wall"
        and any(
            block.get("name") == "gearcase_final_readback"
            and block.get("status") == "ready_after_persistent_feature_instance"
            for block in aid.get("applicationBlocks", [])
        )
        and "Expose the production BRep as exactly |02_solid|gearcase_final." in set(aid.get("manualChecklist") or [])
        and "Apply gearcase_wall to the stationary fairing body." in set(aid.get("manualChecklist") or [])
        and exposure.get("instanceMode") == "persistent_feature_instance"
        and exposure.get("requiredAccessibleAttribute") == "gearcase_final"
        and exposure.get("requiredTypeProvider") == "gearcase_final"
        and exposure.get("workbenchExportFormat") == "exportSat"
        and aid.get("applicationMode") == "manual_safe_aid_not_unattended_fdb_mutation"
        and aid.get("readyForDoeRso") is False
        and "parameter GEARCASE_NOSE_LENGTH(142.875)" in aid.get("parameterCreateBlock", [])
        and "|00_parameters|GEARCASE_NOSE_LENGTH.setValue(142.875)" in aid.get("parameterResetBlock", [])
        and "|02_solid|gearcase_final.getTypeName()" in aid.get("readbackBlock", [])
        and "|02_solid|gearcase_final.exportSat(\"gearcase_final.sat\")" in aid.get("exportBlock", [])
        and 'echo("CODEX_GEARCASE_AID|geometry_contract|hub_bore_probe_radius_mm=25.7175")'
        in aid.get("geometryContractBlock", [])
        and geometry.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and geometry.get("hubBoreProbeRadiusMm") == 25.7175
        and geometry.get("rootCoverageRadiusMm") == 51.435
        and geometry.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and geometry.get("requiredWallIdentity") == "gearcase_wall"
        and "The root close disk covers the visible center bore." in set(geometry.get("manualVisualAcceptance") or [])
        and scaffold.get("status") == "ROOT_DISK_SHOULDER_SOLID_SCAFFOLD_READY"
        and scaffold.get("rootCloseDiskCoversBore") is True
        and scaffold.get("hubRadiusShoulderCoversFlatFace") is True
        and scaffold.get("fourPatchBrepSolid") is True
        and scaffold.get("gearcaseWallColorApplied") is True
        and scaffold.get("productionResult") is True
        and "line root_close" in create_source
        and "revSurface root_cap_surface" in create_source
        and "line root_cyl" in create_source
        and "revSurface root_cyl_surface" in create_source
        and "CAESES Help/Features/Basic_Types.html" in evidence_sources
        and "CAESES Help/Integrations/ANSYS_ACT_App.html" in evidence_sources
        and row_map.get(("copy_block", "missing_parameter_bootstrap"), {}).get("status") == "manual_only_duplicate_guard_required"
        and row_map.get(("copy_block", "existing_parameter_reset"), {}).get("status") == "syntax_supported_by_existing_project_fsc"
        and row_map.get(("copy_block", "geometry_contract_reminder"), {}).get("status") == "manual_visual_acceptance_required"
        and row_map.get(("guard", "source_file_policy"), {}).get("status") == "do_not_batch_mutate_fdb"
        and row_map.get(("feature_contract", "persistent_instance"), {}).get("status") == "required"
        and row_map.get(("feature_contract", "gearcase_final_accessible_type_provider"), {}).get("status") == "required"
        and row_map.get(("geometry_contract", "root_close_disk"), {}).get("status") == "scaffold_present"
        and row_map.get(("geometry_contract", "hub_radius_shoulder"), {}).get("status") == "scaffold_present"
        and row_map.get(("geometry_contract", "postsave_shape_gate"), {}).get("status") == "required_after_manual_save"
        and "GEARCASE_PREEDIT_APPLICATION_AID_READY_MANUAL_APPLY_ONLY" in script
        and "CURRENT_BRANCH_GEARCASE_OPERATOR_20260531" in script
        and "geometryContractBlock" in script
        and "hubBoreProbeRadiusMm" in script
        and "accidental full-file run is inert" in aid_fsc
        and "caeses44_propeller_15x23p_tip014_smooth020_20260529_001/propeller.fdb" in aid_fsc
        and "Do not open C:/caeses/propeller.fdb" in aid_fsc
        and "Required production object path: |02_solid|gearcase_final" in aid_fsc
        and "Required stationary wall identity: gearcase_wall" in aid_fsc
        and "// parameter GEARCASE_NOSE_LENGTH(142.875)" in aid_fsc
        and "// |02_solid|gearcase_final.exportSat(\"gearcase_final.sat\")" in aid_fsc
        and "// echo(\"CODEX_GEARCASE_AID|geometry_contract|hub_bore_probe_radius_mm=25.7175\")" in aid_fsc
        and "gearcase_final accessible" in aid_fsc
        and "Create Feature persistent instance" in aid_fsc
        and "It does not automatically mutate `C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb`" in text
        and "Do not open for this branch: `C:\\caeses\\propeller.fdb`" in text
        and "Required object path: `|02_solid|gearcase_final`" in text
        and "Required wall identity: `gearcase_wall`" in text
        and "Block A - Missing Parameters Only" in text
        and "Block E - Geometry Contract Reminder" in text
        and "Manual Geometry Acceptance" in text
        and "Scaffold Audit" in text
        and "hubBoreProbeRadiusMm=25.7175" in text
        and "Feature Exposure Checklist" in text
        and "Post-Save Probe" in text
        and "TIP0.15 Gearcase Pre-Edit Application Aid" in workflow
        and "Manual Pre-Edit Current Branch Refresh" in workflow
        and "Gearcase Application Aid Geometry Contract" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_preedit_application_aid",
        ok,
        "Manual-only CAESES application aid gives copyable parameter/readback/export blocks without blind source-file mutation.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "aidFscPath": str(aid_fsc_path),
            "status": aid.get("status"),
        },
    )


def test_caeses44_current_branch_manual_operator_card(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-manual-operator-card.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_MANUAL_OPERATOR_CARD_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    card = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    checklist = set(card.get("manualChecklist") or [])
    visual_acceptance = set(card.get("manualVisualAcceptance") or [])
    params = card.get("currentPropellerParameters") or {}
    scaffold = card.get("featureScaffoldAudit") or {}
    ok = (
        card.get("status") == "CURRENT_BRANCH_MANUAL_OPERATOR_CARD_READY_WAITING_FOR_CAESES_SAVE"
        and card.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and card.get("currentBranchStatus") in {
            "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE",
            "CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY",
        }
        and card.get("currentSourceEvidenceFresh") is False
        and card.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and card.get("requiredWallName") == "gearcase_wall"
        and card.get("noseConeDecision")
        == "Keep the existing hub as propeller geometry; add the smooth outboard-style nose cone as a separate stationary gearcase_final body that covers the flat hub face and center bore."
        and card.get("postSaveCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
        and card.get("waitThenRunCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        and str(card.get("hubBoreChecklist", "")).endswith("CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md")
        and str(card.get("hubBoreRepairOperator", "")).endswith("CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json")
        and (card.get("surface169UnclassifiedWall") or {}).get("name") == "rotating_fluid-solid:1-stationary_fluid-solid_169"
        and card.get("hubBoreProbeRadiusMm") == 25.7175
        and card.get("rootCoverageRadiusMm") == 51.435
        and card.get("readyForMesh") is False
        and card.get("readyForDoeRso") is False
        and params.get("TIP_PARAMETER") == "0.15"
        and params.get("TIP_SMOOTHING") == "0.15"
        and params.get("PITCH_DELTA") == "0.47855286751601"
        and scaffold.get("status") == "ROOT_DISK_SHOULDER_SOLID_SCAFFOLD_READY"
        and scaffold.get("rootCloseDiskCoversBore") is True
        and scaffold.get("hubRadiusShoulderCoversFlatFace") is True
        and scaffold.get("fourPatchBrepSolid") is True
        and "The root close disk covers the visible center bore." in visual_acceptance
        and "The smooth nose points upstream and does not merge into |02_solid|final as a rotating prop wall."
        in visual_acceptance
        and "Open the exact source project above in CAESES 4.4." in checklist
        and "Create or reset GEARCASE_NOSE_LENGTH, GEARCASE_TIP_RADIUS, GEARCASE_BLEND_LENGTH, GEARCASE_BORE_PLUG_RADIUS, and GEARCASE_BORE_AFT_Z." in checklist
        and "Expose the BRep as exactly |02_solid|gearcase_final." in checklist
        and "Apply gearcase_wall to the stationary fairing body." in checklist
        and row_map.get(("open", "source_project"), {}).get("status") == "manual_open"
        and row_map.get(("create", "production_object"), {}).get("value") == "|02_solid|gearcase_final"
        and row_map.get(("create", "stationary_wall_identity"), {}).get("value") == "gearcase_wall"
        and row_map.get(("geometry_decision", "hub_plus_stationary_nose_cone"), {}).get("status")
        == "required"
        and "Keep the existing hub as propeller geometry"
        in row_map.get(("geometry_decision", "hub_plus_stationary_nose_cone"), {}).get("value", "")
        and row_map.get(("parameter", "GEARCASE_NOSE_LENGTH"), {}).get("value") == "142.875"
        and row_map.get(("parameter", "GEARCASE_BORE_PLUG_RADIUS"), {}).get("value") == "25.7175"
        and row_map.get(("parameter", "GEARCASE_BORE_AFT_Z"), {}).get("value") == "50.8"
        and row_map.get(("acceptance", "flat_hub_face_and_bore"), {}).get("status") == "manual_visual_check_then_shape_gate"
        and row_map.get(("acceptance", "smooth_outboard_nose_profile"), {}).get("status")
        == "manual_visual_check_then_shape_gate"
        and "nose points upstream" in row_map.get(("acceptance", "smooth_outboard_nose_profile"), {}).get("note", "").lower()
        and row_map.get(("acceptance", "separated_reporting"), {}).get("status") == "required"
        and row_map.get(("post_save", "guarded_pipeline"), {}).get("status") == "run_after_save_and_close"
        and row_map.get(("post_save", "wait_then_run_guarded_pipeline"), {}).get("status") == "optional_run_before_or_after_save"
        and "invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        in row_map.get(("post_save", "wait_then_run_guarded_pipeline"), {}).get("value", "")
        and "Do not use `C:\\caeses\\propeller.fdb` for this branch." in text
        and "## Hub Nose-Cone Decision" in text
        and "The missing outboard-context geometry is the smooth upstream nose/bullet" in text
        and "Object path: `|02_solid|gearcase_final`" in text
        and "Wall identity: `gearcase_wall`" in text
        and "| `GEARCASE_NOSE_LENGTH` | `142.875` |" in text
        and "| `GEARCASE_BORE_PLUG_RADIUS` | `25.7175` |" in text
        and "Large unclassified rotating wall: `rotating_fluid-solid:1-stationary_fluid-solid_169`" in text
        and "| `TIP_PARAMETER` | `0.15` |" in text
        and "Shape gate probes center-bore closure at `25.7175 mm` and root coverage at `51.435 mm`." in text
        and "finite-tip, non-lumpy, upstream fairing profile" in text
        and "## Visual Acceptance" in text
        and "Optional Wait-Then-Run Command" in text
        and "invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru" in text
        and "not a rotating hub cap and not a complete lower-unit/skeg model" in text
        and "CURRENT_BRANCH_MANUAL_OPERATOR_CARD_READY_WAITING_FOR_CAESES_SAVE" in script
        and "WAIT_FOR_SAVE" in script
        and "HUB_BORE_CHECKLIST" in script
        and "GEARCASE_BORE_PLUG_RADIUS" in script
        and "APPLICATION_AID" in script
        and "Current Branch Manual Operator Card" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_manual_operator_card",
        ok,
        "Generated one-page CAESES operator card keeps the manual gearcase save tied to current gate artifacts.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": card.get("status"),
        },
    )


def test_caeses44_current_branch_nosecone_gui_runbook(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-nosecone-gui-runbook.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    runbook = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    gui_steps = set(runbook.get("guiSteps") or [])
    visual = set(runbook.get("visualAcceptance") or [])
    params = runbook.get("currentPropellerParameters") or {}
    targets = runbook.get("targets") or {}
    ok = (
        runbook.get("status") == "CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_READY_WAITING_FOR_MANUAL_SAVE"
        and runbook.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and runbook.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and runbook.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and runbook.get("currentSourceEvidenceFresh") is False
        and runbook.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and runbook.get("requiredWallName") == "gearcase_wall"
        and runbook.get("manualOnly") is True
        and runbook.get("scriptedFdbMutation") is False
        and runbook.get("readyForAct") is False
        and runbook.get("readyForMesh") is False
        and runbook.get("readyForDoeRso") is False
        and "Keep the existing hub as propeller geometry" in runbook.get("noseConeDecision", "")
        and targets.get("noseLengthMm") == 142.875
        and targets.get("tipRadiusMm") == 5
        and targets.get("blendLengthMm") == 7.5
        and params.get("TIP_PARAMETER") == "0.15"
        and params.get("RAKE_TIP") == "0.15"
        and params.get("PITCH_DELTA") == "0.47855286751601"
        and "Open the active current-branch sourceProject in CAESES 4.4." in gui_steps
        and "Expose the final BRep body as exactly |02_solid|gearcase_final." in gui_steps
        and "Assign gearcase_wall identity/color/name to the stationary fairing body." in gui_steps
        and "The root close disk covers the visible center bore." in visual
        and "The smooth nose points upstream and does not merge into |02_solid|final as a rotating prop wall." in visual
        and row_map.get(("source", "active_current_branch_fdb"), {}).get("status") == "manual_open"
        and row_map.get(("source_warning", "C:\\caeses\\propeller.fdb"), {}).get("status")
        == "do_not_open_for_this_branch"
        and row_map.get(("geometry_decision", "hub_plus_stationary_nose_cone"), {}).get("status")
        == "required"
        and row_map.get(("identity", "production_object"), {}).get("value") == "|02_solid|gearcase_final"
        and row_map.get(("identity", "stationary_wall"), {}).get("value") == "gearcase_wall"
        and row_map.get(("acceptance", "flat_face_and_bore_coverage"), {}).get("status")
        == "manual_check_then_shape_gate"
        and row_map.get(("acceptance", "smooth_radius_profile"), {}).get("status")
        == "manual_check_then_shape_gate"
        and row_map.get(("post_save", "guarded_pipeline"), {}).get("status") == "run_after_save_and_close"
        and "Do not open `C:\\caeses\\propeller.fdb` for this branch." in text
        and "The existing hub remains propeller geometry" in text
        and "Production object: `|02_solid|gearcase_final`" in text
        and "Stationary wall identity: `gearcase_wall`" in text
        and "`TIP_PARAMETER` | `0.15`" in text
        and "bind manual CAESES geometry editing, ACT refresh, and CFD load accounting to one authoritative geometry master" in workflow
        and "CURRENT_BRANCH_NOSECONE_GUI_RUNBOOK_READY_WAITING_FOR_MANUAL_SAVE" in script
        and "STALE_BASE_PROJECT" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_nosecone_gui_runbook",
        ok,
        "Current-branch CAESES GUI runbook supersedes stale sample-path instructions and keeps the manual nose-cone edit bound to the active source.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": runbook.get("status"),
        },
    )


def test_caeses44_current_branch_gearcase_exposure_checklist(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-gearcase-exposure-checklist.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    checklist = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    minimal = set(checklist.get("minimalExposurePath") or [])
    readback = set(checklist.get("readbackCommands") or [])
    rejection = set(checklist.get("rejectionRules") or [])
    acceptance = set(checklist.get("acceptanceGates") or [])
    params = checklist.get("currentPropellerParameters") or {}
    ok = (
        checklist.get("status") == "CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_READY_WAITING_FOR_MANUAL_SAVE"
        and checklist.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and checklist.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and checklist.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and checklist.get("currentSourceEvidenceFresh") is False
        and checklist.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and checklist.get("requiredWallName") == "gearcase_wall"
        and checklist.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and checklist.get("requiredPropObjectPath") == "|02_solid|final"
        and checklist.get("manualGuiEditRequired") is True
        and checklist.get("scriptedFdbMutation") is False
        and checklist.get("readyForAct") is False
        and checklist.get("readyForMesh") is False
        and checklist.get("readyForDoeRso") is False
        and params.get("TIP_PARAMETER") == "0.15"
        and params.get("RAKE_TIP") == "0.15"
        and "Expose, reference, or copy the final fairing output so it resolves as |02_solid|gearcase_final." in minimal
        and "Confirm |02_solid|final remains the rotating propeller only." in minimal
        and "|02_solid|gearcase_final.exportStep(\"gearcase_final.step\")" in readback
        and "|02_solid|gearcase_final.exportSat(\"gearcase_final.sat\")" in readback
        and "Do not use |02_solid|hub as the stationary gearcase fairing." in rejection
        and "Do not use |02_solid|final as the stationary gearcase fairing." in rejection
        and "object-path probe exports a non-empty dedicated gearcase_final STEP/SAT" in acceptance
        and "gearcase_wall is excluded from prop-only KT/KQ/eta and shaft torque" in acceptance
        and row_map.get(("source", "active_current_branch_fdb"), {}).get("status") == "manual_open"
        and row_map.get(("source_warning", "C:\\caeses\\propeller.fdb"), {}).get("status")
        == "do_not_open_for_this_branch"
        and row_map.get(("identity", "production_object"), {}).get("value") == "|02_solid|gearcase_final"
        and row_map.get(("identity", "stationary_wall"), {}).get("value") == "gearcase_wall"
        and row_map.get(("geometry", "hub_remains_prop_geometry"), {}).get("status") == "required"
        and row_map.get(("post_save", "guarded_pipeline"), {}).get("status") == "run_after_save_and_close"
        and "Open: `C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb`" in text
        and "Do not open for this branch: `C:\\caeses\\propeller.fdb`" in text
        and "Production object: `|02_solid|gearcase_final`" in text
        and "Stationary wall identity: `gearcase_wall`" in text
        and "Do not use |02_solid|hub as the stationary gearcase fairing." in text
        and "Do not use |02_solid|final as the stationary gearcase fairing." in text
        and "Current Branch Gearcase Exposure Checklist" in workflow
        and "CURRENT_BRANCH_GEARCASE_EXPOSURE_CHECKLIST_READY_WAITING_FOR_MANUAL_SAVE" in script
        and "STALE_BASE_PROJECT" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_gearcase_exposure_checklist",
        ok,
        "Current-branch gearcase exposure checklist replaces stale sample-path instructions and focuses the operator on making gearcase_final exportable.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": checklist.get("status"),
        },
    )


def test_caeses44_current_branch_authoritative_index(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-authoritative-index.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_AUTHORITATIVE_INDEX_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_AUTHORITATIVE_INDEX_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_AUTHORITATIVE_INDEX_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    index = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("key")): row for row in rows}
    authoritative_keys = {row.get("key") for row in index.get("authoritativeArtifacts") or []}
    superseded_keys = {row.get("key") for row in index.get("supersededArtifacts") or []}
    required_authoritative = {
        "current_branch_status",
        "manual_operator_card",
        "nosecone_gui_runbook",
        "gearcase_exposure_checklist",
        "nosecone_geometry_spec",
        "postgearcase_pipeline",
        "act_refresh_gate",
        "act_fallback_decision_gate",
        "mesh_fluent_preflight_gate",
        "first_cfd_operator_card",
    }
    required_superseded = {
        "old_smooth_nosecone_gui_runbook",
        "old_gearcase_final_exposure_checklist",
        "old_gearcase_operator_steps",
        "old_native_gearcase_feature_scaffold",
        "old_gearcase_postsave_autogate",
    }
    ok = (
        index.get("status") == "CURRENT_BRANCH_AUTHORITATIVE_INDEX_READY_WAITING_FOR_MANUAL_SAVE"
        and index.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and index.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and index.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and index.get("currentSourceEvidenceFresh") is False
        and index.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and index.get("requiredWallName") == "gearcase_wall"
        and index.get("nextGate") == "manual_caeses_save"
        and index.get("nextCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        and index.get("recommendedWaitForSaveCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        and index.get("directPostsaveProbeCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
        and index.get("waitHelperGeometryEvidencePropagation") is True
        and index.get("readyForAct") is False
        and index.get("readyForMesh") is False
        and index.get("readyForDoeRso") is False
        and index.get("geometryReadyForAct") is False
        and required_authoritative.issubset(authoritative_keys)
        and required_superseded.issubset(superseded_keys)
        and row_map.get(("status", "current_branch_authoritative_index"), {}).get("status")
        == "CURRENT_BRANCH_AUTHORITATIVE_INDEX_READY_WAITING_FOR_MANUAL_SAVE"
        and row_map.get(("status", "source_project"), {}).get("path")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and row_map.get(("status", "stale_base_project"), {}).get("status") == "historical_only"
        and row_map.get(("next_gate", "manual_caeses_save"), {}).get("status") == "waiting"
        and row_map.get(("policy", "open_current_branch_only"), {}).get("status") == "required"
        and row_map.get(("policy", "smooth_stationary_outboard_nose"), {}).get("path")
        == "|02_solid|gearcase_final"
        and row_map.get(("policy", "separate_load_accounting"), {}).get("path") == "gearcase_wall"
        and row_map.get(("policy", "installed_act_primary"), {}).get("status") == "required"
        and row_map.get(("policy", "solver_release_block"), {}).get("status") == "blocked"
        and row_map.get(("operator_command", "recommended_wait_for_save"), {}).get("status")
        == "ready_after_caeses_edit_starts"
        and row_map.get(("operator_command", "direct_postsave_probe"), {}).get("status")
        == "ready_after_caeses_save_close"
        and "Polls for the current .fdb to be saved/closed"
        in row_map.get(("operator_command", "recommended_wait_for_save"), {}).get("note", "")
        and "Authoritative Current-Branch Artifacts" in text
        and "Recommended Commands" in text
        and "invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru" in text
        and "The wait helper preserves the post-save wrapper's next gate" in text
        and "Superseded Historical Artifacts" in text
        and "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb" in text
        and "C:\\caeses\\propeller.fdb" in text
        and "`manual_caeses_save`" in text
        and "Smooth stationary outboard nose/gearcase object: `|02_solid|gearcase_final`" in text
        and "Use the installed ACT extension first" in text
        and "No mesh, Fluent, DOE, RSO, or solver release" in text
        and "Current Branch Authoritative Index" in workflow
        and "Current Branch Authoritative Wait Command" in workflow
        and "CURRENT_BRANCH_AUTHORITATIVE_INDEX_READY_WAITING_FOR_MANUAL_SAVE" in script
        and "WAIT_FOR_SAVE_COMMAND" in script
        and "STALE_BASE_PROJECT" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_authoritative_index",
        ok,
        "Current-branch authoritative index consolidates active CAESES/ANSYS artifacts and quarantines stale C:\\caeses runbooks before manual save.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": index.get("status"),
        },
    )


def test_caeses44_current_branch_nosecone_native_feature_card(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-nosecone-native-feature-card.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    fsc_path = repo_root / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    fsc = fsc_path.read_text(encoding="ascii")
    card = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    argument_map = {row.get("name"): row for row in card.get("argumentMap") or []}
    fsc_audit = {row.get("name"): row for row in card.get("fscScaffoldAudit") or []}
    standards = {row.get("name"): row for row in card.get("standardReferences") or []}
    profile_metrics = card.get("profilePreviewMetrics") or {}
    profile_preview = card.get("profilePreview") or []
    acceptance = set(card.get("acceptanceGates") or [])
    ok = (
        card.get("status") == "CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_READY_WAITING_FOR_MANUAL_SAVE"
        and card.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and card.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and card.get("currentBranchStatus") in {
            "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE",
            "CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY",
        }
        and card.get("currentSourceEvidenceFresh") is False
        and card.get("featureDefinitionName") == "GearcaseNoseConeBrep"
        and card.get("featureInstancePath") == "|02_solid|gearcase_final"
        and card.get("requiredWallName") == "gearcase_wall"
        and card.get("fscScaffoldAuditStatus") == "pass"
        and card.get("readyForAct") is False
        and card.get("readyForMesh") is False
        and card.get("readyForDoeRso") is False
        and argument_map.get("hubRadius", {}).get("value") == "57.15"
        and argument_map.get("noseLength", {}).get("value") == "142.875"
        and argument_map.get("tipRadius", {}).get("value") == "5.0"
        and argument_map.get("blendLength", {}).get("value") == "7.5"
        and argument_map.get("rootZ", {}).get("value") == "-63.5"
        and argument_map.get("hubBoreRadius", {}).get("value") == "25.7175"
        and argument_map.get("boreAftZ", {}).get("value") == "50.8"
        and argument_map.get("wallColor", {}).get("value") == "gearcase_wall"
        and fsc_audit.get("root_close_disk", {}).get("status") == "pass"
        and fsc_audit.get("root_cyl_shoulder", {}).get("status") == "pass"
        and fsc_audit.get("bore_plug_outer_surface", {}).get("status") == "pass"
        and fsc_audit.get("bore_plug_aft_cap", {}).get("status") == "pass"
        and fsc_audit.get("bore_plug_colored_brep", {}).get("status") == "pass"
        and fsc_audit.get("smooth_outer_spline", {}).get("status") == "pass"
        and fsc_audit.get("gearcase_final_brep", {}).get("status") == "pass"
        and standards.get("caeses_generic_blade", {}).get("url", "").startswith("https://docs.caeses.com")
        and standards.get("caeses_propeller_design", {}).get("url", "").startswith("https://www.caeses.com")
        and standards.get("ittc_podded_propulsion_2021", {}).get("url", "").startswith("https://www.ittc.info")
        and standards.get("kongsberg_open_water_test", {}).get("url", "").startswith("https://www.kongsbergmaritime.com")
        and standards.get("ittc_open_water_test", {}).get("url", "").startswith("https://ittc.info")
        and profile_metrics.get("status") == "preview_pass_not_fdb_proof"
        and profile_metrics.get("method") == "smoothstep_radius_envelope_preview"
        and profile_metrics.get("previewMaxReverseGrowthMm") == 0.0
        and len(profile_preview) >= 8
        and profile_preview[0].get("station") == "root_face"
        and profile_preview[1].get("station") == "shoulder_end"
        and abs(as_float(profile_preview[0].get("radiusMm")) - 57.15) < 1.0e-9
        and abs(as_float(profile_preview[-1].get("radiusMm")) - 5.0) < 1.0e-9
        and row_map.get(("source", "active_current_branch_fdb"), {}).get("status") == "manual_open"
        and row_map.get(("source_warning", "stale_base_project"), {}).get("status") == "do_not_open"
        and row_map.get(("feature", "GearcaseNoseConeBrep"), {}).get("status") == "native_caeses_feature_definition"
        and row_map.get(("object", "production_object"), {}).get("value") == "|02_solid|gearcase_final"
        and row_map.get(("wall", "stationary_wall_identity"), {}).get("value") == "gearcase_wall"
        and row_map.get(("profile_metric", "smoothstep_radius_preview"), {}).get("status") == "preview_pass_not_fdb_proof"
        and row_map.get(("profile_preview", "root_face"), {}).get("status") == "intended_shape"
        and "|02_solid|gearcase_final exists as an exportable BRep body." in acceptance
        and "gearcase_wall exists as a stationary wall identity on the nose-cone body." in acceptance
        and "Zero-iteration or short MRF topology gate reports no large unclassified rotating wall like surface _169." in acceptance
        and "Feature definition: `GearcaseNoseConeBrep`" in text
        and "Production object: `|02_solid|gearcase_final`" in text
        and "Wall identity: `gearcase_wall`" in text
        and "Scaffold audit: `pass`" in text
        and "## Nose Profile Preview" in text
        and "| `hubBoreRadius` | `set_bore_plug` | `25.7175` |" in text
        and "| `boreAftZ` | `set_bore_plug` | `50.8` |" in text
        and "Do not union the nose cone into |02_solid|final." in text
        and "Shape gate reports smoothNoseRadiusProfile=True" in text
        and "Use a native CAESES 4.4 parametric smooth stationary nose-cone feature" in text
        and "GearcaseNoseConeBrep" in workflow
        and "CODEX_GEARCASE_FEATURE|created|gearcase_final" in fsc
        and "bore_cyl_brep([bore_outer_surface]).setColor(wallColor)" in fsc
        and "HUB_BORE_REPAIR" in script
        and "smoothstep_radius_envelope_preview" in script
        and "CURRENT_BRANCH_NOSECONE_NATIVE_FEATURE_CARD_READY_WAITING_FOR_MANUAL_SAVE" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_nosecone_native_feature_card",
        ok,
        "Current-branch native CAESES nose-cone feature card maps the smooth gearcase_final body, arguments, scaffold audit, and standards rationale.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": card.get("status"),
            "fscScaffoldAuditStatus": card.get("fscScaffoldAuditStatus"),
        },
    )


def test_caeses44_current_branch_doe_rso_manifest(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-doe-rso-manifest.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_DOE_RSO_MANIFEST_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    manifest = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    variables = {row.get("name"): row for row in manifest.get("variables") or []}
    gates = {row.get("name"): row for row in manifest.get("releaseGates") or []}
    stages = {row.get("stage"): row for row in manifest.get("doeSequence") or []}
    outputs = set(manifest.get("outputResponses") or [])
    refs = {row.get("name"): row for row in manifest.get("references") or []}
    expected_names = {
        "RADIUS",
        "NOB",
        "RADIUS_HUB_NORMALIZED",
        "TIP_PARAMETER",
        "CAMBER_VALUE",
        "CHORD_AT_HUB",
        "PITCH_DELTA",
        "SKEW_TIP",
        "RAKE_TIP",
        "TIP_SMOOTHING",
        "GEARCASE_NOSE_LENGTH",
        "GEARCASE_TIP_RADIUS",
        "GEARCASE_BLEND_LENGTH",
    }
    ok = (
        manifest.get("status") == "CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_MRF_INITIALIZER_PHYSICS"
        and manifest.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and manifest.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS"
        and manifest.get("currentSourceEvidenceFresh") is True
        and manifest.get("installedActNoSolvePass") is True
        and manifest.get("readyForMesh") is True
        and manifest.get("readyForFluentMrf") is True
        and manifest.get("mrfInitializerPhysicsStatus")
        == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
        and manifest.get("mrfInitializerPhysicsBlocked") is True
        and manifest.get("mrfInitializerAbsEta0") > 40.0
        and manifest.get("blockedByMrfPropWallLabels") is False
        and manifest.get("mrfPropWallSelectionNamed") is False
        and manifest.get("mrfPropWallSelectionRepaired") is True
        and manifest.get("mrfPropWallReportingClean") is True
        and manifest.get("installedMrfReportingPass") is True
        and manifest.get("readyForSolverDoeRso") is False
        and manifest.get("readyForWorkbenchDoe") is False
        and manifest.get("expectedWorkbenchParameterCount") == 13
        and manifest.get("parameterMapIncludesP1ToP13") is True
        and expected_names.issubset(set(manifest.get("parameterNames") or []))
        and set(manifest.get("gearcaseParameters") or [])
        == {"GEARCASE_BLEND_LENGTH", "GEARCASE_NOSE_LENGTH", "GEARCASE_TIP_RADIUS"}
        and variables.get("PITCH_DELTA", {}).get("role") == "first_cfd_screening"
        and variables.get("PITCH_DELTA", {}).get("lower") == 0.45855
        and variables.get("PITCH_DELTA", {}).get("upper") == 0.49855
        and variables.get("SKEW_TIP", {}).get("role") == "first_cfd_screening"
        and variables.get("RAKE_TIP", {}).get("role") == "first_cfd_screening"
        and variables.get("TIP_PARAMETER", {}).get("role") == "geometry_cleanup_no_solve_only"
        and variables.get("TIP_SMOOTHING", {}).get("status") == "hold_for_first_cfd"
        and variables.get("GEARCASE_NOSE_LENGTH", {}).get("role") == "installed_geometry_screening_after_baseline"
        and variables.get("GEARCASE_TIP_RADIUS", {}).get("status") == "no_solve_then_second_stage"
        and variables.get("GEARCASE_BLEND_LENGTH", {}).get("upper") == 12.0
        and gates.get("manual_caeses_save", {}).get("status") == "pass"
        and gates.get("geometry_shape_gate", {}).get("status") == "pass"
        and gates.get("domain_load_accounting_gate", {}).get("status") == "pass"
        and gates.get("installed_act_no_solve_gate", {}).get("status") == "pass"
        and gates.get("mesh_fluent_preflight_gate", {}).get("status")
        == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and gates.get("first_cfd_gate", {}).get("status") == "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS"
        and gates.get("mrf_initializer_physics_gate", {}).get("status")
        == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
        and stages.get("S0_no_solve_geometry_envelope", {}).get("status") == "pass_no_solve_dp_replay"
        and stages.get("S1_single_converged_baseline", {}).get("status") == "blocked_mrf_initializer_physics"
        and stages.get("S2_small_screening_doe", {}).get("status") == "blocked_until_converged_baseline_pass"
        and stages.get("S4_response_surface_optimization", {}).get("status") == "blocked_until_doe_quality_pass"
        and "KT" in outputs
        and "KQ" in outputs
        and "eta0" in outputs
        and "gearcase_wall_axial_force_N" in outputs
        and "load_monitor_flatness_percent" in outputs
        and manifest.get("solverCorePolicy") == "floor(elements / 60000), max 12 cores"
        and row_map.get(("parameter", "GEARCASE_NOSE_LENGTH"), {}).get("status") == "no_solve_then_second_stage"
        and row_map.get(("parameter", "PITCH_DELTA"), {}).get("status") == "candidate_input"
        and row_map.get(("release_gate", "mesh_fluent_preflight_gate"), {}).get("status")
        == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and "DOE / RSO Sequence" in text
        and "`S0_no_solve_geometry_envelope`" in text
        and "`S4_response_surface_optimization`" in text
        and "`GEARCASE_NOSE_LENGTH`" in text
        and "Do not run Fluent MRF continuation, DesignXplorer, optiSLang, or RSO" in text
        and "blocked_mrf_initializer_physics" in text
        and "clean blade/hub wall accounting" in text
        and "floor(elements / 60000), max 12 cores" in text
        and "Current Branch DOE/RSO Manifest" in workflow
        and refs.get("ANSYS Design Exploration", {}).get("url", "").startswith("https://ansyshelp.ansys.com")
        and refs.get("ANSYS optiSLang", {}).get("url", "").startswith("https://www.ansys.com")
        and "CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_MRF_INITIALIZER_PHYSICS" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_doe_rso_manifest",
        ok,
        "Current-branch DOE/RSO manifest stages P1-P13 from no-solve geometry through baseline CFD, screening DOE, installed gearcase sensitivity, and final response-surface optimization.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": manifest.get("status"),
            "expectedWorkbenchParameterCount": manifest.get("expectedWorkbenchParameterCount"),
        },
    )


def test_caeses44_current_branch_output_objective_contract(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-output-objective-contract.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    contract = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    outputs = {row.get("name"): row for row in contract.get("outputParameters") or []}
    constraints = {row.get("name"): row for row in contract.get("constraints") or []}
    gates = {row.get("name"): row for row in contract.get("releaseGates") or []}
    refs = {row.get("name"): row for row in contract.get("references") or []}
    objective = contract.get("objectivePolicy") or {}
    required_output_names = {
        "prop_only_thrust_N",
        "prop_only_torque_Nm",
        "KT",
        "KQ",
        "eta0",
        "gearcase_wall_axial_force_N",
        "installed_total_axial_force_N",
        "mass_imbalance_percent",
        "load_monitor_flatness_percent",
        "prop_yplus_p95",
        "gearcase_yplus_p95",
        "min_pressure_or_cavitation_margin",
    }
    ok = (
        contract.get("status") == "CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_READY_BLOCKED_BY_GEOMETRY_GATE"
        and contract.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and contract.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and contract.get("currentSourceEvidenceFresh") is False
        and contract.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and contract.get("requiredWallName") == "gearcase_wall"
        and contract.get("readyForWorkbenchOutputs") is False
        and contract.get("readyForDoeRso") is False
        and contract.get("diameterM") == 0.381
        and contract.get("propRpm") == 1520
        and set(outputs) == required_output_names
        and outputs.get("prop_only_thrust_N", {}).get("workbenchName") == "O01_PROP_THRUST_N"
        and outputs.get("prop_only_torque_Nm", {}).get("workbenchName") == "O02_PROP_TORQUE_NM"
        and outputs.get("KT", {}).get("formula") == "T / (rho * n^2 * D^4)"
        and outputs.get("KQ", {}).get("formula") == "Q / (rho * n^2 * D^5)"
        and outputs.get("eta0", {}).get("workbenchName") == "O05_ETA0_PROP_ONLY"
        and outputs.get("eta0", {}).get("role") == "objective_candidate"
        and outputs.get("gearcase_wall_axial_force_N", {}).get("source")
        == "Fluent force report on stationary gearcase_wall"
        and outputs.get("mass_imbalance_percent", {}).get("gate") == "convergence_quality_gate"
        and outputs.get("gearcase_yplus_p95", {}).get("gate") == "mesh_quality_gate"
        and constraints.get("eta0_physical_upper_bound", {}).get("workbenchName") == "C01_ETA0_LE_1"
        and constraints.get("eta0_physical_upper_bound", {}).get("upper") == 1.0
        and constraints.get("mass_balance_limit", {}).get("upper") == 0.5
        and constraints.get("load_flatness_limit", {}).get("upper") == 2.0
        and constraints.get("gearcase_excluded_from_prop_reports", {}).get("source") == "gearcase_wall"
        and objective.get("primaryObjectiveAfterBaseline") == "maximize O05_ETA0_PROP_ONLY"
        and objective.get("firstBaselineObjective") == "none; establish a converged reference before optimization"
        and "C01_ETA0_LE_1" in set(objective.get("requiredConstraints") or [])
        and row_map.get(("output", "KT"), {}).get("workbenchName") == "O03_KT_PROP_ONLY"
        and row_map.get(("output", "gearcase_wall_axial_force_N"), {}).get("workbenchName")
        == "O06_GEARCASE_AXIAL_N"
        and row_map.get(("constraint", "eta0_physical_upper_bound"), {}).get("status") == "hard_fail"
        and row_map.get(("release_gate", "doe_rso"), {}).get("status")
        == "CURRENT_BRANCH_DOE_RSO_MANIFEST_READY_BLOCKED_BY_GEOMETRY_GATE"
        and gates.get("manual_caeses_save", {}).get("status") == "manual_caeses_save"
        and gates.get("mesh_fluent_preflight", {}).get("status") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_GEOMETRY_DOMAIN"
        and "Workbench Output Parameters" in text
        and "`O05_ETA0_PROP_ONLY`" in text
        and "`C01_ETA0_LE_1`" in text
        and "gearcase_wall as a separate installed-load response" in text
        and "Current Branch Output Objective Contract" in workflow
        and refs.get("PyFluent force monitors", {}).get("url", "").startswith("https://fluent.docs.pyansys.com")
        and refs.get("Fluent Report Definitions", {}).get("url", "").startswith("https://storage.ansys.com")
        and refs.get("Ansys Design Exploration", {}).get("url", "").startswith("https://ansyshelp.ansys.com")
        and "CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_READY_BLOCKED_BY_GEOMETRY_GATE" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_output_objective_contract",
        ok,
        "Current-branch output/objective contract defines Fluent report surfaces, Workbench-safe output names, optimizer constraints, and gearcase load separation before RSO.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": contract.get("status"),
            "outputCount": len(outputs),
            "constraintCount": len(constraints),
        },
    )


def test_caeses44_current_branch_output_extraction_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-output-extraction-gate.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    reject_conditions = {row.get("condition") for row in gate.get("rejectRules") or []}
    report_file_names = {row.get("name") for row in gate.get("reportFiles") or []}
    expected_outputs = set(gate.get("expectedWorkbenchOutputs") or [])
    expected_constraints = set(gate.get("expectedConstraints") or [])
    ok = (
        gate.get("status") == "CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_READY_BLOCKED_MISSING_CONVERGED_MRF"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and gate.get("currentSourceEvidenceFresh") is False
        and gate.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("requiredWallName") == "gearcase_wall"
        and gate.get("outputObjectiveContract").endswith("CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.json")
        and gate.get("readyForWorkbenchOutputs") is False
        and gate.get("readyForDoeRso") is False
        and gate.get("passStatusWhenSatisfied")
        == "CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_PASS_READY_FOR_WORKBENCH_OUTPUT_IMPORT"
        and len(expected_outputs) == 12
        and "O01_PROP_THRUST_N" in expected_outputs
        and "O05_ETA0_PROP_ONLY" in expected_outputs
        and "O12_MIN_PRESSURE_MARGIN" in expected_outputs
        and len(expected_constraints) == 5
        and "C01_ETA0_LE_1" in expected_constraints
        and "C05_GEARCASE_EXCLUDED" in expected_constraints
        and "eta0 > 1.0 or eta0 <= 0.0" in reject_conditions
        and "KQ <= 0" in reject_conditions
        and "gearcase_wall missing or gearcase_wall merged into prop-only surfaces" in reject_conditions
        and "mass imbalance > 0.5%" in reject_conditions
        and "load flatness > 2%" in reject_conditions
        and report_file_names
        == {
            "workbench_outputs.csv",
            "workbench_outputs.json",
            "prop_load_history.csv",
            "gearcase_load_history.csv",
            "quality_history.csv",
        }
        and row_map.get(("schema", "O01_PROP_THRUST_N"), {}).get("status") == "required"
        and row_map.get(("schema", "O05_ETA0_PROP_ONLY"), {}).get("source") == "postprocess from KT and KQ"
        and row_map.get(("schema", "C01_ETA0_LE_1"), {}).get("source") == "O05_ETA0_PROP_ONLY"
        and row_map.get(("schema", "rowRejectReason"), {}).get("status") == "required"
        and row_map.get(("reject_rule", "missing_or_merged_gearcase_wall"), {}).get("condition")
        == "gearcase_wall missing or gearcase_wall merged into prop-only surfaces"
        and row_map.get(("report_file", "workbench_outputs.csv"), {}).get("status") == "required"
        and "Workbench Output Row Schema" in text
        and "Reject Rules" in text
        and "`O05_ETA0_PROP_ONLY`" in text
        and "`C01_ETA0_LE_1`" in text
        and "gearcase_wall" in text
        and "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb" in text
        and "Current Branch Output Extraction Gate" in workflow
        and "CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_READY_BLOCKED_MISSING_CONVERGED_MRF" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_output_extraction_gate",
        ok,
        "Current-branch output extraction gate maps O01-O12 and C01-C05 into a fail-closed Workbench row schema and rejects stale, unconverged, unphysical, or gearcase-contaminated rows before RSO.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": gate.get("status"),
            "expectedOutputCount": len(expected_outputs),
            "expectedConstraintCount": len(expected_constraints),
        },
    )


def test_caeses44_current_branch_workbench_output_converter(repo_root, checks):
    script_path = repo_root / "tools" / "convert-caeses44-current-branch-mrf-to-workbench-outputs.py"
    preview_dir = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_PREVIEW_20260531"
    preview_json_path = preview_dir / "workbench_outputs.json"
    preview_csv_path = preview_dir / "workbench_outputs.csv"
    prop_history_path = preview_dir / "prop_load_history.csv"
    gearcase_history_path = preview_dir / "gearcase_load_history.csv"
    quality_history_path = preview_dir / "quality_history.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    workflow = workflow_path.read_text(encoding="ascii")
    converter = import_workbench_output_converter(repo_root)
    contract = load_json(repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_OBJECTIVE_CONTRACT_20260531.json")
    gate = load_json(repo_root / "plans" / "CAESES44_CURRENT_BRANCH_OUTPUT_EXTRACTION_GATE_20260531.json")
    preview = load_json(preview_json_path)
    preview_rows = load_csv(preview_csv_path)
    prop_history_rows = load_csv(prop_history_path)
    gearcase_history_rows = load_csv(gearcase_history_path)
    quality_history_rows = load_csv(quality_history_path)
    status = {
        "currentSourceEvidenceFresh": True,
        "sourceProject": "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb",
        "sourceProjectLastWriteUtcLatestPreflight": "2026-05-31T12:00:00Z",
    }
    sample_reports = []
    for iteration, thrust, torque, gearcase in (
        (100, 1490.0, 129.0, -101.0),
        (150, 1498.0, 129.5, -100.5),
        (200, 1500.0, 130.0, -100.0),
    ):
        sample_reports.append(
            {
                "iteration": iteration,
                "massFlowImbalancePctOfInlet": 0.1,
                "installedWallGroupReports": {
                    "prop_coefficient": {
                        "available": True,
                        "surfaces": ["prop_wall"],
                        "force": [thrust, 0.0, 0.0],
                        "momentXNm": torque,
                    },
                    "gearcase": {
                        "available": True,
                        "surfaces": ["gearcase_wall"],
                        "force": [gearcase, 0.0, 0.0],
                        "momentXNm": 0.0,
                        "yPlusP95": 95.0,
                    },
                    "full_system": {
                        "available": True,
                        "surfaces": ["prop_wall", "gearcase_wall"],
                        "force": [thrust + gearcase, 0.0, 0.0],
                        "momentXNm": torque,
                    },
                },
                "installedLoadAccounting": {
                    "propCoefficientSurfaces": ["prop_wall"],
                    "shaftTorqueSurfaces": ["prop_wall"],
                    "gearcaseWallSurfaces": ["gearcase_wall"],
                    "gearcaseIncludedInShaftTorque": False,
                    "fullSystemAxialForceSurfaces": ["prop_wall", "gearcase_wall"],
                },
                "loadingHealth": {
                    "yPlus": {"p95": 110.0},
                    "pressurePa": {"min": -5000.0},
                },
            }
        )
    accepted_summary = {
        "success": True,
        "diameterM": 0.381,
        "rho": 998.2,
        "nRevS": 1520.0 / 60.0,
        "inletVelocityMS": 12.96376,
        "reports": sample_reports[-1],
        "monitorSamples": sample_reports,
    }
    accepted = converter.build_output_package(
        accepted_summary,
        contract,
        gate,
        status,
        "DP_TEST_ACCEPTED",
        "C:\\fake\\accepted_mrf_summary.json",
    )
    accepted_row = accepted["workbenchRows"][0]
    eta_fail_summary = json.loads(json.dumps(accepted_summary))
    eta_fail_summary["reports"]["installedWallGroupReports"]["prop_coefficient"]["momentXNm"] = 40.0
    eta_fail_summary["monitorSamples"][-1]["installedWallGroupReports"]["prop_coefficient"]["momentXNm"] = 40.0
    eta_failed = converter.build_output_package(
        eta_fail_summary,
        contract,
        gate,
        status,
        "DP_TEST_ETA_REJECT",
        "C:\\fake\\eta_fail_mrf_summary.json",
    )
    eta_failed_row = eta_failed["workbenchRows"][0]
    ok = (
        preview.get("status") == "WORKBENCH_OUTPUT_ROW_REJECTED"
        and preview.get("row", {}).get("rowStatus") == "rejected"
        and "missing converged MRF summary" in preview.get("row", {}).get("rowRejectReason", "")
        and len(preview_rows) == 1
        and preview_rows[0].get("rowStatus") == "rejected"
        and preview_rows[0].get("O05_ETA0_PROP_ONLY") == ""
        and prop_history_rows == []
        and gearcase_history_rows == []
        and quality_history_rows == []
        and accepted_row.get("rowStatus") == "accepted"
        and accepted_row.get("rowRejectReason") == ""
        and 0.90 < as_float(accepted_row.get("O05_ETA0_PROP_ONLY")) < 1.0
        and 0.0 < as_float(accepted_row.get("O04_KQ_PROP_ONLY")) < 0.1
        and as_float(accepted_row.get("O08_MASS_IMBALANCE_PCT")) == 0.1
        and 0.0 < as_float(accepted_row.get("O09_LOAD_FLATNESS_PCT")) < 2.0
        and accepted_row.get("C05_GEARCASE_EXCLUDED") is True
        and accepted["propHistory"][-1]["O01_PROP_THRUST_N"] == 1500.0
        and accepted["gearcaseHistory"][-1]["O06_GEARCASE_AXIAL_N"] == -100.0
        and accepted["qualityHistory"][-1]["O11_GEARCASE_YPLUS_P95"] == 95.0
        and eta_failed_row.get("rowStatus") == "rejected"
        and "eta0 > 1.0 or eta0 <= 0.0" in eta_failed_row.get("rowRejectReason", "")
        and "build_output_package" in script
        and "workbench_outputs.csv" in script
        and "gearcase_excluded" in script
        and "Current Branch Workbench Output Converter" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_workbench_output_converter",
        ok,
        "Current-branch converter emits Workbench output rows, fails closed without a converged MRF summary, accepts a separated/physical fixture, and rejects eta0 > 1 rows.",
        {
            "scriptPath": str(script_path),
            "previewJsonPath": str(preview_json_path),
            "previewCsvPath": str(preview_csv_path),
            "previewStatus": preview.get("status"),
            "acceptedRowStatus": accepted_row.get("rowStatus"),
            "etaFailedRowStatus": eta_failed_row.get("rowStatus"),
        },
    )


def test_caeses44_current_branch_workbench_output_converter_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-workbench-output-converter-gate.py"
    wrapper_path = repo_root / "tools" / "invoke-caeses44-current-branch-workbench-output-converter.ps1"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    wrapper = wrapper_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    wrapper_checks = gate.get("wrapperChecks") or {}
    hard_stops = {row.get("name"): row for row in gate.get("hardStops") or []}
    ok = (
        gate.get("status") == "CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_READY_BLOCKED_BY_REJECTED_PREVIEW_ROW"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and gate.get("currentSourceEvidenceFresh") is False
        and gate.get("previewRowStatus") == "rejected"
        and "missing converged MRF summary" in gate.get("previewRejectReason", "")
        and gate.get("readyForWorkbenchImport") is False
        and gate.get("readyForDoeRso") is False
        and gate.get("wrapperPath").endswith("invoke-caeses44-current-branch-workbench-output-converter.ps1")
        and gate.get("converterPath").endswith("convert-caeses44-current-branch-mrf-to-workbench-outputs.py")
        and "-AllowRejected -PassThru" in gate.get("previewCommand", "")
        and "-MrfSummary <converged_openprop_pyfluent_mrf_summary.json>" in gate.get("releaseCommandTemplate", "")
        and wrapper_checks.get("wrapperExists") is True
        and wrapper_checks.get("converterExists") is True
        and wrapper_checks.get("requiresExistingMrfSummaryWhenProvided") is True
        and wrapper_checks.get("supportsRejectedPreviewRows") is True
        and wrapper_checks.get("blocksRejectedRowsByDefault") is True
        and wrapper_checks.get("returnsWorkbenchImportReadiness") is True
        and wrapper_checks.get("returnsDoeRsoReadiness") is True
        and wrapper_checks.get("converterWritesWorkbenchOutputs") is True
        and wrapper_checks.get("converterRejectsUnphysicalEta") is True
        and wrapper_checks.get("converterKeepsGearcaseSeparate") is True
        and set(hard_stops) == {
            "missing_mrf_summary",
            "rejected_output_row",
            "gearcase_wall_contamination",
            "unphysical_or_unsettled_solution",
        }
        and row_map.get(("wrapper_check", "blocksRejectedRowsByDefault"), {}).get("status") == "pass"
        and row_map.get(("hard_stop", "rejected_output_row"), {}).get("status") == "hard_stop"
        and row_map.get(("output_file", "workbench_outputs.csv"), {}).get("status") == "required"
        and "Workbench output row rejected" in wrapper
        and "ReadyForDoeRso" in wrapper
        and "AllowRejected" in wrapper
        and "CURRENT_BRANCH_WORKBENCH_OUTPUT_CONVERTER_GATE_READY_BLOCKED_BY_REJECTED_PREVIEW_ROW" in script
        and "Current Branch Workbench Output Converter Gate" in text
        and "Current Branch Workbench Output Converter Gate" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_workbench_output_converter_gate",
        ok,
        "Current-branch Workbench output wrapper and gate block rejected converter rows by default and expose a release command for accepted MRF summaries.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "wrapperPath": str(wrapper_path),
            "status": gate.get("status"),
            "previewRowStatus": gate.get("previewRowStatus"),
        },
    )


def test_caeses44_tip015_gearcase_postsave_autogate(repo_root, checks):
    wrapper_path = repo_root / "tools" / "invoke-caeses44-gearcase-postsave-autogate.ps1"
    script_path = repo_root / "tools" / "build-caeses44-gearcase-postsave-autogate-report.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_POSTSAVE_AUTOGATE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_POSTSAVE_AUTOGATE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_POSTSAVE_AUTOGATE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    run_summary_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_goal_postsave_autogate_20260531_001"
        / "postsave_autogate_summary.json"
    )
    wrapper = wrapper_path.read_text(encoding="utf-8")
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    report = load_json(json_path)
    run_summary = load_json(run_summary_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    ok = (
        report.get("status") == "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE"
        and report.get("sourceProject") == "C:\\caeses\\propeller.fdb"
        and report.get("fdbLastWriteTimeUtc") == "2026-05-27T04:39:12"
        and report.get("skipProbeIfFdbUnchangedSinceUtc") == "2026-05-27T04:39:12"
        and report.get("sourceChangedSinceBlockedProbe") is False
        and report.get("caesesProcessCount") == 0
        and report.get("pidExists") is False
        and report.get("readyForWorkbenchActContinuation") is False
        and report.get("readyForFluentMeshGate") is False
        and report.get("workbenchActRequiredBeforeMesh") is True
        and report.get("readyForDoeRso") is False
        and report.get("handoffStatus") == "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
        and report.get("probeStatus") == "SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
        and (report.get("shapeAcceptanceEvidence") or {}).get("unavailableReason") == "fdb_unchanged_since_blocked_probe"
        and run_summary.get("status") == "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE"
        and "RunProbe = $true" in wrapper
        and "RunDomainGate = (-not [bool]$ProbeOnly)" in wrapper
        and "shapeAcceptanceEvidence = $summary.shapeAcceptanceEvidence" in wrapper
        and "center_bore_closed_at_root" in wrapper
        and "smooth_nose_radius_profile" in wrapper
        and "intended_profile_envelope" in wrapper
        and "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE" in wrapper
        and "unchanged `.fdb` files skip before `CAESES_crt.exe`" in script
        and "shapeAcceptanceEvidence" in script
        and "center_bore_closed_at_root" in script
        and "root_centerline_solid" in script
        and "radius_profile_mostly_tapered" in script
        and "radius_profile_no_abrupt_kink" in script
        and "smooth_nose_radius_profile" in script
        and "intended_profile_envelope" in script
        and "model_fidelity_class" in script
        and "not_full_lower_unit" in script
        and row_map.get(("wrapper", "invoke-caeses44-gearcase-postsave-autogate.ps1"), {}).get("status") == "ready"
        and row_map.get(("source", "C:\\caeses\\propeller.fdb"), {}).get("status") == "unchanged_since_blocked_probe"
        and row_map.get(("shape_evidence", "center_bore_closed_at_root"), {}).get("status") == "not_available"
        and row_map.get(("shape_evidence", "root_centerline_solid"), {}).get("status") == "not_available"
        and row_map.get(("shape_evidence", "smooth_nose_radius_profile"), {}).get("status") == "not_available"
        and row_map.get(("shape_evidence", "intended_profile_envelope"), {}).get("status") == "not_available"
        and row_map.get(("gate", "ready_for_workbench_act_continuation"), {}).get("status") == "not_ready"
        and row_map.get(("gate", "ready_for_fluent_mesh"), {}).get("status") == "not_ready"
        and row_map.get(("gate", "solver_doe_rso"), {}).get("status") == "blocked"
        and "Post-Save Autogate" in text
        and "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE" in text
        and "Smooth nose radius profile" in text
        and "Intended profile envelope match" in text
        and "TIP0.15 Gearcase Post-Save Autogate" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_postsave_autogate",
        ok,
        "Post-save autogate wraps the handoff runner into one command while preserving unchanged-file and shape-gate safety.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "wrapperPath": str(wrapper_path),
            "scriptPath": str(script_path),
            "runSummaryPath": str(run_summary_path),
            "status": report.get("status"),
        },
    )


def test_caeses44_tip015_gearcase_first_cfd_run_contract(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-gearcase-first-cfd-run-contract.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GEARCASE_FIRST_CFD_RUN_CONTRACT_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    contract = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {row.get("name"): row for row in rows}
    cpu_rule = contract.get("cpuRule") or {}
    required_geometry = contract.get("requiredGeometry") or {}
    model_fidelity = contract.get("modelFidelity") or {}
    operating_point = contract.get("operatingPoint") or {}
    current_source_evidence = contract.get("currentSourceEvidence") or {}
    geometry_proof = contract.get("currentGeometryProof") or {}
    ok = (
        contract.get("status") == "GEARCASE_FIRST_CFD_RUN_CONTRACT_READY_WAITING_FOR_ACCEPTED_GEOMETRY"
        and contract.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and contract.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and "Do not open C:\\caeses\\propeller.fdb" in contract.get("stalePathWarning", "")
        and contract.get("readyForFluentMeshGate") is False
        and contract.get("readyForFirstMrfRun") is False
        and contract.get("readyForDoeRso") is False
        and current_source_evidence.get("latestPostsaveSourceMatchesCurrentBranch") is True
        and current_source_evidence.get("latestPostsaveTimestampNewerThanBlockedProbe") is False
        and current_source_evidence.get("postSaveProbeActuallyRan") is False
        and current_source_evidence.get("currentSourceEvidenceFresh") is False
        and geometry_proof.get("shapeEvidencePass") is False
        and geometry_proof.get("shapeSmoothNoseRadiusProfile") is False
        and geometry_proof.get("gearcaseSeparatedForLoadAccounting") is False
        and required_geometry.get("objectPath") == "|02_solid|gearcase_final"
        and required_geometry.get("wallIdentity") == "gearcase_wall"
        and required_geometry.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and required_geometry.get("notFullLowerUnit") is True
        and required_geometry.get("boreFlowPathPolicy") == "closed_or_covered_for_water_only_branch"
        and required_geometry.get("rejectOpenBoreWaterBypass") is True
        and required_geometry.get("requiresSmoothNoseRadiusProfile") is True
        and required_geometry.get("requiresSeparatedGearcaseLoadAccounting") is True
        and required_geometry.get("gearcaseScaleRadiusPolicy") == "radial envelope >= 0.90 * hubRadius for first installed branch"
        and model_fidelity.get("class") == "axisymmetric_outboard_nose_cap"
        and model_fidelity.get("notFullLowerUnit") is True
        and "complete lower-unit/skeg geometry" in set(model_fidelity.get("notModeled") or [])
        and (contract.get("firstCfdBorePolicy") or {}).get("status") == "closed_or_covered_for_water_only_branch"
        and "ITTC Recommended Procedure 7.5-02-03-02.1 Open Water Test"
        in {item.get("source") for item in contract.get("standardBasis", [])}
        and cpu_rule.get("formula") == "min(12, max(1, floor(element_count / 60000)))"
        and cpu_rule.get("exampleElementCount") == 633923
        and cpu_rule.get("exampleCoreCount") == 10
        and cpu_rule.get("maxCores") == 12
        and operating_point.get("name") == "outboard_15x23_29mph_1520rpm"
        and operating_point.get("propRpm") == 1520
        and (contract.get("prerequisiteStatus") or {}).get("currentBranchStatus", {}).get("status") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and (contract.get("prerequisiteStatus") or {}).get("currentBranchPipeline", {}).get("status") == "CURRENT_BRANCH_POSTGEARCASE_PIPELINE_READY_WAITING_FOR_MANUAL_SAVE"
        and (contract.get("prerequisiteStatus") or {}).get("preeditPackage", {}).get("status") == "GEARCASE_PREEDIT_PACKAGE_READY_WAITING_FOR_MANUAL_SAVE"
        and row_map.get("stale_base_fdb", {}).get("status") == "do_not_open_for_current_branch"
        and row_map.get("axisymmetric_outboard_nose_cap", {}).get("status") == "required_for_first_cfd"
        and row_map.get("postsave_autogate", {}).get("status") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and row_map.get("current_source_evidence", {}).get("status") == "blocked_until_current_postsave_probe"
        and row_map.get("accepted_gearcase_domain", {}).get("status") == "blocked_until_postsave_autogate_passes"
        and row_map.get("smooth_nose_radius_profile", {}).get("status") == "blocked_until_shape_gate_pass"
        and row_map.get("bore_no_bypass_gate", {}).get("status") == "blocked_until_shape_and_domain_pass"
        and row_map.get("separated_gearcase_load_accounting", {}).get("status") == "blocked_until_domain_gate_pass"
        and row_map.get("mesh_quality_yplus_gate", {}).get("status") == "blocked_until_mesh_exists"
        and row_map.get("first_signed_mrf_smoke", {}).get("status") == "blocked_until_mesh_quality_yplus_passes"
        and row_map.get("convergence_gate", {}).get("status") == "blocked_until_first_smoke_runs"
        and row_map.get("doe_rso_release", {}).get("status") == "blocked"
        and "recommended_core_count" in script
        and "CURRENT_STATUS" in script
        and "floor(element_count / 60000)" in text
        and "Model Fidelity" in text
        and "axisymmetric_outboard_nose_cap" in text
        and "complete lower-unit/skeg" in text
        and "Do not open for this branch: `C:\\caeses\\propeller.fdb`" in text
        and "Current-source evidence fresh: `False`" in text
        and "Smooth nose radius profile: `False`" in text
        and "Gearcase separated for load accounting: `False`" in text
        and "Reject stale geometry evidence" in text
        and "currentSourceEvidence" in script
        and "First-CFD bore policy" in text
        and "Reject an open through-hub water bypass" in text
        and "Reject a saved gearcase nose that lacks `smoothNoseRadiusProfile` proof." in text
        and "Reject optimization release unless `gearcase_wall` is separated" in text
        and "artificial water bypass" in contract.get("industryDecision", "")
        and "invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru" in text
        and "gearcase_wall` is merged into rotating propeller wall sets" in text
        and "TIP0.15 Gearcase First CFD Run Contract" in workflow
        and "Downstream Current Branch Source Refresh" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_gearcase_first_cfd_run_contract",
        ok,
        "First installed CFD run contract binds accepted gearcase geometry to CPU sizing, mesh/y+, signed-MRF, convergence, and separated reporting gates.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": contract.get("status"),
            "exampleCoreCount": cpu_rule.get("exampleCoreCount"),
        },
    )


def test_caeses44_current_branch_gearcase_operator(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-gearcase-operator.py"
    create_path = repo_root / "tools" / "caeses44-gearcase-final-feature-create-function.fsc"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    probe_summary_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_user_tip014_smooth020_final_probe_detached_20260531_002"
        / "object_path_probe_summary.json"
    )
    skip_proof_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_current_branch_postsave_autogate_commandfixed_20260531_001"
        / "postsave_autogate_summary.json"
    )
    script = script_path.read_text(encoding="utf-8")
    create_source = create_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    report = load_json(json_path)
    rows = load_csv(csv_path)
    probe = load_json(probe_summary_path)
    skip_proof = load_json(skip_proof_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    instructions = set(report.get("operatorInstructions") or [])
    research = report.get("externalResearchCheck") or {}
    current_params = report.get("currentPropellerParameters") or {}
    exposure = report.get("featureDefinitionExposureContract") or {}
    scaffold = report.get("featureScaffoldAudit") or {}
    model_fidelity = report.get("modelFidelity") or {}
    ok = (
        report.get("status") == "CURRENT_BRANCH_GEARCASE_OPERATOR_READY_WAITING_FOR_MANUAL_CAESES_EDIT"
        and report.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and report.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and "Do not open C:\\caeses\\propeller.fdb" in report.get("stalePathWarning", "")
        and report.get("staleOperatorSheet", "").endswith("CAESES44_USER_TIP015_GEARCASE_OPERATOR_STEPS_20260530.md")
        and report.get("sourceProjectLastWriteUtcAtProbe") == "2026-05-30T06:52:00.1368947Z"
        and report.get("latestProbeCompleted") is True
        and probe.get("probeCompleted") is True
        and report.get("latestProbeHasDedicatedGearcase") is False
        and report.get("latestAutogateStatus") == "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE"
        and report.get("latestAutogateHandoffStatus") == "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
        and skip_proof.get("status") == "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE"
        and "-PropFdbRemotePath 'C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb'" in (
            (skip_proof.get("probe") or {}).get("requiredManualEdit") or {}
        ).get("nextProbeCommand", "")
        and "-SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z'" in (
            (skip_proof.get("probe") or {}).get("requiredManualEdit") or {}
        ).get("nextDomainCommand", "")
        and report.get("currentBlockerClassification") == "WAITING_FOR_MANUAL_CAESES_GEARCASE_FINAL_SAVE"
        and report.get("latestDiagnosticFinalStepBytes") == 4268553
        and report.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and report.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and "gearcase_wall" == report.get("requiredWallIdentity")
        and report.get("requiredWallName") == "gearcase_wall"
        and "Expose the final BRep as exactly |02_solid|gearcase_final." in set(report.get("manualChecklist") or [])
        and "Apply gearcase_wall identity to the stationary fairing body." in set(report.get("manualChecklist") or [])
        and exposure.get("instanceMode") == "persistent_feature_instance"
        and exposure.get("requiredAccessibleAttribute") == "gearcase_final"
        and exposure.get("requiredTypeProvider") == "gearcase_final"
        and exposure.get("productionExportObjectPath") == "|02_solid|gearcase_final"
        and model_fidelity.get("class") == "axisymmetric_outboard_nose_cap"
        and model_fidelity.get("notFullLowerUnit") is True
        and "|02_solid|final" in set(report.get("rejectedProductionObjectPaths") or [])
        and report.get("readyForDoeRso") is False
        and current_params.get("TIP_PARAMETER") == "0.15"
        and current_params.get("TIP_SMOOTHING") == "0.15"
        and current_params.get("PITCH_DELTA") == "0.47855286751601"
        and current_params.get("RAKE_TIP") == "0.15"
        and current_params.get("RADIUS") == "190.5"
        and "Keep the existing hub as propeller geometry" in report.get("noseConeDecision", "")
        and "covers the flat hub face and center bore" in report.get("noseConeDecision", "")
        and scaffold.get("status") == "ROOT_DISK_SHOULDER_SOLID_SCAFFOLD_READY"
        and scaffold.get("rootCloseDiskCoversBore") is True
        and scaffold.get("hubRadiusShoulderCoversFlatFace") is True
        and scaffold.get("fourPatchBrepSolid") is True
        and scaffold.get("wallColorApplied") is True
        and scaffold.get("productionResult") is True
        and "root_close" in create_source
        and "revSurface root_cap_surface" in create_source
        and "line root_cyl" in create_source
        and "revSurface root_cyl_surface" in create_source
        and "Save the same sourceProject, then close CAESES before Codex runs the post-save probe." in instructions
        and "Do not open C:\\caeses\\propeller.fdb for this branch." in instructions
        and "Keep the hub as propeller geometry; the smooth nose cone is a separate stationary outboard gearcase fairing." in instructions
        and "Treat this first body as an axisymmetric outboard nose-cap branch, not as a complete lower-unit/skeg model." in instructions
        and "Create a persistent GearcaseNoseConeBrep instance under 02_solid; do not use transient Execute Definition for the production object." in instructions
        and "In the Feature Definition Attributes tab, keep gearcase_final accessible and set it as the type provider when available." in instructions
        and row_map.get(("source", "current_branch_fdb"), {}).get("status") == "open_this_file"
        and row_map.get(("source_warning", "stale_base_fdb"), {}).get("status") == "do_not_open_for_this_branch"
        and row_map.get(("source_warning", "stale_base_fdb"), {}).get("value") == "C:\\caeses\\propeller.fdb"
        and row_map.get(("probe_evidence", "dedicated_gearcase"), {}).get("status") == "missing"
        and row_map.get(("autogate_evidence", "unchanged_guard"), {}).get("status") == "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE"
        and row_map.get(("autogate_evidence", "handoff_status"), {}).get("status") == "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
        and row_map.get(("diagnostic_export", "|02_solid|final"), {}).get("status") == "diagnostic_only"
        and row_map.get(("parameter", "GEARCASE_BULLET_RADIUS"), {}).get("value") == "57.15"
        and row_map.get(("object_path", "|02_solid|gearcase_final"), {}).get("status") == "required"
        and row_map.get(("wall_identity", "gearcase_wall"), {}).get("status") == "required"
        and row_map.get(("feature_definition", "GearcaseNoseConeBrep_instance_mode"), {}).get("status") == "persistent_required"
        and row_map.get(("feature_attribute", "gearcase_final_accessible"), {}).get("status") == "required"
        and row_map.get(("feature_attribute", "gearcase_final_type_provider"), {}).get("status") == "required"
        and row_map.get(("feature_scaffold", "root_close_disk"), {}).get("status") == "required_present"
        and row_map.get(("feature_scaffold", "hub_radius_shoulder"), {}).get("status") == "required_present"
        and row_map.get(("feature_scaffold", "four_patch_solid"), {}).get("status") == "required_present"
        and row_map.get(("post_save_command", "preferred_current_branch_wrapper"), {}).get("status") == "run_after_save_and_close"
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
        in row_map.get(("post_save_command", "preferred_current_branch_wrapper"), {}).get("value", "")
        and row_map.get(("post_save_command", "object_path_and_shape_probe"), {}).get("status") == "underlying_handoff_command"
        and row_map.get(("post_save_command", "preferred_domain_wrapper_after_shape_pass"), {}).get("status") == "hold_until_shape_passes"
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru"
        in row_map.get(("post_save_command", "preferred_domain_wrapper_after_shape_pass"), {}).get("value", "")
        and row_map.get(("post_save_command", "domain_gate_after_shape_pass"), {}).get("status") == "underlying_handoff_command"
        and report.get("postSaveWrapperCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
        and report.get("postShapeDomainWrapperCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru"
        and "-PropFdbRemotePath" in report.get("postSaveProbeCommand", "")
        and "-SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z'" in report.get("postSaveProbeCommand", "")
        and "Use this current branch in place" in text
        and "Do not open `C:\\caeses\\propeller.fdb` for this branch" in text
        and "the hub can remain the propeller hub" in text
        and "axisymmetric_outboard_nose_cap" in text
        and "complete lower-unit/skeg" in text
        and "`TIP_PARAMETER` | `0.15`" in text
        and "`GEARCASE_BULLET_RADIUS` | `57.15` derived" in text
        and "Feature Exposure Checklist" in text
        and "Feature Scaffold Geometry Audit" in text
        and "Root close disk" in text
        and "Hub-radius shoulder" in text
        and "Four-patch BRep solid" in text
        and "`persistent feature instance`" in text
        and "`gearcase_final` accessible" in text
        and "The object tree should expose the BRep body" in text
        and "Close CAESES before asking Codex to probe" in text
        and "Preferred command after CAESES is saved and closed" in text
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru" in text
        and "Underlying handoff command, retained for audit/debug" in text
        and "Marine Propulsors 2019 MB1-2" in text
        and research.get("url") == "https://www.marinepropulsors.com/proceedings/2019/MB1-2.pdf"
        and "rotating/stationary CFD domain split with an interface" in set(research.get("supports") or [])
        and "separately named as gearcase_wall" in research.get("localDecision", "")
        and "Diagnostic `|02_solid|final` STEP bytes: `4268553`" in text
        and "CURRENT_BRANCH_GEARCASE_OPERATOR_READY_WAITING_FOR_MANUAL_CAESES_EDIT" in script
        and "featureDefinitionExposureContract" in script
        and "caeses44_user_tip014_smooth020_final_probe_detached_20260531_002" in script
        and "caeses44_current_branch_postsave_autogate_commandfixed_20260531_001" in script
        and "Current Branch Gearcase Operator" in workflow
        and "Current Branch Gearcase Scaffold Audit" in workflow
        and "feature-definition exposure contract" in workflow
        and "axisymmetric_outboard_nose_cap" in workflow
        and "Current Branch Gearcase Wrapper Alignment" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_gearcase_operator",
        ok,
        "Current-branch CAESES operator package targets the newest saved file and keeps gearcase_final as the next required stationary object.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "probeSummaryPath": str(probe_summary_path),
            "skipProofPath": str(skip_proof_path),
            "status": report.get("status"),
        },
    )


def test_caeses44_current_branch_act_refresh_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-act-refresh-gate.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    required = set(gate.get("requiredPostGearcaseGates") or [])
    ok = (
        gate.get("status") == "CURRENT_BRANCH_ACT_REFRESH_GATE_READY_WAITING_FOR_GEARCASE_FINAL"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("sourceProjectLastWriteUtcAtProbe") == "2026-05-30T06:52:00.1368947Z"
        and gate.get("geometryGateRequiresSourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("geometryGateRequiresFdbNewerThanUtc") == "2026-05-30T06:52:00.1368947Z"
        and gate.get("installedActPreferred") is True
        and gate.get("customActDevelopmentStatus") == "hold_until_installed_extension_fails_post_gearcase_refresh"
        and gate.get("readyForMesh") is False
        and gate.get("readyForSolverDoeRso") is False
        and "C:\\ansys_projects\\caeses44_act_bridge_refresh_tip015_20260530_002\\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE_TIP015.wbpj"
        == gate.get("validatedPreGearcaseWorkbenchBridge")
        and "object_path_probe_exports_dedicated_gearcase_final" in required
        and "shape_gate_matches_intended_smooth_nose_envelope" in required
        and "workbench_act_bridge_refresh_from_current_branch" in required
        and "no_solve_parameter_readback_and_geometry_regeneration" in required
        and "mesh_yplus_signed_mrf_convergence_reporting_validation" in required
        and row_map.get(("source", "current_branch_fdb"), {}).get("status") == "waiting_for_manual_gearcase_save"
        and row_map.get(("geometry_gate", "object_path_probe"), {}).get("status") == "blocked_until_source_fdb_changes"
        and row_map.get(("geometry_gate", "stationary_domain"), {}).get("status") == "blocked_until_shape_gate_passes"
        and row_map.get(("shape_gate", "intended_profile_envelope"), {}).get("status") == "required_before_workbench_refresh"
        and row_map.get(("act_gate", "installed_extension_preferred"), {}).get("status") == "preferred_path"
        and row_map.get(("act_gate", "custom_act_trigger"), {}).get("status") == "hold"
        and row_map.get(("readback_gate", "post_gearcase_no_solve_readback"), {}).get("status") == "required_after_bridge_refresh"
        and row_map.get(("dp_gate", "no_solve_dp_table"), {}).get("status") == "allowed_only_after_readback_pass"
        and row_map.get(("solver_gate", "mesh_fluent_rso"), {}).get("status") == "blocked"
        and "Use the installed CAESES-to-ANSYS ACT extension first" in text
        and "Build a custom ACT extension only if" in text
        and "Keep mesh, Fluent, DesignXplorer, optiSLang, and RSO blocked" in text
        and "radiusProfileMatchesIntendedEnvelope" in text
        and "smooth nose-cone envelope" in text
        and "CURRENT_BRANCH_ACT_REFRESH_GATE_READY_WAITING_FOR_GEARCASE_FINAL" in script
        and "CAESES44_CURRENT_BRANCH_ACT_REFRESH_GATE_20260531" in script
        and "Current Branch ACT Refresh Gate" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_act_refresh_gate",
        ok,
        "Current-branch ACT refresh gate keeps installed ACT as preferred, custom ACT as fallback, and blocks solver DOE/RSO until post-gearcase readback.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": gate.get("status"),
        },
    )


def test_caeses44_current_branch_act_fallback_decision_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-act-fallback-decision-gate.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    proof = gate.get("currentGeometryProof") or {}
    triggers = set(gate.get("fallbackTriggers") or [])
    scope = set(gate.get("fallbackScope") or [])
    ok = (
        gate.get("status") == "CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_READY_HOLD_INSTALLED_ACT_FIRST"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and proof.get("currentSourceEvidenceFresh") is False
        and proof.get("shapeEvidencePass") is False
        and proof.get("shapeSmoothNoseRadiusProfile") is False
        and proof.get("gearcaseSeparatedForLoadAccounting") is False
        and proof.get("geometryReadyForAct") is False
        and gate.get("installedActPreferred") is True
        and gate.get("customActAllowedNow") is False
        and gate.get("customActTriggerStatus")
        == "hold_until_confirmed_installed_extension_failure_after_accepted_gearcase"
        and gate.get("validatedPreGearcaseReadbackStatus") == "ACT_NOSOLVE_READBACK_PASS_REFRESHED_BRIDGE"
        and gate.get("validatedPreGearcaseDpStatus") == "ACT_NOSOLVE_DP_TABLE_PASS"
        and "The installed CAESES ACT extension is refreshed on a copied Workbench project from that accepted current source." in triggers
        and "The refreshed Workbench geometry loses or merges gearcase_wall so Fluent cannot separate installed loads from prop-only KT/KQ/eta." in triggers
        and "Expose only the accepted P1-P13 CAESES parameters needed for the installed outboard branch." in scope
        and "Remain offline-compatible for the left CFD PC; use existing ANSYS/ACT installs or locally transferred bundles." in scope
        and row_map.get(("decision", "installed_caeses_act_extension"), {}).get("status") == "preferred_path"
        and row_map.get(("geometry_gate", "current_gearcase_geometry_proof"), {}).get("status") == "blocked_until_geometry_domain_gate_pass"
        and row_map.get(("failure_evidence", "postgearcase_p1_p13_readback_failure"), {}).get("status") == "not_observed"
        and row_map.get(("failure_evidence", "gearcase_wall_identity_loss"), {}).get("status") == "not_observed"
        and row_map.get(("custom_act_scope", "minimum_custom_act_bridge"), {}).get("status") == "hold"
        and row_map.get(("environment", "left_cfd_pc_offline_policy"), {}).get("status") == "required"
        and row_map.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "blocked"
        and "Custom ACT Trigger Criteria" in text
        and "Minimum Custom ACT Scope" in text
        and "Smooth nose radius profile: `False`" in text
        and "Gearcase separated for load accounting: `False`" in text
        and "left CFD PC" in text
        and "CURRENT_BRANCH_ACT_FALLBACK_DECISION_GATE_READY_HOLD_INSTALLED_ACT_FIRST" in script
        and "hold_until_confirmed_installed_extension_failure_after_accepted_gearcase" in script
        and "Current Branch ACT Fallback Decision Gate" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_act_fallback_decision_gate",
        ok,
        "Current-branch ACT fallback gate keeps installed ACT primary and defines custom ACT trigger evidence.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": gate.get("status"),
        },
    )


def test_caeses44_current_branch_postgearcase_pipeline(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-postgearcase-pipeline.py"
    wrapper_path = repo_root / "tools" / "invoke-caeses44-current-branch-postgearcase-pipeline.ps1"
    wait_path = repo_root / "tools" / "invoke-caeses44-current-branch-wait-for-save.ps1"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    wrapper = wrapper_path.read_text(encoding="ascii")
    wait_script = wait_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    pipeline = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("phase"), row.get("name")): row for row in rows}
    steps = {step.get("name"): step for step in pipeline.get("steps") or []}
    cpu = pipeline.get("cpuRule") or {}
    operating = pipeline.get("operatingPoint") or {}
    ok = (
        pipeline.get("status") == "CURRENT_BRANCH_POSTGEARCASE_PIPELINE_READY_WAITING_FOR_MANUAL_SAVE"
        and pipeline.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and pipeline.get("sourceProjectLastWriteUtcAtProbe") == "2026-05-30T06:52:00.1368947Z"
        and pipeline.get("allowedToRunNow") is False
        and pipeline.get("currentBranchStatusValue") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and pipeline.get("sourceChangedSinceBlockedProbe") is False
        and pipeline.get("caesesClosedForProbe") is True
        and pipeline.get("latestProbeStatus") == "SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
        and pipeline.get("postSaveProbeActuallyRan") is False
        and pipeline.get("currentSourceEvidenceFresh") is False
        and pipeline.get("shapeEvidencePass") is False
        and pipeline.get("shapeSmoothNoseRadiusProfile") is False
        and pipeline.get("shapeRadiusProfileMatchesIntendedEnvelope") is False
        and pipeline.get("gearcaseSeparatedForLoadAccounting") is False
        and (pipeline.get("currentGeometryEvidence") or {}).get("shapeEvidencePass") is False
        and (pipeline.get("currentGeometryEvidence") or {}).get("smoothNoseRadiusProfile") is False
        and (pipeline.get("currentGeometryEvidence") or {}).get("radiusProfileMatchesIntendedEnvelope") is False
        and (pipeline.get("currentGeometryEvidence") or {}).get("gearcaseSeparatedForLoadAccounting") is False
        and (pipeline.get("preflightGuard") or {}).get("decision") == "wait_for_manual_caeses_save_or_close"
        and (pipeline.get("preflightGuard") or {}).get("currentSourceEvidenceFresh") is False
        and pipeline.get("readyForWorkbenchRefresh") is False
        and pipeline.get("readyForWorkbenchActContinuation") is False
        and pipeline.get("readyForMesh") is False
        and pipeline.get("readyForFirstMrf") is False
        and pipeline.get("readyForDoeRso") is False
        and pipeline.get("installedActPreferred") is True
        and pipeline.get("customActFallbackOnly") is True
        and cpu.get("formula") == "min(12, max(1, floor(element_count / 60000)))"
        and cpu.get("exampleElementCount") == 633923
        and cpu.get("exampleCoreCount") == 10
        and operating.get("propRpm") == 1520
        and operating.get("advanceSpeedMph") == 29
        and set(pipeline.get("firstProofDoeVariables") or [])
        == {"PITCH_DELTA", "CHORD_AT_HUB", "CAMBER_VALUE", "SKEW_TIP", "RAKE_TIP"}
        and len(pipeline.get("steps") or []) == 8
        and steps.get("save_current_branch_gearcase_final", {}).get("status") == "waiting_for_manual_save"
        and steps.get("object_path_and_shape_gate", {}).get("status") == "ready_after_manual_save"
        and "model fidelity is not axisymmetric_outboard_nose_cap"
        in steps.get("object_path_and_shape_gate", {}).get("stopIf", "")
        and steps.get("stationary_domain_gate", {}).get("status") == "blocked_until_shape_pass"
        and steps.get("refresh_installed_act_bridge", {}).get("status") == "blocked_until_domain_gate_pass"
        and steps.get("first_signed_mrf_and_convergence", {}).get("status") == "blocked_until_mesh_gate_pass"
        and "25-iteration startup loads" in steps.get("first_signed_mrf_and_convergence", {}).get("stopIf", "")
        and row_map.get(("geometry_probe", "object_path_and_shape_gate"), {}).get("passEvidence")
        == "GEARCASE_HANDOFF_DEDICATED_EXPORT_FOUND_SHAPE_READY"
        and row_map.get(("domain", "stationary_domain_gate"), {}).get("passEvidence") == "GEARCASE_HANDOFF_DOMAIN_GATE_PASS"
        and pipeline.get("postSaveWrapperCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
        and pipeline.get("waitForSaveCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        and pipeline.get("statusRefreshCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-status.ps1 -PassThru"
        and pipeline.get("postShapeDomainWrapperCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru"
        and pipeline.get("actContinuationGate", "").endswith(
            "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
        )
        and pipeline.get("postDomainActContinuationCommand", "").endswith(
            "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1 -RunId caeses44_current_branch_postgearcase_act_20260531_001 -PassThru"
        )
        and "-RunReadback" in pipeline.get("postGearcaseReadbackCommand", "")
        and "-RunDpTable" in pipeline.get("postGearcaseDpTableCommand", "")
        and pipeline.get("postGearcaseReadbackExpectedParameterCount") == 13
        and pipeline.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and pipeline.get("notFullLowerUnit") is True
        and pipeline.get("shapeGateModelFidelityRequired") == "axisymmetric_outboard_nose_cap"
        and "-PropFdbRemotePath 'C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb'"
        in pipeline.get("postSaveProbeCommand", "")
        and "-SkipProbeIfFdbUnchangedSinceUtc '2026-05-30T06:52:00.1368947Z'"
        in pipeline.get("postShapeDomainCommand", "")
        and "CURRENT_BRANCH_POSTGEARCASE_PIPELINE_READY_WAITING_FOR_MANUAL_SAVE" in script
        and "STATUS_LATEST" in script
        and "sourceChangedSinceBlockedProbe" in script
        and "shapeGateModelFidelityRequired" in script
        and "caesesClosedForProbe" in script
        and "CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531" in script
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1" in script
        and "ACT_CONTINUATION" in script
        and "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb" in wrapper
        and "2026-05-30T06:52:00.1368947Z" in wrapper
        and "invoke-caeses44-gearcase-postsave-autogate.ps1" in wrapper
        and "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1" in wrapper
        and "ReadyForWorkbenchActContinuation" in wrapper
        and "WorkbenchActRequiredBeforeMesh" in wrapper
        and "StatusRefreshPath" in wrapper
        and "CurrentSourceEvidenceFresh" in wrapper
        and "CurrentBranchShapeEvidencePass" in wrapper
        and "CurrentBranchShapeSmoothNoseRadiusProfile" in wrapper
        and "CurrentBranchShapeRadiusProfileMatchesIntendedEnvelope" in wrapper
        and "CurrentBranchGeometryEvidence" in wrapper
        and "invoke-caeses44-current-branch-status.ps1" in wrapper
        and "P1-P13 readback" in wrapper
        and "ProbeOnly = $true" in wrapper
        and "RunDomainGate" in wrapper
        and "Stop-Process" not in wrapper
        and "Invoke-CfdRemotePowerShell" in wait_script
        and "sourceChangedSinceBlockedProbe" in wait_script
        and "caesesClosedForProbe" in wait_script
        and "PostSaveResultNextGate" in wait_script
        and "PostSaveResultNextCommand" in wait_script
        and "PostSaveShapeEvidencePass" in wait_script
        and "PostSaveShapeSmoothNoseRadiusProfile" in wait_script
        and "PostSaveShapeRadiusProfileMatchesIntendedEnvelope" in wait_script
        and "PostSaveGearcaseSeparatedForLoadAccounting" in wait_script
        and "PostSaveGeometryEvidence" in wait_script
        and "Start-Sleep" in wait_script
        and "MaxChecks" in wait_script
        and "PollIntervalSec" in wait_script
        and "Stop-Process" not in wait_script
        and "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb" in wait_script
        and "2026-05-30T06:52:00.1368947Z" in wait_script
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1" in wait_script
        and "excluded from prop-only KT/KQ/eta and shaft torque" in wrapper
        and "The post-gearcase sequence must prove geometry" in text
        and "Current Preflight Evidence" in text
        and "Source changed since blocked probe" in text
        and "Shape evidence pass" in text
        and "Smooth nose radius profile" in text
        and "Intended profile envelope match" in text
        and "Gearcase separated for load accounting" in text
        and "Max intended-envelope error" in text
        and "current-source evidence is fresh" in text
        and "Status refresh used by the short wrapper" in text
        and "no-solve ACT continuation" in text
        and "P1-P13" in text
        and "Required model fidelity" in text
        and "axisymmetric_outboard_nose_cap" in text
        and "Short wrapper" in text
        and "Wait-for-save helper" in text
        and "Its summary also preserves the post-save wrapper's next gate" in text
        and "Current Branch Post-Gearcase Pipeline" in workflow
        and "Current Branch Pipeline Status Refresh Guard" in workflow
        and "Current Branch Pipeline Geometry Evidence Fields" in workflow
        and "Wait-For-Save Geometry Evidence Propagation" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_postgearcase_pipeline",
        ok,
        "Current-branch post-gearcase pipeline sequences CAESES geometry, domain, ACT refresh, mesh/MRF, validation, and DOE release gates.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "wrapperPath": str(wrapper_path),
            "waitPath": str(wait_path),
            "status": pipeline.get("status"),
        },
    )


def test_caeses44_current_branch_postgearcase_act_continuation(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-postgearcase-act-continuation.py"
    wrapper_path = repo_root / "tools" / "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1"
    readback_runner_path = repo_root / "tools" / "invoke-caeses44-act-nosolve-readback.ps1"
    fsc_path = repo_root / "tools" / "caeses44-current-branch-postgearcase-act-export.fsc"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    wrapper = wrapper_path.read_text(encoding="ascii")
    readback_runner = readback_runner_path.read_text(encoding="ascii")
    fsc = fsc_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    ok = (
        gate.get("status") == "CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_READY_NO_SOLVE"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("sourceProjectLastWriteUtcAtProbe") == "2026-05-30T06:52:00.1368947Z"
        and gate.get("installedActPreferred") is True
        and gate.get("customActFallbackOnly") is True
        and gate.get("allowedToRunWorkbenchNow") is True
        and gate.get("noSolveOnly") is True
        and gate.get("readyForMesh") is False
        and gate.get("readyForSolverDoeRso") is False
        and gate.get("postGearcaseNoSolveDpTable", "").endswith(
            "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json"
        )
        and gate.get("postGearcaseNoSolveDpRowCount") == 19
        and gate.get("postGearcaseNoSolveDpStatus")
        == "CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_FOR_WORKBENCH_RUN"
        and gate.get("postGearcaseReadbackExpectedMap", "").endswith(
            "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json"
        )
        and gate.get("postGearcaseReadbackExpectedParameterCount") == 13
        and gate.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and gate.get("notFullLowerUnit") is True
        and gate.get("geometryGateRequiresModelFidelity") == "axisymmetric_outboard_nose_cap"
        and gate.get("currentBranchStatus", "").endswith("CAESES44_CURRENT_BRANCH_STATUS_LATEST.json")
        and gate.get("currentSourceEvidenceFresh") is True
        and gate.get("shapeEvidencePass") is True
        and gate.get("shapeSmoothNoseRadiusProfile") is True
        and gate.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and gate.get("gearcaseSeparatedForLoadAccounting") is True
        and "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1 -RunId" in gate.get("continuationCommand", "")
        and "-RunBridgeRefresh" in gate.get("bridgeRefreshCommand", "")
        and "-RunReadback" in gate.get("readbackCommand", "")
        and "-RunDpTable" in gate.get("dpTableCommand", "")
        and row_map.get(("geometry_gate", "postgearcase_domain_gate"), {}).get("status") == "pass"
        and row_map.get(("geometry_gate", "source_project_match"), {}).get("status") == "pass"
        and row_map.get(("geometry_gate", "source_timestamp_newer_than_blocked_probe"), {}).get("status") == "pass"
        and row_map.get(("geometry_gate", "model_fidelity"), {}).get("status") == "pass"
        and row_map.get(("geometry_gate", "model_fidelity"), {}).get("evidence") == "axisymmetric_outboard_nose_cap"
        and row_map.get(("geometry_gate", "current_source_evidence"), {}).get("status") == "pass"
        and row_map.get(("shape_gate", "smooth_nose_radius_profile"), {}).get("status") == "pass"
        and row_map.get(("shape_gate", "intended_nose_profile_envelope"), {}).get("status") == "pass"
        and row_map.get(("shape_gate", "hub_face_and_center_bore_coverage"), {}).get("status") == "pass"
        and row_map.get(("domain_gate", "separated_gearcase_load_accounting"), {}).get("status") == "pass"
        and row_map.get(("act_contract", "postgearcase_fsc"), {}).get("status") == "ready_to_deploy"
        and row_map.get(("act_gate", "installed_extension_refresh"), {}).get("status") == "ready_for_bridge_refresh"
        and row_map.get(("readback_gate", "no_solve_readback"), {}).get("status") == "ready_after_bridge_refresh"
        and row_map.get(("dp_gate", "no_solve_dp_table"), {}).get("status") == "ready_after_readback"
        and "POSTGEARCASE_ACT_CONTINUATION_BLOCKED_GEOMETRY_GATE" in wrapper
        and "POSTGEARCASE_ACT_CONTINUATION_READY_NO_SOLVE" in wrapper
        and "GeometryGateModelFidelityClass" in wrapper
        and "GeometryGateSourceProject" in wrapper
        and "GeometryGateFdbLastWriteTimeUtc" in wrapper
        and "GeometryGateSourcePathReady" in wrapper
        and "GeometryGateSourceTimestampReady" in wrapper
        and "ModelFidelityReady" in wrapper
        and "GeometryGateSmoothNoseRadiusProfile" in wrapper
        and "GeometryGateRadiusProfileMatchesIntendedEnvelope" in wrapper
        and "GeometryGateShapeEvidenceReady" in wrapper
        and "GeometryGateGearcaseSeparatedForLoadAccounting" in wrapper
        and "smoothNoseRadiusProfile" in wrapper
        and "radiusProfileMatchesIntendedEnvelope" in wrapper
        and "readyForSeparatedInstalledReporting" in wrapper
        and "[DateTimeOffset]::Parse" in wrapper
        and "axisymmetric_outboard_nose_cap" in wrapper
        and "RunBridgeRefresh" in wrapper
        and "RunReadback" in wrapper
        and "RunDpTable" in wrapper
        and "postGearcaseDpTablePath" in wrapper
        and "-TableJsonPath $postGearcaseDpTablePath" in wrapper
        and "-ExpectedTableJsonPath '$postGearcaseDpTablePath'" in wrapper
        and "-ExpectedTableJsonPath $postGearcaseDpTablePath" in wrapper
        and "PostGearcaseDpTablePath" in wrapper
        and "invoke-caeses44-workbench-native-act-bridge-prep.ps1" in wrapper
        and "invoke-caeses44-act-nosolve-readback.ps1" in wrapper
        and "invoke-caeses44-act-nosolve-dp-table.ps1" in wrapper
        and "ExpectedTableJsonPath" in readback_runner
        and "workbenchParameterMap" in readback_runner
        and "expectedParameterCount" in readback_runner
        and "expectedMapSource" in readback_runner
        and "default_p1_p10_tip015" in readback_runner
        and "baseline_gearcase_final.sat" in readback_runner
        and "baseline_gearcase_final.step" in readback_runner
        and "Stop-Process" not in wrapper
        and "openProject(\"propeller.fdb\")" in fsc
        and "scope().setName(\"ansys_installed_export\")" in fsc
        and "ansys_installed_export.setScope(|02_solid)" in fsc
        and "|02_solid|final.setScope(|02_solid|ansys_installed_export)" in fsc
        and "|02_solid|gearcase.setScope(|02_solid|ansys_installed_export)" in fsc
        and "|02_solid|ansys_installed_export.exportSat(\"installed_propeller_final.sat\")" in fsc
        and "|02_solid|ansys_installed_export|final.exportSat(\"propeller_final.sat\")" in fsc
        and "|02_solid|ansys_installed_export|gearcase:gearcase_final.exportSat(\"gearcase_final.sat\")" in fsc
        and "|02_solid|ansys_installed_export|gearcase:gearcase_final.exportStep(\"gearcase_final.step\")" in fsc
        and "|00_parameters|TIP_SMOOTHING.setValue(0.15)" in fsc
        and "|02_solid|tip|TIP_PARAMETER.setValue(0.15)" in fsc
        and "Execution-copy gearcase parameter shims" in fsc
        and "parameter(142.875).setName(\"GEARCASE_NOSE_LENGTH\")" in fsc
        and "parameter(5.0).setName(\"GEARCASE_TIP_RADIUS\")" in fsc
        and "parameter(7.5).setName(\"GEARCASE_BLEND_LENGTH\")" in fsc
        and "|00_parameters|GEARCASE_NOSE_LENGTH.setValue(142.875)" in fsc
        and "|00_parameters|GEARCASE_TIP_RADIUS.setValue(5.0)" in fsc
        and "|00_parameters|GEARCASE_BLEND_LENGTH.setValue(7.5)" in fsc
        and "Do not refresh Workbench ACT until" in text
        and "same source project" in text
        and "timestamp newer than `2026-05-30T06:52:00.1368947Z`" in text
        and "Required model fidelity" in text
        and "Current-source evidence fresh: `True`" in text
        and "Smooth nose radius profile: `True`" in text
        and "Intended nose profile envelope: `True`" in text
        and "Separated gearcase load accounting: `True`" in text
        and "axisymmetric_outboard_nose_cap" in text
        and "Post-Gearcase DP Table" in text
        and "Readback Expected Map" in text
        and "P1-P13" in text
        and "Current Branch Post-Gearcase ACT Continuation" in workflow
        and "smoothNoseRadiusProfile" in workflow
        and "intended profile-envelope" in workflow
        and "separated `gearcase_wall` load-accounting" in workflow
        and "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_20260531" in script
        and "STATUS_LATEST" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_postgearcase_act_continuation",
        ok,
        "Current-branch post-gearcase ACT continuation blocks Workbench refresh until geometry/domain proof, then stages installed ACT no-solve refresh/readback/table gates.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "wrapperPath": str(wrapper_path),
            "readbackRunnerPath": str(readback_runner_path),
            "fscPath": str(fsc_path),
            "status": gate.get("status"),
        },
    )


def test_caeses44_current_branch_installed_sat_scope_proof(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-installed-sat-scope-proof.py"
    bridge_prep_path = repo_root / "tools" / "invoke-caeses44-workbench-native-act-bridge-prep.ps1"
    fsc_path = repo_root / "tools" / "caeses44-current-branch-postgearcase-act-export.fsc"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    bridge_prep = bridge_prep_path.read_text(encoding="ascii")
    fsc = fsc_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    proof = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    ok = (
        proof.get("status") == "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY"
        and proof.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and proof.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_READY_FOR_MESH"
        and proof.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and proof.get("geometryConceptAccepted") is True
        and proof.get("workbenchActRoutingAccepted") is True
        and proof.get("geometryNamePropertyReadOnlyObserved") is True
        and proof.get("requestedGeometryName") == "installed_propeller_final.sat"
        and proof.get("generatedGeometryName") == "installed_propeller_final.sat"
        and proof.get("generatedGeometryExists") is True
        and proof.get("generatedGeometryMissingObserved") is False
        and proof.get("combinedInstalledSatExists") is True
        and (proof.get("combinedInstalledSat") or {}).get("length") == 2748826
        and proof.get("combinedInstalledStepExists") is True
        and (proof.get("combinedInstalledStep") or {}).get("name") == "installed_propeller_final.step"
        and (proof.get("combinedInstalledStep") or {}).get("length") == 3804595
        and "installed_scope_export_probe_20260531_004" in proof.get("copyProbeRun", "")
        and proof.get("sidecarExportsOk") is True
        and proof.get("copyOnlyInstalledScopeProbePass") is True
        and proof.get("readbackPass") is True
        and proof.get("dpTablePass") is True
        and proof.get("dpTableCaseCount") == 19
        and proof.get("dpTableAllCasesExist") is True
        and proof.get("dpTableAllSidecarsExist") is True
        and (proof.get("propellerSat") or {}).get("exists") is True
        and (proof.get("gearcaseSat") or {}).get("exists") is True
        and proof.get("fscTargetsCombinedScope") is True
        and proof.get("futureBridgeRefreshFailsClosed") is True
        and proof.get("readyForReadback") is True
        and proof.get("readyForDpReplay") is True
        and proof.get("readyForMesh") is True
        and proof.get("readyForSolverDoeRso") is False
        and proof.get("gearcaseParametersNativeDriverVerified") is False
        and proof.get("gearcaseParameterDriverStatus") == "execution_exposed_not_source_bound"
        and proof.get("nextGate") == "mesh_fluent_preflight_fixed_gearcase_baseline"
        and proof.get("requiredScope") == "|02_solid|ansys_installed_export"
        and "|02_solid|final" in (proof.get("requiredScopeContents") or [])
        and "|02_solid|gearcase:gearcase_final" in (proof.get("requiredScopeContents") or [])
        and row_map.get(("geometry_decision", "smooth_outboard_nose_cone"), {}).get("status") == "accepted"
        and row_map.get(("load_accounting", "stationary_gearcase_wall"), {}).get("status") == "accepted"
        and row_map.get(("caeses_probe", "copy_only_installed_scope_export"), {}).get("status") == "pass"
        and row_map.get(("workbench_act", "installed_sat_filename_route"), {}).get("status") == "pass"
        and row_map.get(("workbench_act", "geometry_name_property"), {}).get("status") == "read_only_observed"
        and row_map.get(("export", "propeller_sidecars"), {}).get("status") == "pass"
        and row_map.get(("export", "gearcase_sidecars"), {}).get("status") == "pass"
        and row_map.get(("export", "combined_installed_sat"), {}).get("status") == "pass"
        and row_map.get(("export", "combined_installed_step"), {}).get("status") == "pass"
        and row_map.get(("export_contract", "postgearcase_fsc"), {}).get("status") == "pass"
        and row_map.get(("runner_guard", "missing_installed_sat"), {}).get("status") == "pass"
        and row_map.get(("workbench_readback", "p1_p13_parameter_readback"), {}).get("status") == "pass"
        and row_map.get(("workbench_dp_replay", "p1_p13_no_solve_design_points"), {}).get("status") == "pass"
        and row_map.get(("parameter_driver", "gearcase_p11_p13_native_binding"), {}).get("status") == "future_native_cleanup_required"
        and row_map.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "blocked"
        and "fixed-gearcase baseline mesh/Fluent preflight is now the next valid CFD gate" in text
        and "installed_propeller_final.sat" in text
        and "installed_propeller_final.step" in text
        and "|02_solid|ansys_installed_export" in text
        and "Current Branch Installed SAT Scope Proof Pass" in workflow
        and "no-solve Workbench P1-P13 readback plus 19-case DP replay passed" in workflow
        and "real gearcase DOE remains blocked until P11-P13 are bound" in workflow
        and "Generated geometry file missing" in bridge_prep
        and "baseline_installed_propeller_final.sat" in bridge_prep
        and "scope().setName(\"ansys_installed_export\")" in fsc
        and "|02_solid|final.setScope(|02_solid|ansys_installed_export)" in fsc
        and "|02_solid|gearcase.setScope(|02_solid|ansys_installed_export)" in fsc
        and '|02_solid|ansys_installed_export.exportSat("installed_propeller_final.sat")' in fsc
        and '|02_solid|ansys_installed_export.exportStep("installed_propeller_final.step")' in fsc
        and "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY" in script
        and "Execution-copy gearcase parameter shims" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_installed_sat_scope_proof",
        ok,
        "Installed scope proof accepts the smooth stationary outboard nose concept, proves the combined SAT/STEP handoff, and keeps solver DOE blocked.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "bridgePrepPath": str(bridge_prep_path),
            "status": proof.get("status"),
        },
    )


def test_caeses44_current_branch_mesh_fluent_preflight_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-mesh-fluent-preflight-gate.py"
    common_path = repo_root / "tools" / "cfd-common.ps1"
    step_wrapper_path = repo_root / "tools" / "invoke-openprop-pyfluent-step-smoke.ps1"
    mrf_wrapper_path = repo_root / "tools" / "invoke-openprop-pyfluent-mrf-smoke.ps1"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_GATE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    common = common_path.read_text(encoding="utf-8")
    step_wrapper = step_wrapper_path.read_text(encoding="utf-8")
    mrf_wrapper = mrf_wrapper_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    checks_map = gate.get("checks") or {}
    required = gate.get("requiredWrapperBehavior") or {}
    ok = (
        gate.get("status") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and gate.get("notFullLowerUnit") is True
        and gate.get("readyForMesh") is True
        and gate.get("readyForFluentMrf") is True
        and gate.get("readyForDoeRso") is False
        and checks_map.get("sourceBranchCurrent") is True
        and checks_map.get("sourceProjectMatchesExpected") is True
        and checks_map.get("sourceTimestampNewerThanBlockedProbe") is True
        and checks_map.get("postSaveProbeActuallyRan") is True
        and checks_map.get("currentSourceEvidenceFresh") is True
        and checks_map.get("geometryDomainStatusRaw") is True
        and checks_map.get("shapeGateReadyForDomain") is True
        and checks_map.get("shapeCenterBoreClosurePass") is True
        and checks_map.get("shapeRootCoveragePass") is True
        and checks_map.get("shapeSmoothRadiusProfilePass") is True
        and checks_map.get("shapeIntendedProfileEnvelopePass") is True
        and checks_map.get("shapeSolidBodyPass") is True
        and checks_map.get("acceptedGeometryDomain") is True
        and gate.get("shapeGateStatus") == "CURRENT_STATUS_SHAPE_EVIDENCE_PASS"
        and gate.get("installedSatScopeProofStatus") == "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY"
        and checks_map.get("modelFidelityAxisymmetricNoseCap") is True
        and checks_map.get("modelFidelityNotFullLowerUnit") is True
        and checks_map.get("domainWallGroupsSeparated") is True
        and checks_map.get("gearcaseWallSeparatedFromPropWalls") is True
        and checks_map.get("workbenchActContinuationPass") is True
        and checks_map.get("actNoSolveReadbackP1P13") is True
        and checks_map.get("actNoSolveDpReplayP1P13") is True
        and checks_map.get("preparedOpenwaterFluidDomainStepImported") is True
        and checks_map.get("rawCombinedInstalledSolidStepAttempted") is False
        and checks_map.get("readyForMesh") is True
        and checks_map.get("meshGatePass") is True
        and checks_map.get("meshBoundaryLayerScopePass") is True
        and checks_map.get("meshOrthogonalQualityPass") is True
        and checks_map.get("meshCellZoneCountPass") is True
        and checks_map.get("meshStairStepReviewPass") is True
        and checks_map.get("meshWallLabelSeparationPass") is True
        and checks_map.get("readyForFluentMrf") is True
        and checks_map.get("mrfPropWallSelectionNamed") is True
        and checks_map.get("mrfPropWallSelectionRepaired") is False
        and checks_map.get("mrfPropWallReportingClean") is True
        and checks_map.get("installedMrfReportingPass") is True
        and gate.get("meshInputStrategy") == "prepared_openwater_fluid_domain_step"
        and gate.get("meshInputStepFileName") == "caeses44_15x23p_openwater_domain.step"
        and "caeses_installed_domain_inputs" in gate.get("meshInputStepRemotePath", "")
        and gate.get("meshBoundaryLayerEnabled") is True
        and (gate.get("meshBoundaryLayerScope") or {}).get("BLRegionList") == ["rotating_fluid-solid"]
        and (gate.get("meshTranscriptMetrics") or {}).get("cellCount") == 7041627
        and (gate.get("meshTranscriptMetrics") or {}).get("cellZoneCount") == 3
        and (gate.get("meshTranscriptMetrics") or {}).get("minOrthogonalQuality") >= 0.05
        and gate.get("meshVolumeMeshSuccess") is True
        and set(gate.get("meshSurfaceOriginalZones") or [])
        == {"stationary_fluid-solid", "rotating_fluid-solid", "gearcase_solid-solid"}
        and gate.get("rawCombinedInstalledStepRole")
        == "act_and_geometry_export_proof_only_not_production_volume_mesh_input"
        and row_map.get(("wrapper_guard", "step_wrapper"), {}).get("status") == "requires_preflight"
        and row_map.get(("wrapper_guard", "mrf_wrapper"), {}).get("status") == "requires_preflight"
        and row_map.get(("legacy_escape", "AllowUngatedLegacyPropRun"), {}).get("status") == "explicit_only"
        and "accepted shape gate including smoothNoseRadiusProfile" in required.get("invoke-openprop-pyfluent-step-smoke.ps1", "")
        and "accepted shape gate including smoothNoseRadiusProfile" in required.get(
            "invoke-openprop-pyfluent-mrf-smoke.ps1", ""
        )
        and "SHAPE_GATE" in script
        and "INSTALLED_SAT_SCOPE_PROOF" in script
        and "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY" in script
        and "shapeSmoothRadiusProfilePass" in script
        and "smoothNoseRadiusProfile" in script
        and "shapeCenterBoreClosurePass" in script
        and "shapeRootCoveragePass" in script
        and "shapeSolidBodyPass" in script
        and "Assert-CfdInstalledGearcasePreflight" in common
        and "sourceTimestampNewerThanBlockedProbe" in common
        and "currentSourceEvidenceFresh" in common
        and "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH" in common
        and "mrf-label-repair" in common
        and "Use -AllowUngatedLegacyPropRun only for explicit old prop-only branches" in common
        and "InstalledGearcasePreflightJson" in step_wrapper
        and "AllowUngatedLegacyPropRun" in step_wrapper
        and 'RequiredStage "mesh"' in step_wrapper
        and "InstalledGearcasePreflightJson" in mrf_wrapper
        and "AllowUngatedLegacyPropRun" in mrf_wrapper
        and "AllowMrfLabelRepairAudit" in mrf_wrapper
        and 'RequiredStage $requiredStage' in mrf_wrapper
        and "mesh_wall_label_pass" in script
        and "mesh_boundary_layer_scope_pass" in script
        and "mesh_transcript_metrics" in script
        and "mrf_wall_accounting_pass" in script
        and "mrfPropWallSelectionNamed" in script
        and "mrfPropWallReportingClean" in script
        and "fluent_hub_axis_register_split" in script
        and "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS" in script
        and "newer_than" in script
        and "postSaveProbeActuallyRan" in script
        and "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH" in script
        and "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS" in script
        and "PyFluent Meshing or MRF launch" in text
        and "clean prop-wall reporting" in text
        and "timestamp newer than the blocked probe" in text
        and "smooth radius profile" in text
        and "stationary axisymmetric outboard nose-cap body" in text
        and "AllowUngatedLegacyPropRun" in text
        and "prepared_openwater_fluid_domain_step" in text
        and "raw prop-plus-gearcase solids" in text
        and "Current Branch Mesh/Fluent Preflight Gate" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_mesh_fluent_preflight_gate",
        ok,
        "Current-branch PyFluent launch wrappers require a preflight gate for geometry/domain, ACT readback, model fidelity, and wall-separation proof.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "commonPath": str(common_path),
            "stepWrapperPath": str(step_wrapper_path),
            "mrfWrapperPath": str(mrf_wrapper_path),
            "status": gate.get("status"),
        },
    )


def test_caeses44_current_branch_postgearcase_act_nosolve_dp_table(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-postgearcase-act-nosolve-dp-table.py"
    runner_path = repo_root / "tools" / "invoke-caeses44-act-nosolve-dp-table.ps1"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    runner = runner_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    table = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {row.get("designPoint"): row for row in rows}
    wb_map = {item.get("workbenchParameter"): item for item in table.get("workbenchParameterMap", [])}
    guard = table.get("executionGuard") or {}
    ok = (
        table.get("status") == "CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_FOR_WORKBENCH_RUN"
        and table.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and table.get("rowCount") == 19
        and len(rows) == 19
        and table.get("solverExecution") == "none"
        and table.get("meshExecution") == "none"
        and table.get("designXplorerExecution") == "none"
        and table.get("optiSlangExecution") == "none"
        and table.get("rsoExecution") == "none"
        and table.get("readyForWorkbenchRun") is True
        and table.get("readyAfterGeometryDomainAndReadbackPass") is True
        and table.get("currentSourceEvidenceFresh") is True
        and table.get("geometryReadyForAct") is True
        and table.get("shapeAcceptanceEvidenceAvailable") is True
        and table.get("shapeEvidencePass") is True
        and table.get("shapeSmoothNoseRadiusProfile") is True
        and table.get("gearcaseSeparatedForLoadAccounting") is True
        and wb_map.get("P4", {}).get("name") == "CAMBER_VALUE"
        and wb_map.get("P9", {}).get("name") == "TIP_SMOOTHING"
        and wb_map.get("P10", {}).get("name") == "TIP_PARAMETER"
        and wb_map.get("P11", {}).get("name") == "GEARCASE_NOSE_LENGTH"
        and wb_map.get("P12", {}).get("name") == "GEARCASE_TIP_RADIUS"
        and wb_map.get("P13", {}).get("name") == "GEARCASE_BLEND_LENGTH"
        and abs(as_float(wb_map.get("P11", {}).get("baseline")) - 142.875) < 1.0e-9
        and abs(as_float(wb_map.get("P12", {}).get("baseline")) - 5.0) < 1.0e-9
        and abs(as_float(wb_map.get("P13", {}).get("baseline")) - 7.5) < 1.0e-9
        and row_map.get("DP012_gearcase_nose_length_low", {}).get("P11_GEARCASE_NOSE_LENGTH") == "114.3"
        and row_map.get("DP013_gearcase_nose_length_high", {}).get("P11_GEARCASE_NOSE_LENGTH") == "171.45"
        and row_map.get("DP014_gearcase_tip_radius_low", {}).get("P12_GEARCASE_TIP_RADIUS") == "3"
        and row_map.get("DP015_gearcase_tip_radius_high", {}).get("P12_GEARCASE_TIP_RADIUS") == "8"
        and row_map.get("DP016_gearcase_blend_length_low", {}).get("P13_GEARCASE_BLEND_LENGTH") == "5"
        and row_map.get("DP017_gearcase_blend_length_high", {}).get("P13_GEARCASE_BLEND_LENGTH") == "12"
        and row_map.get("DP018_final_restore", {}).get("P13_GEARCASE_BLEND_LENGTH") == "7.5"
        and guard.get("mustNotSolve") is True
        and guard.get("mustRunAfterGeometryDomainGatePasses") is True
        and guard.get("mustRequireCurrentSourceEvidenceFresh") is True
        and guard.get("mustRequireShapeEvidencePass") is True
        and guard.get("mustRequireSmoothNoseRadiusProfile") is True
        and guard.get("mustRequireHubFaceAndCenterBoreCoverage") is True
        and guard.get("mustRequireSeparatedGearcaseLoadAccounting") is True
        and guard.get("mustConfirmWorkbenchReadbackMatchesP1ToP13") is True
        and guard.get("abortIfGearcaseParametersMissing") is True
        and set(table.get("newPostGearcaseParameters") or [])
        == {"GEARCASE_NOSE_LENGTH", "GEARCASE_TIP_RADIUS", "GEARCASE_BLEND_LENGTH"}
        and "P11-P13" in text
        and "It must not update Meshing, Fluent, DesignXplorer, optiSLang, or RSO." in text
        and "smooth nose radius profile" in text
        and "separated gearcase load accounting" in text
        and "Abort if `P10 TIP_PARAMETER` reads the stale `0.05` value." in text
        and "GEARCASE_NOSE_LENGTH" in text
        and "CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_BLOCKED_BY_GEOMETRY_GATE" in script
        and "WORKBENCH_MAP" in script
        and "expectedRowCount" in runner
        and "max_expected_parameter_index" in runner
        and "allSidecarsExist" in runner
        and "gearcase_final.sat" in runner
        and "gearcase_final.step" in runner
        and "rowCount -ne 13" not in runner
        and "range(1, 11)" not in runner
        and "fieldnames.append(key)" in runner
        and "Post-Gearcase P1-P13 No-Solve DP Table" in workflow
        and "Post-Gearcase No-Solve DP Geometry Proof Guard" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_postgearcase_act_nosolve_dp_table",
        ok,
        "Post-gearcase no-solve Workbench DP table includes P1-P13 and keeps gearcase parameter proof separated from mesh/solver/RSO.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "runnerPath": str(runner_path),
            "status": table.get("status"),
            "rowCount": table.get("rowCount"),
        },
    )


def test_caeses44_current_branch_act_nosolve_operator_card(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-act-nosolve-operator-card.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    card = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    wb_map = {item.get("workbenchParameter"): item for item in card.get("workbenchParameterMap", [])}
    guard = card.get("noSolveGuard") or {}
    ok = (
        card.get("status") == "CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_READY_FOR_NO_SOLVE_ACT"
        and card.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and card.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION"
        and card.get("currentSourceEvidenceFresh") is True
        and card.get("geometryReadyForAct") is True
        and card.get("shapeAcceptanceEvidenceAvailable") is True
        and card.get("shapeEvidencePass") is True
        and card.get("shapeSmoothNoseRadiusProfile") is True
        and card.get("gearcaseSeparatedForLoadAccounting") is True
        and card.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and card.get("requiredWallName") == "gearcase_wall"
        and card.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and card.get("actContinuationStatus")
        == "CURRENT_BRANCH_POSTGEARCASE_ACT_CONTINUATION_READY_NO_SOLVE"
        and card.get("actNoSolveDpTableStatus")
        == "CURRENT_BRANCH_POSTGEARCASE_ACT_NOSOLVE_DP_TABLE_READY_FOR_WORKBENCH_RUN"
        and card.get("postGearcaseNoSolveDpRowCount") == 19
        and card.get("expectedWorkbenchParameterCount") == 13
        and card.get("installedActPreferred") is True
        and card.get("customActFallbackOnly") is True
        and card.get("allowedToRunWorkbenchNow") is True
        and card.get("noSolveOnly") is True
        and card.get("readyForMesh") is False
        and card.get("readyForDoeRso") is False
        and "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1" in card.get("continuationCommand", "")
        and "-RunBridgeRefresh" in card.get("bridgeRefreshCommand", "")
        and "-RunReadback" in card.get("readbackCommand", "")
        and "-RunDpTable" in card.get("dpTableCommand", "")
        and wb_map.get("P1", {}).get("name") == "RADIUS"
        and wb_map.get("P9", {}).get("name") == "TIP_SMOOTHING"
        and wb_map.get("P10", {}).get("name") == "TIP_PARAMETER"
        and wb_map.get("P11", {}).get("name") == "GEARCASE_NOSE_LENGTH"
        and wb_map.get("P12", {}).get("name") == "GEARCASE_TIP_RADIUS"
        and wb_map.get("P13", {}).get("name") == "GEARCASE_BLEND_LENGTH"
        and abs(as_float(wb_map.get("P11", {}).get("baseline")) - 142.875) < 1.0e-9
        and abs(as_float(wb_map.get("P12", {}).get("baseline")) - 5.0) < 1.0e-9
        and abs(as_float(wb_map.get("P13", {}).get("baseline")) - 7.5) < 1.0e-9
        and guard.get("mustNotEditSourceFdb") is True
        and guard.get("mustCopyWorkbenchProjectBeforeRun") is True
        and guard.get("mustNotRunMeshing") is True
        and guard.get("mustNotRunFluent") is True
        and guard.get("mustNotRunDesignXplorer") is True
        and guard.get("mustNotRunOptiSlang") is True
        and guard.get("mustNotRunRso") is True
        and guard.get("mustUseInstalledActFirst") is True
        and guard.get("customActFallbackOnly") is True
        and guard.get("mustRequireCurrentSourceEvidenceFresh") is True
        and guard.get("mustRequireShapeEvidencePass") is True
        and guard.get("mustRequireSmoothNoseRadiusProfile") is True
        and guard.get("mustRequireHubFaceAndCenterBoreCoverage") is True
        and guard.get("mustRequireSeparatedGearcaseLoadAccounting") is True
        and guard.get("mustConfirmWorkbenchReadbackMatchesP1ToP13") is True
        and guard.get("mustRestoreBaselineAtFinalDesignPoint") is True
        and row_map.get(("manual_gate", "current_geometry_source"), {}).get("status") == "pass"
        and row_map.get(("geometry_gate", "postsave_domain_gate"), {}).get("status") == "pass"
        and row_map.get(("shape_gate", "smooth_nose_radius_profile"), {}).get("status") == "pass"
        and row_map.get(("shape_gate", "hub_face_and_center_bore_coverage"), {}).get("status") == "pass"
        and row_map.get(("domain_gate", "separated_gearcase_load_accounting"), {}).get("status") == "pass"
        and row_map.get(("act_gate", "installed_extension_bridge_refresh"), {}).get("status") == "ready_for_bridge_refresh"
        and row_map.get(("readback_gate", "p1_p13_no_solve_readback"), {}).get("status") == "ready_after_bridge_refresh"
        and row_map.get(("dp_gate", "p1_p13_no_solve_dp_replay"), {}).get("status") == "ready_after_readback"
        and row_map.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "blocked"
        and "Do not run Workbench ACT until" in text
        and "No-Solve Command Order" in text
        and "smooth nose radius profile" in text
        and "separated gearcase load accounting" in text
        and "Expected parameters: `13`" in text
        and "`P13`" in text
        and "`|02_solid|gearcase_final`" in text
        and "`gearcase_wall`" in text
        and "Do not run Meshing, Fluent, DesignXplorer, optiSLang, or RSO" in text
        and "This card is not a solver DOE/RSO release" in text
        and "ACT_NOSOLVE_OPERATOR_CARD" in script
        and "ACT_CONTINUATION" in script
        and "mustNotRunFluent" in script
        and "Current Branch ACT No-Solve Operator Card" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_act_nosolve_operator_card",
        ok,
        "Generated Workbench no-solve operator card stages installed ACT refresh/readback/DP replay while blocking mesh, Fluent, and RSO.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": card.get("status"),
            "expectedWorkbenchParameterCount": card.get("expectedWorkbenchParameterCount"),
        },
    )


def test_caeses44_current_branch_nosecone_geometry_spec(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-nosecone-geometry-spec.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    spec = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    targets = spec.get("targets") or {}
    model_fidelity = spec.get("modelFidelity") or {}
    standard_check = spec.get("standardCheck") or {}
    params = spec.get("currentPropellerParameters") or {}
    ok = (
        spec.get("status") == "CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE"
        and spec.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and spec.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and spec.get("currentSourceEvidenceFresh") is False
        and spec.get("geometryReadyForAct") is False
        and spec.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and spec.get("requiredWallName") == "gearcase_wall"
        and spec.get("readyForAct") is False
        and spec.get("readyForMesh") is False
        and spec.get("readyForDoeRso") is False
        and model_fidelity.get("class") == "axisymmetric_outboard_nose_cap"
        and spec.get("notFullLowerUnit") is True
        and "complete lower-unit/skeg geometry" in set(spec.get("notModeled") or [])
        and abs(as_float(targets.get("diameterMm")) - 381.0) < 1.0e-9
        and abs(as_float(targets.get("hubDiameterMm")) - 114.3) < 1.0e-9
        and abs(as_float(targets.get("bulletRadiusMm")) - 57.15) < 1.0e-9
        and abs(as_float(targets.get("noseLengthMm")) - 142.875) < 1.0e-9
        and abs(as_float(targets.get("tipRadiusMm")) - 5.0) < 1.0e-9
        and abs(as_float(targets.get("blendLengthMm")) - 7.5) < 1.0e-9
        and abs(as_float(targets.get("minAxialSpanMm")) - 107.15625) < 1.0e-9
        and abs(as_float(targets.get("minRootFaceCoverageRadiusMm")) - 51.435) < 1.0e-9
        and abs(as_float(targets.get("hubBoreProbeRadiusMm")) - 25.7175) < 1.0e-9
        and abs(as_float(targets.get("maxProfileReverseGrowthMm")) - 6.858) < 1.0e-9
        and abs(as_float(targets.get("maxProfileAdjacentDropMm")) - 40.005) < 1.0e-9
        and targets.get("centerBoreClosedAtRoot") == "required"
        and targets.get("sourceAxis") == "negativez"
        and params.get("TIP_PARAMETER") == "0.15"
        and params.get("TIP_SMOOTHING") == "0.15"
        and (spec.get("firstCfdBorePolicy") or {}).get("status") == "closed_or_covered_for_water_only_branch"
        and "Propeller KT, KQ, eta0, and shaft torque stay on rotating propeller walls only."
        in spec.get("propellerLoadPolicy", "")
        and "gearcase_wall loads are stationary installed-system reports" in spec.get("gearcaseLoadPolicy", "")
        and (standard_check.get("source") or "").startswith("ITTC Recommended Procedure")
        and row_map.get(("source", "current_branch_fdb"), {}).get("status") == "manual_save_required"
        and row_map.get(("identity", "production_object"), {}).get("value") == "|02_solid|gearcase_final"
        and row_map.get(("identity", "wall_name"), {}).get("value") == "gearcase_wall"
        and row_map.get(("dimension", "GEARCASE_NOSE_LENGTH"), {}).get("value") == "142.875"
        and row_map.get(("dimension", "HUB_BORE_PROBE_RADIUS"), {}).get("value") == "25.7175"
        and row_map.get(("dimension", "MAX_PROFILE_REVERSE_GROWTH"), {}).get("value") == "6.858"
        and row_map.get(("dimension", "MAX_PROFILE_ADJACENT_DROP"), {}).get("value") == "40.005"
        and row_map.get(("acceptance", "closed_or_covered_center_bore"), {}).get("status") == "required"
        and row_map.get(("acceptance", "smooth_radius_profile"), {}).get("status") == "required"
        and "reverse-growing" in row_map.get(("acceptance", "smooth_radius_profile"), {}).get("note", "")
        and row_map.get(("acceptance", "installed_load_accounting"), {}).get("value") == "gearcase_wall axial force reported separately"
        and row_map.get(("downstream_gate", "act_no_solve"), {}).get("status")
        == "CURRENT_BRANCH_ACT_NOSOLVE_OPERATOR_CARD_READY_BLOCKED_BY_GEOMETRY_GATE"
        and "Create a smooth stationary outboard gearcase-emulating nose cone/bullet" in text
        and "| `GEARCASE_NOSE_LENGTH` | `142.875` | `mm` |" in text
        and "| `HUB_BORE_PROBE_RADIUS` | `25.7175` | `mm` |" in text
        and "| `MAX_PROFILE_REVERSE_GROWTH` | `6.858` | `mm` |" in text
        and "| `MAX_PROFILE_ADJACENT_DROP` | `40.005` | `mm` |" in text
        and "`|02_solid|gearcase_final`" in text
        and "`gearcase_wall`" in text
        and "Pass the radius-profile smoothness gate" in text
        and "Keep `gearcase_wall` out of prop-only KT/KQ/eta and shaft torque." in text
        and "NOSECONE_GEOMETRY_SPEC" in script
        and "SHAPE_GATE" in script
        and "closed_or_covered_center_bore" in script
        and "smooth_radius_profile" in script
        and "Current Branch Nose-Cone Geometry Spec" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_nosecone_geometry_spec",
        ok,
        "Current-branch outboard nose-cone geometry spec captures dimensions, bore closure, object/wall identity, and load accounting before manual CAESES save.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": spec.get("status"),
            "noseLengthMm": targets.get("noseLengthMm"),
            "hubBoreProbeRadiusMm": targets.get("hubBoreProbeRadiusMm"),
        },
    )


def test_caeses44_current_branch_headless_nosecone_feasibility(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-headless-nosecone-feasibility.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    probe_path = (
        repo_root
        / "caeses_runs"
        / "caeses44_current_branch_gearcase_headless_syntax_20260531_001"
        / "native_command_probe_summary.json"
    )
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    card = load_json(json_path)
    probe = load_json(probe_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    evidence_paths = {item.get("path") for item in card.get("docEvidence") or []}
    ok = (
        card.get("status")
        == "CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_REJECT_DIRECT_BATCH_CREATE_FUNCTION"
        and card.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and card.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and card.get("sourceChangedSinceBlockedProbe") is False
        and card.get("copyOnlyProbe") is True
        and card.get("sourceMutated") is False
        and card.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and card.get("requiredWallName") == "gearcase_wall"
        and card.get("probeSummaryPath").endswith("native_command_probe_summary.json")
        and card.get("probeSuccess") is False
        and card.get("probeCommandError") is True
        and card.get("probeLicenseBlocked") is False
        and card.get("probeTimedOut") is False
        and card.get("caesesLaunchPassed") is True
        and card.get("directCreateFunctionRejected") is True
        and card.get("directBatchCreateFunctionRoute") == "rejected"
        and card.get("caesesCrtAvailableForCopyProbes") is True
        and card.get("manualSourceMutationStillRequired") is True
        and "persistent Feature Definition" in card.get("recommendedRoute", "")
        and "persistent CAESES Feature Definition instance" in card.get("recommendedNativeRoute", "")
        and "copied .fdb" in card.get("headlessFdfRoute", "")
        and "Direct top-level batch execution" in card.get("rejectedRoute", "")
        and probe.get("commandError") is True
        and probe.get("licenseBlocked") is False
        and "Could not resolve creator" in probe.get("stdoutTail", "")
        and r"resources\CAESES Help\Batch_Mode\Introduction.html" in evidence_paths
        and r"resources\CAESES Help\Features\Creating_a_Feature.html" in evidence_paths
        and r"resources\CAESES Help\Geometry_Modeling\BReps_and_Solids.html" in evidence_paths
        and r"resources\CAESES Help\Integrations\ANSYS_ACT_App.html" in evidence_paths
        and r"C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\features\Breps\DomainBoxBrep.fdf"
        in evidence_paths
        and row_map.get(("copy_probe", "caeses_crt_launch"), {}).get("status") == "pass"
        and row_map.get(("copy_probe", "production_source_mutation"), {}).get("status") == "not_mutated"
        and row_map.get(("copy_probe", "direct_create_function_as_batch_commands"), {}).get("status")
        == "rejected"
        and row_map.get(("native_route", "persistent_feature_definition"), {}).get("status") == "required"
        and row_map.get(("batch_route", "post_feature_design_points"), {}).get("status")
        == "allowed_after_persistent_feature"
        and "Copy-only probe: `True`" in text
        and "Production source mutated: `False`" in text
        and "CAESES launch passed: `True`" in text
        and "Direct batch create-function route: `rejected`" in text
        and "Future Headless Route" in text
        and "Documentation Evidence" in text
        and "CURRENT_BRANCH_HEADLESS_NOSECONE_FEASIBILITY_REJECT_DIRECT_BATCH_CREATE_FUNCTION" in script
        and "docEvidence" in script
        and "headlessFdfRoute" in script
        and "Current Branch Headless Nose-Cone Feasibility" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_headless_nosecone_feasibility",
        ok,
        "Current-branch headless nose-cone feasibility gate rejects direct batch feature creation and preserves the native persistent-feature route.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": card.get("status"),
            "directBatchCreateFunctionRoute": card.get("directBatchCreateFunctionRoute"),
            "sourceMutated": card.get("sourceMutated"),
        },
    )


def test_caeses44_current_branch_copy_first_fdf_loader_contract(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-copy-first-fdf-loader.py"
    fdf_path = repo_root / "tools" / "GearcaseNoseConeBrep.fdf"
    probe_path = repo_root / "tools" / "caeses44-current-branch-copy-first-fdf-loader-probe.fsc"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    fdf = fdf_path.read_text(encoding="ascii")
    probe = probe_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    card = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    ok = (
        card.get("status") == "CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_CONTRACT_READY_STATIC_ONLY"
        and card.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and card.get("featureDefinitionName") == "GearcaseNoseConeBrep"
        and card.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and card.get("requiredWallName") == "gearcase_wall"
        and card.get("copyFirstOnly") is True
        and card.get("productionSourceMutated") is False
        and card.get("sourceApplyAllowed") is False
        and card.get("loadCommandConfirmed") is False
        and card.get("caesesLoadedProbeRun") is False
        and card.get("readyForSourceApply") is False
        and card.get("readyForAct") is False
        and card.get("readyForMesh") is False
        and card.get("readyForDoeRso") is False
        and card.get("schemaConfidence") == "best_effort_static_not_caeses_loaded"
        and card.get("nextGate") == "copy_only_caeses_fdf_load_instantiate_probe"
        and "featureDefinition GearcaseNoseConeBrep()" in fdf
        and '.setCreatorByHistory("[B64]' in fdf
        and '[FDouble, "hubRadius"' in fdf
        and '[FDouble, "noseLength"' in fdf
        and '[FDouble, "tipRadius"' in fdf
        and '[FDouble, "blendLength"' in fdf
        and '[FDouble, "rootZ"' in fdf
        and '[FColor, "wallColor"' in fdf
        and '[FBrep, "|gearcase_final", "", false, true, true, ""]' in fdf
        and "FBrepSolidFromIntersections" in fdf
        and ".registerFeature();" in fdf
        and "gearcase_wall" in fdf
        and "CODEX_FDF_LOADER_CONTRACT|blocked_until_caeses_fdf_load_command_confirmed" in probe
        and "Run only on a copied .fdb" in probe
        and "exportStep(\"gearcase_final.step\")" in probe
        and row_map.get(("fdf_static_check", "feature_definition"), {}).get("status") == "pass"
        and row_map.get(("fdf_static_check", "creator_history_b64"), {}).get("status") == "pass"
        and row_map.get(("fdf_static_check", "attribute_wall_color"), {}).get("status") == "pass"
        and row_map.get(("fdf_static_check", "type_provider"), {}).get("status") == "pass"
        and row_map.get(("guard", "copy_first_only"), {}).get("status") == "required"
        and row_map.get(("guard", "production_source_apply"), {}).get("status") == "blocked"
        and row_map.get(("probe_gap", "caeses_fdf_load_command"), {}).get("status") == "not_confirmed"
        and row_map.get(("industry_check", "smooth_stationary_gearcase"), {}).get("status") == "aligned"
        and "Copy-first only: `True`" in text
        and "Production source mutated: `False`" in text
        and "CAESES load command confirmed: `False`" in text
        and "Run a CAESES_crt copy-only load/instantiate probe" in text
        and "CURRENT_BRANCH_COPY_FIRST_FDF_LOADER_CONTRACT_READY_STATIC_ONLY" in script
        and "setCreatorByHistory" in script
        and "best_effort_static_not_caeses_loaded" in script
        and "Current Branch Copy-First FDF Loader Contract" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_copy_first_fdf_loader_contract",
        ok,
        "Current-branch copy-first FDF loader contract produces a static GearcaseNoseConeBrep feature definition while keeping source apply blocked.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "fdfPath": str(fdf_path),
            "probePath": str(probe_path),
            "status": card.get("status"),
            "loadCommandConfirmed": card.get("loadCommandConfirmed"),
            "readyForSourceApply": card.get("readyForSourceApply"),
        },
    )


def test_caeses44_current_branch_fdf_load_probe(repo_root, checks):
    runner_path = repo_root / "tools" / "invoke-caeses44-current-branch-copy-first-fdf-load-probe.ps1"
    builder_path = repo_root / "tools" / "build-caeses44-current-branch-fdf-load-probe-report.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_FDF_LOAD_PROBE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_FDF_LOAD_PROBE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_FDF_LOAD_PROBE_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    run_dir = repo_root / "caeses_runs" / "caeses44_current_branch_fdf_load_probe_production_scope_20260531_002"
    summary_path = run_dir / "fdf_load_probe_summary.json"
    step_path = run_dir / "gearcase_child.step"
    sat_path = run_dir / "gearcase_child.sat"
    production_step_path = run_dir / "gearcase_production_child.step"
    production_sat_path = run_dir / "gearcase_production_child.sat"
    runner = runner_path.read_text(encoding="utf-8")
    builder = builder_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    card = load_json(json_path)
    summary = load_json(summary_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    markers = summary.get("markers") or {}
    step_export = card.get("stepExport") or {}
    sat_export = card.get("satExport") or {}
    production_step_export = card.get("productionStepExport") or {}
    production_sat_export = card.get("productionSatExport") or {}
    ok = (
        card.get("status") == "CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY_PRODUCTION_SCOPE"
        and card.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and card.get("copyProbePassed") is True
        and card.get("copyFirstOnly") is True
        and card.get("productionScopeProbe") is True
        and card.get("productionSourceMutated") is False
        and card.get("sourceApplyAllowed") is False
        and card.get("loadCommandConfirmed") is True
        and card.get("loadCommand") == 'createFeature("GearcaseNoseConeBrep.fdf",false)'
        and card.get("rootFeaturePathInCopy") == "|02_solid|gearcase"
        and card.get("requiredObjectPathInCopy") == "|02_solid|gearcase:gearcase_final"
        and card.get("initialObjectPathInCopy") == "f1:gearcase_final"
        and card.get("requiredWallName") == "gearcase_wall"
        and card.get("wallColorInvalidDefault") is False
        and card.get("nextGate") == "ask_user_before_active_source_apply_with_production_scope"
        and card.get("readyForSourceApply") is False
        and card.get("readyForAct") is False
        and card.get("readyForMesh") is False
        and card.get("readyForDoeRso") is False
        and step_export.get("exists") is True
        and int(step_export.get("length") or 0) > 1000
        and sat_export.get("exists") is True
        and int(sat_export.get("length") or 0) > 1000
        and production_step_export.get("exists") is True
        and int(production_step_export.get("length") or 0) > 1000
        and production_sat_export.get("exists") is True
        and int(production_sat_export.get("length") or 0) > 1000
        and step_path.exists()
        and step_path.stat().st_size > 1000
        and sat_path.exists()
        and sat_path.stat().st_size > 1000
        and production_step_path.exists()
        and production_step_path.stat().st_size > 1000
        and production_sat_path.exists()
        and production_sat_path.stat().st_size > 1000
        and summary.get("status") == "CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY_PRODUCTION_SCOPE"
        and summary.get("success") is True
        and summary.get("productionScopeProbe") is True
        and summary.get("commandError") is False
        and summary.get("licenseBlocked") is False
        and summary.get("wallColorInvalidDefault") is False
        and markers.get("openedProject") is True
        and markers.get("wallColorDefined") is True
        and markers.get("createFeatureCommand") is True
        and markers.get("featureTypeReadback") is True
        and markers.get("exportedChild") is True
        and markers.get("productionScopeMoved") is True
        and markers.get("productionScopeChildReadback") is True
        and markers.get("productionScopeChildExported") is True
        and markers.get("savedProject") is True
        and row_map.get(("probe", "copy_only"), {}).get("status") == "pass"
        and row_map.get(("probe", "caeses_create_feature"), {}).get("status") == "pass"
        and row_map.get(("probe", "gearcase_wall_color"), {}).get("status") == "pass"
        and row_map.get(("probe", "feature_child_brep"), {}).get("status") == "pass"
        and row_map.get(("probe", "production_scope_path"), {}).get("status") == "pass"
        and row_map.get(("export", "step"), {}).get("status") == "pass"
        and row_map.get(("export", "sat"), {}).get("status") == "pass"
        and row_map.get(("export", "production_scope_step"), {}).get("status") == "pass"
        and row_map.get(("export", "production_scope_sat"), {}).get("status") == "pass"
        and row_map.get(("guard", "source_apply"), {}).get("status") == "blocked_until_user_approval"
        and "createFeature(\"' + `$fdfCommandPath + '\",false)" in runner
        and "color gearcase_wall()" in runner
        and "f1:gearcase_final.exportStep" in runner
        and "gearcase.setScope(|02_solid)" in runner
        and "|02_solid|gearcase:gearcase_final.exportStep" in runner
        and "propeller\\manual_results\\baseline\\input" in runner
        and "CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY_PRODUCTION_SCOPE" in builder
        and "|02_solid|gearcase:gearcase_final" in builder
        and "Current Branch FDF Load Probe Pass" in workflow
        and "Current Branch FDF Production Scope Probe Pass" in workflow
        and "Status: `CURRENT_BRANCH_FDF_LOAD_PROBE_PASS_COPY_ONLY_PRODUCTION_SCOPE`" in text
        and "gearcase_wall` color" in text
    )
    add_check(
        checks,
        "caeses44_current_branch_fdf_load_probe",
        ok,
        "Copy-only CAESES 4.4 FDF load probe creates gearcase_wall, loads GearcaseNoseConeBrep, moves it under |02_solid|gearcase, and exports the gearcase_final child STEP/SAT without source mutation.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "runnerPath": str(runner_path),
            "builderPath": str(builder_path),
            "summaryPath": str(summary_path),
            "stepPath": str(step_path),
            "satPath": str(sat_path),
            "productionStepPath": str(production_step_path),
            "productionSatPath": str(production_sat_path),
            "status": card.get("status"),
            "nextGate": card.get("nextGate"),
        },
    )


def test_caeses44_current_branch_first_cfd_operator_card(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-first-cfd-operator-card.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    card = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    op = card.get("operatingPoint") or {}
    cpu = card.get("cpuRule") or {}
    smoothness = card.get("noseconeSmoothnessTargets") or {}
    ok = (
        card.get("status") == "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS"
        and card.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and card.get("currentBranchStatus") == "CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS"
        and card.get("currentSourceEvidenceFresh") is True
        and card.get("geometryReadyForAct") is True
        and card.get("shapeEvidencePass") is True
        and card.get("shapeSmoothNoseRadiusProfile") is True
        and card.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and card.get("gearcaseSeparatedForLoadAccounting") is True
        and card.get("meshPreflightStatus") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and card.get("meshPreflightBlockedMrfPropWallLabels") is False
        and card.get("mrfInitializerPhysicsStatus")
        == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
        and card.get("mrfInitializerPhysicsBlocked") is True
        and card.get("mrfInitializerExpectedDirectionKT") > 20.0
        and card.get("mrfInitializerAbsEta0") > 40.0
        and (card.get("mrfInitializerReverseFlow") or {}).get("maxPercent") > 50.0
        and card.get("mrfPropWallSelectionNamed") is False
        and card.get("mrfPropWallSelectionRepaired") is True
        and card.get("mrfPropWallReportingClean") is True
        and card.get("installedMrfReportingPass") is True
        and card.get("installedActNoSolvePass") is True
        and card.get("meshInputStrategy") == "prepared_openwater_fluid_domain_step"
        and card.get("meshInputStepResolved") is True
        and card.get("meshInputStepFileName") == "caeses44_15x23p_openwater_domain.step"
        and "caeses_installed_domain_inputs" in card.get("meshInputCandidateRemoteDir", "")
        and "caeses44_15x23p_openwater_domain.step" in card.get("meshInputStepRemotePath", "")
        and card.get("meshBoundaryLayerZoneMode") == "rotating-noninterface"
        and "installed_propeller_final.step" in card.get("rawCombinedInstalledStepRemotePath", "")
        and card.get("rawCombinedInstalledStepRole")
        == "act_and_geometry_export_proof_only_not_production_volume_mesh_input"
        and card.get("readyForMesh") is True
        and card.get("readyForFirstMrf") is True
        and card.get("readyForDoeRso") is False
        and card.get("meshElementCount") == 3421797
        and card.get("meshVolumeMeshPath", "").endswith("op_0057_volume_mesh.msh.h5")
        and card.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and card.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and card.get("requiredWallName") == "gearcase_wall"
        and op.get("name") == "outboard_15x23_29mph_1520rpm"
        and op.get("propRpm") == 1520
        and op.get("advanceSpeedMph") == 29
        and abs(as_float(op.get("diameterM")) - 0.381) < 1.0e-12
        and cpu.get("formula") == "min(12, max(1, floor(element_count / 60000)))"
        and cpu.get("exampleElementCount") == 633923
        and cpu.get("exampleCoreCount") == 10
        and abs(as_float(smoothness.get("maxProfileReverseGrowthMm")) - 6.858) < 1.0e-9
        and abs(as_float(smoothness.get("maxProfileAdjacentDropMm")) - 40.005) < 1.0e-9
        and card.get("stepWrapper", "").endswith("invoke-openprop-pyfluent-step-smoke.ps1")
        and card.get("mrfWrapper", "").endswith("invoke-openprop-pyfluent-mrf-smoke.ps1")
        and "InstalledGearcasePreflightJson" in card.get("stepMeshCommandTemplate", "")
        and "-AttemptVolumeMesh" in card.get("stepMeshCommandTemplate", "")
        and "-StepFileName 'caeses44_15x23p_openwater_domain.step'" in card.get("stepMeshCommandTemplate", "")
        and "-BoundaryLayerZoneMode rotating-noninterface" in card.get("stepMeshCommandTemplate", "")
        and "<accepted_prepared_fluid_domain_remote_dir>" not in card.get("stepMeshCommandTemplate", "")
        and "<accepted_openwater_fluid_domain.step>" not in card.get("stepMeshCommandTemplate", "")
        and "-AddBoundaryLayers" in card.get("stepMeshCommandTemplate", "")
        and "-ElementCount 3421797" in card.get("stepMeshCommandTemplate", "")
        and "-MaxProcessorCount 12" in card.get("stepMeshCommandTemplate", "")
        and "op_0057_volume_mesh.msh.h5" in card.get("mrfInitializerCommandTemplate", "")
        and "-Iterations 100" in card.get("mrfInitializerCommandTemplate", "")
        and "-SplitPropWallHubRegister" in card.get("mrfInitializerCommandTemplate", "")
        and "-MomentumScheme first-order-upwind" in card.get("mrfInitializerCommandTemplate", "")
        and "gearcase_wall,gearcase,nosecone,nose_cone" in card.get("mrfInitializerCommandTemplate", "")
        and "-Iterations 300" in card.get("mrfContinuationCommandTemplate", "")
        and "-ChunkIterations 50" in card.get("mrfContinuationCommandTemplate", "")
        and "-MomentumScheme second-order-upwind" in card.get("mrfContinuationCommandTemplate", "")
        and "-AxialFlowDirection plus-x-to-minus-x" in card.get("mrfDiagnosticCommandTemplate", "")
        and row_map.get(("source_gate", "current_branch_gearcase_save"), {}).get("status")
        == "CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS"
        and row_map.get(("geometry_gate", "nosecone_shape_domain"), {}).get("status") == "pass"
        and row_map.get(("geometry_gate", "smooth_nose_radius_profile"), {}).get("status") == "pass"
        and row_map.get(("geometry_gate", "intended_profile_envelope"), {}).get("status") == "pass"
        and row_map.get(("domain_gate", "separated_gearcase_load_accounting"), {}).get("status") == "pass"
        and "smoothNoseRadiusProfile" in row_map.get(("geometry_gate", "nosecone_shape_domain"), {}).get("stopIf", "")
        and "smooth-radius-profile proof" in row_map.get(("mesh_preflight", "current_branch_mesh_fluent_preflight"), {}).get("stopIf", "")
        and row_map.get(("act_gate", "p1_p13_no_solve_act"), {}).get("status")
        == "pass"
        and row_map.get(("mesh_preflight", "current_branch_mesh_fluent_preflight"), {}).get("status")
        == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and row_map.get(("mesh_run", "installed_openwater_domain_volume_mesh"), {}).get("status") == "ready_next"
        and row_map.get(("mrf_run", "first_order_mrf_initializer"), {}).get("status") == "blocked_physics_gate"
        and row_map.get(("mrf_diagnostic", "flow_direction_boundary_check"), {}).get("status") == "current"
        and row_map.get(("mrf_run", "second_order_mrf_convergence"), {}).get("status") == "blocked_until_initializer_physics_gate"
        and row_map.get(("reporting_gate", "installed_load_accounting"), {}).get("status")
        == "INSTALLED_MRF_REPORTING_GATE_PASS"
        and row_map.get(("optimization_gate", "solver_doe_rso_release"), {}).get("status") == "blocked"
        and "This is the first installed CFD validation path" in text
        and "Max radius-profile reverse growth: `6.858 mm`" in text
        and "Smooth nose radius profile: `True`" in text
        and "Gearcase separated for load accounting: `True`" in text
        and "MRF prop wall labels named: `False`" in text
        and "MRF prop wall reporting clean: `True`" in text
        and "Mesh elements: `3421797`" in text
        and "Max adjacent radius-profile drop: `40.005 mm`" in text
        and "Require the post-save shape gate to prove `smoothNoseRadiusProfile`" in text
        and "Example: `633923` elements -> `10` cores." in text
        and "first 100-iteration MRF run as initialization only" in text
        and "MRF initializer physics status: `CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET`" in text
        and "physically impossible KT/KQ/eta" in text
        and "rotating-domain fallback fragments" in text
        and "clean blade/hub wall reporting" in text
        and "Continue to second-order/PRESTO convergence" in text
        and "Keep `gearcase_wall` out of prop-only coefficient and shaft-torque surfaces." in text
        and "Boolean-prepared open-water fluid-domain STEP" in text
        and "FIRST_CFD_OPERATOR_CARD" in script
        and "noseconeSmoothnessTargets" in script
        and "smoothNoseRadiusProfile" in script
        and "mrf_continue_command_template" in script
        and "STEP_WRAPPER" in script
        and "MRF_WRAPPER" in script
        and "mesh_input_step_resolved" in script
        and "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_PROP_WALL_LABELS" in script
        and "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_BLOCKED_MRF_INITIALIZER_PHYSICS" in script
        and "blocked_until_prop_wall_labels" in script
        and "Current Branch First CFD Operator Card" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_first_cfd_operator_card",
        ok,
        "Current-branch first CFD operator card stages mesh, MRF initialization/continuation, installed reporting, and validation while blocking DOE/RSO.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": card.get("status"),
            "exampleCoreCount": cpu.get("exampleCoreCount"),
        },
    )


def test_caeses44_current_branch_status_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-status-gate.py"
    status_script_path = repo_root / "tools" / "invoke-caeses44-current-branch-status.ps1"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_STATUS_GATE_20260531.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_STATUS_GATE_20260531.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_STATUS_GATE_20260531.csv"
    latest_json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_STATUS_LATEST.json"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    status_script = status_script_path.read_text(encoding="ascii")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    latest = load_json(latest_json_path)
    latest_rows = {
        (row.get("rowType"), row.get("name")): row for row in latest.get("rows", [])
    }
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    latest_waiting_for_manual_save = (
        latest.get("status") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and latest.get("sourceChangedSinceBlockedProbe") is False
        and latest.get("latestPostsaveSourceMatchesCurrentBranch") is True
        and latest.get("latestPostsaveTimestampNewerThanBlockedProbe") is False
        and latest.get("currentSourceEvidenceFresh") is False
        and latest.get("caesesClosedForProbe") is True
        and latest.get("latestWaitForSaveStatus") == "WAIT_FOR_SAVE_WAITING_MANUAL_SAVE"
        and "fdb_unchanged_since_blocked_probe" in set(latest.get("latestWaitForSaveBlockedReasons") or [])
        and latest.get("latestProbeStatus") == "SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
        and latest.get("postSaveProbeActuallyRan") is False
        and latest.get("shapeEvidencePass") is False
        and latest.get("shapeSmoothNoseRadiusProfile") is False
        and latest.get("shapeRadiusProfileMatchesIntendedEnvelope") is False
        and latest.get("gearcaseSeparatedForLoadAccounting") is False
        and latest.get("nextGate") == "manual_caeses_save"
        and latest.get("nextCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        and latest_rows.get(("shape_evidence", "smooth_nose_radius_profile"), {}).get("status") == "not_available"
        and latest_rows.get(("shape_evidence", "intended_profile_envelope"), {}).get("status") == "not_available"
        and latest_rows.get(("domain_evidence", "separated_gearcase_load_accounting"), {}).get("status") == "not_available"
        and latest_rows.get(("preflight", "postsave_current_source_evidence"), {}).get("status") == "not_fresh_current_source"
        and "flat hub face and center bore" in latest.get("nextAction", "")
    )
    latest_ready_for_act = (
        latest.get("status") == "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION"
        and latest.get("latestPostsaveSourceMatchesCurrentBranch") is True
        and latest.get("latestPostsaveTimestampNewerThanBlockedProbe") is True
        and latest.get("currentSourceEvidenceFresh") is True
        and latest.get("caesesClosedForProbe") is True
        and latest.get("latestProbeStatus") == "DEDICATED_GEARCASE_FOUND"
        and latest.get("postSaveProbeActuallyRan") is True
        and latest.get("shapeEvidencePass") is True
        and latest.get("shapeSmoothNoseRadiusProfile") is True
        and latest.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and latest.get("gearcaseSeparatedForLoadAccounting") is True
        and latest.get("geometryReadyForAct") is True
        and latest.get("nextGate") == "workbench_act_continuation"
        and "invoke-caeses44-current-branch-postgearcase-act-continuation.ps1" in latest.get("nextCommand", "")
        and latest_rows.get(("shape_evidence", "smooth_nose_radius_profile"), {}).get("status") == "pass"
        and latest_rows.get(("shape_evidence", "intended_profile_envelope"), {}).get("status") == "pass"
        and latest_rows.get(("domain_evidence", "separated_gearcase_load_accounting"), {}).get("status") == "pass"
        and latest_rows.get(("preflight", "postsave_current_source_evidence"), {}).get("status") == "fresh_current_source"
        and "ACT continuation" in latest.get("nextAction", "")
    )
    latest_ready_for_mesh = (
        latest.get("status") == "CURRENT_BRANCH_STATUS_READY_FOR_MESH"
        and latest.get("latestPostsaveSourceMatchesCurrentBranch") is True
        and latest.get("latestPostsaveTimestampNewerThanBlockedProbe") is True
        and latest.get("currentSourceEvidenceFresh") is True
        and latest.get("caesesClosedForProbe") is True
        and latest.get("latestProbeStatus") == "DEDICATED_GEARCASE_FOUND"
        and latest.get("postSaveProbeActuallyRan") is True
        and latest.get("shapeEvidencePass") is True
        and latest.get("shapeSmoothNoseRadiusProfile") is True
        and latest.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and latest.get("gearcaseSeparatedForLoadAccounting") is True
        and latest.get("geometryReadyForAct") is True
        and latest.get("installedSatScopeProofPass") is True
        and latest.get("actNoSolveReadbackP1P13") is True
        and latest.get("actNoSolveDpReplayP1P13") is True
        and latest.get("meshPreflightStatus") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH"
        and latest.get("readyForMesh") is True
        and latest.get("readyForFluentMrf") is False
        and latest.get("nextGate") == "fluent_meshing_installed_step"
        and "invoke-openprop-pyfluent-step-smoke.ps1" in latest.get("nextCommand", "")
        and latest_rows.get(("act_gate", "installed_sat_scope_proof"), {}).get("status") == "pass"
        and latest_rows.get(("mesh_gate", "current_branch_mesh_fluent_preflight"), {}).get("status")
        == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH"
        and latest_rows.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "ready_for_fluent_meshing"
        and "Run Fluent Meshing" in latest.get("nextAction", "")
    )
    latest_ready_for_mrf = (
        latest.get("status") == "CURRENT_BRANCH_STATUS_READY_FOR_FLUENT_MRF"
        and latest.get("latestPostsaveSourceMatchesCurrentBranch") is True
        and latest.get("latestPostsaveTimestampNewerThanBlockedProbe") is True
        and latest.get("currentSourceEvidenceFresh") is True
        and latest.get("postSaveProbeActuallyRan") is True
        and latest.get("shapeEvidencePass") is True
        and latest.get("shapeSmoothNoseRadiusProfile") is True
        and latest.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and latest.get("gearcaseSeparatedForLoadAccounting") is True
        and latest.get("geometryReadyForAct") is True
        and latest.get("installedSatScopeProofPass") is True
        and latest.get("actNoSolveReadbackP1P13") is True
        and latest.get("actNoSolveDpReplayP1P13") is True
        and latest.get("meshPreflightStatus") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and latest.get("readyForMesh") is True
        and latest.get("readyForFluentMrf") is True
        and (
            latest.get("mrfPropWallSelectionRepaired") is True
            or latest.get("mrfPropWallSelectionNamed") is True
        )
        and latest.get("mrfPropWallReportingClean") is True
        and latest.get("nextGate") == "fluent_mrf_initializer"
        and "invoke-openprop-pyfluent-mrf-smoke.ps1" in latest.get("nextCommand", "")
        and "op_0057_volume_mesh.msh.h5" in latest.get("nextCommand", "")
        and "-SplitPropWallHubRegister" in latest.get("nextCommand", "")
        and "-ElementCount 3421797" in latest.get("nextCommand", "")
        and latest_rows.get(("mesh_gate", "current_branch_mesh_fluent_preflight"), {}).get("status")
        == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and latest_rows.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "ready_for_mrf_initializer"
        and "Run the first-order MRF initializer" in latest.get("nextAction", "")
    )
    latest_blocked_mrf_prop_wall_labels = (
        latest.get("status") == "CURRENT_BRANCH_STATUS_BLOCKED_MRF_PROP_WALL_LABELS"
        and latest.get("latestPostsaveSourceMatchesCurrentBranch") is True
        and latest.get("latestPostsaveTimestampNewerThanBlockedProbe") is True
        and latest.get("currentSourceEvidenceFresh") is True
        and latest.get("postSaveProbeActuallyRan") is True
        and latest.get("shapeEvidencePass") is True
        and latest.get("shapeSmoothNoseRadiusProfile") is True
        and latest.get("shapeRadiusProfileMatchesIntendedEnvelope") is True
        and latest.get("gearcaseSeparatedForLoadAccounting") is True
        and latest.get("geometryReadyForAct") is True
        and latest.get("installedSatScopeProofPass") is True
        and latest.get("actNoSolveReadbackP1P13") is True
        and latest.get("actNoSolveDpReplayP1P13") is True
        and latest.get("meshPreflightStatus") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS"
        and latest.get("meshPreflightBlockedMrfPropWallLabels") is True
        and latest.get("mrfPropWallSelectionNamed") is False
        and latest.get("readyForMesh") is True
        and latest.get("readyForFluentMrf") is False
        and latest.get("nextGate") == "fluent_meshing_prop_wall_labels"
        and "invoke-openprop-pyfluent-step-smoke.ps1" in latest.get("nextCommand", "")
        and latest_rows.get(("mesh_gate", "current_branch_mesh_fluent_preflight"), {}).get("status")
        == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS"
        and latest_rows.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "blocked_mrf_prop_wall_labels"
        and "prop_solid" in latest.get("nextAction", "")
    )
    latest_blocked_mrf_initializer_physics = (
        latest.get("status") == "CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS"
        and latest.get("currentSourceEvidenceFresh") is True
        and latest.get("shapeEvidencePass") is True
        and latest.get("gearcaseSeparatedForLoadAccounting") is True
        and latest.get("meshPreflightStatus") == "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS"
        and latest.get("readyForMesh") is True
        and latest.get("readyForFluentMrf") is True
        and latest.get("readyForSecondOrderMrf") is False
        and latest.get("mrfInitializerPhysicsStatus")
        == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
        and latest.get("mrfInitializerPhysicsBlocked") is True
        and (latest.get("mrfInitializerReverseFlow") or {}).get("maxPercent") > 50.0
        and latest.get("nextGate")
        in {
            "mrf_direction_boundary_diagnostic",
            "mrf_direction_boundary_diagnostic_after_selector_patch",
            "mrf_outlet_domain_diagnostic",
            "prop_wall_selection_area_audit",
            "zero_iteration_selector_patch_audit",
            "mrf_initializer_rerun_after_selector_patch",
        }
        and (
            "-AxialFlowDirection plus-x-to-minus-x" in latest.get("nextCommand", "")
            or "-Iterations 0" in latest.get("nextCommand", "")
            and "selector_patch_audit" in latest.get("nextCommand", "")
            or "-Iterations 100" in latest.get("nextCommand", "")
            and "init_selector_patch" in latest.get("nextCommand", "")
            or latest.get("nextCommand", "").endswith("CAESES44_CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_GATE_20260531.md")
            or latest.get("nextCommand", "").endswith("build-caeses44-current-branch-outlet-domain-diagnostic.py")
        )
        and latest_rows.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "blocked_mrf_initializer_physics"
        and latest_rows.get(("solver_gate", "mrf_initializer_physics"), {}).get("status")
        == "CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET"
        and (
            "physically impossible open-water coefficients" in latest.get("nextAction", "")
            or "zero-iteration selector-patch audit" in latest.get("nextAction", "")
            or "patched prop-wall selector" in latest.get("nextAction", "")
            or "wall selection is clean" in latest.get("nextAction", "")
        )
    )
    latest_blocked_hub_bore_topology = (
        latest.get("status") == "CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY"
        and latest.get("hubBoreRepairBlocked") is True
        and latest.get("rotatingWallTopologyStatus") == "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR"
        and latest.get("currentSourceEvidenceFresh") is False
        and latest.get("actualSourceTimestampNewerThanBlockedProbe") is False
        and latest.get("latestPostsaveTimestampMatchesCurrentFdb") is False
        and latest.get("readyForMesh") is False
        and latest.get("readyForFluentMrf") is False
        and latest.get("readyForSecondOrderMrf") is False
        and latest.get("nextGate") == "manual_caeses_hub_bore_repair"
        and "HUB_BORE_GUI_CHECKLIST" in latest.get("nextCommand", "")
        and str(latest.get("hubBoreRepairChecklist", "")).endswith("CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md")
        and str(latest.get("hubBoreRepairOperator", "")).endswith("CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json")
        and latest_rows.get(("topology_gate", "rotating_wall_hub_bore"), {}).get("status")
        == "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR"
        and latest_rows.get(("solver_gate", "mesh_fluent_doe_rso"), {}).get("status") == "blocked_hub_bore_topology"
        and "plugs the central hub bore" in latest.get("nextAction", "")
    )
    ok = (
        gate.get("status") == "CURRENT_BRANCH_STATUS_GATE_READY"
        and gate.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and gate.get("statusCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-status.ps1 -PassThru"
        and gate.get("allowedToLaunchGui") is False
        and gate.get("allowedToRunWorkbench") is False
        and gate.get("allowedToRunSolver") is False
        and gate.get("currentSourceEvidenceRequiredForReadyState") is True
        and gate.get("readyStateRequiresPostsaveProbeActuallyRan") is True
        and gate.get("readyStateRequiresPostsaveFdbNewerThanBlockedProbe") is True
        and gate.get("readyStateRequiresSmoothNoseRadiusProfile") is True
        and gate.get("readyStateRequiresIntendedProfileEnvelope") is True
        and gate.get("readyStateRequiresSeparatedGearcaseLoadAccounting") is True
        and row_map.get(("status_script", "current_branch_status"), {}).get("status") == "ready"
        and row_map.get(("status_script", "wait_for_save_evidence"), {}).get("status") == "included"
        and row_map.get(("status_script", "current_source_evidence_gate"), {}).get("status") == "included"
        and (
            (
                latest_blocked_hub_bore_topology
                and row_map.get(("next_gate", "manual_caeses_save"), {}).get("status") == "current"
            )
            or row_map.get(("next_gate", "manual_caeses_save"), {}).get("status") == "pass"
        )
        and row_map.get(("geometry_contract", "smooth_stationary_nose_cone"), {}).get("status") == "required_before_probe"
        and row_map.get(("geometry_contract", "required_object_and_wall"), {}).get("status") == "required_before_probe"
        and "|02_solid|gearcase_final; gearcase_wall"
        in row_map.get(("geometry_contract", "required_object_and_wall"), {}).get("evidence", "")
        and row_map.get(("geometry_contract", "center_bore_closure_probe"), {}).get("status") == "required_by_shape_gate"
        and row_map.get(("shape_evidence", "smooth_nose_radius_profile"), {}).get("status") == "required_for_ready_state"
        and row_map.get(("shape_evidence", "intended_profile_envelope"), {}).get("status") == "required_for_ready_state"
        and row_map.get(("domain_evidence", "separated_gearcase_load_accounting"), {}).get("status") == "required_for_act_ready_state"
        and gate.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and gate.get("requiredWallName") == "gearcase_wall"
        and gate.get("hubBoreProbeRadiusMm") == 25.7175
        and "covers the flat hub face and center bore" in gate.get("noseConeDecision", "")
        and "Required object path: `|02_solid|gearcase_final`." in text
        and "Required wall identity: `gearcase_wall`." in text
        and "Center-bore closure probe radius" in text
        and "Ready-state evidence also requires `smoothNoseRadiusProfile`, `radiusProfileMatchesIntendedEnvelope`" in text
        and row_map.get(("next_gate", "stationary_domain_gate"), {}).get("status")
        == ("after_shape_ready" if latest_blocked_hub_bore_topology else "pass")
        and row_map.get(("next_gate", "workbench_act_continuation"), {}).get("status")
        == ("after_domain_ready" if latest_blocked_hub_bore_topology else "pass")
        and row_map.get(("next_gate", "workbench_act_continuation"), {}).get("evidence")
        == "POSTSAVE_AUTOGATE_READY_FOR_ACT_CONTINUATION"
        and row_map.get(("guard", "solver_doe_rso"), {}).get("status") == "blocked"
        and (
            latest_waiting_for_manual_save
            or latest_ready_for_act
            or latest_ready_for_mesh
            or latest_ready_for_mrf
            or latest_blocked_mrf_prop_wall_labels
            or latest_blocked_mrf_initializer_physics
            or latest_blocked_hub_bore_topology
        )
        and latest.get("waitForSaveCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        and latest.get("directPostSaveCommand")
        == "C:\\AI_projects\\Ansys_CSE\\tools\\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru"
        and latest.get("hubBoreProbeRadiusMm") == 25.7175
        and latest.get("requiredObjectPath") == "|02_solid|gearcase_final"
        and latest.get("requiredWallName") == "gearcase_wall"
        and latest_rows.get(("geometry_contract", "smooth_stationary_nose_cone"), {}).get("status") == "required_before_probe"
        and latest_rows.get(("geometry_contract", "required_object_and_wall"), {}).get("status") == "required_before_probe"
        and "|02_solid|gearcase_final; gearcase_wall"
        in latest_rows.get(("geometry_contract", "required_object_and_wall"), {}).get("evidence", "")
        and latest_rows.get(("geometry_contract", "center_bore_closure_probe"), {}).get("status") == "required_by_shape_gate"
        and (
            (
                latest_blocked_hub_bore_topology
                and latest.get("readyForMesh") is False
                and latest.get("readyForFluentMrf") is False
                and latest.get("nextGate") == "manual_caeses_hub_bore_repair"
            )
            or (
                latest.get("readyForMesh") is True
                and latest.get("readyForFluentMrf") is False
            )
            or (
                latest.get("readyForFluentMrf") is True
                and latest.get("nextGate") == "fluent_mrf_initializer"
            )
            or (
                latest.get("readyForFluentMrf") is True
                and latest.get("nextGate") == "mrf_direction_boundary_diagnostic"
            )
            or (
                latest.get("readyForFluentMrf") is True
                and latest.get("nextGate") == "mrf_direction_boundary_diagnostic_after_selector_patch"
            )
            or (
                latest.get("readyForFluentMrf") is True
                and latest.get("nextGate") == "mrf_outlet_domain_diagnostic"
            )
            or (
                latest.get("readyForFluentMrf") is True
                and latest.get("nextGate") == "prop_wall_selection_area_audit"
            )
            or (
                latest.get("readyForFluentMrf") is True
                and latest.get("nextGate") == "zero_iteration_selector_patch_audit"
            )
            or (
                latest.get("readyForFluentMrf") is True
                and latest.get("nextGate") == "mrf_initializer_rerun_after_selector_patch"
            )
        )
        and latest.get("readyForSolverDoeRso") is False
        and "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE" in status_script
        and "CURRENT_BRANCH_STATUS_READY_FOR_ACT_CONTINUATION" in status_script
        and "CURRENT_BRANCH_STATUS_READY_FOR_MESH" in status_script
        and "CURRENT_BRANCH_STATUS_READY_FOR_FLUENT_MRF" in status_script
        and "CURRENT_BRANCH_STATUS_BLOCKED_MRF_PROP_WALL_LABELS" in status_script
        and "CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS" in status_script
        and "CURRENT_BRANCH_STATUS_READY_FOR_SECOND_ORDER_MRF" in status_script
        and "installedSatScopeProofPass" in status_script
        and "meshPreflightReadyForMesh" in status_script
        and "sourceChangedSinceBlockedProbe" in status_script
        and "currentSourceEvidenceFresh" in status_script
        and "latestPostsaveSourceMatchesCurrentBranch" in status_script
        and "latestPostsaveTimestampNewerThanBlockedProbe" in status_script
        and "Test-UtcTextNewerThan" in status_script
        and "caesesClosedForProbe" in status_script
        and "current_branch_wait_for_save_summary.json" in status_script
        and '$requiredObjectPath = "|02_solid|gearcase_final"' in status_script
        and '$requiredWallName = "gearcase_wall"' in status_script
        and "latestWaitForSaveStatus" in status_script
        and "postSaveProbeActuallyRan" in status_script
        and "smoothNoseRadiusProfile" in status_script
        and "radiusProfileMatchesIntendedEnvelope" in status_script
        and "gearcaseSeparatedForLoadAccounting" in status_script
        and "readyForSeparatedInstalledReporting" in status_script
        and "Find-LatestJson" in status_script
        and "Stop-Process" not in status_script
        and "never launches CAESES, Workbench, Fluent, or RSO" in text
        and "After installed ACT no-solve readback and DP replay pass" in text
        and row_map.get(("next_gate", "installed_act_no_solve_readback_dp_replay"), {}).get("status")
        == ("after_act_ready" if latest_blocked_hub_bore_topology else "pass")
        and row_map.get(("next_gate", "mesh_fluent_preflight"), {}).get("status")
        in {
            "ready_for_mesh",
            "ready_for_mrf_initializer",
            "blocked_mrf_prop_wall_labels",
            "blocked_hub_bore_topology",
        }
        and row_map.get(("next_gate", "fluent_meshing_installed_step"), {}).get("status")
        in {"current", "pass", "current_label_fix", "blocked_hub_bore_topology"}
        and row_map.get(("next_gate", "fluent_mrf_initializer"), {}).get("status")
        in {
            "after_mesh_quality_and_wall_labels",
            "current",
            "blocked_mrf_prop_wall_labels",
            "blocked_mrf_initializer_physics",
            "pass_ready_for_second_order",
            "blocked_hub_bore_topology",
        }
        and (
            row_map.get(("next_gate", "mrf_direction_boundary_diagnostic"), {}).get("status")
            in {"current", "blocked_until_initializer_physics_block"}
            or row_map.get(("next_gate", "mrf_direction_boundary_diagnostic_after_selector_patch"), {}).get("status")
            in {"current", "blocked_until_initializer_physics_block"}
            or row_map.get(("next_gate", "mrf_outlet_domain_diagnostic"), {}).get("status")
            in {"current", "blocked_until_initializer_physics_block", "blocked_hub_bore_topology"}
            or row_map.get(("next_gate", "prop_wall_selection_area_audit"), {}).get("status") == "current"
            or row_map.get(("next_gate", "zero_iteration_selector_patch_audit"), {}).get("status") == "current"
            or row_map.get(("next_gate", "mrf_initializer_rerun_after_selector_patch"), {}).get("status") == "current"
        )
        and gate.get("latestStatusAtBuild") in {
            "CURRENT_BRANCH_STATUS_READY_FOR_MESH",
            "CURRENT_BRANCH_STATUS_READY_FOR_FLUENT_MRF",
            "CURRENT_BRANCH_STATUS_BLOCKED_MRF_PROP_WALL_LABELS",
            "CURRENT_BRANCH_STATUS_BLOCKED_MRF_INITIALIZER_PHYSICS",
            "CURRENT_BRANCH_STATUS_BLOCKED_HUB_BORE_TOPOLOGY",
            "CURRENT_BRANCH_STATUS_READY_FOR_SECOND_ORDER_MRF",
        }
        and gate.get("installedSatScopeProofStatus") == "CURRENT_BRANCH_INSTALLED_SAT_SCOPE_PROOF_PASS_ACT_NOSOLVE_DP_REPLAY"
        and gate.get("meshPreflightStatus") in {
            "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_READY_FOR_MESH",
            "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_PASS",
            "CURRENT_BRANCH_MESH_FLUENT_PREFLIGHT_BLOCKED_MRF_PROP_WALL_LABELS",
        }
        and gate.get("statusCanRouteToFluentMeshing") == (False if latest_blocked_hub_bore_topology else True)
        and gate.get("statusCanRouteToFluentMrfAfterMeshPass")
        == (False if (latest_blocked_mrf_initializer_physics or latest_blocked_hub_bore_topology) else True)
        and gate.get("hubBoreTopologyBlocked") == latest_blocked_hub_bore_topology
        and gate.get("rotatingWallTopologyStatus")
        in {"missing", "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR", "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_PASS"}
        and (
            not latest_blocked_hub_bore_topology
            or (
                row_map.get(("next_gate", "manual_caeses_hub_bore_repair"), {}).get("status") == "current"
                and row_map.get(("topology_gate", "rotating_wall_hub_bore"), {}).get("status")
                == "CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_BLOCKED_HUB_BORE_REPAIR"
                and str(gate.get("hubBoreRepairChecklist", "")).endswith(
                    "CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md"
                )
                and str(gate.get("hubBoreRepairOperator", "")).endswith(
                    "CAESES44_CURRENT_BRANCH_HUB_BORE_REPAIR_OPERATOR_20260601.json"
                )
            )
        )
        and gate.get("meshPreflightBlockedMrfPropWallLabels") is False
        and gate.get("mrfPropWallSelectionNamed") == latest.get("mrfPropWallSelectionNamed")
        and (
            latest.get("mrfPropWallSelectionRepaired") is True
            or latest.get("mrfPropWallSelectionNamed") is True
        )
        and latest.get("mrfPropWallReportingClean") is True
        and "Current Branch Status Gate" in workflow
        and "newest `current_branch_wait_for_save_summary.json`" in workflow
        and "requires the latest post-save geometry artifact to match the current `.fdb`" in workflow
        and "Current Branch Smooth Nose And Load Accounting Status Guard" in workflow
        and "radiusProfileMatchesIntendedEnvelope" in workflow
        and "prop-only KT/KQ/eta and shaft torque stay scoped to rotating propeller surfaces" in workflow
        and "Current Branch Status Mesh Routing" in workflow
        and "Current Branch Prop Wall Label Routing" in workflow
        and "named prop_solid blade/hub wall surfaces" in workflow
        and "clean propeller blade/hub wall reporting" in text
        and "CAESES44_CURRENT_BRANCH_STATUS_GATE_20260531" in script
    )
    add_check(
        checks,
        "caeses44_current_branch_status_gate",
        ok,
        "Current-branch status gate routes the next safe command from latest local artifacts without launching CAESES, Workbench, Fluent, or RSO.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "latestJsonPath": str(latest_json_path),
            "scriptPath": str(script_path),
            "statusScriptPath": str(status_script_path),
            "status": gate.get("status"),
            "latestStatus": latest.get("status"),
        },
    )


def test_caeses44_current_branch_initial_success_matrix(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-current-branch-initial-success-matrix.py"
    md_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_INITIAL_SUCCESS_MATRIX_20260601.md"
    json_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_INITIAL_SUCCESS_MATRIX_20260601.json"
    csv_path = repo_root / "plans" / "CAESES44_CURRENT_BRANCH_INITIAL_SUCCESS_MATRIX_20260601.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    matrix = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {row.get("item"): row for row in rows}
    blockers = set(matrix.get("blockers") or [])
    expected_items = {
        "1_clean_native_caeses_fdb",
        "2_stationary_gearcase_no_bore_wall",
        "3_workbench_act_regeneration",
        "4_fluent_mesh_prepared_domain",
        "5_mrf_setup_audit",
        "6_converged_baseline_open_water",
        "7_doe_rso_blocked_until_validated",
    }
    ok = (
        matrix.get("status") == "CURRENT_BRANCH_INITIAL_SUCCESS_BLOCKED"
        and set(row_map) == expected_items
        and matrix.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and matrix.get("nextGate") == "manual_caeses_hub_bore_repair"
        and str(matrix.get("nextCommand", "")).endswith("CAESES44_CURRENT_BRANCH_HUB_BORE_GUI_CHECKLIST_20260601.md")
        and matrix.get("allInitialSuccessCriteriaPass") is False
        and matrix.get("regressionPass") is True
        and "1_clean_native_caeses_fdb" in blockers
        and "2_stationary_gearcase_no_bore_wall" in blockers
        and "4_fluent_mesh_prepared_domain" in blockers
        and "5_mrf_setup_audit" in blockers
        and "6_converged_baseline_open_water" in blockers
        and row_map.get("1_clean_native_caeses_fdb", {}).get("status") == "blocked"
        and row_map.get("2_stationary_gearcase_no_bore_wall", {}).get("status") == "blocked"
        and row_map.get("3_workbench_act_regeneration", {}).get("status") == "blocked"
        and row_map.get("4_fluent_mesh_prepared_domain", {}).get("status") == "blocked"
        and row_map.get("5_mrf_setup_audit", {}).get("status") == "blocked"
        and row_map.get("6_converged_baseline_open_water", {}).get("status") == "blocked"
        and row_map.get("7_doe_rso_blocked_until_validated", {}).get("status") == "pass"
        and "hubBoreRepairBlocked=True" in row_map.get("1_clean_native_caeses_fdb", {}).get("evidence", "")
        and "largeUnclassifiedRotatingWalls=1" in row_map.get("2_stationary_gearcase_no_bore_wall", {}).get("evidence", "")
        and "actNoSolveReadbackP1P13=True" in row_map.get("3_workbench_act_regeneration", {}).get("evidence", "")
        and "cpuRule=min(12, max(1, floor(element_count / 60000)))" in row_map.get("4_fluent_mesh_prepared_domain", {}).get("evidence", "")
        and "outboard_15x23_29mph_1520rpm" in row_map.get("5_mrf_setup_audit", {}).get("evidence", "")
        and "readyForSolverDoeRso=False" in row_map.get("7_doe_rso_blocked_until_validated", {}).get("evidence", "")
        and "Current Branch Initial Success Matrix" in text
        and "DOE/RSO optimization remains blocked" in text
        and "native CAESES geometry and wall identity" in text
        and "SUCCESS_ITEMS" in script
        and "CURRENT_BRANCH_INITIAL_SUCCESS_BLOCKED" in script
        and "Current Branch Initial Success Matrix" in workflow
    )
    add_check(
        checks,
        "caeses44_current_branch_initial_success_matrix",
        ok,
        "Initial-success matrix maps the revised seven-part objective to current evidence, blockers, and next action.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": matrix.get("status"),
            "blockers": matrix.get("blockers"),
        },
    )


def test_caeses44_tip015_goal_current_state_report(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-goal-current-state-report.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_GOAL_CURRENT_STATE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_GOAL_CURRENT_STATE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_GOAL_CURRENT_STATE_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    report = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {(row.get("rowType"), row.get("name")): row for row in rows}
    manual = report.get("requiredManualEdit") or {}
    current_params = manual.get("currentPropellerParameters") or {}
    ok = (
        report.get("status") == "GOAL_CURRENT_STATE_CURRENT_BRANCH_WAITING_FOR_GEARCASE_FINAL"
        and report.get("sourceProject")
        == "C:\\ansys_projects\\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\\propeller.fdb"
        and report.get("staleBaseProject") == "C:\\caeses\\propeller.fdb"
        and "Do not open C:\\caeses\\propeller.fdb" in report.get("stalePathWarning", "")
        and report.get("sourceProjectLastWriteUtcAtBlockedProbe") == "2026-05-30T06:52:00.1368947Z"
        and report.get("sourceProjectLastWriteUtcLatestPreflight") == "2026-05-30T06:52:00.1368947Z"
        and report.get("sourceChangedSinceBlockedProbe") is False
        and report.get("latestPostsaveSourceMatchesCurrentBranch") is True
        and report.get("latestPostsaveTimestampNewerThanBlockedProbe") is False
        and report.get("postSaveProbeActuallyRan") is False
        and report.get("currentSourceEvidenceFresh") is False
        and report.get("shapeEvidencePass") is False
        and report.get("shapeSmoothNoseRadiusProfile") is False
        and report.get("gearcaseSeparatedForLoadAccounting") is False
        and report.get("caesesProcessCount") == 0
        and report.get("pidExists") is False
        and report.get("latestGeometryStatus") == "POSTSAVE_AUTOGATE_WAITING_FOR_MANUAL_CAESES_SAVE"
        and report.get("latestHandoffStatus") == "GEARCASE_HANDOFF_SKIPPED_UNCHANGED_FDB_SINCE_BLOCKED_PROBE"
        and report.get("nextGate") == "manual_caeses_save"
        and report.get("actNoSolveDpTablePass") is True
        and report.get("regressionPass") is True
        and report.get("readyForMesh") is False
        and report.get("readyForDoeRso") is False
        and report.get("currentBranchStatus", "").endswith("CAESES44_CURRENT_BRANCH_STATUS_LATEST.json")
        and report.get("currentOperator", "").endswith("CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json")
        and report.get("currentPipeline", "").endswith("CAESES44_CURRENT_BRANCH_POSTGEARCASE_PIPELINE_20260531.json")
        and report.get("noseconeGeometrySpec", "").endswith("CAESES44_CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_20260531.json")
        and report.get("firstCfdOperatorCard", "").endswith("CAESES44_CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_20260531.json")
        and report.get("noseconeGeometrySpecStatus") == "CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE"
        and report.get("firstCfdOperatorCardStatus") == "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_READY_BLOCKED_BY_GEOMETRY_AND_ACT"
        and report.get("modelFidelityClass") == "axisymmetric_outboard_nose_cap"
        and abs(as_float((report.get("noseconeTargets") or {}).get("noseLengthMm")) - 142.875) < 1.0e-9
        and abs(as_float((report.get("noseconeTargets") or {}).get("maxProfileReverseGrowthMm")) - 6.858) < 1.0e-9
        and abs(as_float((report.get("noseconeTargets") or {}).get("maxProfileAdjacentDropMm")) - 40.005) < 1.0e-9
        and (report.get("firstCfdOperatingPoint") or {}).get("name") == "outboard_15x23_29mph_1520rpm"
        and (report.get("firstCfdCpuRule") or {}).get("exampleCoreCount") == 10
        and manual.get("preferredObjectPath") == "|02_solid|gearcase_final"
        and manual.get("requiredWallIdentity") == "gearcase_wall"
        and "|02_solid|hub" in set(manual.get("rejectedObjectPaths") or [])
        and "|02_solid|final" in set(manual.get("rejectedObjectPaths") or [])
        and manual.get("currentBranchOperatorPath", "").endswith("CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.json")
        and manual.get("createFunctionSource", "").endswith("caeses44-gearcase-final-feature-create-function.fsc")
        and "Keep the existing hub as propeller geometry" in manual.get("noseConeDecision", "")
        and current_params.get("TIP_PARAMETER") == "0.15"
        and current_params.get("PITCH_DELTA") == "0.47855286751601"
        and "invoke-caeses44-current-branch-wait-for-save.ps1 -PollIntervalSec 10 -MaxChecks 90 -PassThru"
        in report.get("nextCommand", "")
        and "invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -RunDomainGate -PassThru" in report.get("nextDomainCommand", "")
        and row_map.get(("evidence", "current_branch_status"), {}).get("status") == "CURRENT_BRANCH_STATUS_WAITING_FOR_MANUAL_GEARCASE_SAVE"
        and row_map.get(("source", "current_branch_fdb"), {}).get("status") == "waiting_for_saved_gearcase_final"
        and row_map.get(("source_warning", "C:\\caeses\\propeller.fdb"), {}).get("status") == "do_not_open_for_this_branch"
        and row_map.get(("manual_edit", "|02_solid|gearcase_final"), {}).get("status") == "required_not_proven"
        and row_map.get(("preflight", "current_source_evidence"), {}).get("status") == "not_fresh_current_source"
        and row_map.get(("manual_edit", "gearcase_wall"), {}).get("status") == "required_wall_identity"
        and row_map.get(("geometry_spec", "smooth_outboard_nose_cone"), {}).get("status")
        == "CURRENT_BRANCH_NOSECONE_GEOMETRY_SPEC_READY_WAITING_FOR_MANUAL_SAVE"
        and row_map.get(("shape_proof", "smooth_nose_radius_profile"), {}).get("status") == "blocked_until_shape_gate_pass"
        and row_map.get(("domain_proof", "separated_gearcase_load_accounting"), {}).get("status") == "blocked_until_domain_gate_pass"
        and row_map.get(("gate", "act_no_solve_dp_table"), {}).get("status") == "pass"
        and row_map.get(("gate", "solver_doe_rso"), {}).get("status") == "blocked"
        and row_map.get(("first_cfd", "first_installed_mrf_operator_card"), {}).get("status")
        == "CURRENT_BRANCH_FIRST_CFD_OPERATOR_CARD_READY_BLOCKED_BY_GEOMETRY_AND_ACT"
        and "GOAL_CURRENT_STATE_CURRENT_BRANCH_WAITING_FOR_GEARCASE_FINAL" in script
        and "CURRENT_BRANCH_STATUS" in script
        and "NOSECONE_SPEC" in script
        and "FIRST_CFD_OPERATOR" in script
        and "staleBaseProject" in script
        and "CAESES44_USER_TIP015_GOAL_CURRENT_STATE_20260530" in script
        and "Current Source State" in text
        and "Nose-Cone Geometry Spec" in text
        and "First CFD Operator Card" in text
        and "Max radius-profile reverse growth" in text
        and "Max adjacent radius-profile drop" in text
        and "axisymmetric_outboard_nose_cap" in text
        and "outboard_15x23_29mph_1520rpm" in text
        and "Source changed since blocked probe: `False`" in text
        and "Current-source evidence fresh: `False`" in text
        and "Smooth nose radius profile: `False`" in text
        and "Gearcase separated for load accounting: `False`" in text
        and "Do not open for this branch: `C:\\caeses\\propeller.fdb`" in text
        and "`TIP_PARAMETER` | `0.15`" in text
        and "Goal Current State Current Branch Refresh" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_goal_current_state_report",
        ok,
        "Goal current-state report consolidates the unchanged CAESES source, required gearcase_final edit, no-solve ACT pass, and DOE blocker.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": report.get("status"),
        },
    )


def test_caeses44_tip015_act_nosolve_dp_table(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-act-nosolve-dp-table.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    table = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {row.get("designPoint"): row for row in rows}
    wb_map = {item.get("workbenchParameter"): item for item in table.get("workbenchParameterMap", [])}
    guard = table.get("executionGuard") or {}
    ok = (
        table.get("status") == "ACT_NOSOLVE_DP_TABLE_READY_READBACK_REQUIRED"
        and table.get("rowCount") == 13
        and len(rows) == 13
        and table.get("solverExecution") == "none"
        and table.get("readyForWorkbenchRun") is False
        and table.get("readyAfterReadbackPasses") is True
        and guard.get("mustNotSolve") is True
        and guard.get("mustCopyWorkbenchProjectBeforeRun") is True
        and guard.get("mustConfirmWorkbenchReadbackMatchesManifest") is True
        and guard.get("abortIfTipParameterReadbackIsLegacy005") is True
        and wb_map.get("P4", {}).get("name") == "TIP_PARAMETER"
        and abs(as_float(wb_map.get("P4", {}).get("baseline")) - 0.15) < 1.0e-12
        and row_map.get("DP000_baseline", {}).get("solverExecution") == "none"
        and row_map.get("DP001_pitch_delta_low", {}).get("P7_PITCH_DELTA") == "0.45855"
        and row_map.get("DP002_pitch_delta_high", {}).get("P7_PITCH_DELTA") == "0.49855"
        and row_map.get("DP005_camber_value_low", {}).get("P5_CAMBER_VALUE") == "0.02"
        and row_map.get("DP010_rake_tip_high", {}).get("P9_RAKE_TIP") == "0.22"
        and row_map.get("DP011_tip_smoothing_low", {}).get("P10_TIP_SMOOTHING") == "0.1"
        and row_map.get("DP012_final_restore", {}).get("P4_TIP_PARAMETER") == "0.15"
        and "It must not update Fluent, mesh, DesignXplorer, optiSLang, or RSO." in text
        and "Abort and refresh the ACT bridge if `P4 TIP_PARAMETER` reads `0.05`" in text
        and "ACT_NOSOLVE_DP_TABLE_READY_READBACK_REQUIRED" in script
        and "TIP0.15 ACT No-Solve Design-Point Table" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_act_nosolve_dp_table",
        ok,
        "No-solve Workbench design-point table is ready as a guarded ACT regeneration proof, with solver/RSO disabled.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": table.get("status"),
            "rowCount": table.get("rowCount"),
            "guard": guard,
        },
    )


def test_caeses44_tip015_act_nosolve_readback_gate(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-act-nosolve-readback-gate.py"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_GATE_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_GATE_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_GATE_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    gate = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {row.get("workbenchParameter"): row for row in rows}
    artifacts = {item.get("artifact"): item for item in gate.get("requiredArtifacts", [])}
    guard = gate.get("executionGuard") or {}
    ok = (
        gate.get("status") == "ACT_NOSOLVE_READBACK_GATE_READY_NOT_RUN"
        and gate.get("solverExecution") == "none"
        and gate.get("readyForSolverDoeRso") is False
        and gate.get("readyForDesignPointTable") is False
        and gate.get("readyAfterReadbackPasses") is True
        and gate.get("passStatus") == "ACT_NOSOLVE_READBACK_PASS"
        and gate.get("failStatus") == "ACT_NOSOLVE_READBACK_FAIL_REFRESH_ACT_BRIDGE"
        and len(rows) == 10
        and row_map.get("P4", {}).get("name") == "TIP_PARAMETER"
        and row_map.get("P4", {}).get("expectedExpression") == "0.15"
        and row_map.get("P10", {}).get("name") == "TIP_SMOOTHING"
        and row_map.get("P10", {}).get("expectedExpression") == "0.15"
        and guard.get("mustCopyWorkbenchProjectBeforeRun") is True
        and guard.get("mustNotUpdateMeshOrFluent") is True
        and guard.get("mustNotRunDesignXplorerOptislangOrRso") is True
        and guard.get("mustNotModifySourceFdb") is True
        and guard.get("abortIfTipParameterReadbackIsLegacy005") is True
        and guard.get("abortIfSatDoesNotRegenerate") is True
        and "baseline_propeller_final.sat" in artifacts
        and "baseline_input.fsc" in artifacts
        and "readback_summary.json" in artifacts
        and "Abort if `P4 TIP_PARAMETER` reads `0.05`" in text
        and "separate stationary gearcase_wall export" in text
        and "ACT_NOSOLVE_READBACK_GATE_READY_NOT_RUN" in script
        and "TIP0.15 ACT No-Solve Readback Gate" in workflow
    )
    add_check(
        checks,
        "caeses44_tip015_act_nosolve_readback_gate",
        ok,
        "No-solve ACT readback gate defines the copied-project parameter inventory, SAT regeneration, and no-solver guard before design-point execution.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "status": gate.get("status"),
            "rowCount": len(rows),
            "guard": guard,
        },
    )


def test_caeses44_tip015_act_nosolve_readback_run(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-act-nosolve-readback-run-report.py"
    runner_path = repo_root / "tools" / "invoke-caeses44-act-nosolve-readback.ps1"
    prep_path = repo_root / "tools" / "invoke-caeses44-workbench-native-act-bridge-prep.ps1"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    runner = runner_path.read_text(encoding="utf-8")
    prep = prep_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    report = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {row.get("step"): row for row in rows}
    checks_map = report.get("checks") or {}
    ok = (
        report.get("status") == "ACT_NOSOLVE_READBACK_PASS_REFRESHED_BRIDGE"
        and report.get("solverExecution") == "none"
        and report.get("meshExecution") == "none"
        and report.get("designXplorerExecution") == "none"
        and report.get("rsoExecution") == "none"
        and report.get("readbackParameterCount") == 10
        and checks_map.get("staleReadbackDetected") is True
        and checks_map.get("staleP4Was005") is True
        and checks_map.get("refreshedReadbackPassed") is True
        and checks_map.get("allPassRowsMatchExpected") is True
        and checks_map.get("passP4Is015") is True
        and checks_map.get("passP10Is015") is True
        and checks_map.get("baselineSatRegenerated") is True
        and checks_map.get("baselineInputHasTip015") is True
        and checks_map.get("prepScriptSetsExpressionsBeforeSecondUpdate") is True
        and row_map.get("current_bridge_readback", {}).get("status") == "ACT_NOSOLVE_READBACK_FAIL_REFRESH_ACT_BRIDGE"
        and row_map.get("refreshed_bridge_readback", {}).get("status") == "ACT_NOSOLVE_READBACK_PASS"
        and "parameter_expression_set={0},{1},{2},{3}" in prep
        and "ACT_NOSOLVE_READBACK_PASS" in runner
        and "P4 TIP_PARAMETER` still read `0.05`" in text
        and "ACT No-Solve Readback Run" in workflow
        and "CAESES44_USER_TIP015_ACT_NOSOLVE_READBACK_RUN_20260530" in script
    )
    add_check(
        checks,
        "caeses44_tip015_act_nosolve_readback_run",
        ok,
        "No-solve ACT readback was run, stale P4 was rejected, the bridge refresh was corrected, and the refreshed bridge passed P1-P10 readback.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "runnerPath": str(runner_path),
            "prepPath": str(prep_path),
            "status": report.get("status"),
            "validatedWorkbenchBridge": report.get("validatedWorkbenchBridge"),
            "validatedReadbackProject": report.get("validatedReadbackProject"),
        },
    )


def test_caeses44_tip015_act_nosolve_dp_table_run(repo_root, checks):
    script_path = repo_root / "tools" / "build-caeses44-act-nosolve-dp-table-run-report.py"
    runner_path = repo_root / "tools" / "invoke-caeses44-act-nosolve-dp-table.ps1"
    md_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530.md"
    json_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530.json"
    csv_path = repo_root / "plans" / "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530.csv"
    workflow_path = repo_root / "plans" / "OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md"
    script = script_path.read_text(encoding="utf-8")
    runner = runner_path.read_text(encoding="utf-8")
    text = md_path.read_text(encoding="ascii")
    workflow = workflow_path.read_text(encoding="ascii")
    report = load_json(json_path)
    rows = load_csv(csv_path)
    row_map = {row.get("designPoint"): row for row in rows}
    checks_map = report.get("checks") or {}
    ok = (
        report.get("status") == "ACT_NOSOLVE_DP_TABLE_PASS"
        and report.get("caseCount") == 13
        and len(rows) == 13
        and report.get("solverExecution") == "none"
        and report.get("meshExecution") == "none"
        and report.get("designXplorerExecution") == "none"
        and report.get("rsoExecution") == "none"
        and checks_map.get("summaryPass") is True
        and checks_map.get("caseCount13") is True
        and checks_map.get("allCasesExist") is True
        and checks_map.get("preflightNoCaesesProcess") is True
        and checks_map.get("inventoryAllMatched") is True
        and checks_map.get("p4TipParameter015") is True
        and checks_map.get("p10TipSmoothing015") is True
        and checks_map.get("dp001PitchLow") is True
        and checks_map.get("dp010RakeHigh") is True
        and checks_map.get("dp011TipSmoothingLow") is True
        and checks_map.get("finalRestoreValues") is True
        and checks_map.get("finalRestoreBytesMatchBaseline") is True
        and row_map.get("DP001_pitch_delta_low", {}).get("pitchDelta") == "0.45855"
        and row_map.get("DP010_rake_tip_high", {}).get("rakeTip") == "0.22"
        and row_map.get("DP011_tip_smoothing_low", {}).get("tipSmoothing") == "0.1"
        and row_map.get("DP012_final_restore", {}).get("tipParameter") == "0.15"
        and "max_expected_parameter_index" in runner
        and "expectedRowCount" in runner
        and "for index in range(1, 11)" not in runner
        and "ACT_NOSOLVE_DP_TABLE_PASS" in runner
        and "Every row regenerated a SAT" in text
        and "ACT No-Solve DP Table Run" in workflow
        and "CAESES44_USER_TIP015_ACT_NOSOLVE_DP_TABLE_RUN_20260530" in script
    )
    add_check(
        checks,
        "caeses44_tip015_act_nosolve_dp_table_run",
        ok,
        "No-solve ACT design-point table regenerated 13 Workbench/CAESES SAT variants and restored baseline without solver execution.",
        {
            "mdPath": str(md_path),
            "jsonPath": str(json_path),
            "csvPath": str(csv_path),
            "scriptPath": str(script_path),
            "runnerPath": str(runner_path),
            "status": report.get("status"),
            "validatedWorkbenchBridge": report.get("validatedWorkbenchBridge"),
            "validatedWorkbenchTableProject": report.get("validatedWorkbenchTableProject"),
        },
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument(
        "--output",
        default="plans/OPENPROP_REGRESSION_latest.json",
        help="Path relative to repo root unless absolute.",
    )
    args = parser.parse_args()

    sys.dont_write_bytecode = True
    repo_root = Path(args.repo_root).resolve()
    output = Path(args.output)
    if not output.is_absolute():
        output = repo_root / output

    checks = []
    for fn in (
        test_boundary_selection,
        test_mesh_audit,
        test_mrf_comparison,
        test_model_setup_sensitivity,
        test_rootoverlap_coefficient_audit,
        test_section_loading_audit,
        test_export_geometry_audit,
        test_rootoverlap_domain_delta_audit,
        test_fluid_setup_physics_audit,
        test_rootoverlap_setup_probe_restart,
        test_frame_perturbation_audit,
        test_blade_section_pressure_velocity_audit,
        test_side_resolved_pressure_audit,
        test_velocity_triangle_audit,
        test_passage_field_audit,
        test_passage_perturbation_comparison,
        test_omega90_passage_perturbation_comparison,
        test_blockage_proximity_audit,
        test_internal_passage_plane_audit,
        test_wall_lobe_nearwall_audit,
        test_wall_lobe_bl_comparison,
        test_wall_lobe_geometry_normal_audit,
        test_pressure_model_variant_audit,
        test_presto_continuation_audit,
        test_rotating_region_ab_audit,
        test_wake_domain_ab_audit,
        test_sliding_mesh_feasibility_audit,
        test_sliding_mesh_startup_audit,
        test_sliding_mesh_extension_audit,
        test_sliding_mesh_120deg_audit,
        test_sliding_mesh_period2_audit,
        test_sliding_mesh_period3_audit,
        test_sliding_mesh_period_trend,
        test_sliding_mesh_setup_review,
        test_sliding_mesh_phase_locked_audit,
        test_sliding_mesh_hiiter10_sensitivity,
        test_sliding_mesh_timestep_sensitivity,
        test_sliding_mesh_oscillation_review,
        test_openprop_interface_overlap_audit,
        test_openprop_full360_mesh_gate_audit,
        test_openprop_full360_mrf_smoke_audit,
        test_openprop_full360_setup_label_audit,
        test_openprop_full360_label_preserving_mesh_gate_audit,
        test_openprop_native_named_selection_audit,
        test_openprop_workbench_mesh_transfer_audit,
        test_script_contracts,
        test_connected_side_split_domain,
        test_connected_side_split_pyfluent_volume,
        test_connected_side_split_boundary_layer,
        test_sector_periodic_domain,
        test_sector_periodic_boundary_layer_mesh,
        test_sector_periodic_mrf_smoke,
        test_sector_periodic_mrf_restart_monitor,
        test_sector_pressure_scaling_audit,
        test_sector_wall_isolation_probe,
        test_sector_solid_label_domain,
        test_sector_solid_label_boundary_layer_mesh,
        test_sector_solid_label_mrf_smoke,
        test_sector_solid_label_wall_isolation_probe,
        test_sector_solid_label_mrf_restart_monitor,
        test_sector_solid_label_restart_wall_isolation_probe,
        test_sector_solid_label_dense_monitor,
        test_sector_solid_label_dense_wall_isolation_probe,
        test_sector_solid_label_transient_mrf_probe,
        test_sector_nonconformal_cad_repair_diagnostics,
        test_connected_side_split_mrf_smoke,
        test_connected_side_split_mrf_restart_monitor,
        test_caeses44_tip015_blade_full_prop_acceptance_gate,
        test_caeses44_tip015_hub_face_pressure_audit,
        test_caeses44_tip015_hub_face_exclusion_gate,
        test_caeses44_tip015_outboard_gearcase_nosecone_branch,
        test_caeses44_tip015_smooth_nosecone_recipe,
        test_caeses44_tip015_smooth_nosecone_gui_runbook,
        test_caeses44_tip015_gearcase_final_gui_exposure_checklist,
        test_caeses44_tip015_smooth_nosecone_postsave_gate,
        test_caeses44_tip015_smooth_nosecone_preflight_run,
        test_caeses44_tip015_gearcase_handoff_runner,
        test_caeses44_tip015_gearcase_handoff_runner_preflight_run,
        test_caeses44_tip015_smooth_nosecone_postsave_gate_run,
        test_caeses44_tip015_act_scope_export_contract,
        test_caeses44_tip015_act_bridge_readiness_gate,
        test_caeses44_tip015_gearcase_domain_pipeline_contract,
        test_caeses44_tip015_gearcase_export_run_checklist,
        test_caeses44_tip015_gearcase_object_path_probe,
        test_caeses44_tip015_gearcase_object_path_probe_run,
        test_caeses44_tip015_gearcase_shape_acceptance_gate,
        test_caeses44_tip015_native_nosecone_brep_feature_route,
        test_caeses44_tip015_native_gearcase_feature_scaffold,
        test_caeses44_tip015_gearcase_operator_steps,
        test_caeses44_tip015_installed_gearcase_mrf_reporting_gate,
        test_caeses44_tip015_installed_gearcase_readiness_matrix,
        test_caeses44_tip015_installed_doe_parameter_manifest,
        test_caeses44_tip015_gearcase_preedit_package,
        test_caeses44_tip015_gearcase_preedit_application_aid,
        test_caeses44_current_branch_manual_operator_card,
        test_caeses44_current_branch_nosecone_gui_runbook,
        test_caeses44_current_branch_gearcase_exposure_checklist,
        test_caeses44_current_branch_authoritative_index,
        test_caeses44_current_branch_nosecone_native_feature_card,
        test_caeses44_current_branch_doe_rso_manifest,
        test_caeses44_current_branch_output_objective_contract,
        test_caeses44_current_branch_output_extraction_gate,
        test_caeses44_current_branch_workbench_output_converter,
        test_caeses44_current_branch_workbench_output_converter_gate,
        test_caeses44_tip015_gearcase_postsave_autogate,
        test_caeses44_tip015_gearcase_first_cfd_run_contract,
        test_caeses44_current_branch_gearcase_operator,
        test_caeses44_current_branch_act_refresh_gate,
        test_caeses44_current_branch_act_fallback_decision_gate,
        test_caeses44_current_branch_postgearcase_pipeline,
        test_caeses44_current_branch_postgearcase_act_continuation,
        test_caeses44_current_branch_installed_sat_scope_proof,
        test_caeses44_current_branch_postgearcase_act_nosolve_dp_table,
        test_caeses44_current_branch_act_nosolve_operator_card,
        test_caeses44_current_branch_nosecone_geometry_spec,
        test_caeses44_current_branch_headless_nosecone_feasibility,
        test_caeses44_current_branch_copy_first_fdf_loader_contract,
        test_caeses44_current_branch_fdf_load_probe,
        test_caeses44_current_branch_first_cfd_operator_card,
        test_caeses44_current_branch_status_gate,
        test_caeses44_current_branch_initial_success_matrix,
        test_caeses44_tip015_goal_current_state_report,
        test_caeses44_tip015_act_nosolve_dp_table,
        test_caeses44_tip015_act_nosolve_readback_gate,
        test_caeses44_tip015_act_nosolve_readback_run,
        test_caeses44_tip015_act_nosolve_dp_table_run,
        test_caeses44_current_branch_mesh_fluent_preflight_gate,
        test_side_named_pyfluent_evidence,
    ):
        try:
            fn(repo_root, checks)
        except Exception as exc:
            add_check(
                checks,
                fn.__name__,
                False,
                str(exc),
                {"exceptionType": type(exc).__name__},
            )

    failed = [check for check in checks if check["status"] == "fail"]
    result = {
        "status": "pass" if not failed else "fail",
        "checkCount": len(checks),
        "failedCount": len(failed),
        "summary": "OpenProp regression checks passed."
        if not failed
        else "OpenProp regression checks failed: "
        + ", ".join(check["name"] for check in failed),
        "checks": checks,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2), encoding="ascii")
    print(json.dumps(result, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
