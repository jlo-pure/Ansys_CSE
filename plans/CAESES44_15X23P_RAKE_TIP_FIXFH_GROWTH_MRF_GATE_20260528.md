# CAESES 15x23p RAKE_TIP Fix-First-Height Growth/MRF Gate - 2026-05-28

## Decision

Scoped-prism `Fix First Height` is now callable from the PyFluent STEP runner, but the current in-place RAKE_TIP geometry/domain still does not produce a DOE-ready near-wall mesh. The best improved mesh ran a short real-operating-point MRF diagnostic, but mesh check still fails on a tiny face and y+ remains too high for production SST validation.

Do not use this branch for DOE, RSO, or ranking. The next proper step is geometry/domain cleanup around the stationary-domain tiny face and rotating/stationary interface split, then repeat the topology, mesh, y+, and MRF gates.

## Command Path Proof

- Fluent scoped-prism growth command: `mesh/scoped-prisms/growth-options`.
- Accepted quality-method token: `skewness`.
- Rejected tokens during probing: `orthogonal`, `Orthogonal`, `orthogonal-quality`, `Orthogonal Quality`.
- Accepted growth options: fix first height `yes`, gap factor `0.5`, max aspect ratio `80`, prism quality method `skewness`, stair-step quality threshold `0.05`.
- PyFluent volume repair command: `meshing.ImproveVolumeMesh` with `QualityMethod=Orthogonal`, `CellQualityLimit=0.04`, and optional `VIgnoreFeature=yes`.

## Mesh Evidence

| label | mesh run | cells | final min OQ | low-quality cells | stair locations | mesh check | decision |
|---|---:|---:|---:|---:|---:|---|---|
| fixfh_growth_autoq | `caeses44_15x23p_rake_tip_inplace_bl2fh0100_uniform_fixfh_growth_autoq_coarse_g60v220_nonconf_mesh_probe_20260528_0001` | 360,016 | 0.0093866912 | 1,473 below 0.05 | 43 | pre-improve mesh only | reject |
| fixfh_growth_improveoq | `caeses44_15x23p_rake_tip_inplace_bl2fh0100_uniform_fixfh_growth_improveoq_coarse_g60v220_nonconf_mesh_probe_20260528_0001` | 360,016 | 0.020750326 | 31 below 0.04 | 43 | tiny-face warning | reject |
| fixfh_growth_improveoq_ignorefeat | `caeses44_15x23p_rake_tip_inplace_bl2fh0100_uniform_fixfh_growth_improveoq_ignorefeat_coarse_g60v220_nonconf_mesh_probe_20260528_0001` | 360,016 | 0.032545379 | 6 below 0.04 | 43 | tiny-face warning | diagnostic only |

## MRF Diagnostic

- MRF run: `caeses44_15x23p_rake_tip_inplace_bl2fh0100_fixfh_ignorefeat_mrf_it10_20260528_0001`.
- Mesh: `...fixfh_growth_improveoq_ignorefeat.../op_0057_volume_mesh.msh.h5`.
- Mesh check on solver read: failed with `Face with non-positive or too small area exists`.
- Operating point: `outboard_15x23_29mph_1520rpm`, `VA=12.96416 m/s`, `omega=159.174027781883 rad/s`, `J=1.34315789473684`.
- Cores: `6`, from `floor(360016 / 60000)`, capped below 12.
- Iterations: `10`.
- Result: `Fx=3597.878796 N`, `Mx=185.037909 N m`, `KT=0.2665289483`, `KQ=0.0359777163`, `eta0=1.5836455806`.
- Mass imbalance: `0.0291841743%`.
- y+ report from case/data reopen: min `8.7831`, mean `190.6412`, p95 `452.1513`, max `1140.9943`, area-weighted mean `364.8429`.

## Industry-Standard Check

- Fluent Meshing can now enforce the first-height prompt path, but a lower first layer is not acceptable if it creates stair-stepped prism layers, low orthogonal quality, and tiny-face mesh-check failure.
- For SST propeller RANS, the mesh must pass both wall-treatment evidence and volume-quality checks before any response-surface optimization. High y+ plus a mesh-check failure makes the 10-iteration result diagnostic only.
- The remaining low-quality cells and tiny-face warning are on the stationary fluid side, while the rotating prop wall selection remains compact. That points to domain/interface/boolean cleanup before more solver iterations.

## Next Step

Repair the open-water domain construction around the stationary-domain tiny face and interface split, preferably with shorter run paths and a cleaner boolean/interface topology, then rerun:

1. STEP topology gate.
2. Fluent nonconformal mesh gate with first-height/growth options.
3. Mesh-quality and mesh-check gate.
4. 25-iteration real-operating-point MRF y+ sanity gate.
