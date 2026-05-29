# CAESES 4.4 Native Tip Smoothing Parameter Probe - 2026-05-28

## Status

Status: `NATIVE_PARAMETERIZED_TIP_SMOOTHING_FOUND`

Inspectable CAESES project on the CFD PC:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb
```

This file is a copy of the current 15x23p CAESES propeller project. It does not modify the user-open active project.

## Source Check

CAESES' own propeller guidance supports a native blade-tip workflow. The CAESES tip feature is meant to close a singular blade-tip region cleanly, and the feature definition can be inspected and modified for special shapes. The newer Advanced Propeller Workflow also documents the same topology pattern: trim the blade surface in V to leave a gap, then create a Tip Surface with `Radius = 1` and `Max Tip Length = 0.01`.

Local CAESES 4.4 evidence:

- Installed feature: `C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\features\Blade Design\propellertip.fdf`
- Active model feature: `Feature Definitions > propellertip`
- Active tip object: `|02_solid|tip|surface`
- Prepared blade trim: `|02_solid|blade|blade_scaled.setvdomain([0, 1 - TIP_PARAMETER])`

## What Worked

The old CAESES 4.4 sample's `setdeltaradius` / `Max Tip Length` value is stored on `|02_solid|tip|surface`, but copy-only tests showed changing that database value directly did not alter the exported topology in this sample. The effective native path was to edit the CAESES feature definition itself.

The accepted feature edit preserves the existing singular close point but adds one extra cubic B-spline control point before it:

```text
double tipSmooth(smoothing)
point tipMid( singularityPoint + (is - singularityPoint) * tipSmooth )
row.add( tmp1 )
row.add( is )
row.add( tipMid )
row.add( singularityPoint )
bsplinesurface s( columns, nurbs.getUDegree(), 3 )
```

Then a visible top-level parameter was added:

```text
|00_parameters|TIP_SMOOTHING = 0.8
```

The feature instance also has a matching `smoothing` attribute, so the top-level parameter drives the native `propellertip` feature instead of being a disconnected note.

## Validation

Run directory:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_propellertip_attr_smoothing_probe_20260528_194227
```

STEP export passed for the parameterized feature:

```text
attr_param_0p8.stepBytes = 3958412
success = true
```

FreeCAD STEP topology audit compared the parameterized tip against the current baseline:

| Case | Faces | Edges | xMax mm | Edges < 0.1 mm | Min tip face area mm2 |
|---|---:|---:|---:|---:|---:|
| current_baseline | 27 | 61 | 188.9575 | 3 | 69.9038 |
| attr_param_0p8 | 27 | 61 | 188.9575 | 3 | 77.6158 |

Interpretation:

- The full-envelope propeller geometry is preserved.
- The downstream CAESES BRep chain accepts the edited native feature.
- The known three singular tip edges remain, which is expected for this closure style.
- The local tip-face area improves, so this is a real geometry change and a useful smoothing knob.

## Industry-Standard Gate

Do not go directly to DOE/RSO from this finding. The next proper gates are:

1. Open the inspectable `.fdb` in CAESES and visually confirm `TIP_SMOOTHING` behavior at values such as `0.4`, `0.8`, and `1.0`.
2. Export STEP from CAESES and run Ansys geometry import/repair stats.
3. Generate the BL2/0.15 mesh.
4. Run the short real operating point MRF smoke test before any long CFD or optimization.

The singular tip edges are not automatically disqualifying if Ansys meshing accepts the tip cleanly, but they must be verified before RSO.
