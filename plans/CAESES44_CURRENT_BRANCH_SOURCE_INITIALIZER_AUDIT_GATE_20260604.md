# CAESES 4.4 Current Branch Source/Initializer Audit Gate

Status: `CURRENT_BRANCH_SOURCE_INITIALIZER_AUDIT_PVRELAX010_PASSES_FIRST_UPDATE`

The zero-iteration initialized field is neutral. Fluent 2025 R2 exposes only off/global-time-step for this coupled pseudo-time setup, so Courant=1 is not an active control. The active p-v explicit relaxation gate at 0.1/0.1 passes the gross first-update screen; continue with a staged omega ramp using the same bounded controls.

## Evidence
- `ibf_enabled_iter1`: blocked - KT=1.02146143677, KQ=1.30630301623, eta=0.775222080341, mass=4.2822617515%
- `ibf_disabled_iter1`: blocked - KT=1.02146143677, KQ=1.30630301623, eta=0.775222080341, mass=4.2822617515%
- `implicit_body_force_ab`: not_causal - {"deltaEta0": 0.0, "deltaKQ": 0.0, "deltaKT": 0.0, "deltaMassPct": 0.0}
- `zero_iteration_snapshot`: neutral_pass - KT=7.62613364482e-15, KQ=2.83241446292e-17, eta=266.928961509, mass=0.00849029397579%
- `courant1_iter1`: blocked - KT=, KQ=, eta=, mass=%
- `pvrelax010_iter1`: pass - KT=0.129575623517, KQ=0.253746377186, eta=0.506257587521, mass=4.2822617515%
- `bounded_pvrelax010_staged_omega_ramp`: current - Build the next one-iteration staged omega ramp step with -PVExplicitPressureRelaxation 0.1 and -PVExplicitMomentumRelaxation 0.1.

## Next Command

```powershell
Build the next one-iteration staged omega ramp step with -PVExplicitPressureRelaxation 0.1 and -PVExplicitMomentumRelaxation 0.1.
```

This is an MRF setup/initialization diagnostic only. One-iteration omega-threshold traces are not open-water performance data and do not release convergence, second order, DOE, or RSO.
