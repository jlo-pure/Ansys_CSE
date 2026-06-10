# CAESES 4.4 Native Geometry Parameter Control - 2026-05-29

## Decision

Keep CAESES 4.4 as the geometry master and use the existing native propeller controls for the current 15x23P outboard propeller branch. Do not switch to downstream SpaceClaim/Discovery repair as the primary geometry path unless the CAESES feature-definition route fails.

Active source file:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb
```

The active source geometry is controlled by:

| Control | CAESES path | Current accepted value | Role |
|---|---|---:|---|
| Diameter/radius | `|00_parameters|RADIUS` | `190.5 mm` | 15 in prop diameter |
| Blade count | `|00_parameters|NOB` | `3` | 3-blade outboard prop |
| Hub ratio | `|00_parameters|RADIUS_HUB_NORMALIZED` | `0.30` | 4.5 in hub on 15 in diameter |
| Pitch | `|00_parameters|PITCH_DELTA` | `0.47855286751601` | Direct source-curve 23P at 0.70R |
| Skew | `|00_parameters|SKEW_TIP` | `0.30` | Swept-back marine planform |
| Rake | `|00_parameters|RAKE_TIP` | `0.15` | Backward tip rake control promoted into the main parameter block |
| Tip trim/gap | `|02_solid|tip|TIP_PARAMETER` | `0.05` | Native blade V-domain trim before the tip surface is built |
| Tip smoothing | `|00_parameters|TIP_SMOOTHING` | `0.15` | Project-local `propellertip` feature smoothing control |

These are the geometry knobs to preserve for Workbench/CAESES regeneration. Larger geometry experiments should be made by changing these controls or by editing the CAESES `propellertip` feature definition, not by patching a one-off STEP unless we explicitly choose a fallback repair path.

## Industry-Standard Check

The CAESES public propeller material supports this architecture:

- The conventional propeller sample lists nominal pitch, rake angle, skew angle, EAR, NOB, and rotation direction as typical propeller design parameters.
- The advanced propeller workflow trims the blade V-domain with a tip gap, then creates a Tip Surface with `Radius = 1` and a small `Max Tip Length`.
- The same workflow then creates a watertight propeller BRep and only after that connects to a CFD RANS solver and flow domain.
- CAESES' blade-tip blog says the propeller tip is a singular region, should close without warnings or tiny gaps, and the feature definition can be inspected and modified for special shapes.

This matches the intended CFD pipeline: parametric CAESES source geometry first, watertight STEP/BRep gate second, Fluent mesh/read-check third, then short monitored MRF before DOE/RSO.

References:

- `https://docs.caeses.com/samples/propeller/conventional-propeller/`
- `https://docs.caeses.com/tutorials/propeller/advanced-propeller-workflow/`
- `https://www.caeses.com/blog/2016/how-to-create-a-propeller-blade-tip/`

## Fresh Copy-Only Command Probe

Run:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_tip_native_getters_probe_20260529_001
```

The probe copied the active `.fdb` before opening it in headless CAESES. No GUI or Computer Use was used.

Results:

| Query | Result |
|---|---|
| `|02_solid|tip|surface.getTypeName()` | `"FFeature::propellertip"` |
| `|02_solid|tip|TIP_PARAMETER.getValue()` | `0.05` |
| `|00_parameters|TIP_SMOOTHING.getValue()` | `0.15` |
| `|00_parameters|RAKE_TIP.getValue()` | `0.15` |
| `|01_blade|blade.getTypeName()` | `"FGenericBlade"` |

Rejected callable commands on this actual CAESES 4.4 object:

```text
|02_solid|tip|surface.getdeltaradius()
|02_solid|tip|surface.gettiplength()
|02_solid|tip|surface.getrefupos1()
|02_solid|tip|surface.getrefupos2()
|02_solid|tip|surface.getdensehubtip()
|01_blade|blade.getradius()
```

Those command names exist in stored project history/type libraries, but CAESES 4.4 does not resolve them as callable getter paths on `|02_solid|tip|surface`. Treat them as implementation/history details, not usable operator knobs.

## Current Geometry Gate

The current native geometry is still the only tested source branch that passes the full solver-read mesh gate:

```text
plans\CAESES44_15X23P_NATIVE_CFD_READY_GEOMETRY_GATE_20260529.md
```

Accepted:

```text
TIP_PARAMETER = 0.05
TIP_SMOOTHING = 0.15
```

Rejected for CFD, despite cleaner CAD appearance:

```text
TIP_PARAMETER = 0.075
TIP_PARAMETER = 0.10
```

Reason: those larger tip-trim candidates failed Fluent solver-read mesh checks with tiny rotating-interior faces.

## Remaining Native Geometry Blocker

The current `propellertip` feature still ends each blade tip at a singular point, so the STEP topology audit reports three near-zero tip edges. This is a known source-topology caveat, not a parameter-readback failure.

Decoded project-local feature source still follows this pattern:

```text
point singularityPoint(ext1.getpos(ext1.getParameterAtRadius(radius)))
...
row.add(tmp1)
row.add(is)
row.add(tipMid)
row.add(singularityPoint)
```

`TIP_SMOOTHING` adds the `tipMid` control point and improves the local cap shape, but it does not remove the singular terminal point.

## Next Work

1. Keep the current active `.fdb` unchanged unless the user closes CAESES and asks for an in-place update.
2. Use current native parameters for the next CFD setup stabilization branch:
   - `RADIUS=190.5`
   - `NOB=3`
   - `RADIUS_HUB_NORMALIZED=0.30`
   - `PITCH_DELTA=0.47855286751601`
   - `SKEW_TIP=0.30`
   - `RAKE_TIP=0.15`
   - `TIP_PARAMETER=0.05`
   - `TIP_SMOOTHING=0.15`
3. Do not spend more time on `setdeltaradius` / `settiplength` console commands for this CAESES 4.4 project; they do not resolve on the current feature instance.
4. If a cleaner source tip is required before DOE, do it in `Feature Definitions > propellertip` with the CAESES Feature Definition Editor/debugger, then re-run topology, domain, mesh, and Fluent solver-read gates.
5. For immediate CFD progress, use the accepted native STEP/mesh branch and solve the Fluent setup issue before DOE/RSO:

```text
pyfluent_step_runs\caeses44_pitch23_ztox_fixfh_improve_mesh_20260529_001
```

Mesh cells: `358871`, so Fluent cores: `floor(358871 / 60000) = 5`, capped below the shared-host max of `12`.
