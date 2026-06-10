# CAESES44 Current Branch Conformal Interface Audit Gate

Status: `CURRENT_BRANCH_CONFORMAL_INTERFACE_AUDIT_PASS_REPORTING_PATCHED`

The conformal rotor/stator zones are interior surfaces, not walls. The bad `_3` gearcase-load inclusion was a report-selection artifact, and the MRF runner now filters installed load reports to physical wall zones. A patched zero-iteration setup from the current mesh recovered only gearcase wall `_336` and passed installed-load topology. Continue to the next bounded pressure-control stabilization A/B; do not run unbounded convergence yet.

| Type | Name | Status | Value |
|---|---|---|---|
| tooling | audit_tools | pass | runner=True, wrapper=True |
| audit | fresh_zero_conformal_interiors | pass | _2 type=interior, class=conformal_rotor_stator_interior; _3 type=interior, class=conformal_rotor_stator_interior |
| audit | invalid_report_surface_classification | pass | _3 type=interior, class=invalid_installed_report_surface, membership=installedWallGroupReports:gearcase;installedWallGroupReports:full_system;installedLoadAccounting:gearcaseWallSurfaces |
| patch | wall_only_installed_reporting_patch | pass | C:\AI_projects\Ansys_CSE\tools\run-openprop-pyfluent-mrf-smoke.py |
| verification | patched_mesh_zero_replay | pass | gearcase=['rotating_fluid-solid:1-stationary_fluid-solid_336'], fullSystem=['rotating_fluid-solid:1-stationary_fluid-solid_337', 'rotating_fluid-solid:1-stationary_fluid-solid_337:005', 'rotating_fluid-solid:1-stationary_fluid-solid_336'], topologyPass=True |
| verification | patched_case_data_replay | warning | gearcase=[], mode=missing_requested_installed_wall_surfaces |
| next_gate | bounded_pressure_control_stabilization_ab | current | Expose explicit pressure-control/relaxation/CFL controls in the MRF runner if needed, then run one bounded zero/one-iteration A/B from the current mesh with wall-only installed reporting. Accept only if pressure scale, prop-only KT/KQ/eta, mass balance, and wall groups are physically plausible. |

## Next

Expose explicit pressure-control/relaxation/CFL controls in the MRF runner if needed, then run one bounded zero/one-iteration A/B from the current mesh with wall-only installed reporting. Accept only if pressure scale, prop-only KT/KQ/eta, mass balance, and wall groups are physically plausible.
