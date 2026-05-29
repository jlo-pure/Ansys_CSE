# CAESES 15x23p Finite-Tip Radial-Trim Gate - 2026-05-28

## Status

- Status: **RADIAL_TRIM_TOPOLOGY_MESH_PASS_CFD_REJECTED**
- Purpose: downstream STEP repair after the CAESES 4.4 source `propellertip` controls failed to remove the singular blade-tip edge.
- Baseline STEP: `caeses_runs\caeses44_15x23p_step_export_syntax_probe_20260527_024022\caeses_15x23p_final_exportStep.step`.
- Operating point for solver sanity: `outboard_15x23_29mph_1520rpm`, `VA=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`.

## Repair Method

FreeCAD Boolean common operations clipped the propeller against coaxial cylinders at several near-tip radii. This was a controlled topology-only test of whether removing the singular outer point can make a meshable finite tip without changing CAESES source geometry.

Generated repair candidates are in:

- `caeses_runs\caeses44_15x23p_finite_tip_radial_trim_step_20260528_001`

## Topology Results

| Case | Radius mm | Valid | Edges < 0.1 mm | Edges < 0.5 mm | Min edge mm | Area delta | Volume delta | Decision |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | 190.5 | yes | 3 | 6 | 0.000000 | reference | reference | reference |
| `trim_r190250` | 190.25 | yes | 3 | 6 | 0.050737 | -0.006% | -0.000% | reject |
| `trim_r190000` | 190.00 | yes | 3 | 6 | 0.075148 | -0.021% | -0.005% | reject |
| `trim_r189750` | 189.75 | yes | 3 | 6 | 0.095127 | -0.040% | +0.007% | reject |
| `trim_r189500` | 189.50 | yes | 0 | 6 | 0.112775 | -0.065% | +0.012% | first mesh candidate |
| `trim_r189250` | 189.25 | yes | 0 | 3 | 0.128934 | -0.095% | +0.015% | reserve, more aggressive |

`trim_r189500` is the smallest radial trim that removes every edge shorter than `0.1 mm`. It trims `1.0 mm` from the nominal `190.5 mm` tip radius while keeping the area change below `0.1%`, so it was the first reasonable mesh-gate candidate. `trim_r189250` is topologically cleaner by the `<0.5 mm` count, but it removes more blade radius and should stay in reserve unless a more shape-preserving cap repair fails.

Topology artifacts:

- `plans\CAESES44_15X23P_FINITE_TIP_RADIAL_TRIM_TOPOLOGY_AUDIT_20260528.csv`
- `plans\CAESES44_15X23P_FINITE_TIP_RADIAL_TRIM_TOPOLOGY_AUDIT_20260528.json`

## Mesh Gate

`trim_r189500` was rebuilt into the existing open-water domain with the same accepted BL2/0.15 screening settings.

- Domain STEP: `openwater_domain_runs\caeses44_15x23p_finite_tip_r189500_openwater_20260528_001\caeses44_15x23p_openwater_domain.step`
- Remote domain STEP: `C:\Users\ohara\codex_cse_runs\caeses44_openwater_domains\caeses44_15x23p_finite_tip_r189500_openwater_20260528_001\caeses44_15x23p_openwater_domain.step`
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_finite_tip_r189500_bl2fh015_mesh_gate_20260528_001`
- Remote mesh run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_15x23p_finite_tip_r189500_bl2fh015_mesh_gate_20260528_001`
- Mesh: `594660` cells, `2` fluid cell zones.
- Quality: min orthogonal quality `0.19983509`, zero cells below `0.05`, `76` invalid-dihedral faces, `3` boundary-layer stair-step locations.
- Solver-read mesh check: no tiny-face warning and no mesh-check failure recorded.

Decision: the radial trim passes the topology and mesh gates.

## MRF Smoke

The same mesh was run for a 25-iteration real-operating-point MRF sanity check.

- MRF run: `pyfluent_mrf_runs\caeses44_15x23p_finite_tip_r189500_mrf_it25_20260528_001`
- Remote MRF run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_finite_tip_r189500_mrf_it25_20260528_001`
- CPU rule: `floor(594660 / 60000) = 9`, so the run used `9` cores.
- Final at iteration `25`: `Fx=4956.77 N`, `Mx=-16.8676 N m`, `KT=0.367195`, `KQ=0.00327965`, `eta0=23.9341`, mass imbalance `0.00386%`, continuity `0.55033`.

The short smoke passed setup, interface pairing, wall selection, mass balance, and case/data write, but it failed response sanity. Compared with the accepted real-op baseline-grid freeze candidate (`KT=0.169453`, `KQ=0.207126`, `eta0=0.174889`), the radial-trim branch is not a local geometry repair:

- `KT` ratio: about `2.17x`.
- `KQ` ratio: about `0.0158x`.
- `eta0` ratio: about `136.9x`.

## Industry-Standard Decision

A propeller CFD geometry repair must preserve both meshability and first-order thrust/torque behavior before it can enter DOE or RSO. This branch clears the topology and volume-mesh checks, but it collapses shaft torque while more than doubling thrust during the short MRF sanity run. That is the same kind of response failure seen with `TIP_PARAMETER=0.100`.

Do not continue `trim_r189500` to a long convergence run, fine-grid validation, DOE, or RSO. The next repair should preserve the original tip loading more directly: a small rounded or elliptical cap near the original blade-tip envelope, preferably through SpaceClaim/Discovery or a controlled STEP surface replacement, followed by the same gates:

1. Topology audit.
2. BL2/0.15 mesh gate.
3. Short real-op MRF sanity.
4. Monitored continuation only if thrust, torque, mass balance, and residuals stay local to the accepted baseline.
