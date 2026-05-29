# CAESES 4.4 15x23p Tip-Surface Radius Probe - 2026-05-28

## Purpose

Check whether the CAESES-native `FFeature::propellertip` object exposes a tip smoothing or max-radius control that can remove the singular tip edge while preserving the full 15x23p propeller geometry.

## Inputs

- Active visual/source propeller: `C:\ansys_projects\caeses44_propeller_15x23p_swept_skew030_view_20260528_001\propeller.fdb`
- Local API probe run: `C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_smoothing_api_probe_20260528_004`
- Remote API probe run: `C:\Users\ohara\codex_cse_runs\caeses_propeller_batch\caeses44_tip_smoothing_api_probe_20260528_004`
- Topology audits:
  - `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP_SURFACE_RADIUS_TOPOLOGY_AUDIT_20260528.csv`
  - `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_TIP_SURFACE_RADIUS_ABOVE1_TOPOLOGY_AUDIT_20260528.csv`

## CAESES API Findings

The tip surface object resolves as:

```text
|02_solid|tip|surface.getTypeName() -> FFeature::propellertip
```

Its supplier tree includes the source blade, radial function points, `propellertip`, and the hidden `|02_solid|tip|TIP_PARAMETER`.

The following direct member paths do not resolve as exposed scopes:

```text
|02_solid|tip|surface|factor
|02_solid|tip|surface|radius
```

The following feature commands were tested:

```text
|02_solid|tip|surface.setfactor(1.0) -> rejected
|02_solid|tip|surface.setFactor(1.0) -> rejected
|02_solid|tip|surface.setradius(0.98) -> accepted
|02_solid|tip|surface.setRadius(0.98) -> accepted
```

So CAESES 4.4 does expose a scriptable radius command on the `propellertip` feature, but not an exposed `factor` setter.

## Export Audit Results

| Case | Radius command | Valid | Faces | Edges | xMax mm | Min edge mm | Edges < 0.1 mm | Decision |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `swept_skew030_baseline` | none | true | 27 | 61 | 188.947 | 0.000 | 3 | Full prop but singular tip edge remains |
| `tip_surface_r0995` | 0.995 | true | 6 | 10 | 67.802 | 1.995 | 0 | Rejected: collapsed body, not a prop |
| `tip_surface_r0990` | 0.990 | true | 6 | 10 | 67.802 | 1.995 | 0 | Rejected: collapsed body, not a prop |
| `tip_surface_r0980` | 0.980 | true | 6 | 10 | 67.802 | 1.995 | 0 | Rejected: collapsed body, not a prop |
| `tip_surface_r1005` | 1.005 | true | 6 | 10 | 67.802 | 1.995 | 0 | Rejected: collapsed body, not a prop |
| `tip_surface_r1010` | 1.010 | true | 6 | 10 | 67.802 | 1.995 | 0 | Rejected: collapsed body, not a prop |

The `1.001` run did not export because CAESES hit the two-instance license limit during that batch. A later process check showed no leftover CAESES/CAESES_crt processes from the probe.

## Industry-Standard Decision

This is not a usable CFD or DOE repair knob. It removes the short-edge symptom only by collapsing the exported propeller into a 6-face, 10-edge body with `xMax=67.802 mm`, far inside the expected 15 inch diameter envelope. A geometry repair for a marine propeller study must preserve the full blade envelope, wetted area/loading, hub/blade continuity, and named surface handoff before it is allowed into mesh or MRF gates.

Do not use `|02_solid|tip|surface.setradius(...)` as a repair variable, DOE variable, or Ansys optimization parameter for this CAESES 4.4 sample.

## Next Step

Use the CAESES GUI object editor/type documentation on `|02_solid|tip|surface` and `|01_blade|blade` to confirm whether the documented second-level `Max. Radius Normalized` property has a hidden property name that headless command probing missed. If no such source-preserving control is exposed, replace the sample `propellertip` singular cap with a rounded or elliptical finite-tip feature built from the already extracted blade section curves, or perform the equivalent controlled Ansys Discovery/SpaceClaim repair and rerun topology, mesh, and short real-op MRF gates.
