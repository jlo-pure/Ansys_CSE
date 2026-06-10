# CAESES 4.4 Native Propeller Tip Source Probe - 2026-05-29

## Decision

Keep the current CAESES 4.4 project as the native geometry master:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb
```

The usable native geometry knobs are still:

| Control | Current value | Status |
|---|---:|---|
| `RADIUS` | `190.5` | accepted |
| `NOB` | `3` | accepted |
| `RADIUS_HUB_NORMALIZED` | `0.30` | accepted |
| `PITCH_DELTA` | `0.47855286751601` | accepted, 23P at 0.70R |
| `SKEW_TIP` | `0.30` | accepted |
| `RAKE_TIP` | `0.15` | accepted |
| `TIP_PARAMETER` | `0.05` | accepted by Fluent solver-read mesh gate |
| `TIP_SMOOTHING` | `0.15` | accepted by Fluent solver-read mesh gate |

Do not promote `setdeltaradius`, `settiplength`, or pseudo-collapsed-edge BRep flags as user-facing knobs for this CAESES 4.4 sample. They either do not resolve from CAESES command scripts or break the export/BRep path.

## Industry-Standard Check

The CAESES public guidance supports the workflow shape we are using:

- CAESES Generic Blade exposes rake, skew, and pitch distributions as normal propeller design functions.
- CAESES Advanced Propeller Workflow trims the blade V-domain, creates a Tip Surface, builds a watertight propeller BRep, then connects to a CFD RANS solver and flow domain.
- CAESES' blade-tip note says the propeller tip is a singular region, must close without tiny gaps or warnings, and the feature definition can be inspected and modified for special shapes.

That means the right gate order remains: native CAESES source parameters, full-prop STEP/BRep topology, Ansys/Fluent mesh read-check, short monitored MRF, then DOE/RSO only after the baseline physics are valid.

References:

```text
https://docs.caeses.com/tutorials/propeller/generic-blade/
https://docs.caeses.com/tutorials/propeller/advanced-propeller-workflow/
https://www.caeses.com/blog/2016/how-to-create-a-propeller-blade-tip/
```

## Probe Evidence

Primary run:

```text
C:\AI_projects\Ansys_CSE\caeses_runs\caeses44_propellertip_source_probe_20260529_terminal_is_001
```

Tools added:

```text
C:\AI_projects\Ansys_CSE\tools\patch-caeses-fdb-propellertip-source.py
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-propellertip-source-probe.ps1
```

### Current Reference

`current_smooth_reference` exports the full propeller:

| Metric | Value |
|---|---:|
| solids | `1` |
| faces | `27` |
| edges | `61` |
| `xMax` | `189.0237 mm` |
| min edge length | `0.0 mm` |
| edges `< 0.1 mm` | `3` |
| min tip face area | `66.98 mm2` |

This is the known accepted native branch: it has three singular tip edges, but Fluent can mesh and solver-read it without the tiny-face failure seen in larger `TIP_PARAMETER` variants.

### Finite Terminal Ring Source Edits

Finite terminal-ring edits to `Feature Definitions > propellertip` removed the zero-edge signature on the single-blade sheet, but the final BRep chain dropped the blades:

| Case | Single/blade-all result | Final full-prop result |
|---|---|---|
| `terminal_tipmid_s015` | cleaner blade sheets | hub-only final |
| `terminal_is_e001` | `minTipEdgeLengthMm = 0.4099`, no `<0.1 mm` tip edges | hub-only final |
| `terminal_is_e0025` | cleaner blade sheets | hub-only final |
| `terminal_is_e005` | cleaner blade sheets | hub-only final |

Interpretation: the native source edit is active, but the downstream CAESES BRep solid/intersection chain requires a closed/singular-style tip surface or a more complete cap construction. A finite open terminal ring is not enough.

### BRep Close / Repair Probes

Rejected native BRep-operation probes:

| Probe | Result |
|---|---|
| close planar holes on single blade BRep | final remains unusable or hub-only |
| close non-planar holes on single blade BRep | final remains unusable or hub-only |
| close planar/non-planar holes on final BRep | final STEP exports as zero bytes |
| add-source pseudo-collapsed-edge repair | all tested STEP exports are zero bytes |

These are not acceptable native repair paths.

### Stored Tip-Length Commands

The `.fdb` stores `setdeltaradius(0.01)` on `|02_solid|tip|surface`, which resembles the newer workflow's `Max Tip Length = 0.01`. However, CAESES 4.4 rejects command-script calls such as:

```text
|02_solid|tip|surface.setdeltaradius(0.02)
```

The batch probe exported geometry only after reporting `Could not resolve command`, so those outputs are unchanged fallback exports and must not be accepted as delta-radius variants.

## Current Path

Use the current native parameters for the next Fluent stabilization branch. The remaining perfect-tip cleanup is a deeper CAESES Feature Definition/BRep construction task, not a simple missing parameter.

If we decide to keep pushing the native tip topology before CFD, the next attempt should be in the CAESES Feature Definition Editor/debugger: build a genuinely closed finite cap surface that the existing `|02_solid|blade|blade` and `|02_solid|final` BRep operation chains accept. Do not edit the active `.fdb` while the user has it open.
