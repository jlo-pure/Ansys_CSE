# CAESES 4.4 15x23p Source Tip Chain Probe - 2026-05-28

## Purpose

Check whether the CAESES 4.4 sample propeller has another upstream blade-radius target that can apply the documented `propellertip` guidance before the singular tip cap is generated.

## Evidence

- Decoded feature source: `scratch\caeses44_propellertip.fdf`.
- Prior source audit: `plans\CAESES44_15X23P_SOURCE_TIP_REPAIR_AUDIT_20260528.md`.
- Alternate-object probe run: `caeses_runs\caeses44_15x23p_src02blade_radius095_step_20260528_002`.

The installed `propellertip` feature creates a singular cap by building every control row to the same `singularityPoint`:

```text
double radius(1)
point singularityPoint(ext1.getpos(ext1.getParameterAtRadius(radius)))
...
row.add(tmp1)
row.add(is)
row.add(singularityPoint)
```

That explains the repeatable zero-edge signature in the CAESES STEP export.

## Alternate Radius Targets

The earlier source audit used the only confirmed `FGenericBlade` target:

```text
|01_blade|blade.setradius(...)
```

It changed the envelope but did not remove the zero-edge signature. The follow-up probe tried the downstream dependency-tree blade object:

```text
|02_solid|blade|blade.setradius(0.95)
```

CAESES rejected it:

```text
*** ERROR Command Control : failure [invalid expression "|02_solid|blade|blade.setradius(0.95)": Could not resolve command]
```

`|02_solid|blade|blade_scaled.setradius(0.95)` behaves the same way. These objects can contribute to the dependency tree but are not valid `setradius(...)` command targets in CAESES 4.4.

## Tooling Change

`tools\invoke-caeses44-propeller-batch-export.ps1` now accepts `-BladeRadiusObjectPath` for copy-only diagnostics and marks the run as failed when CAESES stdout contains a command-control error. This prevents a default or stale exported STEP from being mistaken for a valid modified geometry.

## Follow-Up Correction

Later copy-only `.fdb` inspection found the native CAESES tip-trim control:

```text
|02_solid|tip|TIP_PARAMETER
```

It is referenced by `blade_scaled.setvdomain([0, 1 - TIP_PARAMETER])`, so it is the intended native control for how far the source blade is trimmed before `propellertip` closes the end. The project-local `propellertip` source still sends every terminal row to one `singularityPoint`, so `TIP_PARAMETER` changes the visual tip and envelope but does not remove the three near-zero tip edges by itself.

Source-edit probes also showed the `propellertip` feature source is active when edited correctly: removing the generated version guard keeps a full baseline export, and redirecting the terminal row to an existing point keeps a full propeller. Finite per-row target experiments currently make the downstream BRep operation drop the blades, so the next attempt should be done in the CAESES Feature Definition Editor/debugger rather than as a blind SQL patch.

Evidence: `C:\AI_projects\Ansys_CSE\plans\CAESES44_15X23P_NATIVE_TIP_CONTROL_DEEP_DIVE_20260528.md`.

## Industry-Standard Decision

No simple CAESES 4.4 object-path radius command has been found that removes the sample `propellertip` singular cap while preserving the validated 15x23p baseline behavior. Do not proceed to DOE/RSO or longer CFD from these variants.

The next valid gate should remain CAESES-native first: edit/debug `Feature Definitions > propellertip` so it builds a finite rounded/elliptical cap that the downstream `|02_solid|blade|blade` BRep operation accepts, while preserving `TIP_PARAMETER` as the high-level trim knob. Start with topology-only audit; run BL2/0.15 mesh and short real-op MRF only if the zero-edge signature is removed or explicitly controlled and the envelope remains local to the accepted baseline.
