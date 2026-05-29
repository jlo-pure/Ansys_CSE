# OpenProp OP0057 Interface-Overlap Audit

## Decision

Stop transient sector extensions from the current mesh. The probe shows full-area non-overlap child zones on all three rotor/stator sliding pairs and pressure jumps on the same scale as the wall-lobe delta. Repair the interface or switch geometry route before any DOE/RSO work.

DOE/RSO remains blocked.

## Key Metrics

- Rotor/stator pairs with non-overlap: `3` of `3`
- Max parent-interface pressure jump: `3033.32 Pa`
- Latest wall-lobe pressure delta: `2918.47 Pa`
- Pressure-jump / wall-lobe-delta ratio: `1.039`
- Max non-overlap area vs average parent-interface area: `200.00%`

## Check Summary

| Check | Status | Finding |
|---|---|---|
| probe_execution | pass | The interface-overlap probe read the 1560-degree case/data and exited without advancing the transient solution. |
| rotor_stator_nonoverlap | fail | All three rotor/stator sliding-interface pairs have non-overlap child zones; the child-zone areas are essentially the full parent-interface areas on both sides. |
| nonoverlap_field_availability | review | Fluent exposes the non-overlap child zones to reductions, but PyFluent field data is unavailable on those child surfaces. |
| interface_pressure_jump | fail | The one-sided rotor/stator interface pressure jumps are the same scale as the 50-90%R wall-lobe pressure delta. |
| wall_lobe_alignment | fail | The highest wall-lobe pressure-delta bin lies inside the rotating-interface 50-90%R angular coverage, while the non-overlap centroids sit at the same radial band on the rotating side. |
| sector_periodic_interfaces | pass | The sector-periodic interfaces remain matching; the active blocker is the rotor/stator sliding interface, not the periodic pair itself. |
| next_cfd_action | fail | The current STEP/Fluent sector path is diagnostic-useful but not optimization-ready. |

## Recommended Next Step

Do not run another transient sector from this mesh. Rebuild or repair the rotor/stator sliding interface so the rotating and stationary interface zones actually overlap, then rerun the exact-phase second-order validation. If the sector interface remains ambiguous, switch to a full 360-degree sliding mesh or the native BladeEditor/TurboGrid route before DOE/RSO.

## Probe Files

- `pyfluent_mrf_runs/openprop_interface_overlap_probe_op0057_second_order_1560_20260526_1720/openprop_interface_overlap_probe_summary.json`
- `pyfluent_mrf_runs/openprop_interface_overlap_probe_op0057_second_order_1560_20260526_1720/openprop_interface_overlap_probe_pair_rows.csv`
- `pyfluent_mrf_runs/openprop_interface_overlap_probe_op0057_second_order_1560_20260526_1720/openprop_interface_overlap_probe_surface_rows.csv`
- `pyfluent_mrf_runs/openprop_interface_overlap_probe_op0057_second_order_1560_20260526_1720/openprop_interface_overlap_probe_angular_rows.csv`
