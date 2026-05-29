# CAESES 15x23p Local Tip-Cap Gate - 2026-05-28

## Status

- Status: **LOCAL_TIP_CAP_TOPOLOGY_MESH_PASS_CFD_REJECTED**
- Purpose: try a more shape-preserving downstream STEP repair after the radial finite-tip trim cleared meshing but failed MRF response sanity.
- Baseline STEP: `caeses_runs\caeses44_15x23p_step_export_syntax_probe_20260527_024022\caeses_15x23p_final_exportStep.step`.
- Operating point: `outboard_15x23_29mph_1520rpm`, `VA=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`.

## Repair Probes

Added two local FreeCAD repair/probe scripts:

- `tools\build-caeses44-tip-repair-freecad.py`
- `tools\build-caeses44-local-tip-cap-freecad.py`

Rejected generic kernel repairs:

- `Shape.fix(...)` returned success but did not remove the zero-edge signature; all tested tolerance sets kept `3` edges shorter than `0.1 mm`.
- `removeShape(...)` removed the bad edges or small faces, but produced invalid open solids.
- `makeFillet(...)` on the short/tip edges failed with no suitable fillet edges.

The local-cap script identifies the three degenerate blade-tip points and cuts a small oriented local cap at each point. This preserves most of the blade envelope and only modifies the local singular cap region.

Probe artifacts:

- Shape-fix probe: `caeses_runs\caeses44_15x23p_tip_shape_fix_probe_20260528_001`
- Remove-shape probe: `caeses_runs\caeses44_15x23p_tip_remove_shape_probe_20260528_001`
- Fillet probe: `caeses_runs\caeses44_15x23p_tip_fillet_probe_20260528_001`
- Local-cap probe: `caeses_runs\caeses44_15x23p_local_tip_cap_probe_20260528_001`
- Extended local-cap probe: `caeses_runs\caeses44_15x23p_local_tip_cap_probe_20260528_002`

## Topology Gate

Best local-cap topology candidate: `local_tip_cap_d2_w6_z36.step`

| Case | Valid | Faces | Edges | Min edge mm | Edges < 0.1 mm | Edges < 0.5 mm | Min face mm2 | Area delta | Volume delta | Decision |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| baseline | yes | 27 | 61 | 0.000000 | 3 | 6 | 64.978 | reference | reference | reference |
| radial `r189500` | yes | 30 | 64 | 0.112775 | 0 | 6 | 8.258 | -0.065% | +0.012% | CFD-rejected reference |
| local cap `d2_w6` | yes | 33 | 73 | 0.114702 | 0 | 3 | 1.450 | -0.0885% | +0.0154% | mesh candidate |

The local cap is topologically cleaner than the radial trim by the `<0.5 mm` edge count, but it introduces smaller local cap faces. That is acceptable for a mesh gate, not a final endorsement.

Topology artifacts:

- `plans\CAESES44_15X23P_LOCAL_TIP_CAP_TOPOLOGY_AUDIT_20260528.csv`
- `plans\CAESES44_15X23P_LOCAL_TIP_CAP_TOPOLOGY_AUDIT_20260528.json`

## Mesh Gate

- Domain STEP: `openwater_domain_runs\caeses44_15x23p_local_tip_cap_d2_w6_openwater_20260528_001\caeses44_15x23p_openwater_domain.step`
- Remote domain STEP: `C:\Users\ohara\codex_cse_runs\caeses44_openwater_domains\caeses44_15x23p_local_tip_cap_d2_w6_openwater_20260528_001\caeses44_15x23p_openwater_domain.step`
- Mesh run: `pyfluent_step_runs\caeses44_15x23p_local_tip_cap_d2_w6_bl2fh015_mesh_gate_20260528_001`
- Remote mesh run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_step_smoke\caeses44_15x23p_local_tip_cap_d2_w6_bl2fh015_mesh_gate_20260528_001`
- Mesh: `596009` cells, `2` fluid zones.
- Quality: min orthogonal quality `0.15578141`, zero cells below `0.05`, `44` invalid-dihedral faces, and `3` boundary-layer stair-step locations.
- Solver-read mesh check: no mesh-check failure and no tiny-face warning recorded.

Decision: the local cap passes topology and mesh gates.

## MRF Sanity Gate

- MRF run: `pyfluent_mrf_runs\caeses44_15x23p_local_tip_cap_d2_w6_mrf_it25_20260528_002`
- Remote MRF run: `C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_15x23p_local_tip_cap_d2_w6_mrf_it25_20260528_002`
- CPU rule: `floor(596009 / 60000) = 9`, so the run used `9` cores.
- Final at iteration `25`: `Fx=4971.49 N`, `Mx=-15.4072 N m`, `KT=0.368286`, `KQ=0.00299570`, `eta0=26.2805`, mass imbalance `0.00768%`, continuity `0.55489`.

Compared with the accepted real-op baseline-grid freeze candidate (`KT=0.169453`, `KQ=0.207126`, `eta0=0.174889`), the local-cap branch is not a valid local repair:

- `KT` ratio: `2.173x`.
- `KQ` ratio: `0.0145x`.
- `eta0` ratio: `150.27x`.

One mistaken MRF run using the wrapper default mesh was removed from local and remote output folders; only `_002` is valid evidence for this candidate.

## Industry-Standard Decision

The local cap is a better topology repair than the radial trim, but the fluid response still collapses shaft torque while more than doubling thrust. A propeller DOE/RSO workflow cannot accept a downstream geometry repair on mesh quality alone; the short real-operating-point thrust/torque sanity gate must also remain local to the validated baseline.

Do not continue this local cap to long convergence, fine-grid validation, DOE, or RSO. The repeated failure across `TIP_PARAMETER=0.100`, radial trim, and local cap means downstream clipping is not preserving the blade loading. The next proper gate is source-geometry reconstruction in CAESES or Ansys geometry: rebuild the tip as a real finite rounded blade-tip surface from the underlying radial section curves, then restart at topology audit before meshing.
