# OpenProp OP0057 Phase-Locked Sliding-Mesh Audit

## Decision

Do not start DOE/RSO. Three exact phase-locked sectors now show a high-low-high oscillation rather than a period-1 repeat. The 840-degree endpoint is closer to the 600-degree endpoint than to the 720-degree endpoint, but adjacent-sector endpoint and wall-lobe deltas are still too large. The next gate should be a numerics/setup sensitivity, not another identical same-cadence period.

## Key Metrics

| Case | Rotation deg | endpoint absKQ | period mean absKQ | wall-lobe / OpenProp |
|---|---:|---:|---:|---:|
| phase_correction_480deg | 480.0000 | 0.084127 | 0.084127 |  |
| phase_locked_600deg | 600.0000 | 0.080425 | 0.076283 | 1.385 |
| phase_locked_720deg | 720.0000 | 0.067707 | 0.073485 | 1.114 |
| phase_locked_840deg | 840.0000 | 0.086478 | 0.079615 | 1.480 |

## Matched-Phase Delta

- Endpoint absKQ delta, latest vs previous locked sector: `27.72%`
- Period mean absKQ delta, latest vs previous locked sector: `8.34%`
- Wall-lobe delta, latest vs previous locked sector: `32.88%`
- Endpoint absKQ delta, latest vs first locked sector: `7.53%`
- Period mean absKQ delta, latest vs first locked sector: `4.37%`

## Generated Files

- `plans/OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.csv`
- `plans/OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.json`
- `plans/OPENPROP_OP0057_SLIDING_MESH_PHASE_LOCKED_AUDIT_20260525.png` (created)
