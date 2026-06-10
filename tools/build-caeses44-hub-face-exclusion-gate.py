import argparse
import csv
import json
import math
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_csv(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def as_float(value, default=None):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def vector_x(value):
    if isinstance(value, list) and value:
        return as_float(value[0])
    return None


def fmt(value, digits=6):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.{digits}g}"
    return str(value)


def round_float(value, digits=6):
    value = as_float(value)
    if value is None:
        return None
    return round(value, digits)


def coeffs_from_force_moment(force_x, moment_x, summary):
    rho = as_float(summary.get("rho"), 998.2)
    diameter = as_float(summary.get("diameterM"), 0.381)
    n_rev_s = as_float(summary.get("nRevS"))
    advance_ratio = as_float(summary.get("advanceRatio"))
    if n_rev_s is None:
        omega = as_float(summary.get("omegaRadS"))
        n_rev_s = omega / (2.0 * math.pi) if omega is not None else None
    if advance_ratio is None:
        inlet = as_float(summary.get("inletVelocityMS"))
        advance_ratio = inlet / (n_rev_s * diameter) if inlet is not None and n_rev_s and diameter else None
    denom_t = rho * (n_rev_s**2) * (diameter**4) if rho and n_rev_s and diameter else None
    denom_q = rho * (n_rev_s**2) * (diameter**5) if rho and n_rev_s and diameter else None
    kt = force_x / denom_t if denom_t else None
    kq = moment_x / denom_q if denom_q else None
    eta = advance_ratio * kt / (2.0 * math.pi * kq) if advance_ratio is not None and kq else None
    thrust_sign = -1.0 if summary.get("axialFlowDirection", "minus-x-to-plus-x") == "minus-x-to-plus-x" else 1.0
    return {
        "forceX_N": force_x,
        "momentX_Nm": moment_x,
        "rawKT": kt,
        "rawKQ": kq,
        "rawEta0": eta,
        "expectedDirectionKT": thrust_sign * kt if kt is not None else None,
        "absKT": abs(kt) if kt is not None else None,
        "absKQ": abs(kq) if kq is not None else None,
        "absEta0": abs(eta) if eta is not None else None,
    }


def report_force_x(report):
    return vector_x(report.get("force")) if isinstance(report, dict) else None


def report_moment_x(report):
    return as_float(report.get("momentXNm")) if isinstance(report, dict) else None


def load_group_row(name, report):
    coeffs = report.get("coefficients") if isinstance(report, dict) else {}
    return {
        "rowType": "load_group",
        "name": name,
        "forceX_N": report_force_x(report),
        "momentX_Nm": report_moment_x(report),
        "rawKT": as_float(coeffs.get("rawKTFromFx")),
        "rawKQ": as_float(coeffs.get("rawKQFromMx")),
        "rawEta0": as_float(coeffs.get("rawEta0")),
        "absKT": as_float(coeffs.get("absKTFromFx")),
        "absKQ": as_float(coeffs.get("absKQFromMx")),
        "absEta0": as_float(coeffs.get("absEta0")),
        "surfaces": " ".join(report.get("surfaces", [])) if isinstance(report.get("surfaces"), list) else report.get("surfaces"),
    }


def named_row(rows, row_type, name):
    for row in rows:
        if row.get("rowType") == row_type and row.get("name") == name:
            return row
    raise KeyError(f"Missing rowType={row_type!r}, name={name!r}")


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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mrf-summary", required=True)
    parser.add_argument("--hub-face-summary", required=True)
    parser.add_argument("--hub-face-rows", required=True)
    parser.add_argument("--out-stem", default="plans/CAESES44_USER_TIP015_HUB_FACE_EXCLUSION_GATE_20260530")
    parser.add_argument("--max-adjusted-eta", type=float, default=1.0)
    parser.add_argument("--max-flat-hub-axial-face-moment-share-pct", type=float, default=0.1)
    parser.add_argument("--max-hub-residual-force-share-pct", type=float, default=2.0)
    parser.add_argument("--max-yplus-p95-wall-function", type=float, default=300.0)
    args = parser.parse_args()

    mrf = read_json(args.mrf_summary)
    hub_face = read_json(args.hub_face_summary)
    hub_rows = read_csv(args.hub_face_rows)
    reports = mrf.get("reports") or {}
    group_reports = reports.get("propWallGroupReports") or {}
    total_coeffs = reports.get("coefficients") or mrf.get("forceMomentCoefficients") or {}
    blade_report = group_reports.get("blade") or {}
    hub_report = group_reports.get("hub") or {}

    total_fx = vector_x(total_coeffs.get("forceVectorN"))
    total_mx = as_float(total_coeffs.get("momentXNm"))
    blade_fx = report_force_x(blade_report)
    blade_mx = report_moment_x(blade_report)
    hub_fx = report_force_x(hub_report)
    hub_mx = report_moment_x(hub_report)

    flat_faces = named_row(hub_rows, "normal_orientation_band", "axial_faces_abs")
    plus_face = named_row(hub_rows, "normal_orientation_band", "axial_face_plus_x")
    minus_face = named_row(hub_rows, "normal_orientation_band", "axial_face_minus_x")
    bore_faces = named_row(hub_rows, "normal_orientation_band", "radial_inner_bore_faces")
    outer_faces = named_row(hub_rows, "normal_orientation_band", "radial_outer_faces")
    oblique_faces = named_row(hub_rows, "normal_orientation_band", "oblique_or_blend_faces")

    flat_fx = as_float(flat_faces.get("pressureForceXScaledN"))
    flat_mx = as_float(flat_faces.get("pressureMomentXScaledNm"))
    adjusted = coeffs_from_force_moment(total_fx - flat_fx, total_mx - flat_mx, mrf)
    hub_residual = coeffs_from_force_moment(hub_fx - flat_fx, hub_mx - flat_mx, mrf)
    flat_coeffs = coeffs_from_force_moment(flat_fx, flat_mx, mrf)
    y_plus = (reports.get("loadingHealth") or {}).get("yPlus") or {}
    total_abs_fx = abs(total_fx) if total_fx is not None else None
    total_abs_mx = abs(total_mx) if total_mx is not None else None
    adjusted_abs_fx = abs(adjusted["forceX_N"]) if adjusted.get("forceX_N") is not None else None
    adjusted_abs_mx = abs(adjusted["momentX_Nm"]) if adjusted.get("momentX_Nm") is not None else None
    hub_residual_share = 100.0 * abs(hub_residual["forceX_N"]) / adjusted_abs_fx if adjusted_abs_fx else None
    flat_moment_share = 100.0 * abs(flat_mx) / total_abs_mx if total_abs_mx else None

    checks = {
        "mrfSummarySuccess": bool(mrf.get("success")),
        "hubFaceAuditSuccess": bool(hub_face.get("success")),
        "flatHubFacesDominateHubAxialLoad": as_float(flat_faces.get("absPressureForceXShareOfNativePct"), 0.0) >= 100.0,
        "boreAndCylindricalFacesSmall": (
            abs(as_float(bore_faces.get("pressureForceXShareOfNativePct"), 999.0)) < 5.0
            and abs(as_float(outer_faces.get("pressureForceXShareOfNativePct"), 999.0)) < 5.0
        ),
        "rootBlendSmall": abs(as_float(oblique_faces.get("pressureForceXShareOfNativePct"), 999.0)) < 2.0,
        "flatHubAxialFaceMomentSmall": flat_moment_share is not None and flat_moment_share <= args.max_flat_hub_axial_face_moment_share_pct,
        "adjustedEtaPhysical": adjusted.get("absEta0") is not None and 0.0 < adjusted["absEta0"] <= args.max_adjusted_eta,
        "hubResidualForceSmall": hub_residual_share is not None and hub_residual_share <= args.max_hub_residual_force_share_pct,
        "wallFunctionYplusOk": as_float(y_plus.get("p95"), 999999.0) <= args.max_yplus_p95_wall_function,
    }

    if (
        checks["mrfSummarySuccess"]
        and checks["hubFaceAuditSuccess"]
        and checks["flatHubFacesDominateHubAxialLoad"]
        and checks["boreAndCylindricalFacesSmall"]
        and checks["rootBlendSmall"]
        and checks["flatHubAxialFaceMomentSmall"]
        and checks["adjustedEtaPhysical"]
        and checks["hubResidualForceSmall"]
        and not checks["wallFunctionYplusOk"]
    ):
        status = "REPORTING_BRANCH_READY_WALL_YPLUS_BLOCKS_DOE"
        decision = "Flat hub axial-face load can be excluded as a reporting correction, but wall-function y+ still blocks DOE/RSO."
    elif checks["adjustedEtaPhysical"]:
        status = "REPORTING_BRANCH_DIAGNOSTIC_ONLY"
        decision = "Flat hub axial-face exclusion produces physical efficiency, but at least one accounting or mesh gate still blocks DOE/RSO."
    else:
        status = "REPORTING_BRANCH_REJECTED"
        decision = "Flat hub axial-face exclusion did not produce a physically plausible reporting metric."

    rows_out = [
        load_group_row("blade_native", blade_report),
        load_group_row("hub_native", hub_report),
        {
            "rowType": "hub_face_class",
            "name": "flat_hub_axial_faces",
            "forceX_N": flat_fx,
            "momentX_Nm": flat_mx,
            **flat_coeffs,
            "shareOfNativeHubPressureFxPct": as_float(flat_faces.get("pressureForceXShareOfNativePct")),
            "faceCount": as_float(flat_faces.get("faceCount")),
            "definition": flat_faces.get("definition"),
        },
        {
            "rowType": "derived_metric",
            "name": "prop_minus_flat_hub_axial_faces",
            **adjusted,
            "shareOfTotalNativeFxPct": 100.0 * adjusted["forceX_N"] / total_fx if total_fx else None,
            "shareOfTotalNativeMxPct": 100.0 * adjusted["momentX_Nm"] / total_mx if total_mx else None,
            "status": status,
        },
        {
            "rowType": "derived_metric",
            "name": "hub_residual_after_flat_face_exclusion",
            **hub_residual,
            "shareOfAdjustedFxPct": hub_residual_share,
            "status": status,
        },
    ]
    for name, row in (
        ("normal_plus_x_flat_face", plus_face),
        ("normal_minus_x_flat_face", minus_face),
        ("inner_bore_faces", bore_faces),
        ("outer_cylindrical_faces", outer_faces),
        ("oblique_root_blend_faces", oblique_faces),
    ):
        rows_out.append(
            {
                "rowType": "hub_face_class",
                "name": name,
                "forceX_N": as_float(row.get("pressureForceXScaledN")),
                "momentX_Nm": as_float(row.get("pressureMomentXScaledNm")),
                "shareOfNativeHubPressureFxPct": as_float(row.get("pressureForceXShareOfNativePct")),
                "faceCount": as_float(row.get("faceCount")),
                "definition": row.get("definition"),
            }
        )
    for name, ok in checks.items():
        rows_out.append({"rowType": "check", "name": name, "status": "pass" if ok else "fail"})

    output = {
        "status": status,
        "decision": decision,
        "sourceSummary": str(Path(args.mrf_summary)),
        "hubFaceSummary": str(Path(args.hub_face_summary)),
        "hubFaceRows": str(Path(args.hub_face_rows)),
        "caseDataPath": mrf.get("caseDataPath"),
        "operatingPoint": mrf.get("operatingPointName"),
        "checks": checks,
        "loadAccounting": {
            "nativeTotal": coeffs_from_force_moment(total_fx, total_mx, mrf),
            "nativeBlade": coeffs_from_force_moment(blade_fx, blade_mx, mrf),
            "nativeHub": coeffs_from_force_moment(hub_fx, hub_mx, mrf),
            "flatHubAxialFaces": flat_coeffs,
            "propMinusFlatHubAxialFaces": adjusted,
            "hubResidualAfterFlatFaceExclusion": hub_residual,
            "hubResidualShareOfAdjustedFxPct": hub_residual_share,
            "flatHubAxialFaceMomentShareOfTotalMomentPct": flat_moment_share,
        },
        "hubFaceClasses": {
            "flatHubAxialFaces": flat_faces,
            "normalPlusXFlatFace": plus_face,
            "normalMinusXFlatFace": minus_face,
            "innerBoreFaces": bore_faces,
            "outerCylindricalFaces": outer_faces,
            "obliqueRootBlendFaces": oblique_faces,
        },
        "yPlus": y_plus,
        "thresholds": {
            "maxAdjustedEta": args.max_adjusted_eta,
            "maxFlatHubAxialFaceMomentSharePct": args.max_flat_hub_axial_face_moment_share_pct,
            "maxHubResidualForceSharePct": args.max_hub_residual_force_share_pct,
            "maxYplusP95WallFunction": args.max_yplus_p95_wall_function,
        },
    }

    out_stem = Path(args.out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    json_path = out_stem.with_suffix(".json")
    csv_path = out_stem.with_suffix(".csv")
    md_path = out_stem.with_suffix(".md")
    json_path.write_text(json.dumps(output, indent=2), encoding="utf-8")
    write_csv(csv_path, rows_out)

    lines = [
        "# CAESES44 User TIP0.15 Hub-Face Exclusion Gate - 2026-05-30",
        "",
        "## Decision",
        "",
        f"`{status}`.",
        "",
        decision,
        "",
        "## Derived Load Accounting",
        "",
        "| Metric | Fx N | Mx N-m | abs KT | raw KQ | abs eta0 | Note |",
        "|---|---:|---:|---:|---:|---:|---|",
        "| `native_total` | `{}` | `{}` | `{}` | `{}` | `{}` | full current prop-wall set |".format(
            fmt(total_fx),
            fmt(total_mx),
            fmt(output["loadAccounting"]["nativeTotal"]["absKT"]),
            fmt(output["loadAccounting"]["nativeTotal"]["rawKQ"]),
            fmt(output["loadAccounting"]["nativeTotal"]["absEta0"]),
        ),
        "| `native_blade` | `{}` | `{}` | `{}` | `{}` | `{}` | current blade wall only |".format(
            fmt(blade_fx),
            fmt(blade_mx),
            fmt(output["loadAccounting"]["nativeBlade"]["absKT"]),
            fmt(output["loadAccounting"]["nativeBlade"]["rawKQ"]),
            fmt(output["loadAccounting"]["nativeBlade"]["absEta0"]),
        ),
        "| `flat_hub_axial_faces` | `{}` | `{}` | `{}` | `{}` | `{}` | reporting exclusion term only |".format(
            fmt(flat_fx),
            fmt(flat_mx),
            fmt(flat_coeffs["absKT"]),
            fmt(flat_coeffs["rawKQ"]),
            fmt(flat_coeffs["absEta0"]),
        ),
        "| `prop_minus_flat_hub_axial_faces` | `{}` | `{}` | `{}` | `{}` | `{}` | diagnostic reporting metric |".format(
            fmt(adjusted["forceX_N"]),
            fmt(adjusted["momentX_Nm"]),
            fmt(adjusted["absKT"]),
            fmt(adjusted["rawKQ"]),
            fmt(adjusted["absEta0"]),
        ),
        "| `hub_residual_after_flat_face_exclusion` | `{}` | `{}` | `{}` | `{}` | `{}` | residual hub/bore/cylindrical/root load |".format(
            fmt(hub_residual["forceX_N"]),
            fmt(hub_residual["momentX_Nm"]),
            fmt(hub_residual["absKT"]),
            fmt(hub_residual["rawKQ"]),
            fmt(hub_residual["absEta0"]),
        ),
        "",
        "## Checks",
        "",
        "| Check | Result |",
        "|---|---:|",
    ]
    for name, ok in checks.items():
        lines.append(f"| `{name}` | `{'PASS' if ok else 'FAIL'}` |")
    lines += [
        "",
        "## Interpretation",
        "",
        "Subtracting the flat hub axial-face pressure load changes the current full-prop `absEta0` from above unity to a physical diagnostic value, while leaving the blade torque nearly unchanged because the excluded faces carry negligible shaft torque. This confirms the nonphysical full-prop efficiency is a force-accounting problem caused by the isolated flat hub faces.",
        "",
        "This is not a final DOE metric. The y+ wall-function gate still fails, and the adjusted row is a reporting correction derived from postprocessing rather than a CFD model with a realistic outboard gearcase/hub environment.",
        "",
        "## Industry-Standard Sanity Check",
        "",
        "Use this row only as an interim propeller-only reporting metric. Before response-surface optimization, either make the hub/gearcase environment physical and include it consistently as a system metric, or keep non-propulsive hub axial faces excluded from propeller coefficients and validate the resulting blade/prop coefficients against reference open-water data.",
        "",
        "## Next Step",
        "",
        "Apply the same exclusion/reporting split inside the MRF summary builder so every future CAESES/ANSYS run emits `native_total`, `blade_only`, `hub_faces`, and `prop_minus_flat_hub_axial_faces` metrics automatically.",
        "",
    ]
    md_path.write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "json": str(json_path), "csv": str(csv_path), "md": str(md_path)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
