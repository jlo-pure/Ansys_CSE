# CAESES44 Current Branch Blade/Pressure Diagnostic

Status: `CURRENT_BRANCH_BLADE_SECTION_PRESSURE_FIELD_DIAGNOSTIC_BLOCKED_PRESSURE_DOMINATED_OUTLET_FIELD`

## Key Evidence

- Prop KT/KQ/eta0: `3.65828117529` / `0.129877876675` / `6.02128388193`.
- KT ratio to accepted reference: `21.6637930511`; KQ ratio: `0.62969618614`.
- Prop axial load pressure fraction: `0.999451424274`.
- Blade-only KT: `2.84044111997`; blade KT ratio to accepted: `16.820666769`.
- Hub axial force share: `0.223558555543` of prop Fx; hub torque is `5.77313835995 N m`.
- Gearcase Fx is `33886.255537 N` and remains excluded from prop coefficients.
- Outlet reverse flow max area: `63.8 %`.

## Decision

For an open-water propeller baseline, separated load accounting is necessary but not sufficient. Because the prop-only blade surface already has impossible KT and eta0 while force is almost entirely pressure load, the next standard-practice gate is a bounded pressure-reference/outlet/surface-force audit from the saved checkpoint, not a longer MRF continuation or DOE/RSO.

## Next Gate

`bounded_fluent_surface_pressure_reference_probe`

Build/run a narrow Fluent case-data extractor against the saved initializer case/data that reads only: pressure reference, inlet/outlet/farfield static pressure, blade/hub/gearcase pressure and viscous X forces, and outlet reverse-flow summaries. Avoid broad wall-field postprocess and do not run more iterations.
