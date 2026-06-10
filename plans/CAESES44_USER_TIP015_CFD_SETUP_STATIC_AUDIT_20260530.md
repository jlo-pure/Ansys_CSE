# CAESES TIP0.15 CFD Setup Static Audit - 2026-05-30

Status: `SETUP_AUDIT_NEXT_GATE_REQUIRED`

## Purpose

This audit records the non-solver setup findings after the current source-section, exported-surface orientation, and pressure-side handedness checks passed for the user-edited `TIP_PARAMETER=0.15` CAESES geometry.

## Geometry Gates Cleared

- Current source curve audit: `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_CURRENT_SOURCE_SECTION_AUDIT_20260530.md`
- Exported `blade_scaled` surface orientation audit: `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_SURFACE_SECTION_ORIENTATION_AUDIT_20260530.md`
- Pressure-side handedness audit: `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_PRESSURE_SIDE_HANDEDNESS_AUDIT_20260530.md`

The geometry is no longer the leading suspect for a simple pitch-loss or mirrored-blade failure. The exported surface has positive pitch sense across the sampled span and roughly `22.2-22.8 in` pitch over the main span.

## Domain And Boundary Setup

Current open-water domain evidence:

```text
C:\AI_projects\Ansys_CSE\openwater_domain_runs\caeses44_user_tip015_openwater_ztox_20260529_001\caeses44_15x23p_openwater_domain_summary.json
```

| Item | Value |
|---|---:|
| Prop diameter | `381.0 mm` |
| Upstream length | `1143.0 mm` = `3.0D` |
| Downstream length | `1524.0 mm` = `4.0D` |
| Outer radius | `1524.0 mm` = `4.0D` |
| Rotating-domain radius | `247.65 mm` = `0.65D` = `1.30R` |
| Rotating-domain half length | `228.6 mm` = `0.60D` |
| Source axis mapping | CAESES `+Z` to Fluent `+X` |

Industry-standard read: the farfield size is acceptable for a diagnostic open-water run, though downstream length is closer to a minimum than a final-validation domain. The rotating subdomain clearance is plausible for MRF. Domain blockage alone is not the first suspect, but it stays on the validation checklist.

## Solver Setup Observed

Current 350-iteration continuation:

```text
C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_cont100_from250_20260530_001\openprop_pyfluent_mrf_summary.json
```

| Item | Value |
|---|---|
| Inlet / outlet selection | min-X inlet, max-X outlet for `minus-x-to-plus-x` |
| Inlet velocity | `12.96416 m/s`, magnitude normal to inlet, absolute frame |
| Outlet | pressure outlet, `0 Pa` gauge |
| Farfield | symmetry |
| MRF axis | `+X`, origin `[0,0,0]` |
| Omega | `159.174027781883 rad/s` |
| Prop wall mode | moving wall, zero translational speed relative to adjacent cell zone |
| Viscous model | realizable k-epsilon, standard wall functions |
| Pressure / momentum | second-order pressure, first-order momentum |
| y+ p95 | `652.56` |

## Signed Coefficient Finding

The current result is not just "high KT." The signed fields matter:

| Quantity | Value |
|---|---:|
| Force X | `+18364.45 N` |
| Moment X | `-1498.78 N m` |
| Script expected thrust sign for `minus-x-to-plus-x` | `-X` |
| Thrust along expected direction | `-18364.45 N` |
| Raw KT from Fx | `+1.36043` |
| Expected-direction KT | `-1.36043` |
| Raw eta0 | `-0.99796` |
| Absolute eta0 | `+0.99796` |

The absolute-value coefficients are not valid pass/fail metrics for this branch because they hide the signed thrust/power inconsistency. Use `expectedDirectionKT`, raw signed torque, and the zero-omega drag direction when judging the next convention or setup run.

## Provenance Bug Fixed

`tools\invoke-openprop-pyfluent-mrf-smoke.ps1` had a wrapper-reporting bug: continuation runs launched from `--case-data`, but `openprop_pyfluent_mrf_run_summary.json` still printed the default `Mesh` parameter. The Fluent stdout proves the continuation chain read the current `346328`-cell CAESES case/data, not the stale default mesh, but the summary field was misleading.

Patch applied:

- add `InputMode`
- set `Mesh` to `null` for case/data continuations
- preserve `MeshRemotePath` and `CaseDataRemotePath` explicitly

PowerShell parse check passed after the patch.

## Decision

Reverse-flow zero-omega follow-up:

```text
C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_hubsplit_wallfn_reke_fo_zeroomega_revflow_fixedva_it50_20260530_001\openprop_pyfluent_mrf_summary.json
```

It produced `Fx=-5179.23 N`, `pressureFx=-5168.60 N`, `bladeFx=-3989.64 N`, and `hubFx=-1189.60 N` with `plus-x-to-minus-x` flow. That mirrors the default zero-omega control (`Fx=+4959.43 N` for `minus-x-to-plus-x`): zero omega follows the flow drag direction in both cases. The full-speed convention cases also stay on the corresponding drag-side sign, so the current branch behaves like a loaded braking/towed rotor under every tested flow/omega pairing.

The follow-up signed field postprocess audit is recorded in:

```text
C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_SIGNED_FIELD_POSTPROCESS_AUDIT_20260530.md
```

It confirms that boundary pressure/reference-frame setup is coherent, while internal axial planes show disk-region pressure collapse and axial slowdown/reversal tendency. The blade `0.50R-0.90R` band supplies about `10.90 kN` of the positive-X pressure force under the current `source +Z -> Fluent +X` mapping.

Do not start DOE/RSO. The next practical gate is a signed setup branch designed to remove remaining axial-convention ambiguity:

- report signed `KT`, signed shaft power, and expected-direction thrust prominently,
- keep the zero-omega control for each flow direction in every convention matrix,
- keep the flat-face/center-hole hub split in the report,
- keep using `5` cores for the current `346328`-cell mesh under the `floor(elements/60000)` rule,
- only treat absolute coefficients as secondary diagnostics,
- rebuild the same CAESES STEP once with `PropAxis negativez` (`source -Z -> Fluent +X`) and gate it before any CAESES DOE/RSO.
