# CAESES 15x23p Pitch23 Tip Repair Reference Package - 2026-05-29

## Decision

The active repaired-pitch CAESES STEP still has the singular `propellertip` topology: one valid solid with 27 faces, 61 edges, and 3 edges shorter than 0.1 mm. The source-side reference data was regenerated from the current pitch23 geometry so a Discovery/SpaceClaim finite-tip repair can target the actual baseline, not the older pre-pitch-repair STEP.

Industry-standard decision: this is a CAD repair reference package only. Do not solve or optimize the standalone cap preview. A repaired propeller STEP must first pass topology, open-water domain, mesh, wall-treatment, and short MRF sanity gates.

## Evidence

- Topology: `edgesLt0p1=3`, `minEdgeLengthMm=0.0`, `solids=1`, `faces=27`, `edges=61`.
- Tip section curves: 27 station rows across 3 tips; the 1.0 mm inboard section has 3 closed-loop rows and remains the preferred repair reference offset.
- Finite cap preview: `section_loft_o1_b0p05_s0p6` has `minEdgeLengthMm=1.7266170493050685` and `edgesLt0p1=0`. It is reference geometry only.

## Current Reference Files

- Source STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_pitch_delta_inplace_20260529_001\propeller_15x23p_pitch23_direct_curve.step`
- Section curves STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_pitch23_tip_section_repair_refs_20260529_001\pitch23_tip_section_curves.step`
- Cap preview STEP: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_pitch23_tip_section_repair_refs_20260529_001\cap_preview\section_loft_o1_b0p05_s0p6.step`
- Topology CSV/JSON: `CAESES44_15X23P_PITCH23_TIP_TOPOLOGY_AUDIT_20260529.*`
- Section CSV/JSON: `CAESES44_15X23P_PITCH23_TIP_SECTION_CURVE_AUDIT_20260529.*`
- Cap CSV: `CAESES44_15X23P_PITCH23_SECTION_TIP_LOFT_CAP_PREVIEW_20260529.csv`

## Next Gate

Build a current finite-tip handoff project from these pitch23 references, repair only the three collapsed blade tips in Ansys Discovery or SpaceClaim, export `geometry\caeses44_15x23p_finite_tip_repaired_prop.step`, then run the repaired-step topology gate before any Fluent run.
