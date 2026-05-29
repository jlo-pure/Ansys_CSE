# OpenProp OP0057 Full-360 MRF Smoke Audit

## Decision

The full-360 STEP route now runs in Fluent MRF, restarts from saved case/data, and keeps good gross mass balance. It is still not design-ready: force scale is far above OpenProp and the monitor history is not converged enough for DOE/RSO.

## Key Numbers

- Initial MRF run: `pyfluent_mrf_runs/openprop_pyfluent_mrf_op0057_full360_presto_ibf_it25_chunk5_20260526_1752`
- Continuation run: `pyfluent_mrf_runs/openprop_pyfluent_mrf_op0057_full360_presto_ibf_restart75_chunk25_20260526_1757`
- Restart final cumulative iteration: `75`
- Restart final mass imbalance: `0.000681763%` of inlet
- Initial absKT: `2.42038` vs OpenProp `0.214757`
- Initial absKQ: `0.503144` vs OpenProp `0.0589635`
- Restart absKT: `2.70423`
- Restart absKQ: `0.609308`
- Initial KQ ratio: `8.533x`
- Restart KQ ratio: `10.334x`
- Restart final vs previous sample absKQ delta: `-17.541%`

## Checks

### mrf_execution - pass

The full-360 mesh can be read, set up as a full-domain MRF case, iterated, and saved on the CFD host.

Next action: Keep the saved case/data as the full-360 MRF restart point.

### mrf_continuation_execution - pass

The saved full-360 MRF case/data restarts cleanly and can continue on the same 6-core setup.

Next action: Use this continuation as evidence that the issue is setup/physics behavior, not a one-run startup failure.

### boundary_mapping - review

The full-domain selector found inlet, outlet, farfield, and a stationary/rotating interface pair, but Fluent preserved the propeller cutout as one combined rotating-wall zone.

Next action: For later diagnostics, split/preserve blade-side labels in full-360 geometry or rely on geometric side classification.

### mass_conservation - pass

The restart continuation has acceptable gross mass balance for a setup smoke.

Next action: Use force scale and monitor behavior, not gross mass balance, as the active blockers.

### force_scale - fail

The full-360 MRF loading remains far above the OpenProp design point after restart continuation.

Next action: Do not use this case for ranking; test a setup variant or geometry/label repair rather than extending blindly.

### monitor_convergence - fail

The full-360 MRF monitor is not acceptable for a design baseline; it climbs through the first run, overshoots on restart, then remains far above OpenProp.

Next action: Stop blind MRF continuation and test a controlled setup/geometry variant.

### wall_diagnostics - review

Wall-speed and y+ diagnostics are available, but the wall-pressure lobe remains large and is measured on a combined full-prop wall zone.

Next action: After setup behavior improves, rerun a dedicated wall-lobe probe on the full-360 case.

### industry_standard_gate - fail

The full-360 route passes the mesh and execution smoke gates, but fails the industry-standard CFD readiness gate for design exploration.

Next action: Run a full-360 setup variant or geometry/label repair; do not start DOE/RSO.
