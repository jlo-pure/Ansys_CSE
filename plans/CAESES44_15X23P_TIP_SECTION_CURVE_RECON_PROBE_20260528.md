# CAESES 15x23p Tip Section-Curve Reconstruction Probe - 2026-05-28

## Status

- Status: **SECTION_CURVES_PASS_CAP_PREVIEW_PASS_PROP_INTEGRATION_BLOCKED**
- Source STEP: `caeses_runs\caeses44_15x23p_step_export_syntax_probe_20260527_024022\caeses_15x23p_final_exportStep.step`.
- Purpose: move from blind downstream trims/caps to a reconstruction based on the real inboard blade section curves near the singular CAESES `propellertip`.

## Tools Added

- `tools\build-caeses44-tip-section-curve-audit.py`
- `tools\build-caeses44-section-tip-loft-freecad.py`

The first script slices the prop just inboard of each degenerate tip point and exports section-curve evidence. The second builds finite terminal-loop cap previews from those inboard section loops.

## Section-Curve Audit

Artifacts:

- `plans\CAESES44_15X23P_TIP_SECTION_CURVE_AUDIT_20260528.json`
- `plans\CAESES44_15X23P_TIP_SECTION_CURVE_AUDIT_20260528.csv`
- `caeses_runs\caeses44_15x23p_tip_section_curves_20260528_001\tip_section_curves.step`

Result:

- Found the three repeated CAESES singular tip points.
- Sliced offsets: `0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0 mm` inboard from each tip.
- Every tested section loop closed by endpoint parity (`oddClusterCount=0`), so the blade has usable inboard section curves for a proper finite-tip rebuild.

This is the first positive source-geometry result after the failed simple `TIP_PARAMETER`, chord-tip, blade-radius, radial-trim, and local-cap branches.

## Finite Terminal-Loop Cap Preview

Artifacts:

- Sweep summary: `caeses_runs\caeses44_15x23p_section_tip_loft_cap_preview_sweep_20260528_001\section_tip_loft_cap_preview_sweep_summary.json`
- Sweep table: `plans\CAESES44_15X23P_SECTION_TIP_LOFT_CAP_PREVIEW_SWEEP_20260528.csv`
- Best fixed preview summary: `caeses_runs\caeses44_15x23p_section_tip_loft_cap_preview_bestfix_20260528_001\section_tip_loft_cap_preview_bestfix_summary.json`
- Best fixed preview table: `plans\CAESES44_15X23P_SECTION_TIP_LOFT_CAP_BESTFIX_20260528.csv`
- Best fixed preview STEP: `caeses_runs\caeses44_15x23p_section_tip_loft_cap_preview_bestfix_20260528_001\section_loft_o1_b0p05_s0p6.step`

Best standalone cap-preview settings:

- Inboard section offset: `1.0 mm`
- Terminal backoff from original singular tip: `0.05 mm`
- Terminal loop scale: `0.6`
- Resulting standalone preview: valid, `1` solid, `23` faces, `0` edges shorter than `0.1 mm`, minimum edge `0.3007687 mm`.

This validates the geometry idea: a finite terminal loop built from the real inboard section curve can avoid the zero-edge singularity.

## Prop Integration Attempt

Integrated candidate attempt:

- `caeses_runs\caeses44_15x23p_section_tip_loft_integrated_probe_20260528_001\section_tip_loft_integrated_summary.json`

Result:

- The FreeCAD cut/fuse path failed quickly with `ValueError('Null shape')`.
- No integrated prop STEP was accepted from this run.
- No topology, mesh, MRF, DOE, or RSO gate should use the cap-preview STEP as a prop candidate.

## Industry-Standard Decision

A valid propeller CFD repair must be an integrated watertight prop solid and must preserve the validated baseline thrust/torque behavior. The section curves and finite terminal-loop cap preview are useful source-geometry proof, but the current FreeCAD boolean integration is not robust enough to create the final prop repair.

Next gate: use the section-curve data in a CAD-native surface-replacement workflow, preferably Ansys Discovery/SpaceClaim or a direct CAESES feature replacement, to replace the singular `propellertip` with a rounded/elliptical finite tip. Then restart at:

1. Topology audit.
2. BL2/0.15 mesh gate.
3. Short real-op MRF sanity.
4. Only then consider continuation or DOE/RSO.
