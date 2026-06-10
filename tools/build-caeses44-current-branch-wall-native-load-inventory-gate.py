import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLANS = ROOT / "plans"
POST_ROOT = ROOT / "pyfluent_postprocess_runs"
OUT_STEM = PLANS / "CAESES44_CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_GATE_20260604"
PRESSURE_SUMMARY = POST_ROOT / "caeses44_current_branch_pressure_reference_probe_lowomega_growth_20260604_001" / "caeses44_pressure_reference_probe_summary.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path and Path(path).exists() else {}


def latest_summary():
    candidates = sorted(
        POST_ROOT.glob("caeses44_current_branch_*wall*load*inventory*/caeses44_wall_native_load_inventory_summary.json"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    return candidates[0] if candidates else None


def as_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.12g}"
    return str(value)


def write_csv(path, rows):
    fields = ["rowType", "name", "status", "value", "limit", "note"]
    with path.open("w", encoding="ascii", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def known_surfaces(pressure_summary):
    groups = pressure_summary.get("surfaceGroups") or {}
    known = set()
    for surfaces in groups.values():
        known.update(str(surface) for surface in surfaces or [])
    return known


def main():
    summary_path = latest_summary()
    summary = read_json(summary_path)
    pressure_summary = read_json(PRESSURE_SUMMARY)
    pressure_groups = pressure_summary.get("surfaceGroups") or {}
    known = known_surfaces(pressure_summary)
    rows = summary.get("rows") or []
    top = list(summary.get("topAbsPressureForceRows") or rows[:20])
    totals = summary.get("totals") or {}
    by_class = summary.get("byClass") or {}
    prop_pressure_fx = as_float(((pressure_summary.get("reductions") or {}).get("prop_coefficient") or {}).get("pressureForceN", [None])[0])
    gearcase_pressure_fx = as_float(((pressure_summary.get("reductions") or {}).get("gearcase") or {}).get("pressureForceN", [None])[0])
    prop_abs = abs(prop_pressure_fx) if prop_pressure_fx is not None else None
    unknown_top = [row for row in top if row.get("surface") not in known]
    unknown_max = max((as_float(row.get("absPressureForceXN")) or 0.0 for row in unknown_top), default=0.0)
    unknown_max_share = unknown_max / prop_abs if prop_abs else None
    selected_count = int(summary.get("selectedWallCount") or 0)
    timeout_or_missing = not summary or not bool(summary.get("success"))
    unclassified_significant = unknown_max_share is not None and unknown_max_share > 0.05

    if timeout_or_missing:
        status = "CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_MISSING_OR_FAILED"
        next_gate = "narrow_wall_native_load_inventory"
        next_command = (
            "Rerun the native wall-load inventory on a narrower include token set around prop, gearcase, and rotor/stator "
            "cap/shadow walls. Do not run solver iterations."
        )
        decision = "No successful native wall-load inventory summary was found."
    elif unclassified_significant:
        status = "CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_BLOCKED_UNCLASSIFIED_PRESSURE_LOAD"
        next_gate = "classify_or_exclude_unclassified_pressure_walls"
        next_command = (
            "Classify the top unclassified pressure-load wall zones as physical wetted wall, cap/interface artifact, "
            "or wall-label error; then rerun the no-iteration load inventory and pressure-reference gate."
        )
        decision = (
            "The native wall inventory found unclassified numbered/cap walls with axial pressure load above 5% of "
            "the prop pressure load. Do not continue convergence until these surfaces are classified or excluded."
        )
    else:
        status = "CURRENT_BRANCH_WALL_NATIVE_LOAD_INVENTORY_REVIEW_PRESSURE_DOMAIN"
        next_gate = "pressure_domain_interface_coupling_or_numerics_audit"
        next_command = (
            "The selected wall-load accounting is not dominated by unclassified wall surfaces. Audit interior/interface "
            "coupling, pressure outlet/farfield treatment, and conservative pressure-velocity controls before another solve."
        )
        decision = (
            "The native wall inventory did not identify a large unclassified wall-load accounting error. The blocker "
            "remains the multi-MPa pressure field itself."
        )

    gate_rows = [
        {
            "rowType": "input",
            "name": "wall_native_load_inventory",
            "status": "found" if summary_path else "missing",
            "value": str(summary_path or ""),
            "limit": "fresh no-iteration native reduction inventory",
            "note": "Uses Fluent native per-wall reductions only; no face-field extraction.",
        },
        {
            "rowType": "scope",
            "name": "selected_wall_count",
            "status": "evidence" if selected_count else "missing",
            "value": selected_count,
            "limit": "selected suspicious wall zones",
            "note": f"Known pressure-summary groups: {json.dumps(pressure_groups, sort_keys=True)}",
        },
        {
            "rowType": "load",
            "name": "known_prop_and_gearcase_pressure_fx",
            "status": "evidence",
            "value": f"prop={fmt(prop_pressure_fx)} N; gearcase={fmt(gearcase_pressure_fx)} N",
            "limit": "used as classification reference",
            "note": "Prop-only KT/KQ/eta stays scoped to prop surfaces; gearcase remains installed-load reporting.",
        },
        {
            "rowType": "load",
            "name": "unclassified_top_pressure_fx",
            "status": "blocked" if unclassified_significant else "pass",
            "value": f"maxAbs={fmt(unknown_max)} N; shareOfPropAbs={fmt(unknown_max_share)}",
            "limit": "<=5% of prop pressure Fx unless classified",
            "note": "Large unclassified cap/interface pressure loads can corrupt installed-load interpretation.",
        },
        {
            "rowType": "load",
            "name": "selected_wall_pressure_totals",
            "status": "evidence",
            "value": f"sumFx={fmt(as_float(totals.get('pressureForceXN')))}, absSumFx={fmt(as_float(totals.get('absPressureForceXN')))}",
            "limit": "inventory evidence",
            "note": f"By class: {json.dumps(by_class, sort_keys=True)}",
        },
        {
            "rowType": "next_gate",
            "name": next_gate,
            "status": "current",
            "value": next_command,
            "limit": "before more solver iterations",
            "note": decision,
        },
    ]
    for index, row in enumerate(top[:12], start=1):
        gate_rows.append(
            {
                "rowType": "top_wall",
                "name": f"top_{index}_{row.get('surface')}",
                "status": "known" if row.get("surface") in known else "unclassified",
                "value": (
                    f"class={row.get('class')}; pressureFx={fmt(as_float(row.get('pressureForceXN')))} N; "
                    f"area={fmt(as_float(row.get('areaM2')))} m2; wallMotion={row.get('wallMotion')}"
                ),
                "limit": "ranked by abs axial pressure force",
                "note": "Top native Fluent per-wall pressure-load contributor.",
            }
        )

    output = {
        "status": status,
        "summaryPath": str(summary_path or ""),
        "pressureSummaryPath": str(PRESSURE_SUMMARY),
        "selectedWallCount": selected_count,
        "knownSurfaces": sorted(known),
        "topUnclassifiedAbsPressureForceXN": unknown_max,
        "topUnclassifiedShareOfPropAbsPressureFx": unknown_max_share,
        "propPressureForceXN": prop_pressure_fx,
        "gearcasePressureForceXN": gearcase_pressure_fx,
        "totals": totals,
        "byClass": by_class,
        "nextGate": next_gate,
        "nextCommand": next_command,
        "decision": decision,
        "rows": gate_rows,
    }

    PLANS.mkdir(parents=True, exist_ok=True)
    OUT_STEM.with_suffix(".json").write_text(json.dumps(output, indent=2), encoding="ascii")
    write_csv(OUT_STEM.with_suffix(".csv"), gate_rows)
    lines = [
        "# CAESES44 Current Branch Wall Native Load Inventory Gate - 2026-06-04",
        "",
        f"Status: `{status}`",
        "",
        "## Decision",
        "",
        decision,
        "",
        "## Key Evidence",
        "",
        f"- Summary: `{summary_path or ''}`",
        f"- Selected wall count: `{selected_count}`",
        f"- Prop / gearcase pressure Fx: `{fmt(prop_pressure_fx)}` / `{fmt(gearcase_pressure_fx)} N`",
        f"- Top unclassified abs pressure Fx: `{fmt(unknown_max)} N`",
        f"- Top unclassified share of prop abs pressure Fx: `{fmt(unknown_max_share)}`",
        "",
        "## Top Walls",
        "",
        "| Surface | Class | Pressure Fx N | Area m2 | Wall motion |",
        "|---|---:|---:|---:|---|",
    ]
    for row in top[:12]:
        lines.append(
            f"| `{row.get('surface')}` | `{row.get('class')}` | `{fmt(as_float(row.get('pressureForceXN')))}` | `{fmt(as_float(row.get('areaM2')))}` | `{row.get('wallMotion')}` |"
        )
    lines.extend(["", "## Next Gate", "", f"`{next_gate}`", "", next_command, ""])
    OUT_STEM.with_suffix(".md").write_text("\n".join(lines), encoding="ascii")
    print(json.dumps({"status": status, "nextGate": next_gate, "md": str(OUT_STEM.with_suffix(".md"))}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
