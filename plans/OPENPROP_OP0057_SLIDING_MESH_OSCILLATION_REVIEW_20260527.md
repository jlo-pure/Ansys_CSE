# OpenProp OP0057 Sliding-Mesh Oscillation Review

## Decision

Stop blind sector extensions. The exact-phase, second-order half-step run sequence is stable enough to diagnose, but not periodic enough for DOE/RSO. The leading root-cause candidate is the nonmatching rotor/stator sliding interface and its non-overlap/interpolation behavior, not coefficient scaling, the old phase error, or gross mass conservation.

DOE/RSO remains blocked.

## Industry-Standard Check

Ansys sliding-mesh guidance expects overlapping interface zones and warns that sliding-boundary interpolation can produce local pressure oscillations when node distributions differ. It also expects period-to-period comparison of global quantities before time averaging.

ITTC open-water propeller guidance supports a 1/Z periodic sector for homogeneous inflow, boundary placement at least 2D upstream, 4D downstream, and 4D radial, and KT/KQ from integrated pressure and viscous forces on the blades. Our domain/coefficient bookkeeping passes those checks, but the solution is not repeatable.

## Key Evidence

| Check | Status | Finding |
|---|---|---|
| industry_standard_gate | fail | The latest same-numerics periods do not provide a repeatable time-periodic baseline, so the case should not feed DesignXplorer, RSO, or prop ranking yet. |
| phase_sampling | pass | The original phase-lock error has been corrected; the remaining oscillation is not explained by the old 0.001 s, 160-step phase drift. |
| time_order_sensitivity | review | Half timestep and second-order time integration reduced the rejected 1200-degree result, but did not remove the high-low-high/climbing pattern. |
| mass_conservation | pass | Endpoint mass-flow imbalance is small across the second-order half-step sequence, so gross inlet/outlet conservation is not the leading explanation. |
| wall_lobe_repeatability | fail | The wall-lobe metric tracks the period-to-period torque oscillation and returns above the provisional OpenProp-scale gate at 1440 and 1560 degrees. |
| rotor_stator_interface_overlap | fail | The latest case still uses three nonmatching rotor/stator sliding interfaces and the transcript still reports non-overlapping interface child zones. |
| domain_and_coefficients | pass | The sector domain and coefficient bookkeeping still match standard open-water practice; that points away from a simple domain-size or KT/KQ scaling error. |
| mesh_resolution_for_final_vv | review | The current unstructured Fluent mesh is adequate for diagnosing the setup, but it is not a final verification mesh: grid independence and a stronger near-wall/layer strategy are still missing. |

## Recommended Next Step

Run a no-iterate interface-overlap diagnostic on the 1560-degree second-order checkpoint before any more transient sectors.

The probe should report non-overlap child-zone areas, rotor/stator pair pressure jumps, and whether those zones line up with the 50-90%R wall-lobe bins. If that diagnostic ties the lobe to the interface, repair the geometry/mesh interface or switch to a full-360/native BladeEditor/TurboGrid route before restarting transient validation.

## Sources Used

- Ansys Fluent User's Guide, Using Sliding Meshes: https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_ug/flu_ug_sec_slide_set_solve.html
- ITTC Recommended Procedures 7.5-03-03-01, Practical Guidelines for Ship Self-Propulsion CFD: https://ittc.info/media/11964/75-03-03-01.pdf
