# CAESES 15x23p Rotation Sign Sanity Gate - 2026-05-28

## Result

The corrected CAESES rake branch is still blocked for CFD ranking. Axis repair and mesh repair are better, but the short MRF sign matrix shows a remaining convention mismatch between prop axial direction, flow direction, rotation sign, and report signs.

Industry-standard decision: stop before DOE/RSO. Open-water propeller CFD coefficient work must keep the geometry shaft axis, inlet/outlet direction, MRF axis, blade rotation, force vector, moment axis, and coefficient sign convention consistent before spending long convergence or optimization runs.

## Operating Point

- Point: `outboard_15x23_29mph_1520rpm`.
- Inputs: `D=0.381 m`, `V=12.96416 m/s`, `omega=+/-159.174027781883 rad/s`, `J=1.34315789473684`, `rho=998.2 kg/m3`.
- Solver settings: SST, PRESTO, second-order momentum, absolute velocity formulation, relative-zero prop wall, fast screening reports.
- Core rule: use `floor(element_count / 60000)`, capped at `12`. The sign-smoke solves used `5` cores.

## Negative-Z Mesh Gate

- Domain run: `openwater_domain_runs\caeses44_rake_negz_to_x_fluidonly_domain_20260528_001`.
- Mesh run: `pyfluent_step_runs\caeses44_rake_negz_to_x_fluidonly_fixfh_improve_mesh_20260528_001`.
- Remote mesh: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_rake_negz_to_x_fluidonly_fixfh_improve_mesh_20260528_001\op_0057_volume_mesh.msh.h5`.
- Axis alignment: source `-Z -> +X`.
- Cells: `359756`; strict solve cores by rule: `5`.
- Mesh-check diagnostic: `pyfluent_mesh_check_runs\caeses44_rake_negz_to_x_fluidonly_meshcheck_diag_20260528_001`.
- Result: no tiny-face warning, no faces with too-small area, no faces adjacent to negative-volume cells, no faces adjacent to bad-quality cells, and no left-handed interface faces.
- Minimum face area: `2.146645e-13 m2`.
- Low-OQ diagnostic: `365 / 359756` cells below OQ `0.043457`.

## Sign Matrix

| Axis alignment | Run | Omega rad/s | Fx N | Mx N m | KT abs | KQ abs | eta0 abs | Continuity |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| source `+Z -> +X` | `caeses44_rake_zaxis_to_x_fluidonly_mrf_it25_20260528_001` | `+159.174027781883` | `22761.6629` | `-1363.21055` | `1.68617` | `0.265055` | `1.35992` | `0.40319` |
| source `+Z -> +X` | `caeses44_rake_zaxis_to_x_fluidonly_mrf_it25_negomega_20260528_001` | `-159.174027781883` | `12050.4239` | `-668.782617` | `0.892689` | `0.130034` | `1.46754` | `0.35149` |
| source `-Z -> +X` | `caeses44_rake_negz_to_x_fluidonly_mrf_it25_20260528_001` | `+159.174027781883` | `25073.8151` | `-1427.12603` | `1.85745` | `0.277482` | `1.43097` | `0.46689` |
| source `-Z -> +X` | `caeses44_rake_negz_to_x_fluidonly_mrf_it25_negomega_20260528_001` | `-159.174027781883` | `14096.8170` | `-779.704499` | `1.04428` | `0.151601` | `1.47253` | `0.42268` |

## Interpretation

Flipping `omega` lowers the loading but does not make the response physically consistent. Reversing the source axial convention to `-Z -> +X` also does not fix it. All four smokes keep positive `Fx` and negative `Mx`, and the coefficient magnitudes are not close enough to the accepted real-operating-point baseline order of magnitude to justify long convergence or DOE.

The negative-Z run confirmed the runner currently selects the upstream and downstream zones by X centroid:

- Inlet: `stationary_fluid-solid:1:002`, centroid `x=-1.143 m`.
- Outlet: `stationary_fluid-solid:1:001`, centroid `x=1.524 m`.
- Prop wall: `rotating_fluid-solid:16`.
- Rotor/stator coupling: `stationary_fluid-solid:15` to `rotating_fluid-solid:1`.

This makes the next gate explicit: test the flow-direction convention, not more geometry knobs.

## Decision

Do not run DOE, RSO, or long convergence from the corrected-axis rake branch yet. Treat these files as setup evidence only.

Next proper gate: add an explicit flow-direction or inlet/outlet convention probe to the PyFluent MRF runner, then run a short two-case smoke from the `Z -> +X` corrected mesh to see whether the real operating point returns to the accepted `KT/KQ` order of magnitude before spending more solver time.
