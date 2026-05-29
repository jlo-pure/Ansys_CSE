# DP145 CFX Mesh / Turbulence Audit

Scope:

- Project: `C:\ansys_projects\codex_tt_650_67mm_rev3_dp145_bladeeditor_clean\CODEX_TT_650_67MM_3_DP145_BLADEEDITOR_CLEAN.wbpj`
- Result: `CODEX_DP145_run4_negrot.res`
- Current physics: `SST` with `TURBULENT WALL FUNCTIONS: Option = Automatic`

## Current Mesh Result

CFX solver mesh statistics:

- Nodes: `190602`
- Elements: `173621`
- Hexahedra: `173621`
- Minimum orthogonality angle: `34.8 deg` (`ok`)
- Maximum expansion factor: `17` (`ok`)
- Maximum aspect ratio: `182` (`ok`)
- Interfaces: periodic inlet/outlet/passage are `1:1`; tip clearance is `GGI`

CFD-Post y+ probe after correcting the all-wall average to area-weighted:

| Wall region | y+ average | y+ minimum | y+ maximum |
| --- | ---: | ---: | ---: |
| Blade | `18.60` | `3.40` | `228.75` |
| Hub | `33.04` | `5.46` | `43.66` |
| Shroud | `23.89` | `4.67` | `38.68` |
| Area-weighted all walls | `23.17` | `3.40` | `228.75` |

## Decision

The current mesh is not valid for a high-Re k-epsilon branch using the requested `y+ > 30` criterion. Hub average is above 30, but blade and shroud averages are below 30 and local minimums are 3 to 5.

Keep the current run as an SST/automatic-wall-treatment result. Do not switch this exact mesh to high-Re k-epsilon.

## Mesh Controls Found

TurboGrid defaults expose the relevant controls in `C:\Program Files\ANSYS Inc\v252\TurboGrid\etc\CUETGInit.ccl`.

Relevant controls include:

- `Boundary Layer Specification Method = Proportional`
- `ATM Constant First Element Offset = true`
- `Target Maximum Expansion Rate = 1.3`
- `Global Size Factor = 1.0`
- `Hub Vertex YPlus = 1`
- `Shroud Vertex YPlus = 1`
- `Blade Vertex YPlus = 1`
- `Target First Element Offset = 0.01`
- `Target First Element YPlus = 1`

For a k-epsilon branch, the correct mesh change is to intentionally raise first-cell height / target y+ toward `30+`, then regenerate TurboGrid output and rerun the y+ probe before changing the turbulence model.

## Recommended Branch Order

1. Keep the current SST run as the reference.
2. Create a separate mesh-control branch for high-Re k-epsilon.
3. Raise blade/hub/shroud target y+ or first-element offset. Target all-wall average above `30`, with blade and shroud averages also above `30`.
4. Regenerate `TFF.gtm` / `TFF.def`.
5. Rebuild CFX case.
6. Run a short y+ verification solve.
7. Only then switch to k-epsilon / scalable wall functions and compare PR, efficiency, power error, rothalpy, and y+.

Stop if y+ max exceeds `300` or if mesh quality moves out of the solver `ok` range.
