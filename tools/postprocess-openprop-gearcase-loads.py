import argparse
import csv
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace


def load_mrf_runner(path):
    spec = importlib.util.spec_from_file_location("openprop_mrf_runner", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def vector_component(value, index):
    if value is None:
        return None
    try:
        if index >= len(value):
            return None
        return float(value[index])
    except Exception:
        return None


def local_installed_surface_force_pair_gate(surface_reports, combined_report):
    rows = [
        row for row in surface_reports
        if row.get("available") and vector_component(row.get("force"), 0) is not None
    ]
    combined_fx = vector_component((combined_report or {}).get("force"), 0)
    combined_abs_fx = abs(combined_fx) if combined_fx is not None else None
    pairs = []
    for index_a, row_a in enumerate(rows):
        fx_a = vector_component(row_a.get("force"), 0)
        pressure_a = vector_component(row_a.get("pressureForce"), 0)
        for row_b in rows[index_a + 1:]:
            fx_b = vector_component(row_b.get("force"), 0)
            pressure_b = vector_component(row_b.get("pressureForce"), 0)
            if fx_a is None or fx_b is None or fx_a * fx_b >= 0.0:
                continue
            pair_max = max(abs(fx_a), abs(fx_b))
            pair_sum = fx_a + fx_b
            cancellation_fraction = abs(pair_sum) / pair_max if pair_max else None
            pair_to_combined = (
                pair_max / max(combined_abs_fx, 1.0e-12)
                if combined_abs_fx is not None
                else None
            )
            pressure_dominated = (
                pressure_a is not None
                and pressure_b is not None
                and abs(pressure_a) >= 0.95 * abs(fx_a)
                and abs(pressure_b) >= 0.95 * abs(fx_b)
            )
            suspicious = (
                cancellation_fraction is not None
                and cancellation_fraction <= 0.10
                and pair_to_combined is not None
                and pair_to_combined >= 5.0
                and pair_max >= 100.0
            )
            pairs.append(
                {
                    "surfaceA": row_a.get("label"),
                    "surfaceB": row_b.get("label"),
                    "forceXA_N": fx_a,
                    "forceXB_N": fx_b,
                    "pressureXA_N": pressure_a,
                    "pressureXB_N": pressure_b,
                    "pairSumFxN": pair_sum,
                    "pairMaxAbsFxN": pair_max,
                    "combinedFxN": combined_fx,
                    "cancellationFraction": cancellation_fraction,
                    "pairToCombinedAbsFx": pair_to_combined,
                    "pressureDominated": pressure_dominated,
                    "suspiciousCancellation": suspicious,
                }
            )
    suspicious_pairs = [pair for pair in pairs if pair.get("suspiciousCancellation")]
    return {
        "pass": not suspicious_pairs,
        "mode": "per_surface_opposing_force_pair_gate",
        "surfaceCount": len(rows),
        "combinedFxN": combined_fx,
        "pairs": pairs,
        "suspiciousPairs": suspicious_pairs,
        "decision": (
            "Installed gearcase load is acceptable for continuation."
            if not suspicious_pairs
            else (
                "Installed gearcase load is blocked: large opposing pressure-loaded surface pairs "
                "nearly cancel in the combined report."
            )
        ),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--case-data", required=True)
    parser.add_argument("--runner", required=True)
    parser.add_argument("--product-version", default="25.2")
    parser.add_argument("--processor-count", type=int, default=4)
    parser.add_argument("--diameter-m", type=float, default=0.381)
    parser.add_argument("--advance-ratio", type=float, default=1.34315789473684)
    parser.add_argument("--omega-rad-s", type=float, default=159.174027781883)
    parser.add_argument("--rho", type=float, default=998.2)
    parser.add_argument("--axial-flow-direction", default="minus-x-to-plus-x")
    parser.add_argument("--surfaces", required=True, help="Comma-separated gearcase wall surface names.")
    parser.add_argument("--summary-name", default="gearcase_load_audit_summary.json")
    parser.add_argument("--csv-name", default="gearcase_load_audit.csv")
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    case_data = Path(args.case_data)
    runner_path = Path(args.runner)
    surfaces = [item.strip() for item in args.surfaces.split(",") if item.strip()]

    summary = {
        "success": False,
        "runDir": str(run_dir),
        "caseDataPath": str(case_data),
        "caseDataExists": case_data.exists(),
        "caseDataBytes": case_data.stat().st_size if case_data.exists() else 0,
        "surfacesRequested": surfaces,
        "steps": [],
        "warnings": [],
        "errors": [],
    }

    session = None
    try:
        if not case_data.exists():
            raise FileNotFoundError(case_data)
        if not runner_path.exists():
            raise FileNotFoundError(runner_path)

        mrf = load_mrf_runner(runner_path)

        os.environ.setdefault("AWP_ROOT252", r"C:\Program Files\ANSYS Inc\v252")

        import ansys.fluent.core as pyfluent

        _, session = mrf.record(
            summary,
            "launch_fluent_solver",
            lambda: pyfluent.launch_fluent(
                product_version=args.product_version,
                mode="solver",
                dimension=3,
                precision="double",
                processor_count=args.processor_count,
                ui_mode="no_gui",
                cwd=str(run_dir),
                start_transcript=True,
                cleanup_on_exit=True,
                start_timeout=240,
            ),
            fatal=True,
        )
        mrf.record(summary, "read_case_data", lambda: session.settings.file.read_case_data(file_name=str(case_data)), fatal=True)

        available = []
        try:
            available = list(session.settings.setup.boundary_conditions.wall.get_object_names())
        except Exception:
            available = []
        missing = [surface for surface in surfaces if surface not in available]

        mrf_args = SimpleNamespace(
            diameter_m=args.diameter_m,
            advance_ratio=args.advance_ratio,
            omega_rad_s=args.omega_rad_s,
            rho=args.rho,
            axial_flow_direction=args.axial_flow_direction,
        )

        total_force = mrf.reduction_value(
            summary,
            "gearcase_requested_total_force",
            lambda: session.fields.reduction.force(locations=surfaces),
        )
        total_moment_x = mrf.first_component_or_none(
            mrf.report_definition_value(
                session,
                "moment",
                "gearcase_requested_total_moment_x",
                {
                    "zones": surfaces,
                    "mom_center": [0.0, 0.0, 0.0],
                    "mom_axis": [1.0, 0.0, 0.0],
                    "report_output_type": "Moment",
                },
            )
        )

        rows = []
        for index, surface in enumerate(surfaces, start=1):
            row = mrf.compute_wall_load_report(
                session,
                summary,
                mrf_args,
                [surface],
                "",
                f"gearcase_surface_{index}",
                surface,
                total_force,
                total_moment_x,
            )
            rows.append(row)

        combined = mrf.compute_wall_load_report(
            session,
            summary,
            mrf_args,
            surfaces,
            "",
            "gearcase_combined",
            "combined gearcase surfaces",
            total_force,
            total_moment_x,
        )
        gate_fn = getattr(mrf, "installed_surface_force_pair_gate", local_installed_surface_force_pair_gate)
        topology_gate = gate_fn(rows, combined)

        summary.update(
            {
                "availableWallCount": len(available),
                "missingSurfaces": missing,
                "combined": combined,
                "surfaceReports": rows,
                "installedLoadTopologyGate": topology_gate,
                "success": not missing and not summary["errors"],
            }
        )

        csv_path = run_dir / args.csv_name
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "surface",
                    "area_unavailable",
                    "force_x_n",
                    "force_y_n",
                    "force_z_n",
                    "pressure_x_n",
                    "pressure_y_n",
                    "pressure_z_n",
                    "viscous_x_n",
                    "viscous_y_n",
                    "viscous_z_n",
                    "moment_x_nm",
                    "fraction_total_fx",
                    "fraction_total_abs_fx",
                ],
            )
            writer.writeheader()
            for row in rows:
                force = row.get("force") or [None, None, None]
                pressure = row.get("pressureForce") or [None, None, None]
                viscous = row.get("viscousForce") or [None, None, None]
                writer.writerow(
                    {
                        "surface": row.get("label"),
                        "area_unavailable": "",
                        "force_x_n": force[0],
                        "force_y_n": force[1],
                        "force_z_n": force[2],
                        "pressure_x_n": pressure[0],
                        "pressure_y_n": pressure[1],
                        "pressure_z_n": pressure[2],
                        "viscous_x_n": viscous[0],
                        "viscous_y_n": viscous[1],
                        "viscous_z_n": viscous[2],
                        "moment_x_nm": row.get("momentXNm"),
                        "fraction_total_fx": row.get("fractionOfTotalFx"),
                        "fraction_total_abs_fx": row.get("fractionOfTotalAbsFx"),
                    }
                )
        summary["csvPath"] = str(csv_path)
        return 0 if summary["success"] else 1
    except Exception as exc:
        import traceback

        summary["errors"].append({"error": repr(exc), "trace": traceback.format_exc()})
        return 1
    finally:
        if session is not None:
            try:
                session.exit()
            except Exception as exc:
                summary["warnings"].append({"step": "exit_fluent", "error": repr(exc)})
        summary_path = run_dir / args.summary_name
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
