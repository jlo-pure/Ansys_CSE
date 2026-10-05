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
