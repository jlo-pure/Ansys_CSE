# CAESES44 Current Branch MRF Init15 Restart Failure - 2026-06-03

Status: `MRF_RESTART_FAILED_BEFORE_ITERATIONS_MESH_CHECK_TRIGGER_SUSPECTED`

## Decision

The bounded 15-iteration diagnostic did not produce physics evidence. It failed in the Fluent case/data restart path before iterations, before a Python summary, and before accepted force/moment reports. A follow-up 12-core zero-iteration restart-integrity probe also failed before summary output, so the restart path itself remains blocked.

Do not interpret this run as a KT/KQ/eta, reverse-flow, or convergence result.

## Run 1: 6-Core Init15 Restart

Local run directory:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_mrf_init15_explicitloads_20260603_001`

Remote run directory:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_init15_explicitloads_20260603_001`

Input case:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_mrf_zero_materialfix2_20260603_001\op_0057_mrf_smoke.cas.h5`

Requested settings:

- iterations: `15`
- chunk iterations: `5`
- processors: `6`
- topology: `full`
- axial flow: `minus-x-to-plus-x`
- velocity formulation: `absolute`
- pressure scheme: `presto`
- momentum scheme: `first-order-upwind`
- turbulence scheme: `first-order-upwind`
- broad diagnostics skipped
- local case/data copy skipped

Wrapper result:

- exit code: `9999`
- timed out: `true`
- duration: `1800.36 s`
- Python summary exists: `false`
- archive exists: `true`

## Transcript Evidence

The transcript shows Fluent read the current zero-iteration case/data, then failed immediately after mesh check:

```text
Warning: reading 12 partition grid onto 6 compute node machine.
Combining every 2 partitions.
...
Reading results.
Parallel variables...
Done.
...
Checking mesh......................................
Done.

Error: %string-split: wta[1](string)
Error Object: #[free (3 cells)]

Error: Attempt to mark a free block
Error Object: #[free (1668506981 cells)]
Error encountered in critical code section
```

No `fluent`, `fl_mpi`, or `python` processes were left running on the CFD host after the timeout check.

## Run 2: 12-Core No-Iteration Restart Integrity Probe

Local run directory:

`C:\AI_projects\Ansys_CSE\pyfluent_mrf_runs\caeses44_current_branch_roundtip_restart_integrity_12core_noiter_20260603_001`

Remote run directory:

`C:\Users\ohara\codex_cse_runs\openprop_pyfluent_mrf_smoke\caeses44_current_branch_roundtip_restart_integrity_12core_noiter_20260603_001`

Requested settings:

- iterations: `0`
- processors: `12`
- case/data write: skipped
- broad diagnostics: skipped

Wrapper result:

- exit code: `9999`
- timed out: `true`
- duration: `900.22 s`
- Python summary exists: `false`

The 12-core transcript no longer shows the 12-to-6 partition-combine warning, but it reaches the same Fluent internal error immediately after `Checking mesh... Done.`:

```text
Reading results.
Parallel variables...
Done.
...
Checking mesh......................................
Done.

Error: %string-split: wta[1](string)
Error Object: #[free (3 cells)]

Error: Attempt to mark a free block
Error Object: #[free (1668506981 cells)]
Error encountered in critical code section
```

## Interpretation

This is most likely a Fluent case/data restart or runner sequencing failure, not a propeller physics result. The repeated failure happens immediately after the runner calls `session.settings.mesh.check()` on a restarted case/data file. The first run also had a 12-to-6 partition-combine warning, but the 12-core no-iteration restart still failed, so partition count is not the sole cause.

## Next Action

Do not run more physics iterations from this restarted case/data path until the restart probe is narrowed:

1. Add a runner switch to skip `mesh_check_after_read_case_data` for restart-integrity probing.
2. Run a no-iteration readback with the mesh-check skip and explicit surface contract.
3. If that passes, treat Fluent's mesh-check-on-restart as the trigger and decide whether a fresh-from-mesh checkpoint or a no-mesh-check restart is acceptable for diagnostics.
4. If that still fails, abandon case/data restart for this branch and rebuild setup from the mesh with short checkpoint cadence.
5. Do not run another 15/100 iteration diagnostic until the restart path can read, report, and write a summary cleanly.
