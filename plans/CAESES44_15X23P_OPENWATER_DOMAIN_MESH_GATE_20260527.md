# CAESES 4.4 15x23P Open-Water Mesh Gate

- Status: **PASS**
- Decision: CAESES STEP open-water geometry is ready for a refined Fluent MRF setup gate.
- Domain: 3.0D upstream, 4.0D downstream, 4.0D outer radius.
- Rotating subdomain: radius 0.65D, x = -228.6 to 228.6 mm.
- Fluent: import=True, surface=True, volume=True, cells=497028, min orthogonal quality=0.21.

## Zone Roles

| Zone | Role | Faces | Area m2 | rMax m |
|---|---:|---:|---:|---:|
| origin-stationary_fluid-solid | stationary_farfield_or_open_boundary | 760 | 41.218672 | 1.523592 |
| origin-rotating_fluid-solid | rotating_side_rotor_interface | 14697 | 1.255109 | 0.247584 |
| rotating_fluid-solid:1 | rotating_side_rotor_interface | 2624 | 1.091724 | 0.247565 |
| rotating_fluid-solid:16 | prop_wall_cutout | 54886 | 0.158341 | 0.183966 |
| stationary_fluid-solid:1 | stationary_farfield_or_open_boundary | 46628 | 40.125795 | 1.523901 |
| stationary_fluid-solid:15 | stationary_side_rotor_interface | 2620 | 1.091916 | 0.247563 |

## Industry-Standard Sanity Check

- This is a valid first gate, not a final CFD mesh: the run proves STEP geometry import, rotating/stationary fluid volumes, a distinct prop wall cutout, and a volume mesh.
- The next mesh must add near-wall inflation and refinement around blade/tip/wake before performance data can be trusted.
- The MRF setup should keep the rotating cell zone centered on the global prop axis, with no-slip prop walls moving relative to the rotating frame.
- DOE/RSO should wait until a baseline solve passes thrust/torque, y+, mass balance, and grid-sensitivity checks.

## Sources Checked

- Ansys Fluent 2025 R2 User's Guide, Single Moving Reference Frames.
- ITTC Recommended Procedures and Guidelines for RANS calculations and grid/domain placement.
- Grid Type and Turbulence Model Influence on Propeller Characteristics Prediction, Journal of Marine Science and Engineering, 2019.
