# CAESES 4.4 Native Workbench RAKE_TIP Regeneration Proof - 2026-05-29

## Status

Pass. A copied Workbench ACT bridge now drives the current native CAESES 15x23P propeller parameter set, including `RAKE_TIP`, and refreshes downstream ANSYS Geometry from the regenerated SAT.

Workbench bridge:

```text
C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj
```

Local evidence:

```text
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_act_bridge_prep_20260529_001
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001
```

## Bridge Preparation

Tool added:

```text
C:\AI_projects\Ansys_CSE\tools\invoke-caeses44-workbench-native-act-bridge-prep.ps1
```

The tool copies the known-good old CAESES ACT bridge, repoints `id_caeses_file` to the current native ACT `.fsc`, deletes the stale old CAESES Workbench parameter links, and lets the installed CAESES ACT update callback recreate parameters from the new `.fsc`.

Important `.fsc` correction:

```text
// CAESES Project C:/ansys_projects/caeses44_propeller_15x23p_native_act_prep_20260529_001/propeller.fdb
```

The CAESES 4.4 ACT extension parses that comment to copy the `.fdb` into the design-point active directory. A relative `propeller.fdb` comment is not reliable for Workbench batch.

## Current Workbench Parameter Map

After bridge prep, Workbench exposes 10 current CAESES inputs:

| Workbench parameter | CAESES parameter | Expression |
|---|---|---:|
| `P1` | `00_parameters|RADIUS` | `190.5` |
| `P2` | `00_parameters|NOB` | `3` |
| `P3` | `00_parameters|RADIUS_HUB_NORMALIZED` | `0.30` |
| `P4` | `02_solid|tip|TIP_PARAMETER` | `0.05` |
| `P5` | `00_parameters|CAMBER_VALUE` | `0.03` |
| `P6` | `00_parameters|CHORD_AT_HUB` | `0.32` |
| `P7` | `00_parameters|PITCH_DELTA` | `0.47855286751601` |
| `P8` | `00_parameters|SKEW_TIP` | `0.30` |
| `P9` | `00_parameters|RAKE_TIP` | `0.15` |
| `P10` | `00_parameters|TIP_SMOOTHING` | `0.15` |

`RAKE_TIP` uses ACT adapter:

```text
/id_geom_task3/ParameterAdapter16:ParameterAdapter16
```

The copied bridge still contains unparameterized stale adapter objects from the old seven-parameter project. The active Workbench parameter list is correct and should be the authoritative map.

## RAKE_TIP Proof

Probe command:

```text
.\tools\invoke-caeses44-workbench-param-regen-probe.ps1 `
  -RunId caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001 `
  -ProjectPath "C:\ansys_projects\caeses44_propeller_15x23p_native_act_bridge_20260529_001\CAESES44_PROPELLER_NATIVE_ACT_BRIDGE.wbpj" `
  -ParameterEntity "/Parameters/Parameter:P9" `
  -AdapterEntity "/id_geom_task3/ParameterAdapter16:ParameterAdapter16" `
  -VariantExpression "0.18" `
  -RestoreExpression "0.15" `
  -TimeoutSec 900
```

| Check | Result |
|---|---|
| Project opened in Workbench batch | pass |
| Target parameter | `P9 = CAESES :00_parameters|RAKE_TIP` |
| Original expression | `0.15` |
| Variant expression | `0.18` |
| CAESES adapter updated | pass, `variant_adapter_value_before_update=0.18` |
| Variant `.fsc` wrote `RAKE_TIP=0.18` | pass |
| Regenerated SAT changed | pass, `2752775` to `2747747` bytes and hash changed |
| Downstream ANSYS Geometry refreshed | pass |
| Restore expression | `0.15` |
| Restore `.fsc` wrote `RAKE_TIP=0.15` | pass |
| Restore SAT size matched baseline | pass, `2752775` bytes |
| Final save | pass |

Evidence files:

```text
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001\caeses44_workbench_param_regen_probe_report.txt
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001\variant_input.fsc
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001\restore_input.fsc
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001\baseline_propeller_final.sat
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001\variant_propeller_final.sat
C:\AI_projects\Ansys_CSE\workbench_runs\caeses44_15x23p_native_wb_p9_rake_regen_probe_20260529_001\restore_propeller_final.sat
```

## Industry-Standard Gate

This clears the geometry automation gate for CAESES-native DOE mechanics: Workbench can now set a native CAESES parameter, regenerate clean SAT, and refresh ANSYS Geometry. It does not clear CFD DOE/RSO yet. The Fluent baseline still fails the physics gate, so optimization ranking remains blocked until a physically plausible open-water baseline is recovered.

Next CFD-side gate: use this Workbench bridge only to generate controlled geometry variants or to inspect DesignXplorer mechanics. Do not launch a DOE/RSO solve campaign until the MRF load anomaly is resolved.
