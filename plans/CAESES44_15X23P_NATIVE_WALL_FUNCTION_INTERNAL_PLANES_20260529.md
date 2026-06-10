# CAESES 15x23P Native Wall-Function Internal Planes - 2026-05-29

## Decision

The internal passage-plane probe confirms the wall-function smoke is a setup-valid but physically rejected branch. The rotating-volume field is strongly pressure-dominated and already shows a large suction/acceleration pattern by 25 iterations.

Probe run:

`pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_internal_planes_20260529_001`

Source case/data:

`pyfluent_mrf_runs\caeses44_pitch23_native_wallfn_reke_fo_it25_20260529_001`

Planes:

- `x = -0.08 m`
- `x = 0.00 m`
- `x = +0.08 m`

## Main 50-90R Band

| Plane | Faces | Beta deg | Vx m/s | Vtheta m/s | Vtheta rel m/s | Mean p Pa | p05 Pa | p95 Pa | Min OQ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `x=-0.08` | `218` | `60.95` | `19.53` | `10.82` | `-10.82` | `-124425` | `-176114` | `-71565` | `0.802` |
| `x=0.00` | `2010` | `68.46` | `16.38` | `19.74` | `-2.15` | `-299231` | `-588447` | `26960` | `0.589` |
| `x=+0.08` | `246` | `69.45` | `11.90` | `19.27` | `-2.32` | `-326893` | `-442180` | `-228270` | `0.805` |
| aggregate | `2474` | `66.14` | `16.02` | `16.44` | `-5.27` | `-246673` | `-577392` | `23664` | `0.589` |

## Interpretation

The plane data is not a mesh-quality failure: the sampled internal surfaces have good orthogonal quality (`min OQ 0.589` in the aggregate). The branch remains rejected because the pressure field is producing nonphysical loads:

- Wall-function MRF final result: `absKT=1.65339`, `absKQ=0.30367`, `absEta0=1.16393`.
- Final axial pressure force is `22283 N`, while axial viscous force is only `36 N`.
- Internal-plane mean pressure drops from about `-124 kPa` at `x=-0.08 m` to `-327 kPa` at `x=+0.08 m`.
- Main-band axial speed is already above the inlet value (`12.964 m/s`) at the upstream/internal planes.

This keeps the next root-cause target on pressure-reference/frame/boundary setup or geometric/kinematic interpretation, not on another simple turbulence-model or tip-parameter swap.

## Next Gate

Before any longer solve, run a pressure-reference/frame audit:

1. Record inlet, outlet, farfield, rotating interface, and stationary interface area-weighted pressure and axial velocity.
2. Verify gauge/reference pressure and operating density assumptions.
3. Verify the rotating cell-zone frame, wall relative/absolute formulation, and expected thrust sign as a single convention package.
4. Only after that passes should a longer MRF continuation be attempted.
