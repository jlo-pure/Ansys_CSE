# CAESES 15x23p RAKE_TIP Uniform Boundary-Layer Probe - 2026-05-28

## Decision
Uniform first-height controls are accepted by Fluent and change the mesh, but every tested uniform near-wall mesh misses the min orthogonal quality gate. Do not run solver or DOE from these uniform probes; repair prism quality/tip geometry or use Fluent prism-improvement/growth-options before further y+ testing.

## Evidence
| label | method | layers | first height mm | cells | min OQ | stair steps | decision |
|---|---:|---:|---:|---:|---:|---:|---|
| smooth2_fh015 | smooth-transition | 2 | 0.15 | 421613 | 0.13 | 5 | baseline mesh gate, solver y+ rejected |
| smooth2_fh002 | smooth-transition | 2 | 0.02 | 421613 | 0.13 | 5 | baseline/probe; smooth FirstHeight not effective |
| uniform4_fh002 | uniform | 4 | 0.02 | 519466 | 0.001 | 5 | reject for quality |
| uniform2_fh005 | uniform | 2 | 0.05 | 433428 | 0.012 | 5 | reject for quality |
| uniform2_fh010 | uniform | 2 | 0.1 | 432495 | 0.027 | 5 | reject for quality |
| uniform2_fh015 | uniform | 2 | 0.15 | 432158 | 0.028 | 5 | reject for quality |

## Industry-Standard Check
- For SST-style prop CFD, near-wall y+ and prism quality must be proven together; a lower first height is not useful if orthogonal quality falls below the accepted gate.
- Smooth-transition is robust for this geometry but did not respond to FirstHeight changes because its height is surface-size/transition driven.
- Uniform first-height gives the requested lever but exposes poor prism quality around the swept/raked prop/tip/hub geometry.
- DOE/RSO should remain paused until the mesh can pass both y+ and quality gates.

## Next Step
Stop brute-force first-height sweeps on the current mesh. Next useful work is either Fluent prism-improvement/growth-options with quality proof, or source geometry/tip cleanup that removes the prism-quality blocker before rerunning y+ and 25-iteration MRF checks.
