# CAESES44 TIP0.15 Gearcase Pre-Edit Application Aid - 2026-05-30

Status: `GEARCASE_PREEDIT_APPLICATION_AID_READY_MANUAL_APPLY_ONLY`

## Purpose

This is a copy/paste aid for the remaining CAESES 4.4 manual edit. It does not automatically mutate `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`; use one block at a time in CAESES after visually confirming the current model state.

## Source Authority

- Active source: `C:\ansys_projects\caeses44_propeller_15x23p_tip014_smooth020_20260529_001\propeller.fdb`
- Do not open for this branch: `C:\caeses\propeller.fdb`
- Required object path: `|02_solid|gearcase_final`
- Required wall identity: `gearcase_wall`
- Current branch operator sheet: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_GEARCASE_OPERATOR_20260531.md`

Aid file:

`C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-preedit-application-aid.fsc`

Feature create-function source:

`C:\AI_projects\Ansys_CSE\tools\caeses44-gearcase-final-feature-create-function.fsc`

## Block A - Missing Parameters Only

Use this only if the three gearcase parameters are absent. If they already exist, skip to Block B.

```featurescript
// Paste these only if the three parameters do not already exist.
// Prefer doing this while the 00_parameters scope is selected in CAESES.
parameter GEARCASE_NOSE_LENGTH(142.875)
parameter GEARCASE_TIP_RADIUS(5.0)
parameter GEARCASE_BLEND_LENGTH(7.5)
```

## Block B - Existing Parameter Baseline Reset

Use this after the parameters exist to restore the current accepted baseline values.

```featurescript
// Paste these when the parameters already exist and should be reset to the baseline.
|00_parameters|GEARCASE_NOSE_LENGTH.setValue(142.875)
|00_parameters|GEARCASE_TIP_RADIUS.setValue(5.0)
|00_parameters|GEARCASE_BLEND_LENGTH.setValue(7.5)
```

## Block C - Readback After Feature Instance Creation

Use this after `GearcaseNoseConeBrep` is created as a persistent instance and exposed as `|02_solid|gearcase_final`.

```featurescript
// Paste after the feature instance exists and has been updated.
echo("CODEX_GEARCASE_AID|RADIUS")
|00_parameters|RADIUS.getValue()
echo("CODEX_GEARCASE_AID|RADIUS_HUB_NORMALIZED")
|00_parameters|RADIUS_HUB_NORMALIZED.getValue()
echo("CODEX_GEARCASE_AID|TIP_PARAMETER")
|02_solid|tip|TIP_PARAMETER.getValue()
echo("CODEX_GEARCASE_AID|GEARCASE_NOSE_LENGTH")
|00_parameters|GEARCASE_NOSE_LENGTH.getValue()
echo("CODEX_GEARCASE_AID|GEARCASE_TIP_RADIUS")
|00_parameters|GEARCASE_TIP_RADIUS.getValue()
echo("CODEX_GEARCASE_AID|GEARCASE_BLEND_LENGTH")
|00_parameters|GEARCASE_BLEND_LENGTH.getValue()
echo("CODEX_GEARCASE_AID|gearcase_final_type")
|02_solid|gearcase_final.getTypeName()
echo("CODEX_GEARCASE_AID|gearcase_final_suppliers")
|02_solid|gearcase_final.getSuppliers(true)
```

## Block D - Export After Visual Acceptance

Use this only after the geometry looks correct and the object path is valid.

```featurescript
// Paste only after visual/topology acceptance and successful readback.
// STEP is for direct Fluent/PyFluent gates; SAT is for the Workbench ACT named-selection path.
|02_solid|gearcase_final.exportStep("gearcase_final.step")
|02_solid|gearcase_final.exportSat("gearcase_final.sat")
```

## Block E - Geometry Contract Reminder

This block is intentionally limited to echoed reminders and already-supported readback style. Final proof comes from the post-save STEP/SAT shape gate.

```featurescript
// Manual geometry contract; no unsupported CAESES introspection commands are used here.
// Visually confirm these before saving the production branch:
// 1. root_close/root_cap_surface covers the center bore at the upstream hub face.
// 2. root_cyl/root_cyl_surface creates a short 57.15 mm hub-radius shoulder over the flat face.
// 3. gearcase_final remains separate from |02_solid|final and carries gearcase_wall identity.
echo("CODEX_GEARCASE_AID|geometry_contract|axisymmetric_outboard_nose_cap")
echo("CODEX_GEARCASE_AID|geometry_contract|hub_bore_probe_radius_mm=25.7175")
echo("CODEX_GEARCASE_AID|geometry_contract|required_root_coverage_radius_mm=51.435")
```

## Manual Geometry Acceptance

| Item | Required evidence |
|---|---|
| Center bore closure | Root disk covers the visible hub-center bore. |
| Flat hub face coverage | Hub-radius shoulder covers the flat face before the smooth nose begins. |
| Object separation | `gearcase_final` remains separate from `|02_solid|final`. |
| Wall identity | `gearcase_wall` is applied to the final BRep patches/body. |
| Automated post-save gate | Shape gate checks `hubBoreProbeRadiusMm=25.7175` and root coverage `51.435 mm`. |

## Scaffold Audit

| Mechanism | Status |
|---|---:|
| `root_close` / `root_cap_surface` | `PASS` |
| `root_cyl` / `root_cyl_surface` | `PASS` |
| four-patch `gearcase_sfi` BRep solid | `PASS` |
| `wallColor` applied to BReps | `PASS` |

## Feature Exposure Checklist

| Item | Required setting | Evidence |
|---|---|---|
| Instance mode | `Create Feature` persistent instance | CAESES feature instances update when inputs change. |
| Accessible result | `gearcase_final` accessible | Object-path probes and export scopes must see the BRep. |
| Type provider | `gearcase_final` | The feature should integrate as the BRep result object. |
| Workbench export | `exportSat` scope | CAESES ACT help says SAT preserves colors as named selections. |

## Verified Syntax Boundary

| Item | Evidence | Decision |
|---|---|---|
| CAESES Help/Features/Basic_Types.html | parameter c(a+b) proves parameter name(expression) feature-script syntax. | safe missing-parameter bootstrap block, with manual duplicate-name guard |
| existing ACT/no-solve FSC traces | Workbench-generated and project templates use \|path\|PARAM.setValue(value). | baseline-reset block for parameters that already exist |
| CAESES Help/Features/Creating_a_Feature.html | persistent Feature Definition instances are the common reusable path. | GearcaseNoseConeBrep remains a persistent object under 02_solid |
| CAESES Help/Features/Creating_a_Feature.html | feature attributes can remain accessible outside the feature, and a type provider lets the feature integrate as the result object type. | gearcase_final must stay accessible and should be the type provider for the production object |
| CAESES Help/Integrations/ANSYS_ACT_App.html | ACT bridge expects design variables plus exportSat scopes; colors transfer as named selections. | SAT remains the Workbench ACT path; STEP remains the direct Fluent diagnostic path |

## Risk Controls

- Do not run the entire aid as a blind batch script.
- Create missing parameters only after confirming they are absent.
- Keep `|02_solid|gearcase_final` separate from `|02_solid|hub` and `|02_solid|final`.
- Create a persistent feature instance; do not use transient Execute Definition for production.
- Keep `gearcase_final` accessible and use it as type provider when available.
- Save and close CAESES before the guarded Codex probe.

## Post-Save Probe

```powershell
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-current-branch-postgearcase-pipeline.ps1 -PassThru
```

## Industry Decision

Keep CAESES 4.4 as the geometry master. Add the outboard nose cone as a native, separately named stationary gearcase_wall BRep/solid; keep prop coefficients and shaft torque scoped to rotating propeller walls.
