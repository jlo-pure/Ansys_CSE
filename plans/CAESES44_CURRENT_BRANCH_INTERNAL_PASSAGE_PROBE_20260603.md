# CAESES44 Current Branch Internal Passage Probe - 2026-06-03

Status: `CURRENT_BRANCH_INTERNAL_PASSAGE_PROBE_PASS_SETUP_FIELD_SAMPLING`

## Source

Run directory:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_internal_passage_probe_plane_20260603_001`

Run summary:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_internal_passage_probe_plane_20260603_001\openprop_internal_passage_probe_run_summary.json`

Probe summary:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_internal_passage_probe_plane_20260603_001\openprop_internal_passage_probe_summary.json`

Input case:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\op_0057_mrf_smoke.cas.h5`

## Result

The compact internal-passage field probe completed successfully from the current zero-iteration setup case.

| Item | Value |
|---|---:|
| Exit code | `0` |
| Timed out | `false` |
| Duration sec | `100.89` |
| Source mode | `case_data_restart` |
| Processor count | `6` |
| Created passage planes | `3` |
| Band rows | `12` |
| Angular rows | `144` |
| Surface rows | `9` |
| Errors | `0` |
| Warnings | `0` |

The first attempt used an iso-surface method that sampled the rotor shell/interface instead of the passage interior. The runner was corrected to create explicit YZ plane surfaces at `x=-0.04 m`, `x=0.0 m`, and `x=0.04 m`.

## Aggregate Passage Bands

| Band | Faces | Area m2 | Axial velocity m/s | Tangential velocity m/s | Relative tangential m/s | Beta deg | Axial-positive area fraction | Orthogonal quality min | Orthogonal quality p05 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `blade_50_to_80R` | `5640` | `0.08836495873662252` | `8.608306010277925` | `1.0498823431851352` | `-18.757258533114697` | `24.93973289380059` | `0.9996821785874922` | `0.3126736879348755` | `0.48852668851614` |
| `blade_80_to_90R` | `2298` | `0.04442346196987019` | `9.331218134129701` | `0.6719428780269477` | `-24.91961989969087` | `20.493785074737087` | `0.9992821251973408` | `0.31790879368782043` | `0.48087214678525925` |
| `blade_50_to_90R` | `7938` | `0.13278842070649272` | `8.850151338888848` | `0.9234452685664227` | `-20.818834567803602` | `23.452371324099065` | `0.9995481862540806` | `0.3126736879348755` | `0.4853360876441002` |

Lowest aggregate beta bin:

- band: `blade_50_to_90R`
- beta: `18.220365003812773 deg`
- axial velocity: `6.79184380371714 m/s`
- tangential velocity: `1.4291566294857057 m/s`

## Decision

This passes the compact field-sampling tooling gate for the current branch. It does not validate pressure loading or KT/KQ/eta because the source case is a zero-iteration initialized field; pressure is effectively uninitialized and near zero.

Do not repeat the broad all-surface PyFluent field audit for this branch. Use compact, explicitly scoped probes from here forward.

## Next Action

Before another full solve, build the next diagnostic as a compact pressure/load or near-wall probe that uses preselected prop and installed-wall surfaces from the current case. If a short initializer is run, read loads only after flat monitors and acceptable mass balance/outlet behavior are demonstrated.
