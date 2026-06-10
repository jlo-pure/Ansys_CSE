# CAESES44 Current Branch Rotating Wall Topology Gate - 2026-06-01

Status: `CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_PASS`

## Decision

Topology gate passes for the current MRF summary: no sizable rotating-domain wetted wall remains outside the intended prop coefficient surfaces.

## Industry-Standard Check

For open-water propeller CFD, wetted boundaries and load reports should contain only the intended external propeller and installed appendage surfaces. A large extra rotating-domain wall outside the prop coefficient set is a geometry/domain topology defect, not a solver result to optimize around.

## Surface Scope

- Broad rotating prop-wall candidate count: `294` / area `0.125060882845 m2`
- Prop coefficient surface count: `2` / area `0.124580800193 m2`
- Stationary gearcase wall count: `4` / area `0.112019626344 m2`
- Large unclassified wall threshold: `0.00249161600386 m2`

## Large Unclassified Walls

| Wall | Area m2 | Area / coeff area | Centroid X | Centroid radius YZ |
|---|---:|---:|---:|---:|
| none |  |  |  |  |

## Isolation Evidence

- Blade 168 local-demeaned pressure Fx at it150: `-81472` N
- Surface 169 pressure Fx at it125/it150: `-317693.8` / `-275316.4` N
- Gearcase wall pressure Fx at it125/it150: `309192.3` / `234974.1` N

## Next Gate

Topology is clean for the current MRF setup audit. Proceed to the bounded first-order MRF initializer; DOE/RSO remains blocked.

## Source Artifacts

- MRF summary: `C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\openprop_pyfluent_mrf_summary.json`
- Isolation gate: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_BLADEWALL_ISOLATION_GATE_20260601.json`
- Detail CSV: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.csv`
- Machine-readable summary: `C:\AI_projects\Ansys_CSE\plans\CAESES44_CURRENT_BRANCH_ROTATING_WALL_TOPOLOGY_GATE_20260601.json`
