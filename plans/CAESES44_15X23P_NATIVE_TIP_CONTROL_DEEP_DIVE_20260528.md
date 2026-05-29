# CAESES 4.4 15x23p Native Tip Control Deep Dive

Date: 2026-05-28

## Status

- Status: **NATIVE_CAESES_TIP_CONTROL_FOUND_BUT_NOT_TOPOLOGY_REPAIR**
- Active source project inspected copy-only: `C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_view_20260528_001\propeller.fdb`
- Primary evidence runs:
  - `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_parameter_native_sweep_20260528_185850`
  - `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tiptarget_expression_probe_20260528_185248`
  - `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tiptarget_micro_expression_probe_20260528_185532`
  - `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_stock_no_guard_single_20260528_184402`
  - `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_to_p1tmp_single_retry_20260528_185011`

## Key Finding

The CAESES model does have a native tip parameter:

```text
|02_solid|tip|TIP_PARAMETER
```

In the `.fdb`, `TIP_PARAMETER` is referenced directly by:

```text
|02_solid|blade|blade_scaled.setvdomain [0, 1 - TIP_PARAMETER]
```

That means it trims the source blade surface before the project-local `propellertip` feature fills the end. This is the native CAESES knob the GUI exposes for the tip setup.

## What It Does

The copy-only `TIP_PARAMETER` sweep exported valid STEP geometry for `0.010` through `0.150`. Values change the tip shape and envelope, but the stock CAESES `propellertip` feature still creates a singular terminal point.

| Case | Faces / edges | xMax mm | Edges < 0.1 mm | Decision |
|---|---:|---:|---:|---|
| `TIP_PARAMETER=0.000` | fragmented import | up to `190.819` | many | Reject: fragmented STEP objects |
| `TIP_PARAMETER=0.010` | `27 / 61` | `190.403` | `6` | Reject: worsens short edges |
| `TIP_PARAMETER=0.025` | `27 / 61` | `189.740` | `6` | Reject: worsens short edges |
| `TIP_PARAMETER=0.050` | `27 / 61` | `188.958` | `3` | Current visual baseline |
| `TIP_PARAMETER=0.075` | `27 / 61` | `189.957` | `3` | Visual option only |
| `TIP_PARAMETER=0.100` | `27 / 61` | `190.868` | `3` | Meshable earlier, but failed MRF sanity |
| `TIP_PARAMETER=0.150` | `27 / 61` | `192.309` | `3` | Visual option only; envelope moves outward |

The zero/near-zero edges are at the three blade-tip singular points, not the hub. The current topology audit finds them near `z ~= 41 mm` at the blade tips.

## Source Feature Evidence

The project-local feature definition is `Feature Definitions > propellertip`. The decoded source builds every cap row to a single point:

```text
point singularityPoint(ext1.getpos(ext1.getParameterAtRadius(radius)))
...
row.add(tmp1)
row.add(is)
row.add(singularityPoint)
```

That explains the three repeated near-zero tip edges after STEP export.

Direct feature-source probes show the CAESES-native source path is real:

- Removing the generated version-check guard only (`stockNoGuard`) still exports the full baseline STEP.
- Replacing the terminal point with an existing point (`p1tmp`) still exports a full propeller, proving source edits are active.
- Adding a new finite per-row target based on `tmp1` exports only the hub body (`xMax=67.802 mm`), meaning the downstream `FBrep blade/final` construction rejects that altered cap surface.
- Adding the new member to `setdefinitionsandmembersv3` is not enough; the BRep operation chain still drops the blades for the finite-ring target.

## Hidden Command Evidence

The `.fdb` contains additional stored commands such as `setdeltaradius`, `settiplength`, and `setrefupos1/2`, but CAESES 4.4 rejects those from the console path for `|02_solid|tip|surface`. Direct SQL changes to `setdeltaradius` and `setdensehubtip` did not improve exported topology in the cases that ran.

## Industry-Standard Decision

Keep the geometry-source work inside CAESES, but do not promote `TIP_PARAMETER` alone into DOE/RSO. In a propeller CFD workflow, the next geometry must pass all of these gates before Fluent optimization:

1. CAESES-native full-prop STEP export preserves the 15x23p envelope.
2. Tip singular/near-zero edge count is removed or knowingly handled by a documented mesh strategy.
3. BL2/0.15 or better mesh passes without tiny-face or invalid-interface warnings.
4. Short real-op MRF smoke returns coefficients in the accepted baseline order of magnitude before any long convergence, DOE, or RSO.

## Next Native CAESES Step

Use the CAESES Feature Definition Editor, not blind downstream STEP repair, for the next attempt:

1. Open `Feature Definitions > propellertip`.
2. Use the debugger/editor to create a finite rounded cap that remains acceptable to the downstream `|02_solid|blade|blade` BRep operation chain.
3. Keep `TIP_PARAMETER` as the high-level tip-length/trim knob.
4. After saving the `.fdb`, run a copy-only STEP topology audit before any mesh or CFD.

Do not edit the active `.fdb` while it is open in CAESES. Ask the user to close CAESES first if applying a source-feature change to the same project file.
