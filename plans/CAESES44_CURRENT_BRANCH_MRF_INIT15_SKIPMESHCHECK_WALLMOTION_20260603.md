# CAESES44 Current Branch MRF Init15 Skip-Mesh-Check Wall-Motion Diagnostic - 2026-06-03

Status: `MRF_INIT15_PASS_REPORTS_UNCONVERGED_GEARCASE_LOAD_ANOMALY`

## Decision

The bounded 15-iteration first-order restart diagnostic completed and wrote a Python summary. This clears the immediate restart/reporting failure, but it does not clear physics or release convergence.

The prop-only forces are finite and in a plausible startup range, but the installed gearcase force is unphysically large for a 29 mph open-water outboard-style nosecone. Stop longer CFD runs and audit the installed gearcase pressure/load surfaces before any continuation.

## Run

Local run:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_mrf_init15_skipmeshcheck_wallmotion_20260603_001`

Remote run:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_init15_skipmeshcheck_wallmotion_20260603_001`

Input case/data:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\op_0057_mrf_smoke.cas.h5`

Run summary:

- exit code: `0`
- timed out: `false`
- duration: `1190.72 s`
- input mode: `case-data`
- processor count: `12`
- iterations: `15`
- chunk iterations: `5`
- Python summary exists: `true`
- case/data write: skipped

Setup evidence:

- `meshCheckAfterReadCaseData.skipped=true`
- later `mesh_check_after_setup` passed
- material gate passed for `water-liquid`
- prop wall mode: `relative-zero`
- stationary installed wall mode: `absolute-zero`
- requested stationary installed walls: `3`
- applied stationary installed walls: `3`
- missing stationary installed walls: `0`

## Load Samples

| Iteration | Fx N | Mx N-m | raw KT | raw KQ | abs eta0 |
|---:|---:|---:|---:|---:|---:|
| `5` | `-2060.033425563015` | `-334.7326500410256` | `-0.15260618087305514` | `-0.06508350850943764` | `0.5012430544440178` |
| `10` | `-2184.525541814343` | `-278.6802908532519` | `-0.16182849065413418` | `-0.054185007285477545` | `0.6384443503361773` |
| `15` | `-1618.88043860926` | `-223.2704186322549` | `-0.11992580215475655` | `-0.04341142756518399` | `0.5905487643308477` |

Interpreting thrust along the expected direction gives final `KT=0.11992580215475655`, `KQ=0.04341142756518399`, and `eta0=0.5905487643308477`. These are not accepted performance values because the run is only 15 iterations and the installed-load behavior is not clean.

## Installed Load Anomaly

Final installed reporting:

| Surface group | Fx N | Mx N-m |
|---|---:|---:|
| Prop coefficient surfaces | `-1618.88043860926` | `-223.2704186322549` |
| Gearcase surfaces | `-110910.176258341` | `-0.08471070773210912` |
| Full installed system | `-112529.0566969503` | `-223.3551293399871` |

The gearcase force is much too large for a stationary outboard-style nosecone at this speed and should be treated as a pressure/load setup anomaly until proven otherwise.

Mass flow:

- inlet: `147532.9555787458`
- outlet: `-136816.3270826988`
- net imbalance: `10716.628496047022`
- relative imbalance using average absolute flow: `7.5376511561709005%`

## Interpretation

Positive result:

- The case/data restart workaround is usable for bounded diagnostics.
- Prop-only surfaces remain separated from gearcase surfaces.
- Prop-only finite startup loads are no longer the earlier impossible `eta>1` / high-KT symptom.

Remaining blocker:

- The installed gearcase/nosecone pressure/load behavior is unphysical.
- The run is not converged, and mass balance is still rough.
- No longer run convergence chunks until the gearcase load anomaly is localized.

## Next Action

Do not run a longer initializer or second-order continuation yet.

Run a compact installed-geometry pressure/load audit. The audit should identify per-surface gearcase Fx contributions and pressure ranges for:

- `gearcase_solid-solid-stationary_fluid-solid`
- `gearcase_solid-solid-stationary_fluid-solid-shadow`
- `gearcase_solid-solid:1`

If a saved nonzero field is required, rerun the same 15-iteration diagnostic with remote case/data write enabled and local case/data copy disabled, then post-process only the gearcase and prop coefficient surfaces. If the huge load localizes to a shadow/internal/cap surface, remove it from installed load accounting and wall-motion assignment. If all gearcase surfaces show physical pressure but high force, audit pressure reference, outlet behavior, and domain setup before continuing.
