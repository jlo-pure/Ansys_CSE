# CAESES 4.4 Current Branch Axial Pressure Load Audit - 2026-06-01

## Decision
Do not continue the current branch as a converged baseline. The cleaned, mass-balanced restart at 125 iterations is a useful checkpoint, but both 125-to-175 continuations move into nonphysical high-load states. The pressure-force audit localizes the change to broad blade-wall axial pressure imbalance, not a hub-only, gearcase-only, tip-only, or reporting-surface issue.

## Industry-Standard Check
Open-water propeller CFD should not proceed to DOE/RSO while KT/KQ are far outside plausible open-water ranges and the pressure-force audit shows large axial-normal pressure cancellation sensitivity on the blade wall. The next defensible gate is field/setup diagnosis or surface filtering/pressure-reference validation before more continuation.

## Coefficient And Pressure Summary
| label | massPct | expectedKT | absKQ | eta | nativePressureFxN | rawPressureFxN | scaledPressureFxN | rawVsNativePct | yPlusAllAW |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| it125 | 0.015 | -0.27904 | 0.17688 | 0.33724 | 3633.08 | 4045.67 | 12220.39 | 111.36 | 406.4 |
| it175_first | 0.2274 | 5.63392 | 1.20239 | 1.00165 | -75842.01 | -22351.69 | -67515.8 | 29.47 | 619.9 |
| it175_second | 0.389 | 8.54886 | 1.85584 | 0.98472 | -114963.16 | -34080.5 | -102943.98 | 29.64 | 886.9 |

Notes:
- nativePressureFxN comes from Fluent pressure-force reduction on the cleaned blade+hub coefficient surfaces.
- rawPressureFxN is direct face pressure times face normal from field data.
- scaledPressureFxN preserves the existing audit script's area scaling, but raw force is the better comparison for the current full-geometry split surfaces.

## Per-Surface Rows
| label | name | rawPressureFxN | scaledPressureFxN | rawNativeSharePct | pressurePaAW | yPlusAW | axialNormalAbsAreaPct |
| --- | --- | --- | --- | --- | --- | --- | --- |
| it125 | rotating_fluid-solid:1-stationary_fluid-solid_168 | 4116.08 | 12433.09 | 113.29 | 39018303.7 | 405.4 | 76.8 |
| it125 | rotating_fluid-solid:1-stationary_fluid-solid_168:007 | -70.42 | -212.7 | -1.94 | 38811293.2 | 408.8 | 4.4 |
| it175_first | rotating_fluid-solid:1-stationary_fluid-solid_168 | -21748.09 | -65692.55 | 28.68 | 20469051.9 | 610.1 | 76.8 |
| it175_first | rotating_fluid-solid:1-stationary_fluid-solid_168:007 | -603.6 | -1823.25 | 0.8 | 20996282.8 | 644.8 | 4.4 |

## Radial Pressure-Force Rows
| label | name | rawPressureFxN | scaledPressureFxN | rawNativeSharePct | pressurePaAW | yPlusAW |
| --- | --- | --- | --- | --- | --- | --- |
| it125 | hub_0_to_0p30R | -177.44 | -535.96 | -4.88 | 38792400.1 | 450.7 |
| it125 | root_0p30_to_0p50R | -3722.87 | -11245.33 | -102.47 | 38837348.4 | 301.4 |
| it125 | blade_0p50_to_0p80R | 10197.44 | 30802.52 | 280.68 | 38905904.9 | 490.9 |
| it125 | blade_0p80_to_0p90R | -4123.38 | -12455.14 | -113.5 | 39320939.8 | 336.6 |
| it125 | tip_0p90_to_1p02R | 1871.91 | 5654.31 | 51.52 | 39503651.6 | 310 |
| it125 | beyond_1p02R | 0 | 0 | 0 |  |  |
| it175_first | hub_0_to_0p30R | -271.44 | -819.91 | 0.36 | 20935641.9 | 711.8 |
| it175_first | root_0p30_to_0p50R | -11089.58 | -33497.33 | 14.62 | 20945254.7 | 446.7 |
| it175_first | blade_0p50_to_0p80R | -12027.79 | -36331.3 | 15.86 | 20199297.8 | 741.5 |
| it175_first | blade_0p80_to_0p90R | -3147.96 | -9508.76 | 4.15 | 20285411.4 | 521.9 |
| it175_first | tip_0p90_to_1p02R | 4185.08 | 12641.49 | -5.52 | 20930394.9 | 455.2 |
| it175_first | beyond_1p02R | 0 | 0 | 0 |  |  |
| it175_second | hub_0_to_0p30R | -450.95 | -1362.15 | 0.39 | 34549482.5 | 979.2 |
| it175_second | root_0p30_to_0p50R | -17379.54 | -52496.86 | 15.12 | 35016639.7 | 655.7 |
| it175_second | blade_0p50_to_0p80R | -16271.1 | -49148.69 | 14.15 | 33337406.6 | 1119.3 |
| it175_second | blade_0p80_to_0p90R | -5636.1 | -17024.49 | 4.9 | 34314494.5 | 698.2 |
| it175_second | tip_0p90_to_1p02R | 5657.2 | 17088.21 | -4.92 | 35672058 | 554.4 |
| it175_second | beyond_1p02R | 0 | 0 | 0 |  |  |

## Normal-Orientation Rows
| label | name | rawPressureFxN | scaledPressureFxN | rawNativeSharePct | pressurePaAW |
| --- | --- | --- | --- | --- | --- |
| it125 | axial_face_plus_x | 328027.72 | 990844.7 | 9028.92 | 39128030.6 |
| it125 | axial_face_minus_x | -352661.83 | -1065254.8 | -9706.97 | 39078493.8 |
| it125 | axial_faces_abs | -24634.11 | -74410.1 | -678.05 | 39102317.7 |
| it125 | tangential_plus_faces | -11929.45 | -36034.26 | -328.36 | 38958312.5 |
| it125 | tangential_minus_faces | 40844.48 | 123375.35 | 1124.24 | 38863190.5 |
| it175_first | axial_face_plus_x | 161923.26 | 489107.45 | -213.5 | 19301993.6 |
| it175_first | axial_face_minus_x | -190947.99 | -576779.91 | 251.77 | 21208145.9 |
| it175_first | axial_faces_abs | -29024.73 | -87672.47 | 38.27 | 20291414.7 |
| it175_first | tangential_plus_faces | -6556.52 | -19804.72 | 8.64 | 20443672.9 |
| it175_first | tangential_minus_faces | 21940.18 | 66272.77 | -28.93 | 21009882 |
| it175_second | axial_face_plus_x | 273103.38 | 824939.55 | -237.56 | 32535245 |
| it175_second | axial_face_minus_x | -318133.48 | -960958.02 | 276.73 | 35306466.2 |
| it175_second | axial_faces_abs | -45030.09 | -136018.47 | 39.17 | 33973694.9 |
| it175_second | tangential_plus_faces | -10710.27 | -32351.59 | 9.32 | 33459096.9 |
| it175_second | tangential_minus_faces | 36492.12 | 110228.55 | -31.74 | 34947902.7 |

## Source Artifacts
- 125 MRF summary: C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_mrf_posrestart100_to125_checkpoint_cleancoeff_20260601_001\openprop_pyfluent_mrf_summary.json
- 175 first-order MRF summary: C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_mrf_posrestart125_to175_firstorder_checkpoint_cleancoeff_20260601_001\openprop_pyfluent_mrf_summary.json
- 175 second-order MRF summary: C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_large_domain_mrf_posrestart125_to175_secondorder_checkpoint_cleancoeff_20260601_001\openprop_pyfluent_mrf_summary.json
- Detail CSV: C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_AXIAL_PRESSURE_LOAD_AUDIT_20260601.csv
- Machine-readable summary: C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_AXIAL_PRESSURE_LOAD_AUDIT_20260601.json

## Next Gate
Run a focused field/setup diagnosis before any further baseline continuation: inspect blade-wall axial-normal face groups and pressure reference behavior, then decide whether to filter non-wetted axial construction faces from coefficient surfaces or repair the underlying CAESES/Fluent wall partition.

