# CAESES 15x23P Rake-Tip Real Operating-Point Mesh/MRF Gate

- Status: **mesh_pass_solver_not_doe_ready**
- Decision: Use the nonconformal rake-tip CAESES mesh as the current geometry handoff, but do not start DOE/RSO until the Fluent boundary-layer/near-wall-spacing control is fixed and the real 1520 rpm operating point passes y+ and convergence gates.
- CAESES file: `C:/ansys_projects/caeses44_propeller_15x23p_swept_skew030_view_20260528_001/propeller.fdb`
- Open-water STEP: `C:/AI_projects/Ansys_CSE/openwater_domain_runs/caeses44_15x23p_rake_tip_inplace_openwater_20260528_0001/caeses44_15x23p_openwater_domain.step`

## Mesh Gate

- Selected mesh: `caeses44_15x23p_rake_tip_inplace_bl2fh015_coarse_g60v220_nonconf_mesh_gate_20260528_0001`
- Fluent import/surface/volume: True/True/True
- Cells: 421,613; min orthogonal quality: 0.13
- Boundary layers: BL2, first height 0.15 mm, scoped zones ['rotating_fluid-solid:16']
- Prop wall/interface check: `rotating_fluid-solid:16` wall, `rotating_fluid-solid:1` and `stationary_fluid-solid:15` interface pair.

## Real Operating-Point Smoke

- Run: `caeses44_15x23p_rake_tip_inplace_bl2fh015_coarse_g60v220_nonconf_mrf_it25_20260528_0001`
- Operating point: outboard_15x23_29mph_1520rpm, inlet 12.96416 m/s, omega 159.174028 rad/s, n 25.333333 rev/s.
- Cores: 7 from floor(421613/60000), capped below 12.
- 25-iteration smoke: Fx 4875.733 N, Mx -50.822 N m, KT 0.361192, KQ 0.009882, eta0 7.814.
- Mass imbalance: 0.004262% of inlet.
- y+: mean 139.37, p95 484.88, max 1340.56.

## First-Height Probe

- Probe mesh: `caeses44_15x23p_rake_tip_inplace_bl2fh0020_coarse_g60v220_nonconf_mesh_gate_20260528_0001` with first height 0.02 mm.
- Result: same cells=True, same OQ=True, same y+ p95=True.
- Interpretation: the requested Fluent first-height change is not actually changing the produced near-wall mesh through the current PyFluent task path.

## Industry-Standard Sanity Check

- Open-water prop CFD should use a rotating/stationary MRF domain with an isolated prop wall and interface pair before any optimization.
- The nonconformal mesh satisfies that geometry/setup gate better than the default share-topology run because it keeps prop wall selection compact.
- At the real 29 mph / 1520 prop-rpm operating point, SST near-wall evidence is not acceptable yet: y+ p95 is about 485 and max is about 1341.
- The 0.02 mm FirstHeight probe produced an identical mesh and identical 25-iteration solution, so the current Fluent Meshing Add Boundary Layers path is not enforcing the requested first-layer height.
- DOE/RSO should wait until near-wall controls are proven by mesh-layer evidence plus a converged baseline with credible KT/KQ, mass balance, and grid checks.

## Next Step

- Debug/enforce Fluent boundary-layer first-height control on the nonconformal CAESES open-water mesh, then rerun a 25-iteration real-operating-point MRF y+ gate before extending to 100-300 iterations.
