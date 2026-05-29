# OpenProp OP0057 Sliding-Mesh Setup Review

## Decision

The current setup is not broken at the geometry, coefficient, or mesh-motion level. The first repair should be phase-locked sampling; continuing the existing 0.001 s, 160-step sector periods is not an industry-standard periodicity check because each sector endpoint is 0.9449 degrees late.

DOE/RSO remains blocked.

## Primary Finding

At `dt=0.001 s`, 160 time steps rotate the propeller 120.9449 degrees, not 120.0000 degrees. The sector endpoint is 0.9449 degrees late each period.

Use `dt=0.0009921875 s` for an exact 160-step 120-degree sector period after creating a phase-aligned checkpoint.

## Check Summary

| Check | Status | Finding |
|---|---|---|
| geometry_domain | pass | The solid-label 120-degree sector uses 1/Z periodic geometry with 3D upstream, 4D downstream, and 4D radial boundary placement. |
| geometry_export | pass | STEP/NDF geometry convention is clean: three blades, closed valid solids, 41 sections, positive pitch sign, and CamThk NDF errors below tolerance. |
| coefficient_reference | pass | OpenProp KT/KQ and Fluent native reports are being treated as full-prop equivalent coefficients. |
| dynamic_mesh_motion | pass | Rotor cell-zone mesh motion is enabled, frame motion is disabled, and the rotation axis/speed match the OpenProp target. |
| sector_periodic_interfaces | pass | The case still stores two matching sector-periodic mesh interfaces after conversion. |
| rotor_stator_nonconformal_overlap | review | Three rotor/stator interfaces are nonconformal and nonmatching; Ansys warns that non-overlap becomes wall and interface interpolation can cause local pressure oscillation. |
| phase_locked_period_sampling | fail | The current 0.001 s timestep does not land on a 120-degree sector period: 160 steps rotate 120.9449 degrees. |
| time_integration_for_final_metrics | review | The transient run uses first-order time integration and only five inner iterations per step; this is acceptable for stability probing, not DOE/RSO-grade final metrics. |
| periodicity_gate | fail | The 120/240/360-degree KQ and wall-lobe trend is not periodic, so DOE/RSO promotion remains blocked. |

## Recommended Next Run

1. From the current 362.8346-degree checkpoint, run 155 steps at `dt=0.001 s` to land near 480.0000 degrees and save case/data.
2. From that checkpoint, run two 160-step sectors at `dt=0.0009921875 s`, sampling every 40 steps.
3. Compare endpoint and period-mean KQ at exactly matched sector phase before any DOE/RSO work.

## Sources Used

- Ansys Fluent User's Guide 2025 R2, Using Sliding Meshes: https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_slide_set_solve.html
- Ansys Fluent Theory Guide, Sliding Mesh Theory: https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/flu_th/flu_th_sec_slide.html
- ITTC Recommended Procedures 7.5-03-03-01, Practical Guidelines for Ship Self-Propulsion CFD: https://ittc.info/media/11964/75-03-03-01.pdf
