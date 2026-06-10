# CAESES44 Current Branch Shadow-Pair Interior Trace Gate - 2026-06-04

Status: `CURRENT_BRANCH_SHADOWPAIR_INTERIOR_TRACE_BLOCKED_PRESSURE_DOMAIN_NUMERICS`

## Decision

The wall-shadow load topology blocker is fixed, but the actual full-omega physics remains blocked after one iteration. This is now a pressure/domain/interface/numerics issue, not installed-load accounting.

## Evidence

| Run | Iter | Omega rad/s | Fx N | KT | KQ | eta | Mass imbalance % | Topology |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `fresh_zero` | `0` | `159.174027782` | `-1.64530905121e-12` | `1.21883619725e-16` | `4.52686699944e-19` | `57.5565573254` | `0.00550555828469` | `True` |
| `lowomega_iter1` | `1` | `15.9174027782` | `2190.39157077` | `-16.226304296` | `5.47407153946` | `0.633660080356` | `0.831522378274` | `True` |
| `fullomega_iter1` | `1` | `159.174027782` | `-71284.3335103` | `5.2807055255` | `0.09163149918` | `12.3195362192` | `25.4886571888` | `True` |

## Next Gate

`pressure_domain_interface_coupling_or_numerics_audit`

Do not continue convergence. With rotor/stator wall-shadow pairs fixed, the full-omega one-iteration trace still has impossible KT/eta and high mass imbalance, so audit pressure-outlet/farfield treatment, interface coupling, MRF frame setup, and conservative pressure-velocity controls before another solve.
