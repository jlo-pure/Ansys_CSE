# CW2 TurboGrid hub/shroud boundary-layer sweep (2026-10-05)

Node: DualEPYC. Source: `C:\ansys_projects\cw2.wbpj`, DP25 saved TurboGrid state (read-only; GUI session left untouched).
Clone of inputs (SHA-256 verified): `C:\Users\Public\cw2_tg_sweep\src` (`cw2.wbpj`, `dp25\designPoint.wbdp`, `Geom-1\DM\tgcaddata_Geom-1.x_b`).
Results: `C:\Users\Public\cw2_tg_sweep\runs\sweep3\<variant>\summary.json` (+ `*_generated.tst`).

Tooling: `tools/run-cw2-tg-sweep.py` + `config/cw2-tg-sweep-variants.json`. Extracts GeneralState+TopologyState from the
`.wbdp`, rebases the CAD path, applies one variant, loads via PyTurboGrid (venv
`C:\Users\cfd\codex_cw_runs\cw_sst_fullccl_mesh2_20260819\.venv_pyturbogrid_cp313`), generates, queries stats.
Requires the CW1 transport helpers (`pyturbogrid_gate1_receiver_shim.py`, `pyturbogrid_transport_guard.py`, from
`CW_CFD\ansys-cse-opt-worktree\tools`) and `tools/run-cw1-yplus-trial-mesh.py` alongside it; a bare PyTurboGrid session hangs on
the first query after `readstate`.

## Results (domain ALL; ~80 s generation each)

| Variant | Change vs saved state | Elements | Max skew | Min orth deg | Edge ratio | Vol ratio | Skew bad % |
|---|---|---|---|---|---|---|---|
| A0_baseline | none (matches GUI: 969,120 el, 4472, 0.977) | 969,120 | 0.977 | 4.43 | 4472 | 579 | 0.0487 |
| B1_maxexp13 | Target Max Expansion Rate On, 1.3 | 1,420,352 | 0.977 | 4.63 | 4466 | 530 | 0.0386 |
| C1 / E1 / F1 | B1 + hub/shroud layers 24 / + y+ 1.0 / + hub-tip limit | 1,420,352 (identical to B1) | 0.977 | 4.63 | 4466 | 530 | 0.0386 |
| C2_n32_exp12 | layers 32, max expansion 1.2 | 1,599,595 | 0.977 | 4.70 | 4447 | 519 | 0.0364 |
| D1_n24_gsf07 | C1 + global size factor 0.7 | 1,111,756 | **2.67** | 4.51 | 4461 | 587 | 0.0441 |

## Findings

- The headless replay of the saved state reproduces the GUI statistics exactly, so the sweep is a valid proxy.
- Hub/shroud layer count, hub/shroud y+ and the hub-tip expansion limit are not effective inputs here: C1/E1/F1 give a mesh
  identical to B1. TurboGrid recomputes the layer count (requested 24/32 came back as 16/17) and the hub/shroud BL expansion
  rate stays ~1.5-1.55, i.e. the 1.3 cap does not constrain the wall layers.
- Only `Target Maximum Expansion Rate` changes the mesh: B1 is +47% elements for modest gains (min orthogonality +0.2 deg,
  volume ratio -8%, skew-bad fraction -21%). C2 costs +65% elements for a small further gain.
- Max skewness 0.977, min face angle 2.08 deg and max face angle 177.7 deg are identical in every valid variant: a local
  hotspot that wall-layer controls do not touch (consistent with the CW1 TE/shroud-corner finding).
- D1 (global size factor 0.7) gives max skewness 2.67 (>1, invalid cells). Reject.
- The generated states contain no `Error Detected = True`; the GUI `Layers (Error)` / `Hub (Error)` flag was not reproduced
  headlessly from the saved state, so its cause is still undiagnosed.
- Post-generation strict readbacks of `/MESH DATA` fail on a doubled reply frame (non-fatal in the runner); generated states
  were used for post-generation values instead.

## Next

Use B1 (max expansion 1.3) only if the extra 450k elements are acceptable; target the local hotspot via TE cutoff edge split
factor / shroud-tip element controls (see `plans/CW1_YPLUS_HEADLESS_CLOSED_LOOP_20260829.md`), and reproduce the GUI hub layer
error in the live session (hub layer visibility / highlight) to find which hub-tip or TE control triggers it.

## Sweep 2: TE cutoff and shroud-tip controls (same base state, `sweep4`, `config/cw2-tg-sweep-variants-te-tip.json`)

| Variant | Change | Elements | Max skew | Min orth deg | Min face deg | Max face deg | Skew bad % |
|---|---|---|---|---|---|---|---|
| A0 | saved state (TE 1.2) | 969,120 | 0.977 | 4.43 | 2.08 | 177.72 | 0.0487 |
| T0 | TE split 1.0 | 950,232 | 0.978 | 4.24 | 1.98 | 177.80 | 0.0513 |
| T1 | TE split 1.6 | 1,105,576 | 0.983 | 3.53 | 1.49 | 178.42 | 0.0441 |
| T2 | TE split 2.0 | 1,189,462 | 0.983 | 3.59 | 1.51 | 178.43 | 0.0463 |
| T3 | TE split 2.5 | 1,324,918 | 0.986 | 3.17 | 1.26 | 178.73 | 0.0368 |
| S1/S2/S4/S3/L1 | TE tip 4 / 6, LE+TE tip 4, tip elements 32, LE split 1.5 | 969,120 | 0.977 | 4.43 | 2.08 | 177.72 | 0.0487 |
| X1 / X2 | T1 + TE tip 4 / T2 + TE tip 6 | = T1 / = T2 | | | | | |

- TE cutoff split is the only active control. Raising it makes the worst cells worse (min face angle 2.08 -> 1.26 deg at 2.5,
  max skewness up) for a small drop in the skew-bad fraction and +14..+37% elements; the saved 1.2 is already near the best for
  worst-cell metrics. 1.0 is slightly worse.
- Blade shroud-tip element counts (LE/TE, with override on) round-trip in the state but give a mesh identical to baseline, same
  as the CW1 finding. Global shroud-tip element count (32) is overwritten back to 24, and LE cutoff split 1.5 changes nothing.
- Neither family fixes the 0.977 skewness / 2 deg / 178 deg hotspot; it needs a geometry/topology change at that corner, not these controls.

## Hotspot location (saved DP25 state, 969,120 hexes; `tools/run-cw2-tg-hotspot.py` + `tools/analyze-cw2-mesh-hotspot.py`)

Method: regenerate the saved state headlessly, export CGNS (`savemesh ... solver = cgns`; ADF format, read with VTK), compute
per-hex face angles and edge-length ratio. Validation vs TurboGrid ALL-domain stats: min face angle 2.0815 vs 2.0815 deg, max
face angle 177.7228 vs 177.7229 deg, hex count identical; edge-length ratio 4493 vs 4472 (slightly different definition).
Coordinates in metres, axis Z; mesh bounding box r 6.8-54.1 mm, z -47.4..0 mm (axial inlet at z=-47, radial exit at z~0).

- Worst face-angle cell (2.08 / 177.72 deg, skewness hotspot): centroid (9.03, 38.22, -0.003) mm, r = 39.28 mm (74% of the
  52.9 mm exit radius), theta 76.7 deg, on the z = 0 plane (shroud side).
- The 200 worst face-angle cells all lie on a thin constant-radius ring r = 39.266-39.281 mm, z from -3.4 mm to 0, theta
  35-88 deg (about one 51.4 deg pitch). That is the blade trailing-edge cutoff plane meeting the shroud wall; the node count
  also spikes there (about 23% of all nodes lie in the 39-40 mm radius bin).
- Worst edge-length ratio (4493): shroud wall at the outlet end, r = 52.8 mm (99.8% of r max), z ~ 0, theta ~70 deg. This is the
  y+ 0.8 first layer against the long outlet-extension cells, so it is expected, not a defect.

So the 0.977 skewness / 2 deg / 178 deg hotspot is the TE-cutoff x shroud corner, which is why TE cutoff factor and shroud-tip
element counts move it only the wrong way or not at all.

### Geometry confirmation (profile points in the state, `tools/extract-tg-profile-points.py`; shroud/hub from the mesh node envelope)

- All four trailing-edge lines (Blade 1 and Blade 2, "Trailing Edge" and "Trailing Edge 2") sit at one radius, r = 39.254 mm,
  running axially from z = 0 (shroud) to z = -7.83 mm (hub). The hotspot ring (r = 39.266-39.281 mm) is 12-27 um downstream of
  that line, and the worst cell (theta 76.7 deg, z ~ 0) is about 1.4 deg (~1 mm) off Blade 2's TE-2 edge (theta 78.1 deg at the
  shroud). The ring theta range 35-88 deg covers both blades' TE (Blade 1 at 47-56 deg, Blade 2 at 72-81 deg).
- The TE is blunt: the two TE lines are 3.2 deg apart at the shroud (~2.2 mm) and ~1.0 deg at z = -7.83 mm (~0.7 mm).
- The shroud wall is flat (z = 0) from about r = 38 mm outward and the TE line meets it at ~90 deg, so the hotspot is the
  blunt-TE x flat-shroud corner. The first wall layer is ~0.8 um against a 2.2 mm TE face.
