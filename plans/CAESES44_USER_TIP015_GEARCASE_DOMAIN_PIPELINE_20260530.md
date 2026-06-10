# CAESES44 User TIP0.15 Gearcase Domain Pipeline - 2026-05-30

## Decision

`GEARCASE_DOMAIN_PIPELINE_STATIC_READY`.

The open-water domain pipeline now has an opt-in path for a CAESES-exported stationary gearcase/fairing STEP while preserving the existing prop-only behavior.

## Tool Changes

- `tools\build-caeses44-openwater-domain-freecad.py`
  - accepts optional `--gearcase-step`;
  - aligns the gearcase STEP with `--gearcase-axis same|x|z|negativez`;
  - subtracts the gearcase from `stationary_fluid`;
  - records `gearcaseCompound`, `gearcaseRotorIntersection`, and `gearcaseRegionMode`;
  - fails fast in `stationary_only` mode if the gearcase intersects the rotating MRF cylinder;
  - supports `cut_both` mode for explicit stationary-wall-in-rotating-region experiments, flagged with a warning.
- `tools\build-caeses44-openwater-domain.ps1`
  - exposes `-GearcaseStep`, `-GearcaseAxis`, `-GearcaseRegionMode`, `-GearcaseOverlapTolMm3`, and `-IncludeGearcaseSolid`.
- `tools\build-caeses44-wall-partition-label-step-freecad.py`
  - can require/find an included `gearcase_solid` object and export a diagnostic `gearcase_wall` label surface when detached label export is requested.

## Industry-Standard Sanity Check

The default branch is intentionally strict: a stationary gearcase should not be silently left inside a rotating MRF fluid zone. If the CAESES fairing overlaps the rotor cylinder, either reduce/move the rotor region so the fairing is outside it, or deliberately use `cut_both` and set the resulting gearcase cutout wall with stationary/absolute wall treatment before any coefficient can be trusted.

This is static pipeline readiness only. It does not prove a physical gearcase geometry, Fluent wall-zone recovery, wall-function quality, or coefficient validity.

## Acceptance Gate Before Solve

1. Export a CAESES-native gearcase/fairing STEP from the same `.fdb` branch as the propeller STEP.
2. Run the domain builder with `-GearcaseStep` and `-GearcaseRegionMode StationaryOnly` first.
3. If the overlap gate fails, fix the CAESES geometry or MRF envelope before choosing `CutBoth`.
4. Run wall partition labeling with `-GearcaseRequired` when an included gearcase reference body is present.
5. Run Fluent import/mesh and verify separate prop and gearcase wall zones before MRF.
6. Keep DOE/RSO blocked until load reporting separates rotating prop torque from stationary gearcase system force.
