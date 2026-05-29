# DP145 Shroud Geometry Audit

Date: 2026-05-19

The user flagged the Codex compressor shroud as visually wrong. The BladeGen curve audit confirms it.

## Finding

The reduced-exducer-height branch family introduced a non-physical shroud hook/cusp at the blade exit. The bug came from lowering the shroud `z` coordinate with a simple height blend while reusing the original radial-exit tail shape. The raw BladeGen export has repeated/near-repeated blade-exit points; after the height reduction, that produced a reversed axial step and a sharp turn.

Measured with `tools/audit-bladegen-geometry.py`:

```text
Original smooth/tall export:
PASS turbogrid_mesh_runs\bg_current_20260519_1

Broken reduced-height branch:
FAIL visuals\dp145_le015_teclean_bg
  shroud meridional cusp 106.44 deg exceeds 45.00 deg
  shroud tail reverses axial direction 1 time(s), worst dz -0.0630 mm

Repaired generator smoke test:
PASS turbogrid_mesh_runs\dp145_exducer_h7_o6_smooth_tail_bg_20260520_1
```

Visual comparison:

```text
C:\AI_projects\Ansys_CSE\visuals\dp145_shroud_geometry_audit\dp145_shroud_geometry_audit.png
```

Audit outputs:

```text
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_DP145_shroud_bug_check.csv
C:\AI_projects\Ansys_CSE\plans\CODEX_TT_650_67MM_DP145_shroud_bug_check.json
```

## Decision

Do not use `le015_teclean` or any descendant of `dp145_exducer_h7_o6_bg_20260519_1` as a valid compressor geometry baseline. Their CFX/CSE numbers are not reliable design ranking data because the meridional shroud is invalid.

The original BladeGen export is geometrically smooth but still has too much exducer passage height. The new smooth-tail branch only proves that the branch generator no longer creates the cusp; it is not a validated aerodynamic design.

## Code Changes

- Added `tools/audit-bladegen-geometry.py`.
- Fixed `tools/create-dp145-exducer-height-branch.py` so radial-exit tail height is generated monotonically from radius after the blade exit.

## Updated Workflow Gate

Before any BladeGen export goes into TurboGrid, Vista TF, CFX, or CSE ranking, run:

```powershell
python .\tools\audit-bladegen-geometry.py <BladeGen export dir>
```

Hard reject if:

- shroud meridional turn exceeds 45 deg,
- shroud tail reverses axial direction after blade exit,
- hub/shroud point counts differ,
- exit passage width is outside configured geometry bounds.

## Next Action

Return to ANSYS RSO / BladeGen-native geometry. The next promoted candidate must pass the BladeGen geometry audit before meshing. Do not continue direct shroud curve edits as the main optimization path.
