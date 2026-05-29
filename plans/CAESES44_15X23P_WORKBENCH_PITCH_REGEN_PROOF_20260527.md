# CAESES 4.4 15x23p Workbench Pitch Regeneration Proof

## Scope

This proof checks whether the target 15x23p Workbench bridge can drive the CAESES pitch knob through a Workbench parameter, regenerate geometry, refresh the downstream ANSYS Geometry cell, and restore the original target setting.

Project:

`C:\ansys_projects\caeses44_propeller_15x23p_act_bridge_20260527_0127\CAESES44_PROPELLER_ACT_SETFILE.wbpj`

Run folder:

`workbench_runs\caeses44_15x23p_workbench_p6_pitch_regen_probe_20260527_0207`

## Result

| Check | Result |
| --- | --- |
| Workbench project opened in batch | pass |
| Target parameter | `P6 = CAESES :00_parameters|PITCH_DELTA` |
| Original expression | `0.225918` |
| Variant expression | `0.245918` |
| CAESES adapter updated | pass, `variant_adapter_value_before_update=0.245918` |
| ANSYS Geometry refreshed from regenerated SAT | pass |
| Variant SAT changed | pass, `2880944` to `2775470` bytes and hash changed |
| Restore expression | `0.225918` |
| Restore SAT size matched baseline | pass |
| Final save | pass |

## Evidence Files

- `workbench_runs\caeses44_15x23p_workbench_p6_pitch_regen_probe_20260527_0207\caeses44_workbench_param_regen_probe_report.txt`
- `workbench_runs\caeses44_15x23p_workbench_p6_pitch_regen_probe_20260527_0207\variant_input.fsc`
- `workbench_runs\caeses44_15x23p_workbench_p6_pitch_regen_probe_20260527_0207\restore_input.fsc`
- `workbench_runs\caeses44_15x23p_workbench_p6_pitch_regen_probe_20260527_0207\variant_propeller_final.sat`
- `workbench_runs\caeses44_15x23p_workbench_p6_pitch_regen_probe_20260527_0207\restore_propeller_final.sat`

## Industry Gate

This clears the first industry-aligned geometry loop for DOE: Workbench can drive a CAESES propeller design variable and refresh ANSYS Geometry from regenerated clean SAT. The next gate is not a CFD DOE yet. The next gate is to preserve or create explicit blade and hub wall partitions/named selections through the ANSYS geometry and meshing path, because previous Fluent branches failed or were rejected when prop walls were collapsed into broad fallback zones.
