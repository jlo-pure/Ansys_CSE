# CAESES 4.4 to ANSYS ACT Integration Architecture - 2026-05-29

## Decision

Use the installed CAESES 4.4 Workbench ACT app as the primary ANSYS integration path, but refresh it around the current native propeller model before using it for optimization.

A custom ACT extension is a fallback only if the old CAESES ACT app cannot expose the current parameter set reliably. If a fallback is needed, keep it thin: launch `CAESES_crt.exe`, generate `.fsc`, export SAT/STEP, push the regenerated CAD into the downstream Workbench Geometry cell, and map Workbench parameters/results. Do not reimplement CAESES geometry logic in ACT.

## Current Integration Evidence

Installed on the CFD host:

| Item | Evidence |
|---|---|
| CAESES Workbench ACT extension | `C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\ansys\CAESES_WB_App.wbex`, `530152` bytes |
| CAESES TurboGrid ACT extension | `C:\Program Files (x86)\FRIENDSHIP-SYSTEMS\CAESES\etc\ansys\CAESES_TurboGrid_Engine.wbex`, `530152` bytes |
| Workbench transfer type | `C:\Program Files\ANSYS Inc\v252\Addins\ACT\bin\Win64\TransferTypeDirectPropertyAccessList.xml` includes `FEMSetup`, `MatML31`, and `TurboGeometry` |
| ACT 2025 R2 compatibility patch | Recorded in `plans\OPENPROP_TO_ANSYS_PROP_CFD_WORKFLOW.md` and `AGENTS.md` |
| Workbench CAESES regen proof | `plans\CAESES44_15X23P_WORKBENCH_PITCH_REGEN_PROOF_20260527.md` |
| Current native `RAKE_TIP` regen proof | `plans\CAESES44_15X23P_NATIVE_WORKBENCH_RAKE_REGEN_PROOF_20260529.md` |

The important prior proof is that Workbench P6 (`CAESES :00_parameters|PITCH_DELTA`) changed a CAESES value, CAESES regenerated a different SAT, ANSYS Geometry refreshed, then the original value was restored and the project saved cleanly.

## Current Parameter State

The current best source has the correct native FParameters and now has a copy-first ACT-prep branch with CAESES-readable design-variable flags and bounds.

Current native source:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb
```

ACT-prep copy:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_act_prep_20260529_001\propeller.fdb
```

Current accepted values:

| Parameter | Value | Optimization use |
|---|---:|---|
| `RADIUS` | `190.5` | fixed for 15 in diameter |
| `NOB` | `3` | fixed for current baseline |
| `RADIUS_HUB_NORMALIZED` | `0.30` | fixed for 4.5 in hub |
| `PITCH_DELTA` | `0.47855286751601` | design variable, bounded narrowly first |
| `CHORD_AT_HUB` | `0.32` | design variable |
| `CAMBER_VALUE` | `0.03` | design variable |
| `SKEW_TIP` | `0.30` | design variable |
| `RAKE_TIP` | `0.15` | design variable |
| `TIP_PARAMETER` | `0.05` | fixed until tip topology is solved |
| `TIP_SMOOTHING` | `0.15` | fixed or guarded robustness variable |

`plans\CAESES44_15X23P_NATIVE_ACT_PREP_20260529.md` records the copy-first preparation. CAESES command readback confirms the intended six variables return `isDesignVariable() = true` with lower/upper bounds. The low-level SQLite `DESIGNVARIABLES` table remains empty and is not the acceptance gate for this CAESES 4.4 parameter flag; use direct CAESES readback and Workbench ACT parameter exposure instead.

## Stale Template Warning

Do not use the old DOE template as the current optimization source without refreshing it.

Old template:

```text
C:\ansys_projects\caeses44_propeller_15x23p_doe_screening_20260527_1255\CAESES44_PROPELLER_15X23P_DOE_SCREENING.wbpj
```

It maps only the old seven parameters:

| Workbench parameter | CAESES parameter | Old baseline |
|---|---|---:|
| P1 | `CAMBER_VALUE` | `0.03` |
| P2 | `RADIUS` | `190.5` |
| P3 | `NOB` | `3` |
| P4 | `RADIUS_HUB_NORMALIZED` | `0.3` |
| P5 | `CHORD_AT_HUB` | `0.32` |
| P6 | `PITCH_DELTA` | `0.225918` |
| P7 | `SKEW_TIP` | `0.2` |

It does not contain the current 23P pitch value, the current `SKEW_TIP=0.30`, or the added `RAKE_TIP` and `TIP_SMOOTHING` controls.

## Recommended Architecture

Use CAESES as the geometry master and Workbench as the parameter/automation host:

1. Use the copy-first ACT-prep project from the current accepted `.fdb`.
2. Keep the current native FParameters promoted to CAESES design variables with conservative bounds.
3. Configure the export scope to write SAT with `exportSat` for Workbench named-selection transfer.
4. Also keep a STEP export from the same CAESES source for the PyFluent/open-water meshing route, because STEP has been cleaner for direct Fluent geometry work.
5. Export a fresh `.fsc` from CAESES and load it into a copied Workbench ACT bridge project.
6. Prove Workbench can drive one newly added parameter, preferably `RAKE_TIP` first because the user can visually inspect it.
7. Prove downstream ANSYS Geometry refreshes and the exported SAT/STEP changes.
8. Only after the CFD baseline is physically plausible should DesignXplorer/optiSLang DOE or RSO be used for ranking.

## Initial Bounds

Use tight bounds for the first proof so topology changes are not confused with ACT integration bugs:

| Parameter | Baseline | First proof low | First proof high | Notes |
|---|---:|---:|---:|---|
| `PITCH_DELTA` | `0.47855286751601` | `0.45855` | `0.49855` | preserves near-23P family |
| `CHORD_AT_HUB` | `0.32` | `0.28` | `0.38` | check hub/blade intersection |
| `CAMBER_VALUE` | `0.03` | `0.02` | `0.04` | modest hydrofoil shape change |
| `SKEW_TIP` | `0.30` | `0.20` | `0.40` | marine-prop sweep control |
| `RAKE_TIP` | `0.15` | `0.10` | `0.22` | visually clear, likely safe first proof |
| `TIP_SMOOTHING` | `0.15` | `0.10` | `0.15` | keep upper bound at current accepted solver-read value |

Keep `RADIUS`, `NOB`, `RADIUS_HUB_NORMALIZED`, and `TIP_PARAMETER` fixed for the first Workbench proof.

## Industry-Standard Gate

The optimization workflow should be staged, not jumped straight to RSO:

1. Parameter readback: CAESES source values and Workbench parameters match exactly.
2. CAD gate: exported SAT/STEP is full propeller geometry with stable named surfaces.
3. Mesh gate: Fluent reads and checks the mesh; cores follow `floor(elements / 60000)`, capped at `12`.
4. Solver gate: short MRF setup smoke has valid wall selection, mass imbalance, and monitors.
5. Physics gate: converged open-water baseline has physically possible `KT`, `KQ`, and `eta0`.
6. DOE gate: single-factor perturbations behave plausibly before DOE/RSO.
7. Validation gate: best candidates rerun on finer mesh and, ideally, checked against OpenProp/Wageningen-style expectations at the actual operating point.

Current project status blocks gates 5-7 because the accepted 400-iteration Fluent branch still has nonphysical high load. The ACT bridge can be prepared now, but CFD ranking should wait.

## Current Native Bridge

Current native Workbench bridge:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj
```

The bridge exposes the current 10-parameter CAESES input set. `RAKE_TIP` is `P9` and has a passed regeneration proof from `0.15` to `0.18` and back to `0.15`.

## Next Action

Keep this bridge as the current Workbench/DesignXplorer mechanics project, but do not start DOE/RSO solves until the Fluent baseline physics gate is fixed. The next useful Workbench-only step is a small design-point table with no solve execution, just to verify that several CAESES-native parameters can regenerate geometry and restore cleanly.

Ask the user to close the CAESES project before any in-place `.fdb` edit. Copy-only preparation does not require closing the active GUI file.
