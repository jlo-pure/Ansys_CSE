import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

TIMESTEP_REPORT = "plans/OPENPROP_OP0057_SLIDING_MESH_TIMESTEP_SENSITIVITY_20260526.json"
SETUP_REVIEW = "plans/OPENPROP_OP0057_SLIDING_MESH_SETUP_REVIEW_20260525.json"
LATEST_RUN = (
    "pyfluent_mrf_runs/"
    "openprop_sliding_mesh_second_order_op0057_from1440deg_dt00049609375_n320_20260526_1614/"
    "openprop_sliding_mesh_feasibility_summary.json"
)


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def pct_delta(value, baseline):
    value = as_float(value)
    baseline = as_float(baseline)
    if value is None or baseline in (None, 0.0):
        return None
    return (value / baseline - 1.0) * 100.0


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


def by_case(rows):
    return {row.get("case"): row for row in rows}


def latest_sample(summary):
    samples = summary.get("monitorSamples") or []
    return samples[-1] if samples else {}


def interface_metrics(summary):
    interfaces = ((summary.get("meshInterfacesAfterConversion") or {}).get("interface") or {})
    rotor = {name: state for name, state in interfaces.items() if name.startswith("rotor_interface")}
    sector = {name: state for name, state in interfaces.items() if name.startswith("sector_periodic")}
    nonmatching = {name: state for name, state in rotor.items() if state.get("matching") is False}
    boundary_map = summary.get("boundaryZoneMap") or {}
    pairs = boundary_map.get("rotorStatorInterfacePairs") or []
    max_pair_area_delta = max([as_float(pair.get("areaDelta"), 0.0) for pair in pairs] or [0.0])
    max_pair_centroid_distance_m = max([as_float(pair.get("centroidDistance"), 0.0) for pair in pairs] or [0.0])
    return {
        "rotorStatorInterfaceCount": len(rotor),
        "nonMatchingRotorStatorInterfaceCount": len(nonmatching),
        "sectorPeriodicInterfaceCount": len(sector),
        "matchingSectorPeriodicInterfaceCount": len(
            [name for name, state in sector.items() if state.get("matching") is True]
        ),
        "nonMatchingRotorStatorInterfaces": sorted(nonmatching),
        "rotorStatorPairs": pairs,
        "maxRotorStatorPairAreaDelta": max_pair_area_delta,
        "maxRotorStatorPairCentroidDistanceM": max_pair_centroid_distance_m,
        "interfaceSelectionMode": (summary.get("slidingMeshStatus") or {}).get("interfaceSelectionMode"),
        "rotorStatorInterfacePairCount": (summary.get("slidingMeshStatus") or {}).get(
            "rotorStatorInterfacePairCount"
        ),
    }


def setup_review_row(rows, check):
    for row in rows:
        if row.get("check") == check:
            return row
    return {}


def main():
    timestep = load_json(TIMESTEP_REPORT)
    setup_review = load_json(SETUP_REVIEW)
    latest = load_json(LATEST_RUN)
    timestep_rows = timestep.get("rows") or []
    setup_rows = setup_review.get("rows") or []
    cases = by_case(timestep_rows)

    second_order_1200 = cases["hiiter10_1200deg_half_dt_second_order"]
    second_order_1320 = cases["hiiter10_1320deg_half_dt_second_order"]
    second_order_1440 = cases["hiiter10_1440deg_half_dt_second_order"]
    second_order_1560 = cases["hiiter10_1560deg_half_dt_second_order"]
    second_order_rows = [
        second_order_1200,
        second_order_1320,
        second_order_1440,
        second_order_1560,
    ]
    latest_endpoint = latest_sample(latest)
    interface = interface_metrics(latest)
    setup_interface = setup_review_row(setup_rows, "rotor_stator_nonconformal_overlap")
    setup_phase = setup_review_row(setup_rows, "phase_locked_period_sampling")
    setup_domain = setup_review_row(setup_rows, "geometry_domain")

    endpoint_kq_values = [as_float(row.get("endpointAbsKQ")) for row in second_order_rows]
    mean_kq_values = [as_float(row.get("periodMeanAbsKQ")) for row in second_order_rows]
    wall_lobe_values = [as_float(row.get("wallLobeVsOpenProp50To90")) for row in second_order_rows]
    mass_imbalance_values = [as_float(row.get("endpointMassFlowImbalancePct")) for row in second_order_rows]
    endpoint_range_pct = (max(endpoint_kq_values) / min(endpoint_kq_values) - 1.0) * 100.0
    mean_range_pct = (max(mean_kq_values) / min(mean_kq_values) - 1.0) * 100.0
    wall_lobe_range_pct = (max(wall_lobe_values) / min(wall_lobe_values) - 1.0) * 100.0
    max_mass_imbalance_pct = max(mass_imbalance_values)

    rows = [
        {
            "check": "industry_standard_gate",
            "status": "fail",
            "finding": (
                "The latest same-numerics periods do not provide a repeatable time-periodic baseline, "
                "so the case should not feed DesignXplorer, RSO, or prop ranking yet."
            ),
            "evidence": compact_json(
                {
                    "secondOrder1200EndpointAbsKQ": second_order_1200.get("endpointAbsKQ"),
                    "secondOrder1560EndpointAbsKQDeltaPctVs1200": pct_delta(
                        second_order_1560.get("endpointAbsKQ"), second_order_1200.get("endpointAbsKQ")
                    ),
                    "secondOrder1560PeriodMeanAbsKQDeltaPctVs1200": pct_delta(
                        second_order_1560.get("periodMeanAbsKQ"), second_order_1200.get("periodMeanAbsKQ")
                    ),
                    "secondOrder1560WallLobeDeltaPctVs1200": pct_delta(
                        second_order_1560.get("wallLobeVsOpenProp50To90"),
                        second_order_1200.get("wallLobeVsOpenProp50To90"),
                    ),
                    "wallLobeGate": 1.25,
                    "secondOrder1560WallLobe": second_order_1560.get("wallLobeVsOpenProp50To90"),
                }
            ),
            "nextAction": "Keep DOE/RSO blocked until two adjacent same-numerics 120-degree periods repeat by coefficient and wall-loading gates.",
        },
        {
            "check": "phase_sampling",
            "status": "pass",
            "finding": (
                "The original phase-lock error has been corrected; the remaining oscillation is not explained by "
                "the old 0.001 s, 160-step phase drift."
            ),
            "evidence": compact_json(
                {
                    "oldSetupReviewPhaseStatus": setup_phase.get("status"),
                    "endpointRotationsDeg": [row.get("endpointRotationDeg") for row in second_order_rows],
                    "timeStepSizeS": second_order_1560.get("timeStepSizeS"),
                    "timeStepCount": second_order_1560.get("timeStepCount"),
                }
            ),
            "nextAction": "Retain exact 120-degree period sampling for all future transient comparisons.",
        },
        {
            "check": "time_order_sensitivity",
            "status": "review",
            "finding": (
                "Half timestep and second-order time integration reduced the rejected 1200-degree result, "
                "but did not remove the high-low-high/climbing pattern."
            ),
            "evidence": compact_json(
                {
                    "halfDtEndpointKQDeltaPctVsFullDt1200": timestep.get("diagnostics", {}).get(
                        "halfDtEndpointAbsKQDeltaPctVsFullDt1200"
                    ),
                    "secondOrderEndpointKQDeltaPctVsHalfDt1200": timestep.get("diagnostics", {}).get(
                        "secondOrderEndpointAbsKQDeltaPctVsHalfDt1200"
                    ),
                    "secondOrderWallLobeDeltaPctVsHalfDt1200": timestep.get("diagnostics", {}).get(
                        "secondOrderWallLobeDeltaPctVsHalfDt1200"
                    ),
                    "secondOrderWallLobes1200To1560": wall_lobe_values,
                }
            ),
            "nextAction": "Do not spend another long run on timestep/order until the interface and mesh evidence is checked.",
        },
        {
            "check": "mass_conservation",
            "status": "pass",
            "finding": (
                "Endpoint mass-flow imbalance is small across the second-order half-step sequence, "
                "so gross inlet/outlet conservation is not the leading explanation."
            ),
            "evidence": compact_json(
                {
                    "endpointMassFlowImbalancePct1200To1560": mass_imbalance_values,
                    "maxEndpointMassFlowImbalancePct": max_mass_imbalance_pct,
                    "latestEndpointMassFlowImbalancePct": latest_endpoint.get("massFlowImbalancePctOfInlet"),
                }
            ),
            "nextAction": "Keep mass conservation as a health check, but focus root-cause effort on local interface and wall-loading behavior.",
        },
        {
            "check": "wall_lobe_repeatability",
            "status": "fail",
            "finding": (
                "The wall-lobe metric tracks the period-to-period torque oscillation and returns above the "
                "provisional OpenProp-scale gate at 1440 and 1560 degrees."
            ),
            "evidence": compact_json(
                {
                    "wallLobeValues1200To1560": wall_lobe_values,
                    "endpointAbsKQValues1200To1560": endpoint_kq_values,
                    "periodMeanAbsKQValues1200To1560": mean_kq_values,
                    "endpointKQRangePct": endpoint_range_pct,
                    "periodMeanKQRangePct": mean_range_pct,
                    "wallLobeRangePct": wall_lobe_range_pct,
                }
            ),
            "nextAction": "Use a targeted wall/interface diagnostic instead of relying on another sector average.",
        },
        {
            "check": "rotor_stator_interface_overlap",
            "status": "fail",
            "finding": (
                "The latest case still uses three nonmatching rotor/stator sliding interfaces and the transcript "
                "still reports non-overlapping interface child zones."
            ),
            "evidence": compact_json(
                {
                    "latestInterfaceMetrics": interface,
                    "priorSetupFinding": setup_interface.get("finding"),
                    "priorSetupEvidence": setup_interface.get("evidence"),
                }
            ),
            "nextAction": (
                "Run a no-iterate interface-overlap diagnostic on the latest case/data to quantify non-overlap "
                "area, child-zone names, local pressure jumps, and whether those zones align with the 50-90%R wall lobe."
            ),
        },
        {
            "check": "domain_and_coefficients",
            "status": "pass",
            "finding": (
                "The sector domain and coefficient bookkeeping still match standard open-water practice; "
                "that points away from a simple domain-size or KT/KQ scaling error."
            ),
            "evidence": compact_json(
                {
                    "domainFinding": setup_domain.get("finding"),
                    "domainEvidence": setup_domain.get("evidence"),
                    "coefficientRowStatus": setup_review_row(setup_rows, "coefficient_reference").get("status"),
                    "geometryRowStatus": setup_review_row(setup_rows, "geometry_export").get("status"),
                }
            ),
            "nextAction": "Keep the current coefficient reference convention while the interface diagnostic is run.",
        },
        {
            "check": "mesh_resolution_for_final_vv",
            "status": "review",
            "finding": (
                "The current unstructured Fluent mesh is adequate for diagnosing the setup, but it is not a "
                "final verification mesh: grid independence and a stronger near-wall/layer strategy are still missing."
            ),
            "evidence": compact_json(
                {
                    "latestWallYPlusAreaWeighted": second_order_1560.get("wallYPlusAreaWeighted"),
                    "currentPathIsAcceptedFeasibilityMesh": True,
                    "readyForGridIndependenceStudy": False,
                }
            ),
            "nextAction": "After interface repair, rerun periodicity first, then plan a mesh/time-step uncertainty sweep.",
        },
    ]

    blockers = [row for row in rows if row["status"] == "fail"]
    reviews = [row for row in rows if row["status"] == "review"]
    diagnostics = {
        "oscillationReviewPass": True,
        "readyForDoeRso": False,
        "periodicityAcceptedForDoeRso": False,
        "primaryRootCauseCandidate": "rotor_stator_interface_overlap",
        "blockerCount": len(blockers),
        "reviewCount": len(reviews),
        "phaseErrorIsCurrentRootCause": False,
        "grossMassConservationIsCurrentRootCause": False,
        "blindSectorExtensionRecommended": False,
        "interfaceProbeRecommended": True,
        "full360OrNativeBladeEditorFallbackRecommendedIfInterfaceFails": True,
        "recommendedNextProbe": {
            "sourceCaseData": latest.get("outputCaseData"),
            "sourceData": str((ROOT / LATEST_RUN).with_name("op_0057_sliding_mesh_feasibility.dat.h5")),
            "runType": "no_iterate_interface_overlap_probe",
            "targetZones": interface.get("nonMatchingRotorStatorInterfaces"),
            "measure": [
                "interface child-zone/non-overlap names and areas",
                "rotor/stator pair area and centroid deltas",
                "local pressure jump across each rotor/stator pair",
                "theta/radial overlap with 50-90%R wall-lobe bins",
            ],
            "successGate": (
                "Either prove interface non-overlap/interpolation is not spatially tied to the wall-lobe, "
                "or repair the interface before the next transient sector."
            ),
        },
        "industryStandardBasis": [
            {
                "source": "Ansys Fluent User's Guide, Using Sliding Meshes",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_ug/flu_ug_sec_slide_set_solve.html",
                "usedFor": "interface overlap, pressure oscillation, time-periodic comparison, time averaging after periodicity",
            },
            {
                "source": "ITTC Recommended Procedures 7.5-03-03-01, Practical Guidelines for Ship Self-Propulsion CFD",
                "url": "https://ittc.info/media/11964/75-03-03-01.pdf",
                "usedFor": "open-water sector domain, boundary distances, KT/KQ integration, mesh/layer expectations",
            },
        ],
        "conclusion": (
            "Stop blind sector extensions. The exact-phase, second-order half-step run sequence is stable enough "
            "to diagnose, but not periodic enough for DOE/RSO. The leading root-cause candidate is the nonmatching "
            "rotor/stator sliding interface and its non-overlap/interpolation behavior, not coefficient scaling, "
            "the old phase error, or gross mass conservation."
        ),
    }

    out_csv = "plans/OPENPROP_OP0057_SLIDING_MESH_OSCILLATION_REVIEW_20260527.csv"
    out_json = "plans/OPENPROP_OP0057_SLIDING_MESH_OSCILLATION_REVIEW_20260527.json"
    out_md = "plans/OPENPROP_OP0057_SLIDING_MESH_OSCILLATION_REVIEW_20260527.md"

    write_csv(out_csv, rows)
    (ROOT / out_json).write_text(
        json.dumps({"diagnostics": diagnostics, "rows": rows}, indent=2),
        encoding="ascii",
    )

    md = [
        "# OpenProp OP0057 Sliding-Mesh Oscillation Review",
        "",
        "## Decision",
        "",
        diagnostics["conclusion"],
        "",
        "DOE/RSO remains blocked.",
        "",
        "## Industry-Standard Check",
        "",
        (
            "Ansys sliding-mesh guidance expects overlapping interface zones and warns that sliding-boundary "
            "interpolation can produce local pressure oscillations when node distributions differ. It also "
            "expects period-to-period comparison of global quantities before time averaging."
        ),
        "",
        (
            "ITTC open-water propeller guidance supports a 1/Z periodic sector for homogeneous inflow, boundary "
            "placement at least 2D upstream, 4D downstream, and 4D radial, and KT/KQ from integrated pressure and "
            "viscous forces on the blades. Our domain/coefficient bookkeeping passes those checks, but the "
            "solution is not repeatable."
        ),
        "",
        "## Key Evidence",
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
            "Run a no-iterate interface-overlap diagnostic on the 1560-degree second-order checkpoint before any more transient sectors.",
            "",
            "The probe should report non-overlap child-zone areas, rotor/stator pair pressure jumps, and whether those zones line up with the 50-90%R wall-lobe bins. If that diagnostic ties the lobe to the interface, repair the geometry/mesh interface or switch to a full-360/native BladeEditor/TurboGrid route before restarting transient validation.",
            "",
            "## Sources Used",
            "",
        ]
    )
    for source in diagnostics["industryStandardBasis"]:
        md.append(f"- {source['source']}: {source['url']}")
    md.append("")
    (ROOT / out_md).write_text("\n".join(md), encoding="ascii")

    print(json.dumps({"csv": out_csv, "json": out_json, "md": out_md, "diagnostics": diagnostics}, indent=2))


if __name__ == "__main__":
    main()
