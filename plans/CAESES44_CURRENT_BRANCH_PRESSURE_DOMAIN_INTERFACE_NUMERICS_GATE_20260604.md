# CAESES44 Current Branch Pressure/Domain/Interface/Numerics Gate - 2026-06-04

Status: `CURRENT_BRANCH_PRESSURE_DOMAIN_INTERFACE_NUMERICS_BLOCKED_MULTI_MPA_ITERATION_FIELD`

## Decision

Installed-load topology and rotor/stator shadow-pair conversion are no longer the blocker. The remaining failure is a multi-MPa pressure field that is clean at initialization but develops during iteration; it is also insensitive to omega sign. Treat this as a pressure/domain/interface/numerics setup blocker.

## Key Evidence

- Positive full-omega iter1: `KT=5.2807055255`, `KQ=0.09163149918`, `eta0=12.3195362192`, mass imbalance `25.4886571888%`
- Negative full-omega iter1: `KT=5.21524416916`, `KQ=0.0911541232146`, `eta0=12.2305370861`, KT delta ratio `0.0123963277295`
- Low-omega boundary pressure: inlet `4783833.27813`, outlet `-1028878.71623`, farfield `19536500.0162`, max physical `19536500.0162 Pa`
- Low-omega internal passage pressure: mean `-9778951.83186`, p05 `-9835533.4`, p95 `-9763505.1 Pa`
- Internal passage mesh/flow sanity: min orthogonal quality `0.303371548653`, axial-positive area fraction `0.998317630623`

## Next Gate

`case_data_pressure_source_term_and_domain_boundary_audit`

Do not run convergence. Compare the clean zero-initialized checkpoint against the low-omega bad checkpoint with a no-iteration case-data audit: pressure BC values, operating/reference pressure, cell-zone frame/MRF source settings, interior/interface zone state, outlet/farfield treatment, and force-report surfaces. Only after that, run one bounded one-variable A/B setup test if the audit identifies a likely pressure-field lever.
