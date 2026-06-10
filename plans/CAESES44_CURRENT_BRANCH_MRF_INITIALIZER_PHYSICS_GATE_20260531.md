# CAESES44 Current Branch MRF Initializer Physics Gate - 2026-05-31

Status: `CURRENT_BRANCH_MRF_INITIALIZER_PHYSICS_BLOCKED_FLOW_DIRECTION_OR_OUTLET`

## Evidence

- Summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_installed_mrf_init_fluidonly_20260603_001\openprop_pyfluent_mrf_summary.json`
- Iterations: `100`
- Axial flow direction: `minus-x-to-plus-x`
- Omega: `159.174027782 rad/s`
- Inlet speed: `12.96416 m/s`
- Expected-direction KT: `3.65828117529`
- abs(KQ): `0.129877876675`
- abs(eta0): `6.02128388193`
- Mass imbalance: `1.01292385633 % of inlet`
- Max pressure-outlet reversed-flow area: `63.8 %`
- Max turbulent-viscosity limited cells: `215085`
- Gearcase included in shaft torque: `False`
- Selected prop wall area: `0.161952826684 m^2` / `1.42052440611` disk areas

## Decision

Treat direct propeller MRF as an open-water validation run: coefficient sanity, outlet behavior, mass balance, and separated load accounting must pass before second-order convergence or DOE/RSO. A 100-iteration first-order checkpoint with eta0 far above 1 or persistent outlet backflow is not an acceptable continuation seed; once wall selection is clean, persistent pressure-outlet backflow points to flow-direction, outlet placement, domain extent, or boundary-condition diagnostics.

## Next Gate

`bounded_pvrelax010_staged_omega_ramp`

```powershell
Build the next one-iteration staged omega ramp step with -PVExplicitPressureRelaxation 0.1 and -PVExplicitMomentumRelaxation 0.1.
```

## Rows

| Row | Name | Status | Value |
|---|---|---|---|
| `input` | `mrf_initializer_summary` | `found` | `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_installed_mrf_init_fluidonly_20260603_001\openprop_pyfluent_mrf_summary.json` |
| `physics` | `open_water_coefficients` | `blocked` | `expectedKT=3.65828117529, absKQ=0.129877876675, absEta0=6.02128388193` |
| `boundary` | `pressure_outlet_reverse_flow` | `blocked` | `maxPercent=63.8, count=198` |
| `numerics` | `turbulent_viscosity_limiter` | `blocked` | `maxLimitedCells=215085, count=142` |
| `conservation` | `mass_balance` | `blocked` | `1.01292385633` |
| `reporting` | `installed_load_accounting` | `pass` | `gearcaseIncludedInShaftTorque=False` |
| `wall_scope` | `prop_wall_area` | `pass` | `areaM2=0.161952826684, areaToDisk=1.42052440611, count=338` |
| `diagnostic` | `reverse_axial_flow_result` | `blocked` | `expectedKT=-6.32313858683, absKQ=1.40671112971, absEta0=0.960892885184, maxReverseFlow=63.9` |
| `next_gate` | `bounded_pvrelax010_staged_omega_ramp` | `current` | `Build the next one-iteration staged omega ramp step with -PVExplicitPressureRelaxation 0.1 and -PVExplicitMomentumRelaxation 0.1.` |
