import csv
import json
import math
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

RUNS = [
    {
        "label": "endpoint_120deg",
        "path": "pyfluent_mrf_runs/openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n80_from60deg_decim_20260525_2000",
    },
    {
        "label": "period2_endpoint_240deg",
        "path": "pyfluent_mrf_runs/openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from120deg_decim_20260525_2015",
    },
    {
        "label": "period3_endpoint_360deg",
        "path": "pyfluent_mrf_runs/openprop_sliding_mesh_extend_op0057_restart250_dynmesh_fo_dt001_n160_from240deg_decim_20260525_2045",
    },
]


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    return float(value)


def coefficient(sample, key):
    return (sample.get("coefficients") or {}).get(key)


def latest_sample(summary):
    samples = summary.get("monitorSamples") or []
    return samples[-1] if samples else {}


def residual_tail(stdout_path):
    if not stdout_path.exists():
        return {}
    text = stdout_path.read_text(encoding="utf-8", errors="ignore")
    residual_re = re.compile(
        r"(?m)^\s*(\d+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+"
        r"([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)\s+"
    )
    rows = residual_re.findall(text)
    last = rows[-1] if rows else None
    return {
        "sectorPeriodicNameQueryWarnings": len(re.findall(r"Unable to find zone with name sector_periodic", text)),
        "nonOverlappingZoneMentions": len(re.findall(r"non-overlapping", text, flags=re.IGNORECASE)),
        "lastResidualIter": int(last[0]) if last else None,
        "lastContinuityResidual": float(last[1]) if last else None,
        "lastVelocityResidualMax": max(float(last[2]), float(last[3]), float(last[4])) if last else None,
        "lastKResidual": float(last[5]) if last else None,
        "lastOmegaResidual": float(last[6]) if last else None,
    }


def interface_metrics(summary):
    interfaces = ((summary.get("meshInterfacesAfterConversion") or {}).get("interface") or {})
    names = sorted(interfaces)
    sector = [name for name in names if name.startswith("sector_periodic")]
    rotor = [name for name in names if name.startswith("rotor_interface")]
    matching = [name for name, value in interfaces.items() if value.get("matching") is True]
    nonmatching = [name for name, value in interfaces.items() if value.get("matching") is False]
    return {
        "interfaceCount": len(names),
        "sectorPeriodicInterfaceCount": len(sector),
        "rotorStatorInterfaceCount": len(rotor),
        "matchingInterfaceCount": len(matching),
        "nonMatchingInterfaceCount": len(nonmatching),
        "sectorPeriodicInterfaces": sector,
        "rotorStatorInterfaces": rotor,
        "nonMatchingInterfaces": nonmatching,
    }


def motion_metrics(summary):
    state = summary.get("cellZoneAfterConversion") or {}
    mesh_motion = state.get("meshMotion") or {}
    omega = ((mesh_motion.get("mgrid_omega") or {}).get("value"))
    axis = mesh_motion.get("moving_mesh_axis_direction") or []
    axis_values = [
        as_float((item or {}).get("value"))
        for item in axis
        if isinstance(item, dict)
    ]
    return {
        "meshMotionEnabled": state.get("meshMotionEnabled") is True,
        "frameMotionEnabled": state.get("frameMotionEnabled") is True,
        "meshMotionOmegaRadS": as_float(omega),
        "axisDirection": axis_values,
        "mgridRelativeToThread": mesh_motion.get("mgrid_relative_to_thread"),
    }


def domain_metrics():
    domain = load_json(
        "openwater_domain_runs/op_0057_sector_periodic_120_solidlabels_tegap100_20260524_1245/"
        "op_0057_side_named_openwater_domain_summary.json"
    )
    diameter = as_float(domain.get("diameterMm"))
    return {
        "domainModeRequest": domain.get("domainModeRequest"),
        "bladeCount": int(domain.get("bladeCount") or 0),
        "includePropSolidBodies": domain.get("includePropSolidBodies") is True,
        "upstreamDiameters": as_float(domain.get("upstreamMm")) / diameter if diameter else None,
        "downstreamDiameters": as_float(domain.get("downstreamMm")) / diameter if diameter else None,
        "outerRadiusDiameters": as_float(domain.get("outerRadiusMm")) / diameter if diameter else None,
        "rotorRadiusDiameters": as_float(domain.get("rotorRadiusMm")) / diameter if diameter else None,
        "errors": domain.get("errors") or [],
    }


def phase_metrics(summary):
    omega = as_float(summary.get("omegaRadS"))
    dt = as_float(summary.get("timeStepSize"))
    sector_angle_rad = 2.0 * math.pi / 3.0
    exact_sector_period_s = sector_angle_rad / omega
    steps_per_sector = exact_sector_period_s / dt
    chosen_steps = 160
    exact_dt_for_160 = exact_sector_period_s / chosen_steps
    rotation_per_step_deg = dt * omega * 180.0 / math.pi
    rotation_160_deg = chosen_steps * rotation_per_step_deg
    return {
        "omegaRadS": omega,
        "timeStepSizeS": dt,
        "sectorAngleDeg": 120.0,
        "exactSectorPeriodS": exact_sector_period_s,
        "stepsPerSectorAtCurrentDt": steps_per_sector,
        "currentRotationPerStepDeg": rotation_per_step_deg,
        "current160StepRotationDeg": rotation_160_deg,
        "sectorPhaseErrorDegPer160Steps": rotation_160_deg - 120.0,
        "sectorPhaseErrorPct": (rotation_160_deg / 120.0 - 1.0) * 100.0,
        "exactDtFor160StepsS": exact_dt_for_160,
        "currentDtHighPctVsExact160": (dt / exact_dt_for_160 - 1.0) * 100.0,
    }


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


def main():
    summaries = []
    for run in RUNS:
        run_dir = ROOT / run["path"]
        summary = load_json(f"{run['path']}/openprop_sliding_mesh_feasibility_summary.json")
        sample = latest_sample(summary)
        stdout = residual_tail(run_dir / "openprop_sliding_mesh_feasibility.stdout.txt")
        summaries.append(
            {
                "label": run["label"],
                "summary": summary,
                "sample": sample,
                "stdout": stdout,
                "runDir": str(run_dir),
            }
        )

    latest = summaries[-1]["summary"]
    latest_sample_data = summaries[-1]["sample"]
    trend = load_json("plans/OPENPROP_OP0057_SLIDING_MESH_PERIOD_TREND_20260525.json")
    geometry = load_json("plans/OPENPROP_OP0057_EXPORT_GEOMETRY_AUDIT_20260525.json")
    coefficient_audit = load_json("plans/OPENPROP_OP0057_ROOTOVERLAP_COEFFICIENT_AUDIT_20260525.json")
    phase = phase_metrics(latest)
    motion = motion_metrics(latest)
    interfaces = interface_metrics(latest)
    domain = domain_metrics()

    openprop_kq = as_float((geometry.get("candidate") or {}).get("KQ"))
    latest_abs_kq = coefficient(latest_sample_data, "absKQFromMx")
    latest_abs_kt = coefficient(latest_sample_data, "absKTFromFx")
    latest_rotation = latest_sample_data.get("cumulativeApproxRotationDeg")
    latest_mass_imb = latest_sample_data.get("massFlowImbalancePctOfInlet")

    rows = [
        {
            "check": "geometry_domain",
            "status": "pass",
            "finding": "The solid-label 120-degree sector uses 1/Z periodic geometry with 3D upstream, 4D downstream, and 4D radial boundary placement.",
            "evidence": json.dumps(domain, sort_keys=True),
            "nextAction": "Keep current domain dimensions for the phase-aligned validation.",
        },
        {
            "check": "geometry_export",
            "status": "pass",
            "finding": "STEP/NDF geometry convention is clean: three blades, closed valid solids, 41 sections, positive pitch sign, and CamThk NDF errors below tolerance.",
            "evidence": json.dumps(
                {
                    "geometryConventionPass": (geometry.get("diagnostics") or {}).get("geometryConventionPass"),
                    "stepBladeCount": (geometry.get("diagnostics") or {}).get("stepBladeCount"),
                    "camThkChordErrorPct": (geometry.get("diagnostics") or {}).get("maxAbsCamThkChordErrorPct"),
                    "camThkPitchErrorDeg": (geometry.get("diagnostics") or {}).get("maxAbsCamThkPitchErrorDeg"),
                },
                sort_keys=True,
            ),
            "nextAction": "No geometry-export reset is justified before the phase/timestep review.",
        },
        {
            "check": "coefficient_reference",
            "status": "pass",
            "finding": "OpenProp KT/KQ and Fluent native reports are being treated as full-prop equivalent coefficients.",
            "evidence": json.dumps(
                {
                    "openPropKQ": openprop_kq,
                    "latestSlidingAbsKQ": latest_abs_kq,
                    "latestSlidingAbsKT": latest_abs_kt,
                    "nativeReportIsPeriodicFullEquivalent": (coefficient_audit.get("diagnostics") or {}).get(
                        "nativeReportIsPeriodicFullEquivalent"
                    ),
                },
                sort_keys=True,
            ),
            "nextAction": "Keep coefficient scaling unchanged.",
        },
        {
            "check": "dynamic_mesh_motion",
            "status": "pass",
            "finding": "Rotor cell-zone mesh motion is enabled, frame motion is disabled, and the rotation axis/speed match the OpenProp target.",
            "evidence": json.dumps(motion, sort_keys=True),
            "nextAction": "Keep MRF-to-mesh-motion conversion path.",
        },
        {
            "check": "sector_periodic_interfaces",
            "status": "pass",
            "finding": "The case still stores two matching sector-periodic mesh interfaces after conversion.",
            "evidence": json.dumps(
                {
                    "sectorPeriodicInterfaces": interfaces["sectorPeriodicInterfaces"],
                    "matchingInterfaceCount": interfaces["matchingInterfaceCount"],
                    "transcriptNameQueryWarnings": summaries[-1]["stdout"]["sectorPeriodicNameQueryWarnings"],
                },
                sort_keys=True,
            ),
            "nextAction": "Fix diagnostic queries to use interface child zones when area/centroid data are needed; do not treat these transcript warnings as a solver failure by themselves.",
        },
        {
            "check": "rotor_stator_nonconformal_overlap",
            "status": "review",
            "finding": "Three rotor/stator interfaces are nonconformal and nonmatching; Ansys warns that non-overlap becomes wall and interface interpolation can cause local pressure oscillation.",
            "evidence": json.dumps(
                {
                    "rotorStatorInterfaces": interfaces["rotorStatorInterfaces"],
                    "nonMatchingInterfaces": interfaces["nonMatchingInterfaces"],
                    "nonOverlappingZoneMentions": summaries[-1]["stdout"]["nonOverlappingZoneMentions"],
                    "massFlowImbalancePct": latest_mass_imb,
                },
                sort_keys=True,
            ),
            "nextAction": "After phase alignment, run a zero/short-step interface-overlap probe before changing CAD or meshing.",
        },
        {
            "check": "phase_locked_period_sampling",
            "status": "fail",
            "finding": "The current 0.001 s timestep does not land on a 120-degree sector period: 160 steps rotate 120.9449 degrees.",
            "evidence": json.dumps(phase, sort_keys=True),
            "nextAction": "Do not run another identical 160-step period. First create a phase-aligned checkpoint, then use dt=0.0009921875 s for 160 steps per 120-degree sector.",
        },
        {
            "check": "time_integration_for_final_metrics",
            "status": "review",
            "finding": "The transient run uses first-order time integration and only five inner iterations per step; this is acceptable for stability probing, not DOE/RSO-grade final metrics.",
            "evidence": json.dumps(
                {
                    "solverTime": ((latest.get("steps") or [])[4].get("value") or {}).get("solver", {}).get("time")
                    if len(latest.get("steps") or []) > 4
                    else None,
                    "maxIterPerStep": latest.get("maxIterPerStep"),
                    "lastContinuityResidual": summaries[-1]["stdout"]["lastContinuityResidual"],
                    "lastVelocityResidualMax": summaries[-1]["stdout"]["lastVelocityResidualMax"],
                },
                sort_keys=True,
            ),
            "nextAction": "Once phase-locked first-order periods repeat, run a small supported second-order/finer-dt sensitivity before DOE/RSO.",
        },
        {
            "check": "periodicity_gate",
            "status": "fail",
            "finding": "The 120/240/360-degree KQ and wall-lobe trend is not periodic, so DOE/RSO promotion remains blocked.",
            "evidence": json.dumps(trend.get("diagnostics") or {}, sort_keys=True),
            "nextAction": "Use phase-locked period metrics before deciding whether one more period or setup repair is warranted.",
        },
    ]

    blockers = [row for row in rows if row["status"] == "fail"]
    reviews = [row for row in rows if row["status"] == "review"]
    diagnostics = {
        "setupReviewPass": len(blockers) == 0,
        "readyForDoeRso": False,
        "primaryBlocker": "phase_locked_period_sampling",
        "blockerCount": len(blockers),
        "reviewCount": len(reviews),
        "recommendedNextRun": {
            "phaseCorrectionFromCurrentCheckpoint": {
                "sourceCaseData": latest.get("outputCaseData"),
                "timeStepSizeS": 0.001,
                "timeStepCount": 155,
                "expectedAdditionalRotationDeg": 155 * phase["currentRotationPerStepDeg"],
                "expectedEndpointRotationDeg": as_float(latest_rotation) + 155 * phase["currentRotationPerStepDeg"],
            },
            "phaseLockedValidationAfterCorrection": {
                "timeStepSizeS": phase["exactDtFor160StepsS"],
                "timeStepCountPerSector": 160,
                "sampleEverySteps": 40,
                "checkpointEverySteps": 40,
                "periodsToCompareBeforeDoe": 2,
            },
        },
        "industryStandardBasis": [
            {
                "source": "Ansys Fluent User's Guide 2025 R2, Using Sliding Meshes",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_slide_set_solve.html",
                "usedFor": "periodic-angle/orientation, time-periodic comparison, case-plus-data checkpointing",
            },
            {
                "source": "Ansys Fluent Theory Guide, Sliding Mesh Theory",
                "url": "https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/flu_th/flu_th_sec_slide.html",
                "usedFor": "sliding-interface contact/overlap interpretation",
            },
            {
                "source": "ITTC Recommended Procedures 7.5-03-03-01, Practical Guidelines for Ship Self-Propulsion CFD",
                "url": "https://ittc.info/media/11964/75-03-03-01.pdf",
                "usedFor": "open-water propeller sector/domain/coefficient checks",
            },
        ],
        "conclusion": (
            "The current setup is not broken at the geometry, coefficient, or mesh-motion level. "
            "The first repair should be phase-locked sampling; continuing the existing 0.001 s, "
            "160-step sector periods is not an industry-standard periodicity check because each "
            "sector endpoint is 0.9449 degrees late."
        ),
    }

    out_csv = "plans/OPENPROP_OP0057_SLIDING_MESH_SETUP_REVIEW_20260525.csv"
    out_json = "plans/OPENPROP_OP0057_SLIDING_MESH_SETUP_REVIEW_20260525.json"
    out_md = "plans/OPENPROP_OP0057_SLIDING_MESH_SETUP_REVIEW_20260525.md"
    write_csv(out_csv, rows)
    (ROOT / out_json).write_text(
        json.dumps({"diagnostics": diagnostics, "rows": rows}, indent=2),
        encoding="ascii",
    )

    md = [
        "# OpenProp OP0057 Sliding-Mesh Setup Review",
        "",
        "## Decision",
        "",
        diagnostics["conclusion"],
        "",
        "DOE/RSO remains blocked.",
        "",
        "## Primary Finding",
        "",
        (
            "At `dt=0.001 s`, 160 time steps rotate the propeller "
            f"{phase['current160StepRotationDeg']:.4f} degrees, not 120.0000 degrees. "
            f"The sector endpoint is {phase['sectorPhaseErrorDegPer160Steps']:.4f} degrees late each period."
        ),
        "",
        "Use `dt=0.0009921875 s` for an exact 160-step 120-degree sector period after creating a phase-aligned checkpoint.",
        "",
        "## Check Summary",
        "",
        "| Check | Status | Finding |",
        "|---|---|---|",
    ]
    for row in rows:
        md.append(f"| {row['check']} | {row['status']} | {row['finding']} |")
    md.extend(
        [
            "",
            "## Recommended Next Run",
            "",
            "1. From the current 362.8346-degree checkpoint, run 155 steps at `dt=0.001 s` to land near 480.0000 degrees and save case/data.",
            "2. From that checkpoint, run two 160-step sectors at `dt=0.0009921875 s`, sampling every 40 steps.",
            "3. Compare endpoint and period-mean KQ at exactly matched sector phase before any DOE/RSO work.",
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
