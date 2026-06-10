# CAESES 4.4 MRF Domain Topology Audit - 2026-05-29

## Status

Status: `CAESES_MRF_RUNS_FULL_DOMAIN`

This audit checks whether the current CAESES 15x23p MRF anomalies could have been caused by the `sector_periodic` path in `tools/run-openprop-pyfluent-mrf-smoke.py`.

## Result

| Scope | Count |
|---|---:|
| CAESES MRF summaries scanned | `57` |
| `domainTopology=full` | `57` |
| `domainTopology=sector_periodic` | `0` |

Machine-readable evidence:

- `C:\AI_projects\Ansys_CSE\plans\CAESES44_MRF_DOMAIN_TOPOLOGY_AUDIT_20260529.csv`
- `C:\AI_projects\Ansys_CSE\plans\CAESES44_MRF_DOMAIN_TOPOLOGY_AUDIT_20260529.json`

## Decision

The periodic-sector pairing bug is not a plausible cause of the current CAESES baseline anomaly because the CAESES baseline, fine/coarse, DP, and micro-perturbation MRF runs used full 360-degree domains.

Industry-standard classification: fix the periodic-sector path now because 120-degree single-passage solves are the natural cost-reduction route for future DOE screening, but keep the current full-domain coefficient anomaly in the pitch/handedness/omega/flow/wall-treatment diagnostic bucket.
