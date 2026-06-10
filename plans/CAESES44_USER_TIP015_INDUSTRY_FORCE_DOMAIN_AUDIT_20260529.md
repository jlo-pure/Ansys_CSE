# CAESES 15x23P TIP_PARAMETER 0.15 Industry/Force-Domain Audit - 2026-05-29

## Source Geometry Status

- Active saved CAESES file: `C:\ansys_projects\caeses44_propeller_15x23p_native_tip_smooth_20260528_001\propeller.fdb`
- Current source readback: `TIP_PARAMETER=0.15`, `TIP_SMOOTHING=0.20`, `PITCH_DELTA=0.47855287`, `RAKE_TIP=0.15`, `SKEW_TIP=0.3`
- Source-section comparison: `C:\AI_projects\Ansys_CSE\plans\CAESES44_USER_TIP015_SOURCE_SECTION_COMPARISON_20260529.md`
- MRF screen: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_wallfn_reke_fo_it50_20260529_001`
- Axial pressure-force audit: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_user_tip015_it50_axial_pressure_force_20260529_001`

The `TIP_PARAMETER=0.15` source curves are identical to the prior user-clean `TIP_PARAMETER=0.17` source curves at the audited stations. The knob is therefore a downstream `PropellerTip` / final-BRep cleanup control, not a source pitch/chord/rake/skew control.

## Standards Check

- ITTC 2024 propeller open-water guidance says direct propeller grids should be designed for friction force calculation using the 70% radius chord/local speed, and open-water curves should compute `KT`, `KQ`, and `etaO` from pressure/viscous blade force and shaft torque.
- ITTC also gives the open-water domain placement used here: inlet at least `2D` upstream, outlet `4D` downstream, and radial boundary `4D` or larger.
- The current domain is `3.0D` upstream, `4.0D` downstream, and `4.0D` radial, so gross domain placement/blockage is not the leading suspect.
- Ansys Fluent documents MRF as a steady frozen-rotor approximation. That is acceptable for screening and as an initial condition, but it is not a final validation substitute if the load remains nonphysical.

Sources:

- ITTC, Practical Guidelines for Ship Self-Propulsion CFD, 2024: `https://ittc.info/media/11964/75-03-03-01.pdf`
- Ansys Fluent User's Guide, Multiple Reference Frame model: `https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_mzrrf.html`
- Ansys Fluent Theory Guide, wall treatment for epsilon-based models: `https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_th/ch04s18s02.html`

## Radial Pressure-Force Audit

The current Fluent report uses one fallback prop-wall zone, `rotating_fluid-solid:16`. It includes hub/root/blade/tip together. The no-iteration axial pressure-force audit reproduces Fluent's native pressure force after area scaling (`29845.71 N` manual vs `30295.71 N` native pressure force, `98.51%`).

| radial band | pressure Fx scaled N | share of native pressure Fx | pressure Mx scaled N m | y+ p95 | wall-distance p95 mm |
|---|---:|---:|---:|---:|---:|
| all selected wall | 29845.71 | 98.51% | -2238.10 | 596.41 | 0.915 |
| hub, r <= 0.30R | 4988.44 | 16.47% | -3.00 | 1031.38 | 1.240 |
| root, 0.30R-0.50R | 5142.97 | 16.98% | -417.22 | 493.92 | 0.640 |
| blade, 0.50R-0.80R | 13341.00 | 44.04% | -1237.16 | 468.25 | 0.945 |
| blade, 0.80R-0.90R | 4022.76 | 13.28% | -374.19 | 541.32 | 0.802 |
| tip, 0.90R-1.02R | 2350.54 | 7.76% | -206.54 | 429.63 | 0.461 |

## Interpretation

- Hub inclusion matters: the hub/root fallback wall contributes about `16.5%` of native pressure Fx from `r <= 0.30R`.
- Hub inclusion does not explain the whole anomaly. Removing hub pressure force from the final total force would still leave approximately `25.36 kN` axial force and `abs(KT) ~ 1.88`, still far above a credible open-water baseline.
- Removing hub plus root pressure force would still leave approximately `20.22 kN` axial force and `abs(KT) ~ 1.50`, still high.
- The dominant excessive load remains the main blade span, especially `0.50R-0.80R`.
- Near-wall realization is still not suitable for ranking: y+ p95 is `596` overall and `468-541` over the main blade bands. This is a screening wall-function mesh at best, not a DOE/RSO mesh.

## Decision

Do not continue DOE/RSO from this state. The current geometry is meshable and source-pitch-correct, but the CFD reporting path is not yet industry-standard because blade/hub wall identity is not preserved and the near-wall grid is not proven. The next valid gate is a label-preserving CAESES/Ansys geometry handoff that exposes blade wall, hub wall, and preferably pressure/suction side identities separately before the next MRF baseline.
