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
        and "prop-solid-or-rotating-wall" in step_runner
        and "prop-solid-or-rotating-wall" in step_wrapper
        and "selectionEvidence" in mrf_runner
        and "rotatingInterfaceArea" in mrf_runner
        and "interior_shadow_pair" in mrf_runner
        and "interior_restart" in mrf_runner
        and "prop_solid_named_walls" in mrf_runner
        and "rotatingDomainWallCandidates" in mrf_runner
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
