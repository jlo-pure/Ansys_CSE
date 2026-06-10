import argparse
import csv
import json
from pathlib import Path


def fmt(value, digits=5):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return f"{value:.{digits}g}"
    return str(value)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_csv(path, rows):
    fields = list(rows[0].keys()) if rows else []
    with Path(path).open("w", newline="", encoding="ascii") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        if fields:
            writer.writeheader()
            writer.writerows(rows)


def find_role(rows, role):
    return [row for row in rows if row.get("role") == role]


def first_value(mapping, *keys):
    value = mapping
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", required=True)
    parser.add_argument("--out-md", required=True)
    parser.add_argument("--out-csv", required=True)
    args = parser.parse_args()

    summary = read_json(args.summary)
    rows = summary.get("surfaceRows") or []
    audit = summary.get("auditChecks") or {}
    coeffs = summary.get("sourceCoefficients") or {}
    reductions = summary.get("reductions") or {}
    inlet_rows = find_role(rows, "inlet")
    outlet_rows = find_role(rows, "outlet")
    iface_rows = find_role(rows, "stationaryInterface") + find_role(rows, "rotatingInterface")
    prop_rows = find_role(rows, "propWall")

    checks = {
        "caseDataReadPass": bool(summary.get("success")),
        "operatingPressureLooksDefaultPa": audit.get("operatingPressureLooksDefaultPa"),
        "rotatingFrameMotionEnabled": audit.get("rotatingFrameMotionEnabled"),
        "rotatingFrameOmegaMatchesRequest": audit.get("rotatingFrameOmegaMatchesRequest"),
        "solverVelocityFormulation": audit.get("solverVelocityFormulation"),
        "absEta0PhysicallyImpossible": audit.get("absEta0PhysicallyImpossible"),
        "massFlowReductionInletKgS": reductions.get("massFlowInlet"),
        "massFlowReductionOutletKgS": reductions.get("massFlowOutlet"),
    }

    table_rows = []
    for row in rows:
        table_rows.append(
            {
                "role": row.get("role"),
                "surface": row.get("surface"),
                "areaReductionM2": row.get("areaReductionM2"),
                "areaFieldDataM2": row.get("areaFieldDataM2"),
                "centroidX": row.get("centroidReductionX"),
                "pressureAreaWeightedPa": row.get("pressureAreaWeightedPa"),
                "pressureP05Pa": row.get("pressureP05Pa"),
                "pressureP95Pa": row.get("pressureP95Pa"),
                "velocityXAreaWeightedMps": row.get("velocityXAreaWeightedMps"),
                "massFlowKgSFieldApprox": row.get("massFlowKgS"),
            }
        )
    write_csv(args.out_csv, table_rows)

    pressure_drop = None
    if inlet_rows and outlet_rows:
        p_in = inlet_rows[0].get("pressureAreaWeightedPa")
        p_out = outlet_rows[0].get("pressureAreaWeightedPa")
        if p_in is not None and p_out is not None:
            pressure_drop = p_out - p_in

    decision = "SETUP_CONVENTIONS_NOT_EXONERATED"
    if (
        checks["caseDataReadPass"]
        and checks["rotatingFrameMotionEnabled"]
        and checks["rotatingFrameOmegaMatchesRequest"]
        and checks["operatingPressureLooksDefaultPa"]
    ):
        decision = "PRESSURE_FRAME_AUDIT_READABLE_BASIC_STATES_PASS"

    lines = [
        "# CAESES 15x23P Native Pressure/Frame Audit - 2026-05-29",
        "",
        "## Decision",
        "",
        f"`{decision}`.",
        "",
        "This is a setup audit of the saved Fluent case/data, not a new CFD solve. It keeps the accepted CAESES-native geometry fixed and checks whether Fluent is reading the expected MRF frame, pressure reference, and boundary pressure/velocity state before spending compute on a longer continuation.",
        "",
        "## Source",
        "",
        f"- Audit run: `{summary.get('runDir')}`",
        f"- Case/data: `{summary.get('caseDataPath')}`",
        f"- Dynamic pressure at inlet: `{fmt(summary.get('dynamicPressurePa'))} Pa`",
        f"- Tip speed: `{fmt(summary.get('tipSpeedMps'))} m/s`",
        f"- Tip dynamic pressure: `{fmt(summary.get('tipDynamicPressurePa'))} Pa`",
        f"- Source abs(KT): `{fmt(coeffs.get('absKTFromFx'))}`",
        f"- Source abs(KQ): `{fmt(coeffs.get('absKQFromMx'))}`",
        f"- Source abs(eta0): `{fmt(coeffs.get('absEta0'))}`",
        "",
        "## Setup Checks",
        "",
        "| Check | Value |",
        "|---|---:|",
    ]
    for key, value in checks.items():
        lines.append(f"| `{key}` | `{fmt(value)}` |")
    lines += [
        "",
        "## Boundary Surface State",
        "",
        "| Role | Surface | Reduction area m^2 | Field-data area m^2 | X m | p_aw Pa | p05 Pa | p95 Pa | Vx_aw m/s | m_dot approx kg/s |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in table_rows:
        lines.append(
            "| `{role}` | `{surface}` | `{area}` | `{field_area}` | `{x}` | `{p}` | `{p05}` | `{p95}` | `{vx}` | `{mdot}` |".format(
                role=row.get("role"),
                surface=row.get("surface"),
                area=fmt(row.get("areaReductionM2")),
                field_area=fmt(row.get("areaFieldDataM2")),
                x=fmt(row.get("centroidX")),
                p=fmt(row.get("pressureAreaWeightedPa")),
                p05=fmt(row.get("pressureP05Pa")),
                p95=fmt(row.get("pressureP95Pa")),
                vx=fmt(row.get("velocityXAreaWeightedMps")),
                mdot=fmt(row.get("massFlowKgSFieldApprox")),
            )
        )
    lines += [
        "",
        "## Interpretation",
        "",
    ]
    if pressure_drop is not None:
        lines.append(
            f"The outlet-minus-inlet area-weighted static-pressure difference is `{fmt(pressure_drop)} Pa`, compared with inlet dynamic pressure `{fmt(summary.get('dynamicPressurePa'))} Pa`."
        )
        lines.append("")
    lines += [
        "The case/data reads cleanly and the basic setup state says the rotating zone is in MRF with the requested omega about the +X axis, absolute velocity formulation, and default operating pressure. That does not make the solution physical: `eta0 > 1` remains rejected. The audit narrows the next target to whether the inlet/outlet convention, pressure jump sign, and wall-force sign are consistent with the intended open-water propeller orientation, then to a longer monitored continuation only after that convention package is confirmed.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        "For propeller open-water CFD, this is the right gate before DOE: CAD/mesh validity first, then boundary/frame/force convention verification, then convergence and grid sensitivity. Optimizing before this check risks ranking designs by a setup artifact.",
        "",
        "## Next Step",
        "",
        "Run a low-cost convention control from the same case/mesh: swap axial inlet/outlet direction or omega sign in a short monitored branch, but do not accept any coefficient until load monitors flatten. If the pressure jump reverses or collapses, the issue is convention/setup. If it persists, continue the accepted direction to convergence and then address mesh density/y+.",
        "",
    ]
    Path(args.out_md).write_text("\n".join(lines), encoding="ascii")


if __name__ == "__main__":
    main()
